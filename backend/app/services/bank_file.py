"""►►► **Die Bankdatei einlesen** – Gutschriften aus camt.054/camt.053 den Rechnungen zuordnen und
buchen (Neubau E3, Soll ``docs/konzept/neubau/e3-geld-herein.md`` «Bankdatei»). ◄◄◄

* ``preview`` – je Gutschrift *zugeordnet* (``matched``: Rechnung, Partei, offen), *schon erfasst*
  (``known``: die Referenz der Bank kennt das ERP) oder *ohne Zuordnung* (``unmatched`` mit Satz);
  schreibt nichts.
* ``book`` – dieselbe Zuordnung, frisch gerechnet; bucht jede zugeordnete Gutschrift über
  ``payments.record`` (die EINE Stelle, Weg ``bank``, Referenz = die der Bank, Quelle
  ``payments.BANK_FILE``) und legt die Datei als Dokument «Bankauszug» an die Gesellschaft – in
  derselben Anfrage. Dieselbe Datei zweimal bucht nichts doppelt (die Referenz ist je Gesellschaft
  eindeutig) und legt kein zweites Dokument an (dieselbe Datei ist dasselbe Dokument).

Gelesen wird die Datei rein in ``domain/camt``; zugeordnet über die strukturierte Referenz
(``RF…`` oder QR-Referenz → Rechnungsnummer → Beleg, ``payments.voucher_by_invoice_number``).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import camt, money, policy
from ..domain import currency as cur
from ..models import Document, MoneyEvent, UserProfile, Voucher
from . import documents, objects, payments, record_labels, sites

#: Die Art des Dokuments einer eingelesenen Bankdatei.
ART = "Bankauszug"
MATCHED, KNOWN, UNMATCHED = "matched", "known", "unmatched"


def _invoice_of(db: Session, voucher: Voucher) -> Optional[int]:
    """Die Nummer der (ersten) Rechnung eines Belegs – jede Art (E4)."""
    row = (db.query(Document.object_id).join(MoneyEvent, MoneyEvent.document_id == Document.id)
           .filter(MoneyEvent.voucher_id == voucher.id, MoneyEvent.kind.in_(list(money.INVOICE_KINDS)))
           .order_by(MoneyEvent.id).first())
    return row[0] if row else None


def _invoice_out(db: Session, voucher: Voucher, open_: Decimal) -> dict[str, Any]:
    party = voucher.party_object_id
    named = record_labels.labels(db, [party]).get(party)
    return {"number": objects.obj_nr(_invoice_of(db, voucher)),
            "order_object_id": payments.place_of(db, voucher),
            "party": {"object_id": party, "name": named.name if named else None},
            "open": cur.money(open_, voucher.currency)}


def paid_of(c: camt.Credit, voucher: Voucher) -> Optional[tuple[Decimal, Optional[Decimal]]]:
    """►► **Was die Gutschrift an die Rechnung zahlt** (E5b-1, W9): in CHF ihr Betrag; in Fremdwährung der Betrag
    aus ``InstdAmt`` in der Währung der Rechnung und die gutgeschriebenen CHF aus ``Amt`` – ohne ihn ``None``. ◄◄"""
    if voucher.currency == money.HOME_CURRENCY:
        return c.amount, None
    if c.instructed is None or c.instructed[1] != voucher.currency:
        return None
    return c.instructed[0], c.amount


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
    return None


def _rows(db: Session, company: int, credits: list[camt.Credit]
          ) -> list[tuple[dict[str, Any], Optional[Voucher]]]:
    """Je Gutschrift die Zeile – und der Beleg, wenn sie gebucht werden soll. Was offen ist, zählt
    die Gutschriften davor in derselben Datei mit (zwei Zahlungen auf eine Rechnung)."""
    open_left: dict[int, Decimal] = {}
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
        known = payments.reference_problem(db, company, c.key) is not None
        why = None if known else _unmatched_why(db, company, c, voucher, open_)
        state = KNOWN if known else UNMATCHED if why else MATCHED
        row = {"key": c.key, "day": c.day, "amount": f"{c.amount:.2f}", "currency": c.currency,
               "instructed": (f"{c.instructed[0]:.2f} {c.instructed[1]}" if c.instructed else None),
               "reference": c.reference, "debtor": c.debtor, "state": state, "reason": why,
               "invoice": _invoice_out(db, voucher, open_) if voucher is not None
               and open_ is not None and voucher.company_object_id == company else None}
        if state == MATCHED and voucher is not None and paid is not None:
            open_left[voucher.id] = open_left[voucher.id] - paid[0]
        out.append((row, voucher if state == MATCHED else None))
    return out


def preview(db: Session, actor: UserProfile, company: int, raw: bytes) -> dict[str, Any]:
    """►► **Die Vorschau** – je Gutschrift die Zuordnung; schreibt nichts. ◄◄"""
    policy.require(actor, "money.payment")
    sites.require_own(db, company)
    rows = _rows(db, company, camt.credits(raw))
    return {"rows": [r for r, _ in rows], "booked": 0, "document_object_id": None}


def book(db: Session, actor: UserProfile, company: int, raw: bytes,
         filename: Optional[str]) -> dict[str, Any]:
    """►►► **«Übernehmen»** – jede zugeordnete Gutschrift als Zahlung (``payments.record``, Weg
    ``bank``, Referenz der Bank, Valuta), die Datei als Dokument «Bankauszug» an der Gesellschaft;
    ganz oder gar nicht, in einer Anfrage. ◄◄◄

    Der Bankauszug zeigt jede Bewegung des Kontos – auch Löhne: er trägt das Schloss (wer ihn
    einliest; der Admin sieht ihn ohnehin)."""
    policy.require(actor, "money.payment")
    sites.require_own(db, company)
    credits = camt.credits(raw)
    rows = _rows(db, company, credits)
    booked = 0
    for (row, voucher), c in zip(rows, credits):
        if voucher is None:
            continue
        amount, chf = paid_of(c, voucher) or (c.amount, None)
        payments.record(db, actor, voucher, day=c.day, amount=amount, method="bank",
                        reference=c.key, source=payments.BANK_FILE, chf=chf)
        booked += 1
    days = sorted({c.day for c in credits})
    span = (f"{clock.day(days[0])}–{clock.day(days[-1])}" if len(days) > 1
            else clock.day(days[0]) if days else clock.day(clock.today()))
    doc, _ = documents.file(
        db, raw=raw, filename=filename or "bankdatei.xml", mime="application/xml", art=ART,
        name=f"Bankauszug {span}", source="bank", actor=actor,
        refs=[documents.RefIn(object_id=company)], viewers=[actor.object_id],
        facts={"Gutschriften": str(len(credits))})
    return {"rows": [r for r, _ in rows], "booked": booked, "document_object_id": doc.object_id}
