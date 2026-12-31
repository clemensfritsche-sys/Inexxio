"""►►► **Eine Rechnung über Neujahr gegengebucht und neu gebucht** (Prüfung vom 31.12.2026). ◄◄◄ Vorsteuer und Kosten zählen in keiner
Periode zweimal; was am Stichtag festgeschrieben war, zählt am Stichtag weiter, und von der neuen Rechnung höchstens das Mehr."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.domain import ledger as lg
from app.domain import year as dy
from app.domain.errors import Conflict
from app.models import Voucher, VoucherLine
from app.schemas.expenses import BillLineIn
from app.services import expenses, payments, periods, pieces, vat_returns, year_close
from app.services.ledger import Book
from tests.test_ausgaben import _bill, _paper, _supplier
from tests.test_buchhaltung_befunde import bill, firm, on  # noqa: F401
from tests.test_e12_womit import PART, _article
from tests.test_geld import make_order
from tests.test_zahlungen import db, staff  # noqa: F401

D = Decimal
DEC, JAN = date(2027, 12, 1), date(2028, 1, 1)


@pytest.fixture
def goods(db, staff, firm, on):  # noqa: F811
    """100 Schrauben zu 60.00, Rechnung vom 15.12.2027, eingegangen im Dezember."""
    on(date(2027, 12, 20))
    order, party = make_order(db, staff), _supplier(db, "Schrauben AG")
    doc = _paper(db, order.object_id)

    def book(price, tax, **kw):
        lines = [BillLineIn(kind="goods", text="Schraube", quantity="100", unit="Stk", price=price, tax_code="normal")]
        return expenses.book(db, staff, order.object_id, _bill(doc, party.object_id, day=date(2027, 12, 15), lines=lines,
                                                               taxes=[("normal", tax)], **kw), at_order=True)
    first = book("60.00", "486.00")
    line = db.query(VoucherLine).filter_by(money_event_id=first.id).one()
    pieces.receive(db, staff, _article(db, staff, PART, "Schraube"),
                   pieces.Incoming(origin="supplier", party=party.object_id, count=100, line=line.id))
    on(date(2028, 1, 10))
    return first, book


def _vat(db, firm, first):  # noqa: F811
    return sum((i.tax for i, _ in vat_returns._of_vouchers(db, firm.object_id, first)), D(0))


def _cost(db, firm, until):  # noqa: F811
    return lg.balances(Book(db, firm).derived, until).get(501, D(0))


def _year(db, firm):  # noqa: F811
    y = year_close.Year(db, firm, 2027)
    return y.proposals[dy.STOCK].amount, [(r.amount, r.ref) for r in y.proposals[dy.CUTOFF].rows if r.kind == dy.LATE]


def test_december_still_open(db, staff, firm, goods):  # noqa: F811
    first, book = goods
    undo = payments.reverse(db, staff, first.id, reason="falscher Betrag")
    again = book("66.00", "534.60")
    assert first.period == undo.period == again.period == DEC
    assert (_vat(db, firm, date(2027, 10, 1)), _vat(db, firm, JAN)) == (D("534.60"), D(0))
    assert _cost(db, firm, DEC) == D(6600) and _year(db, firm) == (D(6600), [])


def test_december_closed_by_the_vat_release(db, staff, firm, goods, on):  # noqa: F811
    """Mit der MWST ist das Quartal zu: beides steht im ersten offenen Monat, auch wenn erst im April gegengebucht wird."""
    first, book = goods
    periods.close(db, staff, firm.object_id, date(2027, 12, 31), bank=False)
    on(date(2028, 4, 3))
    undo = payments.reverse(db, staff, first.id, reason="falscher Betrag")
    again = book("66.00", "534.60")
    assert undo.period == again.period == JAN
    assert (_vat(db, firm, date(2027, 10, 1)), _vat(db, firm, JAN)) == (D("486.00"), D("48.60"))


def test_the_closed_year_keeps_its_stock(db, staff, firm, goods):  # noqa: F811
    """Festgeschrieben sind 6'000.00 Kosten: das Lager zählt mit 6'000.00 weiter; von der neuen Rechnung ist nur das Mehr ein
    Vorschlag, und genommen steigen Kosten und Lager zusammen."""
    first, book = goods
    periods.close(db, staff, firm.object_id, date(2027, 12, 31), bank=False)
    payments.reverse(db, staff, first.id, reason="falscher Betrag")
    assert _year(db, firm) == (D(6000), [])
    again = book("66.00", "534.60")
    assert _year(db, firm) == (D(6000), [(D(600), f"e{again.id}")])
    year_close.add_row(db, staff, firm.object_id, 2027, kind="late", amount="600", reason="Schrauben", ref=f"e{again.id}")
    assert _year(db, firm) == (D(6600), [])


def test_a_lower_new_bill_is_no_late_cost(db, staff, firm, goods):  # noqa: F811
    first, book = goods
    periods.close(db, staff, firm.object_id, date(2027, 12, 31), bank=False)
    payments.reverse(db, staff, first.id, reason="falscher Betrag")
    book("54.00", "437.40")
    assert _year(db, firm) == (D(6000), [])


def test_a_kept_overpayment_is_reversed_first(db, staff, firm, goods):  # noqa: F811
    first, _ = goods
    voucher = db.get(Voucher, first.voucher_id)
    paid = payments.record(db, staff, voucher, day=date(2028, 1, 10), amount=D(7000), method="bank")
    kept = payments.keep_overpayment(db, staff, voucher, day=date(2028, 1, 10))
    payments.reverse(db, staff, paid.id, reason="gehört nicht hierher")
    with pytest.raises(Conflict) as err:
        payments.reverse(db, staff, first.id, reason="falsch")
    assert f"zuerst die Überzahlung vom 10.01.2028 (Journal Nr. {kept.journal_no})" in str(err.value)
    payments.reverse(db, staff, kept.id, reason="ohne Zahlung")
    payments.reverse(db, staff, first.id, reason="falsch")
    assert payments.balance_of(db, voucher).open == 0
