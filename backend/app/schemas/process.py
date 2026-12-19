"""Vorlage, Fassung, Auftrag – was hinein- und herausgeht (``services/templates`` · ``versions`` ·
``orders``; Neubau E2). Jedes Feld sagt selbst, was es braucht (Leitbild «Das Feld erklärt sich»)."""

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

from ..domain import template as tpl
from .common import NamedRef

_NAME = "Der Name der Vorlage, z. B. «Service Regie» (Pflicht, höchstens 200 Zeichen)."
_BRANCH = ("Die Sparte (frei, höchstens 80 Zeichen, z. B. «Service») – der Auftrag übernimmt sie "
           "für die Buchhaltung.")
_NR = "Objektnummer (9-stellig)"


# ─── Hinein ──────────────────────────────────────────────────────────────────────────────

class TemplateIn(BaseModel):
    """Eine Vorlage anlegen – noch ohne Fassung."""
    name: str = Field(min_length=1, max_length=200, description=_NAME)
    branch: Optional[str] = Field(None, max_length=80, description=_BRANCH)


class TemplatePatch(BaseModel):
    """Name oder Sparte einer Vorlage ändern; was fehlt, bleibt."""
    name: Optional[str] = Field(None, min_length=1, max_length=200, description=_NAME)
    branch: Optional[str] = Field(None, max_length=80, description=_BRANCH + " Leer = keine.")


class VersionIn(BaseModel):
    """Die nächste Fassung einer Vorlage freigeben (Tor T1: Grund und keine Lücke)."""
    content: dict[str, Any] = Field(description=tpl.DESCRIPTION)
    reason: str = Field(max_length=2000, description=(
        "Warum diese Fassung (Pflicht, nicht leer, höchstens 2000 Zeichen), z. B. «Erste Fassung» "
        "oder «Rechnung am Schluss statt keine Rechnung»."))


class OrderIn(BaseModel):
    """Einen Auftrag anlegen – Anlegen ist Freigeben (R24)."""
    template: int = Field(description=f"{_NR} der Vorlage, nach der der Auftrag läuft.")
    version: Optional[int] = Field(None, ge=1, description=(
        "Die Fassung n der Vorlage (1, 2, …); leer = die jüngste freigegebene."))
    party: int = Field(description=(
        f"{_NR} der Person, für die der Auftrag ist – immer eine Person, nie eine Firma "
        "(die Firma steht an ihr)."))
    company: Optional[int] = Field(None, description=(
        f"{_NR} der eigenen Gesellschaft, die den Auftrag führt; leer = die Gesellschaft der "
        "handelnden Person (sonst der Betreiber)."))
    title: Optional[str] = Field(None, max_length=200, description=(
        "Der Titel des Auftrags, z. B. «Kran Halle 2 prüfen» (höchstens 200 Zeichen)."))
    branch: Optional[str] = Field(None, max_length=80, description=(
        _BRANCH + " Leer = die Sparte der Vorlage."))
    not_before: Optional[date] = Field(None, description=(
        "Termin am Start: nicht vor diesem Tag (JJJJ-MM-TT)."))
    due: Optional[date] = Field(None, description=(
        "Termin am Schluss: fertig bis zu diesem Tag (JJJJ-MM-TT), nicht vor «nicht vor»."))
    belongs_to: Optional[int] = Field(None, description=(
        f"{_NR} eines anderen Auftrags, zu dem dieser gehört (leer = keiner)."))


class OrderPatch(BaseModel):
    """Titel, Sparte oder Termine eines Auftrags ändern; die Fassung ändert sich nie (R24)."""
    title: Optional[str] = Field(None, max_length=200, description=(
        "Der Titel (höchstens 200 Zeichen); leer = keiner."))
    branch: Optional[str] = Field(None, max_length=80, description=_BRANCH + " Leer = keine.")
    not_before: Optional[date] = Field(None, description=(
        "Termin am Start: nicht vor diesem Tag (JJJJ-MM-TT); null = keiner."))
    due: Optional[date] = Field(None, description=(
        "Termin am Schluss: fertig bis (JJJJ-MM-TT), nicht vor «nicht vor»; null = keiner."))


# ─── Heraus ──────────────────────────────────────────────────────────────────────────────

class VersionOut(BaseModel):
    """Eine freigegebene Fassung – eingefroren."""
    n: int = Field(description="Die Nummer der Fassung je Vorlage (1, 2, …).")
    version_nr: str = Field(description="Nummer mit Fassung, z. B. «100000123-1» (R4).")
    reason: str = Field(description="Warum diese Fassung.")
    released_by: Optional[NamedRef] = Field(None, description="Wer sie freigab.")
    released_at: datetime = Field(description="Wann sie freigegeben wurde (UTC).")
    content: dict[str, Any] = Field(description="Der eingefrorene Inhalt (``domain/template``).")


class TemplateOut(BaseModel):
    """Eine Vorlage mit ihren Fassungen und dem Schloss «Fassung freigeben» (R84)."""
    object_id: int = Field(description=f"{_NR} der Vorlage.")
    name: str = Field(description="Der Name.")
    branch: Optional[str] = Field(None, description="Die Sparte.")
    versions: list[VersionOut] = Field(description="Die Fassungen, die erste zuerst.")
    draft: dict[str, Any] = Field(description=(
        "Wovon der nächste Entwurf ausgeht: der Inhalt der jüngsten Fassung, sonst der leere."))
    gaps: list[str] = Field(description="Die Lücken dieses Entwurfs, je ein Satz (Tor T1).")
    may_release: bool = Field(description="Darf ich eine Fassung freigeben (R23)?")
    release_problem: Optional[str] = Field(None, description=(
        "Warum nicht – der Satz des Schlosses (Recht oder erste Lücke); leer = frei, es fehlt "
        "höchstens der Grund."))
    created_at: datetime = Field(description="Wann angelegt (UTC).")


class OrderOut(BaseModel):
    """Ein Auftrag – nach welcher Fassung, für wen, wer führt ihn, bis wann."""
    object_id: int = Field(description=f"{_NR} des Auftrags.")
    title: Optional[str] = Field(None, description="Der Titel.")
    branch: Optional[str] = Field(None, description="Die Sparte.")
    party: NamedRef = Field(description="Für wen (eine Person).")
    company: NamedRef = Field(description="Die eigene Gesellschaft, die ihn führt.")
    template: NamedRef = Field(description="Die Vorlage.")
    version: int = Field(description="Die Fassung n, nach der er läuft (fest, R24).")
    version_nr: str = Field(description="Vorlage mit Fassung, z. B. «100000123-1» (R4).")
    invoices_at_end: bool = Field(description=(
        "Stellt er am Schluss eine Rechnung (aus der Fassung; Hauptknopf «Rechnung stellen»)?"))
    not_before: Optional[date] = Field(None, description="Termin am Start: nicht vor.")
    due: Optional[date] = Field(None, description="Termin am Schluss: fertig bis.")
    belongs_to: Optional[NamedRef] = Field(None, description="Der Auftrag, zu dem er gehört.")
    created_at: datetime = Field(description="Wann angelegt (= freigegeben, UTC).")
