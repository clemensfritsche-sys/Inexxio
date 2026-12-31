"""►►► **Der Zustand eines Auftrags – EINE Stelle** für Datensatz, Liste (Feed, Suche, KI) und jede Regel, die fragt,
ob er zu Ende ist (``planning.closed``). ◄◄◄ Gelesen in einer festen Zahl Abfragen, wie viele Aufträge es auch sind;
die Wörter stehen in ``domain/order_states``."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from ..core import reading
from ..domain import money, order_states
from ..domain import template as tpl
from ..models import Acceptance, Cancellation, MoneyEvent, Order, Voucher
from . import finish, steps


def of(db: Session, orders: Iterable[Order]) -> dict[int, Optional[str]]:
    """►► **Je Auftrag (``orders.id``) sein Zustand** – ``None``: er läuft. ◄◄ Fertig ist er, wenn jeder Schritt fertig
    und jedes Stück abgeschlossen ist (R41) und, wo verrechnet wird, keine Position mehr zählt, als gut geliefert ist
    (``finish.short_many``: dieselbe Lücke, die die Schlussrechnung anhält); ohne Schritte und Stücke, sobald seine Schlussrechnung gestellt ist; ebenso,
    wenn sein einziges Stück Ausschuss war (``finish.spent``)."""
    from . import payments
    orders = list(orders)
    ids = [o.id for o in orders]
    vouchers = {(v.order_id, v.party_object_id): v for v in db.query(Voucher).filter(
        Voucher.order_id.in_(ids), Voucher.direction == money.IN)} if ids else {}
    mine = {o.id: vouchers.get((o.id, o.party_object_id)) for o in orders}
    vids = [v.id for v in mine.values() if v is not None]
    reading.expect("voucher", vids)
    gone = {n for (n,) in db.query(Cancellation.voucher_id).filter(Cancellation.voucher_id.in_(vids))} if vids else set()
    final = {n for (n,) in db.query(MoneyEvent.voucher_id).filter(
        MoneyEvent.voucher_id.in_(vids), MoneyEvent.kind == money.INVOICE)} if vids else set()
    loaded = steps.load_many(db, orders)
    ended = finish.complete_many(db, loaded)
    owing = ({r["voucher"]: Decimal(r["open"]) for r in payments._open_rows(
        db, voucher=vids[0] if len(vids) == 1 else None)} if final else {})
    yes = _agreed(db, orders)
    short = finish.short_many(db, [v for o in orders if (v := mine[o.id]) is not None and v.id not in final | gone
                                   and ended[o.id] and tpl.billing(_content(loaded[o.id])) != tpl.NONE])
    out: dict[int, Optional[str]] = {}
    for o in orders:
        v, got = mine[o.id], loaded[o.id]
        billed = v is not None and v.id in final
        if not got.steps and got.prog.units == [None]:
            # Weder Arbeit noch Rechnung: es gibt nichts, worauf er wartete.
            done = billed or (tpl.billing(_content(got)) == tpl.NONE and not finish.applies(finish.content_of(got)))
        else:
            # Beginnt er mit Stücken und steckt noch keines darin, hat er nicht begonnen – «alle fertig» wäre leer wahr.
            done = got.begin is None and got.prog.finished and ended[o.id] \
                and not (v is not None and short.get(v.id)) or billed and finish.spent(db, got, o)
        out[o.id] = order_states.state(
            cancelled=v is not None and v.id in gone, done=done,
            agreed=o.id in yes or tpl.money_before(_content(got)) == "nothing",
            to_bill=done and not billed and _to_bill(db, got, v),
            open_amount=owing.get(v.id, Decimal(0)) if v is not None else Decimal(0), tolerance=money.TOLERANCE)
    return out


def _agreed(db: Session, orders: list[Order]) -> set[int]:
    """Die Aufträge (``orders.id``) mit einer Zusage – der eigenen oder der ihrer Wiederholung (``offers.agreed``)."""
    ids = {i for o in orders for i in (o.id, o.loop_order_id) if i is not None}
    if not ids:
        return set()
    got = {i for (i,) in db.query(Voucher.order_id).join(Acceptance, Acceptance.voucher_id == Voucher.id).filter(
        Voucher.order_id.in_(ids), Voucher.direction == money.IN)}
    return {o.id for o in orders if o.id in got or o.loop_order_id in got}


def _to_bill(db: Session, got: steps.Loaded, voucher: Optional[Voucher]) -> bool:
    """Fehlt die Schlussrechnung? Nicht bei «Keine Rechnung» – und nicht, wenn alles gratis war (Positionen mit
    Total 0, ohne Ausfuhr: die Proforma bleibt nötig). Ohne eine Position ist noch nichts erfasst – dann ja."""
    from . import money as beleg
    return tpl.billing(_content(got)) != tpl.NONE and not beleg.gratis(db, voucher)


def _content(got: steps.Loaded) -> dict[str, Any]:
    return dict(got.version.content or {}) if got.version is not None else {}
