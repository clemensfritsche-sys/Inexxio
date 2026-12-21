"""►►► **Die Schritte eines Auftrags – EINE Stelle** (Neubau E10a; R10, R28, R29, R36, R44, R49, R57). ◄◄◄

Ein Auftrag läuft nach der Fassung seiner Vorlage: Start · Schritte · Schluss. Hier stehen die Schritte – der Stand je
Stück (abgeleitet in ``domain/steps``), das **eine Verb** «‹Schritt› erledigen» (``done``), «nicht nötig» an einem
«manchmal»-Schritt (``skip``), Zurücknehmen (``undo``) und die **Aufgaben** je Auftrag und Schritt (``_tasks``,
angemeldet bei ``tasks.SOURCES``): wer eine der Fähigkeiten des Schritts hat, sieht sie, solange ein Stück daran
steht und das Tor T2 «Geld vorher» offen ist.

Gespeichert werden nur Tatsachen (``step_facts``, append-only) unter ``locks.STEP`` je Auftrag – zwei gleichzeitige
Tipps auf dasselbe Stück ergeben nie zwei «erledigt».
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import steps as ds
from ..domain import template as tpl
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import Order, OrderPiece, Piece, StepFact, TaskFocus, UserProfile, Version
from ..schemas.step import (FactOut, HoursOut, PieceUnitOut, OrderStepOut, StepsOut, StepTaskOut,
                            UnitOut)
from . import objects, people, tasks

#: Der Schlüssel einer Aufgabe an einem Schritt – je Auftrag und Schritt EINE (die Stücke stehen darin).
KEY = "step:{order}:{n}"


def key_of(order: Order, n: int) -> str:
    return KEY.format(order=order.object_id, n=n)


def steps_of(db: Session, order: Order) -> list[dict[str, Any]]:
    """Die Schritte der Fassung, nach der der Auftrag läuft (R24: fest seit dem Anlegen)."""
    version = db.get(Version, order.version_id)
    return tpl.steps(dict(version.content or {})) if version is not None else []


def _facts(db: Session, order_ids: list[int]) -> dict[int, list[StepFact]]:
    out: dict[int, list[StepFact]] = {i: [] for i in order_ids}
    if order_ids:
        for f in db.query(StepFact).filter(StepFact.order_id.in_(order_ids)).order_by(StepFact.id):
            out[f.order_id].append(f)
    return out


def _as_facts(rows: list[StepFact]) -> list[ds.Fact]:
    return [ds.Fact(id=f.id, step=f.step, piece=f.piece_id, kind=f.kind, undoes=f.undoes_id) for f in rows]


def _units(db: Session, order_ids: list[int]) -> dict[int, list[int]]:
    """Die Stücke je Auftrag (``pieces.id``), die gerade darin stecken – in der Reihenfolge, in der sie kamen."""
    out: dict[int, list[int]] = {i: [] for i in order_ids}
    if order_ids:
        for op in (db.query(OrderPiece).filter(OrderPiece.order_id.in_(order_ids), OrderPiece.released_at.is_(None))
                   .order_by(OrderPiece.id)):
            out[op.order_id].append(op.piece_id)
    return out


def state(db: Session, order: Order) -> tuple[list[dict[str, Any]], ds.Progress, list[StepFact]]:
    """►► **Der Stand eines Auftrags** – die Schritte, der Stand je Stück, die Tatsachen. ◄◄"""
    steps = steps_of(db, order)
    facts = _facts(db, [order.id])[order.id]
    return steps, ds.progress(len(steps), _units(db, [order.id])[order.id], _as_facts(facts)), facts


def finished(db: Session, order: Order) -> bool:
    """R44: jeder Schritt jedes Stücks erledigt oder «nicht nötig» (ohne Schritte: nichts zu tun)."""
    return state(db, order)[1].finished


# ─── Das Tor T2 und die Rückverfolgung ──────────────────────────────────────────────────────────────

def _work(db: Session, order: Order) -> None:
    """Tor T2 «Geld vorher» (R45) – und ein stornierter Auftrag arbeitet nicht mehr."""
    from . import offers
    lock = offers.order_lock(db, order)
    if lock:
        raise Conflict(lock, code="gate_T2")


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
         reason: Any = None) -> StepFact:
    """►►► **«‹Schritt› erledigen»** – das eine Verb (R29, ohne Prüfpunkte ein Tipp). ◄◄◄ Je Stück der Reihe nach
    (R28); am Auftrag ohne Stück einmal. Ohne Scan nachgetragen trägt einen Grund (R10, R57)."""
    locks.xact(db, locks.STEP, order.object_id)
    _work(db, order)
    steps, prog, _ = state(db, order)
    found = _piece(db, piece)
    why = ds.done_problem(steps, prog, n, found.id if found else None,
                          objects.obj_nr(found.object_id) if found else "")
    if why:
        raise Invalid(why[1], field=why[0])
    text = _reason(reason)
    if found is not None:
        missing = ds.scan_problem(_trace(db, found), scanned, text)
        if missing:
            raise Invalid(missing, field="reason")
    fact = StepFact(order_id=order.id, step=n, piece_id=found.id if found else None, kind=ds.DONE,
                    scanned=bool(scanned and found is not None), reason=text, created_by=actor.id)
    db.add(fact)
    db.flush()
    return fact


def skip(db: Session, actor: UserProfile, order: Order, n: int, reason: Any) -> StepFact:
    """►► **«Nicht nötig»** an einem «manchmal»-Schritt (R36) – mit Namen (wer) und Grund, für jedes Stück, das ihn
    noch nicht erledigt hat; zurücknehmbar wie jede Tatsache. ◄◄"""
    locks.xact(db, locks.STEP, order.object_id)
    _work(db, order)
    steps, prog, _ = state(db, order)
    text = _reason(reason)
    why = ds.skip_problem(steps, prog, n, text)
    if why:
        raise Invalid(why[1], field=why[0])
    fact = StepFact(order_id=order.id, step=n, kind=ds.SKIPPED, reason=text, created_by=actor.id)
    db.add(fact)
    db.flush()
    return fact


def undo(db: Session, actor: UserProfile, order: Order, fact_id: int, reason: Any = None) -> StepFact:
    """►► **Zurücknehmen** – eine neue Tatsache, die die alte aufhebt (nie gelöscht). Wer es eben selbst tat, ohne
    Grund (die 5 s «Rückgängig»); sonst mit Grund. Nur, solange danach am selben Stück nichts erledigt ist. ◄◄"""
    locks.xact(db, locks.STEP, order.object_id)
    steps, prog, facts = state(db, order)
    row = next((f for f in facts if f.id == fact_id), None)
    if row is None:
        raise NotFound("Diesen Eintrag gibt es an diesem Auftrag nicht.")
    why = ds.undo_problem(steps, prog, _as_facts([row])[0])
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
    return back


# ─── Die Aufgaben (R49) ─────────────────────────────────────────────────────────────────────────────

def _since(order: Order, n: int, units: list[Optional[int]], facts: list[StepFact], prog: ds.Progress) -> datetime:
    """Seit wann der Schritt dran ist: der früheste Zeitpunkt, an dem ein Stück den Schritt davor hinter sich liess
    (sonst das Anlegen des Auftrags)."""
    if n == 1:
        return order.created_at
    times = [f.created_at for f in facts if f.step == n - 1 and f.id in
             ({prog.done.get((u, n - 1)) for u in units} | {prog.skipped.get(n - 1)})]
    return min(times) if times else order.created_at


def _tasks(db: Session) -> list[tasks.Task]:
    """►► **Je Auftrag und Schritt EINE Aufgabe**, solange ein Stück daran steht (die Stücke stehen am Schritt) –
    für die Fähigkeiten des Schritts (eine genügt), ab dem Datum, an dem der Schritt dran ist. Ein Auftrag hinter dem
    Tor T2 hat keine. ◄◄"""
    from . import offers
    rows = (db.query(Order, Version).join(Version, Version.id == Order.version_id)
            .filter(Version.content["steps"].astext.notin_(["[]", "null"])).all())
    if not rows:
        return []
    ids = [o.id for o, _ in rows]
    facts, units = _facts(db, ids), _units(db, ids)
    out: list[tasks.Task] = []
    for order, version in rows:
        steps = tpl.steps(dict(version.content or {}))
        prog = ds.progress(len(steps), units[order.id], _as_facts(facts[order.id]))
        if not steps or prog.finished or offers.order_lock(db, order):
            continue
        for n, step in enumerate(steps, start=1):
            at = prog.at(n)
            if at:
                out.append(tasks.Task(key=key_of(order, n), object_id=order.object_id, part=f"step:{n}",
                                      competence=tuple(step.get("who") or []) or None,
                                      since=_since(order, n, at, facts[order.id], prog)))
    return out


tasks.source(lambda db, staff, now: _tasks(db))


# ─── Die Ansicht ────────────────────────────────────────────────────────────────────────────────────

def _task_out(db: Session, actor: UserProfile, order: Order, n: int, step: dict[str, Any],
              holders: dict[str, int], names_of: dict[int, str]) -> StepTaskOut:
    key = key_of(order, n)
    holder = holders.get(key)
    task = tasks.Task(key=key, object_id=order.object_id, part=f"step:{n}",
                      competence=tuple(step.get("who") or []) or None, since=order.created_at)
    return StepTaskOut(key=key, holder=holder, holder_name=names_of.get(holder) if holder else None,
                       mine=holder == actor.object_id, offered=holder is None and tasks.may(actor, task))


def _facts_out(db: Session, actor: UserProfile, steps: list[dict[str, Any]], prog: ds.Progress,
               facts: list[StepFact], pieces_by_id: dict[int, Piece]) -> list[FactOut]:
    who = names(db, {f.created_by for f in facts if f.created_by})
    undone = {f.undoes_id: f for f in facts if f.kind == ds.UNDONE}
    now = clock.utcnow()
    out: list[FactOut] = []
    for f in reversed(facts):
        if f.kind == ds.UNDONE:
            continue
        back = undone.get(f.id)
        blocked = back is not None or ds.undo_problem(steps, prog, _as_facts([f])[0]) is not None
        own = f.created_by == actor.id
        piece = pieces_by_id.get(f.piece_id) if f.piece_id else None
        out.append(FactOut(
            id=f.id, step=f.step, what=str(steps[f.step - 1].get("what") or "") if f.step <= len(steps) else "",
            piece=piece.object_id if piece else None, kind=f.kind, scanned=f.scanned, reason=f.reason,
            by=who.get(f.created_by), mine=own, at=f.created_at, may_undo=not blocked,
            undo_needs_reason=ds.undo_needs_reason(own, (now - f.created_at).total_seconds()),
            undone_by=who.get(back.created_by) if back else None, undone_reason=back.reason if back else None))
    return out


def _hours(db: Session, actor: UserProfile, order: Order) -> list[HoursOut]:
    """Stunden je Person an diesem Auftrag (R50) – der Admin sieht alle, jede andere Person nur ihre eigenen."""
    from ..domain import policy
    from . import task_time
    got = task_time.of_object(db, order.object_id)
    if not policy.may(actor, "overview"):
        got = {k: v for k, v in got.items() if k == actor.object_id}
    who = {p.object_id: people.name(p) or "" for p in
           db.query(UserProfile).filter(UserProfile.object_id.in_(set(got)))} if got else {}
    return [HoursOut(person=k, name=who.get(k, ""), minutes=v) for k, v in sorted(got.items(), key=lambda x: -x[1])]


def view(db: Session, actor: UserProfile, order: Order) -> StepsOut:
    """►►► **Der Ablauf, wie man ihn sieht** – je Schritt der Stand je Stück und die Aufgabe, das Protokoll (das
    jüngste zuerst), wie weit, das Schloss von T2 und die Stunden. ◄◄◄"""
    from . import offers
    version = db.get(Version, order.version_id)
    content = dict(version.content or {}) if version is not None else {}
    steps, prog, facts = state(db, order)
    unit_ids = [u for u in prog.units if u is not None]
    rows = piece_rows(db, unit_ids + [f.piece_id for f in facts if f.piece_id])
    lock = offers.order_lock(db, order)
    holders = {r.task_key: r.person_object_id for r in db.query(TaskFocus)
               .filter(TaskFocus.task_key.like(f"step:{order.object_id}:%"))}
    names_of = {p.object_id: people.name(p) or "" for p in
                db.query(UserProfile).filter(UserProfile.object_id.in_(set(holders.values())))} if holders else {}
    out_steps: list[OrderStepOut] = []
    for n, step in enumerate(steps, start=1):
        units = [UnitOut(piece=rows[u].object_id if u is not None else None, state=prog.state[(u, n)])
                 for u in prog.units]
        task = (_task_out(db, actor, order, n, step, holders, names_of)
                if prog.at(n) and not lock else None)
        out_steps.append(OrderStepOut(
            n=n, what=str(step.get("what") or ""), text=step.get("text"), who=list(step.get("who") or []),
            where=step.get("where"), sometimes=step.get("sometimes"), documents=list(step.get("documents") or []),
            units=units, task=task, may_skip=not lock and ds.skip_problem(steps, prog, n, "x") is None))
    done_n, total = prog.count()
    trace = traces(db, {i: rows[i] for i in unit_ids})
    return StepsOut(
        start=tpl.start_pieces(content), steps=out_steps,
        pieces=[PieceUnitOut(object_id=rows[i].object_id, article=rows[i].article_object_id,
                             version=rows[i].version_n, trace=trace.get(i)) for i in unit_ids],
        facts=_facts_out(db, actor, steps, prog, facts, rows), finished=bool(steps) and prog.finished,
        done=done_n, total=total, lock=lock, hours=_hours(db, actor, order))


# ─── Für die Ansicht ────────────────────────────────────────────────────────────────────────────────

def names(db: Session, profile_ids: set[int]) -> dict[int, str]:
    """``user_profiles.id`` → Name (wer erledigte)."""
    if not profile_ids:
        return {}
    return {p.id: people.name(p) for p in db.query(UserProfile).filter(UserProfile.id.in_(profile_ids))}


def piece_rows(db: Session, ids: list[int]) -> dict[int, Piece]:
    return {p.id: p for p in db.query(Piece).filter(Piece.id.in_(ids))} if ids else {}


def traces(db: Session, rows: dict[int, Piece]) -> dict[int, Optional[str]]:
    """Die Rückverfolgung je Stück (für «ohne Scan» in der Oberfläche)."""
    return {i: _trace(db, p) for i, p in rows.items()}
