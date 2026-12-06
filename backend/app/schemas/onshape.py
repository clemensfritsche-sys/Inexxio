"""Onshape – was ein Part Studio hergibt (``services/onshape``)."""

from typing import Optional

from pydantic import BaseModel, Field


class OnshapeVersion(BaseModel):
    id: str
    name: str
    at: Optional[str] = None


class OnshapePart(BaseModel):
    id: str = Field(description="Kennung des Teils in Onshape.")
    name: str
    number: Optional[str] = Field(None, description="Teilenummer in Onshape, falls gesetzt.")
    material: Optional[str] = None
    size: list[float] = Field(description="Hüllmass x, y, z in mm.")
    mass_kg: Optional[float] = Field(None, description="Gewicht in kg – nur mit Material in Onshape.")


class OnshapeLook(BaseModel):
    document: str
    element: str
    versions: list[OnshapeVersion]
    version: str = Field(description="Die gelesene Version (ohne Wahl die neueste).")
    parts: list[OnshapePart]


class OnshapeStepIn(BaseModel):
    url: str = Field(max_length=500, description="Link des Part Studios in Onshape.")
    version: str = Field(max_length=24, description="Kennung der Version.")
    part: str = Field(max_length=40, description="Kennung des Teils.")


class OnshapeNumberIn(BaseModel):
    url: Optional[str] = Field(None, max_length=500,
                               description="Link des Part Studios – leer = die festgehaltene Verbindung (Nochmal).")
    part: Optional[str] = Field(None, max_length=40, description="Kennung des Teils in Onshape.")
    version: Optional[str] = Field(None, max_length=24,
                                   description="Die Version, aus der der Artikel übernommen wurde.")


class OnshapeNumberOut(BaseModel):
    numbered: Optional[bool] = Field(description="Steht die Artikelnummer am Teil? Leer: nicht aus Onshape.")
    problem: Optional[str] = Field(None, description="Warum Onshape die Nummer nicht nahm.")
    open: Optional[str] = Field(None, description="«In Onshape öffnen» – genau die übernommene Version.")
