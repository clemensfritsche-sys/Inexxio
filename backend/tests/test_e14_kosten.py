"""►►► **E14 «Kosten und Anlagen»** – Zielbild 6.8, 6.9; Inhaber 21.12.2026. ◄◄◄

Die Abschreibung prüft die Fälle des Gutachtens (``docs/konzept/neubau/e14-termine-kosten.md``), die Kosten je Regel
einen Fall – und dass nur der Admin sie sieht."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal as D

import pytest

from app.core import clock
from app.domain import assets as da
from app.domain import costing as dc
from app.domain import policy
from app.domain.errors import Conflict, Forbidden, Invalid
from app.models import AssetBooking, Log, MoneyEvent, OrderPiece, TaskTake
from app.routers.planning import _asset
from app.schemas.expenses import BillLineIn
from app.schemas.step import UseIn
from app.services import assets, costing, expenses, finish, orders, pay_slips, periods, pieces, steps, task_time
from app.services import money as beleg
from tests.factories import new_person, party
from tests.test_ausgaben import _bill, _home, _paper, _supplier
from tests.test_e12_womit import PART, PRESS, _article, _flow, _order, bar, db, staff  # noqa: F401
from tests.test_geld import line, make_order

DAY = date(2027, 3, 10)


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


# ── Abschreibung, rein: die Fälle des Gutachtens ────────────────────────────────────────────────────

def _years(post, *years, end=None):
    return [da.due([post], date(y, 12, 1), end) - da.due([post], date(y - 1, 12, 1), end) for y in years]


MACHINE = da.Post(D(48000), D(15), date(2027, 4, 1))
CAR = da.Post(D(35990), D(20), date(2027, 11, 1))


@pytest.mark.parametrize("post,years,want", [
    (MACHINE, range(2027, 2035), ["5400", "7200", "7200", "7200", "7200", "7200", "6600", "0"]),
    (CAR, range(2027, 2034), ["1199.67", "7198", "7198", "7198", "7198", "5998.33", "0"]),
    (da.Post(D("1234.55"), D("22.5"), date(2027, 1, 1)), range(2027, 2032),
     ["277.77", "277.78", "277.77", "277.78", "123.45"]),
    (da.Post(D(80000), D(15), date(2027, 1, 1), D("21437.60")), range(2027, 2030), ["12000", "9437.60", "0"]),
    (da.Post(D(9600), D(15), date(2027, 7, 1)), [2027, 2028, 2033, 2034], ["720", "1440", "1440", "240"]),
])
def test_the_years_of_the_expert_report(post, years, want):
    assert _years(post, *years) == [D(w) for w in want]


def test_every_month_adds_up_to_the_value_exactly():
    post = da.Post(D("1234.55"), D("22.5"), date(2027, 1, 1))
    cum = [da.cumulated(post, date(2027 + (m - 1) // 12, (m - 1) % 12 + 1, 1)) for m in range(1, 56)]
    steps_ = [b - a for a, b in zip([D(0), *cum], cum)]
    assert steps_[:4] == [D("23.15"), D("23.15"), D("23.14"), D("23.15")] and steps_[53] == D("7.72")
    assert steps_[54] == 0 and sum(steps_) == D("1234.55")


def test_sale_and_scrapping_book_the_rest():
    assert da.result([CAR], date(2030, 4, 12), D(21000)) == D("2405.17")
    assert da.result([MACHINE], date(2030, 5, 3), D(0)) == D("-25800.00")
    assert da.book_value([MACHINE], date(2030, 5, 1), date(2030, 5, 3)) == 0


def test_only_a_lower_rate_and_only_with_a_reason():
    assert da.post_problem("machine", D(1000), D(15), None, None) is None
    assert da.post_problem("machine", D(1000), D(16), None, "x")[0] == "rate"
    assert da.post_problem("machine", D(1000), D(10), None, None)[0] == "reason"
    assert da.post_problem("machine", D(1000), D(10), None, "hält 10 Jahre") is None
    assert da.post_problem("kran", D(1000), D(10), None, None)[0] == "asset_class"
    assert da.post_problem("machine", D(1000), D(15), D(1001), None)[0] == "opening"


# ── Die Anlage am Stück ─────────────────────────────────────────────────────────────────────────────

def _press(db, staff):  # noqa: F811
    found = _article(db, staff, PRESS, "Abkantpresse")
    return pieces.receive(db, staff, found, pieces.Incoming(origin="found", reason="Anfangsbestand"))[0]


def _enter(db, staff, p, **kw):  # noqa: F811
    return assets.enter(db, staff, p, {"asset_class": "machine", "day": date(2027, 1, 1), "value": "48000", **kw})


def test_an_asset_belongs_to_a_piece_of_a_tool_and_only_the_admin_sees_it(db, staff, bar):  # noqa: F811
    with pytest.raises(Conflict) as e:
        _enter(db, staff, bar[1])
    assert "Betriebsmittel" in e.value.detail
    p = _press(db, staff)
    with pytest.raises(Invalid) as e:
        _enter(db, staff, p, value=None)
    assert e.value.field == "value"                       # ohne Rechnung kein Vorschlag, nie eine 0
    _enter(db, staff, p)
    seen = _asset(db, staff, p.object_id)
    assert (seen.book_value, seen.month, seen.until) == (D("46200.00"), D("600.00"), date(2033, 8, 1))
    worker = new_person(db, "employee", first_name="Anna", last_name="Muster")
    with pytest.raises(Forbidden):
        assets.view(db, worker, p)
    logged = db.query(Log).filter(Log.table_name == "piece_assets").all()
    assert logged and all("48000" not in str(r.changes) for r in logged)


def test_closing_books_once_and_a_correction_goes_to_the_next_period(db, staff):  # noqa: F811
    """Fall 8 des Gutachtens, auf Monate: nach dem Abschluss kommt Fracht dazu – die Differenz trägt der nächste."""
    home, p = _home(db), _press(db, staff)
    row = _enter(db, staff, p)
    periods.close(db, staff, home, date(2027, 1, 31))
    [event] = db.query(MoneyEvent).filter(MoneyEvent.kind == "depreciation").all()
    assert event.period == date(2027, 1, 1) and event.journal_no > 0
    assert db.query(AssetBooking.depreciation).filter(AssetBooking.money_event_id == event.id).scalar() == D(600)
    _enter(db, staff, p, value="50000", replaces=row.id)
    periods.close(db, staff, home, date(2027, 2, 28))
    booked = [b.depreciation for b in db.query(AssetBooking).order_by(AssetBooking.id)]
    assert booked == [D(600), D(650)]                     # 1'250.00 fällig − 600.00 gebucht
    assert assets.of_year(db, home, 2027) == (D(1875), D(0))     # der offene März rechnet mit


def test_a_scrapped_machine_leaves_with_its_book_value(db, staff):  # noqa: F811
    home, p = _home(db), _press(db, staff)
    _enter(db, staff, p)
    assets.retire(db, staff, p, date(2027, 3, 5), "40000")
    with pytest.raises(Conflict):
        assets.retire(db, staff, p, date(2027, 3, 6), "1")
    assert assets.of_year(db, home, 2027) == (D(1200), D(46800))
    assert assets.view(db, staff, p)["result"] == D(-6800)
    assert assets.register(db, staff, home)["rows"] == []
    before = assets.register(db, staff, home, date(2027, 2, 28))
    assert before["book_value"] == D(46800) and before["rows"][0]["piece"] == p.object_id


def test_a_year_never_carries_the_cost_of_another(db, staff, monkeypatch):  # noqa: F811
    """Wer erst im zweiten Jahr abschliesst, bucht je Jahr eines."""
    home, p = _home(db), _press(db, staff)
    _enter(db, staff, p)
    monkeypatch.setattr(clock, "today", lambda: date(2028, 2, 10))
    periods.close(db, staff, home, date(2028, 1, 31))
    rows = {e.period: e.id for e in db.query(MoneyEvent).filter(MoneyEvent.kind == "depreciation")}
    assert sorted(rows) == [date(2027, 12, 1), date(2028, 1, 1)]
    assert assets.of_year(db, home, 2027)[0] == D(7200)


# ── Der Arbeitssatz ─────────────────────────────────────────────────────────────────────────────────

SLIP = {"gross": "6650.00", "earnings": [{"kind": "wage", "amount": "6000.00"},
                                         {"kind": "allowance_child", "amount": "250.00"},
                                         {"kind": "benefit_car", "amount": "400.00"}],
        "employer": {"total": "1000.00", "bvg": "400.00"}, "sums": {"base_13": "6000.00"},
        "after_net": [{"kind": "expenses", "amount": "50.00"}, {"kind": "advance", "amount": "-500.00"}]}


def test_the_cost_of_a_slip_without_what_passes_through():
    # 6'000 Lohn + 500 Anteil 13. + 600 Beiträge × 6'500 ÷ 6'000 + 400 PK + 50 Spesen
    assert dc.wage_cost(SLIP) == D("7600.00")
    assert dc.wage_cost(SLIP, thirteenth=False) == D("7050.00")


def test_the_thirteenth_costs_the_same_whether_accrued_or_paid():
    """Über ein Jahr dasselbe: zwölfmal der Anteil = elf Monate ohne und einer mit dem 13."""
    month = {**SLIP, "earnings": [{"kind": "wage", "amount": "6000.00"}], "gross": "6000.00", "after_net": []}
    last = {**month, "gross": "12000.00", "employer": {"total": "1600.00", "bvg": "400.00"},
            "earnings": [*month["earnings"], {"kind": "thirteenth", "amount": "6000.00"}]}
    paid = 11 * dc.wage_cost(month, False) + dc.wage_cost(last, False)
    assert 11 * dc.wage_cost(month) + dc.wage_cost(last) == paid


def test_the_rate_is_cost_by_hours_of_the_same_months():
    m = [date(2027, i, 1) for i in (1, 2, 3)]
    got = dc.rate_of({m[0]: D(7600), m[1]: D(7600), m[2]: D(9999)}, {m[0]: 9600, m[1]: 8640})
    assert got.value == D("50.00") and got.months == 2 and got.provisional
    assert dc.rate_of({m[0]: D(1)}, {}).value is None
    assert dc.window(date(2027, 3, 10)) == (date(2026, 3, 1), date(2027, 2, 1))


# ── Der Auftrag ─────────────────────────────────────────────────────────────────────────────────────

def _rate(monkeypatch, value="50.00", months=12):
    monkeypatch.setattr(costing, "rate", lambda *a: dc.Rate(D(value) if value else None, months, D(0), 0))


def _worked(db, staff, order, monkeypatch, hours=4):  # noqa: F811
    at = lambda h: datetime(2027, 3, 10, h, tzinfo=timezone.utc)  # noqa: E731
    db.add(TaskTake(person_object_id=staff.object_id, task_key="x", object_id=order.object_id, at=at(7)))
    db.flush()
    monkeypatch.setattr(task_time, "_blocks", lambda book, now: [(at(7), at(7 + hours))])


def test_material_labour_and_outside_work_make_the_cost(db, staff, bar, monkeypatch):  # noqa: F811
    """Rohr 6 m zu CHF 60 → 0.6 m = 6.00 · Verzinken 395.00 · 4 h zu 50.00 = 200.00 · Preis 2 × 120.00 = 240.00."""
    found, stange = bar
    monkeypatch.setattr(pieces, "costs", lambda db, rows: {p.id: D(60) if p.id == stange.id else None for p in rows})
    order, made = _order(db, staff, [{"article": found.object_id, "quantity": "0.6"}], count=1, billing="at_end")
    steps.done(db, staff, order, 1, made[0].object_id, scanned=True,
               used=[UseIn(use=0, pieces=[stange.object_id], scanned=True)])
    beleg.add_line(db, order.object_id, line())
    expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id), _supplier(db).object_id,
                                                    taxes=[("normal", "32.00")]), at_order=True)
    _worked(db, staff, order, monkeypatch)
    _rate(monkeypatch)
    got = costing.of_order(db, staff, order.object_id)
    assert (got["price"], got["material"], got["outside"], got["labour"]) == (D(240), D(6), D(395), D(200))
    assert got["left"] == D(-361) and got["per_hour"] == D("-40.25") and not got["final"] and got["gaps"] == []


def test_work_nobody_clocked_is_a_gap_never_zero(db, staff, monkeypatch):  # noqa: F811
    """Bug-Form (Chrome-Test 21.12.2026): drei Schritte erledigt, keine Minute gestempelt – «Arbeit 0.00», ohne Hinweis."""
    order, made = _order(db, staff, [], count=1)
    _rate(monkeypatch)
    said = lambda: [g["text"] for g in costing.of_order(db, staff, order.object_id)["gaps"] if g["line"] == "labour"]  # noqa: E731
    assert said() == [], "noch nichts erledigt: nichts fehlt"
    fact = steps.done(db, staff, order, 1, made[0].object_id, scanned=True)
    assert said() == [costing.NO_TIME]
    steps.undo(db, staff, order, fact.id)
    assert said() == [], "zurückgenommen ist nicht gearbeitet"
    steps.done(db, staff, order, 1, made[0].object_id, scanned=True)
    _worked(db, staff, order, monkeypatch)
    assert said() == [], "gestempelt ist keine Lücke"


def test_what_has_no_price_is_named_never_zero(db, staff, bar, monkeypatch):  # noqa: F811
    found, stange = bar
    order, made = _order(db, staff, [{"article": found.object_id, "quantity": "0.6"}], count=1)
    steps.done(db, staff, order, 1, made[0].object_id, scanned=True,
               used=[UseIn(use=0, pieces=[stange.object_id], scanned=True)])
    _worked(db, staff, order, monkeypatch)
    _rate(monkeypatch, None, 0)
    got = costing.of_order(db, staff, order.object_id)
    # Bug-Form (Klickprüfung 22.12.2026): die Lücke stand unter dem Ergebnis, das Material hiess darüber 0.00.
    assert any("ohne Preis" in g["text"] for g in got["gaps"] if g["line"] == "material")
    assert any("Arbeitssatz" in g["text"] for g in got["gaps"] if g["line"] == "labour")
    assert got["minutes"] == 240 and got["labour"] == 0


def test_bought_goods_count_once_whether_they_became_pieces_or_not(db, staff, monkeypatch):  # noqa: F811
    """Zwei Motoren für 1'000: als Ware zählen sie ganz; wird einer ein Stück, zählt er erst, wo er gebraucht wird."""
    order = make_order(db, staff)
    firm = _supplier(db)
    event = expenses.book(db, staff, order.object_id, _bill(
        _paper(db, order.object_id), firm.object_id, taxes=[("normal", "81.00")],
        lines=[BillLineIn(kind="goods", text="Motor", quantity="2", unit="Stk", price="500.00", tax_code="normal")]),
        at_order=True)
    assert costing.of_order(db, staff, order.object_id)["material"] == D(1000)
    motor = _article(db, staff, PART, "Motor")
    [ln] = expenses.lines_of_event(db, event) if hasattr(expenses, "lines_of_event") else _lines(db, event)
    pieces.receive(db, staff, motor, pieces.Incoming(origin="supplier", party=firm.object_id, line=ln.id))
    assert costing.of_order(db, staff, order.object_id)["material"] == D(500)


