"""►►► **Rückruf: wer etwas Gesperrtes draussen hat, wird informiert** (Inhaber 31.12.2026, U137; R85). ◄◄◄

Eine **Sperre** ist die eines Stücks (was zusammen gesperrt wurde, ist eine: ``piece_marks.with_id``) oder die einer Fassung («die
bisherige: gesperrt»; eine, die nur aufgebraucht wird, ruft nichts zurück). Betroffen ist, wer etwas davon **hat**: das Stück
selbst, ein Gerät, in dem es steckt (jede Ebene), eine Kiste, in der es liegt, oder Material, das bei ihm vor Ort verbaut wurde.

* Nur Kunden: verkauft, vermietet, geliefert oder sein eigenes. Was in einem laufenden Auftrag auswärts ist, haben wir in der Hand.
* Nicht, was schon gesperrt hinausging: das weiss er. Nicht, was zurück oder verschrottet ist.
* Je Sperre eine Aufgabe fürs Büro (``recall:…``), bis jeder informiert ist; kommt etwas dazu, geht sie wieder auf.

Nichts davon ist gespeichert ausser «Kunde informiert» (``recall_notes``, append-only). Gelesen wird von den Sperren her, je Ebene
eine Handvoll Abfragen, nie je Stück; was draussen war und wann, sagt ``going_out``."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Iterable, Optional

from sqlalchemy import text, tuple_
from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import article as art
from ..domain import competences, policy, task_order
from ..domain import piece as dp
from ..domain import recall as dr
from ..domain.errors import Conflict, NotFound
from ..models import (Order, OrderFinish, Piece, RecallNote, StepFact, StepUse, UserProfile, Version,
                      VersionConfirmation)
from . import finish, going_out, objects, pieces, record_labels, removals, tasks

KEY = "recall:{block}"
PART = "rueckruf"


# ─── Die Sperren, die gelten ────────────────────────────────────────────────────────────────────────

@dataclass
class Block:
    """Eine Sperre: ihr Datensatz (Stück oder Artikel), seit wann, warum, und was sie sperrt (``pieces.id`` → seit wann)."""

    key: str
    object_id: int
    article: int
    name: Optional[str]
    at: datetime
    reason: str
    mark_id: Optional[int] = None
    n: Optional[int] = None
    roots: dict[int, datetime] = field(default_factory=dict)
    #: Jedes Stück dieser Sperre (Objektnummern) – die Liste steht an jedem; an der Fassung steht sie am Artikel.
    places: set[int] = field(default_factory=set)


def _pieces_blocked(db: Session) -> list[Block]:
    rows = db.execute(text(
        "SELECT m.id, m.with_id, m.piece_id, m.created_at, m.reason, p.object_id, p.article_object_id, p.designation FROM "
        f"(SELECT DISTINCT ON (piece_id) id, with_id, piece_id, kind, created_at, reason FROM {pieces.MARKED} k "
        "ORDER BY piece_id, id DESC) m JOIN pieces p ON p.id = m.piece_id WHERE m.kind = 'blocked' ORDER BY m.id")).all()
    out: dict[int, Block] = {}
    for r in rows:
        first = r.with_id or r.id
        b = out.setdefault(first, Block(str(first), r.object_id, r.article_object_id, r.designation, r.created_at, r.reason,
                                        mark_id=first))
        b.roots[r.piece_id] = r.created_at
        b.places.add(r.object_id)
    return list(out.values())


def _versions_blocked(db: Session) -> list[Block]:
    """Die Fassungen, die ihre Nachfolgerin sperrte – seit diese gilt (bei Sicherheitsrelevantem: seit der zweiten Person)."""
    things = {nr for nr, in db.query(Version.thing_object_id).filter(
        Version.content["change"]["previous"].astext == "blocked").distinct()}
    if not things:
        return []
    rows = db.query(Version).filter(Version.thing_object_id.in_(things)).order_by(Version.thing_object_id, Version.n).all()
    since = dict(db.query(VersionConfirmation.version_id, VersionConfirmation.created_at).filter(
        VersionConfirmation.version_id.in_([v.id for v in rows])).all())
    of: dict[int, list[Version]] = defaultdict(list)
    for v in rows:
        if art.counts("", art.Seen(v.id, v.n, dict(v.content), v.id in since)):
            of[v.thing_object_id].append(v)
    out = {(old.thing_object_id, old.n): Block(objects.version_nr(old.thing_object_id, old.n), old.thing_object_id,
                                               old.thing_object_id, None, since.get(new.id, new.created_at), new.reason, n=old.n)
           for found in of.values() for old, new in zip(found, found[1:])
           if (new.content.get("change") or {}).get("previous") == "blocked"}
    for p in db.query(Piece).filter(tuple_(Piece.article_object_id, Piece.version_n).in_(out)) if out else ():
        b = out[p.article_object_id, p.version_n]
        b.roots[p.id] = b.at
    return [b for b in out.values() if b.roots]


# ─── Wohin es ging: hinauf ──────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Site:
    """Material, das ein Auftrag ohne Stück bei seinem Kunden verbaute."""

    order_id: int


@dataclass
class _Up:
    every: dict[int, Piece] = field(default_factory=dict)
    #: Worin es verbaut ist (``pieces.id``), oder der Auftrag ohne Stück.
    into: dict[int, set[Any]] = field(default_factory=lambda: defaultdict(set))
    #: In welchem Stück es liegt.
    lies: dict[int, int] = field(default_factory=dict)
    here: set[int] = field(default_factory=set)            # es gibt es noch für sich

    def ends(self, i: int, seen: Optional[set[int]] = None) -> set[Any]:
        """Wo es am Ende ist: es selbst, das äusserste Gerät, der Auftrag vor Ort."""
        seen = seen if seen is not None else set()
        if i in seen:
            return set()
        seen.add(i)
        out: set[Any] = set()
        for x in self.into[i]:
            out |= {x} if isinstance(x, Site) else self.ends(x, seen)
        if i in self.here:
            box = self.lies.get(i)
            out |= self.ends(box, seen) if box is not None and box not in self.here else {i}
        return out

    def held(self, i: int) -> list[int]:
        """Es und worin es liegt, bis zum Äussersten."""
        out = [i]
        while (box := self.lies.get(out[-1])) is not None and box not in out:
            out.append(box)
        return out


def _up(db: Session, roots: Iterable[int]) -> _Up:
    got, todo = _Up(), set(roots)
    for _ in range(pieces.DEPTH_MAX):
        todo -= set(got.every)
        if not todo:
            break
        rows = db.query(Piece).filter(Piece.id.in_(todo)).all()
        got.every |= {p.id: p for p in rows}
        got.here |= _still(db, rows)
        holders = pieces._latest_holders(db, todo)
        box = dict(db.query(Piece.object_id, Piece.id).filter(Piece.object_id.in_(set(holders.values()))).all())
        got.lies |= {i: box[h] for i, h in holders.items() if h in box}
        todo = _built_into(db, got, todo) | set(got.lies.values())
    return got


def _still(db: Session, rows: list[Piece]) -> set[int]:
    ids = [p.id for p in rows]
    marks, taken = pieces._latest_marks(db, ids), pieces.taken(db, ids)
    return {p.id for p in rows if marks.get(p.id) not in dp.GONE and p.content > taken.get(p.id, 0)}


def _built_into(db: Session, got: _Up, ids: set[int]) -> set[int]:
    """Worin diese Stücke verbaut sind – ohne Ausgebautes und Betriebsmittel; was vom Träger danach abgeteilt wurde, trägt es mit."""
    from . import uses
    took = db.query(StepUse).filter(StepUse.piece_id.in_(ids), StepUse.quantity.isnot(None), text(uses._LIVE)).all()
    gone = removals.gone(db, [u.id for u in took])
    took = [u for u in took if u.quantity > gone.get(u.id, 0)]
    facts = {f.id: f for f in db.query(StepFact).filter(StepFact.id.in_({u.fact_id for u in took}))} if took else {}
    parts = pieces.parts_of(db, {f.piece_id for f in facts.values() if f.piece_id})
    out: set[int] = set()
    for u in took:
        f = facts[u.fact_id]
        if f.piece_id is None:
            got.into[u.piece_id].add(Site(f.order_id))
            continue
        carriers = {f.piece_id} | {p.id for p in parts[f.piece_id] if p.created_at > u.created_at}
        got.into[u.piece_id] |= carriers
        out |= carriers
    return out


# ─── Wer es hat ─────────────────────────────────────────────────────────────────────────────────────

@dataclass
class Thing:
    """Was ein Kunde davon hat: ein Stück (mit Inhalt) oder ein Auftrag vor Ort (ohne)."""

    object_id: int
    order: Optional[int] = None                            # orders.id: womit es zu ihm kam
    piece: Optional[Piece] = None
    informed: bool = False


@dataclass
class Customer:
    who: int                                               # die Firma, sonst die Person
    things: list[Thing] = field(default_factory=list)
    note: Optional[RecallNote] = None                      # das jüngste «informiert»

    @property
    def informed(self) -> bool:
        """Er weiss von allem, was er hat."""
        return all(t.informed for t in self.things)


@dataclass
class Recall:
    block: Block
    customers: list[Customer]

    @property
    def done(self) -> int:
        return sum(c.informed for c in self.customers)

    @property
    def open(self) -> bool:
        return self.done < len(self.customers)

    @property
    def count(self) -> int:
        return sum(len(c.things) for c in self.customers)


@dataclass(frozen=True)
class _Out:
    who: int
    since: datetime
    order: Optional[int]


def _outside(db: Session, up: _Up, ends: set[Any]) -> dict[Any, _Out]:
    """►► **Was davon bei einem Kunden ist** ◄◄ – je Stück bzw. Auftrag vor Ort: bei wem, seit wann draussen, mit welchem Auftrag."""
    rows = [up.every[i] for i in ends if not isinstance(i, Site)]
    now = {i: t for i, stays in going_out._stays(db, rows).items() if (t := dr.trip(stays))}
    held = {j for i in now for j in up.held(i)}
    mine = pieces.ours(db, [up.every[j] for j in held], sale=True)
    trips = finish.handed(db.query(OrderFinish).filter(OrderFinish.piece_id.in_(held)).order_by(OrderFinish.id)) if held else {}
    running, sold = pieces._running(db, now), finish.on_line(db, now)
    keys = {x.order_id for x in ends if isinstance(x, Site)} | {r.order_id for r in running.values()}
    orders = {o.id: o for o in db.query(Order).filter(Order.id.in_(keys))} if keys else {}
    firm, out_there = parties(db, {o.party_object_id for o in orders.values() if o.party_object_id})
    out: dict[Any, _Out] = {}
    for i, (since, stay) in now.items():
        run = running.get(i)
        away = run is not None and stay.start >= run.created_at and firm.get(orders[run.order_id].party_object_id) != stay.who
        if away or all(mine[j] and j not in trips for j in up.held(i)):
            continue                                       # bei der Arbeit auswärts, oder unseres bei jemandem, der es nie kaufte
        out[i] = _Out(stay.who, since, trips[i][0].order_id if i in trips else sold[i][1].order_id if i in sold else None)
    for x in ends:
        if isinstance(x, Site) and (nr := orders[x.order_id].party_object_id) in out_there:
            out[x] = _Out(firm[nr], orders[x.order_id].created_at, x.order_id)
    return out


def parties(db: Session, nrs: set[int]) -> tuple[dict[int, int], set[int]]:
    """Je Person ihre Firma (sonst sie selbst), und wer davon nicht zu uns gehört."""
    firm = {nr: nr for nr in nrs} | {p: f for p, f in db.query(UserProfile.object_id, UserProfile.company_object_id).filter(
        UserProfile.object_id.in_(nrs)) if f}
    nodes = pieces._nodes(db, nrs)
    return firm, {nr for nr in nrs if dp.outside((nodes[nr].holder,))}


def every(db: Session) -> list[Recall]:
    """►►► **Jede Sperre, von der ein Kunde etwas hat** ◄◄◄ – die älteste zuerst, auch wo schon alle informiert sind."""
    blocks = [*_pieces_blocked(db), *_versions_blocked(db)]
    if not blocks:
        return []
    up = _up(db, {i for b in blocks for i in b.roots})
    ends = {i: up.ends(i) for b in blocks for i in b.roots}
    there = _outside(db, up, {x for found in ends.values() for x in found})
    keys = {x.order_id: x for x in there if isinstance(x, Site)}
    nr_of = dict(db.query(Order.id, Order.object_id).filter(Order.id.in_(keys)).all()) if keys else {}
    out: list[Recall] = []
    for b in blocks:
        of: dict[int, Customer] = {}
        hit = {x for i, at in b.roots.items() for x in ends[i]
               if x in there and (isinstance(x, Site) or there[x].since <= at)}         # sonst ging es schon gesperrt hinaus
        for x in hit:
            o = there[x]
            of.setdefault(o.who, Customer(o.who)).things.append(
                Thing(nr_of[x.order_id], o.order) if isinstance(x, Site) else Thing(up.every[x].object_id, o.order, up.every[x]))
        if of:
            out.append(Recall(b, sorted(of.values(), key=lambda c: c.who)))
    _named(db, out)
    _notes(db, out)
    return sorted(out, key=lambda r: (r.block.at, r.block.key))


def _named(db: Session, found: list[Recall]) -> None:
    """Wie die Sache heisst: die Bezeichnung des Stücks, sonst sein Artikel; an der Fassung mit ihr."""
    names = record_labels.labels(db, {r.block.article for r in found if not r.block.name}) if found else {}
    for r in found:
        b = r.block
        b.name = b.name or names[b.article].name or objects.obj_nr(b.article)
        if b.n:
            b.name = f"{b.name}, Fassung {b.n}"
        for c in r.customers:
            c.things.sort(key=lambda t: t.object_id)


def _notes(db: Session, found: list[Recall]) -> None:
    """«Informiert» – für das, was er damals davon hatte; eine Zeile einer Person gilt auch für ihre Firma."""
    marks, whats = {r.block.mark_id for r in found if r.block.mark_id}, {r.block.object_id for r in found if r.block.n}
    if not found:
        return
    rows = db.query(RecallNote).filter(RecallNote.mark_id.in_(marks) | RecallNote.article_object_id.in_(whats)).order_by(
        RecallNote.id).all()
    gone = {x.undoes_id for x in rows}
    firm, _ = parties(db, {x.customer_object_id for x in rows})
    of: dict[tuple[Any, int], list[RecallNote]] = defaultdict(list)
    for x in rows:
        if x.undoes_id is None and x.id not in gone:
            of[x.mark_id or (x.article_object_id, x.version_n), firm[x.customer_object_id]].append(x)
    for r in found:
        for c in r.customers:
            told = of[r.block.mark_id or (r.block.object_id, r.block.n), c.who]
            c.note = told[-1] if told else None
            known = {nr for x in told for nr in x.things}
            for t in c.things:
                t.informed = t.object_id in known


def at(db: Session, object_id: int) -> list[Recall]:
    """Die Rückrufe an diesem Datensatz: hier gesperrt (Stück, Artikel), oder das Stück ist selbst betroffen."""
    return [r for r in every(db) if here(r, object_id) or any(t.object_id == object_id for c in r.customers for t in c.things)]


def here(r: Recall, object_id: int) -> bool:
    """Wurde hier gesperrt?"""
    return object_id in (r.block.places if r.block.n is None else {r.block.object_id})


# ─── «Kunde informiert» ─────────────────────────────────────────────────────────────────────────────

def inform(db: Session, actor: UserProfile, object_id: int, block: str, customer: int, how: Any, note: Any = None) -> RecallNote:
    """►► **«Kunde informiert»** – ein Mensch hat es ihm gesagt; es gilt für alles, was er jetzt davon hat. ◄◄"""
    policy.require(actor, "recall.inform")
    how, said = dr.cleaned(how, note)
    locks.xact(db, locks.PIECE, object_id)
    r = next((r for r in at(db, object_id) if r.block.key == block and here(r, object_id)), None)
    c = next((c for c in r.customers if c.who == customer), None) if r is not None else None
    if r is None or c is None:
        raise NotFound(f"{objects.obj_nr(customer)} hat davon nichts mehr. Bitte neu laden.", field="customer")
    if c.informed:
        raise Conflict("Dieser Kunde ist schon informiert.", code="informed", field="customer")
    b = r.block
    row = RecallNote(mark_id=b.mark_id, article_object_id=b.object_id if b.n else None, version_n=b.n, customer_object_id=c.who,
                     things=[t.object_id for t in c.things], how=how, note=said, created_by=actor.id)
    db.add(row)
    db.flush()
    return row


def undo(db: Session, actor: UserProfile, object_id: int, note_id: int) -> None:
    """**Vertippt** – der Kunde ist wieder nicht informiert; beides bleibt im Verlauf."""
    policy.require(actor, "recall.inform")
    locks.xact(db, locks.PIECE, object_id)
    row = next((c.note for r in at(db, object_id) if here(r, object_id) for c in r.customers
                if c.note is not None and c.note.id == note_id), None)
    if row is None:
        raise NotFound("Das ist schon zurückgenommen. Bitte neu laden.")
    db.add(RecallNote(mark_id=row.mark_id, article_object_id=row.article_object_id, version_n=row.version_n,
                      customer_object_id=row.customer_object_id, things=row.things, undoes_id=row.id, created_by=actor.id))
    db.flush()


# ─── Die Aufgabe ────────────────────────────────────────────────────────────────────────────────────

def _tasks(db: Session) -> list[tasks.Task]:
    """Je Sperre höchstens eine, fürs Büro – und sie eilt: der Kunde arbeitet damit."""
    return [tasks.Task(key=KEY.format(block=r.block.key), object_id=r.block.object_id, part=PART, competence=competences.BUERO,
                       since=r.block.at, name=f"{r.block.name}, {dr.stand(r.done, len(r.customers))}",
                       timing=task_order.deadline(clock.local_day(r.block.at)))
            for r in every(db) if r.open]


tasks.source(lambda db, staff, now: _tasks(db))
