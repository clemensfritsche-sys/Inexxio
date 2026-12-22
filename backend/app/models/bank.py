"""Die Bank einer eigenen Gesellschaft (Buchhaltung 2a, Migration 252): Konten, Auszüge, jede Zeile. Der Stand ist abgeleitet."""

from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import (BigInteger, Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, Numeric, String, Text,
                        UniqueConstraint, text)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base
from .base import SoftDeleteMixin, TimestampMixin


class BankAccount(Base, TimestampMixin, SoftDeleteMixin):
    """►► **Ein Bankkonto** – seine IBAN (kompakt) und Währung. ◄◄ Entfernt heisst ausgeblendet; dieselbe IBAN später wieder
    hinzugefügt ist ein neues Konto und beginnt mit seinem ersten Auszug von vorn."""

    __tablename__ = "bank_accounts"
    __table_args__ = (
        CheckConstraint("currency IN ('CHF', 'EUR')", name="ck_bank_accounts_currency"),
        Index("uq_bank_accounts_iban", "iban", unique=True, postgresql_where=text("is_active")),
        Index("ix_bank_accounts_company", "company_object_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    iban: Mapped[str] = mapped_column(String(34), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    #: Bei der Bank aufgelöst: danach kommt kein Auszug mehr, die Zeilen bleiben (Migration 254).
    closed_on: Mapped[Optional[date]] = mapped_column(Date)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class BankStatement(Base, TimestampMixin):
    """►► **Ein gelesener Auszug** (bzw. eine Seite davon) mit Anfangs- und Schlussstand, wie die Bank sie nennt. ◄◄ Append-only."""

    __tablename__ = "bank_statements"
    __table_args__ = (
        CheckConstraint("start_on <= end_on", name="ck_bank_statements_span"),
        UniqueConstraint("account_id", "mark", name="uq_bank_statements_mark"),
        Index("ix_bank_statements_document", "document_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("bank_accounts.id", ondelete="RESTRICT"), nullable=False)
    #: Woran derselbe Auszug wiedererkannt wird (``domain/bank.Statement.mark``).
    mark: Mapped[str] = mapped_column(Text, nullable=False)
    #: Die Auszugsnummer der Bank, die Seite, und ob es die letzte ist.
    number: Mapped[Optional[str]] = mapped_column(Text)
    page: Mapped[int] = mapped_column(Integer, nullable=False)
    last_page: Mapped[bool] = mapped_column(Boolean, nullable=False)
    start_on: Mapped[date] = mapped_column(Date, nullable=False)
    end_on: Mapped[date] = mapped_column(Date, nullable=False)
    opening: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    closing: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    document_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("documents.id", ondelete="RESTRICT"), nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class BankLine(Base, TimestampMixin):
    """►► **Eine Zeile des Auszugs** – Minus heisst Belastung, in der Währung des Kontos. ◄◄ Append-only; jede Buchung der Bank
    steht je Konto genau einmal (``entry`` mit der Stelle der Zeile darin)."""

    __tablename__ = "bank_lines"
    __table_args__ = (
        CheckConstraint("amount <> 0", name="ck_bank_lines_amount"),
        UniqueConstraint("account_id", "entry", "position", name="uq_bank_lines_entry"),
        Index("ix_bank_lines_account_day", "account_id", "booked_on"),
        Index("ix_bank_lines_statement", "statement_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("bank_accounts.id", ondelete="RESTRICT"), nullable=False)
    statement_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("bank_statements.id", ondelete="RESTRICT"), nullable=False)
    entry: Mapped[str] = mapped_column(Text, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    #: Dieselbe Referenz der Bank, mit der eine Zahlung aus der Datei gebucht ist (``money_events.reference``).
    key: Mapped[str] = mapped_column(Text, nullable=False)
    booked_on: Mapped[date] = mapped_column(Date, nullable=False)
    value_on: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    reference: Mapped[Optional[str]] = mapped_column(Text)
    party: Mapped[Optional[str]] = mapped_column(Text)
    text: Mapped[Optional[str]] = mapped_column(Text)
    #: Ein Storno der Bank (``RvslInd``).
    reversal: Mapped[bool] = mapped_column(Boolean, nullable=False)


class BankExplanation(Base, TimestampMixin):
    """►► **Was eine Bankzeile ist** (Buchhaltung 2b, Migration 253) ◄◄ – ein Wort (``domain/bank_words``), die Zeilen, die Zahlungen
    dahinter und das Geldereignis, das dabei entstand. Append-only: zurückgenommen wird mit einer eigenen Zeile (``undoes_id``)."""

    __tablename__ = "bank_explanations"
    __table_args__ = (
        CheckConstraint("cardinality(line_ids) > 0", name="ck_bank_explanations_lines"),
        CheckConstraint("undoes_id IS NULL OR length(btrim(coalesce(note, ''))) > 0", name="ck_bank_explanations_undo"),
        Index("uq_bank_explanations_undoes", "undoes_id", unique=True),
        Index("uq_bank_explanations_event", "money_event_id", unique=True),
        Index("ix_bank_explanations_company", "company_object_id"),
        Index("ix_bank_explanations_lines", "line_ids", postgresql_using="gin"),
        Index("ix_bank_explanations_document", "document_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    word: Mapped[str] = mapped_column(String(20), nullable=False)
    #: Mehrere nur beim Lohnlauf (die Bank bucht je Person) und beim Übertrag (eine Zeile je Konto).
    line_ids: Mapped[list[int]] = mapped_column(ARRAY(BigInteger), nullable=False)
    #: Die Geldereignisse dahinter, die es schon gab bzw. die mit der Rechnung entstanden.
    event_ids: Mapped[list[int]] = mapped_column(ARRAY(BigInteger), nullable=False)
    #: Das Geldereignis «Bankbuchung» dieser Erklärung – leer, wo nur verknüpft ist.
    money_event_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("money_events.id", ondelete="RESTRICT"))
    document_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("documents.id", ondelete="RESTRICT"))
    #: Der Satz dazu – an einer Rücknahme ihr Grund.
    note: Mapped[Optional[str]] = mapped_column(String(200))
    undoes_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("bank_explanations.id", ondelete="RESTRICT"))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class Takeover(Base, TimestampMixin):
    """►► **Der Kauf des Betriebs** (Buchhaltung 2b) – Preis und Aufteilung, am Tag der Übergabe. ◄◄ Append-only; falsch erfasst
    ist er mit einer Gegenbuchung aufgehoben."""

    __tablename__ = "takeovers"
    __table_args__ = (
        CheckConstraint("price = assets + goods + claims + goodwill - debts AND price > 0", name="ck_takeovers_sum"),
        UniqueConstraint("money_event_id", name="uq_takeovers_event"),
        Index("ix_takeovers_company", "company_object_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    money_event_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("money_events.id", ondelete="RESTRICT"), nullable=False)
    seller: Mapped[str] = mapped_column(String(200), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    assets: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    goods: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    claims: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    goodwill: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    debts: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
