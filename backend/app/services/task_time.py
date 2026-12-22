"""►►► **Die Zeit auf der Aufgabe – abgeleitet, nie gespeichert** (Neubau E10a; R50, Inhaber 21.12.2026). ◄◄◄

Wer eine Aufgabe nimmt, arbeitet an ihrem Datensatz, bis er eine andere nimmt oder loslässt (``task_takes``).
Die gestempelte Zeit (Zeiterfassung, unverändert) gehört in dieser Spanne zum Datensatz – gerechnet rein in
``domain/steps.assign``. **Was so nicht stimmt, ordnet die Person selbst zu** (``assign``, Inhaber 22.12.2026):
von, bis, Auftrag – nur die eigene, gestempelte Zeit der letzten 7 Tage. Kein zweites Stempeln, keine Spalte: der Lohn liest weiter nur die Stempel.

Sehen darf es die Person selbst und der Admin (``time_book.may_see``) – am Auftrag sieht der Admin alle,
jede andere Person nur ihre eigenen Stunden.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from ..core import clock, reading
from ..domain import steps as ds
from ..domain import timekeeping as tk
from ..domain.errors import Conflict, Forbidden, Invalid
from ..models import Order, StepFact, TaskTake, UserProfile
from ..schemas.timekeeping import WorkOut
from . import record_labels, time_book


def _blocks(book: time_book.Book, now: datetime) -> list[tuple[datetime, datetime]]:
    """Die gestempelten Blöcke (von, bis); ein laufender bis jetzt, ein vergessenes «Gehen» zählt nicht."""
    out: list[tuple[datetime, datetime]] = []
    for b in time_book.pair([r for r in book.live if r.kind in tk.STAMPS]):
        if b.end is not None:
            out.append((b.start.at, b.end.at))
        elif time_book.is_running(b, now):
            out.append((b.start.at, now))
    return out


def running(db: Session, person: UserProfile) -> bool:
    """Eingestempelt – nur dann läuft Zeit."""
    return time_book.running(time_book.load(db, person), clock.utcnow()) is not None


def _marks(db: Session, person: UserProfile) -> tuple[list[tuple[datetime, Optional[int]]],
                                                      list[tuple[datetime, datetime, Optional[int]]]]:
    """Was die Zeit verteilt: («Nehmen» und «Loslassen», die zugeordneten Spannen in ihrer Folge)."""
    rows = db.query(TaskTake).filter(TaskTake.person_object_id == person.object_id).order_by(TaskTake.id).all()
    return (sorted(((t.at, t.object_id) for t in rows if t.until is None), key=lambda t: t[0]),
            [(t.at, t.until, t.object_id) for t in rows if t.until is not None])


def minutes(db: Session, person: UserProfile, start: Optional[date] = None, end: Optional[date] = None,
            now: Optional[datetime] = None) -> dict[Optional[int], int]:
    """►► **Minuten je Datensatz** einer Person, ``None`` = ohne Aufgabe – über die Blöcke, deren Tag in
    [``start``, ``end``) liegt (ohne Grenzen: alle). Ganze Minuten, die Summe gleich der gestempelten. ◄◄"""
    now = now or clock.utcnow()
    book = time_book.load(db, person)
    blocks = [(a, b) for a, b in _blocks(book, now)
              if (start is None or clock.local_day(a) >= start) and (end is None or clock.local_day(a) < end)]
    raw = ds.assign(blocks, *_marks(db, person))
    return {k: round(v) for k, v in raw.items() if round(v) > 0}


def by_month(db: Session, person: UserProfile) -> dict[tuple[date, Optional[int]], float]:
    """►► **Alle Minuten einer Person je Monat und Datensatz** – ein Durchlauf, je Lesedurchgang einmal: davon leben
    Arbeitssatz und Kosten (``services/costing``). ◄◄"""
    def read() -> dict[tuple[date, Optional[int]], float]:
        out: dict[tuple[date, Optional[int]], float] = {}
        for at, obj, n in ds.spans(_blocks(time_book.load(db, person), clock.utcnow()), *_marks(db, person)):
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


# ─── Zuordnen – was «Nehmen» nicht wusste (Inhaber 22.12.2026) ──────────────────────────────────────

def _at(day: date, raw: str, field: str) -> datetime:
    minute = tk.clock_minute(raw)
    if minute is None:
        raise Invalid(f"«{raw}» ist keine Uhrzeit (z. B. 13:40).", field=field)
    return time_book.instant(day, minute)


def _minute(at: datetime) -> datetime:
    return at.replace(second=0, microsecond=0)


def assign(db: Session, actor: UserProfile, person: UserProfile, day: date, start: str, end: str,
           order: Optional[int]) -> TaskTake:
    """►►► **Zuordnen** – von, bis, Auftrag (leer: ohne Auftrag). ◄◄◄ Nur die Person selbst (niemand sonst weiss, woran
    sie war), nur gestempelte Zeit eines Tages der letzten 7 Tage (dieselbe Grenze wie die Stempel). Eine neue Zeile, die
    jüngere gilt; Stempel und Lohn bleiben, wie sie sind – die Stunden und Kosten des Auftrags folgen (abgeleitet)."""
    from . import orders
    if actor.object_id != person.object_id:
        raise Forbidden("Die Zeit ordnet nur die Person selbst einem Auftrag zu.")
    now = clock.utcnow()
    if tk.closed(day, clock.local_day(now)):
        raise Conflict(f"Der {clock.day(day)} ist abgeschlossen (älter als {tk.CORRECTION_DAYS} Tage) – die Zuordnung "
                       f"lässt sich nicht mehr ändern.", code="closed")
    a, b = _at(day, start, "start"), _at(day, end, "end")
    if b <= a:                      # über Mitternacht: der Block gehört zum Tag des Kommens
        b = _at(day + timedelta(days=1), end, "end")
    blocks = [(x, y) for x, y in _blocks(time_book.load(db, person), now) if clock.local_day(x) == day]
    first = next(((x, y) for x, y in blocks if _minute(x) <= a < y), None)
    last = next(((x, y) for x, y in blocks if x < b <= _minute(y) + timedelta(minutes=1)), None)
    if first is None or last is None:
        known = ", ".join(f"{time_book.clock(x)}–{time_book.clock(y)}" for x, y in blocks)
        raise Invalid(f"Zuordnen lässt sich nur gestempelte Zeit – am {clock.day(day)}: {known or 'keine'}.",
                      field="start" if first is None else "end")
    if order is not None:
        orders.get(db, order)       # 404, wenn es keiner ist
    # Bis an den Rand des Blocks: «bis 16:00» meint das Gehen um 16:00:20.
    row = TaskTake(person_object_id=person.object_id, object_id=order, at=max(a, first[0]),
                   until=last[1] if b >= _minute(last[1]) else b)
    db.add(row)
    db.flush()
    return row


def by_day(db: Session, person: UserProfile, start: date, end: date, now: Optional[datetime] = None
           ) -> dict[date, list[WorkOut]]:
    """►► **Woran die Person an jedem Tag war** – die gestempelte Zeit in Stücken, der Reihe nach; ``object_id`` leer:
    ohne Auftrag. ◄◄ Was kürzer als eine Minute ist, steht nicht da; zwei gleiche Stücke nebeneinander sind eines."""
    now = now or clock.utcnow()
    blocks = [x for x in _blocks(time_book.load(db, person), now) if start <= clock.local_day(x[0]) <= end]
    found: dict[date, list[list[Any]]] = {}
    for a, x, y, obj in ds.stretches(blocks, *_marks(db, person)):
        rows = found.setdefault(clock.local_day(a), [])
        if rows and rows[-1][1] == x and (rows[-1][2] == obj or (y - x) < timedelta(minutes=1)):
            rows[-1][1] = y
        else:
            rows.append([x, y, obj])
    names = record_labels.labels(db, {r[2] for rows in found.values() for r in rows if r[2] is not None})
    hints = _hints(db, person, found)
    return {d: [WorkOut(start=time_book.clock(x), end=time_book.clock(y), object_id=obj,
                        name=names[obj].name if obj in names else None, minutes=round((y - x).total_seconds() / 60),
                        guess=next((nr for at, nr in hints if x < at <= y + timedelta(minutes=1)), None) if obj is None else None)
                for x, y, obj in rows if (y - x) >= timedelta(minutes=1)] for d, rows in found.items()}


def _hints(db: Session, person: UserProfile, found: dict[date, list[list[Any]]]) -> list[tuple[datetime, int]]:
    """Was die Person in den Lücken erledigte (Zeitpunkt, Auftrag) – die jüngste zuerst; daraus die Vorbelegung."""
    gaps = [r for rows in found.values() for r in rows if r[2] is None]
    if not gaps:
        return []
    return [(at, nr) for at, nr in db.query(StepFact.created_at, Order.object_id).join(Order, Order.id == StepFact.order_id)
            .filter(StepFact.created_by == person.id, StepFact.kind == ds.DONE,
                    StepFact.created_at > min(r[0] for r in gaps),
                    StepFact.created_at <= max(r[1] for r in gaps) + timedelta(minutes=1))
            .order_by(StepFact.created_at.desc())]
