"""Lohn 3 – die Befunde der Prüfung vom 15.12.2026 (K1–K2, W1–W5, Kleines) als Tests.

Jeder Fall mit Gegenprobe: was vorher falsch lief, und dass die Regel nicht immer anschlägt.
"""

from datetime import date
from decimal import Decimal

import pytest

from app.domain import leaving as lv
from app.domain.errors import Conflict, Forbidden, Invalid
from app.schemas.timekeeping import ContractIn
from app.services import history, leaving, payroll, payroll_final, payroll_qst, staff_facts, tasks
from app.services import timekeeping as t
from tests.factories import new_person
from tests.test_lohn_d2a import JAN, _facts, _home, _shown, as_who, clock, office  # noqa: F401
from tests.test_lohn_d3 import MARCH, _entry, _five_weeks, _notice, _zero_vacation, at, leaving_h1  # noqa: F401

D = Decimal


def _keys(db):
    return {x.key for x in tasks.collect(db)}


def _exit_contract(db, admin, person, day, by, **kw):
    t.add_contract(db, admin, person, ContractIn(valid_from=day, weekly_minutes=0, exit_kind=by, **kw))
    db.flush()


# ── K1: die Kündigung zurücknehmen ─────────────────────────────────────────────────────────

def test_k1_a_notice_can_be_withdrawn(db, office, clock):  # noqa: F811
    """Bug-Form: ``value=None`` wurde ``{}`` und lief in die Prüfung der Kündigung (500)."""
    company, admin, anna = office
    clock["t"] = at(2027, 6, 1)
    _notice(db, admin, anna, date(2027, 6, 1), by="employee", form="letter")
    assert leaving.exit_day(db, anna) == date(2027, 7, 31)
    clock["t"] = at(2027, 6, 3)
    staff_facts.write(db, admin, anna, kind="notice", value=None, valid_from=date(2027, 6, 3))
    db.flush()
    assert leaving.announced(db, anna) is None and leaving.exit_day(db, anna) is None


# ── K2: A hat EINE Quelle ──────────────────────────────────────────────────────────────────

def test_k2_a_from_the_notice_never_from_the_exit_contract(db, office, clock):  # noqa: F811
    """Bug-Form: der Austrittsvertrag vor A hielt A fest – eine spätere Krankheit verschob A nicht."""
    company, admin, anna = office
    oid = anna.object_id
    clock["t"] = at(2027, 6, 1)
    _notice(db, admin, anna, date(2027, 6, 1), by="company", form="letter", bans_checked=True)
    _exit_contract(db, admin, anna, date(2027, 8, 1), "company")
    assert leaving.exit_day(db, anna) == date(2027, 7, 31)
    assert f"pay-exit-contract:{oid}" not in _keys(db)    # Gegenprobe: er passt
    clock["t"] = at(2027, 7, 5)
    _entry(db, anna, anna, kind="absence", art="krank", day=date(2027, 7, 1), until=date(2027, 7, 5))
    assert leaving.exit_day(db, anna) == date(2027, 8, 31)                 # aus der Kündigung
    assert leaving.contract_mismatch(db, anna, t.load(db, anna)) == date(2027, 8, 1)
    assert f"pay-exit-contract:{oid}" in _keys(db)
    zero = t.load(db, anna).contracts[-1]
    t.add_contract(db, admin, anna, ContractIn(valid_from=date(2027, 9, 1), weekly_minutes=0,
                                               exit_kind="company", replaces_id=zero.id))
    db.flush()
    assert leaving.contract_mismatch(db, anna, t.load(db, anna)) is None
    assert f"pay-exit-contract:{oid}" not in _keys(db)
    assert payroll.compute(db, anna, company.object_id, date(2027, 8, 1)).leave.day == date(2027, 8, 31)


def test_k2_a_withdrawn_notice_makes_the_exit_contract_a_task(db, office, clock):  # noqa: F811
    company, admin, anna = office
    clock["t"] = at(2027, 1, 20)
    _notice(db, admin, anna, date(2027, 1, 20), by="fixed_end", requested_exit="2027-01-31")
    clock["t"] = at(2027, 2, 2)
    _exit_contract(db, admin, anna, date(2027, 2, 1), "fixed_end")
    assert f"pay-exit-contract:{anna.object_id}" not in _keys(db)
    staff_facts.write(db, admin, anna, kind="notice", value=None, valid_from=date(2027, 2, 2))
    db.flush()
    assert f"pay-exit-contract:{anna.object_id}" in _keys(db)


