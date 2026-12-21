"""Die Schritte eines Auftrags, «Jetzt» und die Stunden (Neubau E10a, ``services/steps`` · ``now`` · ``task_time``)."""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..core import clock
from ..core.auth import require_employee
from ..core.database import DB
from ..models import UserProfile
from ..schemas.step import DoneIn, NowOut, OrderHoursOut, SkipIn, StepsOut, UndoIn
from ..services import now, orders, people, record_labels, steps, task_time, tasks, time_book
from ..domain.errors import Invalid, NotFound

router = APIRouter(prefix="/api/v1/erp", tags=["steps"])


@router.get("/orders/{object_id}/steps", response_model=StepsOut)
def read_steps(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Der Ablauf eines Auftrags: je Schritt der Stand je Stück, wer dran ist, das Protokoll, die Stunden."""
    return steps.view(db, actor, orders.get(db, object_id))


@router.post("/orders/{object_id}/steps/{n}/done", response_model=StepsOut)
def step_done(object_id: int, n: int, body: DoneIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Einen Schritt an einem Stück erledigen – der Reihe nach; ohne Scan mit Grund (Rückverfolgung)."""
    order = orders.get(db, object_id)
    steps.done(db, actor, order, n, body.piece, scanned=body.scanned, reason=body.reason)
    return steps.view(db, actor, order)


@router.post("/orders/{object_id}/steps/{n}/skip", response_model=StepsOut)
def step_skip(object_id: int, n: int, body: SkipIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Einen «manchmal»-Schritt als «nicht nötig» vermerken – mit Grund, für alle Stücke, die ihn noch nicht haben."""
    order = orders.get(db, object_id)
    steps.skip(db, actor, order, n, body.reason)
    return steps.view(db, actor, order)


@router.post("/orders/{object_id}/steps/facts/{fact_id}/undo", response_model=StepsOut)
def step_undo(object_id: int, fact_id: int, body: UndoIn, db: Session = DB,
              actor: UserProfile = Depends(require_employee)):
    """Ein «erledigt» oder «nicht nötig» zurücknehmen – gleich danach ohne Grund, sonst mit Grund."""
    order = orders.get(db, object_id)
    steps.undo(db, actor, order, fact_id, body.reason)
    return steps.view(db, actor, order)


@router.get("/now", response_model=NowOut)
def read_now(db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """«Jetzt»: meine Aufgabe, die nächsten drei, die ich nehmen kann, meine laufenden Aufträge."""
    return now.view(db, actor)


@router.post("/tasks/let-go", response_model=NowOut)
def let_go(db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Meine Aufgabe loslassen – die gestempelte Zeit läuft danach auf keine Aufgabe."""
    tasks.let_go(db, actor)
    return now.view(db, actor)


@router.get("/time/{object_id}/orders", response_model=list[OrderHoursOut])
def time_orders(object_id: int,
                month: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}$", description="Ein Monat, JJJJ-MM."),
                year: Optional[int] = Query(None, ge=2000, le=2100, description=(
                    "Statt des Monats ein ganzes Jahr (JJJJ) – die Jahresauswertung; nie beides.")),
                db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Stunden einer Person in einem Monat oder Jahr je Auftrag (aus «Nehmen» abgeleitet) – nur sie selbst und der Admin."""
    person = people.by_object_id(db, object_id)
    if person is None or not time_book.may_see(actor, person):
        raise NotFound("Diese Zeiterfassung gibt es nicht.")
    if month and year:
        raise Invalid("Monat oder Jahr – nicht beides.", field="year")
    if year:
        got = task_time.year(db, person, year)
    else:
        got = task_time.month(db, person, date.fromisoformat(month + "-01") if month else clock.today().replace(day=1))
    names = record_labels.labels(db, [k for k in got if k is not None])
    rows = [OrderHoursOut(object_id=k, name=names[k].name if k in names else None, minutes=v)
            for k, v in got.items()]
    return sorted(rows, key=lambda r: (r.object_id is None, -r.minutes))
