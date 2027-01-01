"""►►► **E15 «Miete»** – R73, R75, R76; der Auftrag ist der Mietvertrag. ◄◄◄"""

from __future__ import annotations

import time
from datetime import date, timedelta
from decimal import Decimal as D

import pytest

from app.domain import money, vat_place
from app.domain import template as tpl
from app.domain.errors import Conflict, Invalid
from app.models import MoneyLine
from app.schemas.money import ReminderIn, ServiceIn
from app.schemas.step import AddIn
from app.services import checking, finish, invoices, loops, orders, pieces, planning, reminders, step_added, steps
from app.services import money as beleg
from tests.factories import party
from tests.test_e12_womit import PRESS, _article, db, staff  # noqa: F401
from tests.test_e15_wiederholung import _keys, _no_commit, today  # noqa: F401
from tests.test_geld import line, make_order

START = date(2027, 4, 1)
RENTAL = tpl.clean({"billing": "at_end", "start": {"pieces": "existing"}, "finish": {"good": "customer"},
                    "steps": [{"what": "Prüfen", "who": ["Bauen"], "where": "here", "sometimes": False}]})


def rent(**kw):
    return line("goods", "Miete Funkfernsteuerung", "1", "280.00", unit="Monat", tax_code="rent", **kw)


def _tick(db):  # noqa: F811
    return loops.run_due(db, time.monotonic() + 60)


def _hand_over(db, staff, order, device):  # noqa: F811
    pieces.grip(db, staff, order, device)
    steps.done(db, staff, order, 1, device.object_id, scanned=True)
    finish.finish(db, staff, order, device.object_id, "customer", scanned=True)


@pytest.fixture
def remote(db, staff):  # noqa: F811
    staff.competences = ["Bauen", "Konstruieren", "Büro", "Lager"]
    found = _article(db, staff, PRESS, "Funkfernsteuerung")
    return pieces.receive(db, staff, found, pieces.Incoming(origin="found", count=2, reason="Mietpark"))


@pytest.fixture
def lease(db, staff, today):  # noqa: F811
    today.day = START
    order = make_order(db, staff, content=RENTAL, customer=party(db, "Keller"))
    beleg.add_line(db, order.object_id, rent())
    beleg.add_line(db, order.object_id, line("work", "Inbetriebnahme", "1", "150.00", work_place="site"))
    return loops.start(db, staff, order, every="month", first=START, until=None)


# ── Der Steuercode ──────────────────────────────────────────────────────────────────────────────────

def test_r73_rent_is_a_domestic_code_with_its_own_sentence():
    assert money.rate_of("rent", START) == D("8.10") and money.rate_of("rent", date(2023, 12, 31)) == D("7.70")
    assert "Eigentum" in money.CODES["rent"].note and money.UNITS["Monat"].code == "MON"
    home = vat_place.Place(delivery_country="CH", seat_country="CH")
    codes = {k: vat_place.decide(k, None, home, [(k, None)]).codes for k in ("goods", "work", "service")}
    assert [k for k, c in codes.items() if "rent" in c] == ["goods"]             # vermietet wird eine Ware


def test_r73_no_rent_abroad(db, staff):  # noqa: F811
    from tests.test_geld import make_order as mk
    order = mk(db, staff, customer=party(db, "Kunde DE", country="DE"))
    with pytest.raises(Invalid) as e:
        beleg.add_line(db, order.object_id, rent())
    assert e.value.field == "tax_code"


def test_r73_rent_never_asks_for_the_property_and_runs_on_invoice(db, staff, lease):  # noqa: F811
    v = beleg.voucher_of(db, lease.root)
    rows = beleg.lines_of(db, v)
    assert money.GOODS not in money.owned_kinds(rows)
    assert money.ownership_problem([ln.kind for ln in rows], None)               # Gegenprobe: ohne die Ausnahme hielte es
    v.due_days = 0
    assert "Rechnung" in invoices._common_problem(db, lease.root, v, rows, START, None)


