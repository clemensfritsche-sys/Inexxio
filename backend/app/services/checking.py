"""►►► **Prüfen im Auftrag – EINE Stelle** (Neubau E11; R29–R38, Tore T3, T4, T8; R24). ◄◄◄

Der Stand bleibt in ``services/steps`` (``load``); hier stehen die Handlungen rund um die Prüfpunkte:

* **Antworten** (``write_answers``) – je «erledigt» und Prüfpunkt genau eine (R30), Werte in der Form des Prüfpunkts,
  bei einem Los die Stichprobe (``checks.values_needed``), gut oder nicht gut nach dem Soll (``checks.judge``), das
  Foto ein Dokument, die Unterschrift Name und Bild, das Prüfmittel freiwillig.
* **Die zweite Prüfung** (``second``) – nur mit einer Fähigkeit des Schritts oder Admin; wer den Schritt am Stück
  gemacht hat, nur mit Grund, sichtbar als «allein geprüft» (Tor T3, ``alone``). Am Foto nur, wo es der Prüfpunkt erlaubt und der Artikel nicht sicherheitsrelevant
  ist (R35).
* **Berichtigen** (``correct``) – eine neue Antwort mit Grund, die alte bleibt sichtbar (R30).
* **Nicht gut** – Nacharbeit (ein neues «erledigt» am selben Schritt), nach dem letzten erlaubten Mal oder bei
  «sperren» sofort ist das Stück gesperrt (``block_if_needed``, Tor T4).
* **Abweichungen** (``order_deviations``): «vor der Prüfung gemacht» (von selbst), ein Prüfpunkt weg (``drop``) und
  «nicht nötig» mit Prüfpunkten bestätigt eine zweite Person (``confirm``, Tor T8); «anders gemacht» (``other``) mit
  «verrechnen?» (``bill``: eine Position – mit Preis verrechnet, 0 als Kulanz).
* **Eine neuere Fassung** (``proposal`` · ``decide``, R24): übernehmen, solange am Auftrag nichts getan ist oder nur Unterlagen anders sind, sonst
  die bisherige behalten mit Grund.

Gespeichert wird unter ``locks.STEP`` je Auftrag; append-only.
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import locks
from ..domain import checks as dc
from ..domain import competences as comp
from ..domain import gates, policy
from ..domain import steps as ds
from ..domain import template as tpl
from ..domain.errors import Conflict, Invalid, NotFound
from ..domain.words import either
from ..models import CheckAnswer, Order, OrderDeviation, Piece, StepFact, UserProfile, Version
from . import deadlines, objects, steps, versions


def by_point(answers: Optional[list[Any]]) -> dict[int, Any]:
    """Die Antworten je Prüfpunkt – zweimal derselbe ist abgewiesen."""
    out: dict[int, Any] = {}
    for a in answers or []:
        if a.point in out:
            raise Invalid(f"Prüfpunkt {a.point + 1} ist zweimal beantwortet.", field="answers")
        out[a.point] = a
    return out


def _article_content(db: Session, piece: Optional[Piece]) -> dict[str, Any]:
    from . import versions
    if piece is None:
        return {}
    v = versions.by_n(db, piece.article_object_id, piece.version_n)
    return dict(v.content or {}) if v is not None else {}


def _document_id(db: Session, actor: UserProfile, order: Order, number: int) -> int:
    """Das Dokument einer Antwort – nur eines, das ``actor`` sehen darf; was an diesem Auftrag schon steht, bleibt
    gültig (auch wenn es danach vertraulich wurde)."""
    from . import documents
    doc = documents.by_object_id(db, number)
    if db.query(CheckAnswer.id).filter(CheckAnswer.order_id == order.id, CheckAnswer.document_id == doc.id).first() is None:
        documents.readable(db, number, actor)
    return doc.id


def _answer(db: Session, actor: UserProfile, order: Order, check: dict[str, Any], fact: Optional[StepFact],
            piece: Optional[Piece], a: Any, *, remote_ok: bool, label: str, had: Optional[int] = None) -> CheckAnswer:
    """Eine Antwort aus der Eingabe – geprüft, beurteilt, noch nicht gespeichert (ohne ``fact``: das «erledigt»
    entsteht erst danach – geprüft wird vorher, nie ein halbes «erledigt»). Ein abgelaufenes Prüfmittel misst nicht; ``had`` = das
    der berichtigten Antwort, damit ist schon gemessen."""
    from . import pieces
    content = _article_content(db, piece)
    need = dc.values_needed(check, content.get("trace") == "lot")
    values = dc.clean_values(check, a.values, need, label)
    doc_id = None
    if a.document is not None:
        doc_id = _document_id(db, actor, order, a.document)
    if check.get("form") == "photo" and doc_id is None:
        raise Invalid(f"{label}: das Foto fehlt.", field="answers")
    image = str(a.image or "").strip() or None
    if check.get("form") == "signature" and image is None:
        raise Invalid(f"{label}: die Unterschrift fehlt.", field="answers")
    if check.get("form") != "signature" and image is not None:
        raise Invalid(f"{label}: eine gezeichnete Unterschrift gehört nur zu «Unterschrift».", field="answers")
    if a.remote:
        why = dc.remote_problem(check, bool(content.get("safety"))) if remote_ok else (
            f"{label}: am Foto prüft nur die zweite Person.")
        if why:
            raise Invalid(why, field="answers")
        if doc_id is None:
            raise Invalid(f"{label}: am Foto geprüft – welches Foto? (``document``)", field="answers")
    tool = pieces.get(db, a.tool) if a.tool is not None else None
    if tool is not None and tool.id != had and (why := deadlines.expired_problem(db, tool.object_id)):
        raise Invalid(f"{label}: {why}", field="answers")
    good = dc.judge(check, values) if check.get("form") in dc.MEASURED else None
    return CheckAnswer(order_id=order.id, fact_id=fact.id if fact else None, point=a.point, values=values, good=good,
                       document_id=doc_id, image=image, remote=bool(a.remote), tool_piece_id=tool.id if tool else None,
                       created_by=actor.id)


def prepare(db: Session, actor: UserProfile, order: Order, step: dict[str, Any], piece: Optional[Piece],
            given: dict[int, Any], *, remote_ok: bool) -> list[CheckAnswer]:
    """►► **Die Antworten prüfen und beurteilen** (R29–R31) – noch ohne «erledigt», nichts gespeichert. ◄◄"""
    points = dc.of_step(step)
    return [_answer(db, actor, order, points[j], None, piece, a, remote_ok=remote_ok, label=f"«{points[j].get('ask')}»")
            for j, a in sorted(given.items())]


def write_answers(db: Session, rows: list[CheckAnswer], fact: StepFact) -> list[CheckAnswer]:
    """Die geprüften Antworten an ihr «erledigt» hängen und speichern."""
    for row in rows:
        row.fact_id = fact.id
        db.add(row)
    db.flush()
    return rows


def block_if_needed(db: Session, actor: UserProfile, order: Order, n: int, piece: Optional[Piece]) -> None:
    """►► **Tor T4**: ist das Stück an Schritt ``n`` jetzt gesperrt (nicht gut, keine Nacharbeit mehr), wird es
    gesperrt – mit dem Satz des Tors als Grund (R32). Schon gesperrt: nichts. ◄◄"""
    if piece is None:
        return
    got = steps.load(db, order)
    if got.prog.state.get((piece.id, n)) != "blocked":
        return
    from . import pieces
    why = gates.check("T4", got.steps, got.prog, n, piece.id)
    if why is None:
        return
    try:
        pieces.block(db, actor, piece, _mark_reason(order, why))
    except Conflict as exc:
        if exc.code != "mark":
            raise


def _mark_reason(order: Order, why: str) -> str:
    return f"Auftrag {objects.obj_nr(order.object_id)}: {why}"


def lift_if_gone(db: Session, actor: UserProfile, order: Order, before: Any, n: int, piece: Optional[Piece],
                 reason: str) -> None:
    """►► **Die Sperre des Tors T4 fällt mit ihrem Befund**: sperrte Schritt ``n`` das Stück (``before`` = der Stand
    davor) und gilt der Befund nicht mehr (berichtigt, zurückgenommen), ist es wieder frei. ◄◄ Nur die eigene Marke
    des Tors (derselbe Satz); eine Sperre von Hand bleibt. Ist der Artikel sicherheitsrelevant und ``actor`` nicht die
    zweite Person, bleibt sie auch, ebenso wenn noch ein Rückruf offen ist und ``actor`` nicht das Büro – dann haben die eine
    Aufgabe (``piece_release``)."""
    from . import piece_release, pieces
    why = gates.check("T4", before.steps, before.prog, n, piece.id) if piece is not None else None
    if why is None or gates.check("T4", before.steps, steps.load(db, order).prog, n, piece.id):
        return
    if pieces.mark_reason(db, piece) == _mark_reason(order, why) and piece_release.lift_problem(db, actor, piece) is None:
        pieces.unblock(db, actor, piece, f"Auftrag {objects.obj_nr(order.object_id)}: {reason}"[:500])


# ─── Wer darf die zweite Person sein ────────────────────────────────────────────────────────────────

def skilled(actor: UserProfile, step: dict[str, Any]) -> bool:
    """Eine Fähigkeit des Schritts (eine genügt) – oder der Admin; ohne «Wer» jedes Personal (``competences.able``)."""
    return comp.able(actor.competences, step.get("who"), admin=policy.is_admin(actor))


def check_problem(actor: UserProfile, step: dict[str, Any], prog: ds.Progress, n: int,
                  unit: Optional[int], reason: Optional[str] = None) -> Optional[str]:
    """Warum ``actor`` die zweite Prüfung an dieser Einheit nicht machen kann (T3) – ``None`` = er kann; mit ``reason``
    auch, wer daran gearbeitet hat."""
    return gates.check("T3", actor.id, prog.doers.get((unit, n), set()), skilled(actor, step), step.get("who") or (), reason)


def alone(check: dict[str, Any], row: CheckAnswer, doers: set[int]) -> bool:
    """►► **Allein geprüft?** ◄◄ – der Prüfpunkt verlangt jemand anderes, geantwortet hat, wer daran arbeitete, und das mit
    Grund: ohne arbeitete er erst danach daran."""
    return check.get("by") == "other" and row.created_by in doers and bool(row.reason)


def second(db: Session, actor: UserProfile, order: Order, n: int, piece: Optional[int],
           answers: list[Any], reason: Any = None) -> list[CheckAnswer]:
    """►►► **Die zweite Prüfung** (R33, Tor T3) – an einem Stück, das an Schritt ``n`` auf sie wartet. ◄◄◄ Prüft
    allein, wer daran gearbeitet hat, steht ``reason`` an jeder Antwort."""
    locks.xact(db, locks.STEP, order.object_id)
    steps._work(db, order)
    got = steps.load(db, order)
    ds.assert_number(got.steps, n)
    found = steps._piece(db, piece)
    unit = found.id if found else None
    if got.prog.state.get((unit, n)) != "check":
        raise Conflict(f"«{got.steps.get(n).get('what')}» wartet hier auf keine Prüfung.", code="check")
    step = got.steps.get(n)
    doers, text = got.prog.doers.get((unit, n), set()), steps._reason(reason)
    gates.require("T3", actor.id, doers, skilled(actor, step), step.get("who") or (), text)
    if text and actor.id not in doers:
        raise Invalid("Ein Grund gehört nur dazu, wenn allein prüft, wer hier gearbeitet hat.", field="reason")
    given = by_point(answers)
    why = ds.answers_problem(got.steps, n, given, steps.dropped(got.devs), second=True)
    if why:
        raise Invalid(why[1], field=why[0])
    fact = db.get(StepFact, got.prog.done[(unit, n)])
    rows = prepare(db, actor, order, step, found, given, remote_ok=True)
    for row in rows:
        row.reason = text
    write_answers(db, rows, fact)
    block_if_needed(db, actor, order, n, found)
    return rows


def correct(db: Session, actor: UserProfile, order: Order, answer_id: int, answer: Any, reason: Any) -> CheckAnswer:
    """►► **Eine Antwort berichtigen** (R30) – nur die gültige, mit Grund; er genügt auch dem Tor T3, wenn einen
    Prüfpunkt «jemand anderes» berichtigt, wer den Schritt gemacht hat («allein geprüft»). Wird sie nicht gut, gilt der Befund wie sonst (Nacharbeit, T4). ◄◄"""
    locks.xact(db, locks.STEP, order.object_id)
    steps._work(db, order)
    got = steps.load(db, order)
    old = next((a for a in got.answers if a.id == answer_id), None)
    if old is None:
        raise NotFound("Diese Antwort gibt es an diesem Auftrag nicht.")
    live = got.prog.answers.get((old.fact_id, old.point))
    if live is None or live.id != old.id:
        raise Conflict("Diese Antwort ist schon berichtigt – die jüngste berichtigen.", code="correct")
    fact = db.get(StepFact, old.fact_id)
    if fact.id != got.prog.done.get((fact.piece_id, fact.step)):
        raise Conflict("Danach kam eine Nacharbeit – diese Antwort gilt nicht mehr.", code="correct")
    if answer.point != old.point:
        raise Invalid("Eine Berichtigung gilt demselben Prüfpunkt.", field="answer")
    text = steps._reason(reason)
    if text is None:
        raise Invalid("Warum berichtigen? Ein Satz genügt.", field="reason")
    step = got.steps.get(fact.step)
    check = dc.of_step(step)[old.point]
    if check.get("by") == "other":
        gates.require("T3", actor.id, got.prog.doers.get((fact.piece_id, fact.step), set()), skilled(actor, step),
                      step.get("who") or (), text)
    piece = db.get(Piece, fact.piece_id) if fact.piece_id else None
    row = _answer(db, actor, order, check, fact, piece, answer, remote_ok=check.get("by") == "other",
                  label=f"«{check.get('ask')}»", had=old.tool_piece_id)
    row.corrects_id, row.reason = old.id, text
    db.add(row)
    db.flush()
    lift_if_gone(db, actor, order, got, fact.step, piece, f"Antwort berichtigt: {text}")
    block_if_needed(db, actor, order, fact.step, piece)
    return row


# ─── Abweichungen ───────────────────────────────────────────────────────────────────────────────────

def drop(db: Session, actor: UserProfile, order: Order, n: int, point: int, reason: Any) -> OrderDeviation:
    """►► **Einen Prüfpunkt für diesen Auftrag weglassen** (R37) – mit Grund; er fällt erst weg, wenn eine zweite
    Person bestätigt (T8). ◄◄"""
    locks.xact(db, locks.STEP, order.object_id)
    steps._work(db, order)
    got = steps.load(db, order)
    ds.assert_number(got.steps, n)
    points = dc.of_step(got.steps.get(n))
    if not 0 <= point < len(points):
        raise Invalid(f"Prüfpunkt {point + 1} gibt es an diesem Schritt nicht.", field="point")
    if (n, point) in steps.asked(got.devs):
        raise Conflict(f"«{points[point].get('ask')}» ist schon zum Weglassen vorgemerkt.", code="drop")
    text = steps._reason(reason)
    if text is None:
        raise Invalid("Warum fällt der Prüfpunkt weg? Ein Satz genügt.", field="reason")
    row = OrderDeviation(order_id=order.id, kind="drop", step=n, point=point, reason=text, created_by=actor.id)
    db.add(row)
    db.flush()
    return row


def requester(db: Session, dev: OrderDeviation) -> Optional[int]:
    """Wer den Wegfall wollte (``user_profiles.id``) – bei «nicht nötig» wer es vermerkte."""
    if dev.kind == "skip" and dev.fact_id:
        fact = db.get(StepFact, dev.fact_id)
        return fact.created_by if fact else dev.created_by
    return dev.created_by


def open_confirm(got: steps.Loaded, dev: OrderDeviation) -> bool:
    """Wartet diese Abweichung auf die zweite Person? (``drop``, ``skip`` an einem gültigen «nicht nötig»)."""
    if dev.kind not in ("drop", "skip") or dev.id in steps.decided(got.devs, "confirm"):
        return False
    if dev.id in steps.decided(got.devs, "withdraw"):
        return False
    return dev.kind == "drop" or got.prog.skipped.get(dev.step) == dev.fact_id


def confirm_problem(db: Session, actor: UserProfile, got: steps.Loaded, dev: OrderDeviation) -> Optional[str]:
    """Warum ``actor`` diese Abweichung nicht bestätigen kann (T8) – ``None`` = er kann."""
    if not open_confirm(got, dev):
        return "Diese Abweichung wartet auf keine Bestätigung."
    step = got.steps.get(dev.step)
    by = {x for x in (requester(db, dev),) if x is not None}
    return gates.check("T8", actor.id, by, skilled(actor, step))


def confirm(db: Session, actor: UserProfile, order: Order, dev_id: int) -> OrderDeviation:
    """►► **Als zweite Person bestätigen** (T8) – ein Prüfpunkt fällt weg bzw. «nicht nötig» gilt; genau einmal. ◄◄"""
    locks.xact(db, locks.STEP, order.object_id)
    got = steps.load(db, order)
    dev = _dev(got, dev_id)
    if not open_confirm(got, dev):
        raise Conflict("Diese Abweichung wartet auf keine Bestätigung.", code="confirm")
    step = got.steps.get(dev.step)
    gates.require("T8", actor.id, {x for x in (requester(db, dev),) if x is not None}, skilled(actor, step))
    row = OrderDeviation(order_id=order.id, kind="confirm", refers_id=dev.id, created_by=actor.id)
    db.add(row)
    db.flush()
    return row


def withdraw_problem(actor: UserProfile, got: steps.Loaded, dev: OrderDeviation) -> Optional[str]:
    """►► **Warum ``actor`` dieses Weglassen nicht zurücknimmt** – ``None`` = er kann: wer es verlangte, zieht es
    zurück; wer es bestätigen dürfte, lehnt es ab. Nur, solange es niemand bestätigt hat. ◄◄"""
    if dev.kind != "drop":
        return "Zurückziehen lässt sich nur ein verlangtes Weglassen – «nicht nötig» nimmt man im Protokoll zurück."
    if not open_confirm(got, dev):
        return "Darüber ist schon entschieden – der Prüfpunkt lässt sich nicht mehr zurückholen."
    step = got.steps.get(dev.step)
    if dev.created_by != actor.id and not skilled(actor, step):
        return f"Das kann nur, wer es verlangte, oder jemand mit {either(step.get('who') or ())}."
    return None


def withdraw(db: Session, actor: UserProfile, order: Order, dev_id: int, reason: Any) -> OrderDeviation:
    """►► **Ein verlangtes Weglassen zurückziehen oder ablehnen** – mit Grund; der Prüfpunkt gilt weiter, die Aufgabe
    der zweiten Person endet, und er lässt sich später neu verlangen. ◄◄"""
    locks.xact(db, locks.STEP, order.object_id)
    got = steps.load(db, order)
    dev = _dev(got, dev_id)
    why = withdraw_problem(actor, got, dev)
    if why:
        raise Conflict(why, code="withdraw")
    text = steps._reason(reason)
    if text is None:
        raise Invalid("Warum bleibt der Prüfpunkt? Ein Satz genügt.", field="reason")
    row = OrderDeviation(order_id=order.id, kind="withdraw", refers_id=dev.id, reason=text, created_by=actor.id)
    db.add(row)
    db.flush()
    return row


def _dev(got: steps.Loaded, dev_id: int) -> OrderDeviation:
    dev = next((d for d in got.devs if d.id == dev_id), None)
    if dev is None:
        raise NotFound("Diese Abweichung gibt es an diesem Auftrag nicht.")
    return dev


def other(db: Session, actor: UserProfile, order: Order, n: Optional[int], piece: Optional[int], reason: Any,
          money: bool) -> OrderDeviation:
    """►► **«Anders gemacht»** (R38) – eine Abweichung mit Grund; berührt sie Geld, folgt «verrechnen?». ◄◄"""
    locks.xact(db, locks.STEP, order.object_id)
    got = steps.load(db, order)
    if n is not None:
        ds.assert_number(got.steps, n)
    found = steps._piece(db, piece)
    text = steps._reason(reason)
    if text is None:
        raise Invalid("Was war anders? Ein Satz genügt.", field="reason")
    row = OrderDeviation(order_id=order.id, kind="other", step=n, piece_id=found.id if found else None,
                         reason=text, money=bool(money), created_by=actor.id)
    db.add(row)
    db.flush()
    return row


def asks_bill(dev: OrderDeviation) -> bool:
    """Fragt diese Abweichung «verrechnen?» (R38)? – «anders gemacht» und ein Schritt dazu (R86), wenn sie Geld berühren."""
    return dev.kind in ("other", "added") and dev.money


def _not_needed(got: steps.Loaded, dev: OrderDeviation) -> bool:
    """Ein Schritt dazu, der «nicht nötig» ist und an keinem Stück gemacht: er kostet niemanden etwas."""
    return dev.kind == "added" and dev.step in got.prog.skipped and not any(n == dev.step for _, n in got.prog.done)


def may_answer(db: Session, order: Order, got: steps.Loaded, dev: OrderDeviation) -> bool:
    """►► **Steht die Frage noch da?** ◄◄ – EINE Stelle für die Aufgabe und den Knopf. Nie an einem stornierten oder widerrufenen
    Auftrag; an einem Schritt dazu nur, solange sich die Positionen ändern lassen (``step_added``) und er nicht «nicht nötig» ist."""
    from . import offers, step_added
    if not asks_bill(dev) or _not_needed(got, dev) or offers.called_off(db, order):
        return False
    return dev.kind == "other" or step_added.charge_problem(db, order) is None


def unbilled(db: Session, order: Order, got: steps.Loaded, dev: OrderDeviation) -> Optional[str]:
    """Der Satz an einem Schritt dazu «mit Geld», wenn das Ja der Kundschaft vor der Antwort auf «verrechnen?» kam – abgeleitet."""
    from . import money, offers
    if dev.kind != "added" or not dev.money or _not_needed(got, dev) or offers.acceptance_of(db, money.voucher_of(db, order)) is None:
        return None
    return "Die Kundschaft hat Ja gesagt, bevor das verrechnet war. Es steht nicht in der Offerte; verrechnen geht nur mit einem neuen Auftrag."


def bill(db: Session, actor: UserProfile, order: Order, dev_id: int, data: Any) -> OrderDeviation:
    """►► **«Verrechnen?»** (R38) – eine Position am Auftrag (``money.add_line``, dieselbe Stelle wie jede Position):
    mit Preis verrechnet, mit 0 als Kulanz; genau einmal je Abweichung. ◄◄"""
    from ..domain.number import decimal as parse_decimal
    from ..schemas.money import LineIn
    from . import money
    policy.require(actor, "money.payment")
    locks.xact(db, locks.STEP, order.object_id)
    got = steps.load(db, order)
    dev = _dev(got, dev_id)
    if not asks_bill(dev):
        raise Conflict("«Verrechnen?» gibt es nur, wo «anders gemacht» oder ein Schritt dazu Geld berührt.", code="bill")
    if dev.id in steps.decided(got.devs, "bill"):
        raise Conflict("Diese Abweichung ist schon entschieden.", code="bill")
    if _not_needed(got, dev):
        raise Conflict("Der Schritt ist «nicht nötig», es gibt nichts zu verrechnen.", code="bill")
    try:
        price = parse_decimal(data.price)
    except ValueError as exc:
        raise Invalid(str(exc), field="price") from exc
    if price is None or price < 0:
        raise Invalid("Ein Preis von 0 oder mehr – 0 heisst Kulanz.", field="price")
    line = money.add_line(db, order.object_id, LineIn(
        kind=data.kind, text=data.text, quantity=data.quantity, unit=data.unit, price=data.price,
        zero_reason="kulanz" if price == 0 else None))
    row = OrderDeviation(order_id=order.id, kind="bill", refers_id=dev.id, voucher_line_id=line.id,
                         created_by=actor.id)
    db.add(row)
    db.flush()
    return row


# ─── Eine neuere Fassung der Vorlage (R24) ──────────────────────────────────────────────────────────

def proposal(db: Session, order: Order, got: steps.Loaded) -> Optional[Version]:
    """►► **Gibt es eine neuere gültige Fassung?** – die gültige Fassung der Vorlage, jünger als die, nach der der
    Auftrag läuft, und noch nicht entschieden. Nur, solange der Auftrag nicht fertig ist. ◄◄"""
    from . import templates
    if got.version is None or got.bare or (got.steps and got.prog.finished):
        return None
    current = templates.valid(db, got.version.thing_object_id)
    if current is None or current.n <= got.version.n:
        return None
    if any(d.version_id == current.id for d in got.devs if d.kind in ("adopt", "keep")):
        return None
    return current


def only_documents(got: steps.Loaded, found: Version) -> bool:
    """Ändert ``found`` gegenüber der Fassung des Auftrags nur Unterlagen (``template.only_documents_differ``)?"""
    return got.version is not None and tpl.only_documents_differ(
        versions.cleaned(got.version.content), versions.cleaned(found.content))


def proposal_holds(db: Session, order: Order, got: steps.Loaded) -> bool:
    """Hält ein offener Entscheid den Schluss an (T6)? Nur neue Unterlagen nicht – ein neues Video hält kein fertiges
    Stück zurück; die Frage bleibt stehen."""
    found = proposal(db, order, got)
    return found is not None and not only_documents(got, found)


def adopt_problem(got: steps.Loaded, found: Version) -> Optional[str]:
    """Warum die neue Fassung ``found`` nicht übernommen werden kann – sie ändert mehr als die Unterlagen, und am Auftrag ist
    schon etwas erledigt oder ein Schritt dazugekommen (R86)."""
    if not only_documents(got, found) and any(d.kind == "added" for d in got.devs):
        return ("In diesem Auftrag ist ein Schritt dazugekommen – sein Platz in der neuen Fassung ist nicht sicher. Behalten Sie "
                "die bisherige (mit Grund).")
    if not only_documents(got, found) and ds.live(steps._as_facts(got.facts)):
        return ("Am Auftrag ist schon etwas erledigt – die neue Fassung lässt sich nicht mehr übernehmen. Behalten "
                "Sie die bisherige (mit Grund).")
    return None


def decide(db: Session, actor: UserProfile, order: Order, adopt: bool, reason: Any) -> OrderDeviation:
    """►► **Neue Fassung übernehmen oder bisherige behalten** (R24) – die Schritte laufen ab dann nach der
    übernommenen; das Geld bleibt, wie es ist. ◄◄"""
    locks.xact(db, locks.STEP, order.object_id)
    got = steps.load(db, order)
    found = proposal(db, order, got)
    if found is None:
        raise Conflict("Es gibt keine neuere Fassung zu entscheiden.", code="proposal")
    text = steps._reason(reason)
    if adopt:
        why = adopt_problem(got, found)
        if why:
            raise Conflict(why, code="adopt")
    elif text is None:
        raise Invalid("Warum die bisherige Fassung behalten? Ein Satz genügt.", field="reason")
    row = OrderDeviation(order_id=order.id, kind="adopt" if adopt else "keep", version_id=found.id, reason=text,
                         created_by=actor.id)
    db.add(row)
    db.flush()
    return row
