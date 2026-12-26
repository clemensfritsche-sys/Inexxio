"""►►► **Aus einer Anfrage der Website wird eine Offerte – ohne Abtippen** (Projektakte ``docs/konzept/produkte.md``). ◄◄◄

Die Anfrage trägt, was der Kunde gewählt hat (``messages.wish``: Produkt und Antworten, oder das Teil mit dem Preis, den er
sah; ``{}`` = nur Text). Daraus entsteht der **Entwurf** eines Auftrags (``draft``): Person, Titel, Position. Angelegt wird er
wie jeder andere (``orders.create`` mit ``inquiry``), vom Menschen.

- **Ein Preis steht nur da, wenn der Kunde einen festen sah** (ein Teil, netto umgerechnet). Aus einem Richtpreis wird nie
  einer: das Feld bleibt leer.
- **Die Verbindung ist «Betrifft»**: der Auftrag kommt an die Anfrage (``take``). So steht sie samt Fotos im Verlauf des
  Auftrags, und geht seine Offerte an den Kunden hinaus, ist die Anfrage beantwortet (``communication._ANSWERED``).
- **Je Anfrage ein Auftrag** (``taken``) – ein zweiter Klick legt keinen zweiten an.
- **Die Vorlage schlägt das ERP vor** (``_template``): die der letzten Offerte aus einer solchen Anfrage; sonst die einzige, die mit
  einer Offerte beginnt; sonst wählt der Mensch.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, NamedTuple, Optional

from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import currency, money
from ..domain import template as tpl
from ..domain.errors import Conflict, Invalid
from ..models import Message, MessageParty, Order, UserProfile, Version
from . import articles, communication, inquiry, objects, people, sales, templates


class Line(NamedTuple):
    text: str
    #: Netto in Franken – leer: der Kunde sah keinen festen Preis.
    price: str
    #: Der Artikel, wenn ein Teil gewählt war.
    article: Optional[int] = None


class Draft(NamedTuple):
    party: int
    title: str
    template: Optional[int]
    lines: list[Line]
    text: str


def taken(db: Session, ids: list[int]) -> dict[int, int]:
    """Welche dieser Nachrichten schon ein Auftrag sind: Nachricht → Nummer des Auftrags."""
    if not ids:
        return {}
    return {mid: nr for mid, nr in db.query(MessageParty.message_id, Order.object_id)
            .join(Order, Order.object_id == MessageParty.object_id)
            .filter(MessageParty.message_id.in_(ids), MessageParty.role == "about").order_by(Order.id.desc())}


def _of(db: Session, message_id: int, viewer: UserProfile) -> Message:
    msg = communication.readable(db, message_id, viewer)
    if msg.wish is None:
        raise Invalid("Diese Nachricht ist keine Anfrage der Website.", field="inquiry")
    return msg


def draft(db: Session, message_id: int, viewer: UserProfile) -> Draft:
    """►► Der Entwurf zu einer Anfrage – gespeichert wird nichts. ◄◄"""
    msg = _of(db, message_id, viewer)
    title, line = _wanted(db, msg.wish or {}, people.by_object_id(db, msg.sender_object_id))
    return Draft(msg.sender_object_id, title, _template(db, msg.wish or {}), [line] if line else [], msg.body or "")


def _wanted(db: Session, wish: dict[str, Any], person: Optional[UserProfile]) -> tuple[str, Optional[Line]]:
    """Titel und Position: das Teil in der Sprache der Person, das Produkt mit den Worten der Offerte."""
    if wish.get("part"):
        found = articles.by_object_id(db, int(wish["part"]))
        if found is None:
            return "", None
        name = articles.name_of(db, found)
        shown = sales.part(db, found.object_id, person.language if person and person.language else "de")
        return name, Line(shown.name if shown else name, _net(wish.get("price")), found.object_id)
    product = inquiry.PRODUCTS["products"].get(wish.get("product"))
    if product is None:
        return "", None
    chosen = wish.get("choice") or {}
    words = [o["offer"] for q in product["questions"] for o in q["options"] if o["id"] == chosen.get(q["id"]) and o.get("offer")]
    return product["name"], Line(", ".join([product["name"], *words]), "")


def _net(gross: Optional[str]) -> str:
    """Der Preis der Website ist inkl. MWST, eine Position ist netto."""
    if not gross:
        return ""
    rate = money.rate_of("normal", clock.today())
    return str(currency.round_to(Decimal(gross) / (1 + rate / 100), money.HOME_CURRENCY))


def _template(db: Session, wish: dict[str, Any]) -> Optional[int]:
    """Nach welcher Vorlage – was zuletzt für eine solche Anfrage gewählt wurde, sonst die einzige mit Offerte."""
    kind = Message.wish.has_key("part") if wish.get("part") else Message.wish["product"].astext == str(wish.get("product") or "")
    if wish:
        last = (db.query(Version.thing_object_id).join(Order, Order.version_id == Version.id)
                .join(MessageParty, MessageParty.object_id == Order.object_id).join(Message, Message.id == MessageParty.message_id)
                .filter(MessageParty.role == "about", Message.wish.isnot(None), kind).order_by(Order.id.desc()).limit(1).scalar())
        if last is not None and templates.valid(db, last) is not None:
            return last
    offering = [t.object_id for t in templates.listing(db)
                if (v := templates.valid(db, t.object_id)) and tpl.billing(dict(v.content or {})) in (tpl.OFFER, tpl.DEPOSIT)]
    return offering[0] if len(offering) == 1 else None


def take(db: Session, actor: UserProfile, order: Order, message_id: int) -> None:
    """►► Der Auftrag entsteht aus dieser Anfrage: sie betrifft ihn – genau einmal. ◄◄"""
    locks.xact(db, locks.INQUIRY, locks.key(message_id))
    msg = _of(db, message_id, actor)
    other = taken(db, [msg.id]).get(msg.id)
    if other is not None:
        raise Conflict(f"Aus dieser Anfrage ist schon der Auftrag «{objects.obj_nr(other)}» entstanden.", field="inquiry")
    db.add(MessageParty(message_id=msg.id, object_id=order.object_id, role="about"))
    db.flush()
