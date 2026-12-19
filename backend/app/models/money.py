"""Beleg und Geldereignis (Neubau E2, Migration 217; Zielbild Fassung 9 §6, R58–R68).

* ``Voucher`` – der Beleg: eine Partei, eine Richtung, **genau ein Ort** (Auftrag ODER eigene
  Gesellschaft mit Kostenart, R58 – Check), keine eigene Nummer (Abschnitt «Geld»).
* ``VoucherLine`` – eine Position (Leistung oder Ware) mit Steuercode (``domain/money``); Preis 0 nur
  mit Grund (R68, T7). Soft-Delete, solange nichts gestellt ist – gestellt ist eingefroren im
  Geldereignis und im Papier.
* ``MoneyEvent`` · ``MoneyLine`` – das Geldereignis in fester Form (L7, R64) mit Journalnummer je
  Gesellschaft (R5) und Beträgen je Steuercode; **append-only**.
* E3: eine Zahlung trägt ihren Weg (``method``) und die Referenz der Bank (``reference``, eindeutig je
  Gesellschaft), eine Gegenbuchung ihr Original (``reverses_id``, eindeutig), Ausbuchung und
  Gegenbuchung den Grund (``reason``) – Migration 218.
* ``Period`` – «abgeschlossen bis» je Gesellschaft (R66, T13); **append-only**.
"""

from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import (BigInteger, CheckConstraint, Date, ForeignKey, Index, Integer, Numeric, String,
                        UniqueConstraint, text)
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base
from .base import SoftDeleteMixin, TimestampMixin


