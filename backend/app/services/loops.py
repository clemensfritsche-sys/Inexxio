"""►►► **Die Wiederholung eines Auftrags – EINE Stelle** (Neubau E15; R73–R76, Zielbild 6.5 und 6.6). ◄◄◄

Ein Auftrag mit einer Wiederholung ist die **Wurzel** einer Kette – das Lieferabo, der Wartungsvertrag oder, mit einer
Position «Vermietung», **der Mietvertrag selbst**. Er deckt den ersten Termin ab; jeder weitere wird ein eigener Auftrag
mit einer Kopie der Positionen. Die Zusage der Wurzel trägt die ganze Kette (``offers.agreed``).

* **Wann der nächste entsteht**, sagt die Erfahrung (``leadtime``): so viele Arbeitstage vor dem Termin, wie es
  üblicherweise dauert, plus eine Woche Reserve – nie vor dem Termin davor. Fehlt Ware, wartet er (``supply``).
* **Nach einem Stillstand** entsteht nur die älteste verpasste Lieferung; über die weiteren entscheidet ein Mensch
  (``loop-missed``). Eine Miete holt immer nach: das Gerät stand ja dort.
* **Eine Mietperiode** hat weder Schritte noch Stücke – nur Zeitraum und Rechnung; gestellt wird sie von einem Menschen.
* **«Kündigen zum»** ist eine neue Zeile mit Ende und Grund. Eine Änderung für immer: kündigen und neu beginnen.

Welches Gerät vermietet ist, steht nirgends eigens: es ist ein Betriebsmittel, das im Mietvertrag oder in einem Auftrag,
der zu ihm gehört, zum Kunden ging und noch dort ist (``rented``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from ..core import clock, locks, reading
from ..domain import competences
from ..domain import loop as dl
from ..domain import money as dm
from ..domain import template as tpl
from ..domain.errors import Conflict, Invalid
from ..domain.tongue import say
from ..models import (Log, Order, OrderDeviation, OrderFinish, OrderLoop, Piece, UserProfile, Version, Voucher,
                      VoucherLine)
from . import finish, leadtime, log, objects, offers, orders, pieces, planning, supply, tasks, templates, tick
from . import money as beleg

SKIPPED, KEPT = "loop.skipped", "loop.kept"
PART, WHAT = "wiederholung", "loop"


@dataclass(frozen=True)
class Chain:
    """Eine Kette: ihre Wurzel, was gilt, und die Zeile, die es sagt."""

    root: Order
    plan: dl.Plan
    row: OrderLoop


@dataclass(frozen=True)
class Next:
    """Der nächste Termin, der noch keinen Auftrag hat."""

    on: date
    start: date
    run: Optional[int]              # der gelernte Lauf in Arbeitstagen; None: keine Erfahrung
    capped: bool                    # dauert länger als der Takt
    lacking: dict[int, Any]


# ─── Lesen ──────────────────────────────────────────────────────────────────────────────────────────

def root_of(db: Session, order: Order) -> Order:
    return db.get(Order, order.loop_order_id) if order.loop_order_id is not None else order


def _chain(root: Order, row: OrderLoop) -> Chain:
    return Chain(root, dl.Plan(row.every, row.first_on, row.until, row.rent), row)


def of_root(db: Session, root: Order) -> Optional[Chain]:
    """Die Kette an ihrer Wurzel – die jüngste Zeile gilt; ``None``: keine Wiederholung."""
    row = db.query(OrderLoop).filter(OrderLoop.order_id == root.id).order_by(OrderLoop.id.desc()).first()
    return _chain(root, row) if row is not None else None


def cancelled(db: Session, order: Order) -> bool:
    return beleg.cancellation_of(db, beleg.voucher_of(db, order)) is not None


def chains(db: Session) -> list[Chain]:
    """Alle Ketten, deren Wurzel nicht storniert ist."""
    def make() -> list[Chain]:
        last = {r.order_id: (o, r) for r, o in db.query(OrderLoop, Order).join(Order, Order.id == OrderLoop.order_id)
                .order_by(OrderLoop.id)}
        return [_chain(o, r) for o, r in last.values() if not cancelled(db, o)]
    return reading.cached(("loops.chains",), make)


def successors(db: Session, root: Order) -> list[Order]:
    return db.query(Order).filter(Order.loop_order_id == root.id).order_by(Order.loop_on).all()


def _skipped(db: Session, root: Order) -> dict[date, str]:
    return {date.fromisoformat(e.payload["on"]): str(e.payload.get("reason") or "") for e in db.query(Log).filter(
        Log.event == SKIPPED, Log.object_id == root.object_id).order_by(Log.id)
        if isinstance(e.payload, dict) and e.payload.get("on")}


def open_slots(db: Session, c: Chain, last: date) -> list[date]:
    """Die Termine bis ``last``, die weder einen Auftrag haben noch ausgelassen sind."""
    have = {o.loop_on for o in successors(db, c.root)} | set(_skipped(db, c.root))
    return [d for d in dl.slots(c.plan, last) if d not in have]


def rent_period(db: Session, order: Order) -> Optional[tuple[date, date]]:
    """►► **Der Zeitraum einer Miete** – an der Mietperiode der eigene, am Mietvertrag der erste (R73). ◄◄"""
    if order.loop_to is not None:
        return order.loop_on, order.loop_to
    c = of_root(db, order) if order.loop_order_id is None else None
    return dl.period(c.plan, c.plan.first) if c is not None and c.plan.rent else None


def words(db: Session, order: Order) -> Optional[str]:
    """►► **Wie die Wiederholung auf der Offerte steht** – so, wie sie vereinbart wurde: die Zusage trägt die ganze
    Kette. Eine spätere Kündigung ändert die Offerte nicht. ◄◄"""
    row = next(iter(reading.one("order", "loops", order.id, lambda ids: reading.grouped(
        db.query(OrderLoop).filter(OrderLoop.order_id.in_(ids)).order_by(OrderLoop.id), "order_id")) or []), None)
    if row is None:
        return None
    every, first = say(dl.EVERY_WORDS[row.every]), clock.day(row.first_on)
    if row.until:
        return say("{every} ab {first}, bis {until}", every=every, first=first, until=clock.day(row.until))
    return say("{every} ab {first}, bis auf Widerruf", every=every, first=first)


# ─── Wann entsteht der nächste? ─────────────────────────────────────────────────────────────────────

def version_for(db: Session, c: Chain) -> Version:
    """Die Fassung des nächsten Auftrags: die heute gültige der Vorlage – rechnet oder beginnt sie anders als die der
    Wurzel, bleibt es bei jener (vereinbart ist vereinbart)."""
    own = db.get(Version, c.root.version_id)
    now = templates.valid(db, own.thing_object_id)
    if now is None or c.plan.rent:
        return own
    a, b = dict(own.content or {}), dict(now.content or {})
    same = tpl.billing(a) == tpl.billing(b) and tpl.start_pieces(a) == tpl.start_pieces(b)
    return now if same and not dl.empty(b) else own


def _start_day(db: Session, c: Chain, on: date, version: Version) -> tuple[date, Optional[int], bool]:
    """►►► **Ab wann der Auftrag für ``on`` entsteht** – (Tag, gelernter Lauf, länger als der Takt?). ◄◄◄"""
    content = dict(version.content or {})
    rows = tpl.steps(content)
    if c.plan.rent or (not rows and tpl.start_pieces(content) == "none"):
        return on, 0, False
    floor = max((d for d in (c.plan.first, *dl.slots(c.plan, on)) if d < on), default=c.plan.first)
    run = leadtime.usual(db, c.root, version)
    if run is None:
        return max(floor, on - timedelta(days=dl.EARLY)), None, False
    cal, who = leadtime.calendar(db, c.root.company_object_id), leadtime.needs(rows)
    start = dl.before(on, run + dl.RESERVE, lambda d: cal.works(d, who), floor - timedelta(days=1))
    return max(start, floor), run, start < floor


def outlook(db: Session) -> supply.Outlook:
    """Der Blick voraus über alle Lieferketten mit offenem T2 (``supply.outlook``)."""
    return reading.cached(("loops.outlook",), lambda: _outlook(db))


def _outlook(db: Session) -> supply.Outlook:
    """Nur gelesen, darum ein Lesedurchgang: Läufe, Kalender und Lieferzeiten je einmal."""
    with reading.once():
        wants, waiting = _wants(db)
        return supply.outlook(db, wants, waiting)


def _wants(db: Session) -> tuple[list[supply.Want], dict[int, dict[int, Any]]]:
    last = clock.today() + timedelta(days=dl.AHEAD)
    wants: list[supply.Want] = []
    waiting: dict[int, dict[int, Any]] = {}
    for c in chains(db):
        if c.plan.rent or offers.order_lock(db, c.root):
            continue
        version = version_for(db, c)
        need = supply.of_chain(db, c.root, version)
        if not need:
            continue
        if tpl.start_pieces(dict(version.content or {})) == "existing":
            waiting.update({o.id: need for o in successors(db, c.root)})
        for i, on in enumerate(open_slots(db, c, last)):
            wants.append(supply.Want(c.root, on, _start_day(db, c, on, version)[0], i == 0, need))
    return wants, waiting


def next_of(db: Session, c: Chain) -> Optional[Next]:
    """Der nächste Termin ohne Auftrag – ``None``: die Kette ist zu Ende."""
    on = next(iter(open_slots(db, c, max(clock.today(), c.plan.first) + timedelta(days=dl.AHEAD))), None)
    if on is None:
        return None
    start, run, capped = _start_day(db, c, on, version_for(db, c))
    return Next(on, start, run, capped, outlook(db).lacking.get((c.root.id, on), {}))


def sentence(db: Session, c: Chain, n: Next) -> str:
    """►► **Der Satz zum nächsten Auftrag** – wann er entsteht und warum. ◄◄"""
    word = "Die nächste Mietperiode" if c.plan.rent else "Der nächste Auftrag"
    lock = offers.order_lock(db, c.root)
    if lock:
        return f"{word} ({clock.day(n.on)}) entsteht noch nicht. {lock}"
    if _missed(db, c, n):
        return (f"Der Termin {clock.day(n.on)} ist vorbei – nachholen oder auslassen."
                if n.on < clock.today() and not c.plan.rent else
                f"Der Auftrag für den {clock.day(n.on)} liess sich nicht anlegen – «Jetzt anlegen» sagt, warum.")
    if n.lacking and n.start <= clock.today():
        return f"{word} für den {clock.day(n.on)} wartet – es fehlt {', '.join(supply.names(db, n.lacking))}."
    head = f"{word} entsteht am {clock.day(max(n.start, clock.today()))}"
    if c.plan.rent or n.run == 0:
        return f"{head}."
    if n.run is None:
        why = f"{dl.EARLY} Tage vorher" if n.start == n.on - timedelta(days=dl.EARLY) else "gleich nach dem Termin davor"
        return f"{head} für den Termin {clock.day(n.on)}. Noch keine Erfahrung, darum {why}."
    took = f"{n.run} Arbeitstag{'' if n.run == 1 else 'e'}"
    if n.capped:
        return f"{head} für den Termin {clock.day(n.on)}. Er dauert üblicherweise {took} – mit der Reserve länger als der Takt."
    return f"{head} für den Termin {clock.day(n.on)}: er dauert üblicherweise {took}, dazu eine Woche Reserve."


# ─── Anlegen ────────────────────────────────────────────────────────────────────────────────────────

def create(db: Session, actor: UserProfile | orders.System, c: Chain, on: date) -> Order:
    """►►► **Der Auftrag für einen Termin** – genau einmal (``uq_orders_loop``, R74), unter ``locks.LOOP``: der Auftrag,
    sein Beleg mit den Bedingungen und Positionen der Wurzel. Bei einer Miete nur die Positionen «Vermietung» – der
    Transport vom ersten Mal wiederholt sich nicht. ◄◄◄"""
    locks.xact(db, locks.LOOP, c.root.id)
    if db.query(Order.id).filter(Order.loop_order_id == c.root.id, Order.loop_on == on).first() is not None:
        raise Conflict(f"Für den {clock.day(on)} gibt es schon einen Auftrag.", code="loop")
    order = orders.successor(db, actor, c.root, version_for(db, c), on=on,
                             to=dl.period(c.plan, on)[1] if c.plan.rent else None)
    old = beleg.voucher_of(db, c.root)
    new = beleg.voucher_of(db, order, create=old is not None)
    if old is not None and new is not None:             # «Keine Rechnung»: die Wurzel hat vielleicht keinen Beleg
        beleg.repeat(db, old, new, _lines(db, c, old))
    return order


def _lines(db: Session, c: Chain, voucher: Voucher) -> list[VoucherLine]:
    """Die Positionen, die sich wiederholen – nie, was aus einer Abweichung oder einem Material dazukam."""
    extra = {i for (i,) in db.query(OrderDeviation.voucher_line_id).filter(
        OrderDeviation.order_id == c.root.id, OrderDeviation.voucher_line_id.isnot(None))}
    return [ln for ln in beleg.lines_of(db, voucher)
            if ln.id not in extra and (not c.plan.rent or ln.tax_code == dm.RENT)]


def _late(order: Order) -> bool:
    return clock.local_day(order.created_at) > order.loop_on


def _missed(db: Session, c: Chain, n: Next) -> bool:
    """►► **Entscheidet ein Mensch über diesen Termin?** – er ist vorbei, und schon der letzte Auftrag entstand zu spät
    (nach einem Stillstand holt das ERP nur einen nach), oder das Anlegen ist mehrmals gescheitert. ◄◄"""
    if c.plan.rent or n.on >= clock.today():
        return tick.gave_up(db, WHAT, _key(c, n.on))
    before = [o for o in successors(db, c.root) if o.loop_on < n.on]
    return bool(before and _late(before[-1])) or tick.gave_up(db, WHAT, _key(c, n.on))


def _key(c: Chain, on: date) -> str:
    return f"{c.root.object_id}@{on.isoformat()}"


def _due(db: Session, c: Chain) -> list[date]:
    """Welche Termine einer Kette jetzt einen Auftrag bekommen."""
    if offers.order_lock(db, c.root):
        return []
    if c.plan.rent:
        return open_slots(db, c, clock.today())
    n = next_of(db, c)
    ready = n is not None and n.start <= clock.today() and not n.lacking and not _missed(db, c, n)
    return [n.on] if n is not None and ready else []


def run_due(db: Session, deadline: float) -> dict[str, int]:
    """►►► **Der Takt**: je Kette der nächste Auftrag, wenn sein Tag gekommen ist und die Ware da ist; eine Miete holt
    jede offene Periode nach. ◄◄◄"""
    with reading.once():
        items = {_key(c, d): (c, d) for c in chains(db) for d in _due(db, c)}
    todo = [k for k in items if not tick.gave_up(db, WHAT, k)]
    ran = tick.each(db, todo, lambda s, k: create(s, orders.System(), *items[k]).object_id, deadline, what=WHAT,
                    failed=tick.item_failed(WHAT))
    return {"orders": len(ran.done), "failed": ran.failed}


# ─── Beginnen, auslassen, kündigen ──────────────────────────────────────────────────────────────────

def _is_rent(db: Session, order: Order) -> bool:
    return any(ln.tax_code == dm.RENT for ln in beleg.lines_of(db, beleg.voucher_of(db, order)))


def start_problem(db: Session, order: Order, first: Optional[date], until: Optional[date],
                  every: str = "month") -> Optional[tuple[str, str]]:
    """►► **Warum sich dieser Auftrag nicht wiederholen lässt** – (Feld, Satz) oder ``None``. ◄◄"""
    voucher = beleg.voucher_of(db, order)
    if order.loop_order_id is not None:
        return "every", f"Er gehört schon zur Wiederholung von {objects.obj_nr(root_of(db, order).object_id)}."
    if of_root(db, order) is not None:
        return "every", "Der Auftrag wiederholt sich schon – für eine Änderung kündigen und neu beginnen."
    if beleg.cancellation_of(db, voucher) is not None:
        return "every", "Der Auftrag ist storniert."
    if offers.acceptance_of(db, voucher) is not None:
        return "every", ("Die Zusage ist schon da, und ihre Offerte nennt keine Wiederholung – einen neuen Auftrag "
                         "anlegen, zuerst die Wiederholung, dann die Offerte.")
    rows, rent = beleg.lines_of(db, voucher), _is_rent(db, order)
    if any(ln.warranty_piece_object_id or ln.claim_piece_object_id for ln in rows):
        return "every", "Eine Garantieverlängerung oder ein Garantiefall wiederholt sich nicht – sie gehören in einen eigenen Auftrag."
    return dl.start_problem(beleg.content_of(db, order), lines=len(rows), rent=rent, every=every,
                            due_days=voucher.due_days if voucher else 0, first=first, until=until)


def start(db: Session, actor: UserProfile, order: Order, *, every: str, first: Optional[date],
          until: Optional[date]) -> Chain:
    """►► **Wiederholen** – der Auftrag wird zur Wurzel; mit einer Position «Vermietung» ist er der Mietvertrag. ◄◄"""
    locks.xact(db, locks.LOOP, order.id)
    if every not in dl.EVERY:
        raise Invalid(f"Diesen Takt gibt es nicht. Möglich: {', '.join(dl.EVERY_WORDS.values())}.", field="every")
    why = start_problem(db, order, first, until, every)
    if why:
        raise Invalid(why[1], field=why[0])
    row = OrderLoop(order_id=order.id, every=every, first_on=first, until=until, rent=_is_rent(db, order),
                    created_by=actor.id)
    db.add(row)
    db.flush()
    return _chain(order, row)


def _reason(raw: Any) -> str:
    why = str(raw or "").strip()
    if not why or len(why) > dl.REASON_MAX:
        raise Invalid(f"Mit Grund – höchstens {dl.REASON_MAX} Zeichen.", field="reason")
    return why


def _need(db: Session, order: Order) -> Chain:
    """Die Kette zu irgendeinem ihrer Aufträge – gesperrt, bis gespeichert ist."""
    root = root_of(db, order)
    locks.xact(db, locks.LOOP, root.id)
    c = of_root(db, root)
    if c is None:
        raise Conflict(f"Der Auftrag {objects.obj_nr(order.object_id)} wiederholt sich nicht.", code="loop")
    if cancelled(db, root):
        raise Conflict("Der Auftrag ist storniert – seine Wiederholung auch.", code="cancelled")
    return c


def _slot(db: Session, order: Order) -> tuple[Chain, date]:
    c = _need(db, order)
    n = next_of(db, c)
    if n is None:
        raise Conflict("Die Wiederholung ist zu Ende – es gibt keinen weiteren Termin.", code="loop")
    return c, n.on


def create_next(db: Session, actor: UserProfile, order: Order) -> Order:
    """**«Jetzt anlegen»** – von Hand, auch wenn Ware fehlt oder es noch zu früh ist."""
    c, on = _slot(db, order)
    lock = offers.order_lock(db, c.root)
    if lock:
        raise Conflict(lock, code="gate_T2")
    return create(db, actor, c, on)


def skip(db: Session, actor: UserProfile, order: Order, day: date, reason: Any) -> None:
    """**«Auslassen»** – der Termin ``day`` fällt aus, mit Grund im Verlauf. Eine Miete läuft durch. ►► Er muss noch
    der nächste sein ◄◄: hat ihn eben jemand ausgelassen oder angelegt, träfe es sonst still den übernächsten."""
    why = _reason(reason)
    c, on = _slot(db, order)
    if c.plan.rent:
        raise Conflict("Eine Miete läuft durch – einen Monat erlassen heisst: seine Rechnung gutschreiben.", code="loop")
    if on != day:
        raise Conflict(f"Der Termin {clock.day(day)} ist nicht mehr offen – der nächste ist {clock.day(on)}.",
                       code="stale", field="on")
    log.event(db, SKIPPED, c.root.object_id, {"on": on.isoformat(), "reason": why})
    db.flush()


def end(db: Session, actor: UserProfile, order: Order, on: date, reason: Any) -> Chain:
    """►► **«Kündigen zum»** (R76) – mit Grund; was schon angelegt ist, bleibt. Eine Miete endet am Ende eines
    Zeitraums; das Gerät holt niemand von selbst: 14 Tage vorher erinnert die Aufgabe «Rückgabe vereinbaren». ◄◄"""
    why = _reason(reason)
    c = _need(db, order)
    problem = dl.end_problem(c.plan, on, clock.today())
    if problem is None and on < c.plan.first:
        problem = "Das Ende liegt vor dem ersten Termin – dann den Auftrag stornieren."
    after = next((o for o in successors(db, c.root) if o.loop_on > on and not cancelled(db, o)), None)
    if problem is None and after is not None:
        problem = (f"Für den {clock.day(after.loop_on)} gibt es schon den Auftrag {objects.obj_nr(after.object_id)} – "
                   "zuerst ihn stornieren, oder später kündigen.")
    if problem:
        raise Invalid(problem, field="on")
    row = OrderLoop(order_id=c.root.id, every=c.plan.every, first_on=c.plan.first, until=on, rent=c.plan.rent,
                    reason=why, created_by=actor.id)
    db.add(row)
    db.flush()
    return _chain(c.root, row)


# ─── Das vermietete Gerät ───────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Let:
    """Ein Gerät beim Mieter: unter welchem Mietvertrag, seit wann."""

    root: Order
    since: date


def rented(db: Session, held: Iterable[Piece]) -> dict[int, Let]:
    """►► **Welche dieser Betriebsmittel vermietet sind** (``pieces.id``) – zuletzt zum Kunden gegangen in einem
    Mietvertrag oder in einem Auftrag, der (über beliebig viele Ebenen) zu einem gehört. Nur für Stücke, die beim Kunden
    sind. ◄◄"""
    ids = [p.id for p in held]
    if not ids:
        return {}
    rows = db.query(OrderFinish).filter(OrderFinish.piece_id.in_(ids)).order_by(OrderFinish.id).all()
    last = finish.at_customer(rows)
    out: dict[int, Let] = {}
    for piece_id, r in last.items():
        c = rent_of(db, db.get(Order, r.order_id))
        if c is not None:
            out[piece_id] = Let(c.root, r.day)
    return out


def rent_of(db: Session, order: Optional[Order]) -> Optional[Chain]:
    """►► **Zu welchem Mietvertrag gehört dieser Auftrag?** – er selbst, oder über «gehört zu» hinauf (beliebig viele
    Ebenen); ``None``: zu keinem. ◄◄"""
    while order is not None:
        c = of_root(db, root_of(db, order))
        if c is not None and c.plan.rent:
            return c
        order = (db.query(Order).filter(Order.object_id == order.belongs_to).one_or_none()
                 if order.belongs_to is not None else None)
    return None


def devices(db: Session, c: Chain) -> list[tuple[Piece, date]]:
    """Die Geräte, die unter diesem Mietvertrag gerade beim Mieter sind."""
    if not c.plan.rent:
        return []
    nrs = {c.root.object_id} | orders.below(db, c.root.object_id)
    ids = {i for (i,) in db.query(OrderFinish.piece_id).join(Order, Order.id == OrderFinish.order_id).filter(
        Order.object_id.in_(nrs))}
    rows = db.query(Piece).filter(Piece.id.in_(ids)).all() if ids else []
    out = [s.piece for s in pieces.facts_of(db, rows).values() if s.state == "rented"]
    let = rented(db, out)
    return [(p, let[p.id].since) for p in out if p.id in let and let[p.id].root.id == c.root.id]


# ─── Mahnungen und Aufgaben (R75) ───────────────────────────────────────────────────────────────────

def unpaid(db: Session, c: Chain) -> Optional[Any]:
    """►► **Die Mahnung, die eine Entscheidung verlangt** – ab der 2. (Lieferabo) bzw. 3. (Miete), solange die Rechnung
    offen ist und niemand «Trotzdem weiter» gesagt hat. ◄◄"""
    from . import reminders
    level = dl.FETCH_AT if c.plan.rent else dl.STOP_AT
    vouchers = [v for v in (beleg.voucher_of(db, o) for o in (c.root, *successors(db, c.root))) if v is not None]
    sent = [r for rows in reminders.states(db, vouchers).values() for s in rows if s.owed
            for r in s.sent if r.level >= level]
    if not sent:
        return None
    last = max(sent, key=lambda r: r.id)
    kept = {str(e.payload.get("reminder")) for e in db.query(Log).filter(
        Log.event == KEPT, Log.object_id == c.root.object_id) if isinstance(e.payload, dict)}
    return None if str(last.id) in kept else last


def keep(db: Session, actor: UserProfile, order: Order, reason: Any) -> None:
    """**«Trotzdem weiter»** – mit Grund; gilt bis zur nächsten Mahnung."""
    why = _reason(reason)
    c = _need(db, order)
    r = unpaid(db, c)
    if r is None:
        raise Conflict("Es gibt keine Mahnung, über die zu entscheiden wäre.", code="loop")
    log.event(db, KEPT, c.root.object_id, {"reminder": r.id, "reason": why})
    db.flush()


def return_from(c: Chain) -> Optional[date]:
    """Ab wann die Rückgabe zu vereinbaren ist – 14 Tage vor dem Ende der Miete."""
    return c.plan.until - timedelta(days=dl.RETURN_DAYS) if c.plan.rent and c.plan.until is not None else None


def ended(c: Chain) -> bool:
    return c.plan.until is not None and c.plan.until < clock.today()


def _tasks(db: Session) -> list[tasks.Task]:
    """Je Kette, was ein Mensch entscheiden muss: verpasste Termine · Mahnung · Rückgabe."""
    today = clock.today()
    out: list[tasks.Task] = []

    def add(name: str, c: Chain, since: date) -> None:
        out.append(tasks.Task(key=f"{name}:{c.root.object_id}", object_id=c.root.object_id, part=PART,
                              competence=competences.BUERO, since=tasks.start_of(since)))

    for c in chains(db):
        back = return_from(c)
        if back is not None and back <= today and devices(db, c):
            add("loop-return", c, back)
        reminder = None if ended(c) and not devices(db, c) else unpaid(db, c)
        if reminder is not None:
            add("loop-stop", c, clock.local_day(reminder.created_at))
        n = next_of(db, c) if not offers.order_lock(db, c.root) else None
        if n is not None and _missed(db, c, n):
            add("loop-missed", c, min(n.on, today))
    return out


tasks.source(lambda db, staff, now: _tasks(db))


# ─── Die Ansicht ────────────────────────────────────────────────────────────────────────────────────

def _rows(db: Session, c: Chain) -> list[dict[str, Any]]:
    """Die Termine der Kette, der jüngste zuerst – mit ihrem Auftrag oder «ausgelassen»."""
    from . import invoices
    out = [{"on": c.plan.first, "to": dl.period(c.plan, c.plan.first)[1] if c.plan.rent else None, "order": c.root}]
    out += [{"on": o.loop_on, "to": o.loop_to, "order": o} for o in successors(db, c.root)]
    rows = []
    for r in out:
        o = r["order"]
        voucher = beleg.voucher_of(db, o)
        bills, gone = beleg.issued(db, voucher), beleg.cancellation_of(db, voucher)
        state = ("cancelled" if gone is not None else "billed" if bills
                 else "done" if planning.closed(db, o) else "open")
        rows.append({"on": r["on"], "to": r["to"], "order": o.object_id, "state": state,
                     "reason": gone.reason if gone is not None else None,
                     "invoice": invoices.issued_out(db, bills[-1])["number"] if bills else None})
    rows += [{"on": d, "to": None, "order": None, "state": "skipped", "reason": why, "invoice": None}
             for d, why in _skipped(db, c.root).items()]
    return sorted(rows, key=lambda r: r["on"], reverse=True)


def _later(c: Chain, on: date, skipped: set[date], count: int = 2) -> list[date]:
    """Was nach dem nächsten Termin kommt – höchstens zwei, bis zum Ende; damit ist klar, was «auslassen» trifft."""
    out, day = [], dl.following(c.plan, on)
    while len(out) < count and (c.plan.until is None or day <= c.plan.until):
        if day not in skipped:
            out.append(day)
        day = dl.following(c.plan, day)
    return out


def view(db: Session, order: Order) -> dict[str, Any]:
    """►►► **Der Abschnitt «Wiederholen»** – an jedem Auftrag der Kette derselbe. ◄◄◄"""
    root = root_of(db, order)
    c = of_root(db, root)
    if c is None:
        why = start_problem(db, order, clock.today(), None)
        return {"rent": _is_rent(db, order), "may_start": why is None, "why": why[1] if why else None}
    today = clock.today()
    n = None if cancelled(db, root) else next_of(db, c)
    reminder = unpaid(db, c)
    back = return_from(c)
    out = devices(db, c)
    return {
        "root": root.object_id, "rent": c.plan.rent, "every": c.plan.every, "first_on": c.plan.first,
        "until": c.plan.until, "reason": c.row.reason, "ended": ended(c) or cancelled(db, root), "may_start": False,
        "ends": [d for d in dl.ends(c.plan, max(today, c.plan.first)) if c.plan.until is None or d < c.plan.until]
        if c.plan.rent else [],
        "next": None if n is None else {"on": n.on, "create_on": n.start, "sentence": sentence(db, c, n),
                                         "missed": _missed(db, c, n), "waiting": bool(n.lacking)},
        "later": [] if c.plan.rent or n is None else _later(c, n.on, set(_skipped(db, root))),
        "missed": 0 if c.plan.rent or n is None or not _missed(db, c, n) else len(
            [d for d in open_slots(db, c, today) if d < today]),
        "rows": _rows(db, c), "devices": [{"piece": p, "since": d} for p, d in out],
        "stop": reminder.level if reminder is not None else None,
        "return_due": back is not None and back <= today and bool(out)}
