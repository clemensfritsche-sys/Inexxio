"""►►► **Termine und Belegung – rein** (Neubau E14; Zielbild Fassung 9 R52, R53). ◄◄◄

Ein Termin an einem Schritt ist ein Tag oder von–bis und gehört dem Auftrag, nie der Vorlage. Personen stehen
freiwillig darin (Inhaber 21.12.2026): mit Namen warnt die Woche, ohne Namen steht «noch niemand». **Eine Belegung ist
Auskunft, nie ein Tor** – kein Tor, kein «Nehmen» und kein «erledigt» liest dieses Modul (Wächter
``tests/test_e14_termine.py``).

Rein: keine Datenbank.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Callable, Iterable, Optional

from .errors import Invalid

#: So lang ist ein Termin höchstens (Tage), so viele Personen trägt er höchstens.
SPAN_MAX, PEOPLE_MAX = 60, 20
#: So lang ist der Satz «Worauf?» höchstens («Ich muss warten»).
REASON_MAX = 200
#: Die Arten einer Warnung – je ein Wort.
WARNINGS = {"double": "doppelt belegt", "absent": "abwesend", "skill": "ohne gültige Fähigkeit",
            "asset": "Betriebsmittel doppelt belegt"}


def span_problem(day: Optional[date], until: Optional[date], people: int) -> Optional[tuple[str, str]]:
    """Warum dieser Termin nicht geht – (Feld, Satz) oder ``None``. Ohne Tag heisst «kein Termin»."""
    if day is None:
        if until is not None:
            return "day", "Der erste Tag fehlt."
        return ("people", "Personen gibt es nur mit einem Tag.") if people else None
    if until is not None and until < day:
        return "until", "Das Ende liegt vor dem ersten Tag."
    if until is not None and (until - day).days >= SPAN_MAX:
        return "until", f"Ein Termin dauert höchstens {SPAN_MAX} Tage."
    if people > PEOPLE_MAX:
        return "people", f"Höchstens {PEOPLE_MAX} Personen."
    return None


def assert_span(day: Optional[date], until: Optional[date], people: int) -> None:
    why = span_problem(day, until, people)
    if why:
        raise Invalid(why[1], field=why[0])


def wait_problem(day: Optional[date], reason: str, today: date) -> Optional[tuple[str, str]]:
    """►► **«Ich muss warten»** (U136) – ein Termin mit Grund: worauf, und weiter an einem späteren Tag. (Feld, Satz) oder
    ``None``. ◄◄ Ein «weiss nicht» gibt es nicht: ohne Tag käme der Schritt nie von selbst wieder."""
    if not reason:
        return "reason", "Worauf warten? Ein Satz genügt."
    if len(reason) > REASON_MAX:
        return "reason", f"Höchstens {REASON_MAX} Zeichen."
    if day is None:
        return "day", "Wann geht es weiter? Ein Tag gehört dazu."
    if day <= today:
        return "day", "Weiter geht es frühestens morgen."
    return None


def assert_wait(day: Optional[date], reason: str, today: date) -> None:
    why = wait_problem(day, reason, today)
    if why:
        raise Invalid(why[1], field=why[0])


def in_force(rows: Iterable[Any], today: date, local_day: Callable[[datetime], date]) -> Optional[Any]:
    """►►► **Welcher Eintrag eines Schritts gilt** – der Plan, oder solange er wartet, «Ich muss warten». ◄◄◄ Warten überschreibt den
    Plan nicht: «Es geht weiter» (eine Zeile ohne Tag) beendet nur das Warten, ein neuer Termin beides; ist der Wartetag
    da und der Plan liegt später, gilt wieder der Plan. ``rows`` der Reihe nach (append-only)."""
    plan: Optional[Any] = None
    wait: Optional[Any] = None

    def ruling(day: date) -> Optional[Any]:
        return plan if wait is None or (plan is not None and day >= wait.day < plan.day) else wait

    for r in rows:
        if r.reason is not None:
            wait = r
        elif r.day is not None:
            plan, wait = r, None
        else:
            plan, wait = (plan if wait is not None and ruling(local_day(r.created_at)) is wait else None), None
    return ruling(today)


def monday(d: date) -> date:
    """Der Montag der Woche eines Tages."""
    return d - timedelta(days=d.weekday())


@dataclass(frozen=True)
class Slot:
    """Ein Schritt mit Termin, wie die Belegung ihn braucht."""

    key: str                          # «Auftrag:Schritt»
    day: date
    until: Optional[date]
    people: tuple[int, ...]           # Objektnummern
    assets: tuple[int, ...] = ()      # Artikel der Betriebsmittel («Womit»)

    def on(self, d: date) -> bool:
        return self.day <= d <= (self.until or self.day)


@dataclass(frozen=True)
class Warning:
    """Eine Warnung an einem Schritt an einem Tag – wen oder was sie meint (Objektnummer)."""

    key: str
    kind: str
    about: int


def warnings(d: date, slots: Iterable[Slot], absent: set[int], unfit: dict[str, set[int]],
             usable: dict[int, int]) -> list[Warning]:
    """►►► **Was an einem Tag nicht aufgeht** (R53) – eine Person an zwei Schritten, abwesend, ohne gültige Fähigkeit
    (``unfit`` je Schritt); ein Betriebsmittel öfter verplant, als es Stücke gibt (``usable``). ◄◄◄ Nie eine Sperre."""
    here = [s for s in slots if s.on(d)]
    booked = Counter(p for s in here for p in set(s.people))
    needed = Counter(a for s in here for a in set(s.assets))
    out: list[Warning] = []
    for s in here:
        for p in s.people:
            if p in absent:
                out.append(Warning(s.key, "absent", p))
            if booked[p] > 1:
                out.append(Warning(s.key, "double", p))
            if p in unfit.get(s.key, set()):
                out.append(Warning(s.key, "skill", p))
        out += [Warning(s.key, "asset", a) for a in dict.fromkeys(s.assets) if needed[a] > usable.get(a, 0)]
    return out
