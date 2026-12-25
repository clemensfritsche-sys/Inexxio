"""►►► **Jede Art Geldpapier einmal gestellt** – die Bühne für ``test_geld_sprachen``: dieselben Geschäfte, dieselben
Beträge, nur die Sprache des Belegs ist eine andere. ◄◄◄ Fest sind Tag, Namen und Adressen; die Nummern zieht das ERP."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal as D
from typing import Any, Callable, Optional

from app.core import clock
from app.domain import money
from app.models import CompanySettings, Document
from app.schemas.money import CancelIn, CreditIn, FeeIn, PartIn, ReminderIn, ReplaceIn, ServiceIn
from app.services import credits, fx, invoices, loops, offers, payments, reminders, replacing
from app.services import money as beleg
from tests.factories import party
from tests.test_geld import line, make_order
from tests.test_offerte_schluss import _accept, content

DAY = date(2027, 3, 10)


class Stage:
    """Personal, Tag und Sprache; ``order`` legt einen Auftrag mit Positionen an."""

    def __init__(self, db, staff, monkeypatch, language: Optional[str]):
        self.db, self.staff, self.language = db, staff, language
        self.day = DAY
        monkeypatch.setattr(clock, "today", lambda: self.day)
        self.found: dict[str, Document] = {}

    def order(self, *lines: Any, before: str = "nothing", percent: Optional[int] = None, country: str = "CH",
              vat: Optional[str] = None, firm: bool = True):
        who = party(self.db, "Rossier", form="SA", country=country, unique=False, firm=firm, first_name="Anna", last_name="Keller",
                    zip_code="78462" if country == "DE" else "1630", city="Konstanz" if country == "DE" else "Bulle")
        if vat:
            self.db.query(CompanySettings).filter(CompanySettings.object_id == who.company_object_id).one().vat_number = vat
        order = make_order(self.db, self.staff, content=content(before, percent), customer=who)
        beleg.set_currency(self.db, order.object_id, "CHF")
        if self.language:
            beleg.set_language(self.db, order.object_id, self.language)
        for ln in lines:
            beleg.add_line(self.db, order.object_id, ln)
        if any(ln.kind == "goods" for ln in lines):
            beleg.set_ownership(self.db, order.object_id, "party")
        return order

    def keep(self, name: str, doc: Document) -> Document:
        self.found[name] = doc
        return doc

    def pay(self, order, amount: str):
        return payments.record(self.db, self.staff, beleg.voucher_of(self.db, order), day=self.day, amount=D(amount), method="bank")

    def bill(self, order, **kw) -> Document:
        return invoices.release(self.db, self.staff, order.object_id, ServiceIn(**kw))[1]


def _nr(doc: Document) -> str:
    return f"{doc.object_id:09d}"


def _work(text: str = "Xaa", quantity: str = "2.5", price: str = "120.00", **kw):
    return line("work", text, quantity, price, unit="h", work_place="site", **kw)


def _staged(s: Stage) -> None:
    """Offerte mit Anzahlung, Anzahlung, Teilrechnung, Schlussrechnung, Teilgutschrift."""
    order = s.order(_work(), line("goods", "Xbb", "3", "400.00", unit="m"),
                    line("goods", "Xcc", "1", "0", zero_reason="muster"), before="deposit", percent=30)
    s.keep("offerte", offers.release(s.db, s.staff, order.object_id, None)[1])
    _accept(s.db, s.staff, order)
    s.keep("anzahlung", invoices.part_release(s.db, s.staff, order.object_id, "deposit", PartIn(percent=30))[1])
    s.pay(order, "486.45")
    s.keep("teilrechnung", invoices.part_release(s.db, s.staff, order.object_id, "partial", PartIn(amount="300"))[1])
    final = s.keep("schlussrechnung", s.bill(order, service_from=DAY - timedelta(days=9), service_to=DAY, reference="PO 4711"))
    _, doc = credits.release(s.db, s.staff, order.object_id, CreditIn(
        invoice=_nr(final), reason=money.CREDIT_REASONS[0], mode="rates", rates=[{"code": "normal", "gross": "50"}]))
    s.keep("gutschrift", doc)


def _replaced(s: Stage) -> None:
    order = s.order(_work())
    old = s.keep("rechnung", s.bill(order))
    new, credit = replacing.release(s.db, s.staff, order.object_id, ReplaceIn(invoice=_nr(old)))
    s.keep("ersatzrechnung", new)
    s.keep("gutschrift-ersatz", credit)


def _cancelled(s: Stage) -> None:
    for kind, code in (("remuneration", "normal"), ("damages", None)):
        order = s.order(_work())
        s.bill(order)
        docs = credits.cancel(s.db, s.staff, order.object_id, CancelIn(reason="weg", fee=FeeIn(net="100", kind=kind, tax_code=code)))
        s.keep(f"storno-{kind}", docs[0])
        s.keep(f"stornogebühr-{kind}", docs[1])


def _reminded(s: Stage) -> None:
    order = s.order(_work(), firm=False)
    nr = _nr(s.bill(order))
    s.day += timedelta(days=40)
    for level in (1, 2, 3):
        out = reminders.release(s.db, s.staff, order.object_id, ReminderIn(invoice=nr))
        s.keep(f"mahnung-{level}", next(x for x in (out if isinstance(out, tuple) else (out,)) if isinstance(x, Document)))
        s.day += timedelta(days=11)
    s.day = DAY


def _receipt(s: Stage) -> None:
    order = s.order(_work())
    paid = s.pay(order, "324.30")
    s.keep("quittung", s.db.get(Document, paid.document_id))
    credits.cancel(s.db, s.staff, order.object_id, CancelIn(reason="weg"))
    back = payments.refund(s.db, s.staff, beleg.voucher_of(s.db, order), day=s.day, amount=D("324.30"), method="bank")
    s.keep("gutschrift-quittung", s.db.get(Document, back.document_id))


def _abroad(s: Stage) -> None:
    """Ausfuhr nach Deutschland mit Zollangaben, Arbeit bei uns und beim Kunden, dazu die Proforma-Rechnung."""
    goods = {"hs_code": "8426.19", "origin": "CH"}
    order = s.order(line("goods", "Xdd", "1", "8000.00", **goods), line("service", "Xee", "2", "90.00"),
                    country="DE", vat="DE123456789")
    beleg.set_abroad(s.db, order.object_id, incoterm="DAP", incoterm_place="Konstanz", assembly=None)
    s.keep("ausfuhr", s.bill(order))
    order = s.order(line("goods", "Xff", "2", "0", zero_reason="muster", customs_value="150.00", **goods),
                    country="DE", vat="DE123456789")
    beleg.set_abroad(s.db, order.object_id, incoterm="DAP", incoterm_place="Konstanz", assembly=None)
    s.keep("proforma", s.bill(order))


def _euro(s: Stage) -> None:
    fx.enter(s.db, s.staff, currency="EUR", month=DAY.replace(day=1), rate="0.94")
    order = s.order(_work())
    beleg.set_currency(s.db, order.object_id, "EUR")
    s.keep("euro", s.bill(order))


def _rent(s: Stage) -> None:
    order = s.order(line("goods", "Xgg", "1", "280.00", unit="Monat", tax_code="rent"))
    chain = loops.start(s.db, s.staff, order, every="month", first=DAY, until=None)
    s.keep("miete", s.bill(chain.root))


def every_paper(db, staff, monkeypatch, language: Optional[str], look: Callable[[str], None] = lambda name: None) -> dict[str, Document]:
    """Name → Dokument, jede Art einmal. ``language=None``: ohne die Sprache anzurühren."""
    s = Stage(db, staff, monkeypatch, language)
    for part in (_staged, _replaced, _cancelled, _reminded, _receipt, _abroad, _euro, _rent):
        part(s)
    return s.found
