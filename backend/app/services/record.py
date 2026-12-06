"""**Was ist an diesem Modul passiert?** — das Protokoll, je Einzelinstanz.

> **Feste Regel für ALLE Module**: ein abgeschlossenes Modul zeigt auf Klick lückenlos,
> was in ihm passiert ist – jede erfasste Angabe, jedes Stück.

Eine Ableitung für alle Modultypen aus dem **Ereignis-Log** (``process._pass``), den Werten
in ``captures`` und ``into`` im Payload; gespeichert wird nichts.

## Ein Eintrag ist ein VORGANG, nicht ein Stück

Ein Stück kann dasselbe Modul mehrfach passieren; jeder Vorgang ist ein Eintrag, gebaut aus
zwei Ereignissen (``process.confirm_step``):

===============  ==========================================================
``capture``      **erfasst** – Werte, Urteil, wer, wann
``step``         **passiert** – Nachher-Zustand, Verifikation, ggf. ``into``
===============  ==========================================================

Eine Erfassung ohne folgendes ``step`` ist «nicht bestanden» und steht ebenfalls da.

## «Nicht gezogen» kommt aus der ZIEHUNG, nicht aus einem Vermerk

Die Aussage steht allein im ``sample``-Ereignis (``services/sampling``); ein fehlender
``capture``-Eintrag allein sagt nichts.
"""

from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from sqlalchemy import String, and_, case, cast, func, or_, select
from sqlalchemy.orm import Session

from ..domain import capture_types, content, modules
from ..models import Article, Capture, Instance, InstanceUnit, Order, ProcessEvent, ProcessStep
from ..models.process_event import KIND_CAPTURE, KIND_STEP
from ..schemas.process import RecordEntry as Entry, RecordValue as Value
from . import people, sampling
from .instances import SEP, unit_numbers


def _points(step: ProcessStep) -> dict[str, dict[str, Any]]:
    return {p["key"]: p for p in modules.points_of(step.config)}


def _values(points: dict[str, dict[str, Any]], stored: dict[str, Any]) -> list[Value]:
    """Die gespeicherten Werte, in der **Reihenfolge der Definition** und mit ihrer Frage.

    Ein Wert zu einem unbekannten Punkt wird trotzdem gezeigt – roh, mit seinem Schlüssel.
    """
    out: list[Value] = []
    for key, point in points.items():
        if key not in (stored or {}):
            continue
        raw = stored[key]
        out.append(Value(
            key=key, label=point.get("label") or key, type=point.get("type") or "text",
            value=raw, ok=capture_types.get(point["type"]).verdict(point, raw),
        ))
    for key, raw in (stored or {}).items():
        if key not in points:
            out.append(Value(key=key, label=key, type="text", value=raw))
    return out


def _entries(order: Order, step: ProcessStep):
    """**Die Vorgänge dieses Moduls als Abfrage** – je Vorgang ein Anker, in SQL gebildet.

    Ein Vorgang ist ein ``step``-Ereignis, zusammen mit der ``capture`` unmittelbar davor
    (desselben Stücks), oder eine ``capture``, auf die kein ``step`` folgt («erfasst, nicht
    bestanden»). Sortiert wird wie im Protokoll: nach Zeitpunkt des Vorgangs (die Erfassung,
    wenn es eine gibt), dann nach der Stücknummer (bytegenau, wie sie dasteht).
    """
    w = {"partition_by": ProcessEvent.instance_unit_id, "order_by": ProcessEvent.id}
    ev = (
        select(
            ProcessEvent.id, ProcessEvent.kind, ProcessEvent.instance_unit_id,
            ProcessEvent.created_at,
            func.lag(ProcessEvent.kind).over(**w).label("prev_kind"),
            func.lag(ProcessEvent.id).over(**w).label("prev_id"),
            func.lag(ProcessEvent.created_at).over(**w).label("prev_at"),
            func.lead(ProcessEvent.kind).over(**w).label("next_kind"),
        )
        .where(ProcessEvent.order_id == order.id, ProcessEvent.step_id == step.id,
               ProcessEvent.kind.in_((KIND_CAPTURE, KIND_STEP)))
        .subquery()
    )
    merged = and_(ev.c.kind == KIND_STEP, ev.c.prev_kind == KIND_CAPTURE)
    alone = and_(ev.c.kind == KIND_CAPTURE,
                 or_(ev.c.next_kind.is_(None), ev.c.next_kind != KIND_STEP))
    number = func.concat(func.lpad(cast(Instance.object_id, String), 9, "0"), SEP,
                         cast(InstanceUnit.suffix, String)).collate("C")
    at = case((merged, ev.c.prev_at), else_=ev.c.created_at)
    return (
        select(
            case((ev.c.kind == KIND_STEP, ev.c.id), else_=None).label("step_ev"),
            case((merged, ev.c.prev_id), (alone, ev.c.id), else_=None).label("capture_ev"),
        )
        .join(InstanceUnit, InstanceUnit.id == ev.c.instance_unit_id)
        .join(Instance, Instance.id == InstanceUnit.instance_id)
        .where(or_(ev.c.kind == KIND_STEP, alone))
        .order_by(at, number, ev.c.id)
    )


