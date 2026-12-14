"""Lohn (Durchlauf 1) – dünn: Personalangaben an der Person (ERP und Konto), Sätze der
Gesellschaft. Jede Schreib-Route antwortet mit der neuen Ansicht."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..core.auth import get_current_user, require_admin, require_employee
from ..core import clock
from ..core.database import DB
from ..domain import policy
from ..domain.errors import NotFound
from ..models import UserProfile
from ..schemas.payroll import RatesIn, RatesView, StaffFactIn, StaffFactsView
from ..services import pay_rates, people, sites, staff_facts

router = APIRouter(prefix="/api/v1/erp", tags=["pay"])
me_router = APIRouter(prefix="/api/v1/auth/me/staff-facts", tags=["pay"])


def _person(db: Session, actor: UserProfile, object_id: int) -> UserProfile:
    person = people.by_object_id(db, object_id)
    if person is None:
        raise NotFound(f"«{object_id}» ist keine Person.")
    staff_facts.require_see(actor, person)
    return person


def _write(db: Session, actor: UserProfile, person: UserProfile, data: StaffFactIn) -> dict:
    done = staff_facts.write(db, actor, person, kind=data.kind, value=data.value,
                             valid_from=data.valid_from, key=data.key,
                             replaces_id=data.replaces_id, correction=data.correction)
    db.flush()
    return staff_facts.view(db, actor, person, done.warnings)


@router.get("/records/{object_id}/staff-facts", response_model=StaffFactsView, openapi_extra=policy.PRIVATE_ROUTE)
def read_staff_facts(object_id: int, db: Session = DB,
                     actor: UserProfile = Depends(require_employee)):
    """Die Personalangaben einer Person (AHV-Nummer, Zivilstand, Lohnkonto, Kinder …) – nur sie selbst und der Admin."""
    return staff_facts.view(db, actor, _person(db, actor, object_id))


@router.post("/records/{object_id}/staff-facts", response_model=StaffFactsView, openapi_extra=policy.PRIVATE_ROUTE)
def write_staff_fact(object_id: int, data: StaffFactIn, db: Session = DB,
                     actor: UserProfile = Depends(require_employee)):
    """Eine Personalangabe melden (die Person) oder bestätigt eintragen (der Admin) – sie ersetzt die jüngste ihrer Art."""
    return _write(db, actor, _person(db, actor, object_id), data)


@router.post("/records/{object_id}/staff-facts/{fact_id}/confirm", response_model=StaffFactsView, openapi_extra=policy.PRIVATE_ROUTE)
def confirm_staff_fact(object_id: int, fact_id: int, db: Session = DB,
                       actor: UserProfile = Depends(require_employee)):
    """Eine gemeldete Personalangabe bestätigen, wie sie ist (nur Admin) – erst dann gilt sie."""
    person = _person(db, actor, object_id)
    done = staff_facts.confirm(db, actor, person, fact_id)
    db.flush()
    return staff_facts.view(db, actor, person, done.warnings)


@me_router.get("", response_model=StaffFactsView, openapi_extra=policy.PRIVATE_ROUTE)
def my_staff_facts(db: Session = DB, user: UserProfile = Depends(get_current_user)):
    """Meine Personalangaben (Konto)."""
    return staff_facts.view(db, user, user)


@me_router.post("", response_model=StaffFactsView, openapi_extra=policy.PRIVATE_ROUTE)
def report_staff_fact(data: StaffFactIn, db: Session = DB,
                      user: UserProfile = Depends(get_current_user)):
    """Eine meiner Personalangaben melden (Konto) – sie gilt mit der Bestätigung des Admins."""
    return _write(db, user, user, data)


def _rates(db: Session, object_id: int, warnings: list[str] | None = None) -> RatesView:
    sites.require_own(db, object_id)
    rows = pay_rates.rows_of(db, object_id)
    now = pay_rates.at(db, object_id, clock.today())
    who = people.names(db, {r.created_by for r in rows if r.created_by})
    return RatesView(
        company_object_id=object_id, current=now.model_dump(mode="json") if now else None,
        rows=[{"id": r.id, "valid_from": r.valid_from, "rates": r.rates,
               "created_by": who.get(r.created_by), "created_at": r.created_at}
              for r in reversed(rows)],
        warnings=warnings or [])


@router.get("/pay/companies/{object_id}/rates", response_model=RatesView, openapi_extra=policy.PRIVATE_ROUTE)
def read_rates(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Die Sätze einer eigenen Gesellschaft (AHV, ALV, UVG, KTG, FAK, Normalarbeitszeit …) – nur Admin."""
    return _rates(db, object_id)


@router.post("/pay/companies/{object_id}/rates", response_model=RatesView, openapi_extra=policy.PRIVATE_ROUTE)
def add_rates(object_id: int, data: RatesIn, db: Session = DB,
              actor: UserProfile = Depends(require_admin)):
    """Neue Sätze einer eigenen Gesellschaft ab dem 1. eines Monats (nur Admin) – der ganze Satz."""
    _, warnings = pay_rates.add(db, actor, object_id, data.valid_from, data.rates)
    db.flush()
    return _rates(db, object_id, warnings)
