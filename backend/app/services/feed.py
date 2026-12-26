"""►►► **Die Liste für Google Shopping** (Produkte, Stufe 5) – ``/feeds/google-de.xml``. ◄◄◄

Sie entsteht bei jedem Abruf aus denselben Angaben wie die Website und enthält nur, was man dort gerade direkt bestellen kann
(``shop.offer``). Ist der Schalter aus, ist sie leer: es braucht keinen zweiten. Google liest Preis, Versand und Bestand von
hier und vergleicht sie mit der Produktseite, darum gibt es keinen eigenen Text und keinen eigenen Preis.
"""

from __future__ import annotations

from decimal import Decimal
from xml.sax.saxutils import escape

from sqlalchemy.orm import Session

from . import articles, inquiry, sales, shop, sites


def _item(base: str, page: str, part: sales.Part, found: shop.Offer) -> str:
    picture = base + part.pictures[0][1].replace("{w}", str(sales.WIDTHS[-1]))
    shipping = [("g:country", "CH"), ("g:price", f"{found.shipping:.2f} CHF")] if found.shipping is not None else None
    rows = [("g:id", str(part.number)), ("g:title", part.name), ("g:description", part.sentence or part.name),
            ("g:link", f"{base}{page}/{part.slug}-{part.number}"), ("g:image_link", picture), ("g:availability", "in_stock"),
            ("g:price", f"{Decimal(part.price):.2f} CHF"), ("g:condition", "new"), ("g:brand", "INEXXIO"), ("g:mpn", str(part.number))]
    out = "".join(f"<{k}>{escape(v)}</{k}>" for k, v in rows)
    if shipping:
        out += "<g:shipping>" + "".join(f"<{k}>{escape(v)}</{k}>" for k, v in shipping) + "</g:shipping>"
    return f"<item>{out}</item>"


def google(db: Session, lang: str) -> str:
    """Die Liste in einer Sprache als RSS 2.0, wie das Merchant Center sie abholt."""
    base, page = sites.website_url(), inquiry.words(lang)["pages"]["parts"]
    items = []
    for part in sales.parts(db, lang):
        found = articles.get(db, part.number)
        got = shop.offer(db, found, sales.of(db, found))
        # Nur abholen gibt es bei Google nicht als Versand: solche Teile stehen nur auf der Website.
        if got is not None and got.shipping is not None:
            items.append(_item(base, page, part, got))
    return ('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:g="http://base.google.com/ns/1.0"><channel>'
            f"<title>INEXXIO</title><link>{escape(base + page)}</link><description>INEXXIO</description>{''.join(items)}</channel></rss>")
