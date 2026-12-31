"""►►► **E15 «Wiederholung»** – R74–R76, die gelernte Vorlaufzeit, «Ware fehlt». ◄◄◄

Die Vorlaufzeit rechnet gegen die von Hand gerechneten Fälle der Projektakte (``e15-wiederholung-miete.md`` §7). Je
Regel ein Test, je Wächter die Gegenprobe."""

from __future__ import annotations

import time
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal as D

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.core import clock
from app.domain import loop as dl
from app.domain import template as tpl
from app.domain.errors import Conflict, Invalid, NotFound
from app.models import Holiday, Order, TaskTake
from app.schemas.money import AcceptIn, CancelIn, ReminderIn, ServiceIn
from app.services import credits, finish, invoices, leadtime, loops, offers, pieces, reminders, steps, supply, tasks
from app.services import money as beleg
from tests.factories import party
from tests.test_e12_womit import PART, _article, db, staff  # noqa: F401
from tests.test_geld import line, make_order

T = date(2027, 6, 1)                  # ein Dienstag
FIRST = date(2027, 3, 1)
RUNS = [2, 3, 2, 2, 3, 1, 2, 4]


class Today:
    day = FIRST


@pytest.fixture(autouse=True)
def today(monkeypatch):
    now = Today()
    monkeypatch.setattr(clock, "today", lambda: now.day)
    return now


@pytest.fixture
def free_days(db):  # noqa: F811
    """Auffahrt und Pfingstmontag 2027."""
    from app.services import sites
    for d, name in ((date(2027, 5, 6), "Auffahrt"), (date(2027, 5, 17), "Pfingstmontag")):
        db.add(Holiday(company_object_id=sites.find_operator(db).object_id, day=d, name=name))
    db.flush()


def _works(*off):
    return lambda d: d.weekday() < 5 and d not in off


def _content(billing="at_end", womit=(), start="none"):
    raw = {"billing": billing, "start": {"pieces": start}, "steps": [
        {"what": "Ausliefern", "who": ["Lager"], "where": "here", "sometimes": False, "uses": list(womit)}]}
    return tpl.clean({**raw, **({"finish": {"good": "customer"}} if start != "none" else {})})


def _chain(db, staff, *, every="quarter", first=FIRST, until=None, **kw):  # noqa: F811
    order = make_order(db, staff, content=_content(**kw))
    beleg.add_line(db, order.object_id, line("goods", "Hydrauliköl", "2", "90.00"))
    beleg.set_ownership(db, order.object_id, "party")
    return loops.start(db, staff, order, every=every, first=first, until=until)


def _tick(db):  # noqa: F811
    return loops.run_due(db, time.monotonic() + 60)


@pytest.fixture(autouse=True)
def _no_commit(db, monkeypatch):  # noqa: F811
    """Der Takt speichert je Eintrag – im Test bleibt alles in der einen Transaktion."""
    monkeypatch.setattr(db, "commit", db.flush)


def _keys(db, *start):  # noqa: F811
    return {t.key: clock.local_day(t.since) for t in tasks.collect(db, tasks.staff_of(db)) if t.key.startswith(start)}


# ── Rein: Termine, Zeitraum, üblich ─────────────────────────────────────────────────────────────────

def test_the_dates_count_from_the_first_so_the_31st_never_becomes_the_28th():
    p = dl.Plan("month", date(2027, 1, 31))
    assert [dl.slot(p, k) for k in range(4)] == [
        date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31), date(2027, 4, 30)]
    assert dl.period(p, date(2027, 2, 28)) == (date(2027, 2, 28), date(2027, 3, 30))
    assert [dl.slot(dl.Plan("week", FIRST), k) for k in (1, 2)] == [date(2027, 3, 8), date(2027, 3, 15)]
    # Die Zeiträume schliessen lückenlos an, über zwei Jahre.
    ends = [dl.period(p, dl.slot(p, k)) for k in range(24)]
    assert all(b[0] == a[1] + timedelta(days=1) for a, b in zip(ends, ends[1:]))


