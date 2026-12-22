"""►►► **Kosten und Marge – abgeleitet, nie gespeichert** (Neubau E14; Zielbild 6.9, Inhaber 21.12.2026). ◄◄◄

**Der Auftrag** (``of_order``): Preis − Material − Fremdleistung − Stunden × Arbeitssatz = was bleibt; «gehört zu»
rechnet über alle Ebenen hoch. Nichts zählt doppelt:

* Material zählt, wo es **entnommen** oder **geliefert** wird, zum Einstand des Stücks. Ware, die am Auftrag eingekauft
  wurde und nie ein Stück wurde, zählt direkt.
* Ein selbst gemachtes Stück hat keinen Einstand – es kostet dort, wo es gemacht wurde. Gehört jener Auftrag nicht
  dazu, steht es als Lücke da.
* Miete, Büro, Leerlauf stehen nie im Auftrag.

**Der Arbeitssatz** (``rate``): die echten Lohnkosten ÷ die gestempelten Stunden der zwölf Monate vor dem letzten
Handgriff am Auftrag – so bleibt die Rechnung eines fertigen Auftrags stehen.

**Die Firma** (``result``): Umsatz − Einkauf für Aufträge − Lohn − Kostenarten − Abschreibung eines Jahres, und wie
viel der bezahlten Zeit auf Aufträgen lag. Reine Auskunft, nur für den Admin (``policy`` «costs»): im Lohn eines
Zehn-Personen-Betriebs steckt der Lohn der Einzelnen.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from ..core import clock, reading
from ..domain import cost_kinds, costing, money, policy
from ..domain import piece as dp
from ..domain import steps as ds
from ..domain import voucher as vo
from ..models import MoneyEvent, MoneyLine, Order, OrderFinish, Piece, TaskTake, UserProfile, Voucher
from . import assets, expenses, fx, objects, orders, pay_slips, pieces, sites, task_time, time_book, uses
from . import money as beleg

ZERO = Decimal(0)


# ─── Der Arbeitssatz ────────────────────────────────────────────────────────────────────────────────

def _people(db: Session, nrs: Iterable[int]) -> list[UserProfile]:
    ids = set(nrs)
    return db.query(UserProfile).filter(UserProfile.object_id.in_(ids)).all() if ids else []


def _stamped(db: Session, person: UserProfile) -> dict[date, float]:
    """Die gestempelten Minuten einer Person je Monat."""
    out: dict[date, float] = defaultdict(float)
    for (month, _), n in task_time.by_month(db, person).items():
        out[month] += n
    return out


def rate(db: Session, company: int, until: date) -> costing.Rate:
    """►► **Der Arbeitssatz der Gesellschaft** vor dem Monat von ``until`` – im Lesedurchgang je Monat einmal. ◄◄ Es
    zählen nur Monate, zu denen eine freigegebene Abrechnung und gestempelte Zeit da sind."""
    first, last = costing.window(until)

    def read() -> costing.Rate:
        costs: dict[date, Decimal] = defaultdict(Decimal)
        months: dict[int, set[date]] = defaultdict(set)
        for s in pay_slips.slips(db, company=company):
            if first <= s.month <= last:
                costs[s.month] += costing.wage_cost(s.slip)
                months[s.person_object_id].add(s.month)
        minutes: dict[date, float] = defaultdict(float)
        for person in _people(db, months):
            for month, n in _stamped(db, person).items():
                if month in months[person.object_id]:
                    minutes[month] += n
        return costing.rate_of(costs, {m: round(n) for m, n in minutes.items()})
    return reading.cached(("labour-rate", company, last), read)


# ─── Der Auftrag ────────────────────────────────────────────────────────────────────────────────────

def _booked_net(db: Session, voucher: Voucher) -> Decimal:
    """Was die Papiere eines Belegs netto brachten: Rechnungen − Gutschriften − Ausbuchungen, in Franken."""
    return _net(db, db.query(MoneyEvent).filter(MoneyEvent.voucher_id == voucher.id).all())


#: Was zum Umsatz gehört, mit Vorzeichen – Zahlungen bewegen ihn nie.
REVENUE = {**{k: 1 for k in money.INVOICE_KINDS}, money.OVERPAYMENT: 1, money.CREDIT: -1, money.WRITEOFF: -1}
#: Was ein Einkauf kostet – ein Skonto (Ausbuchung) mindert ihn, die Einfuhr ist nur Steuer.
PURCHASE = {money.SUPPLIER_INVOICE: 1, money.WRITEOFF: -1}


def _net(db: Session, events: list[MoneyEvent], signs: Optional[dict[str, int]] = None) -> Decimal:
    """Σ Netto in Franken mit Vorzeichen; eine Gegenbuchung hebt ihr Original auf (ihre Zeilen sind umgekehrt)."""
    signs = signs or REVENUE
    kinds = dict(db.query(MoneyEvent.id, MoneyEvent.kind).filter(
        MoneyEvent.id.in_([e.reverses_id for e in events if e.reverses_id])).all())
    sign = {e.id: signs.get(kinds.get(e.reverses_id, "") if e.kind == money.OFFSET else e.kind, 0) for e in events}
    wanted = [i for i, s in sign.items() if s]
    rows = db.query(MoneyLine).filter(MoneyLine.money_event_id.in_(wanted)).all() if wanted else []
    return sum((sign[ln.money_event_id] * ln.net_chf for ln in rows), ZERO)


def _price(db: Session, order: Order) -> tuple[Decimal, bool, list[str]]:
    """►► **Was der Auftrag bringt** – nach der Schlussrechnung oder dem Storno das Gebuchte, vorher die Positionen:
    (Netto in Franken, gebucht?, Lücken). ◄◄"""
    voucher = beleg.voucher_of(db, order)
    if voucher is None:
        return ZERO, False, []
    if beleg.issued(db, voucher) or beleg.cancellation_of(db, voucher) is not None:
        return _booked_net(db, voucher), True, []
    rows = beleg.lines_of(db, voucher)
    if any(ln.price is None for ln in rows):
        gaps = ["Positionen ohne Preis"]
        rows = [ln for ln in rows if ln.price is not None]
    else:
        gaps = []
    net = sum((money.line_net(ln.quantity, ln.price, voucher.currency) for ln in rows), ZERO)
    if voucher.currency == money.HOME_CURRENCY or not net:
        return net, False, gaps
    today = clock.today()
    found = fx.rate_of(db, voucher.currency, today) or fx.latest_before(db, voucher.currency, today)
    if found is None:
        return ZERO, False, gaps + [f"Preis: kein Kurs {voucher.currency}"]
    return money.to_chf(net, found.rate), False, gaps


def _bought(db: Session, order: Order) -> tuple[Decimal, Decimal]:
    """Am Auftrag eingekauft: (Ware und Bezugskosten, die kein Stück wurden · Fremdleistung), in Franken."""
    vouchers = expenses.vouchers_at(db, expenses.place_of(db, order.object_id, at_order=True))
    if not vouchers:
        return ZERO, ZERO
    outside = sum((chf for _, _, chf in expenses.priced_lines(db, vouchers, (money.COST,))), ZERO)
    landed = expenses.landed_of(db, order.object_id)
    goods = {r["line"]: Decimal(str(r["landed"])) for r in landed["rows"]}
    if not goods:
        return Decimal(str(landed["costs"])), outside
    made = db.query(Piece).filter(Piece.voucher_line_id.in_(goods), Piece.origin != dp.SPLIT).all()
    cost = pieces.costs(db, made)
    for p in made:
        goods[p.voucher_line_id] -= cost[p.id] or ZERO
    # Ein Rest unter fünf Rappen ist Rundung; eine Zeile mit Minus (Gutschrift des Lieferanten) zählt ganz.
    return sum((v for v in goods.values() if abs(v) >= Decimal("0.05")), ZERO), outside


def _made_in(db: Session, found: Piece) -> Optional[int]:
    """Der Auftrag, in dem ein Stück entstand (``orders.id``) – der erste, der es griff."""
    from ..models import OrderPiece
    return db.query(OrderPiece.order_id).filter(OrderPiece.piece_id == found.id).order_by(OrderPiece.id).limit(1).scalar()


def _delivered(db: Session, order: Order) -> list[Piece]:
    rows = db.query(OrderFinish).filter(OrderFinish.order_id == order.id).order_by(OrderFinish.id).all()
    gone = {r.undoes_id for r in rows if r.outcome == "undone"}
    ids = {r.piece_id for r in rows if r.outcome == "good" and r.target == "customer" and r.id not in gone}
    return db.query(Piece).filter(Piece.id.in_(ids)).all() if ids else []


def _material(db: Session, order: Order, group: set[int]) -> tuple[Decimal, list[str]]:
    """►► **Material**: jede gültige Entnahme und jedes gelieferte Stück zum Einstand – was dem Kunden gehört, kostet
    uns nichts. ``group`` sind die Aufträge (``orders.id``), die zusammen gerechnet werden. ◄◄"""
    taken = [u for u in uses.live(db, [order.id])[order.id] if u.quantity is not None]
    sources = {p.id: p for p in db.query(Piece).filter(Piece.id.in_({u.piece_id for u in taken}))} if taken else {}
    given = _delivered(db, order)
    every = {**sources, **{p.id: p for p in given}}
    owned, cost = pieces.ours(db, every.values()), pieces.costs(db, list(every.values()))
    parts = [(sources[u.piece_id], u.quantity) for u in taken] + [(p, p.content) for p in given]
    total, gaps = ZERO, []
    for p, quantity in parts:
        if not owned[p.id]:
            continue
        if cost[p.id] is not None and p.content:
            total += cost[p.id] * quantity / p.content
        elif p.origin == "made" and _made_in(db, p) in group:
            continue
        else:
            word = "selbst gemacht in einem anderen Auftrag" if p.origin == "made" else "ohne Preis"
            gaps.append(f"{objects.obj_nr(p.object_id)}: {word}")
    return costing.cents(total), sorted(set(gaps))


def _hours(db: Session, nrs: set[int]) -> dict[int, dict[int, dict[date, float]]]:
    """Je Auftrag und Person die Minuten je Monat – jede Person einmal gelesen."""
    out: dict[int, dict[int, dict[date, float]]] = {n: {} for n in nrs}
    ids = {i for (i,) in db.query(TaskTake.person_object_id).filter(TaskTake.object_id.in_(nrs)).distinct()}
    for person in _people(db, ids):
        for (month, obj), n in task_time.by_month(db, person).items():
            if obj in out:
                out[obj].setdefault(person.object_id, {})[month] = n
    return out


#: Etwas ist erledigt, aber keine Minute gestempelt.
NO_TIME = "Arbeit ohne gestempelte Zeit"


def _worked(db: Session, order: Order) -> bool:
    """Ist an diesem Auftrag ein Schritt erledigt (und nicht zurückgenommen)?"""
    from . import steps
    return any(f.kind == ds.DONE for f in ds.live(steps._as_facts(steps._facts(db, [order.id])[order.id])))


def _labour(db: Session, order: Order, rows: dict[int, dict[date, float]]
            ) -> tuple[Decimal, int, list[str], Optional[costing.Rate]]:
    """Die Arbeit an einem Auftrag: jede Person zum Satz ihrer Gesellschaft."""
    if not rows:
        # Gearbeitet wurde – nur hat es niemand gestempelt: eine Lücke, nie CHF 0.
        return ZERO, 0, [NO_TIME] if _worked(db, order) else [], None
    last = max(m for r in rows.values() for m in r)
    total, minutes, gaps, seen = ZERO, 0, [], None
    for person in _people(db, rows):
        n = round(sum(rows[person.object_id].values()))
        got = rate(db, time_book.company_id(person) or order.company_object_id, last)
        minutes, seen = minutes + n, got if got.value is not None or seen is None else seen
        if got.value is None:
            gaps.append("Stunden ohne Arbeitssatz (noch keine Lohnabrechnung)")
        else:
            total += got.value * n / 60
    return costing.cents(total), minutes, sorted(set(gaps)), seen


def of_order(db: Session, actor: UserProfile, object_id: int) -> dict[str, Any]:
    """►►► **Was ein Auftrag kostet und was bleibt** – mit jedem, der zu ihm gehört. ◄◄◄"""
    from . import planning
    policy.require(actor, "costs")
    top = orders.get(db, object_id)
    nrs = {object_id} | orders.below(db, object_id)
    rows = db.query(Order).filter(Order.object_id.in_(nrs)).all()
    group = {o.id for o in rows}
    with reading.once():
        hours = _hours(db, nrs)
        found: dict[int, costing.Cost] = {}
        booked, used = True, None
        for o in rows:
            price, final, gaps = _price(db, o)
            goods, outside = _bought(db, o)
            material, missing = _material(db, o, group)
            labour, minutes, silent, got = _labour(db, o, hours[o.object_id])
            booked = booked and (final or not price)
            used = got if got is not None and (used is None or o.id == top.id) else used
            found[o.object_id] = costing.Cost(costing.cents(price), costing.cents(goods + material),
                                              costing.cents(outside), labour, minutes,
                                              [*(("price", g) for g in gaps), *(("material", g) for g in missing),
                                               *(("labour", g) for g in silent)])
        finished = all(planning.closed(db, o) for o in rows)
    total = costing.Cost()
    for c in found.values():
        total = total.plus(c)
    return {"price": total.price, "material": total.material, "outside": total.outside, "labour": total.labour,
            "minutes": total.minutes, "left": total.left, "per_hour": total.per_hour,
            "gaps": [{"line": line, "text": words} for line, words in total.gaps],
            "rate": used.value if used else None, "rate_months": used.months if used else 0,
            "provisional": used.provisional if used else False, "final": finished and booked,
            "orders": len(rows)}


# ─── Die Firma ──────────────────────────────────────────────────────────────────────────────────────

def _year(db: Session, company: int, year: int) -> dict[str, Any]:
    """Die Geldereignisse eines Jahres nach Buchungsperiode: Umsatz, Einkauf für Aufträge, je Kostenart."""
    rows = (db.query(MoneyEvent, Voucher).join(Voucher, Voucher.id == MoneyEvent.voucher_id)
            .filter(MoneyEvent.company_object_id == company, MoneyEvent.period >= date(year, 1, 1),
                    MoneyEvent.period <= date(year, 12, 1)).all())
    sale = [e for e, v in rows if v.direction != vo.OUT]
    at_orders = [e for e, v in rows if v.direction == vo.OUT and v.order_id is not None]
    kinds: dict[str, list[MoneyEvent]] = defaultdict(list)
    for e, v in rows:
        if v.direction == vo.OUT and v.order_id is None:
            kinds[v.cost_kind or "other"].append(e)
    return {"revenue": _net(db, sale), "purchases": _net(db, at_orders, PURCHASE),
            "kinds": {k: _net(db, kinds[k], PURCHASE) for k in cost_kinds.KINDS if k in kinds}}


def _wages(db: Session, company: int, year: int) -> tuple[Decimal, int, int, int]:
    """Der Lohn eines Jahres, wie abgerechnet, und seine Zeit: (Franken, Monate, Minuten an Aufträgen, übrige)."""
    slips = pay_slips.slips(db, company=company, year=year)
    cost = sum((costing.wage_cost(s.slip, thirteenth=False) for s in slips), ZERO)
    nrs = {n for (n,) in db.query(Order.object_id)}
    staff = [p for p in db.query(UserProfile).filter(UserProfile.role.in_(policy.STAFF_ROLES))
             if time_book.company_id(p) == company]
    people = {p.object_id: p for p in staff + _people(db, {s.person_object_id for s in slips})}
    on = off = 0.0
    for person in people.values():
        for (month, obj), n in task_time.by_month(db, person).items():
            if month.year == year:
                on, off = (on + n, off) if obj in nrs else (on, off + n)
    return cost, len({s.month for s in slips}), round(on), round(off)


def result(db: Session, actor: UserProfile, company: int, year: Optional[int] = None) -> dict[str, Any]:
    """►►► **Das Jahr der Firma** – was hereinkam, was es kostete, was bleibt. ◄◄◄ Eine Anschaffung zählt nie selbst,
    nur ihre Abschreibung; die Löhne zählen aus den Abrechnungen. Die Veränderung des Lagers, Zinsen und Steuern
    stehen nicht darin – es ist keine Jahresrechnung."""
    policy.require(actor, "costs")
    sites.require_own(db, company)
    today = clock.today()
    year = year or today.year
    with reading.once():
        got = _year(db, company, year)
        wages, months, on, off = _wages(db, company, year)
        labour = rate(db, company, today if year >= today.year else date(year + 1, 1, 1))
        down, retired = assets.of_year(db, company, year)
    asset = got["kinds"].pop("asset", ZERO)
    left = got["revenue"] - got["purchases"] - wages - sum(got["kinds"].values(), ZERO) - down - retired
    return {"year": year, "revenue": got["revenue"], "purchases": got["purchases"], "wages": wages,
            "wage_months": months, "depreciation": down, "retired": retired, "bought_assets": asset,
            "kinds": [{"word": cost_kinds.word_of(k) or k, "amount": v} for k, v in got["kinds"].items() if v],
            "result": left, "minutes_orders": on, "minutes_other": off, "rate": labour.value,
            "rate_months": labour.months, "provisional": labour.provisional}
