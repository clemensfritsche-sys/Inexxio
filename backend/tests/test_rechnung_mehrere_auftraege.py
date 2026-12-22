"""Eine Lieferantenrechnung über mehrere Aufträge (Änderungsakte U50, Migration 258): bezahlt und gebucht an EINEM Ort, die
Kosten jeder Position beim richtigen Auftrag – auch nachträglich. Kein Rappen geht verloren (I37)."""

from decimal import Decimal

import pytest

from app.domain.errors import Forbidden, Invalid
from app.models import Voucher, VoucherLine
from app.schemas.expenses import BillLineIn
from app.services import costing, expenses, payments, pieces
from tests.factories import new_person
from tests.test_ausgaben import _bill, _home, _ok, _paper, _supplier, _today, db, staff  # noqa: F401
from tests.test_e14_kosten import PART, _article
from tests.test_geld import make_order

D = Decimal


def _ln(kind, price, order=None, text="Stahl"):
    return BillLineIn(kind=kind, text=text, price=price, tax_code="normal", order=order.object_id if order else None)


def _book(db, staff, home, lines, tax):  # noqa: F811
    firm = _supplier(db)
    event = expenses.book(db, staff, home.object_id, _bill(_paper(db, home.object_id), firm.object_id, lines=lines,
                                                           taxes=[("normal", tax)]), at_order=True)
    return db.get(Voucher, event.voucher_id), db.query(VoucherLine).filter(VoucherLine.money_event_id == event.id).order_by(
        VoucherLine.pos).all(), firm


def _cost(db, staff, order):  # noqa: F811
    got = costing.of_order(db, staff, order.object_id)
    return got["material"], got["outside"]


def test_each_position_costs_at_its_own_order(db, staff):  # noqa: F811
    """Stahl 600 für A und 400 für B, Verzinken 100 für B; bezahlt wird EINE Rechnung an A."""
    a, b = make_order(db, staff), make_order(db, staff)
    voucher, _, _ = _book(db, staff, a, [_ln("goods", "600.00"), _ln("goods", "400.00", b), _ln("cost", "100.00", b)], "89.10")
    assert _cost(db, staff, a) == (D(600), D(0)) and _cost(db, staff, b) == (D(400), D(100))
    assert payments.balance_of(db, voucher).open == D("1189.10") and voucher.order_id == a.id
    there = expenses.place_view(db, b.object_id, staff, at_order=True)
    assert there["vouchers"] == [] and [(e["chf"], e["order"], e["number"]) for e in there["elsewhere"]] == [
        ("400.00", a.object_id, "R-1"), ("100.00", a.object_id, "R-1")]
    _ok(db, "I37", "I34")


def test_freight_follows_the_goods_by_value_and_loses_no_rappen(db, staff):  # noqa: F811
    """Fracht 100 auf drei Aufträge zu je 1/3: 33.34 · 33.33 · 33.33 – und eine Fracht mit eigenem Auftrag bleibt dort."""
    a, b, c = (make_order(db, staff) for _ in range(3))
    _book(db, staff, a, [_ln("goods", "300.00"), _ln("goods", "300.00", b), _ln("goods", "300.00", c),
                         _ln("landed", "100.00", text="Fracht"), _ln("landed", "10.00", b, "Express")], "81.81")
    assert [expenses.landed_of(db, o.object_id)["total"] for o in (a, b, c)] == ["333.34", "343.33", "333.33"]
    _ok(db, "I37")


def test_freight_alone_stays_at_its_order(db, staff):  # noqa: F811
    a, b = make_order(db, staff), make_order(db, staff)
    _book(db, staff, a, [_ln("landed", "100.00", text="Fracht"), _ln("cost", "50.00", b)], "12.15")
    assert expenses.landed_of(db, a.object_id)["costs"] == "100.00" and expenses.landed_of(db, b.object_id)["costs"] == "0.00"
    _ok(db, "I37")


def test_a_booked_position_moves_and_moves_back(db, staff):  # noqa: F811
    a, b = make_order(db, staff), make_order(db, staff)
    voucher, (ln,), _ = _book(db, staff, a, [_ln("cost", "100.00")], "8.10")
    before = payments.balance_of(db, voucher)
    expenses.move_line(db, staff, voucher, ln.id, b.object_id)
    assert _cost(db, staff, a) == (0, 0) and _cost(db, staff, b) == (0, D(100))
    assert payments.balance_of(db, voucher) == before, "Rechnung und Zahlung bleiben"
    [bill] = expenses.voucher_view(db, voucher, staff)["bills"]
    assert bill["lines"][0]["order"]["object_id"] == b.object_id
    _ok(db, "I37")
    expenses.move_line(db, staff, voucher, ln.id, None)
    assert _cost(db, staff, a) == (0, D(100)) and _cost(db, staff, b) == (0, 0)


