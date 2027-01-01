"""Direkt bestellen: der Schalter und «Versendet» im ERP, die Bestellung auf der Website (Produkte, Stufe 2)."""

from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from ..core.actor import public
from ..core.auth import require_employee
from ..core.database import DB
from ..domain import parcel, policy
from ..domain.errors import NotFound, TooMany
from ..models import ArticleSale, Order, UserProfile
from ..schemas.shop import ArriveOut, BuyIn, BuyOut, PartStock, ShipIn, ShipLine, ShipOut, ShopIn, ShopOut, WebOrderOut
from ..services import articles, inquiry, money, orders, sales, shipping, shop, sites, visitor, web_orders

router = APIRouter(prefix="/api/v1/erp", tags=["shop"])
public_router = APIRouter(prefix="/api/v1/public/shop", tags=["website"])

#: Je Absender und Stunde: Zahlfelder öffnen, die eigene Bestellung ansehen, stornieren.
BUY_LIMIT, LOOK_LIMIT, CANCEL_LIMIT = 20, 300, 10
#: Über alle Absender je Instanz – schützt nur vor einem Ansturm.
BUY_TOTAL = 300
_BUSY = "Zu viele Versuche in kurzer Zeit. Bitte später noch einmal oder rufen Sie uns an."


def _shop(db: Session, viewer: UserProfile) -> ShopOut:
    seller, problem = shop.state(db)
    rows = db.query(ArticleSale).filter(ArticleSale.place.in_(tuple(sales.shelves()))).all()
    ready = [r for r in rows if (a := articles.by_object_id(db, r.article_object_id)) is not None and shop.offer(db, a, r)]
    return ShopOut(company=seller.object_id, company_name=sites.legal_name(seller), open=seller.shop_open,
                   paused_until=seller.shop_paused_until, parcel=seller.shop_parcel, bulky=seller.shop_bulky,
                   problem=problem or (shop.template_problem(db, seller) if seller.shop_open else None), parts=len(ready),
                   may_change=policy.may(viewer, "admin"))


