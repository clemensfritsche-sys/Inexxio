"""►►► **«Jetzt»** (Neubau E10a, Zielbild 7.1; Inhaber 21.12.2026: statt der leeren Seite) – was ich gerade tue. ◄◄◄

Meine Aufgabe, die nächsten drei Stellen, an denen ich etwas nehmen kann (**zuerst die Schritte, deren Termin mich
nennt** – eine Zusage verschwindet nie hinter Älterem –, dann das früheste Datum, ``tasks.view``; je Stelle eine Zeile
mit Anzahl), und die Aufträge, an denen ich in den letzten 30 Tagen war und die noch nicht fertig sind – mit «wie
weit», ohne die, die oben schon stehen. **Kein Knopf** (R78): «Nehmen»
steht am Datensatz. Liest nur.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Optional

from sqlalchemy.orm import Session

from ..core import clock, reading
from ..domain.words import joined
from ..models import Order, StepDate, TaskTake, UserProfile
from ..schemas.step import NowOut, NowTaskOut
from ..schemas.tasks import TaskMark, TasksOut
from . import money as beleg
from . import planning, record_labels, steps, tasks

#: So viele Aufgaben zeigt «Jetzt» unter meiner.
NEXT = 3
#: So lange zählt ein Auftrag, an dem ich war, zu «meinen laufenden».
RECENT_DAYS = 30


#: Was an einer Stelle zu tun ist, wo der Name der Stelle es nicht sagt – je Art der Aufgabe (und Stufe am Geld).
WORDS = {"money-next:offer": "Offerte stellen", "money-next:deposit": "Anzahlungsrechnung stellen",
         "money-next:invoice": "Rechnung stellen", "pieces": "Stücke", "article-stock": "Nachbestellen",
         "conformity": "Unterschreiben", "money-send": "Senden", "finish": "Abschliessen", "order-due": "Fertig bis vorbei",
         "check": "Prüfen"}


def _word(key: str) -> Optional[str]:
    kind, *rest = key.split(":")
    return WORDS.get(f"{kind}:{rest[-1]}" if rest else kind) or WORDS.get(kind)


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


def _out(db: Session, mark: TaskMark, n: int = 1, at: Optional[StepDate] = None) -> NowTaskOut:
    what, count = _step_of(db, mark)
    word = _word(mark.key)
    if word is not None:
        what = joined([word, what])
    elif what is None and mark.part.isalpha():
        what = mark.part[:1].upper() + mark.part[1:]      # die Stelle: «Lohn», «Zeiterfassung»
    return NowTaskOut(key=mark.key, object_id=mark.object_id, part=mark.part, type=mark.type, name=mark.name,
                      since=mark.since, what=what, count=count, n=n,
                      day=at.day if at else None, until=at.until if at else None)


def _dates(db: Session, marks: list[TaskMark]) -> dict[str, StepDate]:
    """Je Aufgabe an einem Schritt sein Termin – eine Abfrage für alle."""
    at = {m.key: int(m.part.split(":", 1)[1]) for m in marks if m.part.startswith("step:")}
    nrs = {m.object_id for m in marks if m.key in at}
    ids = {r.object_id: r.id for r in db.query(Order.object_id, Order.id).filter(Order.object_id.in_(nrs))} if nrs else {}
    dates = planning.dates_of(db, ids.values())
    found = {m.key: dates[ids[m.object_id]].get(at[m.key]) for m in marks if m.key in at and m.object_id in ids}
    return {k: d for k, d in found.items() if d is not None}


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
    beleg.expect(found)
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
    return both(db, actor).now


def both(db: Session, actor: UserProfile) -> TasksOut:
    """►► **Die Aufgaben und «Jetzt» aus EINER Rechnung** (``GET /erp/tasks``) – die Oberfläche braucht beides
    zugleich; als zwei Anfragen rechnete der Server alles zweimal. ◄◄"""
    with reading.once():
        seen = tasks.view(db, actor)
        seen.now = _now(db, actor, seen)
        return seen


def _now(db: Session, actor: UserProfile, seen: TasksOut) -> NowOut:
    free = [m for m in seen.visible if m.offered and not m.mine]
    dates = _dates(db, free + ([seen.mine] if seen.mine else []))
    # Stabil sortiert: wessen Termin mich nennt, zuerst; sonst bleibt das früheste Datum vorn.
    free.sort(key=lambda m: not (m.key in dates and actor.object_id in dates[m.key].people))
    offered = _places(free)[:NEXT]
    mine = _out(db, seen.mine, at=dates.get(seen.mine.key)) if seen.mine else None
    skip = {m.object_id for m, _ in offered} | ({mine.object_id} if mine else set())
    return NowOut(mine=mine, next=[_out(db, m, n, dates.get(m.key)) for m, n in offered],
                  orders=_orders(db, actor, skip))
