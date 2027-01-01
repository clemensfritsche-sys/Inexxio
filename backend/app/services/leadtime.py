"""►►► **Wie lange es wirklich dauert – gelernt, nie gepflegt** (Neubau E15; Entscheid des Inhabers 22.12.2026). ◄◄◄

Ein **Lauf** ist die Zeit, in der an einem Auftrag gearbeitet wurde, in Arbeitstagen: vom ersten «Nehmen» eines Schritts
(sonst dem ersten «erledigt») bis zum letzten Schluss, beide Tage zählen. Nie ab dem Anlegen – der Auftrag entsteht ja
früher, weil es dauert, und die Zahl schaukelte sich auf. Verglichen werden Aufträge derselben Vorlage, bei neuen
Stücken dazu desselben Artikels.

``Calendar`` sagt, was ein **Arbeitstag** ist: Montag bis Freitag, kein Feiertag der Gesellschaft, und für jeden Schritt
ist jemand mit einer seiner Fähigkeiten da (Ferien, Absenz, freier Tag laut Vertrag). Gemessen und geplant wird mit
demselben Kalender. Was nicht darin steckt: wie viel sonst ansteht – geplante Stunden je Schritt gibt es nicht.

``delivery`` lernt die **Lieferzeit** eines Artikels: von «Bestellt» bis zum Eingang, der die Menge voll macht, in
Kalendertagen. Eine Teillieferung lässt den Rest offen; ein Eingang geht an die Bestellung, die er genau voll macht, sonst an die
älteste.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from itertools import groupby
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..core import clock, reading
from ..domain import loop as dl
from ..domain import money as dm
from ..domain import piece as dp
from ..domain import order_states, policy
from ..domain import template as tpl
from ..domain.task_order import Timing
from ..models import Holiday, Log, Order, OrderPiece, Piece, StepDate, UserProfile, Version
from . import finish, order_status, steps, time_book
from . import money as beleg

#: Das Ereignis «Bestellt» am Artikel (Menge) – die Lieferzeit lernt daraus.
ORDERED = "article.ordered"
#: «Kommt nicht mehr» (oder vertippt) – das «Bestellt» (Nummer im Log) wartet ab da auf nichts mehr.
DROPPED = "article.order_dropped"
#: So viele Aufträge schaut die Messung höchstens an, bis sie genug Läufe hat.
LOOK_BACK = 60


class Calendar:
    """►► **Die Arbeitstage einer Gesellschaft** – einmal geladen, je Tag und Schritten gefragt. ◄◄"""

    def __init__(self, db: Session, company: int):
        self.off = {d for (d,) in db.query(Holiday.day).filter(Holiday.company_object_id == company,
                                                                Holiday.is_active.is_(True))}
        staff = db.query(UserProfile).filter(UserProfile.role.in_(policy.STAFF_ROLES)).all()
        self.staff = [(frozenset(p.competences or []), time_book.load(db, p)) for p in staff]
        self._memo: dict[tuple[date, tuple[frozenset[str], ...]], bool] = {}

    def _there(self, book: Any, day: date) -> bool:
        """Ist die Person da? Ohne jeden Vertrag gilt sie Montag bis Freitag als da."""
        if time_book.absence_on(book, day) is not None:
            return False
        return time_book.is_workday(book, day) if book.contracts else True

    def works(self, day: date, needs: tuple[frozenset[str], ...] = ()) -> bool:
        """Lässt sich an diesem Tag arbeiten? Eine Fähigkeit, die im Personal niemand hat, hält nichts auf – das
        meldet schon die Aufgabe selbst."""
        if day.weekday() > 4 or day in self.off:
            return False
        key = (day, needs)
        if key not in self._memo:
            able = [[b for has, b in self.staff if need & has] for need in needs if need]
            self._memo[key] = all(any(self._there(b, day) for b in books) for books in able if books)
        return self._memo[key]


def calendar(db: Session, company: int) -> Calendar:
    """Der Kalender einer Gesellschaft – im selben Lesedurchgang nur einmal gebaut."""
    return reading.cached(("leadtime.calendar", company), lambda: Calendar(db, company))


def next_day(db: Session, order: Order, got: steps.Loaded) -> date:
    """Der nächste Arbeitstag nach heute – die Vorgabe bei «Weiter am» («Ich muss warten»)."""
    cal, who = calendar(db, order.company_object_id), needs(got.steps.steps)
    days = [clock.today() + timedelta(days=i) for i in range(1, 32)]
    return next((d for d in days if cal.works(d, who)), days[0])


def needs(rows: list[dict[str, Any]]) -> tuple[frozenset[str], ...]:
    """Je Schritt die Fähigkeiten, von denen eine genügt."""
    return tuple(dict.fromkeys(frozenset(s.get("who") or []) for s in rows if s.get("who")))


# ─── Die Läufe ──────────────────────────────────────────────────────────────────────────────────────

def _span(db: Session, order: Order, got: steps.Loaded) -> Optional[tuple[date, date]]:
    """Der erste und der letzte Tag, an dem an diesem Auftrag gearbeitet wurde."""
    gone = {f.undoes_id for f in got.facts if f.undoes_id is not None}
    facts = [clock.local_day(f.created_at) for f in got.facts if f.undoes_id is None and f.id not in gone]
    ends = [d.day for u, d in finish.live_of(db, order).items() if u is not None]
    last = max(ends or facts, default=None)
    if last is None:
        return None
    took = db.execute(text("SELECT min(at) FROM task_takes WHERE task_key LIKE :k"),
                      {"k": f"step:{order.object_id}:%"}).scalar()
    first = clock.local_day(took) if took is not None else min(facts, default=last)
    return min(first, last), last


def runs(db: Session, *, template: Optional[int] = None, article: Optional[int] = None) -> list[int]:
    """►►► **Die letzten Läufe in Arbeitstagen**, der jüngste zuletzt – derselben Vorlage, bei ``article`` nur
    Aufträge, in denen er entstand. Nur abgeschlossene, nicht stornierte. ◄◄◄"""
    return reading.cached(("leadtime.runs", template, article), lambda: _runs(db, template, article))


def usual(db: Session, order: Order, version: Version) -> Optional[int]:
    """►► **Wie viele Arbeitstage ein solcher Auftrag üblicherweise dauert** (``domain/loop.usual``) – aus den letzten
    Läufen der Vorlage, bei neuen Stücken nur jenen mit demselben Artikel. Ohne Lauf ``None``. ◄◄"""
    article = None
    if tpl.start_pieces(dict(version.content or {})) == "new":
        article = next((p.article_object_id for p in finish.worked_on(db, order) if p.origin == dp.MADE), None)
    return dl.usual(runs(db, template=version.thing_object_id, article=article))


def timing(db: Session, order: Order, got: steps.Loaded, at: Optional[StepDate]) -> Timing:
    """►►► **Was ein offener Schritt über die Zeit sagt** – sein Termin, sonst «Fertig bis» und der letzte Tag, an dem
    der Auftrag dafür beginnen muss (``domain/task_order``). ◄◄◄ Ohne «Fertig bis» wird nichts gerechnet."""
    if at is not None and at.day is not None:
        return Timing(term=at.day, people=tuple(at.people), due=order.due)
    if order.due is None or order.due <= clock.today():
        return Timing(due=order.due, start=order.due)
    run = usual(db, order, got.version) if got.version is not None else None
    cal, who = calendar(db, order.company_object_id), needs(got.steps.steps)
    start = dl.before(order.due, run or 1, lambda d: cal.works(d, who), clock.today() - timedelta(days=1))
    return Timing(due=order.due, start=start, run=run)


def _runs(db: Session, template: Optional[int], article: Optional[int]) -> list[int]:
    q = db.query(Order).filter(Order.loop_to.is_(None))
    if template is not None:
        q = q.join(Version, Version.id == Order.version_id).filter(Version.thing_object_id == template)
    if article is not None:
        q = q.filter(db.query(OrderPiece.id).join(Piece, Piece.id == OrderPiece.piece_id).filter(
            OrderPiece.order_id == Order.id, Piece.article_object_id == article, Piece.origin == dp.MADE).exists())
    found: list[tuple[date, int]] = []
    past = q.order_by(Order.id.desc()).limit(LOOK_BACK).all()
    beleg.expect(past)
    states = order_status.of(db, past)
    for o in past:
        if beleg.cancellation_of(db, beleg.voucher_of(db, o)) is not None or not order_states.ended(states[o.id]):
            continue
        got = steps.load(db, o)
        span = _span(db, o, got) if got.steps else None
        if span is None:
            continue
        cal, who = calendar(db, o.company_object_id), needs(got.steps.steps)
        found.append((span[1], dl.workdays(span[0], span[1], lambda d, c=cal, w=who: c.works(d, w))))
        if len(found) == dl.LAST:
            break
    return [n for _, n in sorted(found, key=lambda x: x[0])]


# ─── Die Lieferzeit ─────────────────────────────────────────────────────────────────────────────────

#: Ohne Erfahrung gilt eine Bestellung nach so vielen Tagen als überfällig – dann fragt das ERP nach.
WAIT = 30


@dataclass(frozen=True)
class Ordered:
    """Eine Bestellung, die noch unterwegs ist: ``quantity`` fehlt noch von ``whole``."""

    id: int                         # der Eintrag «Bestellt» im Log
    day: date
    quantity: str
    whole: str
    expected: date


@dataclass(frozen=True)
class Coming:
    """Was unterwegs ist (rechtzeitig) – und seit wann eine Bestellung überfällig ist."""

    due: Decimal
    late: Optional[date]


def _orders_of(db: Session, article: int) -> list[tuple[Log, Optional[Any]]]:
    """Jedes «Bestellt» des Artikels, das älteste zuerst – und seit wann sein Rest nicht mehr kommt."""
    rows = [r for r in db.query(Log).filter(Log.event.in_([ORDERED, DROPPED]), Log.object_id == article).order_by(Log.id)
            if isinstance(r.payload, dict)]
    off = {int(r.payload["ordered"]): r.at for r in rows if r.event == DROPPED}
    return [(r, off.get(r.id)) for r in rows if r.event == ORDERED and r.payload.get("quantity")]


def delivery(db: Session, article: int) -> tuple[list[int], list[Ordered]]:
    """►► **Die gelernten Lieferzeiten** (Kalendertage, die jüngste zuletzt) **und was noch unterwegs ist** – offen ist
    bestellt minus eingegangen; gelernt wird erst vom letzten Teil. ◄◄"""
    return reading.cached(("leadtime.delivery", article), lambda: _delivery(db, article))


def _delivery(db: Session, article: int) -> tuple[list[int], list[Ordered]]:
    """Was an einem Tag kam, geht an die Bestellung, die es genau voll macht – sonst an die älteste. So nimmt ein Rest, der nie
    kommt, keiner späteren vollen Lieferung etwas weg."""
    rows = _orders_of(db, article)
    if not rows:
        return [], []
    whole = {r.id: Decimal(str(r.payload["quantity"]).replace("'", "")) for r, _ in rows}
    left, took = dict(whole), []
    came = [(at, content) for at, content in db.query(Piece.created_at, Piece.content).filter(
        Piece.article_object_id == article, Piece.origin == "supplier").order_by(Piece.created_at, Piece.id)]
    for day, group in groupby(came, key=lambda c: clock.local_day(c[0])):
        free = [[at, content] for at, content in group]
        waiting = [(r, [c for c in free if c[0] > r.at and (off is None or c[0] <= off)]) for r, off in rows if left[r.id]]
        waiting.sort(key=lambda w: sum((c[1] for c in w[1]), Decimal(0)) != left[w[0].id])
        for r, parts in waiting:
            for c in parts:
                used = min(left[r.id], c[1])
                left[r.id], c[1] = left[r.id] - used, c[1] - used
            if not left[r.id]:
                took.append((day - clock.local_day(r.at)).days)
    open_ = [(r, left[r.id], whole[r.id]) for r, off in rows if left[r.id] and off is None]
    lead = dl.usual(took)
    wait = timedelta(days=WAIT if lead is None else lead)
    return took, [Ordered(r.id, clock.local_day(r.at), dm.qty_text(left), dm.qty_text(whole), clock.local_day(r.at) + wait)
                  for r, left, whole in open_]


def coming(db: Session, article: int) -> Coming:
    """►► **Was unterwegs ist** – eine überfällige Bestellung zählt nicht mehr, sie wird gemeldet. ◄◄"""
    today = clock.today()
    rows = delivery(db, article)[1]
    late = [o.expected for o in rows if o.expected < today]
    return Coming(sum((Decimal(o.quantity.replace("'", "")) for o in rows if o.expected >= today), Decimal(0)),
                  min(late, default=None))
