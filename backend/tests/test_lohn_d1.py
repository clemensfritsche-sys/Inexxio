"""►►► **Lohn, Durchlauf 1 – Anstellung und Angaben** (``tests/payroll_cases/d1_soll.md``). ◄◄◄

Das Soll steht vorher; jeder Fall hier ist eine Zeile daraus. Die Regeln selbst stehen ohne
Datenbank in ``domain/staff_facts`` · ``domain/payroll`` · ``domain/iban``; gegen echtes PostgreSQL
geprüft wird, was eine Tabelle braucht: die Kette der Angaben, append-only, das Log, wer sieht,
die Anstellung, die Aufgaben.
"""

import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import text

from app.core import clock as uhr
from app.core.actor import act
from app.core.auth import get_current_user
from app.core.clock import ZONE
from app.core.database import get_db
from app.domain import iban, policy
from app.domain import payroll as pr
from app.domain import staff_facts as sf
from app.domain.errors import Conflict, Forbidden, Invalid
from app.main import app
from app.models import Log, StaffFact
from app.schemas.timekeeping import ContractIn
from app.services import ai_tools, documents, fields, history, leaving, pay_rates, staff_facts, tasks
from app.services import timekeeping as t
from tests.factories import new_firm, new_person

NOW = datetime(2026, 12, 14, 10, 7, tzinfo=ZONE)
TODAY = NOW.date()
BORN = date(1990, 6, 11)


@pytest.fixture()
def clock(monkeypatch):
    monkeypatch.setattr(uhr, "utcnow", lambda: NOW.astimezone(ZONE))


RATES = dict(
    normal_weekly_minutes=2550, admin_cost_pct="1.80", fak_pct="1.60", uvg_bu_pct="0.90",
    uvg_nbu_pct="1.25", allowance_child="215", allowance_education="280", ahv_akonto_monthly=True,
    ahv_account_number="100.123", suva_customer_number="1234-56789.0",
    qst=[{"canton": "SG", "debtor_number": "CHE123456789", "period": "quarterly",
          "deadline_days": 15}])


# ═══ A · Der Katalog – ohne Datenbank ════════════════════════════════════════════════

def _ctx(known=None, children=None, canton="TG", service_from=None):
    known = known or {}
    return sf.Context(today=TODAY, born=BORN,
                      known=lambda kind, key, day: known.get((kind, key)),
                      keys=lambda kind: (children or {}) if kind == "child" else {},
                      residence_canton=canton, service_from=service_from)


MARRIED = {("civil_status", ""): {"status": "married"}}
SINGLE = {("civil_status", ""): {"status": "single"}}
FOREIGN = {("nationality", ""): {"countries": ["DE"]}}
SWISS = {("nationality", ""): {"countries": ["CH"]}}
LEA = {"1": {"first_name": "Lea", "last_name": "Muster", "born": "2015-05-04",
             "country": "CH", "relation": "own"}}
OK = None

#: (Art, Wert, Stichtag, key, was bekannt ist, Soll: None = gültig, sonst das Feld der Abweisung)
CASES = [
    # A.1 AHV-Nummer
    ("ahv_nr", {"number": "756.9217.0769.85"}, None, "", {}, OK),
    ("ahv_nr", {"number": "7569217076985"}, None, "", {}, OK),
    ("ahv_nr", {"number": "756.1234.5678.97"}, None, "", {}, OK),
    ("ahv_nr", {"number": "756.9217.0769.84"}, None, "", {}, "value.number"),
    ("ahv_nr", {"number": "757.9217.0769.85"}, None, "", {}, "value.number"),
    ("ahv_nr", {"number": "756.9217.0769.8"}, None, "", {}, "value.number"),
    # A.2 Geschlecht
    ("sex", {"sex": "female"}, None, "", {}, OK),
    ("sex", {"sex": "male"}, None, "", {}, OK),
    ("sex", {"sex": "w"}, None, "", {}, "value.sex"),
    # A.3 Zivilstand
    ("civil_status", {"status": "married"}, date(2026, 6, 12), "", {}, OK),
    ("civil_status", {"status": "single"}, BORN, "", {}, OK),
    ("civil_status", {"status": "married"}, date(1989, 1, 1), "", {}, "valid_from"),
    ("civil_status", {"status": "separated"}, None, "", {}, "value.status"),
    ("civil_status", {"status": "verheiratet"}, None, "", {}, "value.status"),
    # A.4 Staatsangehörigkeit
    ("nationality", {"countries": ["CH"]}, None, "", {}, OK),
    ("nationality", {"countries": ["de", "CH"]}, None, "", {}, OK),
    ("nationality", {"countries": ["DE"]}, None, "", {}, OK),
    ("nationality", {"countries": []}, None, "", {}, "value.countries"),
    ("nationality", {"countries": ["XX"]}, None, "", {}, "value.countries"),
    # A.5 Ausländerausweis
    ("permit", {"kind": "B", "valid_until": "2029-06-30"}, None, "", FOREIGN, OK),
    ("permit", {"kind": "C"}, None, "", FOREIGN, OK),
    ("permit", {"kind": "B"}, None, "", FOREIGN, "value.valid_until"),
    ("permit", {"kind": "B", "valid_until": "2029-06-30"}, None, "", SWISS, "value.kind"),
    ("permit", {"kind": "G", "valid_until": "2029-06-30"}, None, "", FOREIGN, OK),
    ("permit", {"kind": "X", "valid_until": "2029-06-30"}, None, "", FOREIGN, "value.kind"),
    # A.6 Kirchensteuer
    ("church", {"member": True}, None, "", {}, OK),
    ("church", {"member": False}, None, "", {}, OK),
    ("church", {"member": "ja"}, None, "", {}, "value.member"),
    # A.7 Lohnkonto
    ("iban", {"iban": "CH93 0076 2011 6238 5295 7"}, None, "", {}, OK),
    ("iban", {"iban": "ch5604835012345678009"}, None, "", {}, OK),
    ("iban", {"iban": "LI21 0881 0000 2324 013A A"}, None, "", {}, OK),
    ("iban", {"iban": "CH93 0076 2011 6238 5295 8"}, None, "", {}, "value.iban"),
    ("iban", {"iban": "CH44 3199 9123 0008 8901 2"}, None, "", {}, "value.iban"),
    ("iban", {"iban": "DE89 3704 0044 0532 0130 00"}, None, "", {}, "value.iban"),
    ("iban", {"iban": "CH93 0076 2011 6238 5295"}, None, "", {}, "value.iban"),
    # A.8 Kind
    ("child", {"first_name": "Lea", "last_name": "Muster", "born": "2015-05-04", "country": "CH",
               "relation": "own"}, None, "1", {}, OK),
    ("child", {"first_name": "Lea", "last_name": "Muster", "born": "2015-05-04", "country": "CH",
               "relation": "own", "ahv_nr": "756.1234.5678.97"}, None, "1", {}, OK),
    ("child", {"first_name": "Lea", "last_name": "Muster", "born": "2026-12-15", "country": "CH",
               "relation": "own"}, date(2026, 12, 14), "1", {}, "value.born"),
    ("child", {"first_name": "Lea", "last_name": "Muster", "born": "2015-05-04", "country": "CH",
               "relation": "own", "ahv_nr": "756.1234.5678.98"}, None, "1", {}, "value.ahv_nr"),
    ("child", {"first_name": "Lea", "last_name": "Muster", "born": "2015-05-04",
               "relation": "own"}, None, "1", {}, "value.country"),
    # A.9 Ehegatte
    ("spouse", {"swiss_or_c": False, "employed": True, "work_country": "CH", "work_canton": "SG"},
     None, "", MARRIED, OK),
    ("spouse", {"swiss_or_c": False, "employed": False}, None, "", MARRIED, OK),
    ("spouse", {"swiss_or_c": True, "employed": False}, None, "", MARRIED, OK),
    ("spouse", {"swiss_or_c": False, "employed": True}, None, "", MARRIED, "value.work_country"),
    ("spouse", {"swiss_or_c": False, "employed": False}, None, "", SINGLE, "value"),
    # A.10 weitere Erwerbstätigkeit
    ("other_employment", {"pensum": 0, "replacement_pensum": 0}, None, "", {}, OK),
    ("other_employment", {"pensum": 20, "replacement_pensum": 0}, None, "", {}, OK),
    ("other_employment", {"pensum": 120, "replacement_pensum": 0}, None, "", {}, "value.pensum"),
    ("other_employment", {"pensum": -5, "replacement_pensum": 0}, None, "", {}, "value.pensum"),
    # A.11 Familienzulage (Kind geb. 4.5.2015)
    ("allowance", {"kind": "child", "until": "2031-05-31"}, date(2027, 1, 1), "1", {}, OK),
    ("allowance", {"kind": "child", "until": "2031-06-30"}, date(2027, 1, 1), "1", {}, "value.until"),
    ("allowance", {"kind": "education"}, date(2027, 1, 1), "1", {}, "valid_from"),
    ("allowance", {"kind": "difference"}, date(2027, 1, 1), "1", {}, "value.amount"),
    ("allowance", {"kind": "none"}, date(2027, 6, 1), "1", {}, "value.kind"),   # «keine» = «Beenden»
    # A.12 Pensionskasse
    ("bvg", {"employee": "312.40", "employer": "368.15", "provisional": False}, None, "", {}, OK),
    ("bvg", {"employee": "0", "employer": "0", "provisional": False}, None, "", {}, OK),
    ("bvg", {"employee": "-10", "employer": "0", "provisional": False}, None, "", {}, "value.employee"),
    # A.13 Quellensteuer-Tarif
    ("qst_tariff", {"code": "A0N", "canton": "TG"}, None, "", {}, OK),
    ("qst_tariff", {"code": "L0N", "canton": "TG"}, None, "", {}, "value.code"),
    ("qst_tariff", {"code": "A10N", "canton": "TG"}, None, "", {}, "value.code"),
    ("qst_tariff", {"code": "A0N", "canton": "ZH"}, None, "", {}, OK),
    # A.14 Krankheitstage bei Steiner
    ("sick_days_taken", {"days": "12.5"}, date(2027, 1, 1), "", {}, OK),
    ("sick_days_taken", {"days": "0"}, date(2027, 1, 1), "", {}, OK),
    ("sick_days_taken", {"days": "5"}, date(2027, 2, 1), "", {}, "valid_from"),
    ("sick_days_taken", {"days": "3.333"}, date(2027, 1, 1), "", {}, "value.days"),
]


