"""Konformität (Migration 257, ``services/conformity``)."""

from typing import Any, Optional

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base
from .base import TimestampMixin


class ConformityEntry(Base, TimestampMixin):
    """►► **Eine Antwort in der Mappe eines Stücks** – ``point`` ist die Einordnung (``case``), die Angaben (``data``) oder ein Punkt
    aus ``domain/conformity.ALL``. ◄◄ Append-only: je Punkt gilt die jüngste Zeile."""

    __tablename__ = "conformity_entries"
    __table_args__ = (Index("ix_conformity_entries_piece", "piece_id", "point", "id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    piece_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("pieces.id", ondelete="RESTRICT"), nullable=False)
    point: Mapped[str] = mapped_column(String(20), nullable=False)
    value: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    #: ``False`` = von einem anderen Stück übernommen (``from_piece``), noch nicht für dieses angesehen.
    confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    from_piece: Mapped[Optional[int]] = mapped_column(BigInteger)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
