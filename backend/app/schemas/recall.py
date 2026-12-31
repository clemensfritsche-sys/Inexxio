"""Der Rückruf – was hinein- und herausgeht (``services/recall``; R85)."""

from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field

from ..domain import recall as dr
from .common import NamedRef

_NR = "Objektnummer (9-stellig)"


class InformedIn(BaseModel):
    """«Kunde informiert»: ein Mensch hat es ihm gesagt. Gilt für das, was auf der Liste stand."""
    block: str = Field(max_length=40, description="Welche Sperre: `block` aus GET /erp/recalls/{nr}.")
    customer: int = Field(description=f"{_NR} des Kunden, wie ihn die Liste nennt (die Firma, sonst die Person).")
    things: list[int] = Field(max_length=5000, description=(
        f"{_NR}n dessen, wovon er jetzt weiss: `things[].object_id` aus der Liste, die man vor sich hatte. Was inzwischen dazukam, bleibt offen."))
    how: str = Field(max_length=10, description="Wie: " + ", ".join(f"{k} = {w}" for k, w in dr.HOW.items()) + ".")
    note: Optional[str] = Field(None, max_length=dr.NOTE_MAX, description="Eine Notiz, freiwillig, z. B. «Nimmt den Haken heute ausser Betrieb».")


class InformedUndoIn(BaseModel):
    id: int = Field(description="Die Id des «informiert», das ein Vertipper war (`note.id`).")


class RecallClearIn(BaseModel):
    block: str = Field(description="Welche Sperre: `block` des Rückrufs an diesem Stück. Nur diese endet, eine andere bleibt.")
    reason: str = Field(max_length=500, description="Warum es ein Fehlalarm war – steht mit Ihrem Namen im Verlauf.")


class RecallNoteOut(BaseModel):
    id: int
    how: Literal["phone", "mail", "site"]
    note: Optional[str] = None
    at: datetime
    by: Optional[NamedRef] = None


class RecallThing(BaseModel):
    """Was er davon hat."""
    object_id: int = Field(description=f"{_NR} des Stücks, bei Material vor Ort des Auftrags.")
    name: str
    quantity: Optional[Decimal] = Field(None, description="Der Rest darin, wenn es nicht genau 1 ist.")
    unit: str = ""
    order: Optional[NamedRef] = Field(None, description="Der Auftrag, zu dem es gehört: geliefert, verkauft oder noch in Arbeit.")
    informed: bool = Field(description="Weiss er davon? Kam es nach dem «informiert» dazu: nein.")


class RecallCustomer(BaseModel):
    customer: NamedRef
    contact: Optional[NamedRef] = Field(None, description="Wer es dort hat, wenn der Halter eine Firma ist.")
    phone: Optional[str] = None
    things: list[RecallThing]
    informed: bool = Field(description="Er weiss von allem, was er davon hat.")
    note: Optional[RecallNoteOut] = Field(None, description="Das jüngste «informiert».")


class RecallOut(BaseModel):
    """Eine Sperre, von der jemand ausserhalb etwas hat."""
    block: str = Field(description="Die Kennung der Sperre.")
    object_id: int = Field(description=f"{_NR} des gesperrten Stücks bzw. des Artikels der gesperrten Fassung.")
    name: str = Field(description="Was gesperrt ist, z. B. «Kranhaken 5 t, Fassung 1».")
    at: datetime = Field(description="Gesperrt seit (UTC).")
    reason: str
    here: bool = Field(description="Wurde hier gesperrt? Sonst ist dieses Stück nur betroffen, und die Liste nennt nur seinen Kunden.")
    sentence: str = Field(description="«12 Stück sind draussen bei 4 Empfängern.»")
    stand: str = Field(description="«1 von 4 informiert».")
    customers: list[RecallCustomer]
    may_clear: bool = Field(False, description="Hier gegriffen oder verschrottet: der Rückruf lässt sich mit Grund aufheben. Solange das Stück gesperrt ist, "
                                               "hebt man die Sperre auf.")
    clear_problem: Optional[str] = Field(None, description="Warum ich ihn nicht aufheben darf (die zweite Person).")
    inform_problem: Optional[str] = Field(None, description="Warum ich «informiert» nicht setzen darf.")