@pytest.mark.parametrize("kind,value,day,key,known,wrong", CASES)
def test_every_case_of_the_catalog(kind, value, day, key, known, wrong):
    ctx = _ctx(known, children=LEA, service_from=date(2015, 6, 1))
    if wrong is None:
        sf.clean(kind, value, valid_from=day, key=key, ctx=ctx)
        return
    with pytest.raises(Invalid) as e:
        sf.clean(kind, value, valid_from=day, key=key, ctx=ctx)
    assert e.value.field == wrong, e.value.detail


def test_values_are_stored_in_one_form():
    ctx = _ctx()
    assert sf.clean("ahv_nr", {"number": "7569217076985"}, valid_from=None, key="",
                    ctx=ctx)[0] == {"number": "756.9217.0769.85"}
    assert sf.clean("nationality", {"countries": ["de", "CH"]}, valid_from=None, key="",
                    ctx=ctx)[0] == {"countries": ["DE", "CH"]}
    assert sf.clean("iban", {"iban": "ch5604835012345678009"}, valid_from=None, key="",
                    ctx=ctx)[0]["iban"] == "CH5604835012345678009"
    assert iban.grouped("CH9300762011623852957") == "CH93 0076 2011 6238 5295 7"


def test_an_unknown_field_is_named_never_dropped():
    with pytest.raises(Invalid) as e:
        sf.clean("sex", {"sex": "female", "farbe": "blau"}, valid_from=None, key="", ctx=_ctx())
    assert e.value.code == "unknown_field" and "farbe" in e.value.detail


def test_warnings_save_but_say_so():
    _, _, w = sf.clean("bvg", {"employee": "400.00", "employer": "300.00", "provisional": False},
                       valid_from=None, key="", ctx=_ctx())
    assert w and "Art. 66 BVG" in w[0]
    _, _, w = sf.clean("qst_tariff", {"code": "A0Y", "canton": "TG"}, valid_from=None, key="",
                       ctx=_ctx({**SINGLE, ("church", ""): {"member": False}}))
    assert any("Kirche" in x for x in w)


def test_the_tariff_canton_is_compared_with_the_residence():
    """Befund B2 (Soll 2a): abgerechnet wird mit dem Wohnkanton, nicht mit dem der Gesellschaft."""
    _, _, w = sf.clean("qst_tariff", {"code": "A0N", "canton": "TG"}, valid_from=None, key="",
                       ctx=_ctx(SINGLE, canton="SG"))
    assert any(x.startswith("Der Tarif nennt TG, die Person wohnt in SG.") for x in w)
    _, _, w = sf.clean("qst_tariff", {"code": "A0N", "canton": "SG"}, valid_from=None, key="",
                       ctx=_ctx(SINGLE, canton="SG"))
    assert not any("wohnt" in x for x in w)


def test_a_qr_iban_is_fine_for_a_bill_but_never_a_wage_account():
    assert iban.problem("CH44 3199 9123 0008 8901 2") is None
    assert iban.problem("CH44 3199 9123 0008 8901 2", wage=True)
    assert iban.problem("DE89 3704 0044 0532 0130 00") is None
    assert iban.problem("DE89 3704 0044 0532 0130 00", wage=True)


@pytest.mark.parametrize("nationality,permit,civil,spouse,liable", [
    (["CH"], None, "single", None, False),
    (["DE"], {"kind": "C"}, "single", None, False),
    (["DE"], {"kind": "B"}, "single", None, True),
    (["DE"], {"kind": "B"}, "married", {"swiss_or_c": True}, False),
    (["DE"], {"kind": "B"}, "married", {"swiss_or_c": False}, True),
])
def test_who_pays_withholding_tax(nationality, permit, civil, spouse, liable):
    assert pr.qst_liable(nationality={"countries": nationality}, permit=permit,
                         civil_status={"status": civil}, spouse=spouse) is liable


# ═══ B · Die Sätze ═══════════════════════════════════════════════════════════════════

