"""►►► **Wie ein Auftrag dasteht – ein eigener Katalog.** ◄◄◄ Abgeleitet, nie gespeichert (``services/order_status``);
gezeigt wird nur, was vom Laufen abweicht: ein laufender Auftrag hat kein Etikett; «Angefragt» heisst er, solange die
Zusage zu seiner Offerte fehlt. Generiert nach
``frontend/src/lib/status-catalog.ts`` (``scripts/dump_statuses``)."""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from .document_states import State

STORNIERT = "storniert"
ANGEFRAGT = "angefragt"
RECHNUNG_OFFEN = "rechnung_offen"
ZAHLUNG_OFFEN = "zahlung_offen"
ABGESCHLOSSEN = "abgeschlossen"

#: **Die eine Liste.** Reihenfolge = Anzeige-Reihenfolge.
CATALOG: tuple[State, ...] = (
    State(ANGEFRAGT, "Angefragt", "pending"),
    State(RECHNUNG_OFFEN, "Fertig, Rechnung offen", "pending"),
    State(ZAHLUNG_OFFEN, "Fertig, Zahlung offen", "pending"),
    State(ABGESCHLOSSEN, "Abgeschlossen", "closed"),
    State(STORNIERT, "Storniert", "closed"),
)


def word(key: Optional[str]) -> str:
    """Wie er dasteht, in Worten – ein laufender Auftrag hat keinen Schlüssel."""
    return next((s.label for s in CATALOG if s.value == key), "Läuft")


def ended(key: Optional[str]) -> bool:
    """Ist er zu Ende – storniert oder die Arbeit fertig? «Angefragt» ist wie «läuft» kein Ende."""
    return key is not None and key != ANGEFRAGT


def state(*, cancelled: bool, done: bool, agreed: bool = True, to_bill: bool, open_amount: Decimal, tolerance: Decimal) -> Optional[str]:
    """►► **Der Zustand** – ``None``, solange der Auftrag läuft. ◄◄ ``done``: Schritte und Schluss sind fertig;
    ``agreed``: seine Offerte ist zugesagt, oder er braucht keine;
    ``to_bill``: seine Schlussrechnung fehlt noch (bei «Keine Rechnung» nie); ``open_amount``: was die Kundschaft
    noch schuldet."""
    if cancelled:
        return STORNIERT
    if not done:
        return None if agreed else ANGEFRAGT
    if to_bill:
        return RECHNUNG_OFFEN
    return ZAHLUNG_OFFEN if open_amount > tolerance else ABGESCHLOSSEN
