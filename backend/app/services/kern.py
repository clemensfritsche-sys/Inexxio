"""►►► **Der alte Kern meldet sich an** – EINE Datei, die mit ihm geht (Bauplan E0/E1). ◄◄◄

Aufgaben (``tasks``), Pflichtfelder (``fields``), Anforderungen (``requirements``), die Referenz auf
einem Blatt (``reading``), die Papiere einer Mail (``sending``) und «liegt etwas bei der Person?»
(``payroll_exit``) kennen den Kern nicht mehr: jede dieser Stellen hat eine Liste, in die sich eine
Quelle einträgt. Hier trägt sich der heutige Kern ein – Prozessschritte, Zahlung (Beleg),
Wiederholung, Onshape, Datenerfassung, Ort der Stücke. Wer den Kern entfernt, entfernt diese Datei
und ihren Import in ``main``; die bleibenden Teile merken es nicht. Der Neubau meldet seine Quellen
auf dieselbe Weise an.

Der Import geschieht einmal in ``app/main.py`` (und damit in jedem Test, der die App startet).
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Optional

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from ..core import clock
from ..domain import currency as cur
from ..domain import modules, order_date
from ..domain import voucher as vo
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import (Document, Instance, Order, OrderUnit, ProcessStep, UserProfile, Voucher,
                      VoucherQuote)
from . import (documents, fields, objects, payroll_exit, reading, record_labels, requirements,
               sending, tasks)

# ─── Aufgaben (``tasks.SOURCES``) ──────────────────────────────────────────────────────

#: Seit wann eine Zahlung im Blick bleibt, deren Geld ausgeglichen scheint (Papiere,
#: Ausfuhrnachweis, Erstattung nach einer späten Zahlung) – ein Vorfilter, die Regel ist
#: ``voucher_view.lage``.
_RECENT = timedelta(days=120)


def _dated(order: Order, since: datetime) -> Optional[datetime]:
    """►► **Das Datum einer Aufgabe am Auftrag** (§5, Arztpraxis-Modell): ohne Datum seit wann
    es zu tun ist; «bis» X → X; «ab» X → X, und vorher gibt es sie nicht (``None``). ◄◄"""
    if order.date_on is None:
        return since
    if order.date_kind == order_date.FROM and order.date_on > clock.today():
        return None
    return tasks.start_of(order.date_on)


def _steps(db: Session) -> list[tasks.Task]:
    """**Stücke warten an einem Schritt**, den ein Mensch ausführt – einer je (Auftrag, Schritt).

    Nicht, wenn das Modul von selbst durchlässt (die Zahlung kommt aus ``_payments``), wenn es
    auf eine Rückführung wartet, oder wenn am Verbrauch das Material nicht am Ort liegt
    (Nichtverfügbarkeit ist kein Zustand – es gibt dann keine Aufgabe)."""
    from . import consumption, order_state
    rows = (db.query(OrderUnit.order_id, OrderUnit.current_step_id,
                     func.min(OrderUnit.updated_at))
            .filter(OrderUnit.released_at.is_(None), OrderUnit.current_step_id.isnot(None))
            .group_by(OrderUnit.order_id, OrderUnit.current_step_id).all())
    if not rows:
        return []
    steps = {s.id: s for s in db.query(ProcessStep).filter(
        ProcessStep.id.in_({sid for _, sid, _ in rows})).all()}
    orders = {o.id: o for o in db.query(Order).filter(
        Order.id.in_({oid for oid, _, _ in rows})).all()}
    out: list[tasks.Task] = []
    for order_id, step_id, since in rows:
        step, order = steps.get(step_id), orders.get(order_id)
        if step is None or order is None:
            continue
        module = modules.get(step.module_type)
        if module.passes_itself:
            continue
        when = _dated(order, since)
        if when is None or order_state.pending_returns(db, order).get(step.id):
            continue
        if modules.lines_of(step.config):
            products = order_state.units_before(db, order, step)
            if any(n.here < n.required for n in consumption.needs(db, step, products=products)):
                continue
        out.append(tasks.Task(key=f"step:{order.object_id}:{step.id}", object_id=order.object_id,
                        part=f"step:{step.id}", since=when,
                        competence=module.competence_of(step.config)))
    return out


_PAYMENT_CANDIDATES = text("""
SELECT v.id FROM vouchers v
  LEFT JOIN (SELECT voucher_id,
                    sum(CASE WHEN kind = 'tip' THEN -amount ELSE amount END) AS paid,
                    max(created_at) AS last
               FROM voucher_entries GROUP BY voucher_id) e ON e.voucher_id = v.id
 WHERE (v.cancelled_on IS NULL AND v.billed_on IS NULL)
    OR (v.cancelled_on IS NULL AND (abs(coalesce(v.amount, 0) - coalesce(e.paid, 0)) > :tol
                                    OR v.updated_at > :recent OR e.last > :recent))
    OR (v.cancelled_on IS NOT NULL AND e.voucher_id IS NOT NULL)""")


def _payments(db: Session) -> list[tasks.Task]:
    """**Die Zahlung sagt «wir sind dran»** (``voucher_view.lage`` → ``ours``) – Offerte,
    Rechnung, Papier, Ausfuhrnachweis, Mahnen, Bezahlen, Erstatten: eine Quelle. In SQL
    vorgefiltert auf, was offen sein kann; entschieden hat ``lage``."""
    from . import voucher as vs
    from .voucher_view import lage
    ids = [r for (r,) in db.execute(_PAYMENT_CANDIDATES,
                                    {"recent": clock.utcnow() - _RECENT,
                                     "tol": vo.SETTLED_TOLERANCE}).all()]
    if not ids:
        return []
    rows = db.query(Voucher).filter(Voucher.id.in_(ids)).all()
    orders = {o.id: o for o in db.query(Order).filter(
        Order.id.in_({r.order_id for r in rows})).all()}
    steps = {s.id: s for s in db.query(ProcessStep).filter(
        ProcessStep.id.in_({r.step_id for r in rows})).all()}
    out: list[tasks.Task] = []
    with vs.reading(db):
        for row in rows:
            order, step = orders.get(row.order_id), steps.get(row.step_id)
            if order is None or step is None:
                continue
            if not lage(db, row, order=order, step=step).get("ours"):
                continue
            since = _dated(order, tasks.start_of(row.due_on) if row.stage == "billed" and row.due_on
                           else row.updated_at)
            if since is None:
                continue
            out.append(tasks.Task(key=f"pay:{row.id}", object_id=order.object_id,
                            part=f"step:{step.id}", since=since,
                            competence=modules.get(step.module_type).competence_of(step.config)))
    return out


def _loops(db: Session) -> list[tasks.Task]:
    """Eine Wiederholung wartet oder geht nicht mehr – am neuesten Auftrag, mit der Kompetenz
    seines ersten Schritts (dort würde der Nachfolger beginnen)."""
    from . import loop, order_state
    out: list[tasks.Task] = []
    found = loop.todo_items(db)
    if not found:
        return out
    orders = {o.object_id: o for o in db.query(Order).filter(
        Order.object_id.in_({oid for oid, _, _ in found})).all()}
    for oid, _label, _final in found:
        order = orders.get(oid)
        if order is None:
            continue
        first = next(iter(order_state.steps_of(db, order)), None)
        need = modules.get(first.module_type).competence_of(first.config) if first else None
        out.append(tasks.Task(key=f"loop:{oid}", object_id=oid, part="wiederholung",
                        since=order.created_at, competence=need))
    return out


def _onshape(db: Session) -> list[tasks.Task]:
    """Die Artikelnummer steht noch nicht am Teil in Onshape (Onshape nahm sie nicht) – Aufgabe
    nur für die Person, die das Teil übernahm, am Artikel («Nochmal»)."""
    from . import onshape
    return [tasks.Task(key=f"onshape:{oid}", object_id=oid, part="onshape", since=at, competence=None,
                 only=by) for oid, by, at in onshape.pending(db)]


# ─── Pflichtfelder (``fields.HANDLERS``) ───────────────────────────────────────────────

def _voucher(db: Session, object_id: int, part: Optional[str]):
    from . import voucher as vs
    step_id = fields.id_of(part, "step")
    order = db.query(Order).filter(Order.object_id == object_id).first()
    step = db.query(ProcessStep).filter(ProcessStep.id == step_id).first()
    row = vs.of_step(db, step_id) if step is not None else None
    if order is None or step is None or step.order_id != order.id or row is None:
        raise NotFound("Dieses Zahlungsmodul gibt es nicht.")
    return order, step, row


def _original(db: Session, actor: UserProfile, doc: Document, object_id: int,
              part: Optional[str], extra: dict[str, Any]) -> None:
    """Die Lieferantenrechnung im Zahlungsmodul (Ausgabe). Vor dem Buchen steht sie nur im
    Feld (das Modul füllt seine Felder daraus vor); nach dem Buchen ist es ein Ändern – weicht
    der Betrag ab, wird es mit Grund angenommen, gebucht wird nie neu von selbst."""
    from ..domain import voucher as vo
    from . import voucher_input as va
    _order, _step, row = _voucher(db, object_id, part)
    if vo.of(row.direction).collects:
        raise Conflict("Eine Lieferantenrechnung gibt es nur bei einer Ausgabe.")
    if row.stage not in (vo.AGREED, vo.BILLED):
        raise Conflict("Die Rechnung kommt erst nach der Zusage.")
    if row.stage == vo.BILLED:
        note = " ".join(str(extra.get("note") or "").split())[:200]
        amount = extra.get("amount")
        if amount is not None and row.amount is not None and va.amount_of(amount, row.currency, field="amount") != row.amount:
            if not note:
                raise Invalid("Der Betrag weicht vom gebuchten ab – so annehmen geht nur mit Grund.")
            row.deviation_note = note


def _export(db: Session, actor: UserProfile, doc: Document, object_id: int,
            part: Optional[str], extra: dict[str, Any]) -> None:
    from ..domain import voucher as vo
    _order, _step, row = _voucher(db, object_id, part)
    if row.stage != vo.BILLED:
        raise Conflict("Der Ausfuhrnachweis kommt nach der Rechnung.")


def _photo(db: Session, actor: UserProfile, doc: Document, object_id: int,
           part: Optional[str], extra: dict[str, Any]) -> None:
    """Ein Bild der Datenerfassung – es hängt am Stück und erscheint bei seiner Instanz."""
    if db.query(Instance.id).filter(Instance.object_id == object_id).first() is None:
        raise NotFound("Diese Instanz gibt es nicht.")
    number = (part or "").split(":", 1)[-1]
    if not (part or "").startswith("unit:") or not number.startswith(objects.obj_nr(object_id)):
        raise Invalid(f"«{part}» ist kein Stück dieser Instanz.")


# ─── Anforderungen (``requirements.SOURCES``) ──────────────────────────────────────────

#: Die Sätze der Anforderungen des Zahlungsmoduls (Form wie ``requirements.SENTENCES``).
SENTENCES = {
    "voucher.original": (
        "Lieferantenrechnung",
        "Die Rechnung von {party} zur Bestellung {reference} über rund {currency} {amount} – "
        "mit Rechnungsnummer, Rechnungsdatum, MWST-Nummer, Gesamtbetrag und Fälligkeit.",
        ("Rechnungsnummer", "Rechnungsdatum", "MWST-Nummer", "Gesamtbetrag", "Fälligkeit")),
    "voucher.export": (
        "Ausfuhrnachweis",
        "Die Veranlagungsverfügung Ausfuhr des Zolls zur Rechnung {number} an {party} – mit der "
        "Nummer der Veranlagungsverfügung und dem Datum.",
        ("Nummer der Veranlagungsverfügung", "Datum")),
}


def of_vouchers(db: Session, viewer: Optional[UserProfile] = None) -> list[requirements.Requirement]:
    """Was die Zahlungsmodule erwarten (Lieferantenrechnung, Ausfuhrnachweis) – auch für «zu tun»."""
    from . import voucher as vs
    from . import voucher_head as vh
    out: list[requirements.Requirement] = []
    # **Nur, wo etwas fehlen kann**: eine bestellte Ausgabe (Lieferantenrechnung) oder eine
    # gestellte Einnahme (Ausfuhrnachweis) – ob es wirklich fehlt, sagt die Schleife.
    rows = (db.query(Voucher).filter(
        ((Voucher.direction == vo.OUT) & (Voucher.stage == vo.AGREED))
        | ((Voucher.direction == vo.IN) & (Voucher.stage == vo.BILLED))).all())
    orders = {o.id: o for o in db.query(Order).filter(
        Order.id.in_({r.order_id for r in rows})).all()} if rows else {}
    for row in rows:
        order = orders.get(row.order_id)
        if order is None:
            continue
        part = f"step:{row.step_id}"
        party = vs.party_of(db, row)
        name = record_labels.labels(db, [party]).get(party) if party else None
        party_name = name.name if name else "der Partei"
        if (not vo.of(row.direction).collects and row.stage == vo.AGREED
                and documents.field_document(db, order.object_id, "voucher.original", part) is None):
            quote = vs.chosen_quote(db, row)
            amount = vs.agreed_amount(db, row)
            art, sentence, wanted = SENTENCES["voucher.original"]
            out.append(requirements.Requirement(
                key=f"voucher.original:{row.step_id}", label=f"{art} fehlt",
                sentence=sentence.format(party=party_name, reference=(quote.reference if quote and
                                     quote.reference else "–"), currency=row.currency,
                                     amount=(cur.shown(amount, row.currency)
                                             if amount is not None else "–")),
                fields=wanted, object_id=order.object_id, part=part, field="voucher.original",
                party_object_id=party, expected={"amount": str(amount) if amount else None}))
        if row.stage == vo.BILLED and vh.proof_missing(db, row):
            art, sentence, wanted = SENTENCES["voucher.export"]
            out.append(requirements.Requirement(
                key=f"voucher.export:{row.step_id}", label=f"{art} fehlt",
                sentence=sentence.format(number=row.number or "–", party=party_name),
                fields=wanted, object_id=order.object_id, part=part, field="voucher.export",
                party_object_id=party))
    return out


# ─── Die Referenz auf einem Blatt (``reading.REFERENCES``) ─────────────────────────────

def _quote_reference(db: Session, refs: list[str]) -> Optional[tuple[int, str]]:
    """Eine Bestellreferenz des Zahlungsmoduls auf dem Blatt → der Auftrag dazu."""
    hit = (db.query(Order.object_id, VoucherQuote.reference)
           .join(Voucher, Voucher.order_id == Order.id)
           .join(VoucherQuote, VoucherQuote.voucher_id == Voucher.id)
           .filter(VoucherQuote.reference.in_(refs), VoucherQuote.is_active.is_(True)).first())
    return (hit[0], hit[1]) if hit else None


# ─── Die Papiere einer Mail (``sending.PAPERS``) ───────────────────────────────────────

def _voucher_papers(db: Session, act: Any, actor: UserProfile,
                   roles: dict[str, list[int]]) -> list[Document]:
    """►► **Die Handlung am Beleg – und ihre Papiere für diese Mail.** ◄◄ Läuft mit
    «nur ablegen»; was an eine Partei geht, die die Mail nicht bekommt, bekommt seine eigene."""
    from . import log, orders, voucher as vs, voucher_actions as va, voucher_docs
    action = act.update.action
    if action not in va.PAPER_VERBS:
        raise Invalid(f"«{action}» gibt kein Papier aus.", field="voucher.update.action")
    order = orders.get(db, act.order)
    step = (db.query(ProcessStep)
            .filter(ProcessStep.order_id == order.id, ProcessStep.id == act.step).first())
    row = vs.of_step(db, step.id) if step is not None else None
    if row is None:
        raise Invalid("Dieses Modul hat keinen Beleg.", field="voucher.step")
    before = {p.id for p in vs.documents_of(db, row)}
    row = va.apply(db, order=order, step=step, action=action,
                   payload=act.update.changes(), actor=actor)
    log.event(db, "voucher.action", order.object_id,
              {"action": action, "step": step.id, "stage": row.stage},
              table="vouchers", row=row.id)
    db.flush()
    fresh = [p for p in vs.documents_of(db, vs.of_step(db, step.id)) if p.id not in before]
    # **Eine Partei – alles in diese Mail**, auch wenn sie nicht im «An» steht (die Buchhaltung
    # bekommt die Rechnung; zustimmen kann dann niemand direkt, bezahlen jeder). Mehrere Parteien
    # (eine Offerte an zwei Kunden): hier, was einem Empfänger gehört, sonst seine eigene Mail.
    who = set(sending._recipients(roles))
    single = len({p.party_id for p in fresh}) <= 1
    mine: list[Document] = []
    for p in fresh:
        doc = db.get(Document, p.document_id)
        if single or p.party_id in who:
            mine.append(doc)
        else:
            voucher_docs.mail_paper(db, row=row, paper=doc, actor=actor)
    return mine


# ─── Ort der Stücke (``payroll_exit.HOLDS``) ────────────────────────────────────────────

def _holds(db: Session, person: int) -> bool:
    """Liegt ein Stück bei der Person (Ort = sie)? – die Rückgabe beim Austritt."""
    from . import places
    return places.holds_any(db, person)


# ─── Anmelden ──────────────────────────────────────────────────────────────────────────

tasks.source(lambda db, staff, now: _steps(db))
tasks.source(lambda db, staff, now: _payments(db))
tasks.source(lambda db, staff, now: _loops(db))
tasks.source(lambda db, staff, now: _onshape(db))
fields.handler("voucher.original", _original)
fields.handler("voucher.export", _export)
fields.handler("capture.photo", _photo)
requirements.source(of_vouchers)
reading.REFERENCES.append(_quote_reference)
sending.PAPERS.append(_voucher_papers)
payroll_exit.HOLDS.append(_holds)