def test_the_rates_of_2027_are_valid_and_hold_only_company_values():
    """Die Sätze der Gesellschaft tragen nur Eigenes; die Werte des Bundes stehen im Code
    (``domain/payroll_federal``) – ein Bundeswert in den Sätzen wird abgewiesen."""
    pr.Rates.model_validate(RATES)
    for federal in ("ahv_employee_pct", "alv_ceiling_year", "bvg_entry_threshold_year", "admin_cost_tiered"):
        with pytest.raises(ValidationError):
            pr.Rates.model_validate({**RATES, federal: "1"})


def test_the_federal_values_stand_per_year_and_a_missing_year_halts():
    """Gegenprobe: 2026 und 2027 stehen da (FAK-Mindestlohn 630 → 640, BVG 22'680 → 23'040);
    ein Jahr ohne Werte ist ein Satz, nie ein geratener Wert."""
    from app.domain import payroll_federal as pf
    assert pf.of(2026).allowance_min_wage_month == Decimal("630")
    assert pf.of(2027).allowance_min_wage_month == Decimal("640")
    assert pf.of(2027).bvg_entry_threshold_year == Decimal("23040")
    assert pf.missing_problem(2027) is None
    assert pf.missing_problem(2031) == "Bundeswerte 2031 fehlen im Code (domain/payroll_federal)."
    with pytest.raises(KeyError):
        pf.of(2031)


@pytest.mark.parametrize("field,value", [
    ("normal_weekly_minutes", 2800), ("fak_pct", "8.00"),
    ("qst", [{"canton": "XX", "period": "monthly", "deadline_days": 15}]),
    ("qst", [{"canton": "SG", "period": "monthly", "deadline_days": 15},
             {"canton": "SG", "period": "quarterly", "deadline_days": 15}]),
    ("qst", [{"canton": "SG", "period": "weekly", "deadline_days": 15}]), ("unbekannt", 1),
])
def test_rates_outside_their_range_are_rejected(field, value):
    with pytest.raises(ValidationError):
        pr.Rates.model_validate({**RATES, field: value})


def test_an_approved_expense_rule_needs_its_document():
    with pytest.raises(ValidationError):
        pr.Rates.model_validate({**RATES, "expense_rules_approved_on": "2026-11-01"})
    assert pr.rates_valid_from_problem(date(2027, 1, 2))
    assert pr.rates_valid_from_problem(date(2027, 1, 1)) is None


# ═══ C · Was aus der Anstellung folgt ════════════════════════════════════════════════

@pytest.mark.parametrize("wage,thirteenth,minutes,pensum,full,hourly", [
    ("6700.00", True, 2550, "100.0", "6700.00", "39.4118"),
    ("5360.00", True, 2040, "80.0", "6700.00", "39.4118"),
    ("3100.00", False, 1275, "50.0", "6200.00", "33.6652"),
    ("2900.00", True, 1199, "47.0", "6167.65", "36.2802"),
])
def test_pensum_wage_at_100_and_hourly_rate(wage, thirteenth, minutes, pensum, full, hourly):
    """Eingegeben werden nur Wochenstunden – das Pensum ist eine Ableitung (Runde 15.12.2026)."""
    assert pr.pensum(minutes, 2550).quantize(Decimal("0.1")) == Decimal(pensum)
    assert pr.wage_100(Decimal(wage), minutes, 2550) == Decimal(full)
    assert pr.hourly_rate(Decimal(wage), minutes, thirteenth) == Decimal(hourly)


@pytest.mark.parametrize("start,day,year", [
    (date(2015, 6, 1), date(2027, 1, 1), 12), (date(2027, 3, 1), date(2028, 2, 29), 1),
    (date(2027, 3, 1), date(2028, 3, 1), 2), (date(2024, 2, 29), date(2027, 2, 28), 3),
    (date(2024, 2, 29), date(2027, 3, 1), 4),
])
def test_the_service_year(start, day, year):
    assert pr.service_year(start, day) == year


@pytest.mark.parametrize("start,months,end", [
    (date(2027, 3, 1), 1, date(2027, 3, 31)), (date(2027, 1, 15), 3, date(2027, 4, 14)),
    (date(2027, 1, 31), 1, date(2027, 2, 28)), (date(2027, 1, 1), 0, None),
])
def test_the_end_of_probation(start, months, end):
    assert pr.probation_end(start, months) == end


@pytest.mark.parametrize("start,probation,received,exit_", [
    (date(2027, 3, 1), 1, date(2027, 3, 10), date(2027, 3, 17)),
    (date(2027, 3, 1), 3, date(2027, 5, 20), date(2027, 5, 27)),      # Probezeit: fest 7 Tage
    (date(2027, 3, 1), 1, date(2027, 6, 15), date(2027, 7, 31)),
    (date(2015, 6, 1), 0, date(2027, 1, 20), date(2027, 4, 30)),
    (date(2025, 6, 1), 0, date(2026, 5, 31), date(2026, 6, 30)),
])
def test_the_earliest_exit(start, probation, received, exit_):
    """Fristen nach Gesetz – keine Abrede (OR 335b Abs. 1, 335c Abs. 1)."""
    assert pr.earliest_exit(start=start, probation_months=probation, received=received) == exit_


@pytest.mark.parametrize("months,written,shown,why", [
    (3, True, 3, False), (3, False, 1, True), (0, False, 1, True), (1, False, 1, False),
    (0, True, 0, False),
])
def test_a_longer_probation_needs_the_written_contract(months, written, shown, why):
    """OR 335b Abs. 2: ohne unterschriebenen Vertrag gilt 1 Monat – mit Satz."""
    got, sentence = pr.probation_in_force(months, written)
    assert got == shown and (sentence is not None) == why


# ═══ D · Wohnkanton ══════════════════════════════════════════════════════════════════

class _Addr:
    def __init__(self, country, region):
        self.country, self.region = country, region


@pytest.mark.parametrize("address,canton", [
    (_Addr("CH", "TG"), "TG"), (_Addr("CH", "tg"), "TG"), (_Addr("CH", ""), None),
    (_Addr("DE", "Bayern"), None), (None, None),
])
def test_the_canton_comes_from_the_private_address(address, canton):
    found, why = pr.canton_of(address)
    assert found == canton and (why is None) == (canton is not None)


# ═══ Gegen die Datenbank ═════════════════════════════════════════════════════════════

@pytest.fixture()
def office(db, clock):
    """Eine eigene Gesellschaft mit Sätzen, ihr Admin und eine Mitarbeiterin."""
    company = new_firm(db, own=True)
    admin = new_person(db, "admin", company=company.object_id, date_of_birth=date(1970, 1, 1))
    anna = new_person(db, "employee", company=company.object_id, date_of_birth=BORN)
    act(db, "person", admin.object_id, "test")
    pay_rates.add(db, admin, company.object_id, date(2026, 12, 1), pr.Rates.model_validate(RATES))
    return company, admin, anna


def _wage(company, **kw):
    base = dict(valid_from=TODAY, weekly_minutes=2040, workdays=[0, 1, 2, 3, 4],
                company_object_id=company.object_id, monthly_wage=Decimal("5360.00"),
                function="Fahrzeugschlosser", service_from=TODAY)
    return ContractIn(**{**base, **kw})


