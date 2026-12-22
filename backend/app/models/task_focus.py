"""►►► **Wer woran ist** (Projektakte «Aufgaben» `docs/konzept/aufgaben.md` §6, §8). ◄◄◄

**Eine Zeile je Person**, die je eine Aufgabe nahm (``services/tasks.take``). ``task_key`` leer =
frei; ``since`` = seit wann so. **Eine Person hat höchstens eine Aufgabe** (der Schlüssel). Eine Aufgabe hat
höchstens eine Person (``task_key`` eindeutig, eine Doppelvergabe ist unmöglich, nicht verboten) – ausser der
**Schritt eines Auftrags** (``step:…``): an ihm darf man mitmachen (Migration 249, Inhaber 22.12.2026). (Die Spalte ``handed_key`` ist
seit dem Wegfall von «Abgeben» ohne Mapping und fällt mit der nächsten Migration – Zwei-Deploy-Regel.)

Die Aufgabe selbst ist nicht gespeichert – sie ist eine Ableitung (``services/tasks.collect``).
Geschrieben nur von ``services/tasks``; das Log schreibt die Datenbank selbst.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, DateTime, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base
from .base import TimestampMixin, utcnow


class TaskFocus(Base, TimestampMixin):
    __tablename__ = "task_focus"
    __table_args__ = (Index("uq_task_focus_task", "task_key", unique=True,
                            postgresql_where=text("task_key IS NOT NULL AND task_key NOT LIKE 'step:%'")),
                      Index("ix_task_focus_task", "task_key", postgresql_where=text("task_key IS NOT NULL")))

    person_object_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    task_key: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    since: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow,
                                            nullable=False)
