"""►►► **Die Zeit auf der Aufgabe – abgeleitet, nie gespeichert** (Neubau E10a; R50, Inhaber 21.12.2026). ◄◄◄

Wer eine Aufgabe nimmt, arbeitet an ihrem Datensatz, bis er eine andere nimmt oder loslässt (``task_takes``).
Die gestempelte Zeit (Zeiterfassung, unverändert) gehört in dieser Spanne zum Datensatz – gerechnet rein in
``domain/steps.assign``. Kein zweites Stempeln, keine Spalte: der Lohn liest weiter nur die Stempel.

Sehen darf es die Person selbst und der Admin (``time_book.may_see``) – am Auftrag sieht der Admin alle,
jede andere Person nur ihre eigenen Stunden.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Iterable, Optional

from sqlalchemy.orm import Session

from ..core import clock, reading
from ..domain import steps as ds
from ..domain import timekeeping as tk
from ..models import TaskTake, UserProfile
from . import time_book


def _blocks(book: time_book.Book, now: datetime) -> list[tuple[datetime, datetime]]:
    """Die gestempelten Blöcke (von, bis); ein laufender bis jetzt, ein vergessenes «Gehen» zählt nicht."""
    out: list[tuple[datetime, datetime]] = []
    for b in time_book.pair([r for r in book.live if r.kind in tk.STAMPS]):
        if b.end is not None:
            out.append((b.start.at, b.end.at))
        elif time_book.is_running(b, now):
            out.append((b.start.at, now))
    return out


def _takes(db: Session, person: UserProfile) -> list[tuple[datetime, Optional[int]]]:
    return [(t.at, t.object_id) for t in db.query(TaskTake).filter(TaskTake.person_object_id == person.object_id)
            .order_by(TaskTake.at, TaskTake.id)]


def minutes(db: Session, person: UserProfile, start: Optional[date] = None, end: Optional[date] = None,
            now: Optional[datetime] = None) -> dict[Optional[int], int]:
    """►► **Minuten je Datensatz** einer Person, ``None`` = ohne Aufgabe – über die Blöcke, deren Tag in
    [``start``, ``end``) liegt (ohne Grenzen: alle). Ganze Minuten, die Summe gleich der gestempelten. ◄◄"""
    now = now or clock.utcnow()
    book = time_book.load(db, person)
    blocks = [(a, b) for a, b in _blocks(book, now)
              if (start is None or clock.local_day(a) >= start) and (end is None or clock.local_day(a) < end)]
    raw = ds.assign(blocks, _takes(db, person))
    return {k: round(v) for k, v in raw.items() if round(v) > 0}


def by_month(db: Session, person: UserProfile) -> dict[tuple[date, Optional[int]], float]:
    """►► **Alle Minuten einer Person je Monat und Datensatz** – ein Durchlauf, je Lesedurchgang einmal: davon leben
    Arbeitssatz und Kosten (``services/costing``). ◄◄"""
    def read() -> dict[tuple[date, Optional[int]], float]:
        out: dict[tuple[date, Optional[int]], float] = {}
        for at, obj, n in ds.spans(_blocks(time_book.load(db, person), clock.utcnow()), _takes(db, person)):
            key = (clock.local_day(at).replace(day=1), obj)
            out[key] = out.get(key, 0.0) + n
        return out
    return reading.cached(("task-minutes", person.object_id), read)


def month(db: Session, person: UserProfile, first: date) -> dict[Optional[int], int]:
    """Minuten je Datensatz in einem Monat (``first`` = der Erste)."""
    nxt = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    return minutes(db, person, first, nxt)


def year(db: Session, person: UserProfile, y: int) -> dict[Optional[int], int]:
    """Minuten je Datensatz in einem Kalenderjahr – die Jahresauswertung (R51, E10b)."""
    return minutes(db, person, date(y, 1, 1), date(y + 1, 1, 1))


def of_objects(db: Session, nrs: Iterable[int]) -> dict[int, int]:
    """►► **Minuten je Person an diesen Datensätzen zusammen** (``person_object_id`` → Minuten) – nur wer einen davon
    je nahm; am Auftrag mit jedem, der zu ihm gehört (R46). ◄◄"""
    wanted = set(nrs)
    ids = {r[0] for r in db.query(TaskTake.person_object_id).filter(TaskTake.object_id.in_(wanted)).distinct()}
    out: dict[int, int] = {}
    for person in db.query(UserProfile).filter(UserProfile.object_id.in_(ids)) if ids else []:
        got = round(sum(n for (_, obj), n in by_month(db, person).items() if obj in wanted))
        if got:
            out[person.object_id] = got
    return out
