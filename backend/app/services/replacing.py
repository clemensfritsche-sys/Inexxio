"""►►► **«Rechnung ersetzen»** – die Rechnung am Schluss war falsch angeschrieben: in EINEM Zug die Gutschrift über die ganze
alte und die neue mit der heutigen Anschrift. ◄◄◄

Übernommen wird, was sie fordert: Positionen, Preise, Steuercode, Leistungszeitraum (stand keiner da, ihr Datum), Währung und
Kurs. Neu sind die Anschrift, «für die Firma · privat» (solange der Steuercode passt), «Ihre Referenz», die Frist ab heute und die
Mahnstufen. Der Zahlteil fordert, was an der alten noch offen war – bezahlt bleibt bezahlt, zurückbezahlt wird deswegen nichts.
Ist sie schon ganz gutgeschrieben, stellt «Ersetzen» nur die neue.

**Welche welche ersetzt, ist abgeleitet** (``money.replaced``): eine zweite Rechnung am Schluss entsteht nur hier. Preis, Menge,
Satz oder eine andere Firma ändert das Ersetzen nie – zu hoch ist eine Teilgutschrift, sonst Storno und neuer Auftrag.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import money, policy, tongue, vat_place
from ..domain.errors import Conflict, Invalid
from ..domain.tongue import say
from ..models import CreditLine, Document, MoneyEvent, Order, Reminder, ReminderPause, UserProfile, Voucher
from . import a4, credits, documents, fx, invoices, log, payments, reminders, seller, sites
from . import money as beleg
from .credits import Bill

#: Der Grund auf der Gutschrift.
REASON = "Rechnung ersetzt"


@dataclass
class ReplaceDraft:
    """Beide Papiere – zusammengetragen, noch ohne Nummer; ``credit`` ``None``: die alte ist schon ganz gutgeschrieben."""

    order: Order
    voucher: Voucher
    old: Bill
    business: bool
    credit: Optional[credits.CreditDraft]
    invoice: invoices.Draft


# ---------------------------------------------------------------------------
# Darf sie ersetzt werden?
# ---------------------------------------------------------------------------

def replace_problem(db: Session, order: Order, voucher: Optional[Voucher], bill: Bill) -> Optional[str]:
    """►►► **Warum sich diese Rechnung nicht ersetzen lässt** – oder ``None``; jeder Satz nennt den Weg. ◄◄◄ Ob der Steuercode
    zur heutigen Anschrift passt, sagt ``tax_problem``."""
    gone = beleg.cancelled_problem(db, order, voucher)
    if gone:
        return gone
    name = f"{bill.word} {bill.number}"
    if bill.event.kind != money.INVOICE:
        return (f"Ersetzen lässt sich nur die Rechnung am Schluss. Die {name} schreibst du ganz gut und stellst sie neu, solange "
                "keine Schlussrechnung sie abgezogen hat.")
    newer = beleg.replaced(db, voucher).get(bill.event.id)
    if newer is not None:
        return f"Die {name} ist schon ersetzt durch die Rechnung {_number(db, newer)}."
    if bill.gross == 0:
        return (f"Die {name} lautet auf 0 – sie fordert nichts und lässt sich nicht gutschreiben. Stimmt etwas nicht, storniere den "
                "Auftrag und lege einen neuen an.")
    if bill.credits and (bill.credited != bill.gross or _by_line(db, bill)):
        return (f"An der {name} ist schon ein Teil bzw. je Position gutgeschrieben – die neue Rechnung wüsste davon nichts. Schreibe "
                "den Rest gut und lege für das, was noch gilt, einen neuen Auftrag an.")
    if not bill.credits and bill.left != money.credit_left(bill.rows, [], voucher.currency if voucher else money.HOME_CURRENCY):
        return (f"An der {name} ist etwas ausgebucht (z. B. Skonto) – das gälte an der neuen nicht mehr. Buche zuerst die Ausbuchung "
                "gegen, dann ersetze sie.")
    return None


def _by_line(db: Session, bill: Bill) -> bool:
    return db.query(CreditLine.id).filter(CreditLine.money_event_id.in_([c.id for c in bill.credits])).first() is not None


def tax_problem(db: Session, order: Order, voucher: Voucher, bill: dict[str, Any]) -> Optional[str]:
    """►► **Passt der Steuercode der Rechnung zur Anschrift von heute?** – ``None``: ja. ◄◄ Sonst wäre es eine andere Leistung:
    Storno und neuer Auftrag."""
    rows = beleg.lines_of(db, voucher)
    way = " «Ersetzen» ändert die Steuer nicht: storniere den Auftrag und lege einen neuen an."
    for ln in rows:
        choices = beleg.allowed(bill, ln.kind, ln.work_place, voucher=voucher, rows=rows)
        if ln.tax_code not in choices:
            word = money.CODES[ln.tax_code].word if ln.tax_code in money.CODES else ln.tax_code
            return (f"Position {ln.pos} «{ln.text}» hat «{word}», mit der heutigen Anschrift ginge nur "
                    + (", ".join(f"«{money.CODES[c].word}»" for c in choices) or "keiner") + "." + way)
    halt = beleg.place_problem(db, order, voucher, bill)
    if halt is not None:
        return halt.halt + way
    term = vat_place.incoterm_problem(beleg.place_of(bill, voucher), (ln.tax_code for ln in rows))
    return term[1] + way if term else None


def _number(db: Session, event: MoneyEvent) -> str:
    return invoices.issued_out(db, event)["number"] or ""


# ---------------------------------------------------------------------------
# Zusammentragen
# ---------------------------------------------------------------------------

def draft(db: Session, actor: Optional[UserProfile], order_nr: int, data: Any) -> ReplaceDraft:
    """►► **Beide Papiere** – oder die Abweisung mit ihrem Satz und Feld. ◄◄"""
    if actor is not None:
        policy.require(actor, "money.issue")
    order = beleg.order_of(db, order_nr)
    voucher = beleg.voucher_of(db, order)
    old = credits._bill_of(db, voucher, data.invoice, order)
    assert voucher is not None
    beleg.assert_not_cancelled(db, order, voucher)
    why = replace_problem(db, order, voucher, old)
    if why:
        raise Conflict(why, code="replace", field="invoice")
    business = order.business if data.business is None else data.business
    if business and beleg.firm_of(db, order) is None:
        if data.business:
            raise Invalid("Die Person ist keiner Firma zugeordnet – die Rechnung geht an sie privat.", field="business")
        business = False
    bill = beleg.billing(db, order, business)
    missing = seller.party_problem(bill)
    why = missing[1] if missing else tax_problem(db, order, voucher, bill)
    if why:
        raise Invalid(why, field="business")
    new = _invoice(db, order, voucher, old, bill, invoices.reference_of(data))
    credit = None
    if not old.credits:
        credit = credits.CreditDraft(
            # Die Gutschrift geht an den Empfänger der alten Rechnung, auch wenn die neue an die Person privat geht.
            order=order, voucher=voucher, bill=beleg.billing(db, order), invoice=old, mode=money.BY_WHOLE, reason=REASON,
            rows=money.credit_whole(old.left), doc_date=new.doc_date,
            withdraws=True)
    return ReplaceDraft(order=order, voucher=voucher, old=old, business=business, credit=credit, invoice=new)


def _invoice(db: Session, order: Order, voucher: Voucher, old: Bill, bill: dict[str, Any], reference: str) -> invoices.Draft:
    """Die neue Rechnung: dieselbe Leistung am selben Tag zum selben Kurs, mit der heutigen Anschrift und der Frist ab heute."""
    today = clock.today()
    first = old.event.service_from or old.event.doc_date
    last = old.event.service_to or first
    rows = beleg.lines_of(db, voucher)
    codes = list(dict.fromkeys(ln.tax_code for ln in rows))
    seller.assert_ready(sites.require_own(db, voucher.company_object_id), codes, today, last, bill=bill)
    split = money.split([(ln.tax_code, money.line_net(ln.quantity, ln.price, voucher.currency)) for ln in rows],
                        voucher.currency, last)
    d = invoices.Draft(order=order, voucher=voucher, bill=bill, lines=rows, split=split, sums=money.totals(split, voucher.currency),
                       doc_date=today, tax_day=last, service_from=first, service_to=old.event.service_to, codes=codes,
                       earlier=invoices.earlier(db, voucher), fx=fx.of_event(old.event), reference=reference,
                       replaces=(old.number, old.event.doc_date))
    d.received = invoices.credited(db, voucher, d.own, without=old.event.id)
    d.open = _open(db, voucher, old, d.own)
    return d


def _open(db: Session, voucher: Voucher, old: Bill, own: Decimal) -> Decimal:
    """Was die neue noch fordert: offen je Rechnung (``money.open_per_invoice``), wie es nach beiden Papieren steht."""
    gone = old.gross - old.credited
    after = payments.balance_of(db, voucher, [money.Entry(money.CREDIT, gone), money.Entry(money.INVOICE, own)])
    nets = [Decimal(0) if s.event.id == old.event.id else s.gross - s.credited for s in reminders.of_voucher(db, voucher)]
    return money.open_per_invoice([*nets, own], after.open)[-1]


# ---------------------------------------------------------------------------
# Vorschau, Freigabe, Mail
# ---------------------------------------------------------------------------

def _recipient_then(db: Session, old: Bill) -> list[str]:
    """Die Anschrift auf dem alten Papier – so, wie sie eingefroren ist."""
    raw = documents.raw_of(db, db.get(Document, old.event.document_id)) if old.event.document_id else None
    return a4.addressee_of(raw.decode("utf-8", "replace")) if raw else []


def preview(db: Session, actor: Optional[UserProfile], order_nr: int, data: Any) -> dict[str, Any]:
    """Die neue Rechnung und die Gutschrift, wie sie entstünden – ohne Nummer, mit dem Satz der Mail und beiden Anschriften;
    nichts gespeichert."""
    r = draft(db, actor, order_nr, data)
    papers = [credits._out(invoices.ART, invoices.paper(db, r.invoice, None), r.invoice.gross, r.voucher, db, r.invoice.doc_date)]
    if r.credit is not None:
        papers.append(credits._out(credits.ART, credits.paper(db, r.credit, None), r.credit.gross, r.voucher, db, r.credit.doc_date))
    with tongue.speaking(r.voucher.language):
        lead = money.replace_lead(invoice=r.old.number, day=clock.day(r.old.event.doc_date), credit=r.credit is not None,
                                  rest=r.invoice.rest, currency=r.voucher.currency)
        new_to = beleg.addressee(r.invoice.bill)
    return {"papers": papers, "old_to": _recipient_then(db, r.old), "new_to": new_to, "lead": lead,
            "halt": seller.payable_problem(sites.require_own(db, r.voucher.company_object_id)) if r.invoice.rest > 0 else None}


def release(db: Session, actor: Optional[UserProfile], order_nr: int, data: Any) -> list[Document]:
    """►►► **«Rechnung ersetzen»** – in EINER Transaktion unter der Sperre des Belegs: die Gutschrift über die ganze alte
    Rechnung, dann die neue. Zurück: die Papiere, die neue Rechnung zuerst (ihr Name ist der Betreff der Mail). ◄◄◄"""
    beleg.lock(db, beleg.order_of(db, order_nr))
    r = draft(db, actor, order_nr, data)
    # Bezahlt oder nicht: ohne IBAN geht keine, die noch Geld fordert – geprüft, bevor die alte gutgeschrieben ist.
    seller.assert_payable(sites.require_own(db, r.voucher.company_object_id), r.invoice.rest)
    given = credits.book(db, actor, r.credit)[1] if r.credit is not None else None
    if r.business != r.order.business and beleg.firm_of(db, r.order) is not None:
        r.order.business = r.business           # die Mahnung geht an dieselbe Anschrift
    event, doc = invoices.book(db, actor, r.invoice)
    _keep_pause(db, actor, r, event)
    log.event(db, "money.replace", r.order.object_id,
              {"invoice": r.old.number, "by": doc.object_id, "credit": given.object_id if given is not None else None})
    return [doc] + ([given] if given is not None else [])


def _keep_pause(db: Session, actor: Optional[UserProfile], r: ReplaceDraft, event: MoneyEvent) -> None:
    """«Nicht mahnen bis» ist mit der Partei vereinbart – es gilt für die neue Rechnung weiter, solange der Tag nicht vorbei ist."""
    old = db.query(ReminderPause).filter(ReminderPause.money_event_id == r.old.event.id).order_by(ReminderPause.id.desc()).first()
    if old is None or old.until is None or old.until < clock.today() or r.invoice.rest <= 0:
        return
    db.add(ReminderPause(money_event_id=event.id, until=old.until, reason=old.reason,
                         created_by=actor.id if actor is not None else None))
    db.flush()


def paper_for_mail(db: Session, actor: UserProfile, order_nr: int, data: Any, preview_only: bool) -> list[Document]:
    """«Freigeben und senden»: beide Papiere in einer Mail, die neue Rechnung zuerst."""
    if data.replace is None:
        raise Invalid("Welche Rechnung ersetzt wird, fehlt (`replace`).", field="replace")
    if not preview_only:
        return release(db, actor, order_nr, data.replace)
    r = draft(db, actor, order_nr, data.replace)          # dieselben Abweisungen wie die Freigabe
    return [credits._placeholder(invoices.ART)] + ([credits._placeholder(credits.ART)] if r.credit is not None else [])


# ---------------------------------------------------------------------------
# Was die Seiten zeigen
# ---------------------------------------------------------------------------

def out(db: Session, order: Order, voucher: Optional[Voucher], found: list[Bill], bill: Bill, who: Optional[str]) -> dict[str, Any]:
    """Je Rechnung: lässt sie sich ersetzen (``may_replace``; der Satz nur, wo der Knopf hingehört), und durch welche ist sie
    ersetzt bzw. welche ersetzt sie."""
    if bill.event.kind != money.INVOICE:
        return {"may_replace": False, "replace_why": None, "replaced_by": None, "replaces": None}
    links = beleg.replaced(db, voucher)
    newer = links.get(bill.event.id)
    older = next((b.number for b in found if b.event.id in links and links[b.event.id].id == bill.event.id), None)
    why = replace_problem(db, order, voucher, bill) or who
    return {"may_replace": why is None, "replace_why": why if newer is None else None,
            "replaced_by": _number(db, newer) if newer is not None else None, "replaces": older}


def _links(db: Session, doc: Document) -> tuple[list[MoneyEvent], Optional[MoneyEvent]]:
    """Die Rechnungen am Schluss dieses Belegs und die, zu der das Papier gehört (es selbst oder seine Mahnung)."""
    event = db.query(MoneyEvent).filter(MoneyEvent.document_id == doc.id, MoneyEvent.kind == money.INVOICE).first()
    if event is None:
        event = (db.query(MoneyEvent).join(Reminder, Reminder.money_event_id == MoneyEvent.id)
                 .filter(Reminder.document_id == doc.id, MoneyEvent.kind == money.INVOICE).first())
    if event is None or event.voucher_id is None:
        return [], None
    return beleg.issued(db, db.get(Voucher, event.voucher_id)), event


def is_replaced(db: Session, doc: Document) -> bool:
    """Ist dieses Papier eine ersetzte Rechnung (oder ihre Mahnung)? – die Seite zeigt dann ihren Zahlteil nicht mehr."""
    found, event = _links(db, doc)
    return event is not None and found[-1].id != event.id


def standing(db: Session, doc: Document) -> Document:
    """Die Rechnung, die an ihrer Stelle gilt – sie selbst, solange sie nicht ersetzt ist."""
    found, _ = _links(db, doc)
    return (db.get(Document, found[-1].document_id) or doc) if found and found[-1].document_id else doc


def note(db: Session, doc: Document) -> Optional[str]:
    """►► **Der Satz über einer ersetzten Rechnung** (und über ihrer Mahnung) – auf der Seite des Links und statt «Mit Karte
    bezahlen»; ``None``: sie ist nicht ersetzt. ◄◄"""
    if not is_replaced(db, doc):
        return None
    last = _links(db, doc)[0][-1]
    with tongue.speaking(beleg.language_of(db, doc)):
        return say("Ersetzt durch die Rechnung {number} vom {day}. Bitte diese hier nicht mehr bezahlen.",
                   number=_number(db, last), day=clock.day(last.doc_date))