# ── W1: nichtig geworden ───────────────────────────────────────────────────────────────────

def test_w1_a_notice_that_became_void_is_a_task_with_the_first_day(db, office, clock):  # noqa: F811
    company, admin, anna = office
    oid = anna.object_id
    clock["t"] = at(2027, 6, 1)
    _notice(db, admin, anna, date(2027, 6, 1), by="company", form="letter", bans_checked=True)
    assert f"pay-void:{oid}" not in _keys(db)             # Gegenprobe
    clock["t"] = at(2027, 6, 3)
    _entry(db, anna, anna, kind="absence", art="krank", day=date(2027, 5, 31), until=date(2027, 6, 3))
    assert leaving.exit_day(db, anna) is None
    [due] = [d for d in payroll_final.due(db, [anna]) if d.key == f"pay-void:{oid}"]
    assert due.day == date(2027, 6, 4)
    assert f"pay-void:{oid}" in _keys(db)


# ── W2: der Wiedereintritt ─────────────────────────────────────────────────────────────────

def test_w2_after_a_reentry_there_is_no_exit_anywhere(db, office, clock):  # noqa: F811
    company, admin, anna = office
    oid = anna.object_id
    clock["t"] = at(2027, 1, 20)
    _notice(db, admin, anna, date(2027, 1, 20), by="fixed_end", requested_exit="2027-01-31")
    clock["t"] = at(2027, 2, 2)
    _exit_contract(db, admin, anna, date(2027, 2, 1), "fixed_end")
    assert leaving.exit_day(db, anna) == date(2027, 1, 31) and leaving.has_left(db, anna)
    assert f"pay-access:{oid}" in _keys(db)               # Gegenprobe: ausgetreten
    clock["t"] = at(2027, 4, 1)
    t.add_contract(db, admin, anna, ContractIn(
        valid_from=date(2027, 4, 1), weekly_minutes=2550, workdays=[0, 1, 2, 3, 4],
        company_object_id=company.object_id, monthly_wage=D("6700.00"), function="Schlosser",
        arg_group="industry", service_from=date(2027, 4, 1)))
    db.flush()
    clock["t"] = at(2027, 4, 20)
    assert leaving.exit_day(db, anna) is None and not leaving.has_left(db, anna)
    assert anna in payroll.employees(db, company.object_id, date(2027, 4, 1))
    found = _keys(db)
    assert not {k for k in found if k.startswith(("pay-access", "pay-reference", "pay-uvg",
                                                  "pay-final")) and str(oid) in k}
    staff_facts.write(db, anna, anna, kind="civil_status", value={"status": "married"},
                      valid_from=date(2027, 4, 20))
    with pytest.raises(Invalid):                          # Zeugnis: kein Austritt
        payroll_final.uvg_paper(db, admin, anna)


# ── W3: wer meldet ─────────────────────────────────────────────────────────────────────────

def test_w3_a_customer_reports_no_staff_facts(db, office, clock):  # noqa: F811
    company, admin, anna = office
    customer = new_person(db, "user")
    db.flush()
    with pytest.raises(Forbidden) as e:
        staff_facts.write(db, customer, customer, kind="civil_status", value={"status": "married"},
                          valid_from=date(2026, 12, 1))
    assert "angestellt" in e.value.detail
    staff_facts.write(db, anna, anna, kind="civil_status", value={"status": "married"},
                      valid_from=date(2026, 12, 1))       # Gegenprobe: angestellt


# ── W5: befristet, aber weitergearbeitet ──────────────────────────────────────────────────

def test_w5_stamping_after_a_fixed_end_is_a_task(db, office, clock):  # noqa: F811
    company, admin, anna = office
    oid = anna.object_id
    clock["t"] = at(2027, 1, 20)
    _notice(db, admin, anna, date(2027, 1, 20), by="fixed_end", requested_exit="2027-01-29")
    clock["t"] = at(2027, 2, 2)
    assert f"pay-fixed-over:{oid}" not in _keys(db)       # Gegenprobe
    _entry(db, anna, anna, kind="in", day=date(2027, 2, 1), time="0700")
    assert f"pay-fixed-over:{oid}" in _keys(db)


# ── W4: die Aufgaben fragen jede Person einmal ─────────────────────────────────────────────

