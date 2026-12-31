"""►►► **Termine am Schritt und die Woche** (Neubau E14; R52, R53). ◄◄◄

``set_date`` ist die EINE Schreibstelle für den Termin eines Schritts: ein Tag oder von–bis, Personen freiwillig
(Inhaber 21.12.2026). Jede Änderung ist eine neue Zeile (``step_dates``), die jüngste gilt. **Der Termin ordnet die
Aufgaben (``since_of``), er hält nie eine zurück** – nehmen und erledigen geht immer.

``week`` ist reine Auskunft: je Tag die Schritte mit Termin und ihre Warnungen (``domain/planning``), wer abwesend ist
(nie warum – den Grund sehen nur die Person und der Admin), was fertig sein muss. Liest nur.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import planning as dp
from ..domain import order_states, policy
from ..domain.errors import Conflict, Invalid
from ..domain.task_order import Timing
from ..models import Order, StepDate, UserProfile
from . import objects, people, proofs, record_labels, steps, tasks, time_book

#: Der Schlüssel der Aufgabe «Fertig bis ist vorbei» – je Auftrag EINE (Büro), am Abschnitt «Termine».
DUE_KEY, DUE_PART = "order-due:{order}", "termine"
#: Dasselbe im Voraus: ein Schritt wartet über «Fertig bis» hinaus («Ich muss warten»).
WAIT_KEY = "order-due:{order}:wait"


def dates_of(db: Session, order_ids: Iterable[int]) -> dict[int, dict[int, StepDate]]:
    """►► Je Auftrag und Schritt der geltende Termin (``domain/planning.in_force``), ohne die entfernten. Eine Abfrage. ◄◄"""
    ids = list(set(order_ids))
    found: dict[int, dict[int, list[StepDate]]] = {i: {} for i in ids}
    if not ids:
        return {}
    for row in db.query(StepDate).filter(StepDate.order_id.in_(ids)).order_by(StepDate.id):
        found[row.order_id].setdefault(row.step, []).append(row)
    today = clock.today()
    ruling = {o: {n: dp.in_force(rows, today, clock.local_day) for n, rows in by.items()} for o, by in found.items()}
    return {o: {n: r for n, r in by.items() if r is not None} for o, by in ruling.items()}


def since_of(order: Order, n: int, natural: datetime, at: Optional[StepDate]) -> datetime:
    """►► **Das Datum einer Aufgabe** – der Termin des Schritts, sonst seit wann sie zu tun ist, nie vor «nicht vor»
    des Auftrags. Gezeigt als «seit» und «ab»; wo sie in der Liste steht, sagt ``domain/task_order``. ◄◄"""
    if at is not None and at.day is not None:
        return tasks.start_of(at.day)
    if order.not_before is not None:
        return max(natural, tasks.start_of(order.not_before))
    return natural


def _staff(db: Session, nrs: list[int]) -> list[int]:
    wanted = list(dict.fromkeys(nrs))
    found = {p.object_id for p in db.query(UserProfile).filter(
        UserProfile.object_id.in_(wanted), UserProfile.role.in_(policy.STAFF_ROLES))} if wanted else set()
    for nr in wanted:
        if nr not in found:
            raise Invalid(f"«{objects.obj_nr(nr)}» gehört nicht zum Personal – einen Termin trägt nur, wer hier "
                          "arbeitet.", field="people")
    return wanted


def set_date(db: Session, actor: UserProfile, order: Order, n: int, *, day: Optional[date],
             until: Optional[date] = None, people_nrs: Optional[list[int]] = None, reason: Optional[str] = None) -> None:
    """►►► **Einen Termin setzen, ändern oder entfernen** (ohne Tag) – an einem Schritt, der noch offen ist. ◄◄◄
    Derselbe Termin noch einmal schreibt nichts. Mit ``reason`` ist es «Ich muss warten» (U136): derselbe Termin mit
    Grund – kein Zustand, sperrt nichts; wer den Schritt genommen hat, ist ihn los, wer es auch sagt; am Tag steht er wieder
    oben. Der geplante Termin bleibt darunter und mit ihm, wer vorgesehen ist (``in_force``)."""
    locks.xact(db, locks.STEP, order.object_id)
    rows, prog, _ = steps.state(db, order)
    if not 1 <= n <= len(rows):
        raise Invalid(f"Schritt {n} gibt es in dieser Fassung nicht.", field="step")
    if until == day:
        until = None
    who = _staff(db, people_nrs or [])
    dp.assert_span(day, until, len(who))
    text = None if reason is None else str(reason).strip()
    if text is not None:
        dp.assert_wait(day, text, clock.today())
    current = dates_of(db, [order.id])[order.id].get(n)
    if text is not None:
        who = who or (list(current.people) if current is not None else [])
        tasks.release(db, steps.key_of(order, n))
    have = (current.day, current.until, list(current.people), current.reason) if current is not None else (None, None, [], None)
    if have == (day, until, who, text):
        return
    if day is not None and _closed(prog, n):
        raise Conflict(f"«{rows[n - 1].get('what')}» ist erledigt – ein Termin gehört an einen offenen Schritt.",
                       code="done", field="day")
    db.add(StepDate(order_id=order.id, step=n, day=day, until=until, people=who, reason=text, created_by=actor.id))
    db.flush()


def _closed(prog: Any, n: int) -> bool:
    return all(prog.blocked(u) or prog.state[(u, n)] in ("done", "skipped") for u in prog.units)


# ─── Die Woche ──────────────────────────────────────────────────────────────────────────────────────

def _absent(db: Session, staff: list[UserProfile], days: list[date]) -> dict[date, set[int]]:
    """Wer an welchem Tag fehlt – an einem Arbeitstag mit ganztägiger Absenz (aus der Zeiterfassung, ohne Grund);
    wer nur Stunden fehlt, ist da."""
    out: dict[date, set[int]] = {d: set() for d in days}
    for p in staff:
        book = time_book.load(db, p)
        for d in days:
            a = time_book.absence_on(book, d)
            if a is not None and a.minutes is None:
                out[d].add(p.object_id)
    return out


def _usable(db: Session, articles: set[int]) -> dict[int, int]:
    """Je Betriebsmittel, wie viele Stücke sich belegen lassen."""
    from . import uses
    return {a: len(uses.assets_of(db, a)) for a in articles}


def _orders_between(db: Session, first: date, last: date) -> list[Order]:
    """Die Aufträge mit einem Termin oder «fertig bis» in der Woche."""
    ids = {r[0] for r in db.query(StepDate.order_id).filter(
        StepDate.day.isnot(None), StepDate.day <= last,
        (StepDate.until >= first) | (StepDate.day >= first)).distinct()}
    return (db.query(Order).filter(Order.id.in_(ids) | Order.due.between(first, last))
            .order_by(Order.object_id).all())


def _slots(db: Session, orders: list[Order]) -> dict[str, tuple[Order, int, dict[str, Any], StepDate, bool, dp.Slot]]:
    from . import uses
    out: dict[str, tuple[Order, int, dict[str, Any], StepDate, bool, dp.Slot]] = {}
    found = dates_of(db, [o.id for o in orders])
    for o in orders:
        if not found[o.id]:
            continue
        rows, prog, _ = steps.state(db, o)
        for n, at in sorted(found[o.id].items()):
            if n > len(rows):
                continue
            planned = {u["article"] for u in rows[n - 1].get("uses") or []}
            assets = tuple(sorted(a for a, k in uses.kinds(db, planned).items() if k is not None and k.asset))
            key = f"{o.object_id}:{n}"
            out[key] = (o, n, rows[n - 1], at, _closed(prog, n),
                        dp.Slot(key, at.day, at.until, tuple(at.people), assets))
    return out


def _unfit(db: Session, slots: dict[str, Any], staff: dict[int, UserProfile]) -> dict[str, set[int]]:
    """Je Schritt, wer darin steht, aber keine gültige Fähigkeit dafür hat (R47, R53)."""
    out: dict[str, set[int]] = {}
    for key, (order, _, step, at, _, _) in slots.items():
        skills = tuple(step.get("who") or [])
        booked = [staff[p] for p in at.people if p in staff]
        lacking = {p.object_id for p in booked if skills and not set(p.competences or []) & set(skills)}
        out[key] = lacking | set(proofs.unfit(db, order, skills, booked))
    return out


def week(db: Session, day: Optional[date] = None) -> dict[str, Any]:
    """►►► **Die Woche** – sieben Tage ab Montag: Schritte mit Termin, Warnungen, Abwesende, «fertig bis». ◄◄◄"""
    first = dp.monday(day or clock.today())
    days = [first + timedelta(days=i) for i in range(7)]
    orders = _orders_between(db, days[0], days[-1])
    slots = _slots(db, orders)
    staff = tasks.staff_of(db)
    by_nr = {p.object_id: p for p in staff}
    absent, unfit = _absent(db, staff, days), _unfit(db, slots, by_nr)
    usable = _usable(db, {a for v in slots.values() for a in v[5].assets})
    names = record_labels.labels(db, [o.object_id for o in orders] + list(usable))
    open_slots = [v[5] for v in slots.values() if not v[4]]      # Erledigtes belegt niemanden mehr

    def name(nr: int) -> str:
        if nr in by_nr:
            return people.name(by_nr[nr]) or ""
        return names[nr].name if nr in names else ""

    def item(key: str, warned: list[dp.Warning]) -> dict[str, Any]:
        order, n, step, at, closed, _ = slots[key]
        return {"order": order.object_id, "name": name(order.object_id), "step": n, "what": step.get("what") or "",
                "who": list(step.get("who") or []), "day": at.day, "until": at.until, "done": closed, "reason": at.reason,
                "people": [{"object_id": p, "name": name(p)} for p in at.people],
                "warnings": [f"{name(w.about)}: {dp.WARNINGS[w.kind]}" for w in warned if w.key == key]}

    out = []
    for d in days:
        warned = dp.warnings(d, open_slots, absent[d], unfit, usable)
        out.append({"day": d, "items": [item(k, warned) for k, v in slots.items() if v[5].on(d)],
                    "absent": sorted(name(p) for p in absent[d]),
                    "due": [{"object_id": o.object_id, "name": name(o.object_id)} for o in orders if o.due == d]})
    return {"monday": first, "days": out}


# ─── «Fertig bis» ist vorbei ────────────────────────────────────────────────────────────────────────

def _waiting_past(db: Session) -> dict[int, StepDate]:
    """►► **Ein Schritt wartet über «Fertig bis» hinaus** (U136) – je Auftrag der Eintrag, solange der Schritt offen ist: das
    Büro erfährt es sofort, nicht erst am Tag danach. ◄◄"""
    today = clock.today()
    ids = {r[0] for r in db.query(StepDate.order_id).join(Order, Order.id == StepDate.order_id).filter(
        StepDate.reason.isnot(None), StepDate.day > Order.due, Order.due >= today).distinct()}
    orders = {o.id: o for o in db.query(Order).filter(Order.id.in_(ids))} if ids else {}
    out: dict[int, StepDate] = {}
    for oid, rows in dates_of(db, ids).items():
        for n, r in sorted(rows.items()):
            if r.reason and r.day > orders[oid].due and not _closed(steps.state(db, orders[oid])[1], n):
                out.setdefault(oid, r)
    return out


def _tasks(db: Session) -> list[tasks.Task]:
    """►► **«Fertig bis» ist vorbei** und der Auftrag nicht abgeschlossen – oder ein Schritt wartet darüber hinaus: je
    Auftrag EINE Aufgabe des Büros. ◄◄"""
    from ..domain import competences
    from . import money as beleg
    waits = _waiting_past(db)
    late = db.query(Order).filter(Order.due.isnot(None), (Order.due < clock.today()) | Order.id.in_(waits)).all()
    beleg.expect(late)
    from . import order_status
    states = order_status.of(db, late)
    out = []
    for o in late:
        if order_states.ended(states[o.id]):
            continue
        at = waits.get(o.id)
        out.append(tasks.Task(key=(WAIT_KEY if at else DUE_KEY).format(order=o.object_id), object_id=o.object_id,
                              part=DUE_PART, competence=competences.BUERO,
                              since=at.created_at if at else tasks.start_of(o.due),
                              timing=Timing(due=o.due, start=clock.today() if at else o.due)))
    return out


def closed(db: Session, order: Order) -> bool:
    """►► **Ist der Auftrag zu Ende?** – sein Zustand (``order_status.of``) ist ein Ende: storniert, oder die Arbeit ist fertig
    (R41) – auch wenn Rechnung oder Zahlung noch offen sind. ◄◄"""
    from . import order_status
    return order_states.ended(order_status.of(db, [order])[order.id])


tasks.source(lambda db, staff, now: _tasks(db))

