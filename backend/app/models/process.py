"""Vorlage, Fassung, Auftrag (Neubau E2, Migration 217; Zielbild Fassung 9 §3.1, §5).

* ``Template`` – die Vorlage (eigene Objektnummer): «so machen wir es immer».
* ``Version`` – die Fassung «<Nummer>-<n>» eines Dings (Vorlage, ab E8 auch Artikel): eingefrorener
  Inhalt (``domain/template``), Grund, wer. **append-only** (R19, ``domain/log.APPEND_ONLY``);
  ``n`` lückenlos je Ding (R3, Vergabe unter Sperre, eindeutig).
* ``Order`` – der Auftrag nach einer Vorlage-Fassung; die Fassung ändert sich nie (R24, Trigger
  ``trg_orders_version_fixed``).
"""

from datetime import date
from typing import Any, Optional

from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base
from .base import TimestampMixin


class Template(Base, TimestampMixin):
    __tablename__ = "templates"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    object_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    #: Der Name des Entwurfs – nur **bis zur ersten Fassung**; danach leer, den Namen trägt die
    #: Fassung (``versions.name``, ``services/templates.NAME``).
    name: Mapped[Optional[str]] = mapped_column(String(200))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class Version(Base, TimestampMixin):
    __tablename__ = "versions"
    __table_args__ = (
        UniqueConstraint("thing_object_id", "n", name="uq_versions_thing_n"),
        CheckConstraint("n >= 1", name="versions_n_check"),
        CheckConstraint("length(btrim(reason)) > 0", name="versions_reason_check"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    #: Das Ding, dessen Fassung es ist (Objektnummer der Vorlage bzw. des Artikels).
    thing_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    n: Mapped[int] = mapped_column(Integer, nullable=False)
    #: Der Name, den das Ding mit dieser Fassung trägt – er ändert sich nur mit einer neuen Fassung.
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    #: Wer freigab (``user_profiles.id``).
    released_by: Mapped[int] = mapped_column(BigInteger, nullable=False)


class Article(Base, TimestampMixin):
    """►► **Der Artikel** (E8, Migration 233) – was er IST, trägt seine Fassung (``versions``, ``domain/article``); hier
    steht nur, wie wir mit ihm umgehen: ohne Fassung änderbar (Mindestbestand, Prüfintervall, Garantie, aktiviert). ◄◄"""

    __tablename__ = "articles"
    __table_args__ = (
        CheckConstraint("replaces_object_id IS NULL OR replaces_object_id <> object_id", name="ck_articles_replaces"),
        CheckConstraint("min_stock IS NULL OR min_stock >= 0", name="ck_articles_min_stock"),
        CheckConstraint("check_months IS NULL OR check_months BETWEEN 1 AND 240", name="ck_articles_check_months"),
        CheckConstraint("deadline_lead_days IS NULL OR deadline_lead_days BETWEEN 0 AND 365",
                        name="ck_articles_lead_days"),
        CheckConstraint("check_meter IS NULL OR check_meter BETWEEN 1 AND 1000000", name="ck_articles_check_meter"),
        CheckConstraint("warranty_months IS NULL OR warranty_months BETWEEN 1 AND 240",
                        name="ck_articles_warranty_months"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    object_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    #: Der Name des Entwurfs – nur bis zur ersten Fassung, danach trägt ihn die Fassung (wie bei der Vorlage).
    name: Mapped[Optional[str]] = mapped_column(String(200))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
    #: Der Artikel, den dieser ersetzt (R20: «austauschbar: Nein» gibt eine neue Nummer) – eine Tatsache beim
    #: Anlegen; «ersetzt durch» am alten ist daraus abgeleitet. Höchstens ein Nachfolger je Artikel.
    replaces_object_id: Mapped[Optional[int]] = mapped_column(BigInteger, unique=True)
    min_stock: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 3))
    check_months: Mapped[Optional[int]] = mapped_column(Integer)
    #: E14: das Prüfintervall am Zähler (Betriebsstunden, Kilometer) – mit «check_months» gilt das frühere (R55).
    check_meter: Mapped[Optional[int]] = mapped_column(Integer)
    #: E14: womit eine Frist an einem Stück startet (Objektnummer der Vorlage) und wie viele Tage vorher sie sich
    #: meldet (leer = ``domain/deadline.LEAD_DEFAULT``).
    deadline_template_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    deadline_lead_days: Mapped[Optional[int]] = mapped_column(Integer)
    warranty_months: Mapped[Optional[int]] = mapped_column(Integer)


class VersionConfirmation(Base, TimestampMixin):
    """►► **Die zweite Person bestätigt eine Fassung** (R22, T9) – append-only, je Fassung genau einmal; erst danach
    gilt sie (``domain/article.states``). ◄◄"""

    __tablename__ = "version_confirmations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    version_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("versions.id", ondelete="RESTRICT"), unique=True, nullable=False)
    #: Wer bestätigte (``user_profiles.id``) – nie, wer freigab.
    confirmed_by: Mapped[int] = mapped_column(BigInteger, nullable=False)


class Order(Base, TimestampMixin):
    __tablename__ = "orders"
    __table_args__ = (
        Index("ix_orders_party", "party_object_id"),
        Index("ix_orders_belongs_to", "belongs_to"),
        Index("ix_orders_deadline", "deadline_document_id", postgresql_where="deadline_document_id IS NOT NULL"),
        CheckConstraint("belongs_to IS NULL OR belongs_to <> object_id", name="orders_check"),
        # E15 (Migration 241): je Kette und Termin höchstens ein Auftrag (R74).
        Index("uq_orders_loop", "loop_order_id", "loop_on", unique=True, postgresql_where="loop_order_id IS NOT NULL"),
        CheckConstraint("(loop_order_id IS NULL) = (loop_on IS NULL)", name="ck_orders_loop"),
        CheckConstraint("loop_to IS NULL OR (loop_on IS NOT NULL AND loop_to >= loop_on)", name="ck_orders_loop_to"),
        CheckConstraint("loop_order_id IS NULL OR loop_order_id <> id", name="ck_orders_loop_self"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    object_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    version_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("versions.id", ondelete="RESTRICT"), nullable=False)
    #: Für wen (eine Person – es bestellt immer eine Person).
    party_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    #: Welche unserer Gesellschaften ihn führt (stellt den Beleg).
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String(200))
    #: Bestellt die Person für ihre Firma (``True``) oder privat? Nur mit Firma wirksam
    #: (``services/money.billing``); änderbar bis zum ersten Papier (``money.buyer_problem``).
    business: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    #: Termin am Start («nicht vor») und am Schluss («fertig bis») – R52.
    not_before: Mapped[Optional[date]] = mapped_column(Date)
    due: Mapped[Optional[date]] = mapped_column(Date)
    #: «Gehört zu»: Objektnummer eines anderen Auftrags (R46; ohne Zyklus – Dienst).
    belongs_to: Mapped[Optional[int]] = mapped_column(BigInteger)
    #: E14: die Frist (Dokument mit «gültig bis»), für die er gestartet wurde – solange er läuft, ruht sie (R54).
    deadline_document_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("documents.id", ondelete="RESTRICT"))
    #: ►► E15: aus welcher Wiederholung er entstand – die Wurzel der Kette – und für welchen Termin. ◄◄
    loop_order_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("orders.id", ondelete="RESTRICT"))
    loop_on: Mapped[Optional[date]] = mapped_column(Date)
    #: E15: nur eine **Mietperiode** trägt ihr Ende – sie hat weder Schritte noch Stücke, nur Zeitraum und Rechnung.
    loop_to: Mapped[Optional[date]] = mapped_column(Date)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class OrderLoop(Base, TimestampMixin):
    """►► **Die Wiederholung eines Auftrags** (E15, Migration 241; R74, R76) – an der Wurzel der Kette; die jüngste Zeile
    gilt («Kündigen zum» ist eine neue Zeile mit ``until`` und Grund). append-only. ◄◄"""

    __tablename__ = "order_loops"
    __table_args__ = (
        CheckConstraint("every IN ('week', 'month', 'quarter', 'half', 'year')", name="ck_order_loops_every"),
        CheckConstraint("until IS NULL OR until >= first_on", name="ck_order_loops_until"),
        Index("ix_order_loops_order", "order_id", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False)
    every: Mapped[str] = mapped_column(String(8), nullable=False)
    #: Der Termin, den die Wurzel selbst abdeckt («Erste Lieferung am» bzw. «Miete ab»).
    first_on: Mapped[date] = mapped_column(Date, nullable=False)
    #: Das Ende – leer: bis auf Widerruf.
    until: Mapped[Optional[date]] = mapped_column(Date)
    #: Eine Miete (eine Position mit dem Code «Vermietung», als die Kette begann).
    rent: Mapped[bool] = mapped_column(Boolean, nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