@pytest.mark.parametrize("runs,want", [
    (RUNS, 3), ([2, 3, 2, 130, 3, 2, 2, 3], 3), ([2, 130], 130), ([4, 6, 9], 6), ([10, 14, 21], 14), ([], None),
    ([99, 99, 1, 1, 1, 1, 1, 1, 1, 2], 1)])
def test_usual_is_the_second_longest_of_the_last_eight(runs, want):
    assert dl.usual(runs) == want


def test_before_counts_working_days_and_skips_holidays():
    off = _works(date(2027, 5, 6), date(2027, 5, 17))
    assert dl.before(T, 3, off, FIRST) == date(2027, 5, 27)                      # ohne Reserve
    assert dl.before(T, 3 + dl.RESERVE, off, FIRST) == date(2027, 5, 20)         # mit einer Woche
    assert dl.before(T, 130 + dl.RESERVE, off, FIRST) == FIRST                   # nie vor dem Termin davor
    away = _works(*(date(2027, 7, 19) + timedelta(days=i) for i in range(14)))   # Betriebsferien
    assert dl.before(date(2027, 8, 2), 3, away, date(2027, 5, 1)) == date(2027, 7, 14)
    assert dl.before(date(2027, 8, 2), 3, _works(), date(2027, 5, 1)) == date(2027, 7, 28)


# ── Die Kette: beginnen, anlegen ────────────────────────────────────────────────────────────────────

def test_the_next_order_comes_as_early_as_it_usually_takes(db, staff, today, free_days, monkeypatch):  # noqa: F811
    c = _chain(db, staff)
    monkeypatch.setattr(leadtime, "runs", lambda *a, **k: RUNS)
    today.day = date(2027, 5, 19)
    assert _tick(db)["orders"] == 0
    n = loops.next_of(db, c)
    assert (n.on, n.start, n.run) == (T, date(2027, 5, 20), 3)
    assert "3 Arbeitstage, dazu eine Woche Reserve" in loops.sentence(db, c, n)
    today.day = date(2027, 5, 20)
    assert _tick(db)["orders"] == 1 and _tick(db)["orders"] == 0
    [o] = loops.successors(db, c.root)
    assert (o.loop_on, o.due, o.loop_to, o.created_by) == (T, T, None, None)
    old, new = beleg.voucher_of(db, c.root), beleg.voucher_of(db, o)
    assert [(ln.text, ln.quantity, ln.price, ln.tax_code) for ln in beleg.lines_of(db, new)] == \
        [(ln.text, ln.quantity, ln.price, ln.tax_code) for ln in beleg.lines_of(db, old)]
    assert (new.ownership, new.due_days, new.currency) == (old.ownership, old.due_days, old.currency)


def test_without_experience_the_next_order_comes_thirty_days_before(db, staff, today):  # noqa: F811
    c = _chain(db, staff)
    n = loops.next_of(db, c)
    assert (n.start, n.run) == (date(2027, 5, 2), None) and "darum 30 Tage vorher" in loops.sentence(db, c, n)
    today.day = date(2027, 5, 1)                                                 # Bug-Form: er kam schon am 1.3.
    assert _tick(db)["orders"] == 0
    today.day = date(2027, 5, 2)
    assert _tick(db)["orders"] == 1
    assert loops.next_of(db, c).start == date(2027, 8, 2)


def test_a_weekly_order_never_comes_before_the_date_before_it(db, staff):  # noqa: F811
    c = _chain(db, staff, every="week")
    n = loops.next_of(db, c)
    assert (n.on, n.start) == (date(2027, 3, 8), FIRST)
    assert "gleich nach dem Termin davor" in loops.sentence(db, c, n)


# ── Eigene Arbeit: «Keine Rechnung» wiederholt sich wie alles andere (Inhaber 28.12.2026) ───────────