def test_the_person_reports_the_admin_confirms_only_then_it_counts(db, office):
    company, admin, anna = office
    reported = staff_facts.write(db, anna, anna, kind="sex", value={"sex": "female"}).row
    assert reported.confirmed_by is None
    assert staff_facts.at(db, anna.object_id, "sex", TODAY) is None
    assert staff_facts.at(db, anna.object_id, "sex", TODAY, confirmed=False) is reported
    assert [r.id for r in staff_facts.pending(db) if r.person_object_id == anna.object_id] == [reported.id]
    with pytest.raises(Forbidden):
        staff_facts.confirm(db, anna, anna, reported.id)
    confirmed = staff_facts.confirm(db, admin, anna, reported.id).row
    assert confirmed.replaces_id == reported.id and confirmed.confirmed_by == admin.id
    assert staff_facts.at(db, anna.object_id, "sex", TODAY) is confirmed
    with pytest.raises(Conflict):
        staff_facts.confirm(db, admin, anna, confirmed.id)


def test_a_new_row_replaces_the_newest_one_and_an_old_one_is_409(db, office):
    _, admin, anna = office
    first = staff_facts.write(db, admin, anna, kind="civil_status", value={"status": "single"},
                              valid_from=BORN).row
    second = staff_facts.write(db, admin, anna, kind="civil_status", value={"status": "married"},
                               valid_from=date(2026, 6, 12), replaces_id=first.id).row
    with pytest.raises(Conflict) as e:
        staff_facts.write(db, admin, anna, kind="civil_status", value={"status": "divorced"},
                          replaces_id=first.id)
    assert e.value.code == "stale"
    # Die Kette verzweigt sich nie – auch nicht an der Datenbank vorbei.
    with pytest.raises(Exception, match="uq_staff_facts_replaces"):
        with db.begin_nested():
            db.add(StaffFact(person_object_id=anna.object_id, kind="civil_status", key="",
                             valid_from=TODAY, value={"status": "widowed"}, replaces_id=first.id))
            db.flush()
    # Die Lesefunktion: vor der Heirat ledig, danach verheiratet.
    assert staff_facts.at(db, anna.object_id, "civil_status", date(2020, 1, 1)).id == first.id
    assert staff_facts.at(db, anna.object_id, "civil_status", TODAY).id == second.id


def _status(db, person, day):
    row = staff_facts.at(db, person.object_id, "civil_status", day)
    return row.value["status"] if row else None


def test_a_correction_is_not_a_change_from_a_date(db, office):
    """Befund 7: Heirat am 1.5. erfasst, berichtigt auf den 1.6. – im Mai ledig. Als Änderung
    ab dem 1.6. (keine Berichtigung) bliebe der Mai verheiratet: das ist die andere Bedeutung."""
    company, admin, anna = office
    may, june = date(2026, 5, 15), date(2026, 6, 15)
    for who in (anna, bob := new_person(db, "employee", company=company.object_id,
                                        date_of_birth=BORN)):
        staff_facts.write(db, admin, who, kind="civil_status", value={"status": "single"},
                          valid_from=BORN)
        staff_facts.write(db, admin, who, kind="civil_status", value={"status": "married"},
                          valid_from=date(2026, 5, 1))
    fixed = staff_facts.write(db, admin, anna, kind="civil_status", value={"status": "married"},
                              valid_from=date(2026, 6, 1), correction=True).row
    staff_facts.write(db, admin, bob, kind="civil_status", value={"status": "married"},
                      valid_from=date(2026, 6, 1))
    assert fixed.correction
    assert (_status(db, anna, may), _status(db, anna, june)) == ("single", "married")
    assert (_status(db, bob, may), _status(db, bob, june)) == ("married", "married")


def test_a_reported_correction_counts_only_once_confirmed(db, office):
    """Befund 7: die Person meldet die Berichtigung – sie gilt erst bestätigt, dann wie berichtigt."""
    company, admin, anna = office
    may = date(2026, 5, 15)
    staff_facts.write(db, admin, anna, kind="civil_status", value={"status": "single"},
                      valid_from=BORN)
    staff_facts.write(db, admin, anna, kind="civil_status", value={"status": "married"},
                      valid_from=date(2026, 5, 1))
    reported = staff_facts.write(db, anna, anna, kind="civil_status", value={"status": "married"},
                                 valid_from=date(2026, 6, 1), correction=True).row
    assert _status(db, anna, may) == "married"
    confirmed = staff_facts.confirm(db, admin, anna, reported.id).row
    assert confirmed.correction and _status(db, anna, may) == "single"


def test_a_child_entered_by_mistake_ends_with_a_correction(db, office):
    """Befund 7: «gibt es nicht» – ein irrtümlich erfasstes Kind zählt an keinem Tag mehr; ohne
    Kette gibt es nichts zu beenden."""
    company, admin, anna = office
    child = {"first_name": "Lea", "last_name": "Muster", "born": "2015-05-04", "country": "CH",
             "relation": "own"}
    key = staff_facts.write(db, admin, anna, kind="child", value=child).row.key
    assert set(staff_facts._keys(staff_facts.rows_of(db, anna.object_id), "child", TODAY, True)) == {key}
    gone = staff_facts.write(db, admin, anna, kind="child", value=None, key=key,
                             correction=True).row
    assert gone.value == {} and gone.valid_from == date(2015, 5, 4)
    rows = staff_facts.rows_of(db, anna.object_id)
    assert staff_facts._keys(rows, "child", TODAY, True) == {}
    assert staff_facts._keys(rows, "child", date(2016, 1, 1), True) == {}
    with pytest.raises(Invalid) as e:
        staff_facts.write(db, admin, anna, kind="spouse", value=None, correction=True)
    assert e.value.field == "correction"
    view = staff_facts.view(db, admin, anna)
    assert next(f for f in view["facts"] if f["id"] == gone.id)["correction"] is True


def test_children_get_the_next_number_and_the_admin_kinds_are_the_admins(db, office):
    _, admin, anna = office
    child = {"first_name": "Lea", "last_name": "Muster", "born": "2015-05-04", "country": "CH",
             "relation": "own"}
    assert staff_facts.write(db, anna, anna, kind="child", value=child).row.key == "1"
    assert staff_facts.write(db, anna, anna, kind="child", value={**child, "first_name": "Tim"}).row.key == "2"
    with pytest.raises(Forbidden):
        staff_facts.write(db, anna, anna, kind="bvg",
                          value={"employee": "1", "employer": "1", "provisional": False})
    colleague = new_person(db, "employee")
    with pytest.raises(Forbidden):
        staff_facts.write(db, colleague, anna, kind="sex", value={"sex": "female"})


