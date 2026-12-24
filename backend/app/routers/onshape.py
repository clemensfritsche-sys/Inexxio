"""►►► **Onshape** – was ein Part Studio hergibt (``services/onshape``). ◄◄◄
Gelesen wird eine Version; gespeichert wird nichts. Die STEP-Datei holt der Artikel
(``POST /erp/articles/{nr}/step``, ``articles.fetch_step``)."""

from typing import Optional

from fastapi import APIRouter, Depends, Query

from ..core.auth import require_employee
from ..models import UserProfile
from ..schemas.onshape import OnshapeLook
from ..services import onshape

router = APIRouter(prefix="/api/v1/erp/onshape", tags=["onshape"])


@router.get("", response_model=OnshapeLook)
def look(url: str = Query(max_length=500, description="Link des Part Studios in Onshape."),
         version: Optional[str] = Query(None, max_length=24, description="Version – leer = die neueste."),
         user: UserProfile = Depends(require_employee)):
    """Was im Part Studio steht: Versionen, Teile mit Hüllmass und (mit Material) Gewicht."""
    return onshape.look(url, version)