def test_w4_tasks_read_each_person_once(db, office, clock):  # noqa: F811
    """Bug-Form: 10 Personen ≈ 6'700 Abfragen (je Quelle jede Person neu), gemessen 15.12.2026."""
    from sqlalchemy import event
    company, admin, anna = office
    clock["t"] = at(2027, 1, 4)
    from tests.test_lohn_d2a import _contract
    for _ in range(10):
        p = new_person(db, "employee", company=company.object_id, date_of_birth=date(1980, 1, 1))
        _facts(db, admin, p)
        _contract(db, admin, p, company)
    db.flush()
    clock["t"] = at(2027, 12, 10)
    n = [0]

    def count(*_a, **_k):
        n[0] += 1
    engine = db.get_bind()
    event.listen(engine, "before_cursor_execute", count)
    try:
        tasks.collect(db)
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert n[0] < 600, n[0]


# ── Kleines ───────────────────────────────────────────────────────────────────────────────

def test_the_six_months_before_the_end_never_run_into_the_next_month():
    assert lv.six_months_before(date(2027, 8, 31)) == date(2027, 2, 28)
    assert lv.six_months_before(date(2027, 7, 31)) == date(2027, 1, 31)
    inp = lv.Inputs(lv.Employment(date(2020, 1, 1), 0), {}, lambda d: d.weekday() < 5,
                    births=(date(2027, 3, 1),), male=True)
    e = lv.compute(inp, lv.Notice("company", date(2027, 6, 15)))
    assert e.day == date(2027, 9, 14) and "Kind geboren 1.3.2027" in e.steps[-1].text
    other = lv.Inputs(lv.Employment(date(2020, 1, 1), 0), {}, lambda d: d.weekday() < 5,
                      births=(date(2027, 3, 1),))
    assert lv.compute(other, lv.Notice("company", date(2027, 6, 15))).day == date(2027, 8, 31)
    took = lv.Inputs(lv.Employment(date(2020, 1, 1), 0),
                     {date(2027, 3, 2): lv.Day("vater", root=1)}, lambda d: d.weekday() < 5,
                     births=(date(2027, 3, 1),))           # die andere Mutter: Urlaub bezogen
    assert lv.compute(took, lv.Notice("company", date(2027, 6, 15))).day == date(2027, 9, 13)


def test_the_vacation_cut_of_last_year_stays_while_it_can_be_booked(db, office, clock):  # noqa: F811
    company, admin, _ = office
    clock["t"] = at(2027, 1, 4)
    p = _five_weeks(db, admin, company)
    clock["t"] = at(2027, 9, 28)
    _entry(db, admin, p, kind="absence", art="krank", day=date(2027, 10, 1), until=date(2027, 12, 31))
    key = f"pay-cut:{p.object_id}:2027"
    clock["t"] = at(2027, 12, 31)
    assert key in _keys(db)
    clock["t"] = at(2028, 1, 3)
    assert key in _keys(db)                               # Bug-Form: am 1.1. weg
    _entry(db, admin, p, kind="booking", art="vacation_cut", day=date(2027, 12, 31), minutes=0,
           vacation_minutes=0, note="nicht gekürzt")
    assert key not in _keys(db)


