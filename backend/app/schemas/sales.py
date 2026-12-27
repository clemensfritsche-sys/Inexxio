"""Der Verkauf am Artikel – was hinein- und herausgeht (``services/sales``)."""

from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field

from ..services.sales import Wording, Wordings

_PRICE = "in CHF inkl. MWST, so wie es auf der Website steht, z. B. 35000. Leer = kein Betrag auf der Website."


class SalePlace(BaseModel):
    """Ein Platz auf der Website."""
    key: str = Field(description="Schlüssel des Platzes, z. B. «heukran-bruecke».")
    label: str = Field(description="So heisst der Platz, z. B. «Heukran: Brückenkran».")
    shelf: bool = Field(description="Ein Regal für Teile: trägt viele Artikel, der ganze Inhalt kommt aus dem ERP.")


class ArticleSaleIn(BaseModel):
    """Platz und Spanne eines Artikels – was fehlt, bleibt."""
    place: Optional[str] = Field(None, max_length=60, description=(
        "Der Platz auf der Website, ein Schlüssel aus «places» dieses Artikels, z. B. «heukran-bruecke»; "
        "leer = nicht auf der Website. Je Platz ein Artikel; ein Platz «teile-…» trägt beliebig viele Teile."))
    price_from: Optional[Decimal] = Field(None, gt=0, max_digits=14, decimal_places=2, description=(
        f"Preis von: der Anfang der Spanne, bei einem Teil sein Preis, {_PRICE}"))
    price_to: Optional[Decimal] = Field(None, gt=0, max_digits=14, decimal_places=2, description=(
        f"Preis bis: das Ende der Spanne {_PRICE} Höchstens das Vierfache des Anfangs. Bei einem Teil leer."))
    sentence: Optional[str] = Field(None, max_length=120, description=(
        "Satz: nur bei einem Teil, was es für den Kunden tut, höchstens 120 Zeichen, z. B. «Leitet den Beton aus der Trommel in die Rinne.»"))
    fits: Optional[str] = Field(None, max_length=160, description=(
        "Passt zu: nur bei einem Teil, Marken und Typen, die in jeder Sprache gleich heissen, z. B. «Liebherr HTM 904, Stetter AM 9»."))
    weight_kg: Optional[Decimal] = Field(None, gt=0, max_digits=8, decimal_places=3, description=(
        "Gewicht: ein Stück verpackt in Kilogramm, z. B. 12.5. Mit den Massen ergibt sich der Versand; ohne sie nur «Anfragen»."))
    length_cm: Optional[int] = Field(None, gt=0, le=2000, description="Länge: ein Stück verpackt, in ganzen Zentimetern, z. B. 145.")
    width_cm: Optional[int] = Field(None, gt=0, le=2000, description="Breite: ein Stück verpackt, in ganzen Zentimetern, z. B. 40.")
    height_cm: Optional[int] = Field(None, gt=0, le=2000, description="Höhe: ein Stück verpackt, in ganzen Zentimetern, z. B. 30.")

    price_eur: Optional[Decimal] = Field(None, gt=0, max_digits=14, decimal_places=2, description=(
        "Preis in EUR ohne MWST, nur bei einem Teil mit Preis in CHF, z. B. 210. Er steht für Kunden im Ausland daneben; leer = keiner."))


