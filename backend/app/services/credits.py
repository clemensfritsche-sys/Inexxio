"""►►► **Gutschrift und Storno** (E5a; R60 – korrigiert wird nie am Papier, sondern mit einer Gutschrift;
Soll ``docs/konzept/neubau/e5-korrigieren-mahnen-ausland.md`` G1–G8, S1–S5). ◄◄◄

* **Gutschrift** zu **genau einer** gestellten Rechnung desselben Belegs (Anzahlung, Teil, Schluss,
  Stornogebühr): ganze Rechnung · je Position (Menge oder Betrag netto, ``credit_lines``) · Betrag je
  Satz. Nie mehr als gestellt – je Steuercode Netto und Steuer je für sich (``money.credit_left``), je
  Position die Menge und das Netto (``money.line_credit``); geprüft unter der Sperre des Belegs. Der
  Satz ist der eingefrorene der Rechnung, Belegdatum = Steuerpunkt = heute (G6). Eigenes Papier im
  Feld ``money.credit``, eigenes Geldereignis ``credit`` – gebucht in ``invoices._issue``.
* **Storno** – eine feste Handlung in EINER Transaktion: je Rechnung mit Rest eine Gutschrift «ganze
  Rechnung» (Grund «Storno»), auf Wunsch eine Rechnung «Stornogebühr» (``fee``, mit Zahlteil), dann die
  Tatsache ``cancellations``. Danach keine Offerte, keine Rechnung, keine Position mehr (S3); ein Storno
  wird nie zurückgenommen (S5).

Beide Regeln in zwei Formen: ``credit_problem`` ↔ ``assert_credit``, ``cancel_problem`` ↔
``assert_cancel``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import money, policy, tongue, vat_place
from ..domain import currency as cur
from ..domain import number
from ..domain.errors import Conflict, Invalid
from ..domain.tongue import say
from ..models import Cancellation, CreditLine, Document, MoneyEvent, MoneyLine, Order, UserProfile, Voucher
from . import a4, fx, invoices, log, objects, people, periods, seller, sites
from . import money as beleg

#: Die Art des Papiers einer Gutschrift.
ART = "Gutschrift"


# ---------------------------------------------------------------------------
# Lesen: die Rechnungen eines Belegs und was an ihnen noch gutschreibbar ist
# ---------------------------------------------------------------------------

@dataclass
class Bill:
    """Eine gestellte Rechnung des Belegs – mit dem, was an ihr noch gutschreibbar ist."""

    event: MoneyEvent
    number: str
    word: str
    gross: Decimal
    rows: list[dict[str, str]]
    #: Gutschreibbar je Steuercode (``money.credit_left`` ohne die Ausbuchungen, ``money.writeoff_left``).
    left: list[dict[str, str]]
    credited: Decimal
    #: Die Gutschriften zu ihr (Ereignisse).
    credits: list[MoneyEvent] = field(default_factory=list)


def _rows(lines: list[MoneyLine]) -> list[dict[str, str]]:
    return [{"code": ln.tax_code, "rate": f"{ln.rate:.2f}", "net": f"{ln.net:.2f}", "tax": f"{ln.tax:.2f}"}
            for ln in lines]


def bills(db: Session, voucher: Optional[Voucher]) -> list[Bill]:
    """►► **Die gestellten Rechnungen eines Belegs** – älteste zuerst, je mit ihren Gutschriften und dem
    Rest je Steuercode. Zwei Abfragen für den ganzen Beleg. ◄◄"""
    if voucher is None:
        return []
    events = (db.query(MoneyEvent).filter(MoneyEvent.voucher_id == voucher.id)
              .order_by(MoneyEvent.id).all())
    invoices_ = [e for e in events if e.kind in money.INVOICE_KINDS]
    if not invoices_:
        return []
    lines: dict[int, list[MoneyLine]] = {e.id: [] for e in events}
    for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id.in_(list(lines))):
        lines[ln.money_event_id].append(ln)
    papers = {d.id: d for d in db.query(Document).filter(
        Document.id.in_([e.document_id for e in invoices_ if e.document_id]))}
    # Eine Ausbuchung mindert wie eine Gutschrift (jüngste Rechnung zuerst); gegengebucht gibt sie frei.
    undone = {e.reverses_id for e in events if e.reverses_id}
    off = [r for e in events if e.kind == money.WRITEOFF and e.id not in undone for r in _rows(lines[e.id])]
    lefts = money.writeoff_left(
        [money.credit_left(_rows(lines[e.id]), [_rows(lines[c.id]) for c in events
                                                if c.kind == money.CREDIT and c.credits_id == e.id],
                           voucher.currency) for e in invoices_], off, voucher.currency)
    out = []
    for e, left in zip(invoices_, lefts):
        credits = [c for c in events if c.kind == money.CREDIT and c.credits_id == e.id]
        doc = papers.get(e.document_id)
        out.append(Bill(
            event=e, number=objects.obj_nr(doc.object_id) if doc is not None else "",
            word=doc.art if doc is not None else money.EVENT_WORDS.get(e.kind, "Rechnung"),
            gross=sum((ln.net + ln.tax for ln in lines[e.id]), Decimal(0)),
            rows=_rows(lines[e.id]),
            left=left,
            credited=sum((ln.net + ln.tax for c in credits for ln in lines[c.id]), Decimal(0)),
            credits=credits))
    return out


def credit_effect(db: Session, voucher: Optional[Voucher], bill: Bill) -> tuple[Optional[str], Optional[str]]:
    """►► **Was eine Gutschrift danach bedeutet** – (ganz, ein Teil), je ein Satz am Formular. Anzahlungs- oder Teilrechnung
    ganz: sie zählt nicht mehr (``money.counted``); ein Teil: ein Nachlass, die Schlussrechnung zieht sie trotzdem ganz ab.
    Die Rechnung am Schluss ganz: der Auftrag steht ohne Rechnung da – stimmt nur die Anschrift nicht, ist «Ersetzen» der
    Weg, auch danach noch. ◄◄"""
    if not bill.left:
        return None, None
    name = f"{bill.word} {bill.number}"
    if bill.event.kind == money.INVOICE:
        return (f"Danach gilt an diesem Auftrag keine Rechnung mehr. Stimmt nur die Anschrift oder die Bestellnummer nicht: nimm "
                f"«Ersetzen» an der {name}, das schreibt sie gut und stellt sie neu. Das geht auch nach der Gutschrift noch."), None
    if bill.event.kind not in money.EARLIER_KINDS:
        return None, None
    if _final_of(db, voucher) is not None:
        done = f"Die Schlussrechnung hat die {name} schon abgezogen – die Gutschrift ist ein Nachlass auf den Auftrag."
        return None, done
    return (f"Danach zählt die {name} nicht mehr: die Schlussrechnung zieht sie nicht ab, und du kannst sie neu stellen.",
            f"Ein Teil ist ein Nachlass auf den Auftrag: die Schlussrechnung zieht die {name} trotzdem ganz ab. War der "
            f"Betrag falsch, schreibe die ganze Rechnung gut und stelle sie neu.")


def _final_of(db: Session, voucher: Optional[Voucher]) -> Optional[Bill]:
    """Die Rechnung am Schluss, die noch gilt – ``None``: keine gestellt oder die letzte ganz gutgeschrieben."""
    counted = {e.id for e in beleg.counted(db, voucher) if e.kind == money.INVOICE}
    return next((b for b in reversed(bills(db, voucher)) if b.event.id in counted), None)


def taken_problem(db: Session, voucher: Optional[Voucher], bill: Bill) -> Optional[str]:
    """►► **Warum sich eine Anzahlungs- oder Teilrechnung nicht mehr ganz zurücknehmen lässt** – oder ``None``: die Rechnung am
    Schluss hat sie schon abgezogen. Ganz gutgeschrieben fehlte ihr Betrag auf beiden Papieren. ◄◄"""
    if bill.event.kind not in money.EARLIER_KINDS or not bill.left:
        return None
    final = _final_of(db, voucher)
    if final is None or final.event.id < bill.event.id:
        return None
    return (f"Die {final.word} {final.number} hat die {bill.word} {bill.number} schon abgezogen. Schreibe zuerst die {final.word} "
            f"{final.number} ganz gut, dann diese – danach stellst du sie mit «Ersetzen» an der {final.number} neu, ohne den Abzug. "
            "Ein Nachlass geht als Betrag je Satz, kleiner als das Ganze.")


def lines_left(db: Session, voucher: Voucher, bill: Bill) -> list[money.LineLeft]:
    """►► **Je Position, was noch gutschreibbar ist** – nur an der Rechnung mit Positionen (Schluss bzw.
    Einzelrechnung): Menge − gutgeschriebene Mengen, Netto − jedes gutgeschriebene Netto; der Satz der
    Rechnung je Code (eingefroren, G4). ◄◄"""
    if bill.event.kind != money.INVOICE:
        return []
    rates = {r["code"]: Decimal(r["rate"]) for r in bill.rows}
    taken: dict[int, tuple[Decimal, Decimal]] = {}
    ids = [c.id for c in bill.credits]
    if ids:
        for row in db.query(CreditLine).filter(CreditLine.money_event_id.in_(ids)):
            q, n = taken.get(row.voucher_line_id, (Decimal(0), Decimal(0)))
            taken[row.voucher_line_id] = (q + (row.quantity or Decimal(0)), n + row.net)
    out = []
    for ln in beleg.lines_of(db, voucher):
        if ln.tax_code not in rates:
            continue                                  # Preis 0 – an ihr ist nichts gestellt
        q, n = taken.get(ln.id, (Decimal(0), Decimal(0)))
        out.append(money.LineLeft(
            id=ln.id, pos=ln.pos, text=ln.text, unit=ln.unit, price=ln.price, code=ln.tax_code,
            rate=rates[ln.tax_code], quantity=ln.quantity - q,
            net=money.line_net(ln.quantity, ln.price, voucher.currency) - n))
    return out


def _bill_of(db: Session, voucher: Optional[Voucher], value: Any, order: Order) -> Bill:
    """Die Rechnung zur Nummer ``value`` – eine des Belegs, sonst ``Invalid`` am Feld ``invoice``."""
    nr = invoices_number(value)
    for b in bills(db, voucher):
        if b.event.document_id is not None and b.number == objects.obj_nr(nr):
            return b
    raise Invalid(f"«{value}» ist keine Rechnung des Auftrags {objects.obj_nr(order.object_id)} – "
                  f"gutgeschrieben bzw. gemahnt wird eine gestellte Rechnung desselben Auftrags.",
                  field="invoice")


def invoices_number(value: Any) -> int:
    """Eine Rechnungsnummer aus der Eingabe («100000310», «100'000'310») – sonst ``Invalid``."""
    digits = "".join(ch for ch in str(value or "") if ch.isdigit())
    if len(digits) != 9:
        raise Invalid(f"«{value}» ist keine Rechnungsnummer (9 Ziffern).", field="invoice")
    return int(digits)


# ---------------------------------------------------------------------------
# Die Gutschrift – darf sie?
# ---------------------------------------------------------------------------

def credit_problem(db: Session, voucher: Optional[Voucher], bill: Bill, mode: str = money.BY_WHOLE
                   ) -> Optional[str]:
    """►►► **Warum diese Rechnung (so) keine Gutschrift bekommt** – oder ``None`` (G1, G2, S3): über 0,
    noch ein Rest, nach dem Storno nur die Stornogebühr; «je Position» nur an der Rechnung mit
    Positionen. ◄◄◄"""
    if bill.gross == 0:
        return (f"Die {bill.word} {bill.number} lautet auf 0 – eine Rechnung über 0 (Proforma) bekommt "
                f"keine Gutschrift.")
    if bill.event.kind != money.FEE and beleg.cancellation_of(db, voucher) is not None:
        return (f"Der Auftrag ist storniert – die {bill.word} {bill.number} ist ganz gutgeschrieben; nur "
                f"die Stornogebühr bleibt gutschreibbar.")
    if not bill.left:
        return (f"Die {bill.word} {bill.number} ist ganz gutgeschrieben bzw. ausgebucht – es ist nichts mehr "
                f"gutschreibbar.")
    if mode == money.BY_LINES and bill.event.kind != money.INVOICE:
        return (f"«{money.CREDIT_MODES[money.BY_LINES]}» geht nur an der Rechnung mit Positionen (Schluss- bzw. "
                f"Einzelrechnung) – an der {bill.word} {bill.number} «{money.CREDIT_MODES[money.BY_RATES]}».")
    return None


def assert_credit(db: Session, actor: Optional[UserProfile], voucher: Optional[Voucher], bill: Bill,
                  mode: str) -> None:
    """Dieselbe Regel als Tor – das Recht ``money.issue``, dann 409 ``credit``
    (bzw. am Feld ``mode``, wenn nur die Form nicht passt)."""
    if actor is not None:
        policy.require(actor, "money.issue")
    why = credit_problem(db, voucher, bill, mode)
    if why:
        if credit_problem(db, voucher, bill) is None:
            raise Invalid(why, field="mode")
        raise Conflict(why, code="credit", field="invoice")


# ---------------------------------------------------------------------------
# Die Gutschrift – zusammentragen
# ---------------------------------------------------------------------------

@dataclass
class CreditDraft:
    """Eine Gutschrift – zusammengetragen, noch ohne Nummer."""

    order: Order
    voucher: Voucher
    bill: dict[str, Any]
    invoice: Bill
    mode: str
    reason: str
    rows: list[dict[str, str]]
    doc_date: date
    #: Je Position (Rest, Menge oder ``None``, Netto) – nur «je Position».
    lines: list[tuple[money.LineLeft, Optional[Decimal], Decimal]] = field(default_factory=list)
    #: Was an der Rechnung nach dieser Gutschrift noch offen ist (``reminders.open_after_credit``) – der Betrag
    #: des Zahlteils (``invoices._payslip`` liest ``rest``, ``voucher``, ``bill``); 0 = kein Zahlteil.
    rest: Decimal = Decimal(0)
    #: Die fette erste Zeile – nur, wenn eine neue Rechnung ihre ersetzt (``services/replacing``).
    withdraws: bool = False

    @property
    def gross(self) -> Decimal:
        return sum((Decimal(r["net"]) + Decimal(r["tax"]) for r in self.rows), Decimal(0))


def _sum(rows: list[dict[str, str]]) -> Decimal:
    return sum((Decimal(r["net"]) + Decimal(r["tax"]) for r in rows), Decimal(0))


def _value(value: Optional[str], field_: str) -> Optional[Decimal]:
    if value is None or not str(value).strip():
        return None
    try:
        return number.decimal(value)
    except ValueError as exc:
        raise Invalid(str(exc), field=field_) from None


def _by_lines(db: Session, c_voucher: Voucher, bill: Bill, data: Any
              ) -> tuple[list[dict[str, str]], list[tuple[money.LineLeft, Optional[Decimal], Decimal]]]:
    """«Je Position»: je Zeile Menge oder Betrag netto (``money.line_credit``), je Code summiert und als
    Gutschrift je Satz gerechnet. Reicht der Rest eines Codes nicht (die Schlussrechnung hat Anzahlungen
    abgezogen), sagt der Satz, welche Rechnung ihn trägt."""
    left = {x.id: x for x in lines_left(db, c_voucher, bill)}
    picked: list[tuple[money.LineLeft, Optional[Decimal], Decimal]] = []
    seen: set[int] = set()
    for i, row in enumerate(data.lines or []):
        line = left.get(row.line)
        if line is None or row.line in seen:
            raise Invalid(f"Die Position {row.line} gehört nicht (bzw. zweimal) zur Rechnung {bill.number}.",
                          field=f"lines.{i}.line")
        seen.add(row.line)
        quantity, net = _value(row.quantity, f"lines.{i}.quantity"), _value(row.net, f"lines.{i}.net")
        why = money.line_credit_problem(line, quantity, net, c_voucher.currency)
        if why:
            raise Invalid(why[1], field=f"lines.{i}" if why[0] == "lines" else f"lines.{i}.{why[0]}")
        picked.append((line, quantity, money.line_credit(line, quantity, net, c_voucher.currency)))
    if not picked:
        raise Invalid("Wähle mindestens eine Position mit Menge oder Betrag.", field="lines")
    amounts: dict[str, Decimal] = {}
    for line, _q, net in picked:
        amounts[line.code] = amounts.get(line.code, Decimal(0)) + net
    why = money.credit_problem(bill.left, amounts, gross=False, currency=c_voucher.currency)
    if why:
        carriers = [b for b in bills(db, c_voucher) if b.event.kind in money.EARLIER_KINDS]
        if carriers:
            why += (" Den Rest trägt " + ", ".join(f"die {b.word} {b.number}" for b in carriers)
                    + " – dort «" + money.CREDIT_MODES[money.BY_RATES] + "» gutschreiben.")
        raise Invalid(why, field="lines")
    return money.credit_rows(bill.left, amounts, gross=False, currency=c_voucher.currency,
                             field="lines"), picked


def _by_rates(voucher: Voucher, bill: Bill, data: Any) -> list[dict[str, str]]:
    """«Betrag je Satz»: je Code brutto; eine Abweisung nennt den Pfad der Zeile («rates.1.gross»)."""
    amounts: dict[str, Decimal] = {}
    paths: dict[str, str] = {}
    for i, row in enumerate(data.rates or []):
        value = _value(row.gross, f"rates.{i}.gross")
        if value is None:
            continue
        if row.code in amounts:
            raise Invalid(f"Der Steuercode «{row.code}» steht zweimal.", field=f"rates.{i}.code")
        amounts[row.code] = value
        paths[row.code] = f"rates.{i}.gross"
    return money.credit_rows(bill.left, amounts, gross=True, currency=voucher.currency, fields=paths)


def draft(db: Session, actor: Optional[UserProfile], order_nr: int, data: Any) -> CreditDraft:
    """►► **Alles, was die Gutschrift braucht** – oder die Abweisung mit ihrem Satz und Feld. ◄◄"""
    order = beleg.order_of(db, order_nr)
    voucher = beleg.voucher_of(db, order)
    bill = _bill_of(db, voucher, data.invoice, order)
    assert voucher is not None
    assert_credit(db, actor, voucher, bill, data.mode)
    reason = money.assert_reason(money.CREDIT, data.reason)
    picked: list[tuple[money.LineLeft, Optional[Decimal], Decimal]] = []
    if data.mode == money.BY_WHOLE:
        rows = money.credit_whole(bill.left)
    elif data.mode == money.BY_LINES:
        rows, picked = _by_lines(db, voucher, bill, data)
    else:
        rows = _by_rates(voucher, bill, data)
    from . import reminders
    taken = taken_problem(db, voucher, bill)
    if taken and _sum(rows) == _sum(bill.left):
        raise Invalid(taken, field="mode")
    found = CreditDraft(order=order, voucher=voucher, bill=beleg.billing(db, order), invoice=bill,
                        mode=data.mode, reason=reason, rows=rows, doc_date=clock.today(), lines=picked)
    found.rest = reminders.open_after_credit(db, voucher, bill.event.id, found.gross)
    return found


# ---------------------------------------------------------------------------
# Die Gutschrift – das Papier, Vorschau und Freigabe
# ---------------------------------------------------------------------------

def _qty(line: money.LineLeft, quantity: Optional[Decimal]) -> str:
    return f"{money.qty_text(quantity)} {beleg.unit(line.unit)}".strip() if quantity is not None else ""


def _taxable(code: str) -> bool:
    """Trägt der Code eine Steuerzeile auf dem Papier? (Schadenersatz nicht, A1.)"""
    return money.CODES[code].taxable if code in money.CODES else True


#: Der Satz über dem Zahlteil einer Gutschrift mit offenem Rest (R1 Korrekturen, Punkt 7).
NEW_OPEN = ("Neu offen: {amount} aus Rechnung {invoice}. Bitte mit diesem Zahlteil bezahlen, der Zahlteil der "
            "Rechnung gilt nicht mehr.")


def carries_slip(rest: Decimal) -> bool:
    """►► **Trägt die Gutschrift einen Zahlteil?** – nur, wenn danach mehr als die Toleranz offen bleibt
    (``money.TOLERANCE``, dieselbe Schwelle wie die Mahnung, ``InvoiceState.owed``). EINE Regel für das Papier
    (``paper``) und den Satz auf der Seite des Links (``credit_note``). ◄◄"""
    return rest > money.TOLERANCE


def _reason(text: str) -> str:
    """Der Grund auf dem Papier: unsere Vorschläge in seiner Sprache, frei Geschriebenes bleibt."""
    from . import replacing
    return beleg.told(text, (*money.CREDIT_REASONS, money.STORNO_REASON, replacing.REASON))


def _withdraws(c: CreditDraft) -> str:
    """Die fette erste Zeile, wenn die Rechnung ersetzt wird (``services/replacing``)."""
    if not c.withdraws:
        return ""
    return say("Widerruft die Rechnung {number} vom {day} ganz.", number=c.invoice.number,
               day=clock.day(c.invoice.event.doc_date))


@beleg.spoken
def paper(db: Session, c: CreditDraft, number_: Optional[str]) -> str:
    """►► **Das Papier der Gutschrift** – Faden «Auftrag | Rechnung <Nr>», in den Angaben «Rechnung vom»
    und der Grund; je Position bzw. je Satz eine Zeile, Netto, MWST je Satz, «Gutschrift total». Bleibt an der
    Rechnung danach etwas offen, der **Zahlteil über den neuen offenen Betrag mit Referenz und Mitteilung der
    Rechnung** (wie die Mahnung) und darüber der Satz, dass er den Zahlteil der Rechnung ersetzt (R1
    Korrekturen, Punkt 7). Dieselbe Funktion für Vorschau und Freigabe. ◄◄"""
    company = sites.require_own(db, c.order.company_object_id)
    code = c.voucher.currency
    if c.lines:
        lines = [a4.Line(qty=_qty(ln, q), name=ln.text, sub="", price=invoices._shown(ln.price, code),
                         amount=invoices._shown(net, code)) for ln, q, net in c.lines]
    else:
        lines = [a4.Line(qty="", name=say("Gutschrift zu Satz {word} {rate} %", word=say(r["word"]),
                                             rate=f"{Decimal(r['rate']):.1f}"), sub="", price="", amount=invoices._shown(r["net"], code)) for r in c.rows]
    net = sum((Decimal(r["net"]) for r in c.rows), Decimal(0))
    sums = [(say("Netto"), invoices._shown(net, code))]
    sums += [invoices.tax_line(r, code) for r in c.rows if _taxable(r["code"])]
    if not any(_taxable(r["code"]) for r in c.rows):
        sums = []
    notes = invoices.law_notes(c.rows)
    notes += invoices.rate_notes(c.voucher, fx.of_event(c.invoice.event), c.rows, francs(db, c))
    facts = [(say("Rechnung vom"), beleg.written(c.invoice.event.doc_date)), (say("Grund"), _reason(c.reason))]
    if c.bill.get("uid"):
        facts.append((say("Ihre UID"), beleg.uid(c.bill["uid"])))
    payslip = invoices._payslip(c, company, c.invoice.number) if carries_slip(c.rest) else None
    if payslip is not None:
        notes.append(say(NEW_OPEN, amount=f"{code} {cur.shown(c.rest, code)}", invoice=c.invoice.number))
    doc = a4.Doc(word=say(ART), number=number_ or say(invoices.NO_NUMBER), to=beleg.addressee(c.bill),
                 day=clock.day(c.doc_date),
                 refs=[(say("Auftrag"), objects.obj_nr(c.order.object_id)), (say("Rechnung"), c.invoice.number)],
                 facts=facts, lead=_withdraws(c), lines=lines, currency=code, sums=sums, notes=notes,
                 total=invoices._shown(c.gross, code), total_label=say("Gutschrift total"),
                 payslip=payslip, sender=invoices.sender_of(company))
    return a4.render(doc)


def credit_note(db: Session, doc: Document) -> Optional[str]:
    """►► **Der Satz über einer gutgeschriebenen Rechnung auf der Seite des Links** (R1 Korrekturen, Punkt 7;
    Prüfung Punkt 5). Der Zahlteil steht auf dem Papier der Gutschrift (``paper``), hier nur der Satz – und nur,
    wenn er stimmt. Darum zählt allein die **jüngste Gutschrift** und das, was gleich nach ihr offen war
    (``reminders.open_then`` – genau der Betrag ihres Zahlteils, ``carries_slip``):

    - ist die Rechnung ersetzt → nur dieser Satz (``replacing.note``);
    - trug sie keinen Zahlteil (nichts offen danach) → kein Satz; es gilt, was die Rechnung sagt;
    - ist der offene Rest noch genau dieser Betrag → «… mit dem Zahlteil der Gutschrift bezahlen»;
    - hat sich der Rest seither geändert (Zahlung, Gegenbuchung) → nur «Offen sind noch CHF …», ohne auf
      einen Zahlteil zu zeigen, der nicht mehr passt.

    Ob der Zahlteil überhaupt gedruckt werden konnte (IBAN, ``qrbill.problem``), entscheidet dieselbe
    Gesellschaft wie bei der Rechnung – hätte die Gutschrift keinen, hätte auch die Rechnung keinen. ◄◄"""
    from . import payments, reminders, replacing
    instead = replacing.note(db, doc)
    if instead:
        return instead
    voucher = payments.voucher_by_invoice_number(db, objects.obj_nr(doc.object_id))
    if voucher is None:
        return None
    state = next((s for s in reminders.of_voucher(db, voucher) if s.event.document_id == doc.id), None)
    if state is None or state.credited <= 0 or not state.owed:
        return None
    last = (db.query(MoneyEvent).filter(MoneyEvent.credits_id == state.event.id, MoneyEvent.kind == money.CREDIT)
            .order_by(MoneyEvent.id.desc()).first())
    paper_ = db.get(Document, last.document_id) if last is not None and last.document_id else None
    if last is None or paper_ is None:
        return None
    slip = reminders.open_then(db, voucher, state.event.id, last.id)
    if not carries_slip(slip):
        return None
    code = voucher.currency
    amount = f"{code} {cur.shown(state.open, code)}"
    with tongue.speaking(beleg.language_of(db, doc)):
        if slip != state.open:
            return say("Offen sind noch {amount}.", amount=amount)
        return say("Offen sind noch {amount} (Gutschrift {number} vom {day}). Bitte mit dem Zahlteil der Gutschrift "
                   "bezahlen – der Zahlteil dieser Rechnung gilt nicht mehr.", amount=amount,
                   number=objects.obj_nr(paper_.object_id), day=clock.day(last.doc_date))


def _out(word: str, html: str, gross: Decimal, c_voucher: Voucher, db: Session, day: date) -> dict[str, Any]:
    return {"word": word, "number": None, "html": html, "gross": cur.money(gross, c_voucher.currency),
            "period": periods.booking_period(db, c_voucher.company_object_id, day),
            "document_object_id": None, "journal_no": None}


@beleg.spoken
def lead(db: Session, c: CreditDraft) -> str:
    """Der Satz der Mail (``money.credit_lead``) – mit dem Saldo, wie er nach dieser Gutschrift stünde."""
    from . import payments
    after = payments.balance_of(db, c.voucher, [money.Entry(money.CREDIT, c.gross)])
    return money.credit_lead(amount=c.gross, invoice=c.invoice.number, after=after, currency=c.voucher.currency)


def preview(db: Session, actor: Optional[UserProfile], order_nr: int, data: Any) -> dict[str, Any]:
    """Die Gutschrift, wie sie freigegeben würde – ohne Nummer, mit dem Satz der Mail (``lead``); zieht und
    speichert nichts."""
    c = draft(db, actor, order_nr, data)
    return {**_out(ART, paper(db, c, None), c.gross, c.voucher, db, c.doc_date), "lead": lead(db, c)}


def francs(db: Session, c: CreditDraft) -> list[tuple[Decimal, Decimal]]:
    """►► **Die Franken je Zeile einer Gutschrift** (E5b-1, D5) – zum Kurs ihrer Rechnung (``fx.chf_lines``); nimmt
    sie den ganzen Rest eines Steuercodes (Netto und Steuer = Rechnung − alle Gutschriften davor), bekommt sie den
    Rest in Franken: Rechnung und Gutschriften heben sich in CHF genau auf, auch nach Teilgutschriften (sonst
    bliebe die Rundung je Gutschrift als Rappen stehen). In CHF die Beträge selbst. ◄◄"""
    rate = fx.of_event(c.invoice.event)
    base = fx.chf_lines(rate, c.rows)
    if rate is None:
        return base
    ids = [c.invoice.event.id] + [e.id for e in c.invoice.credits]
    zero = (Decimal(0),) * 4
    whole: dict[str, tuple[Decimal, ...]] = {}
    done: dict[str, tuple[Decimal, ...]] = {}
    for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id.in_(ids)):
        into = whole if ln.money_event_id == c.invoice.event.id else done
        into[ln.tax_code] = tuple(a + b for a, b in zip(into.get(ln.tax_code, zero),
                                                         (ln.net, ln.tax, ln.net_chf, ln.tax_chf)))
    left = {code: tuple(a - b for a, b in zip(w, done.get(code, zero))) for code, w in whole.items()}
    return money.rest_chf(c.rows, base, left)


def book(db: Session, actor: Optional[UserProfile], c: CreditDraft) -> tuple[MoneyEvent, Document]:
    event, doc = invoices._issue(
        db, actor, c.order, c.voucher, kind=money.CREDIT, art=ART, bill=c.bill,
        html_of=lambda nr: paper(db, c, nr), doc_date=c.doc_date, service=(None, None), rows=c.rows,
        gross=c.gross, credits=c.invoice.event, reason=c.reason, facts={"Rechnung": c.invoice.number},
        rate=fx.of_event(c.invoice.event), chf=francs(db, c))
    for line, quantity, net in c.lines:
        db.add(CreditLine(money_event_id=event.id, voucher_line_id=line.id, quantity=quantity, net=net))
    db.flush()
    return event, doc


def release(db: Session, actor: Optional[UserProfile], order_nr: int, data: Any
            ) -> tuple[MoneyEvent, Document]:
    """►►► **Gutschrift stellen** – Nummer, Papier (Feld ``money.credit``), Geldereignis ``credit`` mit
    ihrer Rechnung und dem Grund, je Position eine Zeile ``credit_lines``; geprüft unter der Sperre des
    Belegs – zwei gleichzeitige gehen zusammen nie über die Rechnung (G3). ◄◄◄"""
    beleg.lock(db, beleg.order_of(db, order_nr))
    return book(db, actor, draft(db, actor, order_nr, data))


# ---------------------------------------------------------------------------
# Der Storno
# ---------------------------------------------------------------------------

def cancel_problem(db: Session, order: Order, voucher: Optional[Voucher]) -> Optional[str]:
    """►►► **Warum sich der Auftrag nicht stornieren lässt** – oder ``None`` (S1, S5): er ist nicht schon
    storniert. ◄◄◄ Auch ein leerer Auftrag lässt sich stornieren (Runde A, 22.12.2026): jeder offene Auftrag ist eine
    Aufgabe oder wartet – ein versehentlich angelegter liesse sich sonst nie abschliessen."""
    nr = objects.obj_nr(order.object_id)
    row = beleg.cancellation_of(db, voucher)
    if row is not None:
        return (f"Der Auftrag {nr} ist schon storniert ({beleg.cancelled_words(row)}) – ein Storno wird "
                f"nicht zurückgenommen; ein neuer Auftrag ist der Weg.")
    return None


def assert_cancel(db: Session, actor: Optional[UserProfile], order: Order, voucher: Optional[Voucher]) -> None:
    """Dieselbe Regel als Tor – das Recht ``money.issue``, dann 409 ``cancelled``."""
    if actor is not None:
        policy.require(actor, "money.issue")
    why = cancel_problem(db, order, voucher)
    if why:
        raise Conflict(why, code="cancelled")


@dataclass
class FeeDraft:
    """Die Rechnung «Stornogebühr» – eine Zeile, mit Zahlteil (``invoices._payslip`` liest ``rest``,
    ``voucher``, ``bill``)."""

    order: Order
    voucher: Voucher
    bill: dict[str, Any]
    text: str
    net: Decimal
    code: str
    rows: list[dict[str, str]]
    doc_date: date
    #: Der Rechtsgrund (``money.FEE_KINDS``) – Entgelt oder Schadenersatz.
    kind: str = money.FEE_REMUNERATION
    #: Der Kurs (E5b-1) – in CHF ``None``.
    fx: Optional[fx.Fx] = None
    reference: str = ""
    #: Zur Vergütung die Annullierungsentschädigung (AGB 12.2) – eine zweite Zeile ohne MWST; sonst 0.
    damages: Decimal = Decimal(0)
    #: Der Saldo nach allen Gutschriften und dieser Gebühr (``_after``) – ein Guthaben der Partei deckt sie.
    after: Optional[money.Balance] = None

    @property
    def gross(self) -> Decimal:
        return sum((Decimal(r["net"]) + Decimal(r["tax"]) for r in self.rows), Decimal(0))

    @property
    def rest(self) -> Decimal:
        """Was von der Gebühr zu bezahlen bleibt – der Betrag des Zahlteils; bis zur Toleranz nichts."""
        rest = self.gross if self.after is None else min(self.gross, self.after.open)
        return rest if rest > money.TOLERANCE else Decimal(0)

    @property
    def back(self) -> Decimal:
        """Was die Partei nach der Gebühr noch zurückbekommt."""
        return money.refundable(self.after) if self.after is not None else Decimal(0)


@dataclass
class CancelDraft:
    order: Order
    voucher: Voucher
    reason: str
    credits: list[CreditDraft]
    fee: Optional[FeeDraft]


def fee_codes(db: Session, order: Order, voucher: Voucher, bill: dict[str, Any]) -> tuple[str, ...]:
    """►► **Die Codes einer Vergütung erbrachter Leistung** – die Codes, die an den Positionen des Auftrags
    wählbar sind (die Vergütung folgt der Leistung); ohne Position die einer Dienstleistung. ◄◄"""
    rows = beleg.lines_of(db, voucher)
    found = [c for ln in rows for c in beleg.allowed(bill, ln.kind, ln.work_place, voucher=voucher, rows=rows)]
    return tuple(dict.fromkeys(found)) or beleg.allowed(bill, vat_place.SERVICE, voucher=voucher)


def _fee(db: Session, order: Order, voucher: Voucher, data: Any, day: date) -> Optional[FeeDraft]:
    """Die Gebühr aus der Eingabe – Rechtsgrund Pflicht ohne Vorbelegung (A1, G, ``money.assert_fee``): die
    Vergütung erbrachter Leistung mit dem Code der Leistung (``fee_codes``) und dem Halt des Orts der Leistung
    (``money.assert_place``), die Annullierungsentschädigung
    ohne MWST (Code ``damages``), immer wählbar (Inhaber 20.12.2026); Betrag
    netto > 0, mit einem Satz für heute."""
    if data is None:
        return None
    bill = beleg.billing(db, order)
    if getattr(data, "kind", None) == money.FEE_REMUNERATION:
        # Die Vergütung erbrachter Leistung ist Entgelt mit dem Code der Leistung – sie hält wie jedes Papier am
        # Ort der Leistung (G), vor der Wahl des Codes (der folgt erst aus der Antwort, z. B. «Wo und woran?»).
        # Die Annullierungsentschädigung ist Schadenersatz, keine Leistung: kein Ort, kein Halt.
        beleg.assert_place(db, order, voucher, field="fee.kind", bill=bill)
    code = money.assert_fee(getattr(data, "kind", None), data.tax_code, fee_codes(db, order, voucher, bill))
    net = _fee_amount(data.net, voucher, "Die Stornogebühr", "fee.net")
    extra = Decimal(0)
    if (data.damages or "").strip():
        if data.kind != money.FEE_REMUNERATION:
            raise Invalid("Die Entschädigung dazu gibt es nur neben einer Vergütung – sonst gehört ihr Betrag ins Feld «Betrag netto».",
                          field="fee.damages")
        extra = _fee_amount(data.damages, voucher, "Die Annullierungsentschädigung", "fee.damages")
    problem = money.rate_problem(code, day, day)
    if problem:
        raise Invalid(problem, field="fee.tax_code")
    seller.assert_ready(sites.require_own(db, order.company_object_id), [code], day, bill=bill)
    with tongue.speaking(voucher.language):
        text = (data.text or "").strip() or say(money.FEE_KINDS[money.FEE_DAMAGES] if data.kind == money.FEE_DAMAGES
                                                else money.FEE_TEXT)
    parts = [(code, net), *([(money.DAMAGES, extra)] if extra else [])]
    rows = money.split(parts, voucher.currency, day)
    return FeeDraft(order=order, voucher=voucher, bill=bill, text=text, net=net, code=code, rows=rows,
                    doc_date=day, kind=data.kind, fx=fx.freeze(db, voucher.currency, day),
                    reference=invoices.reference_of(data), damages=extra)


def _fee_amount(raw: Any, voucher: Voucher, what: str, field: str) -> Decimal:
    net = _value(raw, field)
    if net is None or net <= 0 or net != cur.round_to(net, voucher.currency) or net > beleg.MAX_PRICE:
        raise Invalid(f"{what} ist ein Betrag netto über 0, auf {voucher.currency} gerundet («500.00»).", field=field)
    return net


def cancel_draft(db: Session, actor: Optional[UserProfile], order_nr: int, data: Any) -> CancelDraft:
    """►► **Was der Storno tut** – je Rechnung mit Rest eine Gutschrift «ganze Rechnung» (Grund «Storno»),
    dazu die Gebühr; oder die Abweisung. ◄◄"""
    from . import payments
    order = beleg.order_of(db, order_nr)
    assert_cancel(db, actor, order, beleg.voucher_of(db, order))
    voucher = beleg.voucher_of(db, order, create=True)       # ein leerer Auftrag bekommt ihn erst hier
    assert voucher is not None
    reason = (data.reason or "").strip()
    if not reason:
        raise Invalid("Ein Storno braucht seinen Grund (intern; auf dem Papier steht «Storno»).",
                      field="reason")
    day = clock.today()
    bill = beleg.billing(db, order)
    credits = [CreditDraft(order=order, voucher=voucher, bill=bill, invoice=b, mode=money.BY_WHOLE,
                           reason=money.STORNO_REASON, rows=money.credit_whole(b.left), doc_date=day)
               for b in bills(db, voucher) if b.gross != 0 and b.left]
    fee = _fee(db, order, voucher, getattr(data, "fee", None), day)
    if fee is not None:
        fee.after = payments.balance_after_cancel(db, voucher, [
            *(money.Entry(money.CREDIT, c.gross) for c in credits), money.Entry(money.FEE, fee.gross)])
    return CancelDraft(order=order, voucher=voucher, reason=reason, credits=credits, fee=fee)


#: Der Satz unter der Stornogebühr, wenn die Partei schon mehr bezahlt hat.
FEE_BACK = "Was Sie darüber hinaus bezahlt haben ({amount}), überweisen wir Ihnen zurück."


@beleg.spoken
def fee_paper(db: Session, f: FeeDraft, number_: Optional[str]) -> str:
    """►► **Das Papier der Rechnung «Stornogebühr»** – eine Zeile (mit Entschädigung dazu zwei), Steuer, Total, Zahlteil über das, was nach dem
    Guthaben der Partei bleibt (gedeckt: keiner, statt dessen «Verrechnet mit Ihrer Zahlung»); Faden wie jede
    Rechnung (Auftrag, angenommene Offerte). Als Annullierungsentschädigung ohne Netto, ohne MWST und ohne
    Vermerk (G); die Zeile nennt die Klausel. ◄◄"""
    company = sites.require_own(db, f.order.company_object_id)
    code = f.voucher.currency
    taxed = [r for r in f.rows if money.CODES[r["code"]].taxable]
    lines = [(f.text, f.net), *([(say(money.FEE_KINDS[money.FEE_DAMAGES]), f.damages)] if f.damages else [])]
    facts = [(say("Leistungsdatum"), clock.day(f.doc_date))]
    if f.rest:
        facts.append((say("Zahlbar bis"), clock.day(f.doc_date + timedelta(days=f.voucher.due_days))))
    if f.bill.get("uid"):
        facts.append((say("Ihre UID"), beleg.uid(f.bill["uid"])))
    facts += invoices.reference_line(f.reference)
    doc = a4.Doc(word=say(invoices.ART), number=number_ or say(invoices.NO_NUMBER), to=beleg.addressee(f.bill),
                 day=clock.day(f.doc_date), refs=invoices.thread_of(db, f.order, f.voucher), facts=facts,
                 lines=[a4.Line(qty="1", name=name, sub="", price=invoices._shown(net, code), amount=invoices._shown(net, code))
                        for name, net in lines],
                 currency=code,
                 sums=[(say("Netto"), invoices._shown(f.net + f.damages, code)), *(invoices.tax_line(r, code) for r in taxed)] if taxed else [],
                 notes=invoices.law_notes(f.rows) + invoices.rate_notes(f.voucher, f.fx, f.rows)
                 + ([say(FEE_BACK, amount=f"{code} {cur.shown(f.back, code)}")] if f.back > money.TOLERANCE else []),
                 total=invoices._shown(f.gross, code),
                 received=[(say("Verrechnet mit Ihrer Zahlung"), "−" + invoices._shown(f.gross - f.rest, code))]
                 if f.rest != f.gross else [],
                 rest=invoices._shown(f.rest, code) if f.rest != f.gross else "",
                 payslip=invoices._payslip(f, company, number_), sender=invoices.sender_of(company))
    return a4.render(doc)


def cancel_preview(db: Session, actor: Optional[UserProfile], order_nr: int, data: Any) -> dict[str, Any]:
    """Die Papiere des Storno, wie sie entstünden – ohne Nummer, mit dem Satz der Mail (``lead``, leer ohne
    Papier); nichts gespeichert."""
    s = cancel_draft(db, actor, order_nr, data)
    papers = [_out(ART, paper(db, c, None), c.gross, s.voucher, db, c.doc_date) for c in s.credits]
    if s.fee is not None:
        papers.append(_out(invoices.ART, fee_paper(db, s.fee, None), s.fee.gross, s.voucher, db,
                           s.fee.doc_date))
    with tongue.speaking(s.voucher.language):
        text = money.storno_lead(credits=len(s.credits), fee=s.fee is not None) if papers else ""
    return {"papers": papers, "lead": text}


def cancel(db: Session, actor: Optional[UserProfile], order_nr: int, data: Any) -> list[Document]:
    """►►► **«Auftrag stornieren»** (S2) – in EINER Transaktion unter der Sperre des Belegs: die
    Gutschriften, die Rechnung «Stornogebühr», die Tatsache ``cancellations``, Ereignis
    ``money.cancel``. Gibt die Papiere zurück (Gutschriften, dann die Gebühr). ◄◄◄"""
    beleg.lock(db, beleg.order_of(db, order_nr))
    s = cancel_draft(db, actor, order_nr, data)
    if s.fee is not None:
        seller.assert_payable(sites.require_own(db, s.voucher.company_object_id), s.fee.rest)
    docs = [book(db, actor, c)[1] for c in s.credits]
    fee_event = None
    if s.fee is not None:
        f = s.fee
        fee_event, doc = invoices._issue(
            db, actor, f.order, f.voucher, kind=money.FEE, art=invoices.ART, bill=f.bill,
            html_of=lambda nr: fee_paper(db, f, nr), doc_date=f.doc_date, service=(f.doc_date, None),
            rows=f.rows, gross=f.gross, rate=f.fx, facts=dict(invoices.reference_facts(f.reference)))
        docs.append(doc)
    db.add(Cancellation(voucher_id=s.voucher.id, reason=s.reason,
                        fee_event_id=fee_event.id if fee_event is not None else None,
                        fee_kind=s.fee.kind if s.fee is not None else None,
                        created_by=actor.id if actor is not None else None))
    db.flush()
    log.event(db, "money.cancel", s.order.object_id,
              {"credits": [d.object_id for d in docs[:len(s.credits)]],
               "fee": docs[-1].object_id if fee_event is not None else None,
               "fee_kind": s.fee.kind if s.fee is not None else None})
    return docs


# ---------------------------------------------------------------------------
# Die Mail trägt die Papiere
# ---------------------------------------------------------------------------

def _placeholder(art: str) -> Document:
    return Document(object_id=None, art=art, name=invoices.NO_NUMBER, mime="text/html", source="invoice",
                    viewers=None)


def paper_for_mail(db: Session, actor: UserProfile, order_nr: int, data: Any, preview_only: bool
                   ) -> list[Document]:
    """«Freigeben und senden» für die Gutschrift (``data.credit``) bzw. den Storno (``data.cancel`` – alle
    seine Papiere in einer Mail, Betreff das erste). In der Vorschau nur Papiere ohne Nummer."""
    if data.paper == "credit":
        if data.credit is None:
            raise Invalid("Was gutgeschrieben wird, fehlt (`credit`).", field="credit")
        if preview_only:
            draft(db, actor, order_nr, data.credit)          # dieselben Abweisungen wie die Freigabe
            return [_placeholder(ART)]
        return [release(db, actor, order_nr, data.credit)[1]]
    if data.cancel is None:
        raise Invalid("Der Grund des Storno fehlt (`cancel`).", field="cancel")
    s = cancel_draft(db, actor, order_nr, data.cancel)
    if not s.credits and s.fee is None:
        raise Invalid("Dieser Storno stellt kein Papier (keine Rechnung, keine Gebühr) – stornieren ohne "
                      "Mail.", field="invoice")
    if preview_only:
        return [_placeholder(ART) for _ in s.credits] + ([_placeholder(invoices.ART)] if s.fee else [])
    return cancel(db, actor, order_nr, data.cancel)


# ---------------------------------------------------------------------------
# Was der Abschnitt «Geld» zeigt (E5a)
# ---------------------------------------------------------------------------

def view(db: Session, order: Order, voucher: Optional[Voucher], viewer: Optional[UserProfile] = None
         ) -> dict[str, Any]:
    """►► **Je Rechnung Gutschrift und Mahnung, dazu Storno und Lieferstopp** – jede Handlung mit ``may_*``
    und Satz (R84): ``may_credit`` / ``credit_why`` mit dem Rest je Satz und je Position, offen je Rechnung,
    die Mahnungen und die nächste Stufe (``may_remind`` / ``remind_why``), ``may_cancel`` / ``cancel_why``,
    die Gutschriften; zur Stornogebühr die Codes einer Vergütung (``fee_codes``). ◄◄"""
    from . import reminders, replacing
    today = clock.today()
    who = policy.problem(viewer, "money.issue")      # wer es tut – erst, wenn sonst nichts fehlt
    found = bills(db, voucher)
    states = {s.event.id: s for s in reminders.of_voucher(db, voucher)}
    rows = []
    for b in found:
        row = invoices.issued_out(db, b.event)
        why = credit_problem(db, voucher, b) or who
        assert voucher is not None
        whole, part = credit_effect(db, voucher, b)
        row.update({"credited": cur.money(b.credited, voucher.currency),
                    "credit_left": b.left, "may_credit": why is None, "credit_why": why,
                    "credit_whole": whole, "credit_part": part, "credit_whole_why": taken_problem(db, voucher, b),
                    **replacing.out(db, order, voucher, found, b, who),
                    "lines_left": [{"line": x.id, "pos": x.pos, "text": x.text, "unit": x.unit,
                                    "quantity": money.qty_text(x.quantity),
                                    "net": cur.money(x.net, voucher.currency)}
                                   for x in lines_left(db, voucher, b) if x.net > 0]})
        if b.event.id in states:
            row.update(reminders.out(db, states[b.event.id], voucher, today, viewer))
        if row["replaced_by"]:
            row["state"] = "replaced"
        rows.append(row)
    credit_events = [c for b in found for c in b.credits]
    gone = beleg.cancellation_of(db, voucher)
    why_cancel = cancel_problem(db, order, voucher) or who
    return {"invoices": rows,
            "credits": [invoices.issued_out(db, c) for c in sorted(credit_events, key=lambda e: e.id)],
            "cancelled": gone is not None, "cancelled_words": beleg.cancelled_words(gone) if gone else None,
            "cancelled_reason": gone.reason if gone else None,
            "cancelled_by": people.name_by_id(db, gone.created_by) if gone else None,
            "may_cancel": why_cancel is None, "cancel_why": why_cancel,
            "cancel_credits": sum(1 for b in found if b.gross != 0 and b.left) if gone is None else 0,
            "fee_codes": list(fee_codes(db, order, voucher, beleg.billing(db, order))) if voucher else [],
            "delivery_hint": reminders.hint(db, order, voucher)}
