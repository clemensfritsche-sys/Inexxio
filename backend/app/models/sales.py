"""Was ein Artikel im Verkauf ist (Produkte, Stufe 1) – ``services/sales``."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import BigInteger, CheckConstraint, Index, Numeric, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base
from .base import TimestampMixin


class ArticleSale(Base, TimestampMixin):
    """►► **Der Verkauf eines Artikels** (Migration 290) – je Artikel höchstens eine Zeile, ohne Fassung änderbar.
    Bei einem Produkt mit Wahl gehören Fragen und Bilder der Website, hier steht der Preis; ein Teil steht ganz hier. ◄◄"""

    __tablename__ = "article_sales"
    __table_args__ = (
        CheckConstraint("price_from > 0", name="ck_article_sales_from"),
        CheckConstraint("price_to >= price_from", name="ck_article_sales_range"),
        # Der Platz einer Wahl gehört einem Artikel, ein Regal («teile-…») trägt viele.
        Index("ux_article_sales_place", "place", unique=True, postgresql_where=text("place NOT LIKE 'teile-%'")),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    article_object_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    #: Der Platz auf der Website (``assets/website_products.json``); leer = nicht auf der Website.
    place: Mapped[Optional[str]] = mapped_column(String(60))
    #: Die Spanne in CHF inkl. MWST, so wie sie auf der Website steht.
    price_from: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2))
    price_to: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2))
    #: Nur für ein Teil: was es für den Kunden tut, wozu es passt, und Name und Satz je weitere Sprache
    #: (``{"fr": {"name": …, "sentence": …}}``) – fehlt eine Sprache, steht dort das Deutsche.
    sentence: Mapped[Optional[str]] = mapped_column(String(120))
    fits: Mapped[Optional[str]] = mapped_column(String(160))
    translations: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