@pytest.mark.parametrize("table", ["staff_facts", "pay_rates", "time_contracts"])
def test_append_only_for_every_table_of_the_list(db, office, table):
    """Bug-Form (gegengeprüft): ohne den Trigger aus ``domain/log.APPEND_ONLY`` ginge das Update
    durch."""
    from app.domain import log as log_domain
    company, admin, anna = office
    staff_facts.write(db, admin, anna, kind="sex", value={"sex": "female"})
    t.add_contract(db, admin, anna, _wage(company))
    db.flush()
    assert table in log_domain.APPEND_ONLY
    for sql in (f"UPDATE {table} SET created_at = now()", f"DELETE FROM {table}"):
        with pytest.raises(Exception, match="nie geändert oder gelöscht"):
            with db.begin_nested():
                db.execute(text(sql))
    with db.begin_nested():
        db.execute(text(f"ALTER TABLE {table} DISABLE TRIGGER trg_{table}_append_only"))
        db.execute(text(f"UPDATE {table} SET created_at = now()"))     # die Bug-Form
        db.execute(text(f"ALTER TABLE {table} ENABLE TRIGGER trg_{table}_append_only"))


def test_wage_values_never_stand_in_the_log(db, office):
    """Bug-Form: ohne ``SECRET_BY_TABLE`` stünden IBAN, Lohn und Sätze im Klartext."""
    company, admin, anna = office
    row = staff_facts.write(db, admin, anna, kind="iban",
                            value={"iban": "CH93 0076 2011 6238 5295 7"}).row
    contract = t.add_contract(db, admin, anna, _wage(company))
    db.flush()
    for table, key, field in (("staff_facts", row.id, "value"),
                              ("time_contracts", contract.id, "monthly_wage"),
                              ("pay_rates", None, "rates")):
        q = db.query(Log).filter(Log.table_name == table)
        if key is not None:
            q = q.filter(Log.row_key == str(key))
        entry = q.order_by(Log.id.desc()).first()
        assert entry.changes[field] == "[geheim]", (table, entry.changes)
    assert "CH93" not in str(db.query(Log).filter(Log.table_name == "staff_facts").all()[-1].changes)
    assert "5360" not in str(entry.changes)
    # Jede Lohnspalte des Vertrags – nicht nur der Lohn (Funktion, Dienstjahre ab, Gruppe …).
    born = (db.query(Log).filter(Log.table_name == "time_contracts", Log.row_key == str(contract.id))
            .order_by(Log.id).first())
    for column in pr.CONTRACT_COLUMNS:
        if column in born.changes and born.changes[column] is not None:
            assert born.changes[column] == "[geheim]", column
    assert "Fahrzeugschlosser" not in str(born.changes)
    assert born.changes["weekly_minutes"] == 2040            # die Zeiterfassung bleibt lesbar


def test_the_reader_of_the_ai_sees_no_wage_and_no_staff_fact(db, office):
    company, admin, anna = office
    staff_facts.write(db, admin, anna, kind="sex", value={"sex": "female"})
    reader = ai_tools.reader()
    assert not staff_facts.may_see(reader, anna)
    with pytest.raises(Forbidden):
        staff_facts.view(db, reader, anna)
    assert not policy.may(reader, "pay.admin")
    db.flush()
    page = history.page(db, anna.object_id, reader, changes=True)
    assert all(e.kind != "change" or "staff_facts" not in str(e.model_dump()) for e in page.entries)


def test_a_document_at_a_staff_part_is_private(db, office):
    company, admin, anna = office
    doc, _ = documents.file(db, raw=b"%PDF-1.4\n" + uuid.uuid4().bytes, filename="ausweis.pdf",
                            mime="application/pdf", art="Ausweis", name="Ausweis B",
                            source="file", refs=[], actor=anna)
    fields.apply(db, actor=anna, doc=doc, object_id=anna.object_id, part="staff:permit",
                 field="staff.permit")
    db.flush()
    from app.services import access
    refs = documents.refs_of(db, [doc.id])[doc.id]
    assert access.may(admin, refs, viewers=doc.viewers)
    assert access.may(anna, refs, viewers=doc.viewers)
    assert not access.may(new_person(db, "employee"), refs, viewers=doc.viewers)
    assert not access.may(ai_tools.reader(), refs, viewers=doc.viewers)


# ── Die Anstellung ──────────────────────────────────────────────────────────────────

def test_a_contract_with_wage_from_weekly_hours(db, office):
    """Wochenstunden sind die Eingabe; die Probezeit ist vorbelegt mit 3 Monaten (Runde 15.12.2026)."""
    company, admin, anna = office
    c = t.add_contract(db, admin, anna, _wage(company))
    assert (c.weekly_minutes, c.thirteenth, c.probation_months) == (2040, True, 3)
    assert t.wage_contract(t.load(db, anna), TODAY) is c


@pytest.mark.parametrize("change,field", [
    (dict(function="  "), "function"),
    (dict(monthly_wage=Decimal("5360.03")), "monthly_wage"),
    (dict(service_from=None), "service_from"),
    (dict(service_from=date(2027, 1, 1)), "service_from"),
    (dict(flat_expenses=Decimal("150.00"), flat_expenses_kind="small"), "flat_expenses"),
    (dict(flat_expenses_kind="small"), "flat_expenses"),
    (dict(monthly_wage=None), "monthly_wage"),      # «Nur Zeit» gibt es nicht
])
def test_a_contract_with_wage_says_what_is_wrong(db, office, change, field):
    company, admin, anna = office
    with pytest.raises(Invalid) as e:
        t.add_contract(db, admin, anna, _wage(company, **change))
    assert e.value.field == field, e.value.detail


def test_only_the_first_contract_carries_probation_and_service_and_the_end_is_the_notice(db, office):
    """Es gibt keinen Austrittsvertrag (Runde 15.12.2026): die Anstellung endet am Austrittstag A
    aus der Kündigung von selbst; ein Vertrag nach A ist ein Wiedereintritt und beginnt neu
    (mit «Dienstjahre ab»). Bug-Form: der Vertrag gilt über A hinaus weiter."""
    company, admin, anna = office
    t.add_contract(db, admin, anna, _wage(company, valid_from=TODAY))
    later = date(2027, 3, 1)
    with pytest.raises(Invalid) as e:
        t.add_contract(db, admin, anna, _wage(company, valid_from=later))
    assert e.value.field == "service_from"
    raise_ = t.add_contract(db, admin, anna, _wage(company, valid_from=later, service_from=None,
                                                    monthly_wage=Decimal("5600.00")))
    assert raise_.service_from is None
    assert t.first_of(t.load(db, anna), raise_).service_from == TODAY
    with pytest.raises(Invalid) as e:      # nach einem Lohn trägt auch der nächste einen
        t.add_contract(db, admin, anna, ContractIn(valid_from=date(2027, 4, 1), weekly_minutes=2040,
                                                   workdays=[0, 1, 2, 3, 4]))
    assert e.value.field == "monthly_wage"
    bob = new_person(db, "employee", company=company.object_id, date_of_birth=BORN)
    t.add_contract(db, admin, bob, _wage(company, valid_from=TODAY))
    staff_facts.write(db, admin, bob, kind="notice", value={"by": "employee"}, valid_from=TODAY)
    db.flush()
    a = leaving.exit_day(db, bob)
    assert a is not None
    book = t.load(db, bob)
    assert t.contract_on(book, a) is not None and t.contract_on(book, a + timedelta(days=1)) is None
    back = a + timedelta(days=30)
    with pytest.raises(Invalid) as e:      # ein Wiedereintritt beginnt neu
        t.add_contract(db, admin, bob, _wage(company, valid_from=back, service_from=None))
    assert e.value.field == "service_from"
    t.add_contract(db, admin, bob, _wage(company, valid_from=back, service_from=back))
    db.flush()
    assert leaving.exit_day(db, bob) is None and t.contract_on(t.load(db, bob), back) is not None


