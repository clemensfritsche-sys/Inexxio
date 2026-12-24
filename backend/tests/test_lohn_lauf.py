"""►►► **Der Lohnlauf im Alltag** – was vergessen ging, wer wartet, was nie bezahlt würde. ◄◄◄

Soll: Bauplan Lohn, Teil B (L1, L3–L8, H6, P2, B1, T5, Z1) – jede Regel mit ihrer Bug-Form.
"""

from datetime import date, datetime
from decimal import Decimal as D

import pytest

from app.core.clock import ZONE
from app.domain import payroll as pr
from app.domain.errors import Conflict, Forbidden, Invalid, NotFound
from app.models import Document
from app.schemas.timekeeping import ContractIn
from app.services import documents, employment, pay_rates, payroll, payroll_qst, payroll_view, staff_facts, tasks
from tests.factories import new_firm, new_person
from tests.test_lohn_d1 import RATES
from tests.test_lohn_d2a import (EARLY, JAN, LATE, WAGE_IBAN, _contract, _facts, _home, _release,  # noqa: F401
                                 _shown, clock, office)

FEB, MARCH = date(2027, 2, 1), date(2027, 3, 1)


def at(y, m, d):
    return datetime(y, m, d, 9, 0, tzinfo=ZONE)


def _keys(db):
    return {t.key for t in tasks.collect(db)}


def _ben(db, admin, company, clock, start=None):  # noqa: F811
    now, clock["t"] = clock["t"], EARLY
    ben = new_person(db, "employee", company=company.object_id, date_of_birth=date(1985, 3, 1))
    _facts(db, admin, ben, iban="CH56 0483 5012 3456 7800 9")
    _home(db, ben)
    if start is None:
        _contract(db, admin, ben, company, wage="5000.00")
    else:
        employment.add_contract(db, admin, ben, ContractIn(
            valid_from=start, weekly_minutes=2550, workdays=[0, 1, 2, 3, 4], monthly_wage=D("5000.00"),
            function="Monteur", service_from=start))
    db.flush()
    clock["t"] = now
    return ben


# ── Wer wartet, wartet allein (L1, H6) ──────────────────────────────────────────────
def test_one_person_out_of_order_never_blocks_the_others(db, office, clock):  # noqa: F811
    """Bug-Form: ein vergessener Januar der einen Person wies den ganzen Februar ab."""
    company, admin, anna = office
    ben = _ben(db, admin, company, clock)
    shown = _shown(db, admin, company)
    payroll.release(db, admin, company.object_id, JAN, {ben.object_id: shown[ben.object_id]})
    db.flush()
    clock["t"] = at(2027, 2, 10)
    look = {p["object_id"]: p for p in payroll_view.run(db, admin, company.object_id, FEB)["people"]}
    assert "Januar 2027" in look[anna.object_id]["early"] and look[ben.object_id]["early"] is None
    out = payroll.release(db, admin, company.object_id, FEB, _shown(db, admin, company, FEB))
    assert [s.person_object_id for s in out] == [ben.object_id]
    db.flush()
    with pytest.raises(Conflict) as alone:
        payroll.release(db, admin, company.object_id, FEB,
                        {anna.object_id: look[anna.object_id]["checksum"]})
    assert alone.value.code == "order"


def test_the_run_says_early_that_the_company_cannot_pay(db, office):  # noqa: F811
    company, admin, _ = office
    assert payroll_view.run(db, admin, company.object_id, JAN)["file_problem"] is None
    company.iban = None
    db.flush()
    assert "Lohnkonto" in payroll_view.run(db, admin, company.object_id, JAN)["file_problem"]
    company.iban, company.city = WAGE_IBAN, None
    db.flush()
    said = payroll_view.run(db, admin, company.object_id, JAN)["file_problem"]
    assert "Anschrift der Gesellschaft" in said and "privat" not in said
    _release(db, admin, company)
    with pytest.raises(Invalid) as no:
        payroll.make_file(db, admin, company.object_id, JAN)
    assert no.value.field == "company" and str(no.value) == said