# ── Der Mietvertrag und seine Monate ────────────────────────────────────────────────────────────────

def test_the_first_month_is_the_contract_itself(db, staff, lease):  # noqa: F811
    assert loops.rent_period(db, lease.root) == (START, date(2027, 4, 30))
    assert _tick(db)["orders"] == 0 and loops.next_of(db, lease).start == date(2027, 5, 1)


def test_every_month_is_its_own_order_with_only_the_rent(db, staff, lease, remote, today):  # noqa: F811
    _hand_over(db, staff, lease.root, remote[0])
    today.day = date(2027, 5, 1)
    assert _tick(db)["orders"] == 1 and _tick(db)["orders"] == 0
    [may] = loops.successors(db, lease.root)
    assert (may.loop_on, may.loop_to, may.due) == (date(2027, 5, 1), date(2027, 5, 31), None)
    v = beleg.voucher_of(db, may)
    assert [ln.text for ln in beleg.lines_of(db, v)] == ["Miete Funkfernsteuerung"]    # die Inbetriebnahme war einmal
    got = steps.load(db, may)
    assert (got.steps.numbers, got.prog.units, got.bare) == ((), [None], True)
    assert checking.proposal(db, may, got) is None and not finish.view(db, staff, may).applies
    assert not planning.closed(db, may)
    assert steps.view(db, staff, may).places == []                               # R86: eine Mietperiode hat keine Schritte
    with pytest.raises(Conflict, match="ist eine Mietperiode"):
        step_added.add(db, staff, may, AddIn(after=0, step={"what": "Putzen", "who": ["Bauen"]}, reason="x"))
    keys = _keys(db, "money-next", "step", "finish", "order-due")
    assert f"money-next:{may.object_id}:invoice" in keys
    assert not [k for k in keys if str(may.object_id) in k and not k.startswith("money-next")]
    with pytest.raises(Conflict):
        pieces.grip(db, staff, may, remote[1])
    ev, _ = invoices.release(db, staff, may.object_id, ServiceIn())
    assert (ev.service_from, ev.service_to) == (date(2027, 5, 1), date(2027, 5, 31))
    assert [(r.tax_code, r.net, r.tax) for r in db.query(MoneyLine).filter(MoneyLine.money_event_id == ev.id)] == [
        ("rent", D("280.00"), D("22.68"))]
    assert planning.closed(db, may) and not [k for k in _keys(db, "money-next") if str(may.object_id) in k]


def test_rent_catches_up_every_month_after_a_halt(db, staff, lease, today):  # noqa: F811
    today.day = date(2027, 8, 10)
    assert _tick(db)["orders"] == 4
    assert [o.loop_on.month for o in loops.successors(db, lease.root)] == [5, 6, 7, 8]
    assert _keys(db, "loop-missed") == {}
    with pytest.raises(Conflict):
        loops.skip(db, staff, lease.root, loops.next_of(db, lease).on, "geschenkt")


def test_a_month_that_cannot_be_created_becomes_a_task(db, staff, lease, today, monkeypatch):  # noqa: F811
    """Eine Miete, die still aussetzt, wäre verlorenes Geld – nach drei Versuchen entscheidet ein Mensch."""
    make = loops.create
    monkeypatch.setattr(loops, "create", lambda *a: 1 / 0)
    today.day = date(2027, 5, 1)
    for _ in range(3):
        assert _keys(db, "loop-missed") == {}
        assert _tick(db)["failed"] == 1
    assert _keys(db, "loop-missed") and loops.view(db, lease.root)["next"]["missed"]
    monkeypatch.setattr(loops, "create", make)
    loops.create_next(db, staff, lease.root)
    assert _keys(db, "loop-missed") == {}