def _own_work(db, staff, *, every="week", content=None):  # noqa: F811
    order = make_order(db, staff, content=content or _content(billing="none"))
    return loops.start(db, staff, order, every=every, first=FIRST, until=None)


def test_work_without_an_invoice_repeats_without_any_price(db, staff):  # noqa: F811
    c = _own_work(db, staff)
    assert beleg.voucher_of(db, c.root) is None and _tick(db) == {"orders": 1, "failed": 0}
    [o] = loops.successors(db, c.root)
    assert (o.loop_on, o.due) == (date(2027, 3, 8), date(2027, 3, 8)) and beleg.voucher_of(db, o) is None
    assert [r["state"] for r in loops.view(db, o)["rows"]] == ["open", "open"]


def test_every_date_is_owed_and_is_called_off_with_a_reason(db, staff, today):  # noqa: F811
    """Der offene Auftrag hält den nächsten nicht auf; einer lässt sich stornieren, ohne dass die Kette endet."""
    c = _own_work(db, staff)
    assert _tick(db)["orders"] == 1
    [a] = loops.successors(db, c.root)
    _born(db, a, FIRST)
    today.day = date(2027, 3, 8)
    assert _tick(db)["orders"] == 1                                              # der erste und zweite sind noch offen
    credits.cancel(db, staff, a.object_id, CancelIn(reason="Betriebsferien"))
    assert [r["state"] for r in loops.view(db, c.root)["rows"]] == ["open", "cancelled", "open"]
    assert loops.view(db, a)["rows"][1]["reason"] == "Betriebsferien"
    assert loops.next_of(db, c).on == date(2027, 3, 22)
    credits.cancel(db, staff, c.root.object_id, CancelIn(reason="Reinigung macht neu eine Firma"))
    today.day = date(2027, 3, 20)
    assert loops.view(db, a)["ended"] and _tick(db)["orders"] == 0               # der erste trägt die Kette


def test_a_rent_needs_an_invoice():
    got = dl.start_problem(_content(billing="none"), lines=1, rent=True, every="month", due_days=30, first=FIRST, until=None)
    assert got[0] == "every" and "braucht eine Vorlage mit Rechnung" in got[1]


def test_a_template_that_asks_for_nothing_does_not_repeat(db, staff):  # noqa: F811
    empty = tpl.clean({"billing": "none", "start": {"pieces": "none"}, "steps": []})
    with pytest.raises(Invalid, match="es gäbe nichts zu tun"):
        _own_work(db, staff, content=empty)


@pytest.mark.parametrize("good,want", [("stock", False), ("customer", True)])
def test_a_piece_that_stays_here_is_not_missing_for_the_next_date(db, staff, oil, good, want):  # noqa: F811
    """Unser Fahrzeug zur Prüfung kommt zurück – es fehlt danach keines. Ging es zum Kunden, fehlt es."""
    order = make_order(db, staff, content={**_content(billing="none", start="existing"), "finish": {"good": good}})
    [p] = _stock(db, staff, oil, 1)
    pieces.grip(db, staff, order, p)
    loops.start(db, staff, order, every="year", first=FIRST, until=None)
    assert (_miss(db, oil) is not None) is want
    # Bug-Form: nach dem Schluss des ersten Auftrags vergass die Kette, was er geliefert hatte.
    steps.done(db, staff, order, 1, p.object_id, scanned=True)
    finish.finish(db, staff, order, p.object_id, good, scanned=True)
    assert (_miss(db, oil) is not None) is want


def test_longer_than_the_interval_says_so(db, staff, monkeypatch):  # noqa: F811
    c = _chain(db, staff, every="month")
    monkeypatch.setattr(leadtime, "runs", lambda *a, **k: [30, 30])
    n = loops.next_of(db, c)
    assert n.start == FIRST and n.capped and "länger als der Takt" in loops.sentence(db, c, n)