def _lines(db, event):  # noqa: F811
    from app.models import VoucherLine
    return db.query(VoucherLine).filter(VoucherLine.money_event_id == event.id).all()


def test_a_sub_order_rolls_up_and_its_made_piece_is_no_gap(db, staff, monkeypatch):  # noqa: F811
    """R46: der Bau kostet dort, wo er geschah; gehört er dazu, ist das gelieferte Stück keine Lücke."""
    build = make_order(db, staff, content=_flow([]))
    console = _article(db, staff, PART, "Konsole")
    [p] = pieces.receive(db, staff, console, pieces.Incoming(origin="made", company=build.company_object_id), made=True)
    pieces.grip(db, staff, build, p)
    steps.done(db, staff, build, 1, p.object_id, scanned=True)
    finish.finish(db, staff, build, p.object_id, "stock", scanned=True)
    flow = {**_flow([]), "finish": {"good": "customer", "papers": []}}
    sale = make_order(db, staff, content=flow, customer=party(db, "Kunde"))
    pieces.grip(db, staff, sale, p)
    steps.done(db, staff, sale, 1, p.object_id, scanned=True)
    finish.finish(db, staff, sale, p.object_id, "customer", scanned=True)
    assert db.query(OrderPiece).filter(OrderPiece.piece_id == p.id).count() == 2
    assert any("anderen Auftrag" in g["text"] for g in costing.of_order(db, staff, sale.object_id)["gaps"])
    orders.set_parent(db, build, sale.object_id)
    got = costing.of_order(db, staff, sale.object_id)
    assert not [g for g in got["gaps"] if g["line"] == "material"] and got["orders"] == 2


