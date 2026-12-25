"""Was ein Artikel im Verkauf ist (Produkte, Stufe 1) – ``services/sales``."""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from sqlalchemy import BigInteger, CheckConstraint, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base
from .base import TimestampMixin


class ArticleSale(Base, TimestampMixin):
    """►► **Der Verkauf eines Artikels** (Migration 290) – je Artikel höchstens eine Zeile, ohne Fassung änderbar.
    Fragen, Bilder und Wörter der Seite gehören der Website; hier steht nur, was sich im Geschäft ändert. ◄◄"""

    __tablename__ = "article_sales"
    __table_args__ = (
        CheckConstraint("price_from > 0", name="ck_article_sales_from"),
        CheckConstraint("price_to >= price_from", name="ck_article_sales_range"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    article_object_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    #: Der Platz auf der Website (``assets/website_products.json``); leer = nicht auf der Website.
    place: Mapped[Optional[str]] = mapped_column(String(60), unique=True)
    #: Die Spanne in CHF inkl. MWST, so wie sie auf der Website steht.
    price_from: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2))
    price_to: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2))
