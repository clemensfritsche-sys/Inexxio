"""►►► **Wie ein Auftrag dasteht – ein eigener Katalog.** ◄◄◄ Abgeleitet, nie gespeichert (``services/order_status``);
gezeigt wird nur, was vom Laufen abweicht: ein laufender Auftrag hat kein Etikett. Generiert nach
``frontend/src/lib/status-catalog.ts`` (``scripts/dump_statuses``)."""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from .document_states import State

STORNIERT = "storniert"
RECHNUNG_OFFEN = "rechnung_offen"
ZAHLUNG_OFFEN = "zahlung_offen"
ABGESCHLOSSEN = "abgeschlossen"

#: **Die eine Liste.** Reihenfolge = Anzeige-Reihenfolge.
CATALOG: tuple[State, ...] = (
    State(RECHNUNG_OFFEN, "Fertig, Rechnung offen", "pending"),
    State(ZAHLUNG_OFFEN, "Fertig, Zahlung offen", "pending"),
    State(ABGESCHLOSSEN, "Abgeschlossen", "closed"),
    State(STORNIERT, "Storniert", "closed"),
)


def word(key: Optional[str]) -> str:
    """Wie er dasteht, in Worten – ein laufender Auftrag hat keinen Schlüssel."""
    return next((s.label for s in CATALOG if s.value == key), "Läuft")


def state(*, cancelled: bool, done: bool, to_bill: bool, open_amount: Decimal, tolerance: Decimal) -> Optional[str]:
    """►► **Der Zustand** – ``None``, solange der Auftrag läuft. ◄◄ ``done``: Schritte und Schluss sind fertig;
    ``to_bill``: seine Schlussrechnung fehlt noch (bei «Keine Rechnung» nie); ``open_amount``: was die Kundschaft
    noch schuldet."""
    if cancelled:
        return STORNIERT
    if not done:
        return None
    if to_bill:
        return RECHNUNG_OFFEN
    return ZAHLUNG_OFFEN if open_amount > tolerance else ABGESCHLOSSEN
