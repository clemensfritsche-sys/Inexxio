"""Was in der MWST-Abrechnung von Hand dazukommt (Migration 250) und was freigegeben ist (251) – alles Übrige ist abgeleitet."""

from datetime import date
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import (BigInteger, Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, Numeric, String,
                        UniqueConstraint, text)
from sqlalchemy.dialects.postgresql import JSONB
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
    #: Wofür die Vorsteuer ist (Kostenart, ``domain/cost_kinds``) – sagt, welcher Aufwand sich ändert (Migration 254).
    cost_kind: Mapped[Optional[str]] = mapped_column(String(20))
    voids_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("vat_entries.id", ondelete="RESTRICT"))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class VatRelease(Base, TimestampMixin):
    """►► **Eine freigegebene Abrechnung** (Buchhaltung 1b, Migration 251) – eingefroren mit ihrer Datei. ◄◄ Append-only:
    eine neue Fassung desselben Quartals ist die nächste Nummer (``n``)."""

    __tablename__ = "vat_releases"
    __table_args__ = (
        CheckConstraint("n >= 1", name="ck_vat_releases_n"),
        CheckConstraint("extract(day FROM quarter) = 1 AND extract(month FROM quarter) IN (1, 4, 7, 10)",
                        name="ck_vat_releases_quarter"),
        UniqueConstraint("company_object_id", "quarter", "n", name="uq_vat_releases_n"),
        Index("uq_vat_releases_document", "document_id", unique=True),
        Index("uq_vat_releases_event", "money_event_id", unique=True),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    quarter: Mapped[date] = mapped_column(Date, nullable=False)
    n: Mapped[int] = mapped_column(Integer, nullable=False)
    #: Korrekturabrechnung: davor war schon eine eingereicht – sie ersetzt sie ganz.
    correction: Mapped[bool] = mapped_column(Boolean, nullable=False)
    payable: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    #: Jede Ziffer mit ihren Papieren, wie freigegeben, dazu die Einträge von Hand (``entries``, ihre Ids).
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    document_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("documents.id", ondelete="RESTRICT"), nullable=False)
    #: Das Geldereignis der Freigabe (Migration 254; ältere: leer) – es bucht die Steuer des Quartals auf die Schuld um.
    money_event_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("money_events.id", ondelete="RESTRICT"))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
