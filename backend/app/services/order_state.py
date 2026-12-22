"""►►► **Der Zustand eines Auftrags – EINE Stelle** für Datensatz, Liste (Feed, Suche, KI) und jede Regel, die fragt,
ob er zu Ende ist (``planning.closed``). ◄◄◄ Gelesen in einer festen Zahl Abfragen, wie viele Aufträge es auch sind;
die Wörter stehen in ``domain/order_states``."""

from __future__ import annotations

from decimal import Decimal
from typing import Iterable, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import money, order_states
from ..domain import template as tpl
from ..domain import voucher as vo
from ..models import Cancellation, MoneyEvent, Order, Voucher
from . import finish, steps


def of(db: Session, orders: Iterable[Order]) -> dict[int, Optional[str]]:
    """►► **Je Auftrag (``orders.id``) sein Zustand** – ``None``: er läuft. ◄◄ Fertig ist er, wenn jeder Schritt fertig
    und jedes Stück abgeschlossen ist (R41); ohne Schritte und Stücke, sobald seine Schlussrechnung gestellt ist."""
    from . import payments
    orders = list(orders)
    ids = [o.id for o in orders]
    vouchers = {(v.order_id, v.party_object_id): v for v in db.query(Voucher).filter(
        Voucher.order_id.in_(ids), Voucher.direction == vo.IN)} if ids else {}
    mine = {o.id: vouchers.get((o.id, o.party_object_id)) for o in orders}
    vids = [v.id for v in mine.values() if v is not None]
    gone = {n for (n,) in db.query(Cancellation.voucher_id).filter(Cancellation.voucher_id.in_(vids))} if vids else set()
    final = {n for (n,) in db.query(MoneyEvent.voucher_id).filter(
        MoneyEvent.voucher_id.in_(vids), MoneyEvent.kind == money.INVOICE)} if vids else set()
    loaded = steps.load_many(db, orders)
    ended = finish.complete_many(db, loaded)
    owing = ({r["voucher"]: Decimal(r["open"]) for r in payments._open_rows(
        db, voucher=vids[0] if len(vids) == 1 else None)} if final else {})
    out: dict[int, Optional[str]] = {}
    for o in orders:
        v, got = mine[o.id], loaded[o.id]
        billed = v is not None and v.id in final
        if not got.steps and got.prog.units == [None]:
            done = billed
        else:
            # Beginnt er mit Stücken und steckt noch keines darin, hat er nicht begonnen – «alle fertig» wäre leer wahr.
            done = bool(got.prog.units) and got.prog.finished and ended[o.id]
        out[o.id] = order_states.state(
            cancelled=v is not None and v.id in gone, done=done,
            to_bill=done and not billed and _to_bill(db, got, v),
            open_amount=owing.get(v.id, Decimal(0)) if v is not None else Decimal(0), tolerance=money.TOLERANCE)
    return out


def _to_bill(db: Session, got: steps.Loaded, voucher: Optional[Voucher]) -> bool:
    """Fehlt die Schlussrechnung? Nicht bei «Keine Rechnung» – und nicht, wenn alles gratis war (Positionen mit
    Total 0, ohne Ausfuhr: die Proforma bleibt nötig). Ohne eine Position ist noch nichts erfasst – dann ja."""
    from . import money as beleg
    from . import payments
    content = dict(got.version.content or {}) if got.version is not None else {}
    if tpl.billing(content) == tpl.NONE:
        return False
    rows = beleg.lines_of(db, voucher)
    if not rows or any(r.tax_code == vo.EXPORT_VAT for r in rows):
        return True
    split = payments.positions(db, voucher, clock.today())
    return Decimal(money.totals(split, voucher.currency)["gross"]) != 0
