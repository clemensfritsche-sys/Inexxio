"""Termine, Woche, Fristen, Kosten und Anlagen (Neubau E14)."""

from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field

from ..domain import assets, planning
from .common import NamedRef


class DateIn(BaseModel):
    """Der Termin eines Schritts – ohne `day` wird er entfernt."""
    day: Optional[date] = Field(None, description="Der Tag, an dem der Schritt geplant ist (JJJJ-MM-TT); leer = kein Termin.")
    until: Optional[date] = Field(None, description=(
        f"Der letzte Tag, wenn es mehrere sind (höchstens {planning.SPAN_MAX} Tage); leer = nur `day`."))
    people: list[int] = Field(default_factory=list, max_length=planning.PEOPLE_MAX, description=(
        "Objektnummern der Personen (Personal), die dafür vorgesehen sind; leer = noch niemand. Nehmen kann die "
        "Aufgabe trotzdem jeder, der sie kann."))
    reason: Optional[str] = Field(None, max_length=planning.REASON_MAX, description=(
        "«Ich muss warten»: worauf, in einem Satz (z. B. «Wind», «Material fehlt»); dann ist `day` der Tag, an dem es "
        "weitergeht (ab morgen). Sperrt nichts, wer den Schritt genommen hat, ist ihn los. Leer = ein gewöhnlicher Termin."))


class StepDateOut(BaseModel):
    step: int = Field(description="Die feste Nummer des Schritts.")
    day: date = Field(description="Der Tag.")
    until: Optional[date] = Field(None, description="Der letzte Tag.")
    people: list[NamedRef] = Field(default_factory=list, description="Wer vorgesehen ist.")
    reason: Optional[str] = Field(None, description="Worauf gewartet wird; leer = ein gewöhnlicher Termin.")
    by: Optional[str] = Field(None, description="Wer den Termin gesetzt hat.")


class WeekItem(BaseModel):
    order: int = Field(description="Die Objektnummer des Auftrags.")
    name: str = Field(description="Der Name des Auftrags.")
    step: int = Field(description="Die feste Nummer des Schritts.")
    what: str = Field(description="Was zu tun ist.")
    who: list[str] = Field(description="Die Fähigkeiten, von denen eine genügt.")
    day: date
    until: Optional[date] = None
    done: bool = Field(description="Ist der Schritt erledigt?")
    reason: Optional[str] = Field(None, description="Worauf gewartet wird; leer = ein gewöhnlicher Termin.")
    people: list[NamedRef] = Field(description="Wer vorgesehen ist; leer = noch niemand.")
    warnings: list[str] = Field(description="Was nicht aufgeht – nur ein Hinweis, gesperrt wird nichts.")


class WeekDay(BaseModel):
    day: date
    items: list[WeekItem]
    absent: list[str] = Field(description="Wer fehlt – nie, warum.")
    due: list[NamedRef] = Field(description="Aufträge, die an diesem Tag fertig sein sollen.")


class WeekOut(BaseModel):
    monday: date
    days: list[WeekDay]


class DeadlineOut(BaseModel):
    """Eine Frist: ein Dokument mit «gültig bis» an einem Stück, einer Person oder einer Firma."""
    document: int = Field(description="Die Objektnummer des Dokuments.")
    name: Optional[str] = None
    art: str
    until: date = Field(description="Gültig bis.")
    since: date = Field(description="Ab wann sie eine Aufgabe ist.")
    state: str = Field(description=(
        "later (noch Zeit), due (fällig), over (abgelaufen), running (ein Auftrag läuft dafür), dropped (nicht mehr "
        "erinnern), ended (das Stück gibt es nicht mehr)."))
    order: Optional[int] = Field(None, description="Der laufende Auftrag dafür.")
    template: Optional[int] = Field(None, description="Die Vorlage für «Starten» (am Artikel).")
    template_name: Optional[str] = None
    replacements: list[NamedRef] = Field(description=(
        "Welche Papiere sie ablösen können: am selben Datensatz, länger gültig, gleiche Art zuoberst."))


class DropDeadlineIn(BaseModel):
    """Eine Frist ist erledigt: abgelöst durch ein neues Papier, oder nicht mehr erinnern mit Grund."""
    document: int = Field(description="Die Objektnummer des Dokuments, an das nicht mehr erinnert wird.")
    by: Optional[int] = Field(None, description=(
        "Abgelöst durch: die Objektnummer des neuen Papiers, eines aus replacements der Frist. Leer: nicht mehr "
        "erinnern, dann mit Grund."))
    reason: Optional[str] = Field(None, max_length=500, description="Der Grund (Pflicht, wenn by leer ist).")


class NextCheckOut(BaseModel):
    """Der Vorschlag für das nächste «gültig bis» eines Stücks."""
    until: Optional[date] = Field(None, description="Der Vorschlag; leer = kein Prüfintervall am Artikel.")
    by: Optional[str] = Field(None, description="months (Monate) oder meter (Zählerstand).")
    at_meter: Optional[Decimal] = Field(None, description="Oder bei diesem Zählerstand.")
    meter: Optional[Decimal] = Field(None, description="Der letzte Zählerstand.")
    meter_day: Optional[date] = None


class InsideOut(BaseModel):
    """Was laut ERP noch in einem Gerät steckt – wählbar beim Ausbau."""
    use: int = Field(description="Die Entnahme – so in `removals[].use` eines Auftrags.")
    piece: NamedRef
    quantity: Decimal = Field(description="Wie viel noch darin steckt.")
    unit: str
    whole: bool = Field(description="Steckt das ganze Stück darin? Dann kommt es mit seiner Nummer zurück.")


