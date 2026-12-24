"""►►► **Die Bankdatei einlesen** – Gutschriften aus camt.054/camt.053 den Rechnungen zuordnen und
buchen (Neubau E3, Soll ``docs/konzept/neubau/e3-geld-herein.md`` «Bankdatei»). ◄◄◄

* ``preview`` – je Gutschrift *zugeordnet* (``matched``: Rechnung, Partei, offen), *schon erfasst*
  (``known``: die Referenz der Bank kennt das ERP, oder ein Mensch hat die Bankzeile erklärt), *vielleicht schon erfasst* (``maybe``: am selben Beleg steht
  von Hand derselbe Betrag ohne Referenz der Bank, höchstens ``NEAR_DAYS`` daneben – gebucht nur, wenn ein Mensch
  sie wählt, nie abgewiesen) oder *ohne Zuordnung* (``unmatched`` mit Satz);
  schreibt nichts.
* ``book`` – dieselbe Zuordnung, frisch gerechnet; bucht jede zugeordnete Gutschrift über
  ``payments.record`` (die EINE Stelle, Weg ``bank``, Referenz = die der Bank, Quelle
  ``payments.BANK_FILE``) und legt die Datei als Dokument «Bankauszug» an die Gesellschaft – in
  derselben Anfrage. Dieselbe Datei zweimal bucht nichts doppelt (die Referenz ist je Gesellschaft
  eindeutig) und legt kein zweites Dokument an (dieselbe Datei ist dasselbe Dokument).

**Ein Kontoauszug** (camt.053) wird dabei **ganz** übernommen: jede Zeile und der Stand (``services/bank``, Buchhaltung 2a) –
auch wenn keine Zahlung zuzuordnen ist. Ein fremdes Konto oder ein Auszug, der nicht aufgeht, wird abgewiesen, bevor
irgendetwas gebucht ist.

Gelesen wird die Datei rein in ``domain/camt``; zugeordnet über die strukturierte Referenz
(``RF…`` oder QR-Referenz → Rechnungsnummer → Beleg, ``payments.voucher_by_invoice_number``).

**Belastungen** (E6-3, L16, eine eigene Gruppe ``debits``): was wir einem Lieferanten im E-Banking bezahlten. Eine
Belastung findet ihre Lieferantenrechnung **nur über die Zahlungsreferenz** (``expenses.bills_by_reference``: genau
eine Lieferantenrechnung derselben Gesellschaft mit dieser QR- bzw. RF-Referenz) – nie über Betrag oder Name; sonst
«ohne Zuordnung» mit Satz, und bezahlt wird von Hand beim Lieferanten. Gebucht wird sie über dieselbe Stelle
``payments.record`` am Ausgabe-Beleg (Weg ``bank``, Referenz der Bank); in Fremdwährung mit dem Betrag aus
``InstdAmt`` und den belasteten Franken (W9).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Callable, Iterable, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import camt, money, policy
from ..domain import currency as cur
from ..domain import iban as ib
from ..models import Document, MoneyEvent, UserProfile, Voucher
from . import bank, bank_explain, documents, expenses, objects, payments, record_labels, sites
from . import money as beleg

#: Die Art des Dokuments einer eingelesenen Bankdatei.
ART = "Bankauszug"
MATCHED, MAYBE, KNOWN, UNMATCHED = "matched", "maybe", "known", "unmatched"

#: So viele Tage neben der Valuta gilt eine Zahlung von Hand als vielleicht dieselbe.
NEAR_DAYS = payments.NEAR_DAYS


def _invoice_of(db: Session, voucher: Voucher) -> Optional[int]:
    """Die Nummer der (ersten) Rechnung eines Belegs, die nicht ersetzt ist – jede Art (E4)."""
    gone = beleg.replaced(db, voucher)
    first = next((e for e in beleg.billed(db, voucher) if e.id not in gone), None)
    doc = db.get(Document, first.document_id) if first is not None and first.document_id else None
    return doc.object_id if doc is not None else None


def _invoice_out(db: Session, voucher: Voucher, open_: Decimal) -> dict[str, Any]:
    party = voucher.party_object_id
    named = record_labels.labels(db, [party]).get(party)
    return {"number": objects.obj_nr(_invoice_of(db, voucher)),
            "order_object_id": payments.place_of(db, voucher),
            "party": {"object_id": party, "name": named.name if named else None},
            "open": cur.money(open_, voucher.currency)}


def paid_of(c: camt.Credit | camt.Debit, voucher: Voucher) -> Optional[tuple[Decimal, Optional[Decimal]]]:
    """►► **Was die Gutschrift an die Rechnung zahlt** (E5b-1, W9): in CHF ihr Betrag; in Fremdwährung der Betrag
    aus ``InstdAmt`` in der Währung der Rechnung und die gutgeschriebenen CHF aus ``Amt`` – ohne ihn ``None``. ◄◄"""
    if voucher.currency == money.HOME_CURRENCY:
        return c.amount, None
    if c.instructed is None or c.instructed[1] != voucher.currency:
        return None
    return c.instructed[0], c.amount


class _ByHand:
    """►► **«Vielleicht schon erfasst»** ◄◄ – dieselbe Zahlung einmal von Hand (ohne Referenz der Bank) oder unter einem anderen
    Schlüssel und noch einmal aus der Datei stünde doppelt im Journal. Je Zeile höchstens eine erfasste Zahlung, jede
    höchstens einmal; mehr als eine Warnung ist es nie."""

    def __init__(self, db: Session, chosen: Iterable[str], rows: Iterable[camt.Credit | camt.Debit]) -> None:
        self.db, self.chosen, self.used = db, set(chosen), set[int]()
        self.keys = {r.key for r in rows}
        #: Was in einer erklärten Bankzeile steckt, kam von der Bank (nur die erste ihrer Zahlungen trägt die Referenz).
        self.banked: Optional[dict[int, set[str]]] = None

    def why(self, row: camt.Credit | camt.Debit, voucher: Voucher, amount: Decimal, bill: Optional[int] = None) -> Optional[str]:
        return self._same_reference(row, voucher.company_object_id) or self._near(row, voucher, amount, bill)

    def _same_reference(self, row: camt.Credit | camt.Debit, company: int) -> Optional[str]:
        """►► **Die Bank nannte diese Referenz schon einmal, mit anderem Tag oder Betrag** ◄◄ – meint sie dieselbe Buchung oder eine
        zweite? Das weiss nur ein Mensch. Steht die frühere auch in dieser Datei, sind es zwei."""
        ref = camt.shown_key(row.key)
        if ref is None or row.key in self.chosen:
            return None
        known = next((k for k in bank_explain.used_keys(self.db, company, ref) if k not in self.keys), None)
        return known and (f"Vielleicht schon erfasst: die Bank nannte die Referenz «{ref}» schon einmal, mit anderem Tag oder "
                          f"Betrag. Nur wählen, wenn es eine zweite Zahlung ist.")

    def _near(self, row: camt.Credit | camt.Debit, voucher: Voucher, amount: Decimal, bill: Optional[int]) -> Optional[str]:
        """Derselbe Betrag an derselben Rechnung: von Hand in diesen Tagen – oder aus einer anderen Bankdatei am selben Tag, unter
        einem anderen Schlüssel (die Einzelheiten einer verteilten Sammelzeile; eine Referenz, die nur die Anzeige nennt)."""
        if self.banked is None:
            self.banked = bank_explain.banked(self.db, voucher.company_object_id)
        events = payments.events_of(self.db, voucher)
        undone = {e.reverses_id for e in events if e.reverses_id is not None}
        lines = payments.lines_by_event(self.db, events)
        for e in events:
            if (e.kind != money.PAYMENT or e.id in undone | self.used or e.method == money.ONLINE
                    or payments.gross_of(lines[e.id]) != amount):
                continue
            keys = {*self.banked.get(e.id, ()), *([e.reference] if e.reference else [])}
            if keys & self.keys or abs((e.doc_date - row.day).days) > (0 if keys else NEAR_DAYS):
                continue                         # die Datei nennt beide: es sind zwei
            if keys and None not in (bill, e.pays_id) and e.pays_id != bill:
                continue                         # die Bank bezahlte eine andere Rechnung dieses Lieferanten
            self.used.add(e.id)
            if row.key in self.chosen:
                return None
            how = "aus einer anderen Bankdatei" if keys else "von Hand"
            return f"Vielleicht schon erfasst: am {clock.day(e.doc_date)} ist {how} derselbe Betrag gebucht (Journal {e.journal_no})."
        return None


def more_than_open(paid: Optional[tuple[Decimal, Optional[Decimal]]], open_: Optional[Decimal], printed: Callable[[], Decimal],
                   code: str, what: str) -> Optional[str]:
    """►► **Mehr Geld, als an der Rechnung offen ist** – dann bezahlt es vermutlich mehrere: der Satz, sonst ``None``. ◄◄ Still an
    eine gebucht, bliebe die andere offen und würde gemahnt. Genau der gedruckte Betrag gehört dagegen zu ihr: jemand zahlte
    nach einer Gutschrift oder Teilzahlung noch einmal das ganze Papier – eine Überzahlung."""
    if paid is None or open_ is None or paid[0] - open_ <= money.TOLERANCE or abs(paid[0] - printed()) <= money.TOLERANCE:
        return None
    return (f"{code} {cur.shown(paid[0], code)} sind mehr, als an {what} offen ist ({code} {cur.shown(open_, code)}). Vermutlich "
            f"sind es mehrere Rechnungen: unter «Bank» auf die Rechnungen verteilen, sobald der Kontoauszug eingelesen ist, oder "
            f"jede Zahlung von Hand erfassen.")


def _gross(db: Session, event: MoneyEvent) -> Decimal:
    return payments.gross_of(payments.lines_by_event(db, [event])[event.id])


def _printed(db: Session, reference: str) -> Decimal:
    """Der Betrag der Rechnung, die die Referenz nennt – wie er auf dem Papier steht."""
    found = db.query(MoneyEvent).join(Document, Document.id == MoneyEvent.document_id).filter(
        Document.object_id == payments.invoice_number_of(reference), MoneyEvent.kind.in_(list(money.INVOICE_KINDS))).first()
    return _gross(db, found) if found is not None else Decimal(0)


def _unmatched_why(db: Session, company: int, c: camt.Credit, voucher: Optional[Voucher],
                   open_: Optional[Decimal]) -> Optional[str]:
    """►► Warum diese Gutschrift keiner Rechnung zugeordnet wird – oder ``None``. ◄◄"""
    if c.currency != money.HOME_CURRENCY:
        return f"Fremdwährung {c.currency or '(keine)'}."
    if voucher is not None and voucher.currency != money.HOME_CURRENCY and paid_of(c, voucher) is None:
        return (f"Die Rechnung ist in {voucher.currency} – die Gutschrift nennt keinen Betrag in {voucher.currency} "
                f"(InstdAmt); von Hand erfassen mit dem Betrag in CHF.")
    if c.amount <= 0:
        return "Kein Betrag über 0."
    if not c.reference:
        return "Keine Referenz."
    if voucher is None:
        nr = payments.invoice_number_of(c.reference)
        return (f"Rechnung {objects.obj_nr(nr)} unbekannt." if nr is not None
                else f"Die Referenz «{c.reference}» nennt keine unserer Rechnungen.")
    nr = objects.obj_nr(_invoice_of(db, voucher))
    if voucher.company_object_id != company:
        return f"Rechnung {nr} gehört zu einer anderen Gesellschaft."
    if c.day > clock.today():
        return f"Die Valuta {clock.day(c.day)} liegt in der Zukunft."
    if open_ is not None and open_ <= money.TOLERANCE:
        return f"Rechnung {nr} schon beglichen."
    paid = paid_of(c, voucher)
    if paid is not None and paid[1] is not None:
        # Der Betrag in CHF passt nicht zum Betrag der Rechnung (E5b-2, ``payments.chf_problem``: mehr als 10 %
        # neben dem Monatskurs) – diese Zeile bleibt ohne Zuordnung, die übrigen der Datei buchen.
        why = payments.chf_problem(db, voucher, "bank", payments.BANK_FILE, paid[1], amount=paid[0], day=c.day)
        if why:
            return why
    return more_than_open(paid, open_, lambda: _printed(db, c.reference), voucher.currency, f"Rechnung {nr}")


def _rows(db: Session, company: int, credits: list[camt.Credit], hand: _ByHand
          ) -> list[tuple[dict[str, Any], Optional[Voucher]]]:
    """Je Gutschrift die Zeile – und der Beleg, wenn sie gebucht werden soll. Was offen ist, zählt
    die Gutschriften davor in derselben Datei mit (zwei Zahlungen auf eine Rechnung)."""
    open_left: dict[int, Decimal] = {}
    said = bank_explain.explained_keys(db, company, [c.key for c in credits])
    out: list[tuple[dict[str, Any], Optional[Voucher]]] = []
    for c in credits:
        voucher = payments.voucher_by_invoice_number(db, c.reference) if c.reference else None
        open_ = None
        paid = None
        if voucher is not None:
            paid = paid_of(c, voucher)
            if voucher.id not in open_left:
                open_left[voucher.id] = payments.balance_of(db, voucher).open
            open_ = open_left[voucher.id]
        known = c.key in said or payments.reference_problem(db, company, c.key) is not None
        why = None if known else _unmatched_why(db, company, c, voucher, open_)
        state = KNOWN if known else UNMATCHED if why else MATCHED
        if state == MATCHED and voucher is not None and paid is not None:
            why = hand.why(c, voucher, paid[0])
            state = MAYBE if why else MATCHED
        row = {"key": c.key, "day": c.day, "amount": f"{c.amount:.2f}", "currency": c.currency,
               "instructed": (f"{c.instructed[0]:.2f} {c.instructed[1]}" if c.instructed else None),
               "reference": c.reference, "debtor": c.debtor, "state": state, "reason": why,
               "invoice": _invoice_out(db, voucher, open_) if voucher is not None
               and open_ is not None and voucher.company_object_id == company else None}
        if state == MATCHED and voucher is not None and paid is not None:
            open_left[voucher.id] = open_left[voucher.id] - paid[0]
        out.append((row, voucher if state == MATCHED else None))
    return out


# ---------------------------------------------------------------------------
# Belastungen (E6-3, L16) – nur über die Zahlungsreferenz der Lieferantenrechnung
# ---------------------------------------------------------------------------

#: Was nach jedem Satz «ohne Zuordnung» einer Belastung steht – der Weg, der bleibt.
BY_HAND = "nach dem Übernehmen unter «Bank» erklären."


def _bill_of(db: Session, company: int, d: camt.Debit) -> tuple[Optional[MoneyEvent], Optional[str]]:
    """►► **Die Lieferantenrechnung einer Belastung** – genau eine mit dieser Zahlungsreferenz bei dieser
    Gesellschaft (``expenses.bills_by_reference``); sonst ``None`` und der Satz, warum nicht. Betrag und Name
    zählen nie. ◄◄"""
    if not d.reference:
        return None, ("Keine Referenz – eine Belastung findet ihre Lieferantenrechnung nur über die Zahlungsreferenz; "
                      + BY_HAND)
    found = expenses.bills_by_reference(db, company, d.reference)
    if not found:
        return None, f"Keine Lieferantenrechnung dieser Gesellschaft trägt die Referenz «{d.reference}» – {BY_HAND}"
    if len(found) > 1:
        return None, (f"{len(found)} Lieferantenrechnungen tragen die Referenz «{d.reference}» – welche gemeint ist, "
                      f"weiss nur die Bank; {BY_HAND}")
    return found[0], None


def _debit_why(db: Session, d: camt.Debit, voucher: Voucher, bill: MoneyEvent, open_: Decimal) -> Optional[str]:
    """►► Warum diese Belastung trotz Referenz nicht gebucht wird – oder ``None``: Fremdwährung auf dem Konto, ohne
    Betrag in der Währung der Rechnung (``InstdAmt``), Valuta in der Zukunft, schon bezahlt, Franken ausser Kurs. ◄◄"""
    code = voucher.currency
    if code != money.HOME_CURRENCY and paid_of(d, voucher) is None:
        return (f"Die Lieferantenrechnung ist in {code} – die Belastung nennt keinen Betrag in {code} (InstdAmt); "
                f"{BY_HAND}")
    if d.day > clock.today():
        return f"Die Valuta {clock.day(d.day)} liegt in der Zukunft."
    if open_ <= money.TOLERANCE:
        return f"Lieferantenrechnung {bill.supplier_number} ist schon bezahlt."
    paid = paid_of(d, voucher)
    if paid is not None and paid[1] is not None:
        why = payments.chf_problem(db, voucher, "bank", payments.BANK_FILE, paid[1], amount=paid[0], day=d.day)
        if why:
            return why
    return more_than_open(paid, open_, lambda: _gross(db, bill), code, f"Lieferantenrechnung {bill.supplier_number}")


def _bill_out(db: Session, voucher: Voucher, bill: MoneyEvent, open_: Decimal) -> dict[str, Any]:
    party = voucher.party_object_id
    named = record_labels.labels(db, [party]).get(party)
    return {"number": bill.supplier_number, "place_object_id": payments.place_of(db, voucher),
            "party": {"object_id": party, "name": named.name if named else None},
            "open": cur.money(open_, voucher.currency), "currency": voucher.currency}


def _debit_rows(db: Session, company: int, debits: list[camt.Debit], hand: _ByHand
                ) -> list[tuple[dict[str, Any], Optional[Voucher], Optional[MoneyEvent]]]:
    """Je Belastung die Zeile – und der Ausgabe-Beleg, wenn sie gebucht werden soll. Was offen ist, ist der Rest
    **dieser** Lieferantenrechnung (``expenses.bills_of``) abzüglich der Belastungen davor in derselben Datei."""
    open_left: dict[int, Decimal] = {}
    said = bank_explain.explained_keys(db, company, [d.key for d in debits])
    out: list[tuple[dict[str, Any], Optional[Voucher], Optional[MoneyEvent]]] = []
    for d in debits:
        known = d.key in said or payments.reference_problem(db, company, d.key) is not None
        bill, why = (None, None) if known else _bill_of(db, company, d)
        voucher = db.get(Voucher, bill.voucher_id) if bill is not None and bill.voucher_id else None
        if not known and why is None and d.currency != money.HOME_CURRENCY:
            why = f"Fremdwährung {d.currency or '(keine)'}."
        elif not known and why is None and d.amount <= 0:
            why = "Kein Betrag über 0."
        open_ = None
        if bill is not None and voucher is not None:
            if bill.id not in open_left:
                rests = {b["id"]: Decimal(b["open"]) for b in expenses.bills_of(db, voucher)}
                open_left[bill.id] = rests.get(bill.id, Decimal(0))
            open_ = open_left[bill.id]
            why = why or _debit_why(db, d, voucher, bill, open_)
        state = KNOWN if known else UNMATCHED if why else MATCHED
        paid = paid_of(d, voucher) if voucher is not None else None
        if state == MATCHED and voucher is not None and paid is not None:
            why = hand.why(d, voucher, paid[0], bill.id if bill is not None else None)
            state = MAYBE if why else MATCHED
        row = {"key": d.key, "day": d.day, "amount": f"{d.amount:.2f}", "currency": d.currency,
               "instructed": (f"{d.instructed[0]:.2f} {d.instructed[1]}" if d.instructed else None),
               "reference": d.reference, "creditor": d.creditor, "state": state, "reason": why,
               "bill": _bill_out(db, voucher, bill, open_) if bill is not None and voucher is not None
               and open_ is not None else None}
        if state == MATCHED and bill is not None and paid is not None:
            open_left[bill.id] -= paid[0]
        out.append((row, voucher if state == MATCHED else None, bill if state == MATCHED else None))
    return out


def _statements_out(found: bank.Plan) -> dict[str, Any]:
    """Die Auszüge der Datei und was dazu zu sagen ist – leer bei einer Anzeige (camt.054)."""
    return {"statements": [{"iban": ib.grouped(p.statement.iban), "currency": p.statement.currency,
                            "start": p.statement.start, "end": p.statement.end, "opening": p.statement.opening,
                            "closing": p.statement.closing, "lines": len(p.statement.lines), "new": len(p.new),
                            "seen": p.seen} for p in found.parts],
            "notes": [*found.gaps, *bank.reversals(found)]}


def preview(db: Session, actor: UserProfile, company: int, raw: bytes) -> dict[str, Any]:
    """►► **Die Vorschau** – je Gutschrift und je Belastung die Zuordnung, dazu der Auszug; schreibt nichts. ◄◄"""
    policy.require(actor, "money.payment")
    found = bank.plan(db, sites.require_own(db, company), raw)
    credits, debits = camt.both(raw)
    hand = _ByHand(db, (), [*credits, *debits])
    rows = _rows(db, company, credits, hand)
    out = _debit_rows(db, company, debits, hand)
    return {"rows": [r for r, _ in rows], "debits": [r for r, _, _ in out], "booked": 0, "document_object_id": None,
            **_statements_out(found)}


def book(db: Session, actor: UserProfile, company: int, raw: bytes,
         filename: Optional[str], also: Iterable[str] = ()) -> dict[str, Any]:
    """►►► **«Übernehmen»** – jede zugeordnete Gutschrift und Belastung als Zahlung (``payments.record``, Weg
    ``bank``, Referenz der Bank, Valuta), die Datei als Dokument «Bankauszug» an der Gesellschaft;
    ganz oder gar nicht, in einer Anfrage. ◄◄◄ Was vielleicht schon von Hand erfasst ist (``MAYBE``), bucht sie nur,
    wenn ein Mensch die Zeile wählte (``also``: ihre Referenzen der Bank).

    Der Bankauszug zeigt jede Bewegung des Kontos – auch Löhne: er trägt das Schloss (wer ihn
    einliest; der Admin sieht ihn ohnehin)."""
    policy.require(actor, "money.payment")
    owner = sites.require_own(db, company)
    bank.lock(db, company)
    found = bank.plan(db, owner, raw)
    credits, debits = camt.both(raw)
    hand = _ByHand(db, also, [*credits, *debits])
    rows = _rows(db, company, credits, hand)
    out = _debit_rows(db, company, debits, hand)
    booked = 0
    pairs: list[tuple[Optional[Voucher], Optional[MoneyEvent], camt.Credit | camt.Debit]] = [
        *((v, None, c) for (_, v), c in zip(rows, credits)), *((v, b, d) for (_, v, b), d in zip(out, debits))]
    for voucher, bill, c in pairs:
        if voucher is None:
            continue
        amount, chf = paid_of(c, voucher) or (c.amount, None)
        # Eine Belastung bezahlt die Lieferantenrechnung ihrer Referenz (``pays``) – nicht der Reihe nach die älteste.
        payments.record(db, actor, voucher, day=c.day, amount=amount, method="bank",
                        reference=c.key, source=payments.BANK_FILE, chf=chf, pays=bill)
        booked += 1
    days = sorted({d for p in found.parts for d in (p.statement.start, p.statement.end)}
                  or {c.day for c in [*credits, *debits]})
    span = (f"{clock.day(days[0])}–{clock.day(days[-1])}" if len(days) > 1
            else clock.day(days[0]) if days else clock.day(clock.today()))
    doc, _ = documents.file(
        db, raw=raw, filename=filename or "bankdatei.xml", mime="application/xml", art=ART,
        name=f"Bankauszug {span}", source="bank", actor=actor,
        refs=[documents.RefIn(object_id=company)], viewers=[actor.object_id],
        facts={"Gutschriften": str(len(credits)), "Belastungen": str(len(debits))})
    bank.store(db, actor, owner, found, doc)
    return {"rows": [r for r, _ in rows], "debits": [r for r, _, _ in out], "booked": booked,
            "document_object_id": doc.object_id, **_statements_out(found)}
