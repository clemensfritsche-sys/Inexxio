"""Der Schritt im Auftrag und die Zeit auf der Aufgabe (Neubau E10a, Migration 235; R29, R36, R50, R57).

* ``StepFact`` – was an einem Schritt geschah: erledigt (je Stück, ohne Stück am Auftrag), «nicht nötig» (mit
  Grund) oder zurückgenommen (zeigt auf die Tatsache, die es aufhebt). append-only; der Stand ist abgeleitet
  (``domain/steps``).
* ``TaskTake`` – jedes «Nehmen» mit Zeitpunkt (``task_key`` leer = losgelassen). Die Stunden je Aufgabe sind
  abgeleitet (``services/task_time``): gestempelte Blöcke ab diesem Zeitpunkt bis zum nächsten.
* ``CheckAnswer`` · ``OrderDeviation`` (E11, Migration 237) – die Antworten auf Prüfpunkte und die Abweichungen mit
  ihren Entscheiden.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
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


class CheckAnswer(Base, TimestampMixin):
    """►► **Eine Antwort auf einen Prüfpunkt** (E11, Migration 237; R29–R35) – an genau einem «erledigt»
    (``fact_id`` = Auftrag, Schritt, Stück, Durchlauf), je Prüfpunkt (``point``, ab 0) genau eine (R30, eindeutig
    ohne ``corrects_id``); berichtigt wird mit einer neuen Zeile, die auf die alte zeigt, mit Grund. append-only. ◄◄"""

    __tablename__ = "check_answers"
    __table_args__ = (
        CheckConstraint("point >= 0", name="ck_check_answers_point"),
        CheckConstraint("corrects_id IS NULL OR length(btrim(coalesce(reason, ''))) > 0",
                        name="ck_check_answers_reason"),
        Index("ix_check_answers_order", "order_id", "id"),
        Index("uq_check_answers_once", "fact_id", "point", unique=True, postgresql_where="corrects_id IS NULL"),
        Index("uq_check_answers_corrects", "corrects_id", unique=True, postgresql_where="corrects_id IS NOT NULL"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False)
    fact_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("step_facts.id", ondelete="RESTRICT"), nullable=False)
    point: Mapped[int] = mapped_column(Integer, nullable=False)
    #: Die Werte (Ja/Nein, Zahlen als Text, Text, der Name bei der Unterschrift) – bei einem Los die Stichprobe.
    values: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    #: Gut · nicht gut · leer (ohne Soll: festgehalten, R31).
    good: Mapped[Optional[bool]] = mapped_column(Boolean)
    #: Das Foto (ein Dokument) – die Antwort selbst bei «Foto», sonst das Bild, an dem geprüft wurde.
    document_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("documents.id", ondelete="RESTRICT"))
    #: Die Unterschrift von Hand (Schlüssel im Korb, ``attachments``).
    image: Mapped[Optional[str]] = mapped_column(String(200))
    #: Am Foto geprüft, nicht vor Ort (R35) – vermerkt.
    remote: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    #: Das Prüfmittel (ein Stück eines Betriebsmittels), freiwillig (Inhaber 21.12.2026).
    tool_piece_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("pieces.id", ondelete="RESTRICT"))
    corrects_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("check_answers.id", ondelete="RESTRICT"))
    reason: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class OrderDeviation(Base, TimestampMixin):
    """►► **Eine Abweichung im Auftrag – und ihre Entscheide** (E11, Migration 237; R34, R36–R38, §5.4). ◄◄
    Arten: ``early`` («vor der Prüfung gemacht», von selbst, mit Namen) · ``drop`` (ein Prüfpunkt fällt weg, mit
    Grund) · ``skip`` («nicht nötig» an einem Schritt mit Prüfpunkten – an der Tatsache ``fact_id``) · ``other``
    («anders gemacht», mit Grund, ``money`` = berührt Geld) · ``adopt`` / ``keep`` (die neue Fassung ``version_id``
    übernehmen bzw. behalten, mit Grund). Entscheide zeigen auf ihre Abweichung (``refers_id``), je Art einmal:
    ``confirm`` (die zweite Person, T8) · ``bill`` (verrechnet oder Kulanz: die Position ``voucher_line_id``, R38).
    append-only."""

    __tablename__ = "order_deviations"
    __table_args__ = (
        CheckConstraint("kind IN ('early', 'drop', 'skip', 'other', 'adopt', 'keep', 'confirm', 'bill')",
                        name="ck_order_deviations_kind"),
        CheckConstraint("(kind IN ('confirm', 'bill')) = (refers_id IS NOT NULL)", name="ck_order_deviations_refers"),
        CheckConstraint("kind NOT IN ('drop', 'other', 'keep') OR length(btrim(coalesce(reason, ''))) > 0",
                        name="ck_order_deviations_reason"),
        CheckConstraint("(kind = 'bill') = (voucher_line_id IS NOT NULL)", name="ck_order_deviations_bill"),
        CheckConstraint("(kind IN ('adopt', 'keep')) = (version_id IS NOT NULL)", name="ck_order_deviations_version"),
        Index("ix_order_deviations_order", "order_id", "id"),
        Index("uq_order_deviations_decided", "refers_id", "kind", unique=True,
              postgresql_where="refers_id IS NOT NULL"),
        Index("uq_order_deviations_version", "order_id", "version_id", unique=True,
              postgresql_where="version_id IS NOT NULL"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    step: Mapped[Optional[int]] = mapped_column(Integer)
    point: Mapped[Optional[int]] = mapped_column(Integer)
    piece_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("pieces.id", ondelete="RESTRICT"))
    fact_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("step_facts.id", ondelete="RESTRICT"))
    version_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("versions.id", ondelete="RESTRICT"))
    #: Berührt sie Geld? Dann fragt das System «verrechnen?» (R38).
    money: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reason: Mapped[Optional[str]] = mapped_column(Text)
    refers_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("order_deviations.id", ondelete="RESTRICT"))
    voucher_line_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("voucher_lines.id", ondelete="RESTRICT"))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
