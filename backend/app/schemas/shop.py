"""Direkt bestellen: der Schalter, das Versenden am Auftrag und die Bestellung auf der Website (``services/shop`` ·
``shipping`` · ``web_orders``)."""

from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field

from .common import BY_HUMAN

_NR = "9-stellige Objektnummer"


class ShopIn(BaseModel):
    """Direkt bestellen auf der Website einstellen – was fehlt, bleibt."""
    open: Optional[bool] = Field(None, description="Direkt bestellen ein (true) oder aus (false).")
    paused_until: Optional[date] = Field(None, description=(
        "Pausiert bis und mit diesem Tag, z. B. in den Ferien: die Website zeigt «Anfragen» und den Tag; leer = keine Pause."))
    parcel: Optional[Decimal] = Field(None, gt=0, max_digits=8, decimal_places=2, description=(
        "Versand eines Pakets (bis 30 kg und 100 × 60 × 60 cm) in CHF inkl. MWST, z. B. 22.50. Pflicht zum Einschalten."))
    bulky: Optional[Decimal] = Field(None, gt=0, max_digits=8, decimal_places=2, description=(
        "Versand als Sperrgut, je Stück, in CHF inkl. MWST, z. B. 32.50. Pflicht zum Einschalten."))


class ShopOut(BaseModel):
    """Direkt bestellen, wie es jetzt eingestellt ist."""
    company: int = Field(description="Die Gesellschaft, die verkauft (Betreiber der Website).")
    company_name: str = Field(description="Ihr Name.")
    open: bool = Field(description="Ist der Schalter an?")
    paused_until: Optional[date] = Field(description="Pausiert bis und mit diesem Tag.")
    parcel: Optional[Decimal] = Field(description="Versand eines Pakets, CHF inkl. MWST.")
    bulky: Optional[Decimal] = Field(description="Versand als Sperrgut je Stück, CHF inkl. MWST.")
    problem: Optional[str] = Field(description="Warum gerade niemand direkt bestellen kann; leer = es geht.")
    parts: int = Field(description="So viele Teile sind jetzt direkt bestellbar.")
    may_change: bool = Field(description="Darf die Person es ändern (nur der Admin)?")


class ShipPieceIn(BaseModel):
    """Ein gescanntes Stück."""
    piece: int = Field(ge=100_000_001, le=999_999_999, description=f"{_NR} des Stücks, das hinausgeht.")
    scanned: bool = Field(False, description="Das Stück wurde eben gescannt (true) – sonst braucht ein Stück mit "
                                             "Rückverfolgung einen Grund.")
    reason: Optional[str] = Field(None, max_length=500, description="Warum ohne Scan (höchstens 500 Zeichen).")
    risk: Optional[str] = Field(None, max_length=500, json_schema_extra=BY_HUMAN, description=(
        "Warum es ohne gute Prüfung trotzdem hinausgeht (höchstens 500 Zeichen). Nur nötig, wenn darin etwas Sicherheitsrelevantes "
        "steckt, das nicht gut geprüft ist; der Satz der Abweisung sagt es."))


class ShipIn(BaseModel):
    """«Versendet» – alles in einem Zug."""
    pieces: list[ShipPieceIn] = Field(min_length=1, max_length=100, description="Jedes Stück, das hinausgeht – genau so viele, wie bestellt sind.")
    tracking: Optional[str] = Field(None, max_length=60, description=(
        "Die Sendungsnummer der Post, z. B. 99.00.123456.12345678; leer = keine. Der Kunde erhält sie per E-Mail."))
    expected: Optional[str] = Field(None, max_length=20, description=(
        "Der Betrag der Rechnung, den die Person am Knopf sah («540.50»): stimmt er nicht mehr, wird nichts gestellt. "
        "Pflicht, wer Rechnungen freigeben darf."))


class ShipLine(BaseModel):
    """Eine Position, die hinausgeht."""
    article: int = Field(description="Die Artikelnummer.")
    name: str = Field(description="Der Name des Artikels.")
    count: int = Field(description="So viele Stücke.")
    pieces: list[int] = Field(description="Die gegriffenen Stücke (Nummern).")


