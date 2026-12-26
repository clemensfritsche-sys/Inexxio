"""Was ein Artikel im Verkauf ist (Produkte, Stufe 1) – ``services/sales``."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import BigInteger, Boolean, CheckConstraint, ForeignKey, Index, Integer, Numeric, String, text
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
        CheckConstraint("price_eur > 0", name="ck_article_sales_eur"),
        CheckConstraint("weight_kg > 0 AND length_cm > 0 AND width_cm > 0 AND height_cm > 0",
                        name="ck_article_sales_parcel"),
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
    #: Nur für ein Teil: der Preis in Euro ohne MWST, für Anfragen aus dem Ausland – leer = keiner auf der Seite.
    price_eur: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2))
    #: Nur für ein Teil: was es für den Kunden tut, wozu es passt, und Name und Satz je weitere Sprache
    #: (``{"fr": {"name": …, "sentence": …}}``) – fehlt eine Sprache, steht dort das Deutsche.
    sentence: Mapped[Optional[str]] = mapped_column(String(120))
    fits: Mapped[Optional[str]] = mapped_column(String(160))
    translations: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    #: Das grobe 3D-Modell der Hülle (GLB) für Website und Geräteseite, im ERP aus dem STEP gerechnet; leer = keines.
    model_file_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("attachments.id", ondelete="RESTRICT"))
    #: Nur für ein Teil: Gewicht und Masse **verpackt** – daraus der Versand (``domain/shipping``).
    weight_kg: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 3))
    length_cm: Mapped[Optional[int]] = mapped_column(Integer)
    width_cm: Mapped[Optional[int]] = mapped_column(Integer)
    height_cm: Mapped[Optional[int]] = mapped_column(Integer)


class WebOrder(Base, TimestampMixin):
    """►► **Der Bestellzettel** (Migration 294, ``services/web_orders``): was jemand auf der Website zu welchem Preis
    bestellt. Er entsteht mit «Bestellen» und ist noch kein Auftrag; der entsteht mit der Zahlung (``order_id``), genau
    einer. Ohne Zahlung trägt der Zettel keine Personendaten (``buyer`` kommt erst mit ihr). ◄◄"""

    __tablename__ = "web_orders"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_web_orders_quantity"),
        CheckConstraint("price > 0 AND shipping >= 0", name="ck_web_orders_amounts"),
        Index("ix_web_orders_article", "article_object_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    #: Der Schlüssel der Seite «Ihre Bestellung» – unerratbar.
    token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    article_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    #: Für welches Gerät: das Stück, dessen Schild der Kunde gescannt hat; leer = keines.
    device_object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    #: Preis je Stück und Versand in CHF inkl. MWST, eingefroren mit «Bestellen».
    price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    shipping: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    pickup: Mapped[bool] = mapped_column(Boolean, nullable=False)
    language: Mapped[str] = mapped_column(String(2), nullable=False)
    #: Die AGB, die beim Bestellen galten (Dokument).
    terms_object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    #: Die Bezahlung beim Zahlungsdienst.
    session_id: Mapped[Optional[str]] = mapped_column(String(255), unique=True)
    order_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("orders.id", ondelete="RESTRICT"), unique=True)
    #: Wer bestellt hat, wie im Zahlfeld getippt: Name, Firma, Referenz, E-Mail, Telefon, Rechnungs- und Lieferadresse.
    buyer: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB)
