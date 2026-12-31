"""Wiederholung, Miete und «Ware fehlt» (Neubau E15, ``services/loops`` · ``supply``)."""

from datetime import date
from typing import Optional

from pydantic import BaseModel, Field

from ..domain import loop as _dl
from .common import NamedRef

_EVERY = ", ".join(f"'{k}' ({w})" for k, w in _dl.EVERY_WORDS.items())
_WHY = Field(min_length=1, max_length=_dl.REASON_MAX, description="Der Grund – steht im Verlauf.")


class LoopIn(BaseModel):
    """**Einen Auftrag wiederholen** – er selbst deckt den ersten Termin ab, jeder weitere wird ein eigener Auftrag, auch wenn der vorige noch offen ist.
    Geht auch ohne Rechnung und Position (Vorlage «Keine Rechnung»): Reinigung, Inventur, eigene Wartung.
    Mit einer Position «Vermietung» (Code `rent`) wird er der Mietvertrag."""

    every: str = Field(max_length=8, description=f"Der Takt: {_EVERY}.")
    first_on: date = Field(description="Der erste Termin: «Erster Termin am» bzw. «Miete ab».")
    until: Optional[date] = Field(None, description=(
        "Das vereinbarte Ende; leer = bis auf Widerruf. Eine Miete endet am letzten Tag eines Zeitraums."))


class LoopReasonIn(BaseModel):
    """Eine Entscheidung an der Wiederholung – mit Grund."""

    reason: str = _WHY


class LoopSkipIn(BaseModel):
    """**Einen Termin auslassen** – immer den nächsten."""

    on: date = Field(description="Der Termin, der ausfällt: der nächste (`next.on`) – sonst abgewiesen.")
    reason: str = _WHY


class LoopEndIn(BaseModel):
    """**Kündigen zum** – was schon angelegt ist, bleibt."""

    on: date = Field(description="Der letzte Tag, frühestens heute; bei einer Miete einer aus `ends`.")
    reason: str = _WHY


class LoopNextOut(BaseModel):
    on: date = Field(description="Der Termin des nächsten Auftrags.")
    create_on: date = Field(description="Wann er entsteht: so früh, wie es üblicherweise dauert; ohne Erfahrung höchstens 30 Tage vorher.")
    sentence: str = Field(description="Wann und warum – ein Satz.")
    missed: bool = Field(description="Ein Mensch entscheidet: nachholen oder auslassen.")
    waiting: bool = Field(description="Heute fehlt noch Ware dafür.")


class LoopRowOut(BaseModel):
    on: date = Field(description="Der Termin bzw. der Beginn der Mietperiode.")
    to: Optional[date] = Field(None, description="Das Ende der Mietperiode.")
    order: Optional[int] = Field(None, description="Der Auftrag; leer = ausgelassen.")
    state: str = Field(description="'open' · 'done' · 'billed' · 'cancelled' · 'skipped'.")
    invoice: Optional[str] = Field(None, description="Die Nummer der gestellten Rechnung.")
    reason: Optional[str] = Field(None, description="Warum ausgelassen oder storniert.")


class LoopDeviceOut(BaseModel):
    piece: NamedRef = Field(description="Das vermietete Gerät (ein Stück).")
    since: date = Field(description="Seit wann es beim Mieter ist.")


class LoopOut(BaseModel):
    """Die Wiederholung eines Auftrags – an jedem Auftrag der Kette dieselbe."""

    root: Optional[int] = Field(None, description="Der erste Auftrag der Kette; leer = er wiederholt sich nicht.")
    rent: bool = Field(description="Eine Miete (eine Position mit dem Code «Vermietung»)?")
    may_start: bool = Field(False, description="Lässt sich jetzt eine Wiederholung beginnen?")
    why: Optional[str] = Field(None, description="Warum nicht – der Satz.")
    every: Optional[str] = Field(None, description=f"Der Takt: {_EVERY}.")
    first_on: Optional[date] = Field(None, description="Der erste Termin.")
    until: Optional[date] = Field(None, description="Das Ende; leer = bis auf Widerruf.")
    reason: Optional[str] = Field(None, description="Der Grund der Kündigung.")
    ended: bool = Field(False, description="Ist sie zu Ende?")
    ends: list[date] = Field(default_factory=list, description="Die nächsten möglichen Enden einer Miete.")
    next: Optional[LoopNextOut] = Field(None, description="Der nächste Auftrag; leer = keiner mehr.")
    later: list[date] = Field(default_factory=list, description="Die Termine nach dem nächsten (höchstens zwei).")
    missed: int = Field(0, description="Wie viele verpasste Termine auf eine Entscheidung warten.")
    rows: list[LoopRowOut] = Field(default_factory=list, description="Die Termine, der jüngste zuerst.")
    devices: list[LoopDeviceOut] = Field(default_factory=list, description="Was gerade beim Mieter ist.")
    stop: Optional[int] = Field(None, description=(
        "Die Mahnstufe, über die zu entscheiden ist: weiterliefern oder kündigen bzw. das Gerät zurückholen."))
    return_due: bool = Field(False, description="Ist die Rückgabe zu vereinbaren (14 Tage vor dem Ende)?")


class OrderedIn(BaseModel):
    """**«Bestellt»** – die Meldung ruht, bis die Ware da sein müsste; die Lieferzeit lernt daraus."""

    quantity: str = Field(max_length=20, description="Die bestellte Menge in der Einheit des Artikels («10», «2.5»).")


class OrderDropIn(BaseModel):
    """**«Kommt nicht mehr»** – was von einem «Bestellt» noch fehlt, ist nicht mehr unterwegs."""

    reason: str = Field(max_length=500, description="Warum der Rest nicht mehr kommt, etwa «nicht mehr lieferbar» oder «vertippt».")


class MissOut(BaseModel):
    short: str = Field(description="Wie viel fehlt.")
    on: date = Field(description="Für welchen Termin.")
    since: Optional[date] = Field(None, description="Bis wann bestellen bzw. produzieren.")
    made: bool = Field(description="Wir machen ihn selbst (sonst bestellen).")
    late: bool = Field(description="Bestellt, aber überfällig.")
    due: bool = Field(description="Ist jetzt etwas zu tun?")
    order: int = Field(description="Der Auftrag, dessen Wiederholung ihn braucht.")
    sentence: str = Field(description="Wie viel, wofür, bis wann und warum – ein Satz.")


class ComingOut(BaseModel):
    id: int = Field(description="Die Nummer dieses «Bestellt» (für «Kommt nicht mehr»).")
    day: date = Field(description="Wann bestellt.")
    quantity: str = Field(description="Wie viel davon noch fehlt.")
    whole: str = Field(description="Wie viel bestellt wurde.")
    expected: date = Field(description="Wann die Ware üblicherweise da ist (ohne Erfahrung nach 30 Tagen).")
    late: bool = Field(description="Überfällig?")


class SupplyOut(BaseModel):
    """Was an einem Artikel zu beschaffen ist – aus den Wiederholungen der nächsten Monate."""

    unit: str = Field(description="Die Einheit des Artikels.")
    lead_days: Optional[int] = Field(None, description="Die gelernte Lieferzeit in Tagen; leer = noch keine Erfahrung.")
    miss: Optional[MissOut] = Field(None, description="Was zuerst fehlt; leer = es reicht.")
    coming: list[ComingOut] = Field(default_factory=list, description="Was bestellt und noch nicht da ist.")
