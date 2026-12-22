"""Zeiterfassung – dünn: lesen, ein Wisch, ein Eintrag, ein Vertrag; Feiertage und Regeln der
Gesellschaft; «zu tun» für den Feed. Jede Schreib-Route antwortet mit der neuen Ansicht."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..core.auth import require_employee
from ..core.database import DB
from ..domain import policy
from ..models import UserProfile
from ..schemas.timekeeping import (
    CompanyTimeView, ContractIn, EntryIn, EntryPreview, HolidayOut, HolidaysIn, SwipeIn, TimeRulesIn,
    TimeView, WorkIn,
)
from ..services import employment, holidays, people, task_time, time_book, time_entries, time_view
from ..domain.errors import Forbidden, NotFound

router = APIRouter(prefix="/api/v1/erp", tags=["timekeeping"])

MONTH = Query(None, pattern=r"^\d{4}-\d{2}$")


def _person(db: Session, actor: UserProfile, object_id: int) -> UserProfile:
    person = people.by_object_id(db, object_id)
    if person is None:
        raise NotFound(f"«{object_id}» ist keine Person.")
    if not time_book.may_see(actor, person):
        raise Forbidden(f"Die Zeiterfassung von «{person.display_name}» sieht "
                                        f"nur sie selbst und die Administration.")
    return person


def _done(db: Session, actor: UserProfile, person: UserProfile, month: Optional[str]) -> TimeView:
    db.flush()
    return time_view.view(db, actor, person, month)


@router.get("/time/{object_id}", response_model=TimeView, openapi_extra=policy.PRIVATE_ROUTE)
def read_time(object_id: int, month: Optional[str] = MONTH, db: Session = DB,
              actor: UserProfile = Depends(require_employee)):
    """Die Zeiterfassung einer Person – Kopf, Konto, Verträge, ein Monat."""
    return time_view.view(db, actor, _person(db, actor, object_id), month)


@router.post("/time/{object_id}/swipe", response_model=TimeView, openapi_extra=policy.PRIVATE_ROUTE)
def swipe(object_id: int, data: SwipeIn, month: Optional[str] = MONTH,
          db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Kommen ↔ Gehen – Serverzeit, ein Schlüssel je Wisch."""
    person = _person(db, actor, object_id)
    notice = time_entries.swipe(db, actor, person, data.direction, data.key)
    view = _done(db, actor, person, month)
    view.notice = notice
    return view


@router.post("/time/{object_id}/entries", response_model=TimeView, openapi_extra=policy.PRIVATE_ROUTE)
def add_entry(object_id: int, data: EntryIn, month: Optional[str] = MONTH,
              db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Stempel nachtragen oder korrigieren, Absenz, Buchung, Rücknahme – EIN Weg (der
    Nachweis ist ein Dokument im Feld time.proof, «Nachreichen»)."""
    person = _person(db, actor, object_id)
    time_entries.record(db, actor, person, data)
    return _done(db, actor, person, month)


@router.post("/time/{object_id}/entries/preview", response_model=EntryPreview, openapi_extra=policy.PRIVATE_ROUTE)
def preview_entry(object_id: int, data: EntryIn, db: Session = DB,
                  actor: UserProfile = Depends(require_employee)):
    """Was dieser Eintrag bewirken würde – dieselbe Regel wie beim Speichern, ohne zu
    schreiben (Arbeitstage, Stunden, Ersetzt, Ferien danach, Nachweis, Grund)."""
    person = _person(db, actor, object_id)
    return EntryPreview(**time_entries.preview(db, actor, person, data))


@router.post("/time/{object_id}/work", response_model=TimeView, openapi_extra=policy.PRIVATE_ROUTE)
def assign_work(object_id: int, data: WorkIn, month: Optional[str] = MONTH,
                db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Zeit zuordnen: von, bis, Auftrag – nur die eigene, gestempelte Zeit der letzten 7 Tage; Stempel und Lohn bleiben."""
    person = _person(db, actor, object_id)
    task_time.assign(db, actor, person, data.day, data.start, data.end, data.order)
    return _done(db, actor, person, month)


@router.post("/time/{object_id}/contracts", response_model=TimeView, openapi_extra=policy.PRIVATE_ROUTE)
def add_contract(object_id: int, data: ContractIn, month: Optional[str] = MONTH,
                 db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Neuer Vertrag ab Stichtag (nur Admin), immer mit Lohn – der Austritt ist die Kündigung."""
    person = _person(db, actor, object_id)
    employment.add_contract(db, actor, person, data)
    return _done(db, actor, person, month)


@router.get("/time/companies/{object_id}", response_model=CompanyTimeView)
def company_time(object_id: int, year: Optional[int] = Query(None, ge=2000, le=2100),
                 db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Feiertage, Absenzarten mit ihrer Nachweis-Frist und Regeln des Landes einer eigenen Gesellschaft."""
    return holidays.view(db, actor, object_id, year)


@router.get("/time/companies/{object_id}/proposal", response_model=list[HolidayOut])
def holiday_proposal(object_id: int, year: int = Query(..., ge=2000, le=2100),
                     db: Session = DB,
                     actor: UserProfile = Depends(require_employee)):
    """Vorschlag der Feiertage (OpenHolidays) – geholt, nicht gespeichert."""
    return holidays.proposal(db, actor, object_id, year)


@router.post("/time/companies/{object_id}/holidays", response_model=CompanyTimeView)
def add_holidays(object_id: int, data: HolidaysIn, year: Optional[int] = Query(None),
                 db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Feiertage einer eigenen Gesellschaft übernehmen – nur ein Admin."""
    holidays.add(db, actor, object_id, data.holidays)
    db.flush()
    return holidays.view(db, actor, object_id, year)


@router.delete("/time/companies/{object_id}/holidays/{holiday_id}",
               response_model=CompanyTimeView)
def remove_holiday(object_id: int, holiday_id: int, year: Optional[int] = Query(None),
                   db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Einen Feiertag einer eigenen Gesellschaft entfernen – nur ein Admin."""
    holidays.remove(db, actor, object_id, holiday_id)
    db.flush()
    return holidays.view(db, actor, object_id, year)


@router.put("/time/companies/{object_id}/rules", response_model=CompanyTimeView)
def set_rules(object_id: int, data: TimeRulesIn, year: Optional[int] = Query(None),
              db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Den Kanton einer eigenen Gesellschaft setzen (für den Vorschlag der Feiertage) – nur ein Admin."""
    holidays.set_rules(db, actor, object_id, data)
    db.flush()
    return holidays.view(db, actor, object_id, year)