@router.get("/shop", response_model=ShopOut)
def read_shop(db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Direkt bestellen auf der Website: der Schalter, die Pause, die Versandpreise und wie viele Teile bestellbar sind."""
    return _shop(db, viewer)


@router.patch("/shop", response_model=ShopOut)
def update_shop(body: ShopIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Direkt bestellen ein- oder ausschalten, pausieren, Versandpreise setzen – nur der Admin, gilt sofort."""
    shop.update(db, actor, body.model_dump(exclude_unset=True))
    return _shop(db, actor)


def _shipping(db: Session, order: Order, viewer: UserProfile) -> ShipOut:
    got = shipping.view(db, order)
    names = shipping.names_of(db, got.wanted)
    bill = money.billing(db, order)
    gone = shipping.last_event(db, shipping.SHIPPED, order)
    tracking = (gone.payload or {}).get("tracking") if gone is not None else None
    return ShipOut(
        applies=got.applies, problem=got.problem, pickup=got.pickup, ready=got.ready, told=got.told, working=got.working, gross=got.gross, currency=got.currency,
        lines=[ShipLine(article=w.article, name=names.get(w.article, ""), count=w.count,
                        pieces=[p.object_id for p in w.gripped]) for w in got.wanted],
        issues=policy.may(viewer, "money.issue"), address=[*bill["lines"], *bill["delivery_address"]],
        hint=parcel.liability(Decimal(got.gross)) if got.applies and not got.pickup else None,
        tracking=tracking, tracking_url=shipping.tracking_url(tracking) if tracking else None,
        web=web_orders.of_order(db, order) is not None)


@router.get("/orders/{object_id}/shipping", response_model=ShipOut)
def read_shipping(object_id: int, db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Der Versand eines bezahlten Auftrags ab Lager: was hinausgeht, wohin, und warum es (noch) nicht geht."""
    return _shipping(db, orders.get(db, object_id), viewer)


@router.post("/orders/{object_id}/shipping", response_model=ShipOut)
def ship(object_id: int, body: ShipIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """«Versendet» bzw. «Abgeholt» – in einem Zug: jedes Stück abschliessen, Lieferschein, Rechnung (nur wer sie freigeben
    darf) und die E-Mail an den Kunden mit der Sendungsnummer. Nur an einem bezahlten Auftrag, dessen Vorlage keine Schritte
    hat; ein Schritt dazu kommt zuerst."""
    order = orders.get(db, object_id)
    shipping.ship(db, actor, order, [shipping.Scan(p.piece, p.scanned, p.reason, p.risk) for p in body.pieces],
                  tracking=body.tracking, expected=body.expected)
    return _shipping(db, order, actor)


@router.post("/orders/{object_id}/shipping/ready", response_model=ShipOut)
def ready(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """«Bereit zum Abholen» – der Kunde erhält eine E-Mail, genau einmal (noch einmal nur, wenn danach ein
    Schritt dazukam)."""
    order = orders.get(db, object_id)
    shipping.ready(db, actor, order)
    return _shipping(db, order, actor)


# ─── Die Website ──────────────────────────────────────────────────────────────────────────────────────

def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


@public_router.get("/parts/{number}", response_model=PartStock, dependencies=[public("web")])
def part_stock(number: int, response: Response, db: Session = DB):
    """Kann man dieses Teil jetzt direkt bestellen, wie viele, und was kostet der Versand?"""
    _no_store(response)
    found = articles.by_object_id(db, number)
    row = sales.of(db, found) if found is not None else None
    got = shop.offer(db, found, row) if found is not None and row is not None else None
    if got is None:
        return PartStock(most=0, price=None, shipping=[], paused_until=shop.paused_until(db))
    seller = sites.operator(db)
    costs = [shop.shipping(seller, row, n) for n in range(1, got.most + 1)]
    return PartStock(most=got.most, price=row.price_from, shipping=[c for c in costs if c is not None], paused_until=None)


@public_router.post("/checkout", response_model=BuyOut, dependencies=[public("web")])
def buy(body: BuyIn, request: Request, response: Response, db: Session = DB):
    """«Bestellen»: der Zettel und das Zahlfeld. Der Auftrag entsteht erst mit der Zahlung."""
    _no_store(response)
    if not visitor.allow_send("shop", request, BUY_LIMIT, BUY_TOTAL):
        raise TooMany(_BUSY)
    note, out = web_orders.start(db, article=body.article, count=body.count, pickup=body.pickup,
                                 lang=inquiry.lang_of(body.lang), expected=body.total, before=body.before,
                                 device=body.device)
    return {"token": note.token, **out}


def _note(db: Session, request: Request, response: Response, token: str) -> Any:
    _no_store(response)
    if not visitor.allow_sender("shop-order", request, LOOK_LIMIT):
        raise TooMany(_BUSY)
    return web_orders.by_token(db, token)


@public_router.get("/orders/{token}", response_model=WebOrderOut, dependencies=[public("link")])
def my_order(token: str, request: Request, response: Response, db: Session = DB):
    """«Ihre Bestellung» – ihr Stand, ihre Papiere."""
    return web_orders.view(db, _note(db, request, response, token))


@public_router.post("/orders/{token}/arrive", response_model=ArriveOut, dependencies=[public("link")])
def arrive(token: str, request: Request, response: Response, db: Session = DB):
    """Zurück vom Zahlfeld: ist bezahlt, steht der Auftrag danach – auch wenn die Meldung des Dienstes noch aussteht."""
    note = _note(db, request, response, token)
    return {"state": web_orders.arrive(db, note), "order": web_orders.view(db, note)}


@public_router.post("/orders/{token}/cancel", response_model=WebOrderOut, dependencies=[public("link")])
def cancel(token: str, request: Request, response: Response, db: Session = DB):
    """Die Bestellung stornieren – bis sie unterwegs ist."""
    note = _note(db, request, response, token)
    if note.order_id is None:
        raise NotFound("Diese Bestellung gibt es nicht.")
    if not visitor.allow_link("shop-cancel", token, CANCEL_LIMIT):
        raise TooMany(_BUSY)
    web_orders.cancel(db, note)
    return web_orders.view(db, note)
