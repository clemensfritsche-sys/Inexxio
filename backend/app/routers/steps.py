"""Die Schritte eines Auftrags, «Jetzt» und die Stunden (Neubau E10a, ``services/steps`` · ``now`` · ``task_time``)."""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..core import clock
from ..core.auth import require_employee
from ..core.database import DB
from ..models import UserProfile
from ..schemas.step import (BillIn, CheckIn, CorrectIn, DecideIn, DoneIn, DropIn, IncludeIn, NowOut, OrderHoursOut,
                            OtherIn, SkipIn, StepsOut, UndoIn, UseBillIn, WithdrawIn)
from ..services import checking, now, uses, orders, people, record_labels, steps, task_time, tasks, time_book
from ..domain.errors import Invalid, NotFound

router = APIRouter(prefix="/api/v1/erp", tags=["steps"])


@router.get("/orders/{object_id}/steps", response_model=StepsOut)
def read_steps(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Der Ablauf eines Auftrags: je Schritt der Stand je Stück, wer dran ist, das Protokoll, die Stunden."""
    return steps.view(db, actor, orders.get(db, object_id))


@router.post("/orders/{object_id}/steps/{n}/done", response_model=StepsOut)
def step_done(object_id: int, n: int, body: DoneIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Einen Schritt an einem Stück erledigen – der Reihe nach, mit den Antworten auf seine Prüfpunkte und den
    gescannten Quellen für «Womit»; ohne Scan mit Grund."""
    order = orders.get(db, object_id)
    steps.done(db, actor, order, n, body.piece, scanned=body.scanned, reason=body.reason, answers=body.answers,
               used=body.uses)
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


@router.post("/orders/{object_id}/steps/{n}/check", response_model=StepsOut)
def step_check(object_id: int, n: int, body: CheckIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Die zweite Prüfung an einem Stück (T3) – nie, wer den Schritt dort gemacht hat; mit einer Fähigkeit des Schritts
    oder als Admin."""
    order = orders.get(db, object_id)
    checking.second(db, actor, order, n, body.piece, body.answers)
    return steps.view(db, actor, order)


@router.post("/orders/{object_id}/steps/answers/{answer_id}/correct", response_model=StepsOut)
def answer_correct(object_id: int, answer_id: int, body: CorrectIn, db: Session = DB,
                   actor: UserProfile = Depends(require_employee)):
    """Eine Antwort auf einen Prüfpunkt berichtigen – mit Grund; die alte bleibt im Protokoll sichtbar."""
    order = orders.get(db, object_id)
    checking.correct(db, actor, order, answer_id, body.answer, body.reason)
    return steps.view(db, actor, order)


@router.post("/orders/{object_id}/steps/{n}/drop", response_model=StepsOut)
def check_drop(object_id: int, n: int, body: DropIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Einen Prüfpunkt für diesen Auftrag weglassen – mit Grund; er fällt erst weg, wenn eine zweite Person bestätigt."""
    order = orders.get(db, object_id)
    checking.drop(db, actor, order, n, body.point, body.reason)
    return steps.view(db, actor, order)


@router.post("/orders/{object_id}/deviations", response_model=StepsOut)
def deviation_other(object_id: int, body: OtherIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """«Anders gemacht» festhalten – mit Grund; berührt es Geld, folgt «verrechnen?»."""
    order = orders.get(db, object_id)
    checking.other(db, actor, order, body.step, body.piece, body.reason, body.money)
    return steps.view(db, actor, order)


@router.post("/orders/{object_id}/deviations/{deviation_id}/confirm", response_model=StepsOut)
def deviation_confirm(object_id: int, deviation_id: int, db: Session = DB,
                      actor: UserProfile = Depends(require_employee)):
    """Eine Abweichung als zweite Person bestätigen (T8) – ein Prüfpunkt fällt weg bzw. «nicht nötig» gilt."""
    order = orders.get(db, object_id)
    checking.confirm(db, actor, order, deviation_id)
    return steps.view(db, actor, order)


@router.post("/orders/{object_id}/deviations/{deviation_id}/withdraw", response_model=StepsOut)
def deviation_withdraw(object_id: int, deviation_id: int, body: WithdrawIn, db: Session = DB,
                       actor: UserProfile = Depends(require_employee)):
    """Das Weglassen eines Prüfpunkts zurückziehen (wer es verlangte) oder ablehnen (die zweite Person), mit Grund."""
    order = orders.get(db, object_id)
    checking.withdraw(db, actor, order, deviation_id, body.reason)
    return steps.view(db, actor, order)


@router.post("/orders/{object_id}/deviations/{deviation_id}/bill", response_model=StepsOut)
def deviation_bill(object_id: int, deviation_id: int, body: BillIn, db: Session = DB,
                   actor: UserProfile = Depends(require_employee)):
    """«Verrechnen?» zu «anders gemacht» entscheiden – eine Position am Auftrag, mit Preis verrechnet, 0 als Kulanz."""
    order = orders.get(db, object_id)
    checking.bill(db, actor, order, deviation_id, body)
    return steps.view(db, actor, order)


@router.post("/orders/{object_id}/uses/{use_id}/bill", response_model=StepsOut)
def use_bill(object_id: int, use_id: int, body: UseBillIn, db: Session = DB,
             actor: UserProfile = Depends(require_employee)):
    """Eine Entnahme mit Eigentumswechsel als Position: unser Material beim Kunden verrechnen, Material des Kunden
    anrechnen (Minus) – genau einmal."""
    order = orders.get(db, object_id)
    uses.bill(db, actor, order, use_id, body)
    return steps.view(db, actor, order)


@router.post("/orders/{object_id}/uses/included", response_model=StepsOut)
def use_included(object_id: int, body: IncludeIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Entnahmen sind im Preis enthalten (unser Material) bzw. beigestellt (Material des Kunden) – je genau einmal."""
    order = orders.get(db, object_id)
    uses.include(db, actor, order, body.uses)
    return steps.view(db, actor, order)


@router.post("/orders/{object_id}/version", response_model=StepsOut)
def order_version(object_id: int, body: DecideIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Eine neuere Fassung der Vorlage übernehmen (nur, solange nichts erledigt ist) oder die bisherige behalten (mit
    Grund)."""
    order = orders.get(db, object_id)
    checking.decide(db, actor, order, body.adopt, body.reason)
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
