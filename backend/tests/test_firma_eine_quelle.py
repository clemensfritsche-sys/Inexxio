"""►►► **Die Firma der Person ist die Gesellschaft der Anstellung** (Inhaber 16.12.2026). ◄◄◄

Dieselbe Angabe stand zweimal: an der Person (``user_profiles.company_object_id``) und an jedem
Vertrag. Heute trägt der Vertrag keine Gesellschaft; Feiertage, Lohn-Sätze und Lohnlauf lesen
die Firma der Person über EINE Stelle (``time_book.company_id``). Wer einen Vertrag hat oder
Personal ist, zeigt auf eine unserer Gesellschaften (``people.employment_problem`` ↔
``assert_employment``).
"""

from datetime import date

import pytest

from app.domain import payroll as pr
from app.domain.errors import Rejected
from app.models import Holiday
from app.schemas.admin import ErpAdminUpdate
from app.schemas.timekeeping import ContractIn
from app.services import pay_rates, payroll, people
from app.services import employment, time_book
from tests.factories import new_firm, new_person
from tests.test_lohn_d1 import RATES, TODAY, _wage, clock, office  # noqa: F401

WEDNESDAY = date(2026, 12, 16)


def test_the_contract_has_no_company_and_the_employer_is_the_persons_company(db, office):  # noqa: F811
    """Bug-Formen: (a) der Vertrag nimmt wieder eine Gesellschaft; (b) ``employer`` liest etwas
    anderes als die Firma der Person."""
    company, admin, anna = office
    assert "company_object_id" not in ContractIn.model_fields, "(a)"
    c = employment.add_contract(db, admin, anna, _wage(company))
    assert not hasattr(c, "company_object_id"), "(a) kein Mapping mehr"
    book = time_book.load(db, anna)
    assert time_book.company_id(anna) == company.object_id
    assert employment.employer(db, book).object_id == company.object_id, "(b)"


@pytest.mark.parametrize("foreign", [False, True])
def test_a_contract_needs_one_of_our_companies_as_the_persons_firm(db, office, foreign):  # noqa: F811
    """Ohne Firma oder mit einer Kundenfirma kein Vertrag – abgewiesen am Feld, mit dem Namen.
    Bug-Form: der Vertrag fällt still auf irgendeine Gesellschaft zurück."""
    company, admin, anna = office
    anna.company_object_id = new_firm(db, "Kunde").object_id if foreign else None
    db.flush()
    c, problem = employment.contract_problem(db, admin, time_book.load(db, anna), _wage(company))
    assert c is None and problem is not None
    assert problem.field == "company_object_id"
    assert anna.display_name in problem.detail
    with pytest.raises(Rejected):
        employment.add_contract(db, admin, anna, _wage(company))


def test_holidays_rates_and_payroll_follow_the_persons_company(db, office):  # noqa: F811
    """Wechselt die Firma der Person, gelten ab da die Feiertage, die Normalarbeitszeit und der
    Lohnlauf der neuen Gesellschaft. Bug-Form: es zählt noch die Gesellschaft beim Anlegen."""
    company, admin, anna = office
    other = new_firm(db, "Zweite", own=True)
    pay_rates.add(db, admin, other.object_id, date(2026, 12, 1),
                  pr.Rates.model_validate({**RATES, "normal_weekly_minutes": 2400}))
    db.add(Holiday(company_object_id=other.object_id, day=WEDNESDAY, name="Ortsfeiertag"))
    employment.add_contract(db, admin, anna, _wage(company))
    db.flush()
    assert time_book.holiday(time_book.load(db, anna), WEDNESDAY) is None
    assert employment.normal_minutes(db, time_book.company_id(anna), TODAY) == 2550
    month = TODAY.replace(day=1)
    assert anna in payroll.employees(db, company.object_id, month)

    people.apply_profile_update(db, anna, ErpAdminUpdate(company_object_id=other.object_id),
                                staff=True)
    db.flush()
    book = time_book.load(db, anna)
    assert time_book.holiday(book, WEDNESDAY) == "Ortsfeiertag"
    assert not time_book.is_workday(book, WEDNESDAY)
    assert employment.normal_minutes(db, time_book.company_id(anna), TODAY) == 2400
    assert employment.employer(db, book).object_id == other.object_id
    assert anna in payroll.employees(db, other.object_id, month)
    assert anna not in payroll.employees(db, company.object_id, month)


def test_with_a_contract_the_firm_stays_one_of_ours_even_without_staff_role(db, office):  # noqa: F811
    """Nach dem Austritt ist die Rolle «user», der Vertrag bleibt – die Firma darf keine
    Kundenfirma werden (der Lohn liest sie). Ohne Vertrag darf sie es. Bug-Form: die Regel fragt
    nur die Rolle."""
    company, admin, anna = office
    employment.add_contract(db, admin, anna, _wage(company))
    anna.role = "user"
    db.flush()
    foreign = new_firm(db, "Kunde")
    with pytest.raises(Rejected) as e:
        people.apply_profile_update(db, anna, ErpAdminUpdate(company_object_id=foreign.object_id),
                                    staff=True)
    assert e.value.field == "company_object_id" and anna.display_name in e.value.detail
    bert = new_person(db, "user", company=company.object_id)
    people.apply_profile_update(db, bert, ErpAdminUpdate(company_object_id=foreign.object_id),
                                staff=True)
    assert bert.company_object_id == foreign.object_id
