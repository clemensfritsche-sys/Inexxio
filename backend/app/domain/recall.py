"""►►► **Rückruf – rein** (Inhaber 31.12.2026, U137; R85). ◄◄◄

Etwas ist gesperrt, und jemand ausserhalb hat etwas davon: er muss es wissen. Hier stehen die Wörter, die Sätze und die eine
Regel, wer es erfahren muss (``concerns``); was wo ist, liest ``services/recall``. Rein: keine Datenbank."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional, Sequence

from .errors import Invalid
from .going_out import Stay

#: Wie informiert wurde.
HOW = {"phone": "Telefon", "mail": "Mail", "site": "Vor Ort"}
NOTE_MAX = 500


def trip(stays: Sequence[Stay]) -> Optional[tuple[datetime, Stay]]:
    """►► **Seit wann es draussen ist, und wo es jetzt ist** ◄◄ – von einem Halter direkt zum nächsten ist EIN Weg; ``None``: es
    ist bei uns."""
    if not stays or stays[-1].end is not None:
        return None
    start = stays[-1].start
    for s in reversed(stays[:-1]):
        if s.end != start:
            break
        start = s.start
    return start, stays[-1]


def concerns(start: datetime, stay: Stay, at: datetime, good: Optional[datetime], named: bool) -> bool:
    """►►► **Muss dieser Halter es erfahren?** ◄◄◄ Gesperrt seit ``at``. Ja, ausser er weiss es schon: es war gesperrt, als es von uns
    zu ihm kam, und der Grund wurde genannt (``named``: dieser, nicht der einer anderen Sperre); von wem es weiterging, der sagte es nicht uns. ``good``: seither
    gut abgeschlossen – dann zählt nur, was davor schon dort war und nie zurückkam."""
    if good is not None and start >= good:
        return False
    return not (named and stay.start == start > at and stay.reason)


def sentence(things: int, holders: int) -> str:
    """«12 Stück sind draussen bei 4 Empfängern.»"""
    return (f"{things} Stück {'ist' if things == 1 else 'sind'} draussen bei "
            f"{'einem Empfänger' if holders == 1 else f'{holders} Empfängern'}.")


def stand(informed: int, customers: int) -> str:
    """Wie weit es ist – an der Aufgabe und an der Liste."""
    return f"{informed} von {customers} informiert"


def cleaned(how: Any, note: Any) -> tuple[str, Optional[str]]:
    if how not in HOW:
        raise Invalid(f"Wie wurde informiert? {', '.join(HOW.values())}.", field="how")
    said = str(note or "").strip()
    if len(said) > NOTE_MAX:
        raise Invalid(f"Die Notiz hat höchstens {NOTE_MAX} Zeichen.", field="note")
    return how, said or None