def test_r74_one_order_per_date_held_by_the_database(db, staff):  # noqa: F811
    c = _chain(db, staff)
    loops.create(db, staff, c, T)
    with pytest.raises(Conflict):
        loops.create(db, staff, c, T)
    o = loops.successors(db, c.root)[0]
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(Order(object_id=999_999_991, version_id=o.version_id, party_object_id=o.party_object_id,
                         company_object_id=o.company_object_id, business=False, loop_order_id=c.root.id, loop_on=T))
            db.flush()


def test_the_loop_rows_are_append_only(db, staff):  # noqa: F811
    c = _chain(db, staff)
    with pytest.raises(DBAPIError), db.begin_nested():
        db.execute(text("UPDATE order_loops SET every = 'week' WHERE id = :i"), {"i": c.row.id})


def test_the_acceptance_of_the_first_order_carries_the_chain(db, staff, today):  # noqa: F811
    c = _chain(db, staff, billing="offer")
    assert loops.words(db, c.root) == "vierteljährlich ab 01.03.2027, bis auf Widerruf"
    assert _tick(db)["orders"] == 0                                              # ohne Zusage entsteht nichts
    assert "Wartet auf die Zusage." in loops.sentence(db, c, loops.next_of(db, c))
    offers.release(db, staff, c.root.object_id, FIRST + timedelta(days=30))
    offers.accept_by_hand(db, staff, c.root.object_id, AcceptIn(name="Hans Keller", via="phone"))
    today.day = date(2027, 5, 2)
    assert _tick(db)["orders"] == 1
    [o] = loops.successors(db, c.root)
    assert offers.order_lock(db, o) is None and offers.acceptance_of(db, beleg.voucher_of(db, o)) is None
    assert "gehört zur Wiederholung" in offers.offer_problem(db, o, beleg.voucher_of(db, o))
    today.day = T
    ev, doc = invoices.release(db, staff, o.object_id, ServiceIn())
    assert ("Wiederholung von", f"{c.root.object_id:09d}") in invoices.thread_of(db, o, beleg.voucher_of(db, o))


def test_an_offer_changes_when_the_repetition_is_added(db, staff):  # noqa: F811
    order = make_order(db, staff, content=_content("offer"))
    beleg.add_line(db, order.object_id, line("work", "Wartung", "1", "400.00"))
    offer, _ = offers.release(db, staff, order.object_id, FIRST + timedelta(days=30))
    assert offers.state_of(db, offer) == "open"
    c = loops.start(db, staff, order, every="year", first=FIRST, until=None)
    assert offers.state_of(db, offer) == "changed"
    offer, _ = offers.release(db, staff, order.object_id, FIRST + timedelta(days=30))
    loops.end(db, staff, order, date(2028, 3, 1), "Kunde hat gekündigt")
    assert offers.state_of(db, offer) == "open"                                  # eine Kündigung ändert sie nicht
    assert c.plan.until is None


@pytest.mark.parametrize("content,word", [
    ({"billing": "none"}, "nichts zu tun"), ({"billing": "deposit", "deposit_percent": 30}, "Anzahlung"),
    ({"billing": "at_end", "start": {"pieces": "from"}}, "Ausbau")])
def test_what_cannot_repeat(content, word):
    got = dl.start_problem(content, lines=1, rent=False, every="month", due_days=30, first=FIRST, until=None)
    assert got[0] == "every" and word in got[1]


def test_each_gap_names_its_field(db, staff):  # noqa: F811
    order = make_order(db, staff, content=_content())
    for kw, field in [({"every": "decade", "first": FIRST}, "every"), ({"every": "month", "first": FIRST}, "every")]:
        with pytest.raises(Invalid) as e:
            loops.start(db, staff, order, until=None, **kw)
        assert e.value.field == field
    beleg.add_line(db, order.object_id, line("work"))
    with pytest.raises(Invalid) as e:
        loops.start(db, staff, order, every="month", first=FIRST, until=FIRST - timedelta(days=1))
    assert e.value.field == "until"
    loops.start(db, staff, order, every="month", first=FIRST, until=None)
    with pytest.raises(Invalid):
        loops.start(db, staff, order, every="month", first=FIRST, until=None)    # nur einmal


