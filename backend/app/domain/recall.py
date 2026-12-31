"""►►► **Rückruf – rein** (Inhaber 31.12.2026, U137; R85). ◄◄◄

Etwas ist gesperrt, und etwas davon ist beim Kunden: er muss es wissen. Hier stehen die Wörter, die Sätze und was «schon
gesperrt hinausgegangen» heisst; was wo ist, liest ``services/recall``. Rein: keine Datenbank."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional, Sequence

from .errors import Invalid
from .going_out import Stay

#: Wie der Kunde informiert wurde.
HOW = {"phone": "Telefon", "mail": "Mail", "site": "Vor Ort"}
NOTE_MAX = 500


def trip(stays: Sequence[Stay]) -> Optional[tuple[datetime, Stay]]:
    """►► **Seit wann es draussen ist, und wo es jetzt ist** ◄◄ – von einem Kunden direkt zum nächsten ist EIN Weg; ``None``: es
    ist bei uns."""
    if not stays or stays[-1].end is not None:
        return None
    start = stays[-1].start
    for s in reversed(stays[:-1]):
        if s.end != start:
            break
        start = s.start
    return start, stays[-1]


def sentence(things: int, customers: int) -> str:
    """«12 Stück sind draussen bei 4 Kunden.»"""
    return (f"{things} Stück {'ist' if things == 1 else 'sind'} draussen bei "
            f"{'einem' if customers == 1 else customers} Kunden.")


def stand(informed: int, customers: int) -> str:
    """Wie weit es ist – an der Aufgabe und an der Liste."""
    return f"{informed} von {customers} informiert"


def cleaned(how: Any, note: Any) -> tuple[str, Optional[str]]:
    if how not in HOW:
        raise Invalid(f"Wie wurde der Kunde informiert? {', '.join(HOW.values())}.", field="how")
    said = str(note or "").strip()
    if len(said) > NOTE_MAX:
        raise Invalid(f"Die Notiz hat höchstens {NOTE_MAX} Zeichen.", field="note")
    return how, said or None
