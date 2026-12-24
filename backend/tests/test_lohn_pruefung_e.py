"""►►► **Prüfung der Lohn-Pakete vom 24.12.2026** – je Befund ein Test (Soll ``tests/payroll_cases/d3_soll.md`` §1.10). ◄◄◄

Die Lagen: Wiedereintritt nach dem Nachlauf, Wechsel der Gesellschaft, ein spät erfasster Austritt, und was das ERP nie
auszahlt.
"""

from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace

import pytest

from app.domain import payroll as pr
from app.domain import payroll_late as pl
from app.domain.errors import Conflict, Invalid
from app.models import Log, MoneyEvent, PayLine
from app.schemas.timekeeping import ContractIn
from app.services import (a4, address_book, employment, pay_rates, pay_slips, payroll, payroll_late, payroll_time,
                          payroll_view, payroll_year, staff_facts, tasks)
from app.services.bank_explain import PayFile, Pool
from tests.factories import new_firm, new_person
from tests.test_lohn_d1 import RATES
from tests.test_lohn_d2a import (EARLY, JAN, _contract, _facts, _foreign, _home, _release, _tariff, clock,  # noqa: F401
                                 office)
from tests.test_lohn_d2b import _receipt
from tests.test_lohn_d3 import FEB, MARCH, _h1_filed, _notice, at, leaving_h1  # noqa: F401
from tests.test_lohn_nachlauf import APRIL, DEC, _file, _keys, _late, _line, _run_late, _slips, _whole

MAY = date(2027, 5, 1)


def _again(db, admin, person, day):
    employment.add_contract(db, admin, person, ContractIn(
        valid_from=day, weekly_minutes=2550, workdays=[0, 1, 2, 3, 4], monthly_wage=D("6700.00"), function="Schlosser",
        service_from=day))
    db.flush()


def _one(db, admin, company, person, month):
    """Die gewöhnliche Abrechnung (oder Schlussabrechnung) der Person freigeben."""
    pm = next(p for p in payroll.preview(db, admin, company.object_id, month)
              if p.person.id == person.id and not p.closed and not p.late)
    [row] = payroll.release(db, admin, company.object_id, month, {person.object_id: pm.checksum})
    db.flush()
    return row


def _paid(slip, kind="bonus"):
    return [ln["amount"] for part in ("earnings", "after_net") for ln in slip[part] if ln["kind"] == kind]


