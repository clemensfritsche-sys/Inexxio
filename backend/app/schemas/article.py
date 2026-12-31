"""Der Artikel und seine Fassung – was hinein- und herausgeht (``services/articles``; Neubau E8). Jedes Feld sagt
selbst, was es braucht (Leitbild «Das Feld erklärt sich»)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from ..domain import article as art
from ..domain.money import UNITS
from .common import NamedRef

_NR = "Objektnummer (9-stellig)"
_NAME = "Der Name des Artikels, z. B. «Konsole Heckkran» (Pflicht, höchstens 200 Zeichen)."


def _words(table: dict[str, str]) -> str:
    return ", ".join(f"{k} = {w}" for k, w in table.items())


CONTENT = (
    "Der Inhalt der Fassung als Objekt mit genau diesen Teilen: "
    f"unit (Einheit: {', '.join(UNITS)}; Vorgabe Stk), "
    f"trace (Rückverfolgung: {_words(art.TRACE)} – Pflichtwahl ohne Vorbelegung), "
    "safety (sicherheitsrelevant: true oder false – Pflichtwahl ohne Vorbelegung), "
    "asset (Betriebsmittel: true = wir nutzen oder vermieten es selbst, nie verkauft, nie verbraucht; Vorgabe false), "
    f"maturity (Reifegrad: {_words(art.MATURITY)} – Pflichtwahl ohne Vorbelegung), "
    f"spec (die Spezifikation als Liste von Merkmalen, je Merkmal ein kurzer Text bis {art.TAG_MAX} Zeichen, höchstens "
    f"{art.TAGS_MAX}, keines doppelt – z. B. [\"S355\", \"verzinkt\", \"Blech 5 mm\"]; nie ein Text mit Kommas), "
    "hs_code (Zolltarifnummer, 6 bis 8 Ziffern, z. B. 8431.49), origin (Ursprungsland ISO-2, z. B. CH), "
    "onshape (das Teil in Onshape: url, version, part – dazu document, version_name, part_name zum Lesen), "
    f"step (das 3D-Modell: Objektnummer eines Dokuments, eine STEP-Datei – Pflicht bei {', '.join(sorted(art.BODY_UNITS))} "
    "und sobald onshape steht; die Masse gehören in diese Datei; «STEP holen» legt sie aus Onshape an), "
    "files (weitere Unterlagen, freiwillig: Liste von {doc, role, note} – doc = Objektnummer des Dokuments, "
    f"role = {_words(art.ROLES)} (drawing nur PDF, cut nur DXF, other jede Datei, z. B. ein Fräsprogramm oder die "
    f"CAD-Quelldatei), note = Bezeichnung bis {art.NOTE_MAX} Zeichen, z. B. «S355, 8 mm, 2 Stk» – Pflicht bei other und "
    "ab zwei cut), "
    "conformity (Richtlinien und Normen als Liste, je eine Zeile, z. B. «EN ISO 12100:2010»). "
    'Beispiel: {"unit": "Stk", "trace": "single", "safety": true, "asset": false, "maturity": "series", '
    '"spec": ["S355", "verzinkt"]}.')


class ArticleIn(BaseModel):
    """Einen Artikel anlegen – noch ohne Fassung."""
    name: str = Field(min_length=1, max_length=200, description=_NAME)


class ArticlePatch(BaseModel):
    """Was am Artikel ohne Fassung steht – was fehlt, bleibt."""
    name: Optional[str] = Field(None, min_length=1, max_length=200, description=(
        _NAME + " Nur vor der ersten Fassung – danach ändert ihn nur eine neue Fassung (`name` beim Freigeben)."))
    min_stock: Optional[Decimal] = Field(None, ge=0, max_digits=14, decimal_places=3, description=(
        "Mindestbestand in der Einheit des Artikels (ab 0); leer = keiner."))
    check_months: Optional[int] = Field(None, ge=1, le=240, description="Prüfintervall in Monaten (1–240); leer = keins.")
    check_meter: Optional[int] = Field(None, ge=1, le=1_000_000, description=(
        "Prüfintervall am Zähler (Betriebsstunden, Kilometer; 1–1'000'000) – mit den Monaten gilt das frühere; "
        "leer = keins."))
    deadline_template: Optional[int] = Field(None, description=(
        f"{_NR} der Vorlage, mit der «Starten» an einer Frist eines Stücks den Auftrag öffnet; leer = keine."))
    deadline_lead_days: Optional[int] = Field(None, ge=0, le=365, description=(
        "Wie viele Tage vor «gültig bis» sich eine Frist an einem Stück meldet (0–365); leer = 30."))
    warranty_months: Optional[int] = Field(None, ge=1, le=240, description=(
        "Garantie in Monaten (1–240) – freiwillig, ZUSÄTZLICH zur gesetzlichen Gewährleistung (die gilt immer, "
        "domain/warranty); gerechnet ab Lieferung bzw. Abnahme. Leer = keine Garantie, nur die Gewährleistung."))


class ChangeIn(BaseModel):
    """Der Wechsel zur nächsten Fassung (ab der zweiten Pflicht, R20)."""
    interchangeable: Optional[Literal["yes", "no"]] = Field(None, description=(
        "«Passt das neue Teil überall, wo das alte hinging?» – " + _words(art.INTERCHANGE)
        + ". Ab der zweiten Fassung Pflicht ohne Vorbelegung; no ergibt einen neuen Artikel, yes die nächste "
        "Fassung. Im Zweifel no."))
    previous: Optional[Literal["use_up", "blocked"]] = Field(None, description=(
        "Nur bei yes: was mit der Vorfassung geschieht – use_up = aufbrauchen (bis kein Stück mehr da ist; mit "
        "`use_up_until` spätestens bis zu diesem Tag), blocked = gesperrt."))
    use_up_until: Optional[date] = Field(None, description=(
        "Bei use_up freiwillig: spätestens bis zu diesem Tag (JJJJ-MM-TT, ab heute); leer = bis kein Stück mehr da ist."))
    use_up_order: Optional[int] = Field(None, ge=100_000_001, le=999_999_999, description=(
        "Bei use_up freiwillig: die Objektnummer eines laufenden Auftrags – die Vorfassung gilt, bis er fertig ist "
        "(jeder Schritt jedes Stücks erledigt oder nicht nötig), dann «aufgebraucht». Mit `use_up_until` endet sie, "
        "was zuerst kommt."))
    kept: list[int] = Field([], max_length=art.FILES_MAX, description=(
        "«Gilt weiter»: die Objektnummern der Unterlagen aus `files`, die auch zum neuen 3D-Modell passen. Pflicht für jede "
        "Datei der Vorfassung, sobald `step` ein anderes Modell nennt – nur nennen, was ein Mensch geprüft hat."))


class ArticleVersionIn(ChangeIn):
    """Die nächste Fassung eines Artikels freigeben (Tor T1: Grund und keine Lücke)."""
    content: dict[str, Any] = Field(description=CONTENT)
    name: Optional[str] = Field(None, max_length=200, description=(
        "Der Name, den der Artikel mit dieser Fassung trägt (höchstens 200 Zeichen); leer = der bisherige."))
    reason: str = Field(max_length=2000, description=(
        "Warum diese Fassung (Pflicht, nicht leer, höchstens 2000 Zeichen), z. B. «Erste Fassung» oder «Blech 6 statt "
        "5 mm»."))


class ArticleCheckIn(ArticleVersionIn):
    """Dasselbe wie das Freigeben – nur geprüft, nichts gespeichert."""
    reason: str = Field("", max_length=2000, description="Der Grund, so weit getippt (darf hier leer sein).")


class StepIn(BaseModel):
    """Den STEP-Abzug eines Teils aus Onshape holen."""
    url: str = Field(max_length=500, description="Link des Part Studios in Onshape.")
    version: str = Field(max_length=24, description="Die Version in Onshape (Kennung, 24 Zeichen).")
    part: str = Field(max_length=64, description="Die Kennung des Teils im Part Studio.")
    name: Optional[str] = Field(None, max_length=150, description="Der Name des Teils – wird der Name des Dokuments.")


# ─── Heraus ────────────────────────────────────────────────────────────────────────────────────────

class ArticleFileOut(BaseModel):
    """Eine weitere Unterlage einer Fassung – geöffnet über ``GET /erp/documents/{nr}``."""
    document: NamedRef
    role: str = Field(description=_words(art.ROLES))
    note: Optional[str] = Field(None, description="Die Bezeichnung, z. B. «S355, 8 mm, 2 Stk».")


class ArticleVersionOut(BaseModel):
    n: int = Field(description="Die Fassung n (1, 2, …).")
    version_nr: str = Field(description="Nummer mit Fassung, z. B. «100000245-2» (R4).")
    name: str = Field(description="Der Name mit dieser Fassung.")
    reason: str = Field(description="Warum diese Fassung.")
    released_by: Optional[NamedRef] = Field(None, description="Wer freigab.")
    released_at: datetime = Field(description="Wann (UTC).")
    content: dict[str, Any] = Field(description="Der eingefrorene Inhalt, ab der zweiten mit `change`.")
    state: str = Field(description="gültig, wartet, aufbrauchen, gesperrt, nie gültig – " + _words(art.STATES))
    until: Optional[date] = Field(None, description="Bei aufbrauchen: spätestens bis zu diesem Tag; leer = bis kein Stück mehr da ist.")
    until_order: Optional[int] = Field(None, description="Bei aufbrauchen: bis dieser Auftrag fertig ist (Objektnummer).")
    onshape: Optional[str] = Field(None, description=(
        "Was mit der Nummer in Onshape geschah: written = geschrieben, failed = nicht geschrieben (Grund in "
        "`onshape_note`), leer = kein Teil aus Onshape oder noch unterwegs."))
    onshape_note: Optional[str] = Field(None, description="Der Satz dazu – bei failed der Grund.")
    may_rewrite: bool = Field(False, description="Kann ich die Nummer noch einmal nach Onshape schreiben?")
    confirmed_by: Optional[NamedRef] = Field(None, description="Die zweite Person, die bestätigte (T9).")
    may_confirm: bool = Field(False, description="Kann ich diese Fassung als zweite Person bestätigen?")
    confirm_problem: Optional[str] = Field(None, description="Warum nicht – nur an einer wartenden Fassung.")
    step: Optional[NamedRef] = Field(None, description="Das 3D-Modell dieser Fassung (Dokument, STEP).")
    files: list[ArticleFileOut] = Field([], description="Die weiteren Unterlagen dieser Fassung.")
    may_package: bool = Field(False, description="Gibt es das Paket für den Lieferanten (ZIP)?")


class ArticleOut(BaseModel):
    """Ein Artikel mit seinen Fassungen, dem Entwurf, was ohne Fassung an ihm steht, und dem Schloss «Freigeben»."""
    object_id: int = Field(description=f"{_NR} des Artikels.")
    name: str = Field(description="Der Name – der seiner jüngsten Fassung, ohne Fassung der des Entwurfs.")
    version_nr: Optional[str] = Field(None, description="Die gültige Fassung, z. B. «100000245-2»; leer = keine.")
    rename_problem: Optional[str] = Field(None, description="Warum sich der Name nicht frei ändern lässt.")
    versions: list[ArticleVersionOut] = Field(description="Die Fassungen, die erste zuerst.")
    draft: dict[str, Any] = Field(description="Wovon der nächste Entwurf ausgeht.")
    may_release: bool = Field(description="Darf ich eine Fassung freigeben (R23)?")
    release_problem: Optional[str] = Field(None, description="Warum nicht – Recht oder «ersetzt durch».")
    replaces: Optional[NamedRef] = Field(None, description="Den Artikel, den dieser ersetzt (R20).")
    replaced_by: Optional[NamedRef] = Field(None, description="«Ersetzt durch» – der Nachfolger.")
    min_stock: Optional[Decimal] = None
    check_months: Optional[int] = None
    check_meter: Optional[int] = Field(None, description="Prüfintervall am Zähler (Betriebsstunden, Kilometer).")
    deadline_template: Optional[NamedRef] = Field(None, description="Die Vorlage für «Starten» an einer Frist.")
    deadline_lead_days: Optional[int] = Field(None, description="Vorlauf einer Frist in Tagen; leer = 30.")
    warranty_months: Optional[int] = None
    created_at: datetime


class DiffOut(BaseModel):
    field: str
    word: str = Field(description="Das Wort des Teils, z. B. «Rückverfolgung».")
    old: Optional[str] = None
    new: Optional[str] = None
    kind: Literal["new", "gone", "changed"]


class GapOut(BaseModel):
    field: str
    sentence: str


class ArticleCheckOut(BaseModel):
    """Was «Fassung freigeben» mit diesem Entwurf täte – nichts gespeichert."""
    gaps: list[GapOut] = Field(description="Die Lücken (T1), je Feld ein Satz.")
    diff: list[DiffOut] = Field(description="Was sich gegenüber der jüngsten Fassung ändert.")
    asks_change: bool = Field(description="Wird «austauschbar?» gefragt (ab der zweiten Fassung)?")
    new_number: bool = Field(description="Ergibt der Entwurf einen neuen Artikel (Nein/Unsicher)?")
    needs_second: bool = Field(description="Gilt die Fassung erst nach einer zweiten Person (T9)?")
    stale: list[int] = Field([], description=(
        "Das 3D-Modell ist neu: diese Unterlagen der Vorfassung brauchen «gilt weiter» (`kept`) oder eine neue Datei."))
    problem: Optional[str] = Field(None, description="Der erste Satz, der die Freigabe anhält; leer = frei.")
    problem_field: Optional[str] = Field(None, description="Das Feld dieses Satzes.")
    recall: Optional[str] = Field(None, description="Wird die bisherige Fassung gesperrt: wie viele draussen sind und zurückgerufen werden; leer = keine.")


class StepOut(BaseModel):
    document: NamedRef = Field(description="Das Dokument «3D-Modell» am Artikel – seine Nummer gehört in `step`.")