def test_the_run_skips_a_final_slip_before_its_payday(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    bob = new_person(db, "employee", company=company.object_id, date_of_birth=date(1985, 1, 1))
    clock["t"] = at(2027, 3, 8)
    _facts(db, admin, bob)
    _home(db, bob)
    t.add_contract(db, admin, bob, ContractIn(
        valid_from=MARCH, weekly_minutes=2550, workdays=[0, 1, 2, 3, 4],
        company_object_id=company.object_id, monthly_wage=D("6700.00"), function="Schlosser",
        arg_group="industry", service_from=MARCH))
    db.flush()
    shown = _shown(db, admin, company, MARCH)
    assert set(shown) == {anna.object_id, bob.object_id}  # die Vorschau zeigt beide
    rows = payroll.release(db, admin, company.object_id, MARCH, shown)
    assert [r.person_object_id for r in rows] == [bob.object_id]
    with pytest.raises(Conflict) as e:                    # nur sie: dann der Satz
        payroll.release(db, admin, company.object_id, MARCH, {anna.object_id: shown[anna.object_id]})
    assert e.value.code == "early"
    from app.services import payroll_view
    people = {x["object_id"]: x for x in payroll_view.run(db, admin, company.object_id, MARCH)["people"]}
    assert people[anna.object_id]["early"] == "Schlussabrechnung freigebbar ab 10.3.2027."
    assert people[bob.object_id]["early"] is None


def test_a_stale_regular_slip_does_not_hold_the_file_of_the_final_slip(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    bob = new_person(db, "employee", company=company.object_id, date_of_birth=date(1985, 1, 1))
    clock["t"] = at(2027, 3, 8)
    _facts(db, admin, bob)
    _home(db, bob)
    t.add_contract(db, admin, bob, ContractIn(
        valid_from=MARCH, weekly_minutes=2550, workdays=[0, 1, 2, 3, 4],
        company_object_id=company.object_id, monthly_wage=D("6700.00"), function="Schlosser",
        arg_group="industry", service_from=MARCH))
    db.flush()
    clock["t"] = at(2027, 3, 10)
    _zero_vacation(db, admin, anna)
    payroll.release(db, admin, company.object_id, MARCH, _shown(db, admin, company, MARCH))
    db.flush()
    payroll.add_line(db, admin, bob, MARCH, "bonus", D("100.00"), "Prämie")
    db.flush()                                            # Bobs Abrechnung rechnet nun anders
    payroll.make_file(db, admin, company.object_id, MARCH)            # die Schlussabrechnung geht
    db.flush()
    with pytest.raises(Conflict) as e:                    # Gegenprobe: die reguläre Datei wartet
        payroll.make_file(db, admin, company.object_id, MARCH)
    assert e.value.code == "stale"


def test_the_akonto_is_admin_only_in_the_history(db, office, clock):  # noqa: F811
    company, admin, anna = office
    clock["t"] = at(2027, 2, 15)
    payroll_qst.akonto(db, admin, company.object_id, "2027-01", D("4321.55"))
    db.flush()
    colleague = new_person(db, "employee", company=company.object_id)
    db.flush()
    seen = str(history.page(db, company.object_id, admin, changes=True).model_dump())
    hidden = str(history.page(db, company.object_id, colleague, changes=True).model_dump())
    assert "'pay_akontos'" in seen and "'pay_akontos'" not in hidden     # Betrag ohnehin geheim


# ── Was die Oberfläche brauchte (UI-Agent, 15.12.2026) ─────────────────────────────────────

def test_the_notice_preview_answers_through_its_route(db, office, clock, as_who):  # noqa: F811
    """Bug-Form: ``too_early`` war ein Satz, das Schema verlangte bool → immer 500."""
    company, admin, anna = office
    clock["t"] = at(2027, 6, 1)
    r = as_who(admin).post(f"/api/v1/erp/records/{anna.object_id}/staff-facts/notice/preview",
                           json={"value": {"by": "employee", "form": "letter",
                                           "requested_exit": "2027-06-15"},
                                 "valid_from": "2027-06-01"})
    assert r.status_code == 200, r.text
    assert r.json()["day"] == "2027-07-31" and "zu früh" in r.json()["too_early"]


def test_the_person_view_carries_the_open_vacation_cut_for_the_admin(db, office, clock):  # noqa: F811
    from app.services import payroll_view
    company, admin, _ = office
    clock["t"] = at(2027, 1, 4)
    p = _five_weeks(db, admin, company)
    _entry(db, admin, p, kind="absence", art="krank", day=date(2027, 1, 4), until=date(2027, 3, 10))
    clock["t"] = at(2027, 3, 8)
    [cut] = payroll_view.person(db, admin, p)["vacation_cut"]
    c = payroll_final.cut(t.load(db, p), 2027, date(2027, 3, 8))
    assert (cut["year"], cut["months"], cut["minutes"]) == (2027, c.months, c.rest) and c.rest > 0
    assert payroll_view.person(db, p, p)["vacation_cut"] == []           # nur der Admin


def test_a_file_says_whether_it_holds_final_slips(db, leaving_h1, clock):  # noqa: F811
    from app.services import payroll_view
    company, admin, anna = leaving_h1
    clock["t"] = at(2027, 3, 10)
    payroll.make_file(db, admin, company.object_id, date(2027, 2, 1))
    _zero_vacation(db, admin, anna)
    payroll.release(db, admin, company.object_id, MARCH, _shown(db, admin, company, MARCH))
    db.flush()
    payroll.make_file(db, admin, company.object_id, MARCH)
    db.flush()
    [march] = payroll_view.run(db, admin, company.object_id, MARCH)["files"]
    [feb] = payroll_view.run(db, admin, company.object_id, date(2027, 2, 1))["files"]
    assert march["final"] is True and feb["final"] is False