# ── Nach einem Stillstand, auslassen, kündigen ──────────────────────────────────────────────────────

def _born(db, order, day):  # noqa: F811
    """Wann ein Auftrag entstand – die Uhr der Datenbank steht im Test nicht auf 2027."""
    order.created_at = datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc)
    db.flush()


def test_after_a_halt_only_the_oldest_missed_delivery_comes_by_itself(db, staff, today):  # noqa: F811
    c = _chain(db, staff, every="month")
    today.day = date(2027, 6, 15)                                                # 1.4., 1.5., 1.6. verpasst
    assert _tick(db)["orders"] == 1
    [o] = loops.successors(db, c.root)
    assert o.loop_on == date(2027, 4, 1)
    _born(db, o, today.day)
    assert _tick(db)["orders"] == 0
    assert f"loop-missed:{c.root.object_id}" in _keys(db, "loop-")
    assert loops.view(db, o)["missed"] == 2
    assert loops.view(db, o)["later"] == [date(2027, 6, 1), date(2027, 7, 1)]
    loops.skip(db, staff, o, date(2027, 5, 1), "Kunde wollte nicht")
    assert loops.next_of(db, c).on == date(2027, 6, 1)
    # Bug-Form (Chrome-Test 21.12.2026): zweimal «Auslassen» traf still auch den nächsten Termin.
    with pytest.raises(Conflict, match="01.05.2027 ist nicht mehr offen – der nächste ist 01.06.2027"):
        loops.skip(db, staff, o, date(2027, 5, 1), "Kunde wollte nicht")
    assert loops.next_of(db, c).on == date(2027, 6, 1)
    _born(db, loops.create_next(db, staff, o), today.day)
    assert _keys(db, "loop-") == {}
    assert loops.next_of(db, c).on == date(2027, 7, 1) and _tick(db)["orders"] == 1  # wieder von selbst


def test_what_comes_after_the_next_date_ends_with_the_chain(db, staff):  # noqa: F811
    c = _chain(db, staff, until=date(2027, 9, 30))
    assert loops.view(db, c.root)["later"] == [date(2027, 9, 1)]


def test_r76_ending_keeps_what_exists_and_needs_a_reason(db, staff, today):  # noqa: F811
    c = _chain(db, staff)
    loops.create(db, staff, c, T)
    for on, reason, field in [(FIRST - timedelta(days=1), "x", "on"), (date(2027, 5, 1), "x", "on"), (T, " ", "reason")]:
        with pytest.raises(Invalid) as e:
            loops.end(db, staff, c.root, on, reason)
        assert e.value.field == field
    c = loops.end(db, staff, c.root, date(2027, 8, 31), "Kunde hat gekündigt")
    assert loops.next_of(db, c) is None
    today.day = date(2028, 1, 1)
    assert _tick(db)["orders"] == 0 and loops.view(db, c.root)["ended"]


def test_a_failing_order_does_not_stop_the_others_and_becomes_a_task(db, staff, today, monkeypatch):  # noqa: F811
    a, b = _chain(db, staff), _chain(db, staff)
    today.day = date(2027, 5, 2)
    make = loops.create
    monkeypatch.setattr(loops, "create", lambda s, who, c, on: make(s, who, c, on) if c.root.id == b.root.id else 1 / 0)
    assert _tick(db) == {"orders": 1, "failed": 1}
    _tick(db), _tick(db)
    assert f"loop-missed:{a.root.object_id}" in _keys(db, "loop-missed")
    assert _tick(db)["failed"] == 0                                              # aufgegeben, gemeldet


# ── Der Lauf wird gemessen, nicht geschätzt ─────────────────────────────────────────────────────────