class ShipOut(BaseModel):
    """Der Versand eines Auftrags."""
    applies: bool = Field(description="Gibt es hier «Versendet»? Nur, wenn die Vorlage keine Schritte hat, mit Ware aus Artikeln und vor der Rechnung.")
    lines: list[ShipLine] = Field(description="Was hinausgeht.")
    problem: Optional[str] = Field(description="Warum es (noch) nicht geht; leer = es geht.")
    pickup: bool = Field(description="Der Kunde holt ab.")
    ready: bool = Field(description="Der Kunde weiss schon, dass es bereitliegt.")
    told: Optional[str] = Field(description="Der Kunde hat «bereit» erhalten, und danach kam ein Schritt dazu: jemand soll ihm Bescheid geben.")
    working: bool = Field(description="Ein Schritt dazu ist noch offen; danach geht es mit «Versendet» weiter.")
    gross: str = Field(description="Der Betrag der Rechnung inkl. MWST.")
    currency: str = Field(description="Ihre Währung.")
    issues: bool = Field(description="Gibt die Person mit dem Knopf auch die Rechnung frei?")
    address: list[str] = Field(description="Wohin: Name und Lieferadresse, Zeile für Zeile.")
    hint: Optional[str] = Field(description="Was beim Versand zu beachten ist (Haftung der Post).")
    tracking: Optional[str] = Field(description="Die Sendungsnummer, wenn versendet.")
    tracking_url: Optional[str] = Field(description="Die Seite der Post dazu.")
    web: bool = Field(description="Auf der Website bestellt und bezahlt.")


class BuyIn(BaseModel):
    """«Bestellen» auf der Website."""
    article: int = Field(ge=100_000_001, le=999_999_999, description=f"{_NR} des Teils.")
    count: int = Field(1, ge=1, le=100, description="So viele Stücke.")
    pickup: bool = Field(False, description="Abholen (true) statt senden.")
    total: Decimal = Field(gt=0, max_digits=14, decimal_places=2, description=(
        "Das Total in CHF inkl. MWST und Versand, das die Seite zeigte – stimmt es nicht mehr, wird abgewiesen."))
    lang: str = Field("de", max_length=2, description="Die Sprache der Seite: de, fr, en oder it.")
    device: Optional[str] = Field(None, max_length=20, description=(
        "Für welches Gerät: Nummer und Code vom Schild, z. B. «100000825-K7M2Q9»; leer = keines."))
    before: Optional[str] = Field(None, max_length=64, description="Der Schlüssel der vorigen Bestellung im selben Fenster: ihr Zahlfeld geht zu.")


class BuyOut(BaseModel):
    """Womit die Seite das Zahlfeld öffnet."""
    token: str = Field(description="Der Schlüssel der Bestellung.")
    client_secret: str = Field(description="Für das Zahlfeld.")
    publishable_key: str = Field(description="Der öffentliche Schlüssel des Zahlungsdienstes.")


class PartStock(BaseModel):
    """Was ein Teil jetzt gerade kostet und ob es frei ist – frisch, nicht zwischengespeichert."""
    most: int = Field(description="So viele kann man direkt bestellen; 0 = nur «Anfragen».")
    price: Optional[Decimal] = Field(description="Preis je Stück, CHF inkl. MWST.")
    shipping: list[Decimal] = Field(description="Der Versand für 1, 2, 3 … Stück; leer = nur abholen.")
    paused_until: Optional[date] = Field(description="Bestellen ist pausiert bis und mit diesem Tag.")


class WebPaper(BaseModel):
    """Ein Papier zur Bestellung."""
    word: str = Field(description="Was es ist, in der Sprache der Bestellung.")
    number: str = Field(description="Seine Nummer.")
    url: str = Field(description="Wo es sich öffnet.")


class WebOrderOut(BaseModel):
    """«Ihre Bestellung»."""
    state: Literal["open", "ordered", "ready", "shipped", "picked", "cancelled"] = Field(description=(
        "open nicht bezahlt, ordered bestellt, ready liegt bereit, shipped unterwegs, picked abgeholt, cancelled storniert."))
    number: Optional[str] = Field(description="Die Nummer der Bestellung (unser Auftrag).")
    article: int = Field(description="Die Artikelnummer.")
    name: str = Field(description="Der Name des Teils.")
    count: int = Field(description="So viele Stücke.")
    price: Decimal = Field(description="Je Stück, CHF inkl. MWST.")
    shipping: Decimal = Field(description="Versand, CHF inkl. MWST.")
    total: Decimal = Field(description="Zusammen, CHF inkl. MWST.")
    pickup: bool = Field(description="Wird abgeholt.")
    day: Optional[date] = Field(description="Spätestens dann ist sie versandbereit.")
    short: bool = Field(description="Das letzte Stück ging gerade weg.")
    tracking: Optional[str] = Field(description="Die Sendungsnummer.")
    tracking_url: Optional[str] = Field(description="Die Seite der Post dazu.")
    may_cancel: bool = Field(description="Lässt sie sich noch stornieren?")
    papers: list[WebPaper] = Field(description="Quittung, Rechnung, Lieferschein.")


class ArriveOut(BaseModel):
    """Zurück vom Zahlfeld."""
    state: Literal["open", "pending", "paid"] = Field(description="open nicht bezahlt, pending Geld unterwegs, paid bestellt.")
    order: WebOrderOut = Field(description="Die Bestellung.")
