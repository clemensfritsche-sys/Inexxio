"""Der Verkauf am Artikel – was hinein- und herausgeht (``services/sales``)."""

from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field

_PRICE = "in CHF inkl. MWST, so wie es auf der Website steht, z. B. 35000. Leer = kein Betrag auf der Website."


class SalePlace(BaseModel):
    """Ein Platz auf der Website."""
    key: str = Field(description="Schlüssel des Platzes, z. B. «heukran-bruecke».")
    label: str = Field(description="So heisst der Platz, z. B. «Heukran: Brückenkran».")


class ArticleSaleIn(BaseModel):
    """Platz und Spanne eines Artikels – was fehlt, bleibt."""
    place: Optional[str] = Field(None, max_length=60, description=(
        "Der Platz auf der Website, ein Schlüssel aus «places» dieses Artikels, z. B. «heukran-bruecke»; "
        "leer = nicht auf der Website. Je Platz ein Artikel."))
    price_from: Optional[Decimal] = Field(None, gt=0, max_digits=14, decimal_places=2, description=(
        f"Preis von: der Anfang der Spanne {_PRICE}"))
    price_to: Optional[Decimal] = Field(None, gt=0, max_digits=14, decimal_places=2, description=(
        f"Preis bis: das Ende der Spanne {_PRICE} Höchstens das Vierfache des Anfangs."))


class ArticleSaleOut(BaseModel):
    """Der Verkauf eines Artikels, wie er jetzt steht."""
    place: Optional[str] = Field(description="Der Platz auf der Website; leer = keiner.")
    price_from: Optional[Decimal] = Field(description="Anfang der Preisspanne, CHF inkl. MWST.")
    price_to: Optional[Decimal] = Field(description="Ende der Preisspanne, CHF inkl. MWST.")
    problem: Optional[str] = Field(description="Warum die Website keinen Betrag zeigt; leer = sie zeigt ihn.")
    places: list[SalePlace] = Field(description="Alle Plätze der Website.")


class PublicSpan(BaseModel):
    """Eine Spanne auf der Website."""
    low: Decimal = Field(description="Von, CHF inkl. MWST.")
    high: Decimal = Field(description="Bis, CHF inkl. MWST.")


class PublicPrices(BaseModel):
    """Die Spannen der Website: Platz → Spanne. Was fehlt, hat keinen Betrag."""
    prices: dict[str, PublicSpan] = Field(description="Je Platz der Website seine Spanne.")
