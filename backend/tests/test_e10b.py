"""►►► **E10b** – «aufbrauchen bis Auftrag … fertig ist» (U27), die Jahresauswertung der Stunden (R51) und die
Garantieverlängerung (U30). ◄◄◄

Je Regel ein Test, je Wächter die Gegenprobe."""

from __future__ import annotations

from datetime import date

import pytest

from app.core import clock
from app.core.actor import act
from app.domain import article as art
from app.domain.errors import Invalid
from app.services import articles, objects, pieces, steps, versions
from tests.factories import house, new_person
from tests.runner import session
from tests.test_geld import make_order

DAY = date(2027, 3, 10)
PART = {"unit": "Stk", "trace": "none", "safety": False, "asset": False, "maturity": "series", "spec": ["Träger"]}
NEXT = {**PART, "spec": ["Träger", "verzinkt"]}
FLOW = {"billing": "none", "start": {"pieces": "existing"}, "steps": [
    {"what": "Zuschneiden", "who": ["Bauen"], "where": "here", "sometimes": False},
    {"what": "Strahlen", "who": ["Bauen"], "where": "away", "sometimes": True},
]}


@pytest.fixture
def db():
    s = session()
    house(s)
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture
def staff(db):
    who = new_person(db, "admin", first_name="Clemens", last_name="Fritsche")
    who.competences = ["Bauen", "Konstruieren"]
    act(db, "person", who.object_id, "test")
    return who


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


def _stocked(db, staff, count=3):
    """Ein Artikel mit Fassung 1, ``count`` Stücke frei, eines davon in einem laufenden Auftrag mit Schritten."""
    found = articles.create(db, staff, "Konsole")
    articles.release(db, staff, found, PART, "Erste Fassung", None, art.Change())
    made = pieces.receive(db, staff, found, pieces.Incoming(origin="found", count=count, reason="Anfangsbestand"))
    order = make_order(db, staff, content=FLOW)
    pieces.grip(db, staff, order, made[0])
    return found, order, made


def _by_order(order_id=None, previous="use_up"):
    return art.Change("yes", previous, None, order_id)


# ── «Aufbrauchen bis Auftrag … fertig ist» (U27) ────────────────────────────────────────────────────

def test_use_up_lasts_until_the_chosen_order_is_finished(db, staff):
    found, order, made = _stocked(db, staff)
    articles.release(db, staff, found, NEXT, "Verzinkt", None, _by_order(order.object_id))
    st = articles.states(db, found)
    assert st[2].state == "valid" and st[1].state == "use_up" and st[1].order == order.object_id
    steps.done(db, staff, order, 1, made[0].object_id, scanned=True)
    assert articles.states(db, found)[1].state == "use_up"           # noch nicht fertig
    steps.skip(db, staff, order, 2, "Kunde strahlt selbst")
    assert articles.states(db, found)[1].state == "used_up"          # fertig → aufgebraucht


def test_counterproof_without_the_finished_orders_the_old_version_would_stay(db, staff):
    """Die Gegenprobe: ohne die Menge der fertigen Aufträge bliebe die Vorfassung «aufbrauchen»."""
    found, order, made = _stocked(db, staff)
    articles.release(db, staff, found, NEXT, "Verzinkt", None, _by_order(order.object_id))
    steps.done(db, staff, order, 1, made[0].object_id, scanned=True)
    steps.skip(db, staff, order, 2, "Kunde strahlt selbst")
    rows = [art.Seen(v.id, v.n, dict(v.content), True) for v in versions.of(db, found.object_id)]
    blind = art.states("x", rows, DAY, {1: 2}, None)
    assert blind[1].state == "use_up"
    assert art.states("x", rows, DAY, {1: 2}, {order.object_id})[1].state == "used_up"


def test_the_order_must_exist_and_still_run(db, staff):
    found, order, made = _stocked(db, staff)
    with pytest.raises(Invalid) as exc:
        articles.release(db, staff, found, NEXT, "Verzinkt", None, _by_order(999_999_998))
    assert exc.value.field == "use_up_order" and "gibt es nicht" in exc.value.detail
    steps.done(db, staff, order, 1, made[0].object_id, scanned=True)
    steps.skip(db, staff, order, 2, "Kunde strahlt selbst")
    check = articles.check(db, staff, found, NEXT, "Verzinkt", _by_order(order.object_id))
    assert check.problem_field == "use_up_order" and "schon fertig" in check.problem
    with pytest.raises(Invalid) as exc:
        articles.release(db, staff, found, NEXT, "Verzinkt", None, _by_order(order.object_id))
    assert exc.value.field == "use_up_order"
    assert articles.valid(db, found).n == 1


