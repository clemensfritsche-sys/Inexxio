"""Die Schritte eines Auftrags, «Jetzt» und die Stunden (Neubau E10a, ``services/steps`` · ``now`` · ``task_time``)."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

_NR = "9-stellige Objektnummer"


class DoneIn(BaseModel):
    """«‹Schritt› erledigen» an einem Stück (oder am Auftrag ohne Stück)."""
    piece: Optional[int] = Field(None, description=(
        f"{_NR} des Stücks, an dem der Schritt erledigt ist – leer nur an einem Auftrag ohne Stücke."))
    scanned: bool = Field(False, description=(
        "Das Stück wurde eben gescannt (true). Ohne Scan nachgetragen braucht ein Stück mit Rückverfolgung "
        "«einzeln» oder «Los» einen Grund."))
    reason: Optional[str] = Field(None, max_length=2000, description=(
        "Warum ohne Scan (höchstens 2000 Zeichen) – nur nötig, wenn nicht gescannt."))


class SkipIn(BaseModel):
    """«Nicht nötig» an einem «manchmal»-Schritt – für alle Stücke, die ihn noch nicht erledigt haben."""
    reason: str = Field(min_length=1, max_length=2000, description=(
        "Warum der Schritt nicht nötig ist (höchstens 2000 Zeichen), z. B. «Kein Rost am Träger»."))


class UndoIn(BaseModel):
    """Eine Tatsache zurücknehmen – wer es eben selbst tat, ohne Grund; sonst mit Grund."""
    reason: Optional[str] = Field(None, max_length=2000, description=(
        "Warum zurücknehmen (höchstens 2000 Zeichen) – leer nur gleich nach dem eigenen Tipp."))


class UnitOut(BaseModel):
    """Ein Stück am Schritt – ``piece`` leer: der Auftrag ohne Stück."""
    piece: Optional[int] = None
    #: ``done`` · ``skipped`` · ``next`` · ``later`` (``domain/steps.STATES``).
    state: str


class StepTaskOut(BaseModel):
    """Die Aufgabe an einem Schritt – wer dran ist."""
    key: str
    holder: Optional[int] = None
    holder_name: Optional[str] = None
    mine: bool = False
    #: Frei, und ich darf und kann sie – «Nehmen».
    offered: bool = False


class OrderStepOut(BaseModel):
    n: int
    what: str
    text: Optional[str] = None
    who: list[str]
    #: Ein Schlüssel aus ``domain/template.WHERE`` – das Wort zeigt die Oberfläche (``TEMPLATE_WORDS``).
    where: Optional[Literal["here", "customer", "away"]] = None
    sometimes: Optional[bool] = None
    documents: list[int] = []
    units: list[UnitOut]
    #: Die Aufgabe, solange ein Stück daran steht und das Tor T2 offen ist.
    task: Optional[StepTaskOut] = None
    may_skip: bool = False


class FactOut(BaseModel):
    """Eine Zeile im Protokoll – wer, wann, woran, mit oder ohne Scan, Grund."""
    id: int
    step: int
    what: str
    piece: Optional[int] = None
    kind: str
    scanned: bool
    reason: Optional[str] = None
    by: Optional[str] = None
    mine: bool = False
    at: datetime
    #: Zurücknehmbar (noch gültig, nichts danach erledigt).
    may_undo: bool = False
    #: Zurücknehmen braucht einen Grund (nicht eben selbst getan).
    undo_needs_reason: bool = True
    #: Zurückgenommen von wem und warum (nur an der aufgehobenen Tatsache).
    undone_by: Optional[str] = None
    undone_reason: Optional[str] = None


class PieceUnitOut(BaseModel):
    """Ein Stück im Auftrag – mit Rückverfolgung (``single`` · ``lot`` · ``none``) für «ohne Scan»."""
    object_id: int
    article: int
    version: int
    trace: Optional[str] = None


class HoursOut(BaseModel):
    person: int
    name: str
    minutes: int


class StepsOut(BaseModel):
    """►►► **Der Ablauf eines Auftrags** – je Schritt der Stand je Stück, die Aufgabe, das Protokoll, die Stunden. ◄◄◄"""
    #: Womit die Vorlage beginnt: ``none`` · ``new`` · ``existing``.
    start: str
    steps: list[OrderStepOut]
    pieces: list[PieceUnitOut]
    facts: list[FactOut]
    finished: bool
    done: int
    total: int
    #: Der Satz von T2 (oder «Storniert am …»), solange nichts getan werden kann.
    lock: Optional[str] = None
    #: Stunden je Person an diesem Auftrag – der Admin sieht alle, sonst nur die eigenen.
    hours: list[HoursOut] = []


class NowTaskOut(BaseModel):
    """Eine Aufgabe in «Jetzt» – kein Knopf: «Nehmen» steht am Datensatz (R78)."""
    key: str
    object_id: int
    part: str
    type: Optional[str] = None
    name: Optional[str] = None
    since: datetime
    #: Am Schritt: was zu tun ist und wie weit der Auftrag ist.
    what: Optional[str] = None
    count: Optional[str] = None
    #: So viele Aufgaben stehen an dieser Stelle (dieselbe Zeile, B27).
    n: int = 1


class NowOut(BaseModel):
    """►►► **«Jetzt»** – meine Aufgabe, die nächsten drei, die ich nehmen kann, meine laufenden Aufträge. ◄◄◄"""
    mine: Optional[NowTaskOut] = None
    next: list[NowTaskOut]
    orders: list[NowTaskOut]


class OrderHoursOut(BaseModel):
    """Stunden einer Person in einem Monat je Auftrag – ``object_id`` leer: ohne Aufgabe."""
    object_id: Optional[int] = None
    name: Optional[str] = None
    minutes: int