def test_a_run_counts_from_the_first_take_and_never_from_the_creation(db, staff, today):  # noqa: F811
    staff.competences = ["Lager"]
    part = _article(db, staff, PART, "Konsole")
    order = make_order(db, staff, content=_content(start="existing"))
    [p] = pieces.receive(db, staff, part, pieces.Incoming(origin="found", reason="Bestand"))
    pieces.grip(db, staff, order, p)
    _born(db, order, FIRST)
    db.add(TaskTake(person_object_id=staff.object_id, task_key=f"step:{order.object_id}:1", object_id=order.object_id,
                    at=datetime(2027, 5, 26, 8, tzinfo=timezone.utc)))
    steps.done(db, staff, order, 1, p.object_id, scanned=True)
    template = order.version_id
    from app.models import Version
    nr = db.get(Version, template).thing_object_id
    assert leadtime.runs(db, template=nr) == []                                  # noch nicht abgeschlossen
    today.day = date(2027, 5, 28)
    finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    assert leadtime.runs(db, template=nr) == [3]                                 # Mi, Do, Fr – nicht 64


# ── «Ware fehlt» ────────────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def oil(db, staff):  # noqa: F811
    return _article(db, staff, PART, "Filtersatz")


def _stock(db, staff, found, n):  # noqa: F811
    return pieces.receive(db, staff, found, pieces.Incoming(origin="found", count=n, reason="Bestand"))


def _womit(found, q="1"):
    return [{"article": found.object_id, "quantity": q}]


def _miss(db, found):  # noqa: F811
    return loops.outlook(db).miss.get(found.object_id)


def test_missing_goods_hold_the_order_and_warn_a_delivery_time_earlier(db, staff, oil, today, free_days,  # noqa: F811
                                                                       monkeypatch):
    c = _chain(db, staff, womit=_womit(oil))
    monkeypatch.setattr(leadtime, "runs", lambda *a, **k: RUNS)
    monkeypatch.setattr(leadtime, "delivery", lambda *a, **k: ([10, 14, 21], []))
    _stock(db, staff, oil, 1)                                                    # für die Wurzel selbst
    m = _miss(db, oil)
    assert (m.on, m.short, m.lead, m.since) == (T, D(1), 14, date(2027, 5, 6))   # 20.05. − 14 Tage
    assert supply.sentence(m, "Stk") == ("1 Stk fehlt für den 01.06.2027. Die Lieferzeit ist üblicherweise 14 Tage – "
                                         "bestellen bis 06.05.2027.")
    key = f"article-supply:{oil.object_id}"
    today.day = date(2027, 5, 5)
    assert key not in _keys(db, "article-supply")
    today.day = date(2027, 5, 6)
    assert _keys(db, "article-supply")[key] == date(2027, 5, 6)
    today.day = date(2027, 5, 21)
    assert _tick(db)["orders"] == 0
    assert "es fehlt Filtersatz" in loops.sentence(db, c, loops.next_of(db, c))
    _stock(db, staff, oil, 1)
    assert _tick(db)["orders"] == 1
    assert _miss(db, oil).on == date(2027, 9, 1)                                  # die Entnahme steht noch aus und zählt


def test_ordered_rests_the_notice_until_the_goods_should_be_here(db, staff, oil, today):  # noqa: F811
    _chain(db, staff, womit=_womit(oil), until=T)
    assert f"article-supply:{oil.object_id}" in _keys(db, "article-supply")       # ohne Erfahrung sofort
    for bad in ("0", "-1", "viel", "1.0001"):
        with pytest.raises(Invalid) as e:
            supply.ordered(db, oil.object_id, bad)
        assert e.value.field == "quantity"
    supply.ordered(db, oil.object_id, "4")
    born = leadtime.delivery(db, oil.object_id)[1][0].day                         # die Uhr der Datenbank
    row = supply.view(db, oil.object_id)
    assert row["coming"][0]["expected"] == born + timedelta(days=leadtime.WAIT)
    today.day = born
    assert _keys(db, "article-supply") == {}
    today.day = born + timedelta(days=leadtime.WAIT + 1)
    assert supply.view(db, oil.object_id)["miss"]["late"]