def test_an_order_only_goes_with_use_up(db, staff):
    found, order, _ = _stocked(db, staff)
    with pytest.raises(Invalid) as exc:
        articles.release(db, staff, found, NEXT, "Verzinkt", None, _by_order(order.object_id, "blocked"))
    assert exc.value.field == "use_up_order"


def test_the_route_takes_and_shows_the_order(db, staff, monkeypatch):
    from fastapi.testclient import TestClient
    from app.core.auth import get_current_user
    from app.core.database import get_db
    from app.main import app
    found, order, _ = _stocked(db, staff)
    nr = objects.obj_nr(found.object_id)
    monkeypatch.setattr(db, "commit", db.flush)
    app.dependency_overrides[get_current_user] = lambda: staff
    app.dependency_overrides[get_db] = lambda: db
    try:
        c = TestClient(app)
        r = c.post(f"/api/v1/erp/articles/{nr}/versions", json={
            "content": NEXT, "reason": "Verzinkt", "interchangeable": "yes", "previous": "use_up",
            "use_up_order": order.object_id})
        assert r.status_code == 201, r.text
        shown = {v["n"]: v for v in r.json()["versions"]}
        assert shown[1]["state"] == "use_up" and shown[1]["until_order"] == order.object_id
    finally:
        app.dependency_overrides.clear()


# ── Die Jahresauswertung der Stunden (R51) ──────────────────────────────────────────────────────────

def test_r51_year_sums_the_months_and_leaves_other_years_out(db, staff, monkeypatch):
    from datetime import datetime, timezone
    from app.models import TaskTake
    from app.services import task_time
    _, order, _ = _stocked(db, staff)

    def at(y, m, d, h):
        return datetime(y, m, d, h, tzinfo=timezone.utc)
    db.add(TaskTake(person_object_id=staff.object_id, task_key="x", object_id=order.object_id, at=at(2027, 1, 1, 0)))
    db.flush()
    blocks = [(at(2027, 1, 5, 7), at(2027, 1, 5, 9)), (at(2027, 3, 2, 7), at(2027, 3, 2, 10)),
              (at(2028, 1, 4, 7), at(2028, 1, 4, 8))]
    monkeypatch.setattr(task_time, "_blocks", lambda book, now: blocks)
    assert task_time.year(db, staff, 2027) == {order.object_id: 300}
    jan = task_time.month(db, staff, date(2027, 1, 1))[order.object_id]
    mar = task_time.month(db, staff, date(2027, 3, 1))[order.object_id]
    assert jan + mar == 300                        # das Jahr ist die Summe seiner Monate
    assert task_time.year(db, staff, 2028) == {order.object_id: 60}


def test_r51_the_route_takes_a_year_never_both(db, staff, monkeypatch):
    from fastapi.testclient import TestClient
    from app.core.auth import get_current_user
    from app.core.database import get_db
    from app.main import app
    app.dependency_overrides[get_current_user] = lambda: staff
    app.dependency_overrides[get_db] = lambda: db
    try:
        c = TestClient(app)
        base = f"/api/v1/erp/time/{staff.object_id}/orders"
        assert c.get(base, params={"year": 2027}).status_code == 200
        r = c.get(base, params={"year": 2027, "month": "2027-03"})
        assert r.status_code == 400 and r.json()["field"] == "year"
    finally:
        app.dependency_overrides.clear()


# ── Die Garantieverlängerung (U30, Expertenrunde 21.12.2026) ────────────────────────────────────────

def _ext(piece, months=24, **kw):
    from app.schemas.money import LineIn
    return LineIn(kind="goods", text="Garantieverlängerung", price="450.00", warranty_piece=piece,
                  warranty_months=months, **kw)


def _sold(db, staff, customer=None):
    """Ein Auftrag mit einem Stück, das wir verkaufen."""
    from tests.test_geld import make_order as order_for
    found = articles.create(db, staff, "Heckkran")
    articles.release(db, staff, found, PART, "Erste Fassung", None, art.Change())
    (made,) = pieces.receive(db, staff, found, pieces.Incoming(origin="found", count=1, reason="Gebaut"))
    order = order_for(db, staff, content={"billing": "at_end"}, customer=customer)
    pieces.grip(db, staff, order, made)
    from app.services import money as beleg
    beleg.set_ownership(db, order.object_id, "party")
    return order, made