def test_flat_expenses_only_with_an_approved_rule(db, office):
    company, admin, anna = office
    rule, _ = documents.file(db, raw=b"%PDF-1.4\n" + uuid.uuid4().bytes, filename="r.pdf",
                             mime="application/pdf", art="Genehmigung", name="Spesenreglement",
                             source="file", refs=[], actor=admin)
    pay_rates.add(db, admin, company.object_id, date(2026, 12, 1), pr.Rates.model_validate(
        {**RATES, "expense_rules_approved_on": "2026-11-20", "expense_rules_document_id": rule.object_id}))
    c = t.add_contract(db, admin, anna, _wage(company, flat_expenses=Decimal("150.00"),
                                               flat_expenses_kind="small"))
    assert c.flat_expenses == Decimal("150.00")


def test_a_correction_takes_the_place_of_the_contract_once(db, office):
    company, admin, anna = office
    c = t.add_contract(db, admin, anna, _wage(company))
    fixed = t.add_contract(db, admin, anna, _wage(company, monthly_wage=Decimal("5400.00"),
                                                   replaces_id=c.id))
    assert [x.id for x in t.load(db, anna).contracts] == [fixed.id]
    with pytest.raises(Conflict) as e:
        t.add_contract(db, admin, anna, _wage(company, replaces_id=c.id))
    assert e.value.code == "stale"


def test_a_contract_is_correctable_until_its_first_day_is_closed(db, office, monkeypatch):
    """Die 7-Tage-Regel gilt für die Tage, die sich ändern: ein Vertrag ab 1.1.2027, erfasst am
    14.12., ist am 5.1. noch zu berichtigen, am 20.1. nicht mehr. Bug-Form: gezählt ab Erfassung."""
    company, admin, anna = office
    start = date(2027, 1, 1)
    first = t.add_contract(db, admin, anna, _wage(company, valid_from=start, service_from=start))
    db.flush()
    monkeypatch.setattr(uhr, "utcnow", lambda: datetime(2027, 1, 5, 9, 0, tzinfo=ZONE))
    fixed = t.add_contract(db, admin, anna, _wage(company, valid_from=start, service_from=start,
                                                   monthly_wage=Decimal("5400.00"),
                                                   replaces_id=first.id))
    db.flush()
    monkeypatch.setattr(uhr, "utcnow", lambda: datetime(2027, 1, 20, 9, 0, tzinfo=ZONE))
    with pytest.raises(Conflict):
        t.add_contract(db, admin, anna, _wage(company, valid_from=start, service_from=start,
                                              replaces_id=fixed.id))


def test_the_view_says_correctable_exactly_when_the_server_corrects(db, office, monkeypatch):
    """Zwei Formen EINER Regel: ``can_correct`` der Ansicht ↔ das Tor der Berichtigung. Bug-Form
    (gegengeprüft): die Ansicht zählt ab der Erfassung – am 5.1. sagte sie «nein», der Dienst «ja»."""
    from app.services import time_view
    company, admin, anna = office
    start = date(2027, 1, 1)
    first = t.add_contract(db, admin, anna, _wage(company, valid_from=start, service_from=start))
    db.flush()
    for day, ok in ((datetime(2027, 1, 5, 9, 0, tzinfo=ZONE), True),
                    (datetime(2027, 1, 20, 9, 0, tzinfo=ZONE), False)):
        monkeypatch.setattr(uhr, "utcnow", lambda day=day: day)
        shown = time_view._employment(db, t.load(db, anna), first, day.date())["can_correct"]
        assert shown is ok
        assert (t.correction_problem(first, day.date()) is None) is ok


def test_a_correction_keeps_the_whole_sequence_valid(db, office):
    """Einen Vertrag «ohne Lohn» gibt es nicht mehr: auch die Berichtigung trägt den Lohn
    (Runde 15.12.2026)."""
    company, admin, anna = office
    first = t.add_contract(db, admin, anna, _wage(company))
    later = date(2027, 2, 1)
    t.add_contract(db, admin, anna, _wage(company, valid_from=later, service_from=None,
                                          monthly_wage=Decimal("5500.00")))
    db.flush()
    plain = dict(monthly_wage=None, function=None, service_from=None)
    with pytest.raises(Invalid) as e:
        t.add_contract(db, admin, anna, _wage(company, replaces_id=first.id, **plain))
    assert e.value.field == "monthly_wage"


def test_rates_only_for_the_admin_and_from_the_first(db, office):
    company, admin, anna = office
    with pytest.raises(Forbidden):
        pay_rates.add(db, anna, company.object_id, date(2027, 1, 1), pr.Rates.model_validate(RATES))
    with pytest.raises(Invalid):
        pay_rates.add(db, admin, company.object_id, date(2027, 1, 2), pr.Rates.model_validate(RATES))
    pay_rates.add(db, admin, company.object_id, date(2026, 12, 1),
                             pr.Rates.model_validate({**RATES, "normal_weekly_minutes": 2520}))
    assert pay_rates.at(db, company.object_id, TODAY).normal_weekly_minutes == 2520
    assert pay_rates.at(db, company.object_id, date(2026, 11, 30)) is None


# ── Aufgaben ────────────────────────────────────────────────────────────────────────

def _keys(db, oid):
    return {x.key for x in tasks.collect(db) if x.object_id == oid}


def test_tasks_of_an_employment(db, office):
    """Fehlende Pflichtangaben (die Person), Bestätigen (Admin), Arbeitsvertrag (Admin) – der
    Vertrag erst erledigt, wenn der unterschriebene Scan ihn ablöst."""
    company, admin, anna = office
    assert not any(k.startswith(("pay-", "field:")) and "staff." in k for k in _keys(db, anna.object_id))
    c = t.add_contract(db, admin, anna, _wage(company))
    db.flush()
    keys = _keys(db, anna.object_id)
    for kind in sf.REQUIRED:
        assert f"field:{anna.object_id}:staff.{kind}" in keys
    assert f"pay-contract:{c.id}" in keys
    mine = next(x for x in tasks.collect(db) if x.key == f"field:{anna.object_id}:staff.iban")
    assert mine.only == anna.object_id

    reported = staff_facts.write(db, anna, anna, kind="iban",
                                 value={"iban": "CH93 0076 2011 6238 5295 7"}).row
    db.flush()
    keys = _keys(db, anna.object_id)
    assert f"field:{anna.object_id}:staff.iban" not in keys          # gemeldet fehlt nicht mehr
    confirm = next(x for x in tasks.collect(db) if x.key == f"pay-confirm:{reported.id}")
    assert confirm.rule == "admin" and tasks.may(admin, confirm) and not tasks.may(anna, confirm)

    paper, _ = documents.file(db, raw=b"<p>Vertrag</p>" + uuid.uuid4().hex.encode(),
                              filename="v.html", mime="text/html", art="Arbeitsvertrag",
                              name="Anna", source="compose", refs=[], actor=admin)
    fields.apply(db, actor=admin, doc=paper, object_id=anna.object_id, part=f"staff:{c.id}",
                 field="staff.contract")
    db.flush()
    assert f"pay-contract:{c.id}" in _keys(db, anna.object_id), "die Signatur im ERP genügt nicht"
    scan, _ = documents.file(db, raw=b"%PDF-1.4\n" + uuid.uuid4().bytes, filename="s.pdf",
                             mime="application/pdf", art="Arbeitsvertrag", name="Anna, unterschrieben",
                             source="scan", refs=[], actor=admin)
    documents.replace(db, scan, paper.object_id, admin)
    db.flush()
    assert f"pay-contract:{c.id}" not in _keys(db, anna.object_id)


