"""Konten bei Anbietern (U117, Migration 297) – womit wir dort angemeldet sind, nie ein Passwort (``domain/logins``)."""

from typing import Optional

from sqlalchemy import BigInteger, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base
from .base import SoftDeleteMixin, TimestampMixin


class Login(Base, TimestampMixin, SoftDeleteMixin):
    """►► **Ein Konto bei einer fremden Firma.** ◄◄ Entfernt heisst ausgeblendet; je Firma jede E-Mail höchstens einmal."""

    __tablename__ = "logins"
    __table_args__ = (
        Index("uq_logins_company_email", "company_object_id", text("COALESCE(email, '')"), unique=True,
              postgresql_where=text("is_active")),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(160))
    via: Mapped[str] = mapped_column(String(20), nullable=False)
    #: Leer = noch offen.
    second: Mapped[Optional[str]] = mapped_column(String(20))
    #: Wie sie **beim Anbieter** steht – darum kein Verweis auf eine Person: wechselt deren Nummer, steht dort noch die alte.
    phone: Mapped[Optional[str]] = mapped_column(String(40))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