def test_an_extension_with_its_piece_in_ch_takes_the_normal_rate_and_shows_on_the_paper(db, staff):
    from app.schemas.money import ServiceIn
    from app.services import documents, invoices
    from app.services import money as beleg
    order, made = _sold(db, staff)
    ln = beleg.add_line(db, order.object_id, _ext(made.object_id))
    assert ln.tax_code == "normal" and ln.warranty_months == 24
    _, doc = invoices.release(db, staff, order.object_id, ServiceIn())
    html = documents.raw_of(db, doc).decode()
    assert "Garantie + 24 Monate" in html and objects.obj_nr(made.object_id) in html


@pytest.mark.parametrize("country,zip_code", [("DE", "80331"), ("AT", "1010"), ("DE", "78266")])
def test_an_extension_abroad_is_refused_buesingen_too(db, staff, country, zip_code):
    """DE und AT: eine Versicherung (Versicherungsteuer) – auch Büsingen, das für die MWST Inland ist."""
    from app.services import money as beleg
    from tests.factories import party
    order, made = _sold(db, staff, customer=party(db, "Kunde", country=country, zip_code=zip_code))
    with pytest.raises(Invalid) as exc:
        beleg.add_line(db, order.object_id, _ext(made.object_id))
    assert exc.value.field == "warranty_piece" and "Versicherung" in exc.value.detail


def test_an_extension_in_li_goes(db, staff):
    from app.services import money as beleg
    from tests.factories import party
    order, made = _sold(db, staff, customer=party(db, "Kunde LI", country="LI", zip_code="9490"))
    assert beleg.add_line(db, order.object_id, _ext(made.object_id)).tax_code == "normal"


def test_an_extension_needs_the_piece_in_this_order_ours_and_both_values(db, staff):
    from app.services import money as beleg
    order, made = _sold(db, staff)
    other, elsewhere = _sold(db, staff)
    with pytest.raises(Invalid) as exc:
        beleg.add_line(db, order.object_id, _ext(elsewhere.object_id))
    assert exc.value.field == "warranty_piece" and "selben Auftrag" in exc.value.detail
    with pytest.raises(Invalid) as exc:
        beleg.add_line(db, order.object_id, _ext(made.object_id, months=None))
    assert exc.value.field == "warranty_months"
    with pytest.raises(Invalid) as exc:
        beleg.add_line(db, order.object_id, _ext(999_999_997))
    assert exc.value.field == "warranty_piece" and "gibt es nicht" in exc.value.detail


def test_an_extension_that_turns_invalid_later_holds_the_paper(db, staff):
    """Geht das Stück aus dem Auftrag, hält das Papier mit dem Satz an der Position – nie still gestellt."""
    from app.schemas.money import ServiceIn
    from app.services import invoices
    from app.services import money as beleg
    order, made = _sold(db, staff)
    beleg.add_line(db, order.object_id, _ext(made.object_id))
    pieces.let_go(db, staff, order, made)
    with pytest.raises(Exception) as exc:
        invoices.release(db, staff, order.object_id, ServiceIn())
    assert "selben Auftrag" in str(exc.value)
    shown = beleg.view(db, order.object_id)["lines"][0]
    assert shown["problem_field"] == "warranty_piece"


def test_the_rule_itself_counterproof_countries():
    """Die Regel rein: CH, LI ja; DE, AT nein; unbekannt zählt als CH; Normalsatz Pflicht."""
    from app.domain import warranty as w

    def ask(countries, code="normal", months=12, here=True, ours=True):
        return w.extension_problem(months=months, piece_here=here, piece_ours=ours, countries=countries, code=code)
    assert ask(("CH", "LI")) is None and ask((None, None)) is None
    assert ask(("CH", "DE"))[0] == "warranty_piece" and ask(("AT", "CH"))[0] == "warranty_piece"
    assert ask(("CH",), code="reduced")[0] == "tax_code"
    assert ask(("CH",), months=121)[0] == "warranty_months" and ask(("CH",), months=0)[0] == "warranty_months"
    assert ask(("CH",), ours=False)[0] == "warranty_piece"