# ── Nichts geht vergessen (L3, L8, P2) ──────────────────────────────────────────────
def test_a_forgotten_month_stays_a_task(db, office, clock):  # noqa: F811
    """Bug-Form: nur der laufende Monat und der davor wurden angesehen – der Januar verschwand im März."""
    company, admin, anna = office
    c = company.object_id
    clock["t"] = at(2027, 6, 14)
    keys = _keys(db)
    assert {f"pay-run:{c}:2027-{m:02d}" for m in (1, 2, 3, 4, 5, 6)} <= keys
    assert f"pay-akonto:{c}:2027-01" in keys and f"pay-akonto:{c}:2027-05" in keys
    _release(db, admin, company)
    keys = _keys(db)
    assert f"pay-run:{c}:2027-01" not in keys and f"pay-file:{c}:2027-01" in keys
    payroll.make_file(db, admin, c, JAN)
    db.flush()
    keys = _keys(db)
    assert f"pay-file:{c}:2027-01" not in keys and f"pay-paid:{c}:2027-01" in keys


def test_no_task_before_the_takeover(db, office, clock):  # noqa: F811
    company, _, _ = office
    clock["t"] = at(2027, 1, 20)
    assert not [k for k in _keys(db) if k.endswith("2026-12") and k.startswith("pay-")]


def test_a_company_with_a_wage_but_no_rates_has_a_task(db, office, clock):  # noqa: F811
    """Bug-Form: ohne Sätze galt die Gesellschaft als eine, die keinen Lohn zahlt – es blieb still."""
    _, admin, _ = office
    other = new_firm(db, own=True)
    assert f"pay-rates:{other.object_id}:2027" not in _keys(db)
    _ben(db, admin, other, clock)
    assert f"pay-rates:{other.object_id}:2027" in _keys(db)
    pay_rates.add(db, admin, other.object_id, JAN, pr.Rates.model_validate(RATES))
    db.flush()
    assert f"pay-rates:{other.object_id}:2027" not in _keys(db)


def test_the_pension_fund_is_one_task_until_an_amount_stands(db, office, clock):  # noqa: F811
    company, admin, anna = office
    key = f"pay-pk-in:{anna.object_id}"
    assert key in _keys(db)
    staff_facts.write(db, admin, anna, kind="bvg", value={"employee": "0", "employer": "0", "provisional": False},
                      valid_from=JAN)
    db.flush()
    assert key not in _keys(db)                                    # auch 0 ist eine Angabe
    clock["t"] = EARLY
    low = new_person(db, "employee", company=company.object_id, date_of_birth=date(1985, 3, 1))
    _facts(db, admin, low)
    _home(db, low)
    _contract(db, admin, low, company, wage="1500.00")             # 19'500 im Jahr, unter der Schwelle
    young = new_person(db, "employee", company=company.object_id, date_of_birth=date(2010, 3, 1))
    _contract(db, admin, young, company)
    db.flush()
    keys = _keys(db)
    assert f"pay-pk-in:{low.object_id}" not in keys and f"pay-pk-in:{young.object_id}" not in keys


# ── Die Datei: Ausführung, Nummer, Link (Z1, B1, T6) ───────────────────────────────
def test_a_late_file_is_never_executed_in_the_past(db, office, clock):  # noqa: F811
    """Bug-Form: der Tag vor dem Zahltag – am 31.1. (Sonntag) längst vorbei, die Bank wies ihn ab."""
    company, admin, _ = office
    _release(db, admin, company)
    assert payroll.pending(db, company, JAN).execution == date(2027, 1, 22)
    clock["t"] = at(2027, 1, 31)
    assert payroll.pending(db, company, JAN).execution == date(2027, 2, 1)
    doc, msg_id = payroll.make_file(db, admin, company.object_id, JAN)
    db.flush()
    assert b"<Dt>2027-02-01</Dt>" in documents.raw_of(db, doc)
    [f] = payroll_view.run(db, admin, company.object_id, JAN)["files"]
    assert f["execution"] == date(2027, 2, 1) and f["url"] and f["msg_id"] == msg_id