def _ordered(db, article, quantity):  # noqa: F811
    supply.ordered(db, article.object_id, quantity)
    db.execute(text("SELECT pg_sleep(0.01)"))


def _arrives(db, staff, article, count):  # noqa: F811
    pieces.receive(db, staff, article, pieces.Incoming(origin="supplier", count=count, party=party(db, "Lieferant").object_id))


def _open(db, article):  # noqa: F811
    return [(o.quantity, o.whole) for o in leadtime.delivery(db, article.object_id)[1]]


def test_the_arrival_that_fills_the_order_is_the_delivery_time(db, staff, oil):  # noqa: F811
    _ordered(db, oil, "4")
    _stock(db, staff, oil, 1)
    assert leadtime.delivery(db, oil.object_id)[0] == []                          # «gefunden» ist keine Lieferung
    _arrives(db, staff, oil, 4)
    assert leadtime.delivery(db, oil.object_id) == ([0], [])


def test_a_partial_delivery_leaves_the_rest_open(db, staff, oil):  # noqa: F811
    """10 bestellt, 6 da: 4 sind noch unterwegs, und die Lieferzeit lernt erst vom letzten Teil."""
    _ordered(db, oil, "10")
    _arrives(db, staff, oil, 6)
    assert leadtime.delivery(db, oil.object_id)[0] == [] and _open(db, oil) == [("4", "10")]
    _arrives(db, staff, oil, 4)
    assert leadtime.delivery(db, oil.object_id) == ([0], [])


def test_arrivals_fill_the_oldest_order_first(db, staff, oil):  # noqa: F811
    _ordered(db, oil, "3")
    _ordered(db, oil, "5")
    _arrives(db, staff, oil, 4)
    assert leadtime.delivery(db, oil.object_id)[0] == [0] and _open(db, oil) == [("4", "5")]


def _ago(db, sql, days, i):  # noqa: F811
    """Eine Zeile in die Vergangenheit legen – ohne die Trigger, die sie festhalten."""
    db.flush()
    db.execute(text("SET LOCAL session_replication_role = replica"))
    db.execute(text(sql), {"at": datetime.now(timezone.utc) - timedelta(days=days), "id": i})
    db.execute(text("SET LOCAL session_replication_role = origin"))
    db.expire_all()


def test_a_missing_rest_does_not_spoil_every_later_delivery_time(db, staff, oil):  # noqa: F811
    """9 von 10 geliefert, danach dreimal alles nach 5 Tagen: gelernt ist 5, offen bleibt der alte Rest – und «Kommt nicht mehr»
    nimmt ihn heraus. Bug-Form: jede volle Lieferung füllte zuerst den Rest der Bestellung davor (105 Tage)."""
    for days, count in ((400, 9), (300, 10), (200, 10), (100, 10)):
        supply.ordered(db, oil.object_id, "10")
        _ago(db, "UPDATE log SET at = :at WHERE id = :id", days, leadtime._orders_of(db, oil.object_id)[-1][0].id)
        for p in pieces.receive(db, staff, oil, pieces.Incoming(origin="supplier", count=count, party=party(db, "L").object_id)):
            _ago(db, "UPDATE pieces SET created_at = :at WHERE id = :id", days - 5, p.id)
    took, [rest] = leadtime.delivery(db, oil.object_id)
    assert took == [5, 5, 5] and (rest.quantity, rest.whole) == ("1", "10")
    assert rest.id == leadtime._orders_of(db, oil.object_id)[0][0].id
    supply.drop(db, oil.object_id, rest.id, "nicht mehr lieferbar")
    assert leadtime.delivery(db, oil.object_id) == ([5, 5, 5], [])


