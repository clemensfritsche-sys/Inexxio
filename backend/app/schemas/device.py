"""Die Geräteseite – was der QR am Schild zeigt (``services/device``)."""

from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field


class DevicePaper(BaseModel):
    """Ein Papier zum Gerät."""
    key: Literal["manual", "conformity"] = Field(description="manual Anleitung, conformity Konformitätserklärung.")
    url: str = Field(description="Wo es sich öffnet.")


class DevicePart(BaseModel):
    """Ein Teil zu diesem Gerät, das die Website zeigt."""
    number: int = Field(description="Die Artikelnummer.")
    slug: str = Field(description="Der Name in der Adresse seiner Seite.")
    name: str = Field(description="Der Name in der Sprache der Seite.")
    sentence: str = Field(description="Was es tut; kann leer sein.")
    price: Optional[Decimal] = Field(description="CHF inkl. MWST; leer = Preis auf Anfrage.")
    picture: str = Field(description="Das Bild; «{w}» ist die Breite, 700 oder 1400.")


class DeviceOut(BaseModel):
    """Ein Gerät, wie es jeder sieht, der Nummer und Code vom Schild liest – nie mit Kunde, Standort oder Verlauf."""
    number: int = Field(description="Die Nummer des Stücks, zugleich seine Seriennummer.")
    code: str = Field(description="Die sechs Zeichen, so geschrieben wie am Schild.")
    name: str = Field(description="Der Typ (Name des Artikels) in der Sprache der Seite.")
    year: Optional[int] = Field(description="Baujahr, wenn es in der Mappe steht.")
    capacity_kg: Optional[str] = Field(description="Tragfähigkeit in kg, wenn sie in der Mappe steht, z. B. «1'000».")
    scrapped: bool = Field(description="Ausser Betrieb genommen (verschrottet).")
    picture: Optional[str] = Field(description="Das Bild; «{w}» ist die Breite, 700 oder 1400.")
    model: Optional[str] = Field(description="Das grobe 3D-Modell (GLB).")
    papers: list[DevicePaper] = Field(description="Anleitung und Konformitätserklärung, soweit vorhanden.")
    parts: list[DevicePart] = Field(description="Die Teile zu diesem Gerät, die häufigsten zuerst.")