def step_record(db: Session, order: Order, step: ProcessStep, *,
                limit: int = 200, offset: int = 0) -> tuple[list[Entry], int]:
    """Das Protokoll dieses Moduls — **eine Seite**, gezählt und geschnitten in SQL.

    Gekappt, aber nicht verschwiegen: die Gesamtzahl steht daneben.
    """
    query = _entries(order, step)
    total = int(db.execute(select(func.count()).select_from(query.subquery())).scalar() or 0)
    page = db.execute(query.limit(limit).offset(offset)).all()
    if not page:
        return [], total
    ids = {i for row in page for i in row if i is not None}
    events = {e.id: e for e in db.query(ProcessEvent).filter(ProcessEvent.id.in_(ids)).all()}
    rows = list(events.values())
    points = _points(step)
    unit_ids = {int(e.instance_unit_id) for e in rows}
    units = db.query(InstanceUnit).filter(InstanceUnit.id.in_(unit_ids | _into_ids(rows))).all()
    numbers = unit_numbers(db, units)
    named = _names(db, {u.id for u in units})
    actors = people.names(db, {int(e.actor_id) for e in rows if e.actor_id})
    # **Die Ziehung** – gelesen, nicht gerechnet. ``None`` = hier wurde nie gezogen.
    drawn = (sampling.drawn_at(db, order=order, step=step, unit_ids=unit_ids)
             if sampling.was_drawn(db, order=order, step=step) else None)
    captures = _captures(db, {int((e.payload or {}).get("capture_id"))
                             for e in rows
                             if e.kind == KIND_CAPTURE and (e.payload or {}).get("capture_id")})
    return [
        _entry(events.get(c) if c else None, events.get(s) if s else None,
               points=points, numbers=numbers, named=named, actors=actors, drawn=drawn,
               captures=captures)
        for s, c in page
    ], total


def _names(db: Session, unit_ids: set[int]) -> dict[int, tuple[str, str]]:
    """Je Stück der Name seines Artikels und dessen Einheit – eine Abfrage (T3 Nr. 28: eine
    Nummer allein sagt dem Menschen nichts)."""
    if not unit_ids:
        return {}
    rows = (db.query(InstanceUnit.id, Article.name, Article.unit)
            .join(Instance, Instance.id == InstanceUnit.instance_id)
            .join(Article, Article.id == Instance.article_id)
            .filter(InstanceUnit.id.in_(unit_ids)).all())
    return {uid: (name, unit or "") for uid, name, unit in rows}


def _amount(raw: Any, unit: str) -> Optional[str]:
    """Was aus einem Stück mit Inhalt entnommen wurde, wie ein Mensch es liest («0.54 m»)."""
    try:
        return content.show(Decimal(str(raw)), unit) if raw is not None else None
    except InvalidOperation:
        return None


def _entry(cap: Optional[ProcessEvent], passed: Optional[ProcessEvent], *, points, numbers,
           named, actors, drawn, captures) -> Entry:
    """Ein Vorgang aus seinen (höchstens) zwei Ereignissen: erfasst · passiert."""
    first = cap or passed
    unit_id = int(first.instance_unit_id)
    entry = Entry(
        number=numbers.get(unit_id, str(unit_id)), at=first.created_at,
        name=named.get(unit_id, ("", ""))[0] or None,
        actor=actors.get(int(first.actor_id)) if first.actor_id else None,
    )
    if cap is not None:
        payload = cap.payload or {}
        capture = captures.get(int(payload.get("capture_id") or 0))
        entry.verification = payload.get("verification")
        entry.result = capture.result if capture else None
        entry.values = _values(points, capture.values if capture else {})
    if passed is not None:
        payload = passed.payload or {}
        entry.status_after = passed.status_after
        entry.status_before = passed.status_before
        entry.verification = payload.get("verification") or entry.verification
        entry.sampled = drawn is None or unit_id in drawn
        into = payload.get("into")
        if into is not None:
            entry.into = numbers.get(int(into), str(into))
            entry.into_name = named.get(int(into), ("", ""))[0] or None
        entry.amount = _amount(payload.get(modules.Verbrauch.AMOUNT),
                               named.get(unit_id, ("", ""))[1])
    return entry


def _into_ids(rows: list[ProcessEvent]) -> set[int]:
    return {
        int((e.payload or {}).get("into"))
        for e in rows if (e.payload or {}).get("into") is not None
    }


def _captures(db: Session, ids: set[int]) -> dict[int, Capture]:
    if not ids:
        return {}
    return {c.id: c for c in db.query(Capture).filter(Capture.id.in_(ids)).all()}