def test_a_rest_that_never_comes_takes_nothing_of_the_next_delivery(db, staff, oil):  # noqa: F811
    """«Kommt nicht mehr», mit Grund und im Verlauf: die nächste Lieferung gehört ganz der nächsten Bestellung."""
    _ordered(db, oil, "10")
    _arrives(db, staff, oil, 6)
    [rest] = leadtime.delivery(db, oil.object_id)[1]
    with pytest.raises(Invalid) as e:
        supply.drop(db, oil.object_id, rest.id, " ")
    assert e.value.field == "reason"
    supply.drop(db, oil.object_id, rest.id, "nicht mehr lieferbar")
    assert leadtime.delivery(db, oil.object_id) == ([], [])
    with pytest.raises(NotFound):
        supply.drop(db, oil.object_id, rest.id, "nochmals")
    _ordered(db, oil, "5")
    _arrives(db, staff, oil, 5)
    assert leadtime.delivery(db, oil.object_id) == ([0], [])


def test_two_chains_share_the_stock_in_order_of_their_dates(db, staff, oil, today, monkeypatch):  # noqa: F811
    monkeypatch.setattr(leadtime, "runs", lambda *a, **k: RUNS)
    monkeypatch.setattr(leadtime, "delivery", lambda *a, **k: ([14, 14, 14], []))
    first = _chain(db, staff, womit=_womit(oil), until=T)
    second = _chain(db, staff, womit=_womit(oil), first=date(2027, 3, 8), until=date(2027, 6, 8))
    _stock(db, staff, oil, 3)                                                    # beide Wurzeln und ein Termin
    out = loops.outlook(db)
    assert (first.root.id, T) not in out.lacking and (second.root.id, date(2027, 6, 8)) in out.lacking
    assert out.miss[oil.object_id].on == date(2027, 6, 8)


def test_self_made_goods_count_their_own_run(db, staff, oil, today, monkeypatch):  # noqa: F811
    c = _chain(db, staff, womit=_womit(oil), until=T)
    monkeypatch.setattr(supply, "_made", lambda *a: True)
    monkeypatch.setattr(leadtime, "runs", lambda *a, article=None, **k: [4, 6, 9] if article else RUNS)
    m = _miss(db, oil)
    start = loops.next_of(db, c).start
    assert (m.lead, m.since) == (6, dl.before(start, 6, _works(), FIRST)) and "produzieren" in supply.sentence(m, "Stk")


def test_a_running_order_keeps_what_it_still_needs(db, staff, oil):  # noqa: F811
    """Gegenprobe: ohne ``_running`` zählte das eine Stück doppelt – für den laufenden Auftrag und die Kette."""
    _chain(db, staff, womit=_womit(oil), until=T)
    _stock(db, staff, oil, 2)                                                    # eins für die Wurzel, eins für den 1.6.
    assert _miss(db, oil) is None
    make_order(db, staff, content=_content(womit=_womit(oil)))
    assert _miss(db, oil).short == 1


# ── Mahnungen (R75) ─────────────────────────────────────────────────────────────────────────────────

def test_r75_the_second_reminder_asks_and_never_stops_by_itself(db, staff, today):  # noqa: F811
    c = _chain(db, staff)
    _, doc = invoices.release(db, staff, c.root.object_id, ServiceIn())
    for level, day in ((1, date(2027, 4, 12)), (2, date(2027, 4, 30))):
        assert not [k for k in _keys(db, "loop-stop")]
        today.day = day
        reminders.release(db, staff, c.root.object_id, ReminderIn(invoice=str(doc.object_id)))
    assert f"loop-stop:{c.root.object_id}" in _keys(db, "loop-stop")
    today.day = date(2027, 5, 2)
    assert loops.view(db, c.root)["stop"] == 2 and _tick(db)["orders"] == 1       # geliefert wird trotzdem
    loops.keep(db, staff, c.root, "Zahlt nächste Woche")
    assert _keys(db, "loop-stop") == {}
