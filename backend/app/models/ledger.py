"""Buchhaltung 3a · 3b (Migration 254): die Umbuchung und die festgeschriebenen Buchungen – alle append-only.

Konten stehen nur hier, nie an einem Geldereignis (R77): die Übersetzung liest das Journal, sie ändert es nicht."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import (BigInteger, CheckConstraint, Date, ForeignKey, Index, Integer, Numeric, SmallInteger, String,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base
from .base import TimestampMixin


class LedgerMove(Base, TimestampMixin):
    """►► **Eine Umbuchung** – ein Betrag von einem Konto aufs andere, mit Grund. ◄◄ Zurückgenommen wird sie mit der
    Gegenbuchung ihres Geldereignisses."""

    __tablename__ = "ledger_moves"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_ledger_moves_amount"),
        CheckConstraint("debit <> credit", name="ck_ledger_moves_two"),
        CheckConstraint("length(btrim(reason)) > 0", name="ck_ledger_moves_reason"),
        UniqueConstraint("money_event_id", name="uq_ledger_moves_event"),
        Index("ix_ledger_moves_company", "company_object_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    money_event_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("money_events.id", ondelete="RESTRICT"), nullable=False)
    debit: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    credit: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    reason: Mapped[str] = mapped_column(String(200), nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class LedgerClosing(Base, TimestampMixin):
    """►► **Ein festgeschriebener Monat** – nach welchem gegengelesenen Kontenplan, und die Prüfsumme über seine Buchungen und
    den Monat davor. ◄◄"""

    __tablename__ = "ledger_closings"
    __table_args__ = (
        CheckConstraint("extract(day FROM month) = 1", name="ck_ledger_closings_month"),
        UniqueConstraint("company_object_id", "month", name="uq_ledger_closings_month"),
        Index("ix_ledger_closings_document", "document_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    month: Mapped[date] = mapped_column(Date, nullable=False)
    #: Prüfsumme des Kontenplans (``domain/ledger_plan.checksum``) und das Papier, auf dem ihn jemand gegenlas.
    plan: Mapped[str] = mapped_column(String(64), nullable=False)
    document_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("documents.id", ondelete="RESTRICT"), nullable=False)
    posts: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    previous: Mapped[Optional[str]] = mapped_column(String(64))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class LedgerPost(Base, TimestampMixin):
    """Eine festgeschriebene Buchung (Plus = Soll, Minus = Haben) – je Quelle und Konto genau eine."""

    __tablename__ = "ledger_posts"
    __table_args__ = (
        CheckConstraint("chf <> 0", name="ck_ledger_posts_chf"),
        UniqueConstraint("source", "account", name="uq_ledger_posts_source"),
        Index("ix_ledger_posts_closing", "closing_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    closing_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("ledger_closings.id", ondelete="RESTRICT"), nullable=False)
    #: ``domain/ledger.Posting.source`` – z. B. ``e12`` (Geldereignis 12), ``l5`` (Bankzeile 5).
    source: Mapped[str] = mapped_column(String(40), nullable=False)
    account: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    chf: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    day: Mapped[date] = mapped_column(Date, nullable=False)
    journal_no: Mapped[Optional[int]] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(String(200), nullable=False)
    object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