class Voucher(Base, TimestampMixin):
    __tablename__ = "vouchers"
    __table_args__ = (
        CheckConstraint("(order_id IS NULL) <> (cost_kind IS NULL)", name="ck_vouchers_one_place"),
        CheckConstraint("direction IN ('in', 'out')", name="vouchers_direction_check"),
        CheckConstraint("due_days >= 0", name="vouchers_due_days_check"),
        Index("uq_vouchers_order_party", "order_id", "party_object_id", "direction", unique=True,
              postgresql_where=text("order_id IS NOT NULL")),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("orders.id", ondelete="RESTRICT"))
    #: Unsere Gesellschaft, die den Beleg stellt (bzw. an der er hängt, mit ``cost_kind``).
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    cost_kind: Mapped[Optional[str]] = mapped_column(String(60))
    party_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    #: ``in`` = Einnahme (wir stellen), ``out`` = Ausgabe (ab E6).
    direction: Mapped[str] = mapped_column(String(10), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    due_days: Mapped[int] = mapped_column(Integer, nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class VoucherLine(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "voucher_lines"
    __table_args__ = (
        Index("ix_voucher_lines_voucher", "voucher_id"),
        CheckConstraint("kind IN ('service', 'goods')", name="voucher_lines_kind_check"),
        CheckConstraint("zero_reason IN ('garantie', 'kulanz', 'muster', 'geschenk')",
                        name="voucher_lines_zero_reason_check"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    voucher_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("vouchers.id", ondelete="RESTRICT"), nullable=False)
    pos: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    text: Mapped[str] = mapped_column(String(500), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit: Mapped[Optional[str]] = mapped_column(String(20))
    #: Netto je Einheit in der Währung des Belegs.
    price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    tax_code: Mapped[str] = mapped_column(String(20), nullable=False)
    zero_reason: Mapped[Optional[str]] = mapped_column(String(20))


class MoneyEvent(Base, TimestampMixin):
    __tablename__ = "money_events"
    __table_args__ = (
        UniqueConstraint("company_object_id", "journal_no", name="uq_money_events_journal"),
        Index("ix_money_events_voucher", "voucher_id"),
        CheckConstraint("journal_no >= 1", name="money_events_journal_no_check"),
        CheckConstraint(
            "kind IN ('invoice', 'deposit', 'partial', 'final', 'credit', 'payment', 'writeoff', "
            "'overpayment', 'offset', 'supplier_invoice', 'import', 'payroll', 'payment_file', "
            "'expenses')", name="money_events_kind_check"),
        CheckConstraint("extract(day FROM period) = 1", name="money_events_period_check"),
        CheckConstraint("currency = 'CHF' OR (rate IS NOT NULL AND rate_source IS NOT NULL "
                        "AND rate_date IS NOT NULL)", name="ck_money_events_rate"),
        CheckConstraint("kind NOT IN ('invoice', 'deposit', 'partial', 'final', 'credit') "
                        "OR document_id IS NOT NULL", name="ck_money_events_paper"),
        CheckConstraint("service_from IS NULL OR service_to IS NULL OR service_from <= service_to",
                        name="ck_money_events_service"),
        # E3 (Migration 218): Zahlung mit Weg, Gegenbuchung mit Original, Grund wo Pflicht.
        CheckConstraint("method IN ('bank', 'cash', 'card', 'online')",
                        name="money_events_method_check"),
        CheckConstraint("kind <> 'payment' OR method IS NOT NULL",
                        name="ck_money_events_payment_method"),
        CheckConstraint("(kind = 'offset') = (reverses_id IS NOT NULL)", name="ck_money_events_offset"),
        CheckConstraint("kind NOT IN ('writeoff', 'offset') OR length(btrim(coalesce(reason, ''))) > 0",
                        name="ck_money_events_reason"),
        Index("uq_money_events_reference", "company_object_id", "reference", unique=True,
              postgresql_where=text("reference IS NOT NULL")),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    #: Lückenlos je Gesellschaft (R5) – vergeben nur von ``services/journal`` unter Sperre.
    journal_no: Mapped[int] = mapped_column(Integer, nullable=False)
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    party_object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    payer_object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    voucher_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("vouchers.id", ondelete="RESTRICT"))
    #: Das Papier (Rechnung, Gutschrift: genau ihres, 1:1 – eindeutig).
    document_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("documents.id", ondelete="RESTRICT"), unique=True)
    doc_date: Mapped[date] = mapped_column(Date, nullable=False)
    tax_point: Mapped[date] = mapped_column(Date, nullable=False)
    #: Buchungsperiode: der erste Tag des Monats (R66).
    period: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 6))
    rate_source: Mapped[Optional[str]] = mapped_column(String(40))
    rate_date: Mapped[Optional[date]] = mapped_column(Date)
    service_from: Mapped[Optional[date]] = mapped_column(Date)
    service_to: Mapped[Optional[date]] = mapped_column(Date)
    supplier_number: Mapped[Optional[str]] = mapped_column(String(60))
    #: Der Weg einer Zahlung (``domain/money.METHODS``) – ``online`` bucht nur der Zahlungsdienst.
    method: Mapped[Optional[str]] = mapped_column(String(10))
    #: Referenz der Bank bzw. Kennung des Zahlungsdienstes – eindeutig je Gesellschaft.
    reference: Mapped[Optional[str]] = mapped_column(String(80))
    #: Die Gegenbuchung zeigt auf ihr Original – je Original genau eine (eindeutig).
    reverses_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("money_events.id", ondelete="RESTRICT"), unique=True)
    #: Der Grund – Pflicht an Ausbuchung und Gegenbuchung.
    reason: Mapped[Optional[str]] = mapped_column(String(200))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class MoneyLine(Base, TimestampMixin):
    __tablename__ = "money_lines"
    __table_args__ = (UniqueConstraint("money_event_id", "tax_code", name="uq_money_lines_code"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    money_event_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("money_events.id", ondelete="RESTRICT"), nullable=False)
    tax_code: Mapped[str] = mapped_column(String(20), nullable=False)
    #: Der Satz in Prozent, eingefroren (gilt nach Leistungsdatum, R63).
    rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    net: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    tax: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)


class Period(Base, TimestampMixin):
    __tablename__ = "periods"
    __table_args__ = (Index("ix_periods_company", "company_object_id", "closed_until"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    closed_until: Mapped[date] = mapped_column(Date, nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
