"""►►► **«Heute nötig zuerst»** – die EINE Reihenfolge der Aufgaben (Entscheid des Inhabers 22.12.2026). ◄◄◄

Vier Gruppen, je das früheste Datum zuerst:

1. ``MINE``   – ein Termin nennt mich, und er ist heute oder vorbei;
2. ``TODAY``  – es muss heute sein: der Termin ist da · «Fertig bis» lässt keinen Tag mehr übrig · jemand wartet auf die
   zweite Person (die Arbeit steht, bis geprüft ist);
3. ``AGE``    – alles Übrige: was am längsten wartet;
4. ``LATER``  – ein späterer Termin, «nicht vor».

**Ein Termin ist genauer als eine Rechnung**: hat der Schritt einen, zählt er, sonst «Fertig bis» minus so viele
Arbeitstage, wie die letzten Läufe derselben Vorlage brauchten. Ohne Erfahrung zählt der letzte Arbeitstag davor – ein
Tag Arbeit ist das Mindeste, mehr wird nicht erfunden. Kein Feld zum Pflegen.

``place`` sagt Gruppe, Datum **und den Satz dazu**: wer fragt «warum steht das oben?», liest ihn im Hover. Feed und
«Jetzt» lesen beide nur diese Reihenfolge. Rein: keine Datenbank.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

MINE, TODAY, AGE, LATER = range(4)

#: So viele Tage vor einer Frist (MWST, Quellensteuer, AHV, Jahresende) steht ihre Aufgabe bei «heute nötig».
LEAD_DAYS = 14


@dataclass(frozen=True)
class Timing:
    """Was ein Auftrag über die Zeit sagt: der Termin des Schritts mit seinen Personen; «Fertig bis», der letzte Tag, an
    dem man dafür beginnen muss, und wie lange es üblich dauert (Arbeitstage; ``None``: noch keine Erfahrung)."""

    term: Optional[date] = None
    people: tuple[int, ...] = ()
    due: Optional[date] = None
    start: Optional[date] = None
    run: Optional[int] = None


def deadline(due: Optional[date]) -> Optional[Timing]:
    """►► **Eine Frist** – ab ``LEAD_DAYS`` Tagen davor «heute nötig», danach erst recht. ◄◄ Das Datum der Aufgabe (``since``)
    ist der erste Tag, an dem es geht, **nie die Frist**: ``place`` liest ein späteres Datum als «nicht vor»."""
    return None if due is None else Timing(due=due, start=due - timedelta(days=LEAD_DAYS))


@dataclass(frozen=True)
class Place:
    """Der Platz einer Aufgabe – und warum."""

    group: int
    day: date
    why: str


def _said(day: date, today: date) -> str:
    """Ein Tag im Satz: «heute», «gestern», «morgen», sonst «23.12.2026»."""
    near = {-1: "gestern", 0: "heute", 1: "morgen"}
    return near.get((day - today).days) or f"{day:%d.%m.%Y}"


def place(timing: Optional[Timing], since: date, me: Optional[int], today: date, *, second: bool = False) -> Place:
    """►►► **Wohin eine Aufgabe gehört** – ``since``: seit wann sie zu tun ist, ``me``: wer fragt. ◄◄◄"""
    t = timing or Timing()
    if t.term is not None:
        if t.term > today:
            return Place(LATER, t.term, f"Termin {_said(t.term, today)}")
        if me is not None and me in t.people:
            return Place(MINE, t.term, f"Dein Termin: {_said(t.term, today)}")
        return Place(TODAY, t.term, f"Termin: {_said(t.term, today)}")
    if second:
        return Place(TODAY, since, "Jemand wartet auf die zweite Person")
    if since > today:
        return Place(LATER, since, f"Erst ab {_said(since, today)}")
    if t.due is not None and (t.start or t.due) <= today:
        days = f", dauert sonst {t.run} Arbeitstag{'' if t.run == 1 else 'e'}" if t.run and t.due > today else ""
        return Place(TODAY, t.start or t.due, f"Fertig bis {_said(t.due, today)}{days}")
    return Place(AGE, since, f"Wartet seit {_said(since, today)}")