class CostGapOut(BaseModel):
    """Eine Lücke in den Kosten: welcher Zeile sie fehlt, und was."""
    line: Literal["price", "material", "labour"]
    text: str


class CostOut(BaseModel):
    """Was ein Auftrag kostet – mit allen, die zu ihm gehören; alles in Franken, netto. Nur der Admin."""
    price: Decimal
    material: Decimal
    outside: Decimal = Field(description="Fremdleistungen.")
    labour: Decimal = Field(description="Stunden × Arbeitssatz.")
    minutes: int
    left: Decimal = Field(description="Was bleibt: Preis − Material − Fremdleistung − Arbeit.")
    per_hour: Optional[Decimal] = Field(None, description="Was je Stunde hereinkommt, bevor die Arbeit bezahlt ist.")
    rate: Optional[Decimal] = Field(None, description="Der Arbeitssatz je Stunde.")
    rate_months: int = Field(description="Aus wie vielen Monaten er gemessen ist.")
    provisional: bool = Field(description="Weniger als zwölf Monate?")
    final: bool = Field(description="Abgeschlossen und verrechnet? Vorher ist es ein Zwischenstand.")
    orders: int = Field(description="Wie viele Aufträge darin stecken.")
    gaps: list[CostGapOut] = Field(description="Was keinen Preis hat – es fehlt in den Kosten.")


class ResultOut(BaseModel):
    """Die gestempelten Stunden der Firma in einem Jahr und der Arbeitssatz. Nur der Admin."""
    year: int
    minutes_orders: int = Field(description="Gestempelte Minuten an Aufträgen.")
    minutes_other: int = Field(description="Gestempelte Minuten ohne Auftrag.")
    rate: Optional[Decimal] = None
    rate_months: int
    provisional: bool


_CLASSES = ", ".join(f"{k} ({c.word}, höchstens {c.rate.normalize():f} %)" for k, c in assets.CLASSES.items())


class AssetIn(BaseModel):
    """Eine Anschaffung oder eine spätere Investition an einem Betriebsmittel."""
    asset_class: str = Field(max_length=16, description=f"Die Klasse: {_CLASSES}.")
    day: date = Field(description=(
        "In Betrieb ab (JJJJ-MM-TT; der Monat zählt ganz) – mit `opening` der Stichtag, der Erste eines Monats."))
    value: Optional[str] = Field(None, max_length=20, description=(
        "Der Anschaffungswert in Franken, netto; leer = der Einstand aus der Lieferantenrechnung des Stücks."))
    rate: Optional[str] = Field(None, max_length=8, description=(
        "Prozent vom Anschaffungswert im Jahr; leer = der höchste Satz der Klasse. Ein tieferer braucht einen Grund."))
    reason: Optional[str] = Field(None, max_length=500, description="Der Grund für einen tieferen Satz.")
    opening: Optional[str] = Field(None, max_length=20, description=(
        "Nur beim Anfangsbestand: der Buchwert am Stichtag aus der letzten Bilanz, in Franken."))
    replaces: Optional[int] = Field(None, description="Der Eintrag, den dieser berichtigt; leer = ein neuer.")


class RetireIn(BaseModel):
    """Der Abgang einer Anlage."""
    day: date = Field(description="Der Tag des Abgangs (JJJJ-MM-TT) – in diesem Monat wird nicht mehr abgeschrieben.")
    proceeds: str = Field(max_length=20, description="Der Nettoerlös in Franken; 0, wenn nichts hereinkam.")
    replaces: Optional[int] = Field(None, description="Der Abgang, den dieser berichtigt; leer = ein neuer.")


class VoidIn(BaseModel):
    reason: str = Field(min_length=1, max_length=500, description="Der Grund.")


class AssetRowOut(BaseModel):
    id: int
    asset_class: str
    word: str
    day: date
    value: Decimal
    rate: Decimal
    opening: Optional[Decimal] = None
    reason: Optional[str] = None


class AssetOut(BaseModel):
    """Die Anlage an einem Stück. Nur der Admin."""
    problem: Optional[str] = Field(None, description="Warum dieses Stück keine Anlage sein kann.")
    proposal: Optional[Decimal] = Field(None, description="Der Einstand aus der Lieferantenrechnung.")
    rows: list[AssetRowOut] = Field(description="Anschaffung und Investitionen, die früheste zuerst.")
    book_value: Optional[Decimal] = None
    month: Optional[Decimal] = Field(None, description="Abschreibung in diesem Monat.")
    until: Optional[date] = Field(None, description="Der letzte Monat der Abschreibung.")
    end: Optional[date] = Field(None, description="Der Tag des Abgangs.")
    out: Optional[int] = Field(None, description="Der Eintrag des Abgangs (leer, wenn verschrottet).")
    proceeds: Optional[Decimal] = None
    result: Optional[Decimal] = Field(None, description="Gewinn oder Verlust beim Abgang.")


class RegisterRow(BaseModel):
    piece: int
    name: str
    word: str
    since: date
    cost: Decimal
    depreciated: Decimal
    book_value: Decimal


class RegisterOut(BaseModel):
    """Das Verzeichnis der Anlagen an einem Stichtag. Nur der Admin."""
    day: date
    rows: list[RegisterRow]
    cost: Decimal
    book_value: Decimal
