"""Der Schritt im Auftrag und die Zeit auf der Aufgabe (Neubau E10a, Migration 235; R29, R36, R50, R57).

* ``StepFact`` – was an einem Schritt geschah: erledigt (je Stück, ohne Stück am Auftrag), «nicht nötig» (mit
  Grund) oder zurückgenommen (zeigt auf die Tatsache, die es aufhebt). append-only; der Stand ist abgeleitet
  (``domain/steps``).
* ``TaskTake`` – jedes «Nehmen» mit Zeitpunkt (``task_key`` leer = losgelassen). Die Stunden je Aufgabe sind
  abgeleitet (``services/task_time``): gestempelte Blöcke ab diesem Zeitpunkt bis zum nächsten.
* ``CheckAnswer`` · ``OrderDeviation`` (E11, Migration 237) – die Antworten auf Prüfpunkte und die Abweichungen mit
  ihren Entscheiden.
* ``StepUse`` (E12, Migration 238) – was ein «erledigt» genommen hat: Material mit Menge, ein Betriebsmittel belegt.
"""

from datetime import date, datetime
from typing import Optional

from decimal import Decimal

from sqlalchemy import (BigInteger, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, String,
                        Text)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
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
    #: Die feste Nummer des Schritts (``domain/steps.Line``): der Platz in der Fassung, ab 1001 ein Schritt nur in diesem Auftrag.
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
        CheckConstraint("until IS NULL OR until > at", name="ck_task_takes_until"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    person_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    #: Die genommene Aufgabe – leer: losgelassen.
    task_key: Mapped[Optional[str]] = mapped_column(String(120))
    #: Der Datensatz der Aufgabe (der Auftrag) – daran hängen die Stunden.
    object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    #: Gesetzt: eine **zugeordnete Spanne** (Zeitkarte, ``task_time.assign``) – die eigene Zeit von ``at`` bis ``until``
    #: gehört zu ``object_id`` (leer: ohne Auftrag), was auch «Nehmen» sagte; die jüngere Zuordnung gilt.
    until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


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
    ``confirm`` (die zweite Person, T8) · ``withdraw`` (ein Weglassen zurückgezogen oder abgelehnt, mit Grund) · ``bill`` (verrechnet oder Kulanz: die Position ``voucher_line_id``, R38).
    Eine Entnahme (E12, ``use_id``) wird ``bill`` (verrechnet, angerechnet) oder ``included`` (im Preis enthalten,
    beigestellt) – je Entnahme genau einmal. E13: ``proof`` – «ohne Nachweis gemacht – geprüft» an einem «erledigt»
    (``fact_id``, R47), je Tatsache einmal. ``added`` (Migration 302, R86): ein Schritt dazu, nur in diesem Auftrag – ``step`` ist
    seine feste Nummer, ``after_step`` der Schritt davor (0: am Anfang), ``content`` der Schritt. append-only."""

    __tablename__ = "order_deviations"
    __table_args__ = (
        CheckConstraint("kind IN ('early', 'drop', 'skip', 'other', 'adopt', 'keep', 'confirm', 'bill', 'included', "
                        "'proof', 'withdraw', 'added')", name="ck_order_deviations_kind"),
        CheckConstraint("kind <> 'proof' OR fact_id IS NOT NULL", name="ck_order_deviations_proof"),
        Index("uq_order_deviations_proof", "fact_id", unique=True, postgresql_where="kind = 'proof'"),
        CheckConstraint(
            "(kind IN ('confirm', 'withdraw') AND refers_id IS NOT NULL AND use_id IS NULL) "
            "OR (kind = 'bill' AND (refers_id IS NULL) <> (use_id IS NULL)) "
            "OR (kind = 'included' AND use_id IS NOT NULL AND refers_id IS NULL) "
            "OR (kind NOT IN ('confirm', 'withdraw', 'bill', 'included') AND refers_id IS NULL AND use_id IS NULL)",
            name="ck_order_deviations_refers"),
        CheckConstraint("kind NOT IN ('drop', 'other', 'keep', 'withdraw', 'added') OR length(btrim(coalesce(reason, ''))) > 0",
                        name="ck_order_deviations_reason"),
        CheckConstraint("(kind = 'bill') = (voucher_line_id IS NOT NULL)", name="ck_order_deviations_bill"),
        CheckConstraint("(kind IN ('adopt', 'keep')) = (version_id IS NOT NULL)", name="ck_order_deviations_version"),
        CheckConstraint("(kind = 'added') = (content IS NOT NULL) AND (kind = 'added') = (after_step IS NOT NULL) "
                        "AND (kind <> 'added' OR (step IS NOT NULL AND step > 1000 AND after_step >= 0))", name="ck_order_deviations_added"),
        Index("uq_order_deviations_added", "order_id", "step", unique=True, postgresql_where="kind = 'added'"),
        Index("ix_order_deviations_order", "order_id", "id"),
        Index("uq_order_deviations_decided", "refers_id", "kind", unique=True,
              postgresql_where="refers_id IS NOT NULL"),
        Index("uq_order_deviations_version", "order_id", "version_id", unique=True,
              postgresql_where="version_id IS NOT NULL"),
        Index("uq_order_deviations_use", "use_id", unique=True, postgresql_where="use_id IS NOT NULL"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    step: Mapped[Optional[int]] = mapped_column(Integer)
    #: Nur ``added``: nach welchem Schritt er steht, und was zu tun ist.
    after_step: Mapped[Optional[int]] = mapped_column(Integer)
    content: Mapped[Optional[dict]] = mapped_column(JSONB(none_as_null=True))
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
    #: Die Entnahme, über die entschieden ist (E12).
    use_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("step_uses.id", ondelete="RESTRICT"))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class StepUse(Base, TimestampMixin):
    """►► **Eine Entnahme** (E12, Migration 238; R11, R18, R40) – an genau einem «erledigt» (``fact_id``), je «Womit»
    des Schritts (``use``, ab 0) und Quellstück: Material mit ``quantity`` (verbraucht – der Rest bleibt im Stück),
    ein Betriebsmittel ohne Menge (belegt). Material mit Scan, sonst mit Grund. append-only; gilt, solange ihre Tatsache gilt. ◄◄"""

    __tablename__ = "step_uses"
    __table_args__ = (
        CheckConstraint("use >= 0", name="ck_step_uses_use"),
        CheckConstraint("quantity IS NULL OR quantity > 0", name="ck_step_uses_quantity"),
        CheckConstraint("scanned OR quantity IS NULL OR length(btrim(coalesce(reason, ''))) > 0", name="ck_step_uses_reason"),
        Index("ix_step_uses_order", "order_id", "id"),
        Index("ix_step_uses_piece", "piece_id"),
        Index("ix_step_uses_fact", "fact_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False)
    fact_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("step_facts.id", ondelete="RESTRICT"), nullable=False)
    use: Mapped[int] = mapped_column(Integer, nullable=False)
    #: Das Quellstück – Material, aus dem genommen wurde, bzw. das belegte Betriebsmittel.
    piece_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("pieces.id", ondelete="RESTRICT"), nullable=False)
    #: Die Menge in der Einheit des Artikels – leer: ein Betriebsmittel, belegt.
    quantity: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 3))
    scanned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reason: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class StepDate(Base, TimestampMixin):
    """►► **Der Termin eines Schritts** (E14, Migration 240; R52): ein Tag oder von–bis, Personen freiwillig. Der
    jüngste je Auftrag und Schritt gilt; ohne Tag = entfernt. Die Belegung daraus ist Auskunft, nie ein Tor (R53).
    append-only. ◄◄"""

    __tablename__ = "step_dates"
    __table_args__ = (
        CheckConstraint("step >= 1", name="ck_step_dates_step"),
        CheckConstraint("until IS NULL OR (day IS NOT NULL AND until > day)", name="ck_step_dates_span"),
        CheckConstraint("day IS NOT NULL OR cardinality(people) = 0", name="ck_step_dates_people"),
        CheckConstraint("reason IS NULL OR day IS NOT NULL", name="ck_step_dates_reason"),
        Index("ix_step_dates_order", "order_id", "step", "id"),
        Index("ix_step_dates_day", "day"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False)
    step: Mapped[int] = mapped_column(Integer, nullable=False)
    day: Mapped[Optional[date]] = mapped_column(Date)
    until: Mapped[Optional[date]] = mapped_column(Date)
    #: Wer eingetragen ist (Objektnummern) – leer: noch niemand.
    people: Mapped[list[int]] = mapped_column(ARRAY(BigInteger), nullable=False, default=list)
    #: «Ich muss warten» (Migration 300): worauf – leer: ein gewöhnlicher Termin.
    reason: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
