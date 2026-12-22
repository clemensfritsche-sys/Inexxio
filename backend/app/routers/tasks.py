"""Aufgaben – wer macht was (Projektakte `docs/konzept/aufgaben.md`, ``services/tasks``)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..core.auth import require_employee
from ..core.database import DB
from ..models import UserProfile
from ..schemas.tasks import TasksOut
from ..services import now, tasks

router = APIRouter(prefix="/api/v1/erp", tags=["tasks"])


@router.get("/tasks", response_model=TasksOut)
def read_tasks(db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Meine Aufgabe und jede, die ich nehmen kann – das früheste Datum zuerst (``tasks.view``) –, und «Jetzt»: meine
    Aufgabe, die nächsten drei Stellen, meine laufenden Aufträge (``now``)."""
    return now.both(db, actor)


@router.post("/tasks/{key}/take", response_model=TasksOut)
def take_task(key: str, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Eine Aufgabe nehmen – sie ersetzt meine bisherige; hat sie schon jemand, 409."""
    tasks.take(db, actor, key)
    return now.both(db, actor)


@router.post("/tasks/let-go", response_model=TasksOut)
def let_go(db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Meine Aufgabe loslassen – die gestempelte Zeit läuft danach auf keine Aufgabe."""
    tasks.let_go(db, actor)
    return now.both(db, actor)