# ── 1 und 2 · Eine Zeile von Hand wird genau einmal abgerechnet ────────────────────
def test_a_line_paid_in_the_late_run_is_never_paid_again_in_the_same_month(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    clock["t"] = at(2027, 4, 5)
    bonus = _line(db, admin, anna, APRIL)
    late = _run_late(db, admin, company, anna, APRIL)
    assert late.slip["lines"] == [bonus.id] and _paid(late.slip) == ["500.00"]
    _file(db, admin, company, APRIL)
    _again(db, admin, anna, date(2027, 4, 12))
    clock["t"] = at(2027, 4, 20)
    extra = _line(db, admin, anna, APRIL, "70.00")           # der Nachlauf schliesst den April nicht
    row = _one(db, admin, company, anna, APRIL)
    assert row.kind == "regular" and _paid(row.slip) == ["70.00"] and row.slip["lines"] == [extra.id]
    with pytest.raises(Conflict):                            # bezahlt und nicht mehr auszugleichen
        payroll.void_line(db, admin, anna, bonus.id, "falsch")
    payroll.void_line(db, admin, anna, extra.id, "falsch")


def test_a_released_month_does_not_take_the_line_of_a_filed_late_run(db, leaving_h1, clock):  # noqa: F811
    """Freigegeben ohne die Zeile, bleibt sie ohne die Zeile: die Zahlungsdatei rechnet dasselbe noch einmal."""
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    clock["t"] = at(2027, 5, 3)
    _line(db, admin, anna, MAY)
    _run_late(db, admin, company, anna, MAY)
    _file(db, admin, company, MAY)
    clock["t"] = at(2027, 5, 10)
    _again(db, admin, anna, MAY)
    row = _one(db, admin, company, anna, MAY)
    assert row.slip["lines"] == []
    now = payroll.compute(db, anna, company.object_id, MAY)
    assert now.checksum == row.checksum and _paid(now.slip) == []
    _file(db, admin, company, MAY)


def test_a_contract_recorded_later_does_not_pay_the_line_again(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    clock["t"] = at(2027, 5, 3)
    _line(db, admin, anna, MAY)
    late = _run_late(db, admin, company, anna, MAY)
    clock["t"] = at(2027, 5, 10)
    _again(db, admin, anna, MAY)                             # der Nachlauf steht noch in keiner Datei
    row = _one(db, admin, company, anna, MAY)
    assert _paid(late.slip) == ["500.00"] and _paid(row.slip) == []
    todo = payroll.pending(db, company, MAY)
    assert [s.id for s in todo.slips] == [late.id]           # bezahlt wird er, wie er freigegeben ist
    [line] = pay_slips.hand_lines(db, anna.object_id, MAY)
    with pytest.raises(Conflict, match="wieder angestellt"):
        payroll.void_line(db, admin, anna, line.id, "falsch")


def test_a_line_between_exit_and_return_goes_into_the_first_slip_after_it(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    clock["t"] = at(2027, 4, 5)
    bonus = _line(db, admin, anna, APRIL)
    _again(db, admin, anna, MAY)
    clock["t"] = at(2027, 5, 10)
    row = _one(db, admin, company, anna, MAY)
    assert _paid(row.slip) == ["500.00"] and row.slip["lines"] == [bonus.id]
    _file(db, admin, company, MAY)
    june = payroll.compute(db, anna, company.object_id, date(2027, 6, 1))
    assert _paid(june.slip) == []                            # nur in der ersten
    with pytest.raises(Conflict):
        payroll.void_line(db, admin, anna, bonus.id, "falsch")


def test_an_older_slip_without_the_list_holds_the_lines_of_its_month(db, office, clock):  # noqa: F811
    company, admin, anna = office
    first = _line(db, admin, anna, JAN)
    [row] = _release(db, admin, company, JAN)
    old = SimpleNamespace(**{k: getattr(row, k) for k in ("id", "person_object_id", "kind", "month", "created_at")},
                          slip={k: v for k, v in row.slip.items() if k != "lines"})
    other = _line(db, admin, anna, FEB)
    assert row.slip["lines"] == [first.id]
    assert pay_slips.used_lines(db, old) == {first.id} and other.id not in pay_slips.used_lines(db, old)


# ── 3 · «Von Hand geregelt» ────────────────────────────────────────────────────────
def _qst_case(db, office, clock):  # noqa: F811
    """Eine Person mit Quellensteuer, bezahlt und ausgetreten – danach kommt etwas dazu."""
    company, admin, _ = office
    clock["t"] = EARLY
    ivo = _foreign(db, admin, company)
    _contract(db, admin, ivo, company, wage="7050.00")
    _tariff(db, admin, company)
    _notice(db, admin, ivo, JAN, by="fixed_end", requested_exit="2027-01-29")
    clock["t"] = at(2027, 1, 29)
    _one(db, admin, company, ivo, JAN)
    _file(db, admin, company, JAN)
    clock["t"] = at(2027, 2, 4)
    return company, admin, ivo


def test_settled_by_hand_means_exactly_this_difference(db, office, clock):  # noqa: F811
    company, admin, ivo = _qst_case(db, office, clock)
    c, key = company.object_id, f"pay-late:{ivo.object_id}:2027-01"
    _line(db, admin, ivo, FEB)
    row = next(p for p in payroll_view.run(db, admin, c, FEB)["people"] if p["object_id"] == ivo.object_id)
    assert row["halts"] and row["settle"] and key in _keys(db)
    assert payroll_year.certificate(db, ivo, c, 2027).problem
    with pytest.raises(Invalid):
        payroll_late.settle(db, admin, c, FEB, ivo, row["settle"], " ")
    with pytest.raises(Conflict):
        payroll_late.settle(db, admin, c, FEB, ivo, "0" * 64, "geklärt")
    payroll_late.settle(db, admin, c, FEB, ivo, row["settle"], "mit dem Steueramt geklärt")
    db.flush()
    assert key not in _keys(db) and payroll_late.rows(db, c, FEB) == []
    assert payroll_year.certificate(db, ivo, c, 2027).problem is None
    e = db.query(Log).filter(Log.event == "pay.late_settled").one()
    assert set(e.payload) == {"month", "exit", "company", "reason", "digest"} and e.object_id == ivo.object_id
    _line(db, admin, ivo, FEB, "60.00")                           # ein neuer Unterschied: wieder offen
    assert key in _keys(db) and payroll_year.certificate(db, ivo, c, 2027).problem


def test_what_the_erp_can_pay_is_not_settled_by_hand(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    clock["t"] = at(2027, 4, 5)
    _line(db, admin, anna, APRIL)
    pm = _late(db, admin, company, APRIL)
    assert pm.settle is None
    with pytest.raises(Conflict, match="im ERP erledigen"):
        payroll_late.settle(db, admin, company.object_id, APRIL, anna, pl.digest(pm.slip), "egal")


def test_a_death_recorded_after_the_file_can_be_settled(db, office, clock):  # noqa: F811
    company, admin, anna = office
    for month, day in ((JAN, 20), (FEB, 9), (MARCH, 9)):
        clock["t"] = at(2027, month.month, day)
        _one(db, admin, company, anna, month)
        _file(db, admin, company, month)
    clock["t"] = at(2027, 3, 20)
    _notice(db, admin, anna, date(2027, 3, 18), by="death", requested_exit="2027-03-15")
    [pm] = payroll_late.rows(db, company.object_id, MARCH)
    assert pm.halts and pm.settle
    payroll_late.settle(db, admin, company.object_id, MARCH, anna, pm.settle, "mit den Hinterbliebenen geregelt")
    db.flush()
    assert not [k for k in _keys(db) if k.startswith("pay-late")]


def test_released_expenses_are_still_paid_when_a_wage_difference_follows(db, office, clock):  # noqa: F811
    company, admin, ivo = _qst_case(db, office, clock)
    db.add(PayLine(person_object_id=ivo.object_id, month=FEB, art="expenses", amount=D("80.00"), reason="Reise",
                   created_by=admin.id))
    db.flush()
    row = _run_late(db, admin, company, ivo, FEB)
    _line(db, admin, ivo, FEB)
    done, rest = [p for p in payroll_late.rows(db, company.object_id, FEB)]
    assert done.closed and done.released.id == row.id and rest.settle and _paid(rest.slip, "expenses") == []
    assert [s.id for s in payroll.pending(db, company, FEB).slips] == [row.id]


def test_a_pension_correction_does_not_touch_the_withholding_tax(db, office, clock):  # noqa: F811
    company, admin, ivo = _qst_case(db, office, clock)
    staff_facts.write(db, admin, ivo, kind="bvg", value={"employee": "300.00", "employer": "300.00", "provisional": False},
                      valid_from=JAN)
    db.flush()
    pm = _late(db, admin, company, FEB)
    assert {k for _, k in pl.amounts(pm.slip)} == {"ded_bvg", "bvg"}
    assert pm.settle is None and "Rückforderung" in " ".join(pm.halts)       # mit der Zeile «Vorschuss» lösbar


# ── 4 und 8 · Wechsel der Gesellschaft ─────────────────────────────────────────────
@pytest.fixture
def other_firm(db, office, make_firm):  # noqa: F811
    company, admin, _ = office
    b = make_firm(own=True, iban=company.iban, street="Weg", street_nr="1", zip_code="9000", city="St. Gallen", country="CH")
    pay_rates.add(db, admin, b.object_id, JAN, pr.Rates.model_validate(RATES))
    db.flush()
    return b


def test_a_released_slip_stays_with_its_company_and_is_paid(db, office, clock, other_firm):  # noqa: F811
    company, admin, anna = office
    [row] = _release(db, admin, company, JAN)
    clock["t"] = at(2027, 1, 25)
    anna.company_object_id = other_firm.object_id
    db.flush()
    [shown] = payroll_view.run(db, admin, company.object_id, JAN)["people"]
    assert shown["object_id"] == anna.object_id and shown["halts"] == [] and not shown["changed"]
    assert [s.id for s in payroll.pending(db, company, JAN).slips] == [row.id]
    xml, _ = _file(db, admin, company, JAN)
    assert row.slip["payout"] in xml
    clock["t"] = at(2027, 2, 20)
    feb = _one(db, admin, other_firm, anna, FEB)
    assert feb.company_object_id == other_firm.object_id
    assert payroll_view.run(db, admin, company.object_id, FEB)["people"] == []


def test_the_late_run_belongs_to_the_company_of_the_exit(db, leaving_h1, clock, other_firm):  # noqa: F811
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    clock["t"] = at(2027, 4, 5)
    anna.company_object_id = other_firm.object_id
    db.flush()
    keys = _keys(db)
    assert not [k for k in keys if k.startswith(("pay-final", "pay-late"))]
    _line(db, admin, anna, APRIL)
    assert f"pay-late:{anna.object_id}:2027-03" in _keys(db)
    assert payroll_late.rows(db, other_firm.object_id, APRIL) == []
    row = _run_late(db, admin, company, anna, APRIL)
    assert _paid(row.slip) == ["500.00"] and row.company_object_id == company.object_id
    _whole(db, company, anna, MARCH)


# ── 5 · Austritt spät erfasst, spätere Monate freigegeben ──────────────────────────
def _late_notice(db, office, clock, filed, released, day, today):  # noqa: F811
    company, admin, anna = office
    for month in (*filed, *released):
        clock["t"] = at(2027, month.month, 20)
        _release(db, admin, company, month)
        if month in filed:
            _file(db, admin, company, month)
    clock["t"] = at(2027, *today)
    _notice(db, admin, anna, day, by="company", immediate=True, bans_checked=True)
    return company, admin, anna


def test_months_after_the_exit_without_a_file_are_never_paid(db, office, clock):  # noqa: F811
    company, admin, anna = _late_notice(db, office, clock, (JAN, FEB, MARCH), (APRIL, MAY), date(2027, 3, 31), (5, 24))
    c = company.object_id
    assert [(s.month, s.kind) for s in _slips(db, anna)] == [(JAN, "regular"), (FEB, "regular"), (MARCH, "regular")]
    for month in (APRIL, MAY):
        with pytest.raises(Invalid):
            payroll.pending(db, company, month)
    assert not [k for k in _keys(db) if k.startswith("pay-file")]
    pm = _late(db, admin, company, MAY)
    final = payroll.compute(db, anna, c, MARCH).slip
    paid = next(s for s in _slips(db, anna) if s.month == MARCH).slip
    assert D(pm.slip["payout"]) == D(final["payout"]) - D(paid["payout"]) > 0
    _run_late(db, admin, company, anna, MAY)
    _file(db, admin, company, MAY)
    _whole(db, company, anna, MARCH)
    cert = payroll_year.certificate(db, anna, c, 2027)
    assert cert.problem is None and cert.data["to"] == "2027-03-31"


def test_a_month_paid_by_mistake_after_the_exit_is_no_return(db, office, clock):  # noqa: F811
    """Austritt 5.3. am 22.4. erfasst, März und April bezahlt: der Lohn endet am 5.3., die Kinderzulage im März."""
    for key, name in (("k1", "Lea"), ("k2", "Tim")):
        staff_facts.write(db, office[1], office[2], kind="child", key=key, value={
            "first_name": name, "last_name": "Keller", "born": "2020-05-01", "country": "CH", "relation": "own"},
                          valid_from=date(2020, 5, 1))
        staff_facts.write(db, office[1], office[2], kind="allowance", key=key, value={"kind": "child"}, valid_from=JAN)
    db.flush()
    company, admin, anna = _late_notice(db, office, clock, (JAN, FEB, MARCH, APRIL), (), date(2027, 3, 5), (4, 22))
    pm = _late(db, admin, company, APRIL)
    owed = str(-D(pm.slip["payout"]))
    _line(db, admin, anna, APRIL, owed, "advance")
    _run_late(db, admin, company, anna, APRIL)
    assert payroll_year.certificate(db, anna, company.object_id, 2027).data["to"] == "2027-03-05"
    data = payroll_year.year_list(db, company.object_id, 2027, "ahv").data
    [row] = data["rows"]
    assert row["to"] == "2027-03-05"
    lea, tim = data["allowances"]
    assert (lea["months"], tim["months"]) == (3, 3) and lea["amount"] == tim["amount"]


# ── 6 und 7 · Konto und Anschrift am Tag der Zahlung ───────────────────────────────
def test_the_account_of_the_payment_day_counts(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    clock["t"] = at(2028, 1, 12)
    _line(db, admin, anna, DEC)
    staff_facts.write(db, admin, anna, kind="iban", value={"iban": "CH5604835012345678009"}, valid_from=date(2028, 1, 10))
    db.flush()
    _run_late(db, admin, company, anna, DEC)
    [p] = payroll.pending(db, company, DEC).payments
    assert p.creditor.iban == "CH5604835012345678009"


def test_one_bad_address_does_not_stop_the_others_and_is_named(db, office, clock):  # noqa: F811
    company, admin, anna = office
    clock["t"] = EARLY
    ben = new_person(db, "employee", company=company.object_id, date_of_birth=date(1985, 3, 1))
    _facts(db, admin, ben)
    _home(db, ben)
    _contract(db, admin, ben, company)
    clock["t"] = at(2027, 1, 20)
    _release(db, admin, company, JAN)
    home = address_book.default(db, ben.id, "delivery", address_book.PRIVATE)
    address_book.change(db, ben, home.id, {"street1": "S" * 75})
    db.flush()
    todo = payroll.pending(db, company, JAN)
    assert [s.person_object_id for s in todo.slips] == [anna.object_id]
    [why] = payroll_view.run(db, admin, company.object_id, JAN)["left_out"]
    assert ben.display_name in why
    _file(db, admin, company, JAN)
    with pytest.raises(Conflict, match=ben.display_name):    # allein übrig: der Grund steht da
        payroll.pending(db, company, JAN)


# ── 9 und 10 · Pensionskasse nach dem Wiedereintritt, der Monat des Nachlaufs ──────
def test_a_pension_fact_from_before_the_exit_does_not_count_after_the_return(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    clock["t"] = at(2027, 3, 9)
    fact = {"employee": "300.00", "employer": "300.00", "provisional": False}
    staff_facts.write(db, admin, anna, kind="bvg", value=fact, valid_from=JAN)
    db.flush()
    _h1_filed(db, admin, company, anna, clock)
    june, key = date(2027, 6, 1), f"pay-pk-in:{anna.object_id}"
    _again(db, admin, anna, june)
    clock["t"] = at(2027, 6, 10)

    def pk():
        return _paid({"earnings": payroll.compute(db, anna, company.object_id, june).slip["deductions"], "after_net": []},
                     "ded_bvg")
    assert pk() == [] and key in _keys(db)
    staff_facts.write(db, admin, anna, kind="bvg", value=fact, valid_from=june)
    db.flush()
    assert pk() == ["300.00"] and key not in _keys(db)


def test_the_task_names_the_run_it_stands_in(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    clock["t"] = at(2027, 5, 5)
    _line(db, admin, anna, MAY)
    [task] = [t for t in tasks.collect(db) if t.key.startswith("pay-late")]
    assert task.name == "Mai 2027"


# ── 11 bis 13 ──────────────────────────────────────────────────────────────────────
def test_a_bank_line_takes_the_file_already_executed():
    pool = Pool.__new__(Pool)
    pool.open = {1: 1}
    pool.__dict__["pay_files"] = [PayFile(10, date(2027, 1, 22), "Januar", (D("5000"),)),
                                  PayFile(11, date(2027, 2, 24), "Februar", (D("5000"),))]

    def word(day):
        line = SimpleNamespace(id=1, booked_on=day, account_id=1, amount=D("-5000"), entry="e")
        return pool.payroll_of(line, [line])[0].word
    assert [word(date(2027, 2, d)) for d in (18, 24)] == ["Januar", "Februar"]
    pool.__dict__["pay_files"].pop(0)
    assert word(date(2027, 2, 18)) == "Februar"              # nur eine von später: sie


def test_a_long_word_breaks_inside_its_column():
    assert "table.fit td.t{overflow-wrap:anywhere}" in a4._STYLE


def test_an_older_slip_tells_its_thirteenth_from_its_lines(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    final = next(s for s in _slips(db, anna) if s.kind == "final").slip
    old = {**final, "sums": {k: v for k, v in final["sums"].items() if k != "thirteenth"}}
    assert D(pr.sums_of(old)["thirteenth"]) == D(final["sums"]["thirteenth"]) > 0


def test_a_receipt_after_the_exit_belongs_to_the_company_of_the_exit(db, leaving_h1, clock, other_firm):  # noqa: F811
    """Bug-Form: bestätigt nach Austritt und Wechsel, stand die Quittung im Journal der neuen Gesellschaft."""
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    doc = _receipt(db, anna, anna)
    clock["t"] = at(2027, 4, 5)
    anna.company_object_id = other_firm.object_id
    db.flush()
    payroll_time.confirm_expense(db, admin, anna, doc.object_id, payroll_time.ExpenseIn(
        D("40.00"), "travel", date(2027, 3, 9)))
    db.flush()
    where = {e.company_object_id for e in db.query(MoneyEvent).filter(MoneyEvent.document_id == doc.id)}
    assert where == {company.object_id}


def test_another_company_costs_few_queries(db, office, clock):  # noqa: F811
    """Die Aufgaben fragen zwölf Monate zurück – je Gesellschaft, nicht je Monat. Bug-Form (CI, 24.12.2026): rund 120
    Abfragen je weitere Gesellschaft mit Lohn-Sätzen."""
    from sqlalchemy import event
    company, admin, anna = office
    clock["t"] = at(2027, 12, 10)

    def queries():
        n = [0]

        def count(*_a, **_k):
            n[0] += 1
        event.listen(db.get_bind(), "before_cursor_execute", count)
        try:
            tasks.collect(db)
        finally:
            event.remove(db.get_bind(), "before_cursor_execute", count)
        return n[0]
    before = queries()
    for _ in range(3):
        firm = new_firm(db, own=True)
        pay_rates.add(db, admin, firm.object_id, JAN, pr.Rates.model_validate(RATES))
    db.flush()
    assert (queries() - before) / 3 < 45