class ArticleSaleOut(BaseModel):
    """Der Verkauf eines Artikels, wie er jetzt steht."""
    place: Optional[str] = Field(description="Der Platz auf der Website; leer = keiner.")
    price_from: Optional[Decimal] = Field(description="Anfang der Preisspanne, CHF inkl. MWST.")
    price_to: Optional[Decimal] = Field(description="Ende der Preisspanne, CHF inkl. MWST.")
    sentence: Optional[str] = Field(description="Der Satz zum Teil.")
    fits: Optional[str] = Field(description="Wozu das Teil passt.")
    weight_kg: Optional[Decimal] = Field(description="Gewicht eines Stücks, verpackt, in kg.")
    length_cm: Optional[int] = Field(description="Länge verpackt, cm.")
    width_cm: Optional[int] = Field(description="Breite verpackt, cm.")
    height_cm: Optional[int] = Field(description="Höhe verpackt, cm.")
    shipped_as: Optional[str] = Field(description="Wie es versendet wird: «Paket», «Sperrgut» oder «Nur abholen»; leer = Masse fehlen.")
    direct_problem: Optional[str] = Field(description="Warum das Teil nicht direkt bestellbar ist, ohne Schalter und Bestand; leer = es ist es.")
    price_eur: Optional[Decimal] = Field(description="Preis in EUR ohne MWST, für Kunden im Ausland.")
    eur_suggestion: Optional[Decimal] = Field(description="Vorschlag für den Euro-Preis: ohne MWST zum jüngsten Monatskurs.")
    manual: Optional[int] = Field(description="Nummer des Dokuments mit der Anleitung, die der QR am Schild zeigt.")
    model: Optional[str] = Field(description="Die Adresse des 3D-Modells, das die Website zeigt; leer = keines.")
    free: int = Field(description="So viele Stücke sind frei; direkt bestellen geht ab 2.")
    pictures: dict[str, Optional[int]] = Field(description="Je Ansicht (frei, masse, eingebaut) die Nummer des Dokuments.")
    translations: Optional[Wordings] = Field(description="Die übernommenen Übersetzungen des Teils; leer = keine.")
    translated: bool = Field(description="Passen die Übersetzungen zum deutschen Text? Sonst zeigt die Website das Deutsche.")
    problem: Optional[str] = Field(description="Warum die Website den Artikel bzw. den Betrag nicht zeigt; leer = sie zeigt ihn.")
    waiting_for: list[str] = Field(description=(
        "Heukran und Trommel: Plätze, denen noch der Preis fehlt. Erst wenn keiner fehlt, lädt die Website zum Zusammenstellen ein."))
    places: list[SalePlace] = Field(description="Alle Plätze der Website.")


class PublicSpan(BaseModel):
    """Eine Spanne auf der Website."""
    low: Decimal = Field(description="Von, CHF inkl. MWST.")
    high: Decimal = Field(description="Bis, CHF inkl. MWST.")


class PublicPrices(BaseModel):
    """Die Spannen der Website: Platz → Spanne. Was fehlt, hat keinen Betrag."""
    prices: dict[str, PublicSpan] = Field(description="Je Platz der Website seine Spanne.")


class PublicPicture(BaseModel):
    """Ein Bild eines Teils."""
    view: str = Field(description="Die Ansicht: frei, masse oder eingebaut.")
    url: str = Field(description="Die Adresse; «{w}» ist die Breite, 700 oder 1400.")


class PublicPart(BaseModel):
    """Ein Teil auf der Website."""
    number: int = Field(description="Die Artikelnummer.")
    slug: str = Field(description="Der Name in der Adresse der Produktseite.")
    shelf: str = Field(description="Das Regal, z. B. «teile-kran».")
    name: str = Field(description="Der Name in der Sprache der Seite.")
    sentence: str = Field(description="Was es tut; kann leer sein.")
    fits: str = Field(description="Wozu es passt; kann leer sein.")
    price: Optional[Decimal] = Field(description="CHF inkl. MWST; leer = Preis auf Anfrage.")
    price_eur: Optional[Decimal] = Field(None, description="EUR ohne MWST und Einfuhrabgaben, für Kunden im Ausland; leer = keiner.")
    model: Optional[str] = Field(None, description="Das grobe 3D-Modell (GLB); leer = keines.")
    pictures: list[PublicPicture] = Field(description="Die Bilder, das erste ist das Hauptbild.")


class PublicParts(BaseModel):
    """Alle Teile der Website."""
    parts: list[PublicPart] = Field(description="Die Teile, je Regal nach Namen.")


__all__ = ["ArticleSaleIn", "ArticleSaleOut", "PublicPart", "PublicParts", "PublicPicture", "PublicPrices", "PublicSpan",
           "SalePlace", "Wording", "Wordings"]
