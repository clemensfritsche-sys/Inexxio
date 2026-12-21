"""►►► **«Jetzt»** (Neubau E10a, Zielbild 7.1; Inhaber 21.12.2026: statt der leeren Seite) – was ich gerade tue. ◄◄◄

Meine Aufgabe, die nächsten drei Stellen, an denen ich etwas nehmen kann (früheste zuerst, ``tasks.view``; je Stelle
eine Zeile mit Anzahl), und die Aufträge, an denen
ich in den letzten 30 Tagen war und die noch nicht fertig sind – mit «wie weit». **Kein Knopf** (R78): «Nehmen»
steht am Datensatz. Liest nur.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..models import Order, TaskTake, UserProfile
from ..schemas.step import NowOut, NowTaskOut
from ..schemas.tasks import TaskMark
from . import record_labels, steps, tasks

#: So viele Aufgaben zeigt «Jetzt» unter meiner.
NEXT = 3
#: So lange zählt ein Auftrag, an dem ich war, zu «meinen laufenden».
RECENT_DAYS = 30


def _step_of(db: Session, mark: TaskMark) -> tuple[Optional[str], Optional[str]]:
    """Am Schritt: was zu tun ist und wie weit der Auftrag ist."""
    if not mark.part.startswith("step:"):
        return None, None
    order = db.query(Order).filter(Order.object_id == mark.object_id).one_or_none()
    if order is None:
        return None, None
    rows, prog, _ = steps.state(db, order)
    n = int(mark.part.split(":", 1)[1])
    done, total = prog.count()
    return (str(rows[n - 1].get("what") or "") if 0 < n <= len(rows) else None), f"{done}/{total}"


def _out(db: Session, mark: TaskMark, n: int = 1) -> NowTaskOut:
    what, count = _step_of(db, mark)
    if what is None and mark.part.isalpha():
        what = mark.part[:1].upper() + mark.part[1:]      # die Stelle: «Lohn», «Zeiterfassung»
    return NowTaskOut(key=mark.key, object_id=mark.object_id, part=mark.part, type=mark.type, name=mark.name,
                      since=mark.since, what=what, count=count, n=n)


def _places(marks: list[TaskMark]) -> list[tuple[TaskMark, int]]:
    """►► **Eine Stelle, eine Zeile** (B27): Aufgaben am selben Datensatz und Teil sind für den Menschen eine Sache –
    die früheste vertritt sie, mit ihrer Anzahl. Die Reihenfolge bleibt (früheste zuerst). ◄◄"""
    groups: dict[tuple[int, str], list[TaskMark]] = {}
    for m in marks:
        groups.setdefault((m.object_id, m.part), []).append(m)
    return [(g[0], len(g)) for g in groups.values()]


def _orders(db: Session, actor: UserProfile, skip: set[int]) -> list[NowTaskOut]:
    since = clock.utcnow() - timedelta(days=RECENT_DAYS)
    ids = {r[0] for r in db.query(TaskTake.object_id).filter(
        TaskTake.person_object_id == actor.object_id, TaskTake.at >= since, TaskTake.object_id.isnot(None))}
    ids -= skip
    found = db.query(Order).filter(Order.object_id.in_(ids)).all() if ids else []
    names = record_labels.labels(db, [o.object_id for o in found])
    out: list[NowTaskOut] = []
    for order in sorted(found, key=lambda o: o.created_at):
        _, prog, _ = steps.state(db, order)
        if prog.steps == 0 or prog.finished:
            continue
        done, total = prog.count()
        rec = names.get(order.object_id)
        out.append(NowTaskOut(key=f"order:{order.object_id}", object_id=order.object_id, part="steps",
                              type=rec.type if rec else "order", name=rec.name if rec else None,
                              since=order.created_at, count=f"{done}/{total}"))
    return out


def view(db: Session, actor: UserProfile) -> NowOut:
    """►► **Was ich jetzt tue** – meine Aufgabe, die nächsten, meine laufenden Aufträge. ◄◄"""
    seen = tasks.view(db, actor)
    mine = _out(db, seen.mine) if seen.mine else None
    offered = _places([m for m in seen.visible if m.offered and not m.mine])[:NEXT]
    skip = {mine.object_id} if mine else set()
    return NowOut(mine=mine, next=[_out(db, m, n) for m, n in offered], orders=_orders(db, actor, skip))