def test_r76_rent_ends_only_with_a_period_and_reminds_of_the_return(db, staff, lease, remote, today):  # noqa: F811
    _hand_over(db, staff, lease.root, remote[0])
    with pytest.raises(Invalid) as e:
        loops.end(db, staff, lease.root, date(2027, 6, 15), "Projekt fertig")
    assert e.value.field == "on" and "30.06.2027" in str(e.value.detail)
    loops.end(db, staff, lease.root, date(2027, 6, 30), "Projekt fertig")
    key = f"loop-return:{lease.root.object_id}"
    today.day = date(2027, 6, 15)
    assert key not in _keys(db, "loop-return")
    today.day = date(2027, 6, 16)
    assert key in _keys(db, "loop-return")
    today.day = date(2027, 9, 1)
    assert _tick(db)["orders"] == 2                                              # Mai und Juni, dann Schluss
    pieces.move(db, staff, remote[0], staff.object_id)                           # das Gerät ist zurück
    assert key not in _keys(db, "loop-return")


# ── Das Gerät ───────────────────────────────────────────────────────────────────────────────────────

def test_the_device_says_rented_and_a_swap_belongs_to_the_contract(db, staff, lease, remote, today):  # noqa: F811
    a, b = remote
    _hand_over(db, staff, lease.root, a)
    assert pieces.seen(db, a).state == "rented"
    assert [p.id for p, _ in loops.devices(db, lease)] == [a.id]
    today.day = date(2027, 5, 10)
    swap = make_order(db, staff, content=RENTAL, customer=party(db, "Keller"))
    pieces.move(db, staff, a, staff.object_id)
    _hand_over(db, staff, swap, b)
    assert pieces.seen(db, b).state == "customer"                                # Gegenprobe: gehört noch nicht dazu
    orders.set_parent(db, swap, lease.root.object_id)
    db.flush()
    assert pieces.seen(db, b).state == "rented" and pieces.seen(db, a).state == "person"
    assert [(p.id, since) for p, since in loops.devices(db, lease)] == [(b.id, today.day)]


def test_r75_only_the_third_reminder_asks_to_fetch_the_device(db, staff, lease, remote, today):  # noqa: F811
    _hand_over(db, staff, lease.root, remote[0])
    _, doc = invoices.release(db, staff, lease.root.object_id, ServiceIn())
    for n, day in enumerate((date(2027, 5, 12), date(2027, 6, 1), date(2027, 6, 20)), start=1):
        today.day = day
        reminders.release(db, staff, lease.root.object_id, ReminderIn(invoice=str(doc.object_id)))
        assert bool(_keys(db, "loop-stop")) == (n == 3)
    assert _tick(db)["orders"] == 2                                              # die Miete hält nie von selbst an


def test_without_a_rent_line_it_is_no_lease(db, staff):  # noqa: F811
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line("work"))
    c = loops.start(db, staff, order, every="month", first=START, until=START + timedelta(days=100))
    assert not c.plan.rent and loops.rent_period(db, order) is None


def test_a_rented_device_carries_no_warranty_and_each_month_its_date(db, staff, lease, remote, today):  # noqa: F811
    """Vermietet ist nicht verkauft: keine Gewährleistung. Und jeder Monat ist in der Liste zu unterscheiden."""
    device = remote[0]
    _hand_over(db, staff, lease.root, device)
    got = finish.cover(db, device)
    assert got.delivered == START and got.legal_until is None and got.until is None
    lease.root.title = "Miete Funk"
    db.flush()
    today.day = date(2027, 5, 1)
    assert loops.create_next(db, staff, lease.root).title == "Miete Funk | 01.05.2027"


def test_after_the_notice_only_an_earlier_end_is_offered(db, staff, lease):  # noqa: F811
    loops.end(db, staff, lease.root, date(2027, 6, 30), "Gerät nicht mehr gebraucht")
    assert loops.view(db, lease.root)["ends"] == [date(2027, 4, 30), date(2027, 5, 31)]
