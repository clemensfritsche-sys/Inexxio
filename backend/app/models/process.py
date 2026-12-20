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

from sqlalchemy import BigInteger, Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, String, Text, UniqueConstraint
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


class Order(Base, TimestampMixin):
    __tablename__ = "orders"
    __table_args__ = (
        Index("ix_orders_party", "party_object_id"),
        Index("ix_orders_belongs_to", "belongs_to"),
        CheckConstraint("belongs_to IS NULL OR belongs_to <> object_id", name="orders_check"),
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
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
