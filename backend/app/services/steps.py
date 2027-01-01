"""►►► **Die Schritte eines Auftrags – EINE Stelle** (Neubau E10a; R10, R28, R29, R36, R44, R49, R57). ◄◄◄

Ein Auftrag läuft nach der Fassung seiner Vorlage: Start · Schritte · Schluss. Hier stehen die Schritte – der Stand je
Stück (abgeleitet in ``domain/steps``), das **eine Verb** «‹Schritt› erledigen» (``done``), «nicht nötig» an einem
«manchmal»-Schritt (``skip``), Zurücknehmen (``undo``) und die **Aufgaben** je Auftrag und Schritt (``_tasks``,
angemeldet bei ``tasks.SOURCES``): wer eine der Fähigkeiten des Schritts hat, sieht sie, solange ein Stück daran
steht und das Tor T2 «Geld vorher» offen ist.

Gespeichert werden nur Tatsachen (``step_facts``, append-only) unter ``locks.STEP`` je Auftrag – zwei gleichzeitige
Tipps auf dasselbe Stück ergeben nie zwei «erledigt».

**Prüfen (E11)**: die Antworten auf Prüfpunkte (``check_answers``) und die Abweichungen mit ihren Entscheiden
(``order_deviations``) liest ``load`` mit; die Handlungen dazu stehen in ``services/checking``. Der Auftrag läuft
nach seiner **wirksamen Fassung** (``effective``): der beim Anlegen, ausser eine neuere wurde übernommen (R24).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock, locks, reading
from ..domain import competences
from ..domain import steps as ds
from ..domain import template as tpl
from ..domain.errors import Conflict, Invalid, NotFound
from dataclasses import dataclass

from ..models import CheckAnswer, Order, OrderDeviation, OrderPiece, Piece, StepDate, StepFact, TaskFocus, UserProfile, Version
from ..schemas.step import (AnswerOut, DeviationOut, FactOut, HoursOut, LostOut, PieceUnitOut, PointOut, OrderStepOut, StepDocumentOut, StepsOut,
                            StepTaskOut, UnitOut, VersionProposalOut)
from . import objects, people, tasks

#: Der Schlüssel einer Aufgabe an einem Schritt – je Auftrag und Schritt EINE (die Stücke stehen darin).
KEY = "step:{order}:{n}"


def key_of(order: Order, n: int) -> str:
    return KEY.format(order=order.object_id, n=n)


def effective(db: Session, order: Order, devs: Optional[list[OrderDeviation]] = None) -> Optional[Version]:
    """►► **Die Fassung, nach der der Auftrag läuft** (R24) – die beim Anlegen, ausser eine neuere wurde übernommen
    (Abweichung ``adopt``, die jüngste gilt). ◄◄"""
    rows = devs if devs is not None else _devs(db, [order.id])[order.id]
    from . import money as beleg
    return beleg.version_of(db, _version_id(order, rows))


def _version_id(order: Order, devs: list[OrderDeviation]) -> int:
    adopted = [d.version_id for d in devs if d.kind == "adopt"]
    return adopted[-1] if adopted else order.version_id


def _steps_in(order: Order, version: Optional[Version]) -> ds.Line:
    """Die Schritte einer Fassung an diesem Auftrag – eine Mietperiode (E15) hat keine, nur Zeitraum und Rechnung."""
    if version is None or order.loop_to is not None:
        return ds.Line()
    return ds.Line.of(tpl.steps(dict(version.content or {})))


def _line(order: Order, version: Optional[Version], devs: list[OrderDeviation]) -> ds.Line:
    """►►► **Die Schritte dieses Auftrags** – die der Fassung, dazu die, die nur hier gelten (R86), je an ihrem Platz. ◄◄◄"""
    line = _steps_in(order, version)
    for d in devs:
        if d.kind == "added":
            line = line.with_step(d.after_step, d.step, d.content)
    return line


def own_lines(db: Session, order_ids: set[int]) -> dict[int, ds.Line]:
    """Die Schritte der Aufträge, in denen einer dazukam – bei allen anderen ist die Nummer der Platz."""
    ids = {i for (i,) in db.query(OrderDeviation.order_id).filter(
        OrderDeviation.order_id.in_(order_ids), OrderDeviation.kind == "added").distinct()} if order_ids else set()
    return {o.id: load(db, o).steps for o in db.query(Order).filter(Order.id.in_(ids))} if ids else {}


def _facts(db: Session, order_ids: list[int]) -> dict[int, list[StepFact]]:
    out: dict[int, list[StepFact]] = {i: [] for i in order_ids}
    if order_ids:
        for f in db.query(StepFact).filter(StepFact.order_id.in_(order_ids)).order_by(StepFact.id):
            out[f.order_id].append(f)
    return out


def _answers(db: Session, order_ids: list[int]) -> dict[int, list[CheckAnswer]]:
    out: dict[int, list[CheckAnswer]] = {i: [] for i in order_ids}
    if order_ids:
        for a in db.query(CheckAnswer).filter(CheckAnswer.order_id.in_(order_ids)).order_by(CheckAnswer.id):
            out[a.order_id].append(a)
    return out


def _devs(db: Session, order_ids: list[int]) -> dict[int, list[OrderDeviation]]:
    out: dict[int, list[OrderDeviation]] = {i: [] for i in order_ids}
    if order_ids:
        for d in (db.query(OrderDeviation).filter(OrderDeviation.order_id.in_(order_ids))
                  .order_by(OrderDeviation.id)):
            out[d.order_id].append(d)
    return out


def _as_facts(rows: list[StepFact]) -> list[ds.Fact]:
    return [ds.Fact(id=f.id, step=f.step, piece=f.piece_id, kind=f.kind, undoes=f.undoes_id, by=f.created_by)
            for f in rows]


def _as_answers(rows: list[CheckAnswer]) -> list[ds.Answer]:
    return [ds.Answer(id=a.id, fact=a.fact_id, point=a.point, good=a.good, by=a.created_by, corrects=a.corrects_id)
            for a in rows]


def decided(devs: list[OrderDeviation], kind: str) -> dict[int, OrderDeviation]:
    """Die Entscheide einer Art (``confirm`` · ``withdraw`` · ``bill``) je Abweichung, auf die sie zeigen."""
    return {d.refers_id: d for d in devs if d.kind == kind and d.refers_id is not None}


def dropped(devs: list[OrderDeviation]) -> set[tuple[int, int]]:
    """Die weggefallenen Prüfpunkte (Schritt, Prüfpunkt) – erst, wenn eine zweite Person bestätigt hat (T8)."""
    ok = decided(devs, "confirm")
    return {(d.step, d.point) for d in devs if d.kind == "drop" and d.id in ok}


def asked(devs: list[OrderDeviation]) -> set[tuple[int, int]]:
    """Die Prüfpunkte, deren Weglassen verlangt und nicht zurückgezogen ist – bestätigt oder noch wartend."""
    back = decided(devs, "withdraw")
    return {(d.step, d.point) for d in devs if d.kind == "drop" and d.id not in back}


def confirmed_skips(devs: list[OrderDeviation]) -> set[int]:
    """Die «nicht nötig» (``step_facts.id``), deren Wegfall der Prüfpunkte eine zweite Person bestätigt hat (T8)."""
    ok = decided(devs, "confirm")
    return {d.fact_id for d in devs if d.kind == "skip" and d.id in ok and d.fact_id is not None}


@dataclass
class Loaded:
    """►► Alles, was der Stand eines Auftrags braucht – einmal gelesen. ◄◄"""

    version: Optional[Version]
    steps: ds.Line
    prog: ds.Progress
    facts: list[StepFact]
    answers: list[CheckAnswer]
    devs: list[OrderDeviation]
    #: Eine Mietperiode (E15): weder Schritte noch Stücke noch Schluss, was auch die Vorlage sagt.
    bare: bool = False

    @property
    def begin(self) -> Optional[str]:
        """►► **Was fehlt, bis der Ablauf beginnt** – die Vorlage beginnt mit Stücken, und noch steckt keines darin: dann
        ist kein Schritt dran und keiner erledigt. ``None``: er läuft. ◄◄ Wer früher ohne Stück erledigte, dessen
        Auftrag läuft weiter."""
        start = "none" if self.bare or self.version is None else tpl.start_pieces(dict(self.version.content or {}))
        if start == "none" or self.prog.units != [None] or any(u is None for u, _ in self.prog.done):
            return None
        return "Zuerst die Stücke anlegen oder greifen." if start == "new" else "Zuerst ein Stück greifen."


def _progress(line: ds.Line, units: list[int], facts: list[StepFact], answers: list[CheckAnswer],
              devs: list[OrderDeviation], ended: dict[int, datetime], barred: set[int],
              over: Optional[dict[int, datetime]] = None) -> ds.Progress:
    """``over``: seit wann ein Stück hier zu Ende ist (sonst: seit seinem Schluss). Ein Schritt, der danach dazukam, gilt für
    dieses Stück nicht – es bleibt, wie es ist (R86)."""
    never = {(p, d.step) for p, at in (ended if over is None else over).items() for d in devs if d.kind == "added" and at < d.created_at}
    return ds.progress(line, units, _as_facts(facts), _as_answers(answers), dropped(devs), confirmed_skips(devs),
                       ended=ended, barred=barred, without=never)


def load(db: Session, order: Order) -> Loaded:
    """►►► **Der Stand eines Auftrags** – Fassung, Schritte, Stand je Stück, Tatsachen, Antworten, Abweichungen. ◄◄◄ Im
    Lesedurchgang (``core/reading``) für alle erwarteten Aufträge zusammen und je Auftrag einmal gerechnet."""
    def many(ids: list[int]) -> dict[Any, Loaded]:
        orders = [order] if ids == [order.id] else db.query(Order).filter(Order.id.in_(ids)).all()
        return load_many(db, orders)
    return reading.one("order", "loaded", order.id, many)


def load_many(db: Session, orders: list[Order]) -> dict[Any, Loaded]:
    """Dasselbe für mehrere (``orders.id`` → Stand) – je Tabelle EINE Abfrage, nie eine je Auftrag."""
    ids = [o.id for o in orders]
    facts, answers, devs = _facts(db, ids), _answers(db, ids), _devs(db, ids)
    units, ends = _units(db, ids)
    runs = {o.id: _version_id(o, devs[o.id]) for o in orders}
    found = {v.id: v for v in db.query(Version).filter(Version.id.in_(set(runs.values())))} if runs else {}
    versions = {i: found.get(v) for i, v in runs.items()}
    out: dict[Any, Loaded] = {}
    reading.expect("thing", {v.thing_object_id for v in versions.values() if v is not None})
    lines = {o.id: _line(o, versions[o.id], devs[o.id]) for o in orders}
    holds = _holds(db, [o for o in orders if any(
        c.get("by") == "other" for s in lines[o.id].steps for c in s.get("checks") or [])])
    for o in orders:
        version = versions[o.id]
        line = lines[o.id]
        prog = _progress(line, units[o.id], facts[o.id], answers[o.id], devs[o.id], *ends[o.id])
        if o.id in holds:
            ds.with_helpers(prog, [(f.id, f.created_at) for f in facts[o.id]], holds[o.id])
        out[o.id] = Loaded(version, line, prog, facts[o.id], answers[o.id], devs[o.id], bare=o.loop_to is not None)
    return out


def _holds(db: Session, orders: list[Order]) -> dict[int, list[tuple[int, int, Any, Any]]]:
    """Wer wann an welchem Schritt war (``orders.id`` → Schritt, ``user_profiles.id``, von, bis) – aus «Nehmen»,
    «Mitmachen» und «Loslassen»; bis zum nächsten der Person, sonst bis jetzt. Nur gefragt, wo eine zweite Person prüft."""
    if not orders:
        return {}
    from sqlalchemy import text
    by_nr = {o.object_id: o.id for o in orders}
    out: dict[int, list[tuple[int, int, Any, Any]]] = {}
    for nr, key, by, start, end in db.execute(text("""
