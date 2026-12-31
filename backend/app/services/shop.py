"""►►► **Direkt bestellen – was man auf der Website sofort kaufen kann** (Produkte, Stufe 2). ◄◄◄

* **Ein Schalter** (``state``): aus, bis der Admin ihn einschaltet; «pausiert bis» für Ferien. Eingestellt am Betreiber der
  Website, nirgends sonst. Mit dem Einschalten legt der Admin die Vorlage «Verkauf ab Lager» an (``_template``).
* **Ob ein Teil direkt bestellbar ist, ist abgeleitet** (``problem``): Preis, Gewicht und Masse, nicht sicherheitsrelevant,
  in Stück, und genug **frei** (``free``, dieselbe Lesestelle wie das Lager). Sonst steht «Anfragen» da.
* **Der Versand folgt den Massen** (``domain/parcel``): Paket, Sperrgut oder nur abholen.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any, NamedTuple, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import parcel, policy, vat_return
from ..domain import template as tpl
from ..domain.errors import Conflict, Invalid
from ..models import Article, ArticleSale, CompanySettings, Holiday, Piece, Template, UserProfile
from . import articles, finish, pieces, sales, sites, templates

#: Direkt bestellen geht erst ab so vielen freien Stücken: beim letzten könnten zwei zugleich bezahlen.
MIN_FREE = 2
#: Mehr auf einmal ist eine Anfrage. Die Grenze hält auch die Rundung: Preis inkl. MWST je Stück, Rechnung netto
#: (höchstens 5 Rappen, ``money.TOLERANCE``).
MAX_COUNT = 8
#: «Versandbereit in 2 Arbeitstagen».
READY_DAYS = 2
TEMPLATE = "Verkauf ab Lager"


class Offer(NamedTuple):
    """Was die Website zum direkten Bestellen braucht: die Menge, das Paket und sein Preis (``None``: nur abholen)."""
    most: int
    kind: Optional[str]
    shipping: Optional[Decimal]


# ─── Der Schalter ─────────────────────────────────────────────────────────────────────────────────────

def state(db: Session) -> tuple[CompanySettings, Optional[str]]:
    """Der Verkäufer und warum gerade niemand direkt bestellen kann – ``None``: es geht."""
    from . import stripe_pay
    seller = sites.operator(db)
    if not seller.shop_open:
        return seller, "Direkt bestellen ist ausgeschaltet."
    if clock.today() < vat_return.LIABLE_FROM:
        return seller, f"Direkt bestellen geht ab {clock.day(vat_return.LIABLE_FROM)}: vorher tragen unsere Papiere keine MWST."
    if seller.shop_paused_until is not None and clock.today() <= seller.shop_paused_until:
        return seller, f"Bestellen ist pausiert bis und mit {clock.day(seller.shop_paused_until)}."
    if not stripe_pay.payment_service_ready():
        return seller, "Der Zahlungsdienst ist nicht eingerichtet."
    return seller, None


def paused_until(db: Session) -> Optional[date]:
    """Der Tag, bis zu dem die Pause dauert – nur, wenn der Schalter sonst an ist."""
    seller = sites.operator(db)
    until = seller.shop_paused_until
    return until if seller.shop_open and until is not None and clock.today() <= until else None


def settings_problem(seller: CompanySettings) -> Optional[tuple[str, str]]:
    """Was zum Einschalten fehlt: (Feld, Satz)."""
    if seller.shop_parcel is None:
        return "parcel", "Es fehlt der Versandpreis für ein Paket."
    if seller.shop_bulky is None:
        return "bulky", "Es fehlt der Versandpreis für Sperrgut."
    return None


def update(db: Session, actor: UserProfile, fields: dict[str, Any]) -> CompanySettings:
    """Schalter, Pause und Versandpreise setzen – nur der Admin; was fehlt, bleibt."""
    policy.require(actor, "admin")
    seller = sites.operator(db)
    for key, column in (("parcel", "shop_parcel"), ("bulky", "shop_bulky"), ("paused_until", "shop_paused_until"),
                        ("open", "shop_open")):
        if key in fields:
            setattr(seller, column, bool(fields[key]) if key == "open" else fields[key])
    if seller.shop_open:
        missing = settings_problem(seller)
        if missing:
            raise Invalid(f"{missing[1]} Erst dann lässt sich direkt bestellen einschalten.", field=missing[0])
        _template(db, actor, seller)
    db.flush()
    return seller


def _template(db: Session, actor: UserProfile, seller: CompanySettings) -> None:
    """Die Vorlage der Aufträge: ohne Schritte, vorhandene Stücke, zum Kunden, Rechnung am Schluss – einmal angelegt."""
    if seller.shop_template_object_id is not None and template_problem(db, seller) is None:
        return
    found = templates.create(db, actor, TEMPLATE)
    templates.release(db, actor, found, tpl.clean({
        "start": {"pieces": "existing"}, "billing": tpl.AT_END, "steps": [], "finish": {"good": "customer", "papers": []},
    }), "Für Bestellungen auf der Website")
    seller.shop_template_object_id = found.object_id


def template_problem(db: Session, seller: CompanySettings) -> Optional[str]:
    """Taugt die Vorlage noch? Jemand könnte ihr einen Schritt gegeben haben – dann ginge kein Auftrag mehr durch."""
    found = db.query(Template).filter(Template.object_id == seller.shop_template_object_id).first()
    version = templates.valid(db, found.object_id) if found is not None else None
    content = dict(version.content or {}) if version is not None else {}
    fits = (tpl.start_pieces(content) == "existing" and not content.get("steps")
            and tpl.billing(content) == tpl.AT_END and tpl.finish_good(content) == "customer")
    return None if fits else f"Die Vorlage «{TEMPLATE}» passt nicht mehr: Direkt bestellen aus- und wieder einschalten."


# ─── Ein Teil ─────────────────────────────────────────────────────────────────────────────────────────

def size_of(row: ArticleSale) -> Optional[parcel.Size]:
    """Gewicht und Masse, verpackt – ``None``, solange etwas fehlt."""
    if None in (row.weight_kg, row.length_cm, row.width_cm, row.height_cm):
        return None
    return parcel.Size(row.weight_kg, (row.length_cm, row.width_cm, row.height_cm))


def free(db: Session, article_object_id: int) -> list[Piece]:
    """Die Stücke, die sofort hinaus können: frei bei uns, ganz, ihre Fassung ist nicht gesperrt, und beim Versand
    fragt niemand nach einem Grund (``going_out``: am Bildschirm sitzt der Kunde) – älteste zuerst."""
    from . import going_out
    rows = db.query(Piece).filter(Piece.article_object_id == article_object_id).order_by(Piece.id).all()
    out = [s.piece for s in pieces.facts_of(db, rows).values() if s.free and s.rest == 1] if rows else []
    blocked = {n: finish.version_args(db, p)[2] for n, p in {p.version_n: p for p in out}.items()}
    looks = going_out.look(db, out, None)
    return [p for p in out if not blocked[p.version_n] and not (looks[p.id].never or looks[p.id].ask)]


def part_problem(db: Session, found: Article, row: Optional[ArticleSale]) -> Optional[str]:
    """►► **Warum dieses Teil nie direkt bestellbar ist** – ohne Schalter und Bestand, die ändern sich von selbst. ◄◄"""
    why = sales.public_problem(db, found, row)
    if why:
        return why
    if row is None or row.place not in sales.shelves():
        return "Direkt bestellt wird nur ein Teil."
    if row.price_from is None:
        return "Es fehlt der Preis."
    version = articles.valid(db, found)
    content = dict(version.content or {}) if version is not None else {}
    if content.get("safety") is not False:
        return "Der Artikel ist sicherheitsrelevant (oder es ist nicht gesagt): das geht über eine Anfrage."
    if content.get("unit") != "Stk":
        return "Der Artikel zählt nicht in Stück."
    if size_of(row) is None:
        return "Es fehlen Gewicht und Masse (verpackt)."
    return None


def offer(db: Session, found: Article, row: ArticleSale, count: int = 1) -> Optional[Offer]:
    """Das Angebot der Website zum direkten Bestellen – ``None``: «Anfragen»."""
    seller, closed = state(db)
    if closed or part_problem(db, found, row) or template_problem(db, seller):
        return None
    ready = len(free(db, found.object_id))
    if ready < MIN_FREE:
        return None
    return Offer(min(ready, MAX_COUNT), parcel.kind(size_of(row)), shipping(seller, row, count))


def shipping(seller: CompanySettings, row: ArticleSale, count: int) -> Optional[Decimal]:
    """Der Versand für ``count`` Stück in CHF inkl. MWST – ``None``: nur abholen."""
    size = size_of(row)
    kind = parcel.kind(size) if size else None
    each = {parcel.PARCEL: seller.shop_parcel, parcel.BULKY: seller.shop_bulky}.get(kind)
    return None if each is None else each * parcel.boxes(size, count)


def ready_on(db: Session, company_object_id: int, start: date) -> date:
    """Der Tag, an dem die Bestellung spätestens bereit ist: ``READY_DAYS`` Arbeitstage nach ``start``, unsere Feiertage zählen
    nicht."""
    off = {d for (d,) in db.query(Holiday.day).filter(Holiday.company_object_id == company_object_id,
                                                      Holiday.is_active.is_(True), Holiday.day > start)}
    day, left = start, READY_DAYS
    while left:
        day += timedelta(days=1)
        left -= day.weekday() < 5 and day not in off
    return day


def assert_open(db: Session, article_nr: int, count: int, pickup: bool) -> tuple[CompanySettings, Article, ArticleSale, Decimal]:
    """Geht genau diese Bestellung jetzt? – sonst der Satz für den Kunden (``code`` sagt der Seite, was sie anbietet)."""
    seller, closed = state(db)
    found = articles.by_object_id(db, article_nr)
    row = sales.of(db, found) if found is not None else None
    if closed or found is None or row is None or part_problem(db, found, row) or template_problem(db, seller):
        raise Conflict("Direkt bestellen geht für dieses Teil gerade nicht.", code="closed")
    ready = len(free(db, found.object_id))
    if ready < MIN_FREE:
        raise Conflict("Gerade ausverkauft.", code="sold_out")
    if count > min(ready, MAX_COUNT):
        raise Conflict(f"So viele sind nicht frei, höchstens {min(ready, MAX_COUNT)}.", code="too_many", field="count")
    cost = Decimal(0) if pickup else shipping(seller, row, count)
    if cost is None:
        raise Conflict("Dieses Teil ist zu gross für die Post. Bitte abholen.", code="pickup", field="pickup")
    return seller, found, row, cost