def test_the_contract_says_its_paper_exactly_when_the_task_does(db, office):
    """Der Stand des Arbeitsvertrags steht am Vertrag (``contract_document`` · ``contract_signed``),
    für die Person wie für den Admin – und die Aufgabe ``pay-contract`` sagt dasselbe (eine Regel,
    ``staff_facts.contract_papers``)."""
    from app.services import time_view
    company, admin, anna = office
    c = t.add_contract(db, admin, anna, _wage(company))
    db.flush()

    def shown(who):
        out = next(x for x in time_view.view(db, who, anna, None).contracts if x.id == c.id)
        return out.contract_document, out.contract_signed

    def task():
        return f"pay-contract:{c.id}" in _keys(db, anna.object_id)

    assert shown(admin) == (None, None) and task()
    paper = _paper(db, admin, "Annas Vertrag")
    fields.apply(db, actor=admin, doc=paper, object_id=anna.object_id, part=f"staff:{c.id}",
                 field="staff.contract")
    db.flush()
    assert shown(admin) == shown(anna) == (paper.object_id, None) and task()
    scan, _ = documents.file(db, raw=b"%PDF-1.4\n" + uuid.uuid4().bytes, filename="s.pdf",
                             mime="application/pdf", art="Arbeitsvertrag", name="unterschrieben",
                             source="scan", refs=[], actor=admin)
    documents.replace(db, scan, paper.object_id, admin)
    db.flush()
    assert shown(anna) == (paper.object_id, scan.object_id) and not task()


def test_the_rule_of_the_contract_paper_is_the_one_of_the_task(db, office, monkeypatch):
    """Gegenprobe: liest die Aufgabe eine andere Regel, fällt es auf – sie fragt dieselbe Stelle."""
    company, admin, anna = office
    c = t.add_contract(db, admin, anna, _wage(company))
    db.flush()
    monkeypatch.setattr(staff_facts, "contract_papers",
                        lambda db, oid, ids: {i: staff_facts.Paper(document=1, signed=2) for i in ids})
    assert f"pay-contract:{c.id}" not in _keys(db, anna.object_id)


def test_every_choice_has_its_words_and_every_field_its_title():
    """Die Wörter der Auswahl stehen an der Art (``Kind.words``) – generiert ins Frontend
    (``STAFF_FACT_CHOICES``). Gegenprobe: ein fehlendes oder überzähliges Wort, ein Feld ohne
    Titel – jedes fällt auf."""
    assert sf.words_problem(sf.CATALOG) is None
    sex = sf.CATALOG["sex"]
    from dataclasses import replace
    assert "passen nicht" in sf.words_problem({"sex": replace(sex, words={"sex": {"female": "w"}})})
    assert "passen nicht" in sf.words_problem(
        {"sex": replace(sex, words={"sex": {**sf.SEXES, "x": "x"}})})
    assert "ohne Auswahl" in sf.words_problem(
        {"ahv_nr": replace(sf.CATALOG["ahv_nr"], words={"number": {"a": "b"}})})
    from pydantic import Field as F
    from pydantic import create_model
    bare = create_model("Bare", __base__=sf._Value, x=(str, F(description="x")))
    assert "Titel fehlt" in sf.words_problem({"b": sf.Kind("b", "B", bare, sf.PERSON)})


def test_a_fact_that_is_no_more_reads_as_null(db, office):
    """``StaffFactOut.value`` ist ``null``, wenn es die Angabe nicht (mehr) gibt."""
    company, admin, anna = office
    child = {"first_name": "Lea", "last_name": "Muster", "born": "2015-05-04", "country": "CH",
             "relation": "own"}
    key = staff_facts.write(db, admin, anna, kind="child", value=child).row.key
    gone = staff_facts.write(db, admin, anna, kind="child", value=None, key=key,
                             correction=True).row
    from app.schemas.payroll import StaffFactsView
    view = StaffFactsView.model_validate(staff_facts.view(db, admin, anna))
    assert next(f for f in view.facts if f.id == gone.id).value is None
    assert next(f for f in view.facts if f.id != gone.id and f.kind == "child").value["first_name"] == "Lea"


def test_the_contract_document_belongs_to_a_contract_of_the_person(db, office):
    company, admin, anna = office
    paper, _ = documents.file(db, raw=b"<p>x</p>" + uuid.uuid4().hex.encode(), filename="v.html",
                              mime="text/html", art="Arbeitsvertrag", name="x", source="compose",
                              refs=[], actor=admin)
    with pytest.raises(Exception):
        fields.apply(db, actor=admin, doc=paper, object_id=anna.object_id, part="staff:999999",
                     field="staff.contract")
    with pytest.raises(Invalid):
        fields.apply(db, actor=admin, doc=paper, object_id=anna.object_id, part="staff:permit",
                     field="staff.contract")


def _paper(db, admin, name):
    return documents.file(db, raw=b"<p>Vertrag</p>" + uuid.uuid4().hex.encode(),
                          filename="v.html", mime="text/html", art="Arbeitsvertrag", name=name,
                          source="compose", refs=[], actor=admin)[0]


def test_the_signed_scan_of_a_contract_stays_private(db, office):
    """Befund 1: der Scan erbt das Pflichtfeld nicht – er erbt das Schloss der Person."""
    company, admin, anna = office
    c = t.add_contract(db, admin, anna, _wage(company))
    paper = _paper(db, admin, "Annas Vertrag")
    fields.apply(db, actor=admin, doc=paper, object_id=anna.object_id, part=f"staff:{c.id}",
                 field="staff.contract")
    assert anna.object_id in paper.viewers
    scan, _ = documents.file(db, raw=b"%PDF-1.4\n" + uuid.uuid4().bytes, filename="s.pdf",
                             mime="application/pdf", art="Arbeitsvertrag",
                             name="Annas Vertrag unterschrieben", source="scan", refs=[],
                             actor=admin)
    documents.replace(db, scan, paper.object_id, admin)
    db.flush()
    from app.services import access, record_labels
    bob = new_person(db, "employee")
    refs = documents.refs_of(db, [scan.id])[scan.id]
    assert not access.may(bob, refs, viewers=scan.viewers)
    assert access.may(anna, refs, viewers=scan.viewers)
    assert access.may(admin, refs, viewers=scan.viewers)
    assert scan.id not in {d.id for d in documents.search(db, bob, "Annas Vertrag")}
    assert scan.id not in {d.id for d in access.visible(db.query(type(scan)), bob)}
    assert scan.id in {d.id for d in documents.search(db, anna, "Annas Vertrag")}
    assert scan.id in {d.id for d in documents.search(db, admin, "Annas Vertrag")}
    assert record_labels.labels(db, [scan.object_id])[scan.object_id].name == record_labels.LOCKED