def test_an_older_file_says_its_execution_day(db, office, clock):  # noqa: F811
    """Eine Datei von früher nennt den Tag nicht – Bug-Form: der Tag des Eintrags in der Datenbank, vor der Datei."""
    from types import SimpleNamespace
    company, admin, _ = office
    [row] = _release(db, admin, company)

    def day(created, slips=(row.id,)):
        return payroll.execution_of(db, company.object_id, SimpleNamespace(
            at=at(2026, 12, 24), payload={"month": "2027-01", "created": created, "slips": list(slips)}))
    assert day("2027-01-20T09:00:00+01:00") == date(2027, 1, 22)
    assert day("2027-01-31T23:30:00+01:00") == date(2027, 1, 31)       # nie vor der Datei


def test_paid_names_its_file(db, office, clock):  # noqa: F811
    """Bug-Form: «bezahlt» nahm immer die älteste – gemeint war die zweite."""
    company, admin, anna = office
    ben = _ben(db, admin, company, clock)
    shown = _shown(db, admin, company)
    names = []
    for p in (anna, ben):
        payroll.release(db, admin, company.object_id, JAN, {p.object_id: shown[p.object_id]})
        db.flush()
        names.append(payroll.make_file(db, admin, company.object_id, JAN)[1])
        db.flush()
    clock["t"] = at(2027, 1, 25)
    with pytest.raises(NotFound):
        payroll.paid(db, admin, company.object_id, JAN, date(2027, 1, 22), "LOHN-anders")
    with pytest.raises(Invalid) as early:
        payroll.paid(db, admin, company.object_id, JAN, date(2027, 1, 21), names[1])
    assert early.value.field == "day"
    assert payroll.paid(db, admin, company.object_id, JAN, date(2027, 1, 22), names[1]) == names[1]
    db.flush()
    with pytest.raises(Conflict):
        payroll.paid(db, admin, company.object_id, JAN, date(2027, 1, 22), names[1])
    assert f"pay-paid:{company.object_id}:2027-01" in _keys(db)     # die erste ist noch offen
    assert payroll.paid(db, admin, company.object_id, JAN, date(2027, 1, 22)) == names[0]


# ── Zeilen, die nie bezahlt würden (L4), eingefrorene Monate (L6) ──────────────────
def test_a_line_in_a_month_without_a_wage_is_rejected(db, office, clock):  # noqa: F811
    company, admin, _ = office
    ben = _ben(db, admin, company, clock, start=FEB)
    with pytest.raises(Invalid) as no:
        payroll.add_line(db, admin, ben, JAN, "bonus", D("100.00"), "Bonus")
    assert no.value.field == "month" and "nie ausbezahlt" in str(no.value)
    assert payroll.add_line(db, admin, ben, FEB, "bonus", D("100.00"), "Bonus").id


def test_an_unpaid_month_behind_a_released_one_is_still_paid(db, office, clock):  # noqa: F811
    """Bug-Form (L6): der Januar rechnete anders, liess sich aber nicht neu freigeben – und die Datei
    verlangte genau das. Bezahlt wird er, wie er freigegeben ist; der Unterschied steht als Hinweis da."""
    company, admin, anna = office
    [row] = _release(db, admin, company)
    clock["t"] = at(2027, 2, 10)
    _release(db, admin, company, FEB)
    staff_facts.write(db, admin, anna, kind="company_car", value={"price": "43000.00"}, valid_from=JAN)
    db.flush()
    [look] = payroll_view.run(db, admin, company.object_id, JAN)["people"]
    assert look["drift"] and look["changed"] is False and look["checksum"] == row.checksum
    assert [p.amount for p in payroll.pending(db, company, JAN).payments] == [D(row.slip["payout"])]
    with pytest.raises(Conflict) as stale:                         # Gegenprobe: der Februar ist noch offen
        payroll.pending(db, company, FEB)
    assert stale.value.code == "stale"


def test_a_month_belongs_to_one_company(db, office, clock):  # noqa: F811
    """Bug-Form (L7): nach dem Wechsel der Gesellschaft rechnete die neue den Januar noch einmal ab."""
    company, admin, anna = office
    _release(db, admin, company)
    other = new_firm(db, own=True, iban=WAGE_IBAN, street="Weg", street_nr="2", zip_code="9000",
                     city="St. Gallen", country="CH")
    pay_rates.add(db, admin, other.object_id, JAN, pr.Rates.model_validate(RATES))
    anna.company_object_id = other.object_id
    db.flush()
    [pm] = payroll.preview(db, admin, other.object_id, JAN)
    assert pm.checksum is None and "schon bei" in pm.halts[0]
    assert f"pay-run:{other.object_id}:2027-01" not in _keys(db)
    clock["t"] = at(2027, 2, 10)
    [pm] = payroll.preview(db, admin, other.object_id, FEB)        # Gegenprobe: der nächste Monat geht
    assert pm.halts == [] and pm.gap is None