SELECT t.object_id, t.task_key, u.id, t.at, coalesce(t.ends, :now) FROM (
  SELECT person_object_id, task_key, object_id, at,
         lead(at) OVER (PARTITION BY person_object_id ORDER BY at, id) AS ends
    FROM task_takes WHERE until IS NULL AND person_object_id IN (
      SELECT person_object_id FROM task_takes WHERE object_id = ANY(:nrs) AND until IS NULL)) t
  JOIN user_profiles u ON u.object_id = t.person_object_id
 WHERE t.object_id = ANY(:nrs) AND t.task_key LIKE 'step:%'"""), {"nrs": list(by_nr), "now": clock.utcnow()}):
        out.setdefault(by_nr[nr], []).append((int(key.rsplit(":", 1)[1]), by, start, end))
    return out


def _units(db: Session, order_ids: list[int]) -> tuple[dict[int, list[int]], dict[int, tuple[dict[int, datetime], set[int]]]]:
    """Die Stücke je Auftrag (``pieces.id``) – die gerade darin stecken und (E13) die mit einem gültigen Schluss in
    ihm (sie liessen den Auftrag beim «Abschliessen» los) –, in der Reihenfolge, in der sie kamen. Dazu je Auftrag
    (abgeschlossen mit dem Zeitpunkt, gesperrt): gesperrt ist, was gesperrt abgeschlossen wurde oder – solange es darin steckt – die
    Marke «gesperrt» trägt; was danach anderswo mit ihm geschieht, zählt hier nicht."""
    out: dict[int, list[int]] = {i: [] for i in order_ids}
    ends: dict[int, tuple[dict[int, datetime], set[int]]] = {i: ({}, set()) for i in order_ids}
    if not order_ids:
        return out, ends
    from sqlalchemy import text
    from . import pieces
    closed = {(o, p): (r, at) for o, p, r, at in db.execute(text(
        "SELECT f.order_id, f.piece_id, f.outcome, f.created_at FROM order_finishes f WHERE f.order_id = ANY(:ids) AND f.piece_id IS NOT NULL "
        "AND f.outcome NOT IN ('undone', 'returned') AND NOT EXISTS (SELECT 1 FROM order_finishes u WHERE u.undoes_id = f.id)"),
        {"ids": order_ids}).all()}
    for op in db.query(OrderPiece).filter(OrderPiece.order_id.in_(order_ids)).order_by(OrderPiece.id):
        here = op.released_at is None or (op.order_id, op.piece_id) in closed
        if here and op.piece_id not in out[op.order_id]:
            out[op.order_id].append(op.piece_id)
    marks = pieces._latest_marks(db, [p for o, rows in out.items() for p in rows if (o, p) not in closed])
    for o, rows in out.items():
        ends[o][0].update({p: closed[(o, p)][1] for p in rows if (o, p) in closed})
        ends[o][1].update(p for p in rows if (closed[(o, p)][0] if (o, p) in closed else marks.get(p)) == "blocked")
    return out, ends


def state(db: Session, order: Order) -> tuple[ds.Line, ds.Progress, list[StepFact]]:
    """►► **Der Stand eines Auftrags** – die Schritte, der Stand je Stück, die Tatsachen. ◄◄"""
    got = load(db, order)
    return got.steps, got.prog, got.facts


def label(line: ds.Line, n: int) -> Optional[str]:
    """►► **Ein Schritt in Worten** – «2. Schweissen», wie er auf der Linie steht; 0 ist «am Anfang». ◄◄ Die feste Nummer (R86) sagt einem
    Menschen nichts. ``None``: diesen Schritt gibt es hier nicht."""
    return f"{line.place(n)}. {line.what(n)}" if n in line else "am Anfang" if n == 0 else None


def finished(db: Session, order: Order) -> bool:
    """R44: jeder Schritt jedes Stücks erledigt (und geprüft) oder «nicht nötig» – oder gesperrt."""
    got = load(db, order)
    return got.begin is None and got.prog.finished


# ─── Das Tor T2 und die Rückverfolgung ──────────────────────────────────────────────────────────────

def _work(db: Session, order: Order) -> None:
    """Tor T2 «Geld vorher» (R45) – und ein stornierter Auftrag arbeitet nicht mehr."""
    from . import offers
    lock = offers.order_lock(db, order)
    if lock:
        raise Conflict(lock, code="gate_T2")


def _begun(got: Loaded) -> None:
    """Beginnt der Auftrag mit Stücken, ist ohne eines kein Schritt dran."""
    if got.begin is not None:
        raise Conflict(got.begin, code="pieces")


def _trace(db: Session, piece: Piece) -> Optional[str]:
    """Die Rückverfolgung des Artikels in der Fassung des Stücks (``single`` · ``lot`` · ``none``)."""
    from . import versions
    v = versions.by_n(db, piece.article_object_id, piece.version_n)
    return (v.content or {}).get("trace") if v is not None else None


def _piece(db: Session, object_id: Optional[int]) -> Optional[Piece]:
    if object_id is None:
        return None
    found = db.query(Piece).filter(Piece.object_id == object_id).one_or_none()
    if found is None:
        raise Invalid(f"Stück «{objects.obj_nr(object_id)}» gibt es nicht.", field="piece")
    return found


def _reason(raw: Any) -> Optional[str]:
    text = str(raw or "").strip()
    if len(text) > 2000:
        raise Invalid("Der Grund hat höchstens 2000 Zeichen.", field="reason")
    return text or None


# ─── Die Handlungen ─────────────────────────────────────────────────────────────────────────────────

def done(db: Session, actor: UserProfile, order: Order, n: int, piece: Optional[int], *, scanned: bool,
         reason: Any = None, answers: Optional[list[Any]] = None, used: Optional[list[Any]] = None, risk: Any = None) -> StepFact:
    """►►► **«‹Schritt› erledigen»** – das eine Verb (R29). ◄◄◄ Je Stück der Reihe nach (R28); am Auftrag ohne Stück
    einmal. Ohne Scan nachgetragen trägt einen Grund (R10, R57). Mit Prüfpunkten (E11) gehören die Antworten «wer es
    macht» dazu – alle Pflicht (R31); nicht gut ist Nacharbeit oder sperrt das Stück (T4). Wartet davor noch eine
    Prüfung, geht es trotzdem – als Abweichung «vor der Prüfung gemacht» (R34). Mit «Womit» (E12) die gescannten
    Quellen: Material wird genommen (bei Nacharbeit nur zusätzliches), ein Betriebsmittel belegt (``services/uses``)."""
    from . import checking, going_out, uses
    locks.xact(db, locks.STEP, order.object_id)
    _work(db, order)
    got = load(db, order)
    _begun(got)
    found = _piece(db, piece)
    unit = found.id if found else None
    why = ds.done_problem(got.steps, got.prog, n, unit, objects.obj_nr(found.object_id) if found else "")
    if why:
        raise Invalid(why[1], field=why[0])
    text = _reason(reason)
    if found is not None:
        missing = ds.scan_problem(_trace(db, found), scanned, text)
        if missing:
            raise Invalid(missing, field="reason")
    given = checking.by_point(answers)
    why = ds.answers_problem(got.steps, n, given, dropped(got.devs), second=False)
    if why:
        raise Invalid(why[1], field=why[0])
    rows = checking.prepare(db, actor, order, got.steps.get(n), found, given, remote_ok=False)
    taken = uses.prepare(db, order, got.steps.get(n), found, used, rework=got.prog.state.get((unit, n)) == "rework")
    going_out.built_in(db, actor, order, found, taken, risk)
    before = ds.early(got.prog, n, unit)
    fact = StepFact(order_id=order.id, step=n, piece_id=unit, kind=ds.DONE,
                    scanned=bool(scanned and found is not None), reason=text, created_by=actor.id)
    db.add(fact)
    db.flush()
    checking.write_answers(db, rows, fact)
    uses.write(db, taken, fact, actor)
    if before:
        db.add(OrderDeviation(order_id=order.id, kind="early", step=n, piece_id=unit, fact_id=fact.id,
                              reason=f"vor der Prüfung von Schritt {', '.join(str(got.steps.place(m)) for m in before)}",
                              created_by=actor.id))
        db.flush()
    checking.block_if_needed(db, actor, order, n, found)
    if load(db, order).prog.at(n):
        tasks.along(db, actor, _task(order, n, got.steps.get(n)))
    return fact


def split(db: Session, order: Order, whole: Piece, part: Piece) -> None:
    """►► **Was am Ganzen geschah, geschah auch am Teil** (``pieces.split``): jedes gültige «erledigt» mit seinen gültigen
    Antworten, seinem «vor der Prüfung» und seinem bestätigten Nachweis steht auch an ihm – mit dem, der es tat, und der Zeit
    von damals. ◄◄ Eigene Zeilen: danach wird jedes für sich berichtigt. Das Material bleibt am Ganzen verbucht."""
    got = load(db, order)
    mine = {i for (u, _), ids in got.prog.passes.items() if u == whole.id for i in ids}
    current = {a.id for a in got.prog.answers.values()}
    note = f"Abgeteilt von {objects.obj_nr(whole.object_id)}"
    for f in sorted((f for f in got.facts if f.id in mine), key=lambda f: f.id):
        copy = StepFact(order_id=order.id, step=f.step, piece_id=part.id, kind=f.kind, scanned=f.scanned,
                        reason=f"{note}: {f.reason}"[:2000] if f.reason else note, created_by=f.created_by,
                        created_at=f.created_at)
        db.add(copy)
        db.flush()
        db.add_all(CheckAnswer(order_id=order.id, fact_id=copy.id, point=a.point, values=list(a.values or []), good=a.good,
                               document_id=a.document_id, image=a.image, remote=a.remote, tool_piece_id=a.tool_piece_id,
                               reason=a.reason, created_by=a.created_by, created_at=a.created_at)
                   for a in got.answers if a.fact_id == f.id and a.id in current)
        db.add_all(OrderDeviation(order_id=order.id, kind=d.kind, step=d.step, piece_id=part.id, fact_id=copy.id,
                                  reason=d.reason, created_by=d.created_by, created_at=d.created_at)
                   for d in got.devs if d.fact_id == f.id and d.kind in ("early", "proof"))
    db.flush()


def _task(order: Order, n: int, step: dict[str, Any]) -> tasks.Task:
    """Die Aufgabe an einem Schritt, so weit «Nehmen» und «Mitmachen» sie brauchen."""
    return tasks.Task(key=key_of(order, n), object_id=order.object_id, part=f"step:{n}",
                      competence=tuple(step.get("who") or []) or None, since=order.created_at)


def skip(db: Session, actor: UserProfile, order: Order, n: int, reason: Any) -> StepFact:
    """►► **«Nicht nötig»** an einem «manchmal»-Schritt (R36) – mit Namen (wer) und Grund, für jedes Stück, das ihn
    noch nicht erledigt hat; zurücknehmbar wie jede Tatsache. Fallen damit Prüfpunkte weg, ist das eine Abweichung,
    die eine zweite Person bestätigt (T8) – bis dahin «wartet auf Bestätigung». ◄◄"""
    locks.xact(db, locks.STEP, order.object_id)
    _work(db, order)
    got = load(db, order)
    _begun(got)
    text = _reason(reason)
    why = ds.skip_problem(got.steps, got.prog, n, text)
    if why:
        raise Invalid(why[1], field=why[0])
    fact = StepFact(order_id=order.id, step=n, kind=ds.SKIPPED, reason=text, created_by=actor.id)
    db.add(fact)
    db.flush()
    live = [j for j, _ in ds.active_checks(got.steps.get(n), dropped(got.devs), n)]
    if live:
        db.add(OrderDeviation(order_id=order.id, kind="skip", step=n, fact_id=fact.id, reason=text,
                              created_by=actor.id))
        db.flush()
    return fact


def undo(db: Session, actor: UserProfile, order: Order, fact_id: int, reason: Any = None) -> StepFact:
    """►► **Zurücknehmen** – eine neue Tatsache, die die alte aufhebt (nie gelöscht). Wer es eben selbst tat, ohne
    Grund (die 5 s «Rückgängig»); sonst mit Grund. Nur, solange danach am selben Stück nichts erledigt ist; was
    jemand anderes geprüft hat, wird berichtigt, nicht zurückgenommen. ◄◄"""
    locks.xact(db, locks.STEP, order.object_id)
    got = load(db, order)
    line, prog, facts = got.steps, got.prog, got.facts
    row = next((f for f in facts if f.id == fact_id), None)
    if row is None:
        raise NotFound("Diesen Eintrag gibt es an diesem Auftrag nicht.")
    from . import checking, removals, uses
    why = (ds.undo_problem(line, prog, _as_facts([row])[0]) or uses.undo_problem(db, row.id)
           or removals.undo_problem(db, row))
    if why is None and row.id in uses.shared(db, order, _as_facts(facts)):
        why = ("Danach ist abgeteilt worden: Das Material steckt im Ganzen und im Teil. Zurücknehmen lässt sich das nicht mehr. "
               "Ist es Ausschuss: verschrotten.")
    from . import finish
    if why is None and row.piece_id is not None and row.piece_id in finish.live_of(db, order):
        why = "Das Stück ist abgeschlossen – zuerst den Schluss zurücknehmen."
    if why:
        raise Conflict(why, code="undo")
    text = _reason(reason)
    seconds = (clock.utcnow() - row.created_at).total_seconds()
    if text is None and ds.undo_needs_reason(row.created_by == actor.id, seconds):
        raise Invalid("Warum zurücknehmen? Ein Satz genügt.", field="reason")
    back = StepFact(order_id=order.id, step=row.step, piece_id=row.piece_id, kind=ds.UNDONE, undoes_id=row.id,
                    reason=text, created_by=actor.id)
    db.add(back)
    db.flush()
    if row.piece_id is not None:
        checking.lift_if_gone(db, actor, order, got, row.step, db.get(Piece, row.piece_id), "zurückgenommen")
    return back


# ─── Die Aufgaben (R49) ─────────────────────────────────────────────────────────────────────────────

def _since(order: Order, n: int, units: list[Optional[int]], got: Loaded) -> datetime:
    """Seit wann der Schritt dran ist: der früheste Zeitpunkt, an dem ein Stück den Schritt davor hinter sich liess
    (sonst das Anlegen des Auftrags) – nie, bevor es ihn gab."""
    facts, prog = got.facts, got.prog
    born = next((d.created_at for d in got.devs if d.kind == "added" and d.step == n), order.created_at)
    before = prog.line.before(n)
    if not before:
        return born
    m = before[-1]
    times = [f.created_at for f in facts if f.step == m and f.id in
             ({prog.done.get((u, m)) for u in units} | {prog.skipped.get(m)})]
    return max(min(times), born) if times else born


def _object_ids(db: Session, profile_ids: set[int]) -> dict[int, int]:
    """``user_profiles.id`` → Objektnummer (für «nie diese Person»)."""
    if not profile_ids:
        return {}
    return {p.id: p.object_id for p in db.query(UserProfile).filter(UserProfile.id.in_(profile_ids))}


#: Ausgenommen ist, woran sicher nichts mehr offen ist – jedes gegriffene Stück abgeschlossen, oder ohne Stücke und
#: ohne Prüfpunkte jeder Schritt mit einem «erledigt» bzw. «nicht nötig». Nur eine Vorauswahl – der Rest
#: wird gerechnet; ohne sie läse jedes Laden jeden Auftrag, den es je gab.
_OPEN = """(
 (EXISTS (SELECT 1 FROM order_pieces p WHERE p.order_id = orders.id)
  AND NOT EXISTS (SELECT 1 FROM order_pieces p WHERE p.order_id = orders.id AND NOT EXISTS (
      SELECT 1 FROM order_finishes e WHERE e.order_id = orders.id AND e.piece_id = p.piece_id AND e.outcome NOT IN ('undone', 'returned')
        AND NOT EXISTS (SELECT 1 FROM order_finishes u WHERE u.order_id = e.order_id AND u.undoes_id = e.id))))
 OR (NOT EXISTS (SELECT 1 FROM order_pieces p WHERE p.order_id = orders.id)
  AND (SELECT count(DISTINCT f.step) FROM step_facts f WHERE f.order_id = orders.id AND f.kind <> 'undone'
        AND NOT EXISTS (SELECT 1 FROM step_facts u WHERE u.undoes_id = f.id))
   >= (SELECT jsonb_array_length(v.content->'steps') FROM versions v WHERE v.id = orders.version_id
        AND v.content->>'steps' NOT LIKE '%"checks": [{%'))) IS NOT TRUE"""


def _tasks(db: Session, staff: list[UserProfile]) -> list[tasks.Task]:
    """►► **Die Aufgaben am Ablauf** – je Auftrag und Schritt EINE, solange ein Stück daran steht (dran oder
    Nacharbeit), für die Fähigkeiten des Schritts; dazu (E11) die zweite Prüfung (nie für wer es gemacht hat), die
    Bestätigung einer Abweichung (nie für wer sie wollte), «verrechnen?» und eine neuere Fassung (Büro). Ein Auftrag
    hinter dem Tor T2 hat keine. ◄◄"""
    from sqlalchemy import and_, exists, or_, text
    from . import checking, offers, planning
    from . import money as beleg
    with_steps = (db.query(Version.id).filter(Version.id == Order.version_id,
                                              Version.content["steps"].astext.notin_(["[]", "null"])).exists())
    with_devs = exists().where(OrderDeviation.order_id == Order.id)
    orders = db.query(Order).filter(or_(and_(with_steps, text(_OPEN)), with_devs), Order.loop_to.is_(None)).all()
    if not orders:
        return []
    ids = [o.id for o in orders]
    beleg.expect(orders)
    all_of = {o.id: load(db, o) for o in orders}
    who = _object_ids(db, {f.created_by for g in all_of.values() for f in g.facts if f.created_by}
                      | {d.created_by for g in all_of.values() for d in g.devs if d.created_by}
                      | {i for g in all_of.values() for d in g.prog.doers.values() for i in d})
    dates = planning.dates_of(db, ids)
    out: list[tasks.Task] = []
    for order in orders:
        got = all_of[order.id]
        if not got.steps and not any(d.kind == "other" for d in got.devs):
            continue
        if got.prog.finished and not got.devs:
            continue
        # «Noch kein Ja» hält das Arbeiten, nicht das Entscheiden: «verrechnen?» hat gerade dann eine Antwort (R86). Storniert oder
        # widerrufen gibt es nichts mehr zu entscheiden.
        if not offers.called_off(db, order):
            out += _deviation_tasks(db, order, got, who)
        if offers.order_lock(db, order):
            continue
        if got.steps and got.begin is None and not got.prog.finished:
            out += _step_tasks(db, order, got, who, staff, dates[order.id])
        found = checking.proposal(db, order, got)
        if found is not None:
            out.append(tasks.Task(key=f"order-version:{order.object_id}:{found.n}", object_id=order.object_id,
                                  part="fassung", competence=competences.BUERO, since=found.created_at))
    return out



def _step_tasks(db: Session, order: Order, got: Loaded, who: dict[int, int],
                staff: list[UserProfile], dates: Optional[dict[int, StepDate]] = None) -> list[tasks.Task]:
    from . import leadtime, planning, proofs
    out: list[tasks.Task] = []
    planned = dates or {}
    for n, step in got.steps.items():
        skills = tuple(step.get("who") or []) or None
        at = got.prog.at(n)
        if at:
            # R47 (E13): wem jede Fähigkeit des Schritts nur ohne gültigen Nachweis bleibt, dem wird sie nicht angeboten.
            out.append(tasks.Task(key=key_of(order, n), object_id=order.object_id, part=f"step:{n}",
                                  competence=skills, name=str(step.get("what") or "") or None, since=planning.since_of(order, n, _since(order, n, at, got),
                                                          planned.get(n)),
                                  timing=leadtime.timing(db, order, got, planned.get(n)),
                                  not_for=proofs.unfit(db, order, skills or (), staff)))
        waiting = got.prog.checking(n)
        if waiting:
            # Nie für wer an JEDEM wartenden Stück selbst Hand anlegte (an einem anderen darf er prüfen).
            everywhere = set.intersection(*[got.prog.doers.get((u, n), set()) for u in waiting])
            since = min(f.created_at for f in got.facts if f.id in {got.prog.done[(u, n)] for u in waiting})
            out.append(tasks.Task(key=check_key_of(order, n), object_id=order.object_id, part=f"step:{n}",
                                  competence=skills, name=str(step.get("what") or "") or None, since=since, second=True,
                                  not_for=tuple(who[i] for i in everywhere if i in who)))
    return out


def _deviation_tasks(db: Session, order: Order, got: Loaded, who: dict[int, int]) -> list[tasks.Task]:
    from . import checking
    out: list[tasks.Task] = []
    billed = decided(got.devs, "bill")
    for d in got.devs:
        if checking.open_confirm(got, d):
            step = got.steps.get(d.step)
            asked = checking.requester(db, d)
            out.append(tasks.Task(key=f"deviation:{d.id}", object_id=order.object_id, part=f"step:{d.step}" if d.step else "abweichungen",
                                  competence=tuple(step.get("who") or []) or None, since=d.created_at, second=True,
                                  name=str(step.get("what") or "") or None,
                                  not_for=(who[asked],) if asked in who else ()))
        elif d.id not in billed and checking.may_answer(db, order, got, d):
            out.append(tasks.Task(key=f"deviation-bill:{d.id}", object_id=order.object_id, part="abweichungen",
                                  competence=competences.BUERO, since=d.created_at))
    return out


def check_key_of(order: Order, n: int) -> str:
    """Der Schlüssel der zweiten Prüfung an einem Schritt (T3) – je Auftrag und Schritt EINE."""
    return f"check:{order.object_id}:{n}"


tasks.source(lambda db, staff, now: _tasks(db, staff))


# ─── Die Ansicht ────────────────────────────────────────────────────────────────────────────────────

class Crew:
    """Wer an diesem Auftrag dran ist – einmal gelesen für alle Schritte (``holders`` = Schlüssel → Personen, die
    früheste zuerst)."""

    def __init__(self, db: Session, order: Order):
        self.staff = {p.object_id: p for p in tasks.staff_of(db)}
        self.holders: dict[str, list[int]] = {}
        for r in db.query(TaskFocus).filter(
                TaskFocus.task_key.like(f"step:{order.object_id}:%") | TaskFocus.task_key.like(f"check:{order.object_id}:%")
                ).order_by(TaskFocus.since, TaskFocus.person_object_id):
            if r.person_object_id in self.staff:
                self.holders.setdefault(r.task_key, []).append(r.person_object_id)

    def out(self, db: Session, actor: UserProfile, task: tasks.Task) -> StepTaskOut:
        has = self.holders.get(task.key, [])
        offered, join = tasks.stand(db, actor, task, has, self.staff)
        return StepTaskOut(key=task.key, holders=has,
                           holder_names=[people.name(self.staff[h]) or "" for h in has if h != actor.object_id],
                           mine=actor.object_id in has, offered=offered, join=join)


def _join_note(actor: UserProfile, crew: Crew, got: Loaded, n: int, step: dict[str, Any], has: list[int]) -> Optional[str]:
    """Wer mitmacht, prüft nur allein und mit Grund (T3) – gesagt, bevor man es tut; bliebe niemand sonst, auch das."""
    if not any(c.get("by") == "other" for _, c in ds.active_checks(step, dropped(got.devs), n)):
        return None
    out = "Wer mitmacht, prüft diesen Schritt nur noch allein und mit Grund."
    task = tasks.Task(key="", object_id=0, part="", competence=tuple(step.get("who") or []) or None,
                      since=clock.utcnow(), second=True)
    if not any(tasks.may(p, task) for nr, p in crew.staff.items() if nr not in has and nr != actor.object_id):
        out += " Danach bleibt niemand anderes zum Prüfen."
    return out


def _facts_out(db: Session, actor: UserProfile, line: ds.Line, prog: ds.Progress,
               order: Order, facts: list[StepFact], pieces_by_id: dict[int, Piece]) -> list[FactOut]:
    from . import uses
    shared = uses.shared(db, order, _as_facts(facts))
    who = names(db, {f.created_by for f in facts if f.created_by})
    undone = {f.undoes_id: f for f in facts if f.kind == ds.UNDONE}
    taken = uses.fact_uses(db, [f for f in facts if f.kind == ds.DONE], line)
    now = clock.utcnow()
    out: list[FactOut] = []
    for f in reversed(facts):
        if f.kind == ds.UNDONE:
            continue
        back = undone.get(f.id)
        blocked = back is not None or f.id in shared or ds.undo_problem(line, prog, _as_facts([f])[0]) is not None
        own = f.created_by == actor.id
        piece = pieces_by_id.get(f.piece_id) if f.piece_id else None
        out.append(FactOut(
            id=f.id, step=f.step, what=str(line.get(f.step).get("what") or ""),
            piece=piece.object_id if piece else None, kind=f.kind, scanned=f.scanned, reason=f.reason,
            by=who.get(f.created_by), mine=own, at=f.created_at, may_undo=not blocked,
            undo_needs_reason=ds.undo_needs_reason(own, (now - f.created_at).total_seconds()),
            undone_by=who.get(back.created_by) if back else None, undone_reason=back.reason if back else None,
            uses=taken.get(f.id, [])))
    return out


def _answers_out(db: Session, actor: UserProfile, got: Loaded) -> list[AnswerOut]:
    """Die Antworten im Protokoll, die jüngste zuerst – mit Soll, wer, am Foto, Prüfmittel, Berichtigung."""
    from ..domain import checks as dc
    from . import checking
    who = names(db, {a.created_by for a in got.answers if a.created_by})
    facts = {f.id: f for f in got.facts}
    live_ids = {a.id for a in got.prog.answers.values()}
    docs = _object_numbers(db, "documents", {a.document_id for a in got.answers if a.document_id})
    tools = _object_numbers(db, "pieces", {a.tool_piece_id for a in got.answers if a.tool_piece_id})
    out: list[AnswerOut] = []
    for a in reversed(got.answers):
        fact = facts.get(a.fact_id)
        step = got.steps.get(fact.step if fact else None)
        points = dc.of_step(step)
        check = points[a.point] if a.point < len(points) else {}
        second = check.get("by") == "other"
        current = a.id in live_ids and fact is not None and got.prog.done.get((fact.piece_id, fact.step)) == fact.id
        may = current and (not second or checking.skilled(actor, step))
        doers = got.prog.doers.get((fact.piece_id, fact.step), set()) if fact else set()
        out.append(AnswerOut(
            id=a.id, fact=a.fact_id, point=a.point, ask=str(check.get("ask") or ""), form=str(check.get("form") or ""),
            values=list(a.values or []), soll=dc.soll_text(check) if check else None, good=a.good,
            document=docs.get(a.document_id), image=a.image, remote=a.remote, tool=tools.get(a.tool_piece_id),
            by=who.get(a.created_by), at=a.created_at, second=second, alone=checking.alone(check, a, doers), corrects=a.corrects_id, reason=a.reason,
            replaced=a.id not in live_ids, may_correct=bool(may)))
    return out


def _object_numbers(db: Session, table: str, ids: set[int]) -> dict[int, int]:
    from ..models import Document
    model = Document if table == "documents" else Piece
    return {r.id: r.object_id for r in db.query(model).filter(model.id.in_(ids))} if ids else {}


def _deviations_out(db: Session, actor: UserProfile, order: Order, got: Loaded, pieces_by_id: dict[int, Piece]) -> list[DeviationOut]:
    """Die Abweichungen, die jüngste zuerst – mit Bestätigung (T8) und «verrechnen?» (R38)."""
    from ..domain import going_out, policy
    from ..models import VoucherLine
    from . import checking, offers
    over = offers.called_off(db, order) is not None
    shown = [d for d in got.devs if d.kind not in ("confirm", "withdraw", "bill", "included")]
    confirms, bills, backs = (decided(got.devs, k) for k in ("confirm", "bill", "withdraw"))
    who = names(db, {d.created_by for d in got.devs if d.created_by})
    out: list[DeviationOut] = []
    for d in reversed(shown):
        step = got.steps.get(d.step)
        back = backs.get(d.id)
        needs = d.kind in ("drop", "skip") and back is None and not over
        void = d.kind == "skip" and got.prog.skipped.get(d.step) != d.fact_id and d.id not in confirms
        why = checking.confirm_problem(db, actor, got, d) if needs and not void and d.id not in confirms else None
        line = db.get(VoucherLine, bills[d.id].voucher_line_id) if d.id in bills else None
        piece = pieces_by_id.get(d.piece_id) if d.piece_id else None
        points = step.get("checks") or []
        out.append(DeviationOut(
            id=d.id, kind=d.kind, step=d.step, point=d.point, piece=piece.object_id if piece else None,
            what=str(points[d.point].get("ask")) if d.point is not None and d.point < len(points)
            else (str(step.get("what")) if step else None),
            reason=(d.reason or "").removeprefix(going_out.MARK) or None, unchecked=(d.reason or "").startswith(going_out.MARK),
            money=d.money, by=who.get(d.created_by), at=d.created_at,
            needs_confirm=needs and not void, confirmed_by=who.get(confirms[d.id].created_by) if d.id in confirms
            else None, may_confirm=needs and not void and d.id not in confirms and why is None,
            confirm_problem=why if needs and not void and d.id not in confirms else None,
            billed=(f"{line.text} | {'Kulanz' if not line.price else 'verrechnet'}" if line else None),
            may_bill=d.id not in bills and policy.may(actor, "money.payment") and checking.may_answer(db, order, got, d),
            unbilled=None if over or d.id in bills else checking.unbilled(db, order, got, d),
            void=void, may_withdraw=checking.withdraw_problem(actor, got, d) is None,
            withdrawn_by=who.get(back.created_by) if back else None, withdrawn_reason=back.reason if back else None))
    return out


def _proposal_out(db: Session, actor: UserProfile, order: Order, got: Loaded) -> Optional[VersionProposalOut]:
    from ..domain import checks as dc
    from . import checking
    found = checking.proposal(db, order, got)
    if found is None:
        return None
    why = checking.adopt_problem(got, found)
    return VersionProposalOut(version_nr=objects.version_nr(found.thing_object_id, found.n), name=found.name,
                       reason=found.reason, checks_changed=dc.changed(dict(got.version.content or {}),
                                                                      dict(found.content or {})),
                       documents_only=checking.only_documents(got, found), may_adopt=why is None, adopt_problem=why)


def _hours(db: Session, actor: UserProfile, order: Order) -> list[HoursOut]:
    """Stunden je Person an diesem Auftrag (R50) – der Admin sieht alle, jede andere Person nur ihre eigenen."""
    from ..domain import policy
    from . import orders, task_time
    got = task_time.of_objects(db, {order.object_id} | orders.below(db, order.object_id))
    if not policy.may(actor, "overview"):
        got = {k: v for k, v in got.items() if k == actor.object_id}
    who = {p.object_id: people.name(p) or "" for p in
           db.query(UserProfile).filter(UserProfile.object_id.in_(set(got)))} if got else {}
    return [HoursOut(person=k, name=who.get(k, ""), minutes=v) for k, v in sorted(got.items(), key=lambda x: -x[1])]


def _limits(check: dict[str, Any]) -> dict[str, Any]:
    """Wogegen die Eingabe schon beim Tippen sagt, was ein «nicht gut» heisst – dieselben Grenzen wie ``judge``."""
    from ..domain import checks as dc
    low, high = dc.bounds(check) or (None, None)
    return {"expect": check.get("expect") if check.get("form") == "yesno" else None,
            "low": None if low is None else str(low), "high": None if high is None else str(high)}


def _points_out(step: dict[str, Any], n: int, got: Loaded) -> list[PointOut]:
    from ..domain import checks as dc
    gone = dropped(got.devs)
    wanted = asked(got.devs)
    return [PointOut(j=j, ask=str(c.get("ask") or ""), form=str(c.get("form") or ""), by=str(c.get("by") or ""),
                     soll=dc.soll_text(c), unit=c.get("unit"), photo_ok=bool(c.get("photo_ok")),
                     sample=c.get("sample"), if_bad=c.get("if_bad"), rework_max=c.get("rework_max"),
                     dropped=(n, j) in gone, drop_waiting=(n, j) in wanted and (n, j) not in gone,
                     **_limits(c))
            for j, c in enumerate(dc.of_step(step))]


def _unit_out(actor: UserProfile, got: Loaded, n: int, u: Optional[int], rows: dict[int, Piece],
              lock: Optional[str]) -> UnitOut:
    from . import checking
    st = got.prog.state[(u, n)]
    finding = got.prog.findings.get((u, n))
    rework = None
    if st == "rework" and finding is not None:
        check = (got.steps.get(n).get("checks") or [])[finding.point]
        rework = f"Nacharbeit {finding.passes} von {int(check.get('rework_max') or 0)}"
    alone = st == "check" and actor.id in got.prog.doers.get((u, n), set())
    why = checking.check_problem(actor, got.steps.get(n), got.prog, n, u) if st == "check" else None
    able = st == "check" and (why is None or alone and checking.skilled(actor, got.steps.get(n)))
    may_do = not lock and ds.done_problem(got.steps, got.prog, n, u) is None
    return UnitOut(piece=rows[u].object_id if u is not None else None, state=st, rework=rework, may_do=may_do,
                   passes=len(got.prog.passes.get((u, n), [])),
                   early=ds.early_note(got.steps, got.prog, n, u) if may_do else None,
                   may_check=able, check_alone=able and alone, check_problem=str(why) if why else None)


def _step_out(db: Session, actor: UserProfile, order: Order, got: Loaded, n: int, step: dict[str, Any],
              rows: dict[int, Piece],
              lock: Optional[str], crew: Crew, papers: dict[int, StepDocumentOut]) -> OrderStepOut:
    skills = tuple(step.get("who") or []) or None
    task = check_task = None
    if not lock and got.prog.at(n):
        task = crew.out(db, actor, _task(order, n, step))
        if task.join:
            task.join_note = _join_note(actor, crew, got, n, step, task.holders)
    waiting = got.prog.checking(n)
    if not lock and waiting:
        everywhere = set.intersection(*[got.prog.doers.get((u, n), set()) for u in waiting])
        mine = (actor.object_id,) if actor.id in everywhere else ()
        check_task = crew.out(db, actor, tasks.Task(key=check_key_of(order, n), object_id=order.object_id,
                                                 part=f"step:{n}", competence=skills, since=order.created_at,
                                                 second=True, not_for=mine))
    from . import uses
    return OrderStepOut(
        n=n, place=got.steps.place(n), what=str(step.get("what") or ""), text=step.get("text"), who=list(step.get("who") or []),
        where=step.get("where"), sometimes=step.get("sometimes"), documents=[papers[d] for d in step.get("documents") or []],
        units=[_unit_out(actor, got, n, u, rows, lock) for u in got.prog.units if got.begin is None and (u, n) not in got.prog.never],
        task=task, check_task=check_task,
        may_skip=not lock and ds.skip_problem(got.steps, got.prog, n, "x") is None,
        checks=_points_out(step, n, got),
        uses=uses.plans(db, order, step, *((0, 0) if lock else (len(got.prog.todo(n)), len(got.prog.needs(n))))))


def view(db: Session, actor: UserProfile, order: Order) -> StepsOut:
    """►►► **Der Ablauf, wie man ihn sieht** – je Schritt der Stand je Stück, die Prüfpunkte und Aufgaben, das
    Protokoll mit Antworten und Abweichungen (das jüngste zuerst), wie weit, das Schloss von T2, die Stunden und eine
    neuere Fassung. ◄◄◄"""
    from . import leadtime, offers, orders, step_added, step_documents, uses
    got = load(db, order)
    content = dict(got.version.content or {}) if got.version is not None and not got.bare else {}
    unit_ids = [u for u in got.prog.units if u is not None]
    rows = piece_rows(db, unit_ids + [f.piece_id for f in got.facts if f.piece_id]
                      + [d.piece_id for d in got.devs if d.piece_id])
    lock = offers.order_lock(db, order) or (got.begin if got.steps else None)
    crew = Crew(db, order)
    papers, models = step_documents.shown(db, got.steps.steps, [rows[i] for i in unit_ids])
    out_steps = [_step_out(db, actor, order, got, n, step, rows, lock, crew, papers)
                 for n, step in got.steps.items()]
    done_n, total = got.prog.count()
    trace = traces(db, {i: rows[i] for i in unit_ids})
    counts = piece_counts(db, [rows[i] for i in unit_ids])
    return StepsOut(
        start=tpl.start_pieces(content), may_make=orders.make_problem(db, order, got) is None,
        steps=out_steps, models=models, **step_added.shown(db, order, got),
        pieces=[PieceUnitOut(object_id=rows[i].object_id, article=rows[i].article_object_id,
                             version=rows[i].version_n, trace=trace.get(i), count=counts[i],
                             **_release(db, actor, rows[i], i in got.prog.barred)) for i in unit_ids], lost=_lost(db, order, got), outs=_outs(db, order, got),
        facts=_facts_out(db, actor, got.steps, got.prog, order, got.facts, rows),
        finished=bool(got.steps) and got.begin is None and got.prog.finished, done=done_n, total=total, lock=lock,
        blocked=sum(1 for u in got.prog.units if got.prog.blocked(u)),
        hours=_hours(db, actor, order), answers=_answers_out(db, actor, got),
        deviations=_deviations_out(db, actor, order, got, rows), proposal=_proposal_out(db, actor, order, got),
        version_nr=objects.version_nr(got.version.thing_object_id, got.version.n) if got.version else None,
        material=uses.material(db, actor, order), next_day=leadtime.next_day(db, order, got) if got.steps else None)


# ─── Für die Ansicht ────────────────────────────────────────────────────────────────────────────────

def _release(db: Session, actor: UserProfile, piece: Piece, barred: bool) -> dict[str, Any]:
    """Warum ``actor`` die Sperre dieses Stücks nicht aufhebt, und ob nur noch die zweite Person fehlt."""
    from . import piece_release
    held = piece_release.hold(db, piece) if barred else None
    if held is None or not piece_release.safety(db, piece) and not piece_release.recalls(db, piece, held):
        return {}
    return {"release_problem": piece_release.lift_problem(db, actor, piece, held),
            "release_waits": piece_release.gone(db, piece, held)}


def _lost(db: Session, order: Order, got: Loaded) -> list[LostOut]:
    """Gesperrte Stücke und der Ausschuss dieses Auftrags, der Reihe nach – mit Grund und Name der Marke, die gilt."""
    from . import pieces
    ids = got.prog.barred | {p for _, p in pieces.scrapped_in(db, [order.id])}
    found = [(p, m) for p in piece_rows(db, sorted(ids)).values() if (m := pieces.mark_of(db, p)) is not None
             and m.kind in ("blocked", "scrapped")]
    who = names(db, {m.created_by for _, m in found if m.created_by})
    ids = [p.id for p, _ in found]
    prog = _progress(got.steps, ids, got.facts, got.answers, got.devs, {}, set(ids), over={p.id: m.created_at for p, m in found})
    at = {i: next((n for n in mine if prog.state[(i, n)] not in ds.PASSED), next(reversed(mine), None))
          for i in ids for mine in (prog.line_of(i).numbers,)}
    counts = piece_counts(db, [p for p, _ in found])
    return [LostOut(piece=p.object_id, kind=m.kind, step=at[p.id], count=counts[p.id], reason=m.reason.removeprefix(f"Auftrag {objects.obj_nr(order.object_id)}: "),
                    by=who.get(m.created_by), at=m.created_at)
            for p, m in sorted(found, key=lambda x: x[1].id)]


def _outs(db: Session, order: Order, got: Loaded) -> list[LostOut]:
    """►► **Von Hand mit Grund hinaus**, solange das Stück in diesem Auftrag war ◄◄ (``going_out``). Was am Stück selbst lag, steht
    schon als Abweichung da und kommt nicht zweimal."""
    from ..domain import going_out
    from ..models import OrderPiece, PieceMove
    def why(text: Optional[str]) -> str:
        return (text or "").split(" Dagegen sprach: ")[0]
    noted = {(d.piece_id, why(d.reason)) for d in got.devs}
    rows = (db.query(PieceMove, Piece.object_id).join(Piece, Piece.id == PieceMove.piece_id).join(OrderPiece, OrderPiece.piece_id == Piece.id)
            .filter(OrderPiece.order_id == order.id, PieceMove.created_at >= OrderPiece.created_at,
                    OrderPiece.released_at.is_(None) | (PieceMove.created_at <= OrderPiece.released_at),
                    PieceMove.reason.startswith(going_out.MARK, autoescape=True)).order_by(PieceMove.id).all())
    who = names(db, {m.created_by for m, _ in rows if m.created_by})
    return [LostOut(piece=nr, kind="out", reason=m.reason.removeprefix(going_out.MARK), by=who.get(m.created_by), at=m.created_at)
            for m, nr in rows if (m.piece_id, why(m.reason)) not in noted]


def names(db: Session, profile_ids: set[int]) -> dict[int, str]:
    """``user_profiles.id`` → Name (wer erledigte)."""
    if not profile_ids:
        return {}
    return {p.id: people.name(p) for p in db.query(UserProfile).filter(UserProfile.id.in_(profile_ids))}


def piece_rows(db: Session, ids: list[int]) -> dict[int, Piece]:
    return {p.id: p for p in db.query(Piece).filter(Piece.id.in_(ids))} if ids else {}


def piece_counts(db: Session, rows: list[Piece]) -> dict[int, int]:
    """►► **Wie viele es sind** ◄◄ – eine Packung zu 100 Stk zählt 100, alles andere als ein Stück (eine Stange zu 6 m ist eine)."""
    from . import pieces, versions
    left = pieces.left_whole(db, rows)
    units = {k: ((v.content or {}).get("unit") if (v := versions.by_n(db, *k)) is not None else None)
             for k in {(p.article_object_id, p.version_n) for p in rows}}
    return {p.id: int(left[p.id]) if left[p.id] >= 1 and left[p.id] == int(left[p.id])
            and units[(p.article_object_id, p.version_n)] == "Stk" else 1 for p in rows}


def traces(db: Session, rows: dict[int, Piece]) -> dict[int, Optional[str]]:
    """Die Rückverfolgung je Stück (für «ohne Scan» in der Oberfläche)."""
    return {i: _trace(db, p) for i, p in rows.items()}
