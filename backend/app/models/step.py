"""Der Schritt im Auftrag und die Zeit auf der Aufgabe (Neubau E10a, Migration 235; R29, R36, R50, R57).

* ``StepFact`` – was an einem Schritt geschah: erledigt (je Stück, ohne Stück am Auftrag), «nicht nötig» (mit
  Grund) oder zurückgenommen (zeigt auf die Tatsache, die es aufhebt). append-only; der Stand ist abgeleitet
  (``domain/steps``).
* ``TaskTake`` – jedes «Nehmen» mit Zeitpunkt (``task_key`` leer = losgelassen). Die Stunden je Aufgabe sind
  abgeleitet (``services/task_time``): gestempelte Blöcke ab diesem Zeitpunkt bis zum nächsten.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..core.clock import utcnow
from ..core.database import Base
from .base import TimestampMixin


class StepFact(Base, TimestampMixin):
    __tablename__ = "step_facts"
    __table_args__ = (
        CheckConstraint("step >= 1", name="ck_step_facts_step"),
        CheckConstraint("kind IN ('done', 'skipped', 'undone')", name="ck_step_facts_kind"),
        CheckConstraint("(kind = 'undone') = (undoes_id IS NOT NULL)", name="ck_step_facts_undoes"),
        CheckConstraint("kind <> 'skipped' OR length(btrim(coalesce(reason, ''))) > 0",
                        name="ck_step_facts_skip_reason"),
        Index("ix_step_facts_order", "order_id", "id"),
        Index("uq_step_facts_undoes", "undoes_id", unique=True, postgresql_where="undoes_id IS NOT NULL"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False)
    #: Der Schritt der Fassung, ab 1 (die Reihenfolge der Vorlage).
    step: Mapped[int] = mapped_column(Integer, nullable=False)
    #: Das Stück – leer: am Auftrag ohne Stück, bei «nicht nötig» für alle Stücke.
    piece_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("pieces.id", ondelete="RESTRICT"))
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    undoes_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("step_facts.id", ondelete="RESTRICT"))
    #: Mit Scan erledigt (R10, R57) – ohne Scan trägt die Zeile einen Grund.
    scanned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reason: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class TaskTake(Base, TimestampMixin):
    __tablename__ = "task_takes"
    __table_args__ = (
        Index("ix_task_takes_person", "person_object_id", "at"),
        Index("ix_task_takes_object", "object_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    person_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    #: Die genommene Aufgabe – leer: losgelassen.
    task_key: Mapped[Optional[str]] = mapped_column(String(120))
    #: Der Datensatz der Aufgabe (der Auftrag) – daran hängen die Stunden.
    object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