def test_the_customers_own_material_costs_nothing(db, staff, monkeypatch):  # noqa: F811
    order, (p,) = _order(db, staff, [], count=1, origin="customer")
    steps.done(db, staff, order, 1, p.object_id, scanned=True)
    got = costing.of_order(db, staff, order.object_id)
    assert got["material"] == 0 and not [g for g in got["gaps"] if g["line"] == "material"]


# ── Die Firma und das Recht ─────────────────────────────────────────────────────────────────────────

def test_the_year_of_the_company(db, staff, monkeypatch):  # noqa: F811
    home = _home(db)
    order = make_order(db, staff)
    expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id), _supplier(db).object_id,
                                                    taxes=[("normal", "32.00")]), at_order=True)
    for kind, name in (("rent", "Vermieter"), ("asset", "Maschinenhaus")):
        expenses.book(db, staff, home, _bill(_paper(db, home, name=name), _supplier(db, name).object_id,
                                             number=name, taxes=[("normal", "32.00")], cost_kind=kind), at_order=False)
    _enter(db, staff, _press(db, staff))
    monkeypatch.setattr(pay_slips, "slips", lambda *a, **kw: [])
    got = costing.result(db, staff, home, 2027)
    assert got["purchases"] == D(395) and [k["amount"] for k in got["kinds"]] == [D(395)]
    assert got["bought_assets"] == D(395) and got["depreciation"] == D(1800)
    assert got["result"] == D(-395 - 395 - 1800)          # die Anschaffung zählt nur über die Abschreibung


def test_costs_are_for_the_admin_alone(db, staff):  # noqa: F811
    worker = new_person(db, "employee", first_name="Anna", last_name="Muster")
    order = make_order(db, staff)
    for call in (lambda: costing.of_order(db, worker, order.object_id), lambda: costing.result(db, worker, _home(db)),
                 lambda: assets.register(db, worker, _home(db))):
        with pytest.raises(Forbidden):
            call()


def test_every_cost_route_is_private():
    """Kein Vorschlag aus einer Mail, nichts im Wissen: jede Route, die «costs» braucht, trägt ``PRIVATE_ROUTE``."""
    from app.main import app
    paths = app.openapi()["paths"]
    found = {(p, m): op for p, ops in paths.items() for m, op in ops.items()
             if p.endswith(("/costs", "/result", "/assets")) or "/asset" in p}
    assert len(found) >= 7
    key = next(iter(policy.PRIVATE_ROUTE))
    assert [k for k, op in found.items() if key not in op] == []
