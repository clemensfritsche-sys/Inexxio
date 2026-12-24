"""Lohn – Personalangaben und Sätze der Gesellschaft (Migration 207, Lohn-Bauplan §6.2/§6.3).

Beide **append-only** (``domain/log.APPEND_ONLY``): eine Änderung ist eine neue Zeile.

* ``staff_facts`` – eine lohnrelevante Angabe einer Person ab Stichtag (``domain/staff_facts``):
  je Art und Schlüssel EINE Kette, jede neue Zeile ersetzt die vorige (``replaces_id``,
  eindeutig; die erste Zeile einer Kette ist ebenso eindeutig). Bestätigt = ``confirmed_by``.
* ``pay_rates`` – je eigene Gesellschaft und Stichtag der **ganze** Satz (``domain/payroll.Rates``).
* ``wage_slips`` – die freigegebene Abrechnung je Person, Gesellschaft und Monat (Migration 209):
  eingefroren, ein Neu-Freigeben ersetzt sie (``replaces_id``).
* ``pay_lines`` – Zeilen von Hand je Person und Monat; zurückgenommen mit ``voids_id``.

``value``, ``rates``, ``slip``, ``amount`` und ``reason`` sind geheim im Log
(``domain/log.SECRET_BY_TABLE``).
"""

from datetime import date
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import BigInteger, Boolean, CheckConstraint, Date, ForeignKey, Index, Numeric, SmallInteger, String, Text, text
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


class WageSlip(Base, TimestampMixin):
    __tablename__ = "wage_slips"
    __table_args__ = (
        Index("ix_wage_slips_company_month", "company_object_id", "month"),
        Index("ix_wage_slips_person", "person_object_id", "month"),
        Index("uq_wage_slips_replaces", "replaces_id", unique=True,
              postgresql_where=text("replaces_id IS NOT NULL")),
        # Je Person, Gesellschaft, Monat und Art gibt es nur eine erste Abrechnung – ausser beim Nachlauf (``late``):
        # nach der Datei des einen kann im selben Monat ein weiterer nötig sein (Migration 264).
        Index("uq_wage_slips_root", "person_object_id", "company_object_id", "month", "kind",
              unique=True, postgresql_where=text("replaces_id IS NULL AND kind <> 'late'")),
        # E7 (Migration 232): das Geldereignis «Lohnlauf» der Freigabe.
        Index("ix_wage_slips_money_event", "money_event_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    person_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    #: Der Monat (immer der 1.).
    month: Mapped[date] = mapped_column(Date, nullable=False)
    #: ``regular`` (der Monat) · ``final`` (Schlussabrechnung) · ``late`` (Nachlauf: nur der Unterschied zu dem,
    #: was für den Austrittsmonat schon abgerechnet ist; ``month`` ist der Monat seiner Freigabe).
    kind: Mapped[str] = mapped_column(String(12), nullable=False)
    #: Die ganze Abrechnung, wie sie freigegeben wurde (``domain/payroll.Slip``).
    slip: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    #: Das Papier (``documents.id``, Feld ``pay.slip``).
    document_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("documents.id", ondelete="RESTRICT"))
    replaces_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("wage_slips.id", ondelete="RESTRICT"))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
    #: E7: das Geldereignis «Lohnlauf», mit dem diese Abrechnung freigegeben wurde (ältere: leer). Die Beträge
    #: stehen nur hier, im Journal nie (das Log hält ``slip`` geheim).
    money_event_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("money_events.id", ondelete="RESTRICT"))


class PayLine(Base, TimestampMixin):
    __tablename__ = "pay_lines"
    __table_args__ = (
        Index("ix_pay_lines_person_month", "person_object_id", "month"),
        Index("uq_pay_lines_voids", "voids_id", unique=True,
              postgresql_where=text("voids_id IS NOT NULL")),
        #: Eine Quittung wird genau einmal bestätigt – nach dem Zurücknehmen ein weiteres Mal (Migration 254).
        Index("uq_pay_lines_expense_document", "document_id", "booking_no", unique=True,
              postgresql_where=text("art = 'expenses' AND document_id IS NOT NULL")),
        CheckConstraint("vat IS NULL OR (art = 'expenses' AND vat > 0 AND vat < amount)", name="ck_pay_lines_vat"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    person_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    month: Mapped[date] = mapped_column(Date, nullable=False)
    #: Die Lohnart (``domain/payroll.WAGE_KINDS``, nur ``by_hand``).
    art: Mapped[str] = mapped_column(String(24), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    document_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("documents.id", ondelete="RESTRICT"))
    #: Die MWST auf der Quittung (nur ``expenses``) – Vorsteuer der Gesellschaft; leer = keine (Migration 250).
    vat: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2))
    #: Die wievielte Bestätigung derselben Quittung – gleich wie ``money_events.booking_no``.
    booking_no: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1, server_default=text("1"))
    #: Nimmt diese Zeile zurück (sie gilt dann nie).
    voids_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("pay_lines.id", ondelete="RESTRICT"))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class PayAkonto(Base, TimestampMixin):
    """►► **Das AHV-Akonto einer Periode** (Lohn 3, Soll d3 B4, Migration 212) – der Betrag der
    Akontorechnung der Kasse, wie der Admin ihn bezahlt meldet. ◄◄ Append-only; eine Berichtigung ist
    eine neue Zeile, es gilt die jüngste der Periode; ``amount`` geheim im Log – das Ereignis ``pay.akonto`` nennt nur die
    Periode und die Zeile. Gelesen vom Abgleich der AHV-Lohnbescheinigung (``payroll_year``)."""
    __tablename__ = "pay_akontos"
    __table_args__ = (
        Index("ix_pay_akontos_period", "company_object_id", "period"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    #: «2027-Q1» (vierteljährlich) oder «2027-01» (monatlich).
    period: Mapped[str] = mapped_column(String(7), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
