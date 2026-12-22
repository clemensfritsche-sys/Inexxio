"""Was in der MWST-Abrechnung von Hand dazukommt (Buchhaltung 1a, Migration 250) – alles Übrige ist abgeleitet."""

from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import BigInteger, CheckConstraint, Date, ForeignKey, Index, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base
from .base import TimestampMixin


class VatEntry(Base, TimestampMixin):
    """►► **Ein Betrag in Ziffer 410, 415 oder 420** – mit Grund und Beleg. ◄◄ Append-only: eine Rücknahme ist eine
    Gegenzeile (``voids_id``) mit ihrem eigenen Grund."""

    __tablename__ = "vat_entries"
    __table_args__ = (
        CheckConstraint("box IN ('410', '415', '420')", name="ck_vat_entries_box"),
        CheckConstraint("amount > 0", name="ck_vat_entries_amount"),
        CheckConstraint("length(btrim(reason)) > 0", name="ck_vat_entries_reason"),
        CheckConstraint("voids_id IS NOT NULL OR document_id IS NOT NULL", name="ck_vat_entries_paper"),
        CheckConstraint("extract(day FROM quarter) = 1 AND extract(month FROM quarter) IN (1, 4, 7, 10)",
                        name="ck_vat_entries_quarter"),
        Index("ix_vat_entries_company_quarter", "company_object_id", "quarter"),
        Index("uq_vat_entries_voids", "voids_id", unique=True, postgresql_where=text("voids_id IS NOT NULL")),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    #: Der erste Tag des Quartals.
    quarter: Mapped[date] = mapped_column(Date, nullable=False)
    box: Mapped[str] = mapped_column(String(3), nullable=False)
    #: Immer über 0 – ob er dazukommt oder abgeht, sagt die Ziffer (``domain/vat_return.BY_HAND``).
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    reason: Mapped[str] = mapped_column(String(200), nullable=False)
    document_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("documents.id", ondelete="RESTRICT"))
    voids_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("vat_entries.id", ondelete="RESTRICT"))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
