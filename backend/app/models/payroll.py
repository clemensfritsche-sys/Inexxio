"""Lohn – Personalangaben und Sätze der Gesellschaft (Migration 207, Lohn-Bauplan §6.2/§6.3).

Beide **append-only** (``domain/log.APPEND_ONLY``): eine Änderung ist eine neue Zeile.

* ``staff_facts`` – eine lohnrelevante Angabe einer Person ab Stichtag (``domain/staff_facts``):
  je Art und Schlüssel EINE Kette, jede neue Zeile ersetzt die vorige (``replaces_id``,
  eindeutig; die erste Zeile einer Kette ist ebenso eindeutig). Bestätigt = ``confirmed_by``.
* ``pay_rates`` – je eigene Gesellschaft und Stichtag der **ganze** Satz (``domain/payroll.Rates``).

``value`` und ``rates`` sind geheim im Log (``domain/log.SECRET_BY_TABLE``).
"""

from datetime import date
from typing import Any, Optional

from sqlalchemy import BigInteger, Boolean, Date, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base
from .base import TimestampMixin


class StaffFact(Base, TimestampMixin):
    __tablename__ = "staff_facts"
    __table_args__ = (
        Index("ix_staff_facts_person", "person_object_id", "kind"),
        Index("uq_staff_facts_replaces", "replaces_id", unique=True,
              postgresql_where=text("replaces_id IS NOT NULL")),
        # Die erste Zeile einer Kette gibt es je Person, Art und Schlüssel nur einmal.
        Index("uq_staff_facts_root", "person_object_id", "kind", "key", unique=True,
              postgresql_where=text("replaces_id IS NULL")),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    person_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    #: Der Schlüssel innerhalb der Art (Kind: «1», «2» …; Zulage: der Schlüssel des Kindes) –
    #: leer, wo es je Person nur eine gibt.
    key: Mapped[str] = mapped_column(String(24), nullable=False, server_default="")
    #: Das Datum der Tatsache (Heirat, Geburt, ab wann es gilt).
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    value: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    #: Wer bestätigt hat (``user_profiles.id``) – leer: gemeldet, gilt noch nicht.
    confirmed_by: Mapped[Optional[int]] = mapped_column(BigInteger)
    replaces_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("staff_facts.id", ondelete="RESTRICT"))
    #: **Berichtigung**: die Vorgängerin galt nie so – sie zählt an keinem Tag mehr (sonst: ab
    #: dem Stichtag geändert, davor gilt die Vorgängerin). Ein leerer Wert heisst «gibt es nicht».
    correction: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class PayRate(Base, TimestampMixin):
    __tablename__ = "pay_rates"
    __table_args__ = (
        Index("ix_pay_rates_company_from", "company_object_id", "valid_from"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    #: Ab diesem Tag (immer der 1. eines Monats).
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    rates: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
