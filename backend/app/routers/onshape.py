"""►►► **Onshape** – was ein Part Studio hergibt (``services/onshape``). ◄◄◄
Gelesen wird eine Version; gespeichert wird nichts – die STEP-Datei wird erst im Dokument-Entwurf
ein Dokument."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from ..core.auth import require_employee
from ..domain import step as stepfile
from ..models import UserProfile
from ..schemas.onshape import OnshapeLook, OnshapeStepIn
from ..services import onshape

router = APIRouter(prefix="/api/v1/erp/onshape", tags=["onshape"])


@router.get("", response_model=OnshapeLook)
def look(url: str = Query(max_length=500, description="Link des Part Studios in Onshape."),
         version: Optional[str] = Query(None, max_length=24, description="Version – leer = die neueste."),
         user: UserProfile = Depends(require_employee)):
    """Was im Part Studio steht: Versionen, Teile mit Hüllmass und (mit Material) Gewicht."""
    return onshape.look(url, version)


@router.post("/step")
def step(data: OnshapeStepIn, user: UserProfile = Depends(require_employee)):
    """Die STEP-Datei eines Teils aus einer Version – für den Dokument-Entwurf, nicht gespeichert."""
    return Response(onshape.step(data.url, data.version, data.part), media_type=stepfile.MIME)
