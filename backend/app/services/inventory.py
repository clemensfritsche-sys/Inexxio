"""►►► **Was am Jahresende da ist – EINE Stelle** (Buchhaltung 4): das Lager und die angefangenen Aufträge an einem Stichtag. ◄◄◄

Alles aus Tatsachen mit Zeitpunkt (Eingang, Entnahme, Schluss, Stempel): das Inventar per 31.12. lässt sich im März genau so rechnen
wie am 1. Januar. **Es zählt nur, was auch als Kosten im Jahr steht** – ein Stück, dessen Rechnung erst im neuen Jahr gebucht ist,
gehört erst dazu, wenn seine Rechnung unter «Rechnungen über Neujahr» ins alte Jahr genommen ist; sonst stiege der Gewinn aus
nichts.

* **Lager** (``stock``): gekaufte Stücke, die uns gehören, zum Einstand, nach Rest. Betriebsmittel, Verschrottetes, Geliefertes und
  schon Verrechnetes nicht. Ohne Preis = eine Lücke, nie 0.
* **Eigentum anderer** (``foreign``): was bei uns liegt, aber jemand anderem gehört («Gehört» am Stück). Es steht mit Namen im
  Inventar und in der Zählliste, ohne Wert, und zählt nie zum Bestand. Es gilt der Besitzer **am Stichtag** (``piece_owner.at``).
* **Angefangen** (``jobs``): je Auftrag ohne Schlussrechnung seine Kosten bis zum Stichtag, höchstens sein Preis. Was zu einem Auftrag
  gehört und selbst nichts verrechnet, zählt bei ihm. Macht ein Auftrag Teile fürs Lager, zählt, was davon noch da ist.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from functools import cached_property
from typing import Optional

from sqlalchemy import func, or_, text

from ..core import clock
from ..domain import money, order_states
from ..domain import piece as dp
from ..domain import template as tpl
from ..domain.costing import cents
from ..models import (Cancellation, Order, OrderFinish, OrderPiece, Piece, StepFact, StepUse, VoucherLine, VoucherLinePiece)
from . import costing, expenses, finish, objects, order_status, piece_owner, pieces, record_labels, steps
from .ledger import Book

ZERO = Decimal(0)


@dataclass(frozen=True)
class Item:
    """Ein Stück im Lager am Stichtag – ``value`` leer: ohne Preis."""

    object_id: int
    article: int
    name: str
    lot: Optional[str]
    rest: Decimal
    unit: str
    value: Optional[Decimal]
    #: Bei Eigentum anderer: wem es gehört.
    owner: str = ""
    owner_nr: Optional[int] = None


@dataclass
class Job:
    """Ein angefangener Auftrag am Stichtag: was er bis dahin kostete, sein Preis, was davon als Bestand zählt."""

    order: Order
    title: str
    cost: Decimal
    price: Optional[Decimal]
    value: Decimal
    #: Fertig, aber ohne Rechnung – ein Vorschlag für «Arbeit geliefert, noch nicht verrechnet».
    finished: bool = False
    deposits: Decimal = ZERO
    gaps: list[str] = field(default_factory=list)


class Inventory:
    """►►► **Lager und angefangene Aufträge einer Gesellschaft am 31. Dezember.** ◄◄◄ ``late``: Geldereignisse des neuen Jahres, die
    als Kosten ins alte genommen sind."""

    def __init__(self, book: Book, year: int, late: frozenset[int] = frozenset()) -> None:
        self.book, self.db, self.year, self.late = book, book.db, year, late
        self.end, self.month = date(year, 12, 31), date(year, 12, 1)
        #: Der erste Augenblick des neuen Jahres.
        self.cut = datetime.combine(self.end + timedelta(days=1), datetime.min.time(), clock.ZONE).astimezone(timezone.utc)
        self._costs: dict[int, tuple[Decimal, list[str]]] = {}
        self._busy: set[int] = set()

    @cached_property
    def corrected(self) -> dict[int, list[int]]:
        """►► **Rechnungen, die am Stichtag standen und erst danach gegengebucht sind** ◄◄ – je Rechnung, womit sie neu gebucht ist.
        Festgeschrieben sind die Kosten der alten, also zählt sie weiter."""
        bills = [e for e in self.book.events if e.kind == money.SUPPLIER_INVOICE]
        back = {e.reverses_id: e.period for e in self.book.events if e.reverses_id}
        return {old.id: [e.id for e in bills if e.booking_no > old.booking_no and (
                    e.document_id == old.document_id
                    or (e.party_object_id, e.supplier_number) == (old.party_object_id, old.supplier_number))]
                for old in bills if old.id in back and old.period <= self.month < back[old.id]}

    @cached_property
    def _standing(self) -> set[int]:
        """Die davon, die am Stichtag zählen: ist die neue ins alte Jahr genommen (``late``), zählt sie statt der alten."""
        return {old for old, new in self.corrected.items() if not self.late & set(new)}

    @cached_property
    def _gone(self) -> Optional[frozenset[int]]:
        """Welche Rechnungen am Stichtag nicht zählen – leer: genau die gegengebuchten."""
        if not self._standing:
            return None
        back = {e.reverses_id for e in self.book.events if e.reverses_id}
        return frozenset((back - self._standing).union(*(self.corrected[i] for i in self._standing)))

    @cached_property
    def _lines(self) -> dict[int, int]:
        """Stück → seine Belegzeile am Stichtag, wo es seither an einer neuen Rechnung hängt (aus dem Log des Stücks)."""
        if not self._standing:
            return {}
        new = [e.id for e in self.book.events if e.kind == money.SUPPLIER_INVOICE and not self._in_year(e.id)]
        rows = self.db.execute(text(
            "SELECT p.id, was.id FROM voucher_lines now JOIN pieces p ON p.voucher_line_id = now.id "
            "JOIN log l ON l.object_id = p.object_id AND l.table_name = 'pieces' AND l.action = 'update' "
            "JOIN voucher_lines was ON was.id = (l.changes -> 'voucher_line_id' ->> 0)::bigint "
            "WHERE now.money_event_id = ANY(:new) AND was.money_event_id = ANY(:old) ORDER BY l.id"),
            {"new": new, "old": list(self._standing)})
        return {p: line for p, line in rows}

    def _costs_of(self, rows: list[Piece]) -> dict[int, Optional[Decimal]]:
        """Der Einstand je Stück am Stichtag."""
        return pieces.costs(self.db, rows, lines=self._lines, gone=self._gone)

    def _in_year(self, event_id: Optional[int]) -> bool:
        e = self.book.by_id.get(event_id) if event_id else None
        return e is not None and (e.period <= self.month or e.id in self.late)

    # ─── Die Stücke ─────────────────────────────────────────────────────────────────────────────────

    @cached_property
    def there(self) -> dict[int, tuple[Piece, Decimal]]:
        """Jedes Stück, das am Stichtag uns gehörte und da war – mit seinem Rest."""
        return {i: got for i, got in self._present.items() if i not in self._theirs}

    @cached_property
    def foreign(self) -> list[Item]:
        """►► **Eigentum anderer bei uns**: Teile im Regal und Maschinen, mit Namen und ohne Wert. ◄◄"""
        found = [(p, rest, self._theirs[i]) for i, (p, rest) in self._present.items() if i in self._theirs]
        names = record_labels.labels(self.db, {n for p, _, owner in found for n in (p.article_object_id, owner)})
        return [Item(p.object_id, p.article_object_id, names[p.article_object_id].name if p.article_object_id in names else "", p.lot,
                     rest, pieces._unit(self.db, p), None, names[owner].name if owner in names else "", owner)
                for p, rest, owner in found]

    @cached_property
    def _theirs(self) -> dict[int, int]:
        """Stück → wem es am Stichtag gehörte, wenn nicht uns."""
        rows = self.db.query(Piece.id).filter(Piece.company_object_id == self.book.nr, Piece.created_at < self.cut)
        return piece_owner.at(self.db, [i for (i,) in rows], self.end)

    @cached_property
    def _present(self) -> dict[int, tuple[Piece, Decimal]]:
        """Was am Stichtag da war und kein Betriebsmittel von uns ist, noch ohne die Frage «Gehört»."""
        rows = self.db.query(Piece).filter(Piece.company_object_id == self.book.nr, Piece.created_at < self.cut).order_by(Piece.id).all()
        ids = [p.id for p in rows]
        assets, owned = pieces._assets(self.db, rows), pieces.ours(self.db, rows)
        marks, gone = pieces._latest_marks(self.db, ids, self.cut), pieces.taken(self.db, ids, self.cut)
        out = {}
        for p in rows:
            rest = p.content - gone.get(p.id, ZERO)
            if (rest > 0 and owned[p.id] and (not assets.get(p.id) or p.id in self._theirs) and marks.get(p.id) not in dp.GONE
                    and p.id not in self.delivered and p.id not in self._sold):
                out[p.id] = (p, rest)
        return out

    @cached_property
    def delivered(self) -> dict[int, int]:
        """Stück → Auftrag: bis zum Stichtag beim Kunden – der Auftrag, der es verkaufte; eine Reparatur danach gab es nur zurück."""
        rows = (self.db.query(OrderFinish).join(Order, Order.id == OrderFinish.order_id)
                .filter(Order.company_object_id == self.book.nr, OrderFinish.day <= self.end).order_by(OrderFinish.id).all())
        trips = finish.handed(rows)
        again = {p.id: p for p in self.db.query(Piece).filter(Piece.id.in_([i for i, t in trips.items() if len(t) > 1]))}
        return {i: (finish.sale_of(self.db, again[i], t) if i in again else t[0]).order_id for i, t in trips.items()}

    @cached_property
    def billed(self) -> set[int]:
        """Die Belege, deren Schlussrechnung im Jahr (oder früher) steht."""
        return {e.voucher_id for e in self.book.events if e.kind == money.INVOICE and e.period <= self.month}

    @cached_property
    def _sold(self) -> set[int]:
        rows = self.db.query(VoucherLinePiece.piece_id).join(VoucherLine, VoucherLine.id == VoucherLinePiece.line_id).filter(
            VoucherLine.voucher_id.in_(self.billed), VoucherLinePiece.is_active, VoucherLine.is_active,
            ~finish.came_back(self.end))
        return {i for (i,) in rows} if self.billed else set()

    @cached_property
    def stock(self) -> list[Item]:
        """►► **Das Lager**: gekaufte Stücke mit Rest und Einstand. ◄◄"""
        found = [(p, rest) for p, rest in self.there.values() if self._maker(p) is None]
        costs = self._costs_of([p for p, _ in found])
        roots = {p.id: pieces._root(self.db, p) for p, _ in found}
        hangs = {i: self._lines.get(r.id, r.voucher_line_id) for i, r in roots.items()}
        wanted = {ln for ln in hangs.values() if ln}
        lines = dict(self.db.query(VoucherLine.id, VoucherLine.money_event_id).filter(VoucherLine.id.in_(wanted)).all()) if wanted else {}
        names = record_labels.labels(self.db, {p.article_object_id for p, _ in found})
        out = []
        for p, rest in found:
            line, cost = hangs[p.id], costs[p.id]
            if line and not self._in_year(lines.get(line)):
                continue
            out.append(Item(p.object_id, p.article_object_id, names[p.article_object_id].name if p.article_object_id in names else "",
                            p.lot, rest, pieces._unit(self.db, p), None if cost is None else cents(cost * rest / p.content)))
        return out

    # ─── Die Aufträge ───────────────────────────────────────────────────────────────────────────────

    @cached_property
    def orders(self) -> dict[int, Order]:
        return {o.id: o for o in self.db.query(Order).filter(Order.company_object_id == self.book.nr, Order.created_at < self.cut)}

    @cached_property
    def _loaded(self) -> dict[int, steps.Loaded]:
        return steps.load_many(self.db, list(self.orders.values()))

    def _bills(self, order: Order) -> bool:
        """Verrechnet dieser Auftrag selbst etwas?"""
        found = self._loaded[order.id].version
        return tpl.billing(dict(found.content or {}) if found is not None else {}) not in (None, tpl.NONE)

    @cached_property
    def groups(self) -> dict[int, list[Order]]:
        """►► Je Auftrag, bei dem die Kosten zählen, die Aufträge, die dazugehören. ◄◄"""
        by_nr = {o.object_id: o for o in self.orders.values()}
        out: dict[int, list[Order]] = defaultdict(list)
        for o in self.orders.values():
            top, seen = o, {o.id}
            while not self._bills(top) and top.belongs_to in by_nr and by_nr[top.belongs_to].id not in seen:
                top = by_nr[top.belongs_to]
                seen.add(top.id)
            out[top.id].append(o)
        return out

    @cached_property
    def _known(self) -> set[int]:
        return {o.id for o in self.orders.values()}

    @cached_property
    def _group_of(self) -> dict[int, int]:
        return {o.id: top for top, rows in self.groups.items() for o in rows}

    @cached_property
    def _makers(self) -> dict[int, int]:
        """Selbst gemachtes Stück → der Auftrag, in dem es entstand."""
        rows = self.db.query(OrderPiece.piece_id, func.min(OrderPiece.id)).join(Piece, Piece.id == OrderPiece.piece_id).filter(
            Piece.company_object_id == self.book.nr, Piece.origin == dp.MADE).group_by(OrderPiece.piece_id).all()
        first = dict(self.db.query(OrderPiece.id, OrderPiece.order_id).filter(OrderPiece.id.in_([i for _, i in rows]))) if rows else {}
        marks = pieces._latest_marks(self.db, [p for p, _ in rows])
        return {p: first[i] for p, i in rows if marks.get(p) != "void"}

    def _maker(self, p: Piece) -> Optional[int]:
        return self._makers.get(pieces._root(self.db, p).id)

    @cached_property
    def _made(self) -> dict[int, list[Piece]]:
        """Je Gruppe die Stücke, die sie bis zum Stichtag machte."""
        out: dict[int, list[Piece]] = defaultdict(list)
        ids = list(self._makers)
        for p in self.db.query(Piece).filter(Piece.id.in_(ids), Piece.created_at < self.cut) if ids else []:
            if self._makers[p.id] in self._group_of:
                out[self._group_of[self._makers[p.id]]].append(p)
        return out

    def _unit_value(self, group: int) -> Decimal:
        """Was eine Einheit eines selbst gemachten Teils kostete."""
        made = sum((p.content for p in self._made[group]), ZERO)
        return self.cost(group)[0] / made if made else ZERO

    @cached_property
    def _hours(self) -> dict[int, float]:
        """Je Auftrag die gestempelten Minuten bis zum Stichtag."""
        rows = costing._hours(self.db, {o.object_id for o in self.orders.values()})
        return {nr: sum(n for months in people.values() for m, n in months.items() if m <= self.month) for nr, people in rows.items()}

    @cached_property
    def _uses(self) -> dict[int, list[tuple[Piece, Decimal]]]:
        """Je Auftrag, was bis zum Stichtag entnommen war und uns gehörte."""
        undone = self.db.query(StepFact.undoes_id).filter(StepFact.undoes_id.isnot(None), StepFact.created_at < self.cut)
        rows = self.db.query(StepUse, Piece).join(Piece, Piece.id == StepUse.piece_id).join(Order, Order.id == StepUse.order_id).filter(
            Order.company_object_id == self.book.nr, StepUse.created_at < self.cut, StepUse.quantity.isnot(None),
            StepUse.fact_id.notin_(undone)).order_by(StepUse.id).all()
        owned = pieces.ours(self.db, {p.id: p for _, p in rows}.values())
        out: dict[int, list[tuple[Piece, Decimal]]] = defaultdict(list)
        for u, p in rows:
            if owned[p.id]:
                out[u.order_id].append((p, u.quantity))
        gone = self.db.query(Piece).filter(Piece.id.in_(self.delivered)).all() if self.delivered else []
        whole = pieces.left_whole(self.db, gone)
        for p in gone:
            if pieces.ours(self.db, [p])[p.id]:
                out[self.delivered[p.id]].append((p, whole[p.id]))
        return out

    def _bought(self, order: Order) -> Decimal:
        """Am Auftrag eingekauft und im Jahr gebucht – ohne das, was ein Stück wurde (das zählt im Lager und bei der Entnahme)."""
        rows = [(ln, chf) for _, ln, chf in expenses.order_lines(self.db, order, (money.GOODS, money.LANDED, money.COST),
                                                        known=self._known, gone=self._gone)
                if self._in_year(ln.money_event_id)]
        ids = [ln.id for ln, _ in rows]
        moved = [i for i, line in self._lines.items() if line in ids]
        stocked = self.db.query(Piece).filter(or_(Piece.voucher_line_id.in_(ids), Piece.id.in_(moved)), Piece.origin != dp.SPLIT,
                                              Piece.created_at < self.cut).all() if ids else []
        costs = self._costs_of(stocked)
        return sum((chf for _, chf in rows), ZERO) - sum((c for c in costs.values() if c is not None), ZERO)

    def cost(self, group: int) -> tuple[Decimal, list[str]]:
        """►► **Was eine Gruppe bis zum Stichtag kostete**: Material, Fremdes, Stunden – und was darin fehlt. ◄◄"""
        if group in self._costs:
            return self._costs[group]
        if group in self._busy:                            # A braucht ein Teil aus B und B eines aus A
            return ZERO, []
        self._busy.add(group)
        total, gaps, minutes = ZERO, set(), 0.0
        for o in self.groups[group]:
            total += self._bought(o)
            minutes += self._hours.get(o.object_id, 0.0)
            rows = self._uses.get(o.id, [])
            costs = self._costs_of([p for p, _ in rows])
            for p, quantity in rows:
                maker = self._maker(p)
                other = self._group_of.get(maker) if maker is not None else None
                if costs[p.id] is not None:
                    total += costs[p.id] * quantity / p.content
                elif other is not None:
                    total += self._unit_value(other) * quantity if other != group else ZERO
                else:
                    gaps.add(f"Stück {objects.obj_nr(p.object_id)} {'gehörte jemand anderem und ist' if p.id in self._theirs else 'ist'} ohne Preis")
        if minutes:
            rate = costing.rate(self.db, self.book.nr, self.end + timedelta(days=1)).value
            if rate is None:
                gaps.add("Stunden ohne Arbeitssatz")
            else:
                total += rate * Decimal(round(minutes)) / 60
        self._busy.discard(group)
        self._costs[group] = (cents(total), sorted(gaps))
        return self._costs[group]

    @cached_property
    def _finished(self) -> set[int]:
        """Die Aufträge, die am Stichtag fertig waren: massgebend ist der Tag des letzten Schlusses, auch wenn ihn jemand später
        erfasste – ohne Schluss der letzte Schritt."""
        states = order_status.of(self.db, list(self.orders.values()))
        if not self.orders:
            return set()
        steps = dict(self.db.query(StepFact.order_id, func.max(StepFact.created_at)).filter(
            StepFact.order_id.in_(self.orders)).group_by(StepFact.order_id).tuples())
        ends = dict(self.db.query(OrderFinish.order_id, func.max(OrderFinish.day)).filter(
            OrderFinish.order_id.in_(self.orders), OrderFinish.outcome != "returned").group_by(OrderFinish.order_id).tuples())
        return {i for i, state in states.items() if order_states.ended(state)
                and (ends[i] <= self.end if i in ends else i in steps and steps[i] < self.cut)}

    @cached_property
    def _cancelled(self) -> set[int]:
        rows = self.db.query(Cancellation.voucher_id).filter(Cancellation.voucher_id.in_(self.book.vouchers),
                                                             Cancellation.created_at < self.cut)
        return {i for (i,) in rows} if self.book.vouchers else set()

    @cached_property
    def jobs(self) -> list[Job]:
        """►►► **Die angefangenen Aufträge** – und die fertigen ohne Rechnung (``finished``). ◄◄◄"""
        sales = {v.order_id: v for v in self.book.vouchers.values() if v.direction == "in" and v.order_id}
        held = {s.voucher: s.deposits for s in self.book.open_at(self.month)}
        out = []
        for top in self.groups:
            o, voucher = self.orders[top], sales.get(top)
            bills = self._bills(o)
            if voucher is not None and (voucher.id in self.billed or voucher.id in self._cancelled):
                continue
            cost, gaps = self.cost(top)
            done = top in self._finished
            if cost <= 0 and not gaps and not (bills and done):
                continue
            job = Job(o, o.title or objects.obj_nr(o.object_id), cost, None, cost, gaps=list(gaps))
            if bills:
                self._priced(job, done, held.get(voucher.id, ZERO) if voucher is not None else ZERO)
            else:
                self._made_here(job, top)
            if job.value > 0 or job.gaps or job.finished:
                out.append(job)
        return out

    def _priced(self, job: Job, done: bool, deposits: Decimal) -> None:
        """Ein Auftrag mit Rechnung: höchstens sein Preis."""
        price, _, missing = costing._price(self.db, job.order)
        job.gaps += missing
        if not missing:
            job.price = price
            job.value = min(job.cost, max(price, ZERO))
        job.finished, job.deposits = done and price > 0, min(deposits, price)

    def _made_here(self, job: Job, top: int) -> None:
        """Ein Auftrag ohne Rechnung: nur, was von seinen Teilen noch da ist."""
        made = self._made[top]
        if made:
            left = sum((self.there[p.id][1] for p in made if p.id in self.there), ZERO)
            left += sum((rest for i, (p, rest) in self.there.items() if p.parent_id and self._maker(p) in self._group_of
                         and self._group_of[self._maker(p)] == top), ZERO)
            whole = sum((p.content for p in made), ZERO)
            job.value = cents(job.cost * min(left, whole) / whole)
        else:                                              # für uns selbst, ohne ein Teil: Kosten, nie ein Bestand
            job.value, job.gaps = ZERO, []


