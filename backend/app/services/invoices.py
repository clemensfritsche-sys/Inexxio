"""►►► **Rechnung stellen – Vorschau und Freigabe** (R1, R5, R59, R60, R63, R66, R68; Tore T7,
T13; Bauplan E2). ◄◄◄

* ``preview`` – das A4-Papier, wie es freigegeben würde, **ohne Nummer** («wird bei der Freigabe
  vergeben»), der Zahlteil ohne QR-Code (ein Code mit falscher Referenz liesse sich bezahlen).
  Gezogen wird nichts, gespeichert nichts.
* ``release`` – **in EINER Transaktion**: Objektnummer ziehen → das Papier mit genau dieser
  Nummer setzen → das Dokument «Rechnung» ablegen (``documents.file`` mit der gezogenen Nummer)
  → das Geldereignis (Journalnummer, Periode, Belegdatum, Dokument) und je Steuercode eine
  Geldzeile. Auch eine Rechnung über 0 bekommt Papier und Nummer.
* ``paper_for_mail`` – «Freigeben und senden»: die Mail (``communication.create``) gibt mit
  ``MessageIn.invoice`` frei und trägt das Papier; in ihrer Vorschau entsteht nur ein Papier ohne
  Nummer, nie ein Dokument (``sending.PREVIEW``).

**Geldereignisse schreibt nur dieses Modul** (R59, Wächter in ``tests/test_geld.py``). Das
Rechnungspapier meldet sich bei ``documents.FROZEN`` an: es wird nie abgelöst und nie gelöscht
(R60) – korrigiert wird mit einer Gutschrift (E5).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import currency as cur
from ..domain import gates, money
from ..domain.errors import Conflict, Invalid
from ..models import Document, MoneyEvent, MoneyLine, Order, UserProfile, Voucher
from ..schemas.money import ServiceIn
from . import a4, address, documents, journal, legal, log, objects, periods, qrbill, sending, sites
from . import money as beleg

#: Was auf dem Papier statt der Nummer steht, solange es eine Vorschau ist.
NO_NUMBER = "wird bei der Freigabe vergeben"
#: Die Art des Dokuments und das Pflichtfeld am Auftrag.
ART = "Rechnung"
FIELD = "money.invoice"
#: Die Zeilen einer Anschrift, die im Inland nicht auf das Papier gehören.
HOME_LINES = ("CH", "Schweiz")


@dataclass
class Draft:
    """Was eine Rechnung braucht – zusammengetragen, noch ohne Nummer."""

    order: Order
    voucher: Voucher
    bill: dict[str, Any]
    lines: list[Any]
    split: list[dict[str, str]]
    sums: dict[str, str]
    doc_date: date
    tax_day: date
    service_from: Optional[date]
    service_to: Optional[date]
    codes: list[str] = field(default_factory=list)
    #: Vorauszahlungen mit Quittung (R65, ``payments.receipts``) – «Bereits erhalten».
    received: list[dict[str, Any]] = field(default_factory=list)

    @property
    def gross(self) -> Decimal:
        return Decimal(self.sums["gross"])

    @property
    def rest(self) -> Decimal:
        """Was nach den Vorauszahlungen noch zu bezahlen ist – der Betrag des Zahlteils."""
        return self.gross - sum((r["gross"] for r in self.received), Decimal(0))


# ---------------------------------------------------------------------------
# Darf gestellt werden?
# ---------------------------------------------------------------------------

def issue_problem(db: Session, order: Order, voucher: Optional[Voucher], day: date,
                  service: Optional[ServiceIn] = None) -> Optional[str]:
    """►► **Warum «Rechnung stellen» nicht geht** – oder ``None`` (R84: der Knopf sagt seinen
    Grund). Eine Rechnung je Beleg (Rechnungsart «Einzel»), Positionen, Tor T7, Hauswährung,
    Steuercodes nach Anschrift, Sätze über den Leistungszeitraum, kein Minus. ◄◄"""
    nr = objects.obj_nr(order.object_id)
    if beleg.issued(db, voucher):
        return f"Der Auftrag {nr} ist verrechnet – eine Einzelrechnung je Auftrag."
    rows = beleg.lines_of(db, voucher)
    if voucher is None or not rows:
        return f"Der Auftrag {nr} hat keine Position – eine Rechnung braucht mindestens eine."
    gate = gates.check("T7", beleg.content_of(db, order), [beleg.line_dict(ln) for ln in rows])
    if gate:
        return gate
    problem = money.currency_problem(voucher.currency)
    if problem:
        return problem
    bill = beleg.billing(db, order.party_object_id)
    for ln in rows:
        found = money.line_problem(kind=ln.kind, code=ln.tax_code, price=ln.price,
                                   zero_reason=ln.zero_reason, allowed=beleg.allowed(bill, ln.kind))
        if found:
            return f"Position {ln.pos} «{ln.text}»: {found[1]}"
    first, last = _span(service, day)
    for code in dict.fromkeys(ln.tax_code for ln in rows):
        problem = money.rate_problem(code, first, last)
        if problem:
            return problem
    if sum((money.line_net(ln.quantity, ln.price, voucher.currency) for ln in rows),
           Decimal(0)) < 0:
        return "Eine Rechnung geht nicht unter 0 – was zurückgeht, ist eine Gutschrift (E5)."
    return None


def _span(service: Optional[ServiceIn], day: date) -> tuple[date, date]:
    """Erster und letzter Tag der Leistung – ohne Angabe das Rechnungsdatum."""
    if service is None or service.service_from is None:
        if service is not None and service.service_to is not None:
            raise Invalid("Ein Leistungszeitraum braucht seinen Beginn.", field="service_from")
        return day, day
    last = service.service_to or service.service_from
    if last < service.service_from:
        raise Invalid(f"Der Leistungszeitraum endet ({last:%d.%m.%Y}) vor seinem Beginn "
                      f"({service.service_from:%d.%m.%Y}).", field="service_to")
    return service.service_from, last


def _draft(db: Session, order_nr: int, service: ServiceIn) -> Draft:
    """Alles, was die Rechnung braucht – oder die Abweisung mit dem Satz von ``issue_problem``."""
    order = beleg.order_of(db, order_nr)
    voucher = beleg.voucher_of(db, order)
    day = clock.today()
    why = issue_problem(db, order, voucher, day, service)
    if why:
        if beleg.issued(db, voucher):
            raise Conflict(why, code="issued")
        if voucher is not None:                       # das Tor mit seiner Art und seinem Code
            gates.require("T7", beleg.content_of(db, order),
                          [beleg.line_dict(ln) for ln in beleg.lines_of(db, voucher)])
        raise Invalid(why)
    assert voucher is not None
    from . import payments
    first, last = _span(service, day)
    rows = beleg.lines_of(db, voucher)
    split = money.split([(ln.tax_code, money.line_net(ln.quantity, ln.price, voucher.currency))
                         for ln in rows], voucher.currency, last)
    return Draft(order=order, voucher=voucher, bill=beleg.billing(db, order.party_object_id),
                 lines=rows, split=split, sums=money.totals(split, voucher.currency),
                 doc_date=day, tax_day=last,
                 service_from=service.service_from, service_to=service.service_to,
                 codes=list(dict.fromkeys(ln.tax_code for ln in rows)),
                 received=payments.receipts(db, voucher))


# ---------------------------------------------------------------------------
# Das Papier
# ---------------------------------------------------------------------------

def _shown(value: Any, code: str) -> str:
    return cur.shown(Decimal(value), code)


def _facts(d: Draft) -> list[tuple[str, str]]:
    facts = [("Auftrag", objects.obj_nr(d.order.object_id))]
    if d.service_from is not None and d.service_to not in (None, d.service_from):
        facts.append(("Leistungszeitraum", f"{clock.day(d.service_from)} – {clock.day(d.service_to)}"))
    else:
        facts.append(("Leistungsdatum", clock.day(d.service_from or d.doc_date)))
    # Die Frist steht nur hier, als Tag – keine zweite Zeile «Zahlungsfrist» darunter (Inhaber 19.12.2026).
    facts.append(("Zahlbar bis", clock.day(d.doc_date + timedelta(days=d.voucher.due_days))))
    if d.bill.get("uid"):
        facts.append(("Ihre UID", d.bill["uid"]))
    return facts


def _sums(d: Draft) -> tuple[list[tuple[str, str]], list[str]]:
    code = d.voucher.currency
    sums = [("Netto", _shown(d.sums["net"], code))]
    notes: list[str] = []
    for row in d.split:
        sums.append((f"MWST {row['word']} {Decimal(row['rate']):.1f} % auf "
                     f"{_shown(row['net'], code)}", _shown(row["tax"], code)))
        if row.get("note") and row["note"] not in notes:
            notes.append(row["note"])
    return sums, notes


def _creditor(company: Any) -> dict[str, Any]:
    seat = address.of_company(company)
    return {"name": sites.legal_name(company) or "",
            "street": seat["street1"] if seat["street1"] != address.DASH else None,
            "zip": seat["zip"] or None, "city": seat["city"] or None, "country": seat["country"]}


def _received(d: Draft) -> tuple[list[tuple[str, str]], str]:
    """Unter dem Total: «Bereits erhalten» je Quittung (Nr., Datum, Steuer je Satz) und «Noch zu
    bezahlen» (R65) – ohne Vorauszahlung nichts."""
    code = d.voucher.currency
    rows: list[tuple[str, str]] = []
    for r in d.received:
        rows.append((f"Bereits erhalten · Quittung {r['number']} vom {clock.day(r['day'])}",
                     "−" + _shown(r["gross"], code)))
        rows += [(f"darin MWST {x['word']} {Decimal(x['rate']):.1f} %", _shown(x["tax"], code))
                 for x in r["rows"]]
    return rows, (_shown(d.rest, code) if d.received else "")


def _payslip(d: Draft, company: Any, number: Optional[str]) -> Optional[a4.Payslip]:
    """Der Zahlteil – nur über einen positiven Betrag (nach Vorauszahlungen der Rest) und wo er gelten
    kann; in der Vorschau ohne Code und ohne Referenz (es gibt noch keine Nummer)."""
    creditor, gross, code = _creditor(company), d.rest, d.voucher.currency
    iban = getattr(company, "iban", None)
    if gross <= 0 or qrbill.problem(iban=iban, currency=code, amount=gross, creditor=creditor):
        return None
    debtor = {"name": d.bill.get("name") or "", "street": d.bill.get("street"), "street_nr": "",
              "zip": d.bill.get("zip"), "city": d.bill.get("city"), "country": d.bill.get("country")}
    if number is None:
        ref, qr = NO_NUMBER, f'<div style="padding:30% 6%;text-align:center">QR-Code: {NO_NUMBER}</div>'
    else:
        ref = qrbill.reference(number)
        qr = qrbill.svg(qrbill.payload(iban=iban or "", creditor=creditor, amount=gross,
                                       currency=code, debtor=debtor, number=number,
                                       message=f"Rechnung {number}"))
    plain = "".join((iban or "").split()).upper()
    return a4.Payslip(
        iban=" ".join(plain[i:i + 4] for i in range(0, len(plain), 4)),
        creditor=[creditor["name"], creditor.get("street") or "",
                  " ".join(x for x in (creditor.get("zip"), creditor.get("city")) if x)],
        # Der Zahlende steht nur da, wo er auch im Code steht (vollständige Anschrift) – sonst
        # das leere Feld «Zahlbar durch (Name/Adresse)».
        debtor=[x for x in (d.bill.get("name"), *(d.bill.get("address") or []))
                if x and x not in HOME_LINES] if qrbill.complete(debtor) else [],
        reference=" ".join(ref[i:i + 4] for i in range(0, len(ref), 4)) if number else ref,
        currency=code, amount=_shown(gross, code).replace("'", " "),
        info=f"Rechnung {number or NO_NUMBER}", qr_svg=qr)


def sender_of(company: Any) -> str:
    """Die Fusszeile eines Papiers: Name, Strasse, PLZ Ort, UID – eine Zeile (Rechnung, Quittung)."""
    seat = address.of_company(company)
    return " · ".join(x for x in (sites.legal_name(company) or "", seat.get("street1") or "",
                                  " ".join(y for y in (seat.get("zip"), seat.get("city")) if y),
                                  sites.uid_of(company) or "") if x and x != address.DASH)


def paper(db: Session, d: Draft, number: Optional[str]) -> str:
    """►►► **Das Papier der Rechnung** – ``number`` ``None`` = Vorschau. Dieselbe Funktion für
    Vorschau und Freigabe: was man sieht, ist, was gestellt wird. ◄◄◄"""
    company = sites.require_own(db, d.order.company_object_id)
    sender = sender_of(company)
    code = d.voucher.currency
    sums, notes = _sums(d)
    received, rest = _received(d)
    lines = [a4.Line(qty=f"{ln.quantity.normalize():f}" + (f" {ln.unit}" if ln.unit else ""),
                     name=ln.text,
                     sub=money.ZERO_REASONS.get(ln.zero_reason or "", ""),
                     price=_shown(ln.price, code),
                     amount=_shown(money.line_net(ln.quantity, ln.price, code), code))
             for ln in d.lines]
    doc = a4.Doc(word=money.paper_word(d.gross, d.codes), number=number or NO_NUMBER,
                 to=[x for x in (*d.bill.get("lines", []), *(d.bill.get("address") or [])[1:])
                     if x and x not in HOME_LINES],
                 day=clock.day(d.doc_date), facts=_facts(d), lines=lines, currency=code,
                 sums=sums, notes=notes, total=_shown(d.sums["gross"], code),
                 received=received, rest=rest,
                 payslip=_payslip(d, company, number), sender=sender,
                 terms_of=legal.text_of(db, company, legal.AGB))
    return a4.render(doc)


# ---------------------------------------------------------------------------
# Vorschau und Freigabe
# ---------------------------------------------------------------------------

def preview(db: Session, order_nr: int, service: ServiceIn) -> dict[str, Any]:
    """►► **Die Rechnung, wie sie freigegeben würde** – ohne Nummer; zieht und speichert nichts. ◄◄"""
    d = _draft(db, order_nr, service)
    return {"word": money.paper_word(d.gross, d.codes), "number": None,
            "html": paper(db, d, None), "gross": d.sums["gross"],
            "period": periods.booking_period(db, d.voucher.company_object_id, d.doc_date),
            "document_object_id": None, "journal_no": None}


def release(db: Session, actor: Optional[UserProfile], order_nr: int,
            service: ServiceIn) -> tuple[MoneyEvent, Document]:
    """►►► **Rechnung stellen** – Nummer, Papier, Dokument, Geldereignis, Geldzeilen in EINER
    Transaktion (R1, R5, R59). Die Periode ist die des Belegdatums, ist sie geschlossen, die
    nächste offene (R66); das Tor T13 hält, was dennoch in eine geschlossene fiele. ◄◄◄"""
    d = _draft(db, order_nr, service)
    company = d.voucher.company_object_id
    jno = journal.next_number(db, company)            # sperrt das Journal der Gesellschaft
    period = periods.booking_period(db, company, d.doc_date)
    gates.require("T13", periods.closed_until(db, company), period)
    nr = objects.next_object_id(db, "document")
    number = objects.obj_nr(nr)
    html = paper(db, d, number)
    party = d.order.party_object_id
    doc, _ = documents.file(
        db, raw=html.encode("utf-8"), filename=f"Rechnung-{number}.html", mime="text/html",
        art=ART, name=f"{number} · {d.bill.get('name') or objects.obj_nr(party)}",
        source="invoice", actor=actor, object_id=nr,
        refs=[documents.RefIn(object_id=d.order.object_id, field=FIELD),
              documents.RefIn(object_id=party)],
        facts={"Rechnung": number, "Auftrag": objects.obj_nr(d.order.object_id),
               "Total": f"{d.voucher.currency} {_shown(d.sums['gross'], d.voucher.currency)}"})
    event = MoneyEvent(journal_no=jno, company_object_id=company, kind=money.INVOICE,
                       party_object_id=party, voucher_id=d.voucher.id, document_id=doc.id,
                       doc_date=d.doc_date, tax_point=d.doc_date, period=period,
                       currency=d.voucher.currency, service_from=d.service_from,
                       service_to=d.service_to,
                       created_by=actor.id if actor is not None else None)
    db.add(event)
    db.flush()
    for row in d.split:
        db.add(MoneyLine(money_event_id=event.id, tax_code=row["code"],
                         rate=Decimal(row["rate"]), net=Decimal(row["net"]),
                         tax=Decimal(row["tax"])))
    db.flush()
    log.event(db, "money.invoice", d.order.object_id,
              {"document": nr, "journal_no": jno, "period": period.isoformat()})
    return event, doc


def issued_out(db: Session, event: MoneyEvent) -> dict[str, Any]:
    """Eine gestellte Rechnung, wie der Abschnitt sie zeigt – aus dem Geldereignis."""
    doc = db.get(Document, event.document_id) if event.document_id else None
    rows = db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id).all()
    gross = sum((ln.net + ln.tax for ln in rows), Decimal(0))
    return {"number": objects.obj_nr(doc.object_id) if doc is not None else None,
            "document_object_id": doc.object_id if doc is not None else None,
            "journal_no": event.journal_no, "doc_date": event.doc_date,
            "period": event.period, "gross": f"{gross:.2f}"}


# ---------------------------------------------------------------------------
# Anmeldungen: das Papier ist eingefroren, die Mail trägt es
# ---------------------------------------------------------------------------

def _frozen(db: Session, doc: Document) -> Optional[str]:
    """R60: das Papier eines Geldereignisses (Rechnung, Quittung) wird nie abgelöst und nie gelöscht."""
    if db.query(MoneyEvent.id).filter(MoneyEvent.document_id == doc.id).first() is None:
        return None
    if doc.art != ART:
        return (f"Die {doc.art} {objects.obj_nr(doc.object_id)} gehört zu einer Buchung – ihr Papier "
                f"wird nie abgelöst und nie gelöscht; falsch Erfasstes wird gegengebucht.")
    return (f"Die Rechnung {objects.obj_nr(doc.object_id)} ist gestellt – ihr Papier wird nie "
            f"abgelöst und nie gelöscht; korrigiert wird mit einer Gutschrift (E5).")


def paper_for_mail(db: Session, actor: UserProfile, order_nr: int, service: ServiceIn,
                   preview_only: bool) -> Document:
    """«Freigeben und senden»: freigeben und das Papier zurückgeben – in der Vorschau der Mail
    nur ein Papier ohne Nummer, das nie gespeichert wird (kein Dokument, keine Nummer)."""
    if not preview_only:
        return release(db, actor, order_nr, service)[1]
    _draft(db, order_nr, service)              # dieselben Abweisungen wie die Freigabe
    return Document(object_id=None, art=ART, name=NO_NUMBER, mime="text/html",
                    source="invoice", viewers=None)


documents.FROZEN.append(_frozen)
sending.INVOICE.append(paper_for_mail)
