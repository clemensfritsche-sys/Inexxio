"""Konten bei Anbietern (U117, ``services/logins``) – nur der Admin; nie ein Passwort."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..core.auth import require_admin
from ..core.database import DB
from ..domain import policy
from ..models import UserProfile
from ..schemas.login import LoginIn, LoginOut
from ..services import logins

router = APIRouter(prefix="/api/v1/erp", tags=["logins"])


@router.get("/logins", response_model=list[LoginOut], openapi_extra=policy.PRIVATE_ROUTE)
def read_logins(db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Wo wir überall ein Konto haben, nach Anbieter."""
    return logins.view(db, actor)


@router.post("/companies/{object_id}/logins", response_model=LoginOut, openapi_extra=policy.PRIVATE_ROUTE)
def add_login(object_id: int, body: LoginIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Ein Konto eintragen, das wir bei diesem Anbieter haben (Amazon, Google, Bank) – womit wir angemeldet sind, nie ein Passwort."""
    return logins.add(db, actor, object_id, body)


@router.put("/companies/{object_id}/logins/{login_id}", response_model=LoginOut, openapi_extra=policy.PRIVATE_ROUTE)
def change_login(object_id: int, login_id: int, body: LoginIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Die Angaben eines Kontos bei diesem Anbieter ersetzen."""
    return logins.change(db, actor, object_id, login_id, body)


@router.delete("/companies/{object_id}/logins/{login_id}", status_code=204, openapi_extra=policy.PRIVATE_ROUTE)
def remove_login(object_id: int, login_id: int, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Ein Konto aus der Liste nehmen – beim Anbieter löscht das nichts."""
    logins.remove(db, actor, object_id, login_id)
