"""Der Jahresabschluss einer eigenen Gesellschaft (Buchhaltung 4, ``services/year_close``) – nur der Admin."""

from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..core.auth import require_admin
from ..core.database import DB
from ..domain import policy
from ..models import UserProfile
from ..schemas.year import YearApproveIn, YearDecideIn, YearFirstIn, YearNotes, YearOut, YearPaperIn, YearReasonIn, YearRowIn
from ..services import year_close

router = APIRouter(prefix="/api/v1/erp/companies", tags=["year"])


@router.get("/{object_id}/year", response_model=YearOut, openapi_extra=policy.PRIVATE_ROUTE)
def read_year(object_id: int, year: Optional[int] = Query(None, ge=2026, le=2100, description="Das Geschäftsjahr; leer = das älteste offene."),
              db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Der Jahresabschluss: jeder Punkt mit Vorschlag, was noch fehlt, Gewinn und eigenes Geld."""
    return year_close.view(db, actor, object_id, year)


@router.post("/{object_id}/year/first", response_model=YearOut, openapi_extra=policy.PRIVATE_ROUTE)
def set_first_year(object_id: int, body: YearFirstIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Das erste Geschäftsjahr festlegen, wenn es kein Kalenderjahr ist."""
    year_close.set_first_year(db, actor, object_id, body.start, body.end)
    return year_close.view(db, actor, object_id)


@router.post("/{object_id}/year/{year}/cards/{item}", response_model=YearOut, openapi_extra=policy.PRIVATE_ROUTE)
def decide_year_card(object_id: int, year: int, item: str, body: YearDecideIn, db: Session = DB,
                     actor: UserProfile = Depends(require_admin)):
    """Einen Punkt des Jahresabschlusses entscheiden: der Vorschlag stimmt, oder ein eigener Betrag mit Grund."""
    year_close.decide(db, actor, object_id, year, item, amount=body.amount, reason=body.reason)
    return year_close.view(db, actor, object_id, year)


@router.post("/{object_id}/year/{year}/rows", response_model=YearOut, openapi_extra=policy.PRIVATE_ROUTE)
def add_year_row(object_id: int, year: int, body: YearRowIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Eine Rechnung über Neujahr oder eine Buchung des Treuhänders erfassen."""
    year_close.add_row(db, actor, object_id, year, **body.model_dump())
    return year_close.view(db, actor, object_id, year)


@router.post("/{object_id}/year/{year}/rows/{row_id}/remove", response_model=YearOut, openapi_extra=policy.PRIVATE_ROUTE)
def remove_year_row(object_id: int, year: int, row_id: int, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Eine erfasste Zeile wieder entfernen."""
    year_close.remove_row(db, actor, object_id, year, row_id)
    return year_close.view(db, actor, object_id, year)


@router.post("/{object_id}/year/{year}/notes", response_model=YearOut, openapi_extra=policy.PRIVATE_ROUTE)
def set_year_notes(object_id: int, year: int, body: YearNotes, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Die Angaben zum Anhang der Jahresrechnung."""
    year_close.set_notes(db, actor, object_id, year, body.model_dump())
    return year_close.view(db, actor, object_id, year)


@router.post("/{object_id}/year/{year}/paper", response_model=YearOut, openapi_extra=policy.PRIVATE_ROUTE)
def make_year_paper(object_id: int, year: int, body: YearPaperIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Jahresrechnung und Inventar als Papier erstellen – zum Unterschreiben von Hand."""
    year_close.make_paper(db, actor, object_id, year, body.sure)
    return year_close.view(db, actor, object_id, year)


@router.post("/{object_id}/year/{year}/reopen", response_model=YearOut, openapi_extra=policy.PRIVATE_ROUTE)
def reopen_year(object_id: int, year: int, body: YearReasonIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Eine unterschriebene, noch nicht genehmigte Jahresrechnung mit Grund neu öffnen."""
    year_close.reopen(db, actor, object_id, year, body.reason)
    return year_close.view(db, actor, object_id, year)


@router.post("/{object_id}/year/{year}/approve", response_model=YearOut, openapi_extra=policy.PRIVATE_ROUTE)
def approve_year(object_id: int, year: int, body: YearApproveIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Die Jahresrechnung ist von der Gesellschafterversammlung genehmigt; die gesetzliche Reserve wird gebucht."""
    year_close.approve(db, actor, object_id, year, body.day, body.review)
    return year_close.view(db, actor, object_id, year)


@router.get("/{object_id}/year/{year}/counting", response_class=Response, openapi_extra=policy.PRIVATE_ROUTE)
def read_counting_list(object_id: int, year: int, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Die Zählliste zum Lager am Jahresende – mit einer leeren Spalte zum Ausfüllen."""
    name, raw = year_close.counting(db, actor, object_id, year)
    return Response(raw, media_type="text/csv; charset=utf-8", headers={
        "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})