def test_a_document_with_another_reference_does_not_become_private(db, office):
    """Befund 5: ein Dokument, das an einem anderen Datensatz hängt, wird nicht still privat."""
    company, admin, anna = office
    firm = new_firm(db)
    doc, _ = documents.file(db, raw=b"%PDF-1.4\n" + uuid.uuid4().bytes, filename="a.pdf",
                            mime="application/pdf", art="Ausweis", name="Ausweis",
                            source="file", refs=[documents.RefIn(object_id=firm.object_id)],
                            actor=admin)
    with pytest.raises(Invalid) as e:
        fields.apply(db, actor=admin, doc=doc, object_id=anna.object_id, part="staff:permit",
                     field="staff.permit")
    assert e.value.field == "document" and str(firm.object_id) in str(e.value)
    assert doc.viewers is None
    with pytest.raises(Invalid) as e:
        staff_facts.write(db, admin, anna, kind="permit",
                          value={"kind": "C",
                                 "document_id": doc.object_id})
    assert e.value.field == "value.document_id"
    assert not staff_facts.rows_of(db, anna.object_id)
    own, _ = documents.file(db, raw=b"%PDF-1.4\n" + uuid.uuid4().bytes, filename="b.pdf",
                            mime="application/pdf", art="Ausweis", name="Ausweis",
                            source="file", refs=[documents.RefIn(object_id=anna.object_id)],
                            actor=admin)
    fields.apply(db, actor=admin, doc=own, object_id=anna.object_id, part="staff:permit",
                 field="staff.permit")
    assert own.viewers and anna.object_id in own.viewers


def test_private_routes_stand_at_one_place():
    """Befund 3: die privaten Handlungen kommen aus der Marke an der Route – Personalangaben,
    Zeit und Anstellung, Lohn-Sätze; eine gewöhnliche Handlung ist es nicht."""
    from app.services import handgriff
    private = {o.key for o in handgriff.operations() if o.private}
    assert {"POST /api/v1/erp/records/{object_id}/staff-facts",
            "POST /api/v1/erp/time/{object_id}/contracts",
            "POST /api/v1/erp/time/{object_id}/entries",
            "POST /api/v1/erp/pay/companies/{object_id}/rates"} <= private
    assert "POST /api/v1/erp/messages" not in private
    import re
    assert any(re.match(p, "/api/v1/erp/time/100000123/contracts")
               for p in handgriff.private_patterns())


def test_a_mail_never_prepares_a_private_handgriff(db, office):
    """Befund 3: ein Vorschlag aus einer Mail (für jedes Personal) bereitet keine Personalangabe
    vor – auch nicht, wenn das Postfach dem Admin gehört; aus dem Gespräch der Person schon."""
    from app.models import Message
    from app.services import handgriff
    company, admin, anna = office
    msg = Message(sender_object_id=anna.object_id, channel="note", subject="Mail", body="x")
    db.add(msg)
    db.flush()
    body = {"kind": "civil_status", "value": {"status": "married"}, "valid_from": "2026-12-01"}
    path = f"/api/v1/erp/records/{anna.object_id}/staff-facts"
    hid, out = handgriff.prepare(db, admin, method="POST", path=path, body=body, line="Heirat",
                                 home=anna.object_id, mail=msg.id)
    assert hid is None and out.status == 403 and "privat" in out.detail
    # Aus dem Gespräch geht es in den Probelauf (der hier, in eigener Sitzung, die nicht
    # gespeicherte Person nicht findet) – abgewiesen wird es nicht als privat.
    _, out = handgriff.prepare(db, admin, method="POST", path=path, body=body, line="Heirat",
                               home=anna.object_id, talk=1)
    assert out.status != 403 and "privat" not in out.detail


def test_a_private_handgriff_never_becomes_knowledge(db, office, monkeypatch):
    """Befund 3: ein ausgeführter Handgriff auf eine private Route bekommt keine Zahlen, und
    schon vorhandene finden nichts mehr; ein gewöhnlicher bleibt Wissen."""
    import time as _time
    from app.core.config import get_settings
    from app.models import AiMemory
    from app.services import ai, log, memory
    company, admin, anna = office
    monkeypatch.setattr(get_settings(), "vertex_project", "test")
    monkeypatch.setattr(ai, "embed", lambda db, text, **kw: [1.0] + [0.0] * (ai.EMBED_DIMS - 1))
    act(db, "person", admin.object_id, "ui")
    hidden = log.event(db, "handgriff", anna.object_id, {
        "method": "POST", "path": f"/api/v1/erp/time/{anna.object_id}/contracts",
        "line": "Lohn 7200", "talk": 1})
    shown = log.event(db, "handgriff", anna.object_id, {
        "method": "PATCH", "path": f"/api/v1/erp/records/{anna.object_id}",
        "line": "Telefon neu", "talk": 1})
    for h in (hidden, shown):
        log.event(db, "handgriff.done", anna.object_id, {"handgriff": h})
    db.flush()
    memory.catch_up(db, _time.monotonic() + 30)
    kept = {m.ref_id for m in db.query(AiMemory).filter(AiMemory.kind == "handgriff")}
    assert shown in kept and hidden not in kept
    memory.remember(db, "handgriff", hidden, "Lohn 7200", NOW, actor=None)   # alte Zahlen
    found = {f.ref_id for f in memory.search(db, "Lohn", actor=None, kinds=("handgriff",),
                                              k=10_000)}
    assert hidden not in found and shown in found


# ── Die Türen: ERP und Konto ────────────────────────────────────────────────────────

@pytest.fixture
def as_who(db, monkeypatch):
    monkeypatch.setattr(db, "commit", db.flush)
    who = {}
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: who["p"]

    def client(person):
        who["p"] = person
        act(db, "person", person.object_id, "test")
        return TestClient(app)
    yield client
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_current_user, None)


def test_the_account_reports_the_erp_confirms(db, office, as_who):
    company, admin, anna = office
    me = as_who(anna)
    r = me.post("/api/v1/auth/me/staff-facts", json={"kind": "ahv_nr",
                                                      "value": {"number": "7569217076985"}})
    assert r.status_code == 200, r.text
    fact = next(f for f in r.json()["facts"] if f["kind"] == "ahv_nr")
    assert fact["value"] == {"number": "756.9217.0769.85"} and not fact["confirmed"]
    bad = me.post("/api/v1/auth/me/staff-facts", json={"kind": "ahv_nr",
                                                        "value": {"number": "756.9217.0769.84"}})
    assert bad.status_code == 400 and bad.json()["field"] == "value.number"

    base = f"/api/v1/erp/records/{anna.object_id}/staff-facts"
    assert as_who(new_person(db, "employee")).get(base).status_code == 403
    boss = as_who(admin)
    done = boss.post(f"{base}/{fact['id']}/confirm")
    assert done.status_code == 200, done.text
    assert next(f for f in done.json()["facts"] if f["kind"] == "ahv_nr")["in_force"]
    rates = boss.get(f"/api/v1/erp/pay/companies/{company.object_id}/rates").json()
    assert rates["current"]["normal_weekly_minutes"] == 2550
    assert as_who(anna).get(f"/api/v1/erp/pay/companies/{company.object_id}/rates").status_code == 403