# ── AHV-Akonto (T5) ─────────────────────────────────────────────────────────────────
def test_a_wrong_akonto_is_corrected_not_edited(db, office, clock):  # noqa: F811
    company, admin, _ = office
    c = company.object_id
    clock["t"] = at(2027, 2, 9)
    with pytest.raises(Conflict):
        payroll_qst.akonto(db, admin, c, "2027-01", D("1500.00"), correction=True)      # noch nichts da
    payroll_qst.akonto(db, admin, c, "2027-01", D("1500.00"))
    db.flush()
    with pytest.raises(Conflict):
        payroll_qst.akonto(db, admin, c, "2027-01", D("1800.00"))
    payroll_qst.akonto(db, admin, c, "2027-01", D("1800.00"), correction=True)
    db.flush()
    assert payroll_qst.akonto_amounts(db, c, 2027) == {"2027-01": D("1800.00")}
    assert payroll_view.run(db, admin, c, JAN)["akonto"]["amount"] == "1800.00"


@pytest.mark.parametrize("label", ["2027-06", "2026-12", "2027-Q1"])
def test_an_akonto_only_for_a_real_period(db, office, clock, label):  # noqa: F811
    company, admin, _ = office
    clock["t"] = at(2027, 2, 9)
    with pytest.raises(Invalid) as no:
        payroll_qst.akonto(db, admin, company.object_id, label, D("1500.00"))
    assert no.value.field == "period"


# ── Sperren und Rechte (T1) ─────────────────────────────────────────────────────────
def test_a_filed_month_is_shut_for_release_and_void(db, office):  # noqa: F811
    company, admin, anna = office
    line = payroll.add_line(db, admin, anna, JAN, "bonus", D("100.00"), "Bonus")
    _release(db, admin, company)
    payroll.make_file(db, admin, company.object_id, JAN)
    staff_facts.write(db, admin, anna, kind="company_car", value={"price": "43000.00"}, valid_from=JAN)
    db.flush()
    now = payroll.compute(db, anna, company.object_id, JAN)
    with pytest.raises(Conflict) as filed:
        payroll.release(db, admin, company.object_id, JAN, {anna.object_id: now.checksum})
    assert filed.value.code == "filed"
    with pytest.raises(Conflict) as shut:
        payroll.void_line(db, admin, anna, line.id, "doch nicht")
    assert shut.value.code == "filed"


def test_a_line_takes_the_lock_of_the_run(db, office, monkeypatch):  # noqa: F811
    """Eine Zeile während der Freigabe ginge sonst zwischen Vorschau und Datei verloren."""
    from app.services import pay_slips
    company, admin, anna = office
    seen = []
    real = pay_slips.locks.xact
    monkeypatch.setattr(pay_slips.locks, "xact", lambda s, room, key: (seen.append((room, key)), real(s, room, key)))
    payroll.add_line(db, admin, anna, JAN, "bonus", D("100.00"), "Bonus")
    assert (pay_slips.locks.PAYROLL, company.object_id) in seen


def test_the_payment_file_is_the_admins_alone(db, office):  # noqa: F811
    company, admin, anna = office
    _release(db, admin, company)
    doc, _ = payroll.make_file(db, admin, company.object_id, JAN)
    db.flush()
    assert set(db.get(Document, doc.id).viewers) <= {admin.object_id}
    for who in (anna, new_person(db, "office")):
        for call in (lambda: payroll_view.payments(db, who, company.object_id),
                     lambda: payroll_view.run(db, who, company.object_id, JAN),
                     lambda: payroll.paid(db, who, company.object_id, JAN, date(2027, 1, 20))):
            with pytest.raises(Forbidden):
                call()
