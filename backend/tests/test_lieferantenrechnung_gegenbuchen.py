"""►►► **Eine falsch gebuchte Lieferantenrechnung** (Entscheid des Inhabers, 31.12.2026) – mit Grund gegenbuchen, dasselbe Papier neu
buchen. ◄◄◄ Falscher Lieferant, Betrag, Steuersatz, Währung; bezahlt: zuerst die Zahlung. Vorsteuer, Bezugsteuer, Bücher, Kosten,
Einstand und die Stücke folgen der gültigen Buchung; Abgeschlossenes bleibt."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.core import clock
from app.domain import accounts as ac
from app.domain import money
from app.domain.errors import Conflict, Invalid
from app.models import Document, MoneyEvent, Piece, Voucher, VoucherLine
from app.schemas.expenses import BillLineIn
from app.services import bill_supplier, documents, expenses, fx, payments, pieces, sites, vat_returns
from app.services.ledger import Book
from tests.test_ausgaben import DAY, _bill, _home, _ok, _paper, _supplier, db, staff  # noqa: F401
from tests.test_e9_stueck import _article
from tests.test_geld import make_order

D = Decimal
INVARIANTS = ("I19", "I21", "I34", "I35", "I36", "I37", "I38")


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


def _goods(price="6.00", quantity="10", code="normal", text="Schraube M12"):
    return BillLineIn(kind="goods", text=text, quantity=quantity, unit="Stk", price=price, tax_code=code)


def _book(db, staff, order, doc, party, *, lines=None, taxes=(("normal", "4.86"),), **kw):  # noqa: F811
    return expenses.book(db, staff, order.object_id, _bill(doc, party.object_id, lines=lines or [_goods()], taxes=taxes, **kw),
                         at_order=True)


def _pay(db, staff, voucher, amount, pays=None):  # noqa: F811
    return payments.record(db, staff, voucher, day=DAY, amount=D(amount), method="bank",
                           pays=expenses.open_bill(db, voucher, pays), sure=True)


def _undo(db, staff, event, reason="falsch gebucht"):  # noqa: F811
    return payments.reverse(db, staff, event.id, reason=reason)


def _vat(db):  # noqa: F811
    """Σ Vorsteuer und Bezugsteuer aller Buchungen dieses Quartals."""
    out: dict[str, Decimal] = {}
    for item, _ in vat_returns._of_vouchers(db, _home(db), date(DAY.year, (DAY.month - 1) // 3 * 3 + 1, 1)):
        out[item.box] = out.get(item.box, D(0)) + item.tax
    return {k: v for k, v in out.items() if v}


def _accounts(db):  # noqa: F811
    out: dict[int, Decimal] = {}
    for p in Book(db, sites.find_operator(db)).derived:
        out[p.account] = out.get(p.account, D(0)) + p.chf
    return {k: v for k, v in out.items() if v}


def test_wrong_amount(db, staff):  # noqa: F811
    """60.00 statt 66.00: Grund Pflicht; danach nichts offen, keine Kosten, das Papier wartet wieder; neu gebucht zählt nur das
    Neue. Eine dritte Buchung derselben Nummer weist ab."""
    order, firm = make_order(db, staff), _supplier(db)
    doc, vat, books = _paper(db, order.object_id), _vat(db), _accounts(db)
    wrong = _book(db, staff, order, doc, firm)
    voucher = db.get(Voucher, wrong.voucher_id)
    with pytest.raises(Invalid) as err:
        _undo(db, staff, wrong, " ")
    assert err.value.field == "reason"
    assert next(e for e in expenses.voucher_view(db, voucher, staff)["events"] if e["id"] == wrong.id)["can_reverse"]
    undo = _undo(db, staff, wrong)
    assert undo.reverses_id == wrong.id and undo.reason == "falsch gebucht"
    assert payments.balance_of(db, voucher).open == 0 and expenses.bills_of(db, voucher) == []
    assert expenses.landed_of(db, order.object_id)["rows"] == [] and expenses.order_lines(db, order) == []
    assert _vat(db) == vat and _accounts(db) == books
    assert "ist gegengebucht" in documents.frozen_problem(db, doc)
    assert [d["object_id"] for d in expenses.documents_at(db, order.object_id, staff)] == [doc.object_id]
    again = _book(db, staff, order, doc, firm, lines=[_goods("6.60")], taxes=(("normal", "5.35"),))
    assert (again.booking_no, again.voucher_id) == (2, wrong.voucher_id)
    assert payments.balance_of(db, voucher).open == D("71.35")
    assert expenses.landed_of(db, order.object_id)["total"] == "66.00"
    assert expenses.documents_at(db, order.object_id, staff) == []
    with pytest.raises(Conflict) as err:
        _book(db, staff, order, _paper(db, order.object_id, name="Kopie"), firm)
    assert err.value.code == "duplicate"
    with pytest.raises(Conflict) as err:
        _undo(db, staff, wrong)
    assert "schon gegengebucht" in str(err.value)
    _ok(db, *INVARIANTS)


def test_wrong_tax_code_moves_the_input_tax_and_the_books(db, staff):  # noqa: F811
    """Mit 8.1 % statt 2.6 % gebucht: danach steht in Vorsteuer und Büchern genau, was die richtige Buchung allein ergibt."""
    order, firm = make_order(db, staff), _supplier(db)
    doc, vat, books = _paper(db, order.object_id), _vat(db), _accounts(db)
    _undo(db, staff, _book(db, staff, order, doc, firm))
    _book(db, staff, order, doc, firm, lines=[_goods(code="reduced")], taxes=(("reduced", "1.56"),))
    now, held = _vat(db), _accounts(db)
    assert now["400"] - vat.get("400", D(0)) == D("1.56")
    assert held[ac.SUPPLIERS] - books.get(ac.SUPPLIERS, D(0)) == D("-61.56")
    assert held[ac.VAT_ORDERS] - books.get(ac.VAT_ORDERS, D(0)) == D("1.56")
    assert sum(held.values()) == 0
    _ok(db, *INVARIANTS)


def test_acquisition_tax_goes_back_on_both_sides(db, staff):  # noqa: F811
    """Bezugsteuer: die Gegenbuchung nimmt Schuld und Vorsteuer zurück."""
    order, firm = make_order(db, staff), _supplier(db, "Onshape", country="Vereinigte Staaten")
    vat, books = _vat(db), _accounts(db)
    line = BillLineIn(kind="cost", text="Lizenz", price="1000.00", tax_code="acquisition")
    event = _book(db, staff, order, _paper(db, order.object_id), firm, lines=[line], taxes=())
    assert _vat(db) != vat
    _undo(db, staff, event)
    assert _vat(db) == vat and _accounts(db) == books
    _ok(db, *INVARIANTS)


def test_wrong_supplier_and_wrong_currency(db, staff):  # noqa: F811
    """Beim falschen Lieferanten steht nichts mehr, beim richtigen alles; war alles gegengebucht, darf die Währung wechseln. Was
    falsch war, lehrt nichts: die Kostenart der gegengebuchten Rechnung wird nicht vorgeschlagen."""
    order, wrong, right = make_order(db, staff), _supplier(db, "Falsch AG"), _supplier(db, "Richtig AG")
    doc = _paper(db, order.object_id)
    first = _book(db, staff, order, doc, wrong)
    _undo(db, staff, first, "falscher Lieferant")
    again = _book(db, staff, order, doc, right)
    assert again.party_object_id == right.object_id and again.voucher_id != first.voucher_id and again.booking_no == 2
    assert payments.balance_of(db, db.get(Voucher, first.voucher_id)).open == 0
    fx.enter(db, staff, currency="EUR", month=DAY.replace(day=1), rate="0.94")
    third = _book(db, staff, order, _paper(db, order.object_id, name="Euro"), wrong, number="E-1")
    _undo(db, staff, third, "war in EUR")
    euro = _book(db, staff, order, db.get(Document, third.document_id), wrong, number="E-1", currency="EUR",
                 lines=[_goods(code="none")], taxes=())
    assert euro.currency == "EUR" and db.get(Voucher, euro.voucher_id).currency == "EUR"
    assert payments.balance_of(db, db.get(Voucher, euro.voucher_id)).open == D("60.00") and sum(_accounts(db).values()) == 0
    home = _home(db)
    bill = expenses.book(db, staff, home, _bill(_paper(db, home), right.object_id, number="K-1", cost_kind="other"), at_order=False)
    assert bill_supplier.cost_kind_before(db, home, right.object_id) == "other"
    _undo(db, staff, bill, "falsche Kostenart")
    assert bill_supplier.cost_kind_before(db, home, right.object_id) is None
    _ok(db, *INVARIANTS)


def test_paid_first_the_payment(db, staff):  # noqa: F811
    """Bezahlt oder ausgebucht: der Satz nennt, was zuerst zu tun ist – und nur, was zu dieser Rechnung gehört."""
    order, firm = make_order(db, staff), _supplier(db)
    a = _book(db, staff, order, _paper(db, order.object_id), firm, number="A")
    voucher = db.get(Voucher, a.voucher_id)
    paid_a = _pay(db, staff, voucher, "64.86")
    assert paid_a.pays_id == a.id                              # nur eine offen: es ist ihre
    b = _book(db, staff, order, _paper(db, order.object_id, name="B"), firm, number="B")
    assert payments.reverse_problem(db, b) is None             # die Zahlung von A hält B nicht auf
    paid_b = _pay(db, staff, voucher, "64.86")
    with pytest.raises(Conflict) as err:
        _undo(db, staff, a)
    assert f"zuerst die Zahlung vom {DAY:%d.%m.%Y} (Journal Nr. {paid_a.journal_no})" in str(err.value)
    row = next(e for e in expenses.voucher_view(db, voucher, staff)["events"] if e["id"] == a.id)
    assert not row["can_reverse"]
    _undo(db, staff, paid_a)
    _undo(db, staff, a)
    assert [(x["number"], x["open"]) for x in expenses.bills_of(db, voucher)] == [("B", "0.00")] and paid_b.pays_id == b.id
    _ok(db, *INVARIANTS)


def test_paid_without_a_target_and_written_off(db, staff):  # noqa: F811
    """Eine Zahlung ohne Ziel zählt der Reihe nach, wie die Seite es zeigt; Skonto hält ebenso fest."""
    order, firm = make_order(db, staff), _supplier(db)
    a = _book(db, staff, order, _paper(db, order.object_id), firm, number="A")
    voucher = db.get(Voucher, a.voucher_id)
    b = _book(db, staff, order, _paper(db, order.object_id, name="B"), firm, number="B")
    loose = payments.record(db, staff, voucher, day=DAY, amount=D("64.00"), method="bank")
    assert loose.pays_id is None
    assert f"Journal Nr. {loose.journal_no}" in payments.reverse_problem(db, a)
    assert payments.reverse_problem(db, b) is None
    _undo(db, staff, b)
    off = payments.write_off(db, staff, voucher, reason="Skonto", day=DAY)
    _undo(db, staff, loose)
    assert "zuerst die Ausbuchung" in payments.reverse_problem(db, a)
    _undo(db, staff, off)
    _undo(db, staff, a)
    assert payments.balance_of(db, voucher).open == 0
    _ok(db, *INVARIANTS)


def test_a_supplier_credit_is_reversible(db, staff):  # noqa: F811
    """Auch eine falsch gebuchte Gutschrift des Lieferanten; sie hält ihre Rechnung nicht fest."""
    order, firm = make_order(db, staff), _supplier(db)
    a = _book(db, staff, order, _paper(db, order.object_id), firm, number="A")
    credit = _book(db, staff, order, _paper(db, order.object_id, name="G"), firm, number="G", lines=[_goods("-6.00")],
                   taxes=(("normal", "-4.86"),), reason="Rücksendung")
    assert payments.reverse_problem(db, a) is None
    _undo(db, staff, credit)
    assert payments.balance_of(db, db.get(Voucher, a.voucher_id)).open == D("64.86")
    _ok(db, *INVARIANTS)


def test_the_pieces_follow_the_new_booking(db, staff):  # noqa: F811
    """Einstand: nach der Gegenbuchung «ohne Preis», nach dem neuen Buchen der neue. Passt keine Zeile, bleibt das Stück ohne Preis
    und die Zeile lässt sich wählen; eine Zeile der gegengebuchten Rechnung steht nie zur Wahl."""
    order, firm, article = make_order(db, staff), _supplier(db), _article(db, staff)
    doc = _paper(db, order.object_id)

    def line(event):
        return db.query(VoucherLine).filter(VoucherLine.money_event_id == event.id).one()
    first = _book(db, staff, order, doc, firm)
    old = line(first)
    came = pieces.receive(db, staff, article, pieces.Incoming(origin="supplier", party=firm.object_id, count=2, line=old.id))
    one = came[0]
    _undo(db, staff, first)
    assert pieces.costs(db, [one])[one.id] is None and pieces.line_problem(db, one) is None
    assert pieces.open_lines(db, article, None, firm.object_id) == []
    with pytest.raises(Invalid) as err:
        pieces.receive(db, staff, article, pieces.Incoming(origin="supplier", party=firm.object_id, line=old.id))
    assert err.value.field == "line" and "gegengebucht" in str(err.value)
    second = _book(db, staff, order, doc, firm, lines=[_goods("7.00")], taxes=(("normal", "5.67"),))
    assert pieces.costs(db, [one])[one.id] == D("7.00")
    assert {p.voucher_line_id for p in db.query(Piece).filter(Piece.id.in_([p.id for p in came]))} == {line(second).id}
    _undo(db, staff, second)
    third = _book(db, staff, order, doc, firm, lines=[_goods("8.00", text="Mutter M12")], taxes=(("normal", "6.48"),))
    assert pieces.costs(db, [one])[one.id] is None
    pieces.set_line(db, staff, one, line(third).id)
    assert pieces.costs(db, [one])[one.id] == D("8.00")
    _ok(db, *INVARIANTS)


def test_lines_at_another_order_go_with_their_bill(db, staff):  # noqa: F811
    """Eine Position für einen anderen Auftrag: mit der Gegenbuchung fallen die Kosten auch dort weg, verschieben lässt sie sich
    nicht mehr."""
    order, other, firm = make_order(db, staff), make_order(db, staff), _supplier(db)
    event = _book(db, staff, order, _paper(db, order.object_id), firm)
    voucher = db.get(Voucher, event.voucher_id)
    [line] = db.query(VoucherLine).filter(VoucherLine.money_event_id == event.id)
    expenses.move_line(db, staff, voucher, line.id, other.object_id)
    assert expenses.order_lines(db, other)
    _undo(db, staff, event)
    assert expenses.order_lines(db, other) == [] and expenses.order_lines(db, order) == []
    with pytest.raises(Conflict):
        expenses.move_line(db, staff, voucher, line.id, None)
    _ok(db, *INVARIANTS)


def test_a_closed_month_stays(db, staff, monkeypatch):  # noqa: F811
    """Der Monat der Rechnung ist abgeschlossen: die Gegenbuchung und das neue Buchen stehen im nächsten offenen."""
    from app.services import periods
    order, firm = make_order(db, staff), _supplier(db)
    doc = _paper(db, order.object_id)
    wrong = _book(db, staff, order, doc, firm)
    monkeypatch.setattr(periods, "closed_until", lambda *_: wrong.period)
    undo = _undo(db, staff, wrong)
    again = _book(db, staff, order, doc, firm, lines=[_goods("6.60")], taxes=(("normal", "5.35"),))
    assert undo.period == again.period == clock.next_month(wrong.period)
    assert db.get(MoneyEvent, wrong.id).kind == money.SUPPLIER_INVOICE
