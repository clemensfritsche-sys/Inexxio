"""►►► **Der Verkauf eines Artikels – EINE Stelle** (Projektakte ``docs/konzept/produkte.md``, Stufe 1). ◄◄◄

Ein Artikel nimmt auf der Website einen **Platz** ein («Heukran: Brückenkran») und trägt eine **Spanne**. Welche Plätze
es gibt, sagt die Website (``website/src/config/products.mjs`` → ``assets/website_products.json``); Fragen, Bilder und
Übersetzungen stehen dort, der Preis nur hier.

- **Öffentlich ist nur, was stimmt** (``public_problem``): Platz, beide Beträge, Artikel nicht ersetzt und kein
  Betriebsmittel. Fehlt etwas, zeigt die Website keinen Betrag – nie einen halben.
- **Ein Tippfehler geht nicht hinaus**: «bis» ist höchstens das Vierfache von «von» (``WIDEST``).
- Die öffentliche Antwort nennt nie Artikelnummer oder Namen.
"""

from __future__ import annotations

import json
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any, NamedTuple, Optional

from sqlalchemy.orm import Session

from ..domain.errors import Conflict, Invalid
from ..models import Article, ArticleSale
from . import articles, objects, versions

#: Weiter auseinander ist keine Auskunft, sondern ein Tippfehler («3» statt «35000»).
WIDEST = 4


class Span(NamedTuple):
    low: Decimal
    high: Decimal


@lru_cache
def places() -> dict[str, str]:
    """Die Plätze der Website: Schlüssel → Wort im ERP."""
    path = Path(__file__).resolve().parent.parent / "assets" / "website_products.json"
    return json.loads(path.read_text("utf-8"))["places"]


def of(db: Session, found: Article) -> Optional[ArticleSale]:
    return db.query(ArticleSale).filter(ArticleSale.article_object_id == found.object_id).first()


def public_problem(db: Session, found: Article, row: Optional[ArticleSale]) -> Optional[str]:
    """Warum die Website zu diesem Artikel keinen Betrag zeigt – ``None``: sie zeigt ihn."""
    if row is None or row.place is None:
        return "Der Artikel steht nicht auf der Website."
    if row.place not in places():
        return "Diesen Platz gibt es auf der Website nicht mehr."
    if articles.successor(db, found) is not None:
        return "Der Artikel ist ersetzt. Der Nachfolger gehört auf die Website."
    latest = versions.latest(db, found.object_id)
    if latest is not None and latest.content.get("asset"):
        return "Ein Betriebsmittel verkaufen wir nicht."
    if row.price_from is None or row.price_to is None:
        return "Es fehlt der Preis (von und bis). Bis dahin steht auf der Website kein Betrag."
    return None


def _assert_place(db: Session, found: Article, place: str) -> None:
    if place not in places():
        raise Invalid(f"«{place}» gibt es auf der Website nicht. Möglich: {', '.join(places())}.", field="place")
    other = (db.query(ArticleSale.article_object_id)
             .filter(ArticleSale.place == place, ArticleSale.article_object_id != found.object_id).scalar())
    if other is not None:
        holder = articles.by_object_id(db, other)
        name = articles.name_of(db, holder) if holder else ""
        raise Conflict(f"«{places()[place]}» zeigt schon den Artikel {objects.obj_nr(other)} «{name}». "
                       "Nehmen Sie ihn dort zuerst weg.", field="place")


def _assert_span(low: Optional[Decimal], high: Optional[Decimal]) -> None:
    if low is None or high is None:
        return
    if high < low:
        raise Invalid("«Bis» ist kleiner als «von».", field="price_to")
    if high > low * WIDEST:
        raise Invalid(f"«Bis» ist mehr als das {WIDEST}-Fache von «von». Stimmt eine Zahl nicht?", field="price_to")


def update(db: Session, found: Article, fields: dict[str, Any]) -> Optional[ArticleSale]:
    """Platz und Spanne setzen – was fehlt, bleibt, wie es ist."""
    row = of(db, found)
    now = {k: fields.get(k, getattr(row, k, None)) for k in ("place", "price_from", "price_to")}
    if now["place"] is not None and "place" in fields:
        _assert_place(db, found, now["place"])
    _assert_span(now["price_from"], now["price_to"])
    if row is None:
        if not any(v is not None for v in now.values()):
            return None
        row = ArticleSale(article_object_id=found.object_id)
        db.add(row)
    for key, value in now.items():
        setattr(row, key, value)
    db.flush()
    return row


def spans(db: Session) -> dict[str, Span]:
    """Was die Website zeigt: Platz → Spanne, nur Vollständiges."""
    rows = db.query(ArticleSale).filter(ArticleSale.place.isnot(None), ArticleSale.price_from.isnot(None),
                                        ArticleSale.price_to.isnot(None)).order_by(ArticleSale.place).all()
    out = {}
    for row in rows:
        found = articles.by_object_id(db, row.article_object_id)
        if found is not None and public_problem(db, found, row) is None:
            out[row.place] = Span(row.price_from, row.price_to)
    return out