def test_a_piece_carries_the_landed_cost_of_the_order_its_position_belongs_to(db, staff):  # noqa: F811
    """Motor 500 für B, Rechnung an A mit Fracht 50: das Stück kostet 525 – nicht «ohne Preis», und B zählt es nicht doppelt."""
    a, b = make_order(db, staff), make_order(db, staff)
    _, rows, firm = _book(db, staff, a, [_ln("goods", "500.00"), _ln("goods", "500.00", b, "Motor"),
                                         _ln("landed", "50.00", text="Fracht")], "85.05")
    [p] = pieces.receive(db, staff, _article(db, staff, PART, "Motor"),
                         pieces.Incoming(origin="supplier", party=firm.object_id, line=rows[1].id))
    assert pieces.costs(db, [p])[p.id] == D(525)
    assert _cost(db, staff, b) == (0, 0) and _cost(db, staff, a) == (D(525), 0)


def test_who_may_and_where_to(db, staff):  # noqa: F811
    a, b = make_order(db, staff), make_order(db, staff)
    voucher, (ln,), _ = _book(db, staff, a, [_ln("cost", "100.00")], "8.10")
    with pytest.raises(Forbidden):
        expenses.move_line(db, new_person(db, "employee"), voucher, ln.id, b.object_id)
    with pytest.raises(Invalid) as e:
        expenses.move_line(db, staff, voucher, ln.id, voucher.party_object_id)
    assert e.value.field == "order"
    with pytest.raises(Invalid) as e:
        _book(db, staff, a, [_ln("cost", "1.00"), BillLineIn(kind="cost", text="x", price="1.00", tax_code="normal", order=1)], "0.16")
    assert e.value.field == "lines.1.order"
    home = _home(db)
    firm = _supplier(db, "Büro AG")
    with pytest.raises(Invalid, match="ohne Auftrag") as e:
        expenses.book(db, staff, home, _bill(_paper(db, home), firm.object_id, lines=[_ln("cost", "10.00", b)], cost_kind="office",
                                             taxes=[("normal", "0.81")]), at_order=False)
    assert e.value.field == "lines.0.order"


def test_a_full_credit_leaves_nothing_at_any_order(db, staff):  # noqa: F811
    """Bug-Form (Prüfung U50): die Fracht der Gutschrift ging ganz an den ersten Auftrag: A −25, B +25; die Summe stimmte."""
    a, b = make_order(db, staff), make_order(db, staff)
    firm = _supplier(db)
    for n, s in (("R-1", ""), ("G-1", "-")):
        expenses.book(db, staff, a.object_id, _bill(
            _paper(db, a.object_id, name=n), firm.object_id, number=n, reason="Rücksendung" if s else None,
            lines=[_ln("goods", f"{s}300.00"), _ln("goods", f"{s}300.00", b), _ln("landed", f"{s}50.00", text="Fracht")],
            taxes=[("normal", f"{s}52.65")]), at_order=True)
    assert _cost(db, staff, a) == _cost(db, staff, b) == (0, 0)
    _ok(db, "I37")


def test_at_year_end_a_later_order_does_not_yet_exist(db, staff):  # noqa: F811
    """Auf einen Auftrag des neuen Jahres umgehängt, zählt der Einkauf am Stichtag weiter beim Auftrag seiner Rechnung."""
    a, later = make_order(db, staff), make_order(db, staff)
    voucher, rows, _ = _book(db, staff, a, [_ln("goods", "300.00"), _ln("landed", "10.00", text="Fracht")], "25.11")
    expenses.move_line(db, staff, voucher, rows[0].id, later.object_id)
    assert expenses.order_lines(db, a) == [] and len(expenses.order_lines(db, later)) == 2
    assert sum(x for _, _, x in expenses.order_lines(db, a, known={a.id})) == 310


def test_the_other_order_tells_it_in_its_history(db, staff):  # noqa: F811
    from sqlalchemy import text
    a, b, c = (make_order(db, staff) for _ in range(3))
    voucher, (ln,), _ = _book(db, staff, a, [_ln("cost", "100.00", b)], "8.10")
    expenses.move_line(db, staff, voucher, ln.id, c.object_id)
    said = db.execute(text("SELECT object_id, payload->>'order' FROM log WHERE event = 'money.line_moved' ORDER BY id")).all()
    assert sorted((n, int(o)) for n, o in said) == sorted([(b.object_id, b.object_id), (b.object_id, c.object_id), (c.object_id, c.object_id)])
