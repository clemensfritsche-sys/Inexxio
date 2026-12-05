"""►►► **Onshape** – ein Teil in den Artikel-Entwurf übernehmen (``services/onshape``). ◄◄◄
Gelesen wird eine Version; gespeichert wird erst, was die Person im Entwurf freigibt. Danach
schreibt das ERP die Artikelnummer ans Teil."""

from typing import Optional

from sqlalchemy.orm import Session

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from ..core.auth import require_employee
from ..core.database import DB
from ..domain import step as stepfile
from ..models import UserProfile
from ..schemas.onshape import OnshapeLook, OnshapeNumberIn, OnshapeNumberOut, OnshapeStepIn
from ..services import onshape

#: Die Sorte einer DXF-Datei (kein ``image/…`` – sie ist kein Bild für die Vorschau).
DXF = "application/dxf"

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


@router.post("/dxf")
def dxf(data: OnshapeStepIn, user: UserProfile = Depends(require_employee)):
    """Die Abwicklung eines Blechteils als DXF (mm) – für den Dokument-Entwurf, nicht gespeichert."""
    return Response(onshape.dxf(data.url, data.version, data.part), media_type=DXF)


@router.get("/number/{object_id}", response_model=OnshapeNumberOut)
def number_state(object_id: int, db: Session = DB, user: UserProfile = Depends(require_employee)):
    """Steht die Artikelnummer schon am Teil in Onshape?"""
    return OnshapeNumberOut(numbered=onshape.numbered(db, object_id))


@router.post("/number/{object_id}", response_model=OnshapeNumberOut)
def number(object_id: int, data: OnshapeNumberIn, db: Session = DB,
           user: UserProfile = Depends(require_employee)):
    """Die Artikelnummer ans Teil in Onshape schreiben – nach der Freigabe oder «Nochmal»."""
    problem = onshape.number_article(db, object_id, data.url, data.part)
    return OnshapeNumberOut(numbered=problem is None, problem=problem)
