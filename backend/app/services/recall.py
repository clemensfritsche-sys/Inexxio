"""►►► **Rückruf: wer etwas Gesperrtes draussen hat, wird informiert** (Inhaber 31.12.2026, U137; R85). ◄◄◄

Eine **Sperre** ist die eines Stücks (was zusammen gesperrt wurde, ist eine: ``piece_marks.with_id``) oder die einer Fassung («die
bisherige: gesperrt»; eine, die nur aufgebraucht wird, ruft nichts zurück). Betroffen ist, wer etwas davon **hat**: das Stück
selbst, ein Gerät, in dem es steckt (jede Ebene), eine Kiste, in der es liegt, oder Material, das bei ihm vor Ort verbaut wurde.

* Eine Regel (``domain/recall.concerns``): jeder Halter ausserhalb unserer Häuser, egal wie es zu ihm kam – auch wer es lackiert oder
  leiht. Nicht, wer es schon gesperrt und mit Grund von uns bekam. Wer es ist, errät niemand: es ist, wer es jetzt hat.
* Je Sperre eine Aufgabe fürs Büro (``recall:…``), bis jeder informiert ist; kommt etwas dazu, geht sie wieder auf.

Nichts davon ist gespeichert ausser «Kunde informiert» (``recall_notes``, append-only). Gelesen wird von den Sperren her, je Ebene
eine Handvoll Abfragen, nie je Stück; was draussen war und wann, sagt ``going_out``."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field, replace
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
from ..domain.going_out import Stay
from ..models import (Order, OrderFinish, Piece, PieceMark, PieceMove, RecallNote, StepFact, StepUse, UserProfile, Version,
                      VersionConfirmation)
from . import finish, going_out, objects, piece_owner, pieces, record_labels, removals, tasks

KEY = "recall:{block}"
PART = "rueckruf"


# ─── Die Sperren, die gelten ────────────────────────────────────────────────────────────────────────

@dataclass
class Block:
    """Eine Sperre: ihr Datensatz (Stück oder Artikel), seit wann, warum, und was sie sperrt (``pieces.id``)."""

    key: str
    object_id: int
    article: int
    name: Optional[str]
    at: datetime
    reason: str
    mark_id: Optional[int] = None
    n: Optional[int] = None
    roots: set[int] = field(default_factory=set)
    #: Was davon seither gut abgeschlossen ist: ``pieces.id`` → wann (``pieces.standing``).
    good: dict[int, datetime] = field(default_factory=dict)
    #: Jedes Stück dieser Sperre (Objektnummern) – die Liste steht an jedem; an der Fassung steht sie am Artikel.
    places: set[int] = field(default_factory=set)


def _pieces_blocked(db: Session) -> list[Block]:
    """Die Sperren, die gelten (``pieces.standing``), was zusammen gesperrt ist, zusammen."""
    rows = pieces.standing(db)
    by_id = {p.id: p for p in db.query(Piece).filter(Piece.id.in_({r.piece_id for r in rows}))} if rows else {}
    out: dict[int, Block] = {}
    for r in rows:
        p = by_id[r.piece_id]
        b = out.setdefault(r.mark_id, Block(str(r.mark_id), p.object_id, p.article_object_id, p.designation, r.at, r.reason, mark_id=r.mark_id))
        b.roots.add(p.id)
        b.places.add(p.object_id)
        if r.good is not None:
            b.good[p.id] = r.good
    return list(out.values())


def _confirmed(db: Session, things: set[int]) -> dict[int, datetime]:
    return dict(db.query(VersionConfirmation.version_id, VersionConfirmation.created_at).join(
        Version, Version.id == VersionConfirmation.version_id).filter(Version.thing_object_id.in_(things)).all())


def _counting(db: Session, things: set[int]) -> dict[int, list[Version]]:
    """Die Fassungen je Artikel, die gelten oder galten – ohne die, die auf die zweite Person warten."""
    since, of = _confirmed(db, things), defaultdict(list)
    for v in db.query(Version).filter(Version.thing_object_id.in_(things)).order_by(Version.thing_object_id, Version.n):
        if art.counts("", art.Seen(v.id, v.n, dict(v.content), v.id in since)):
            of[v.thing_object_id].append(v)
    return of


def _versions_blocked(db: Session) -> list[Block]:
    """Die Fassungen, die ihre Nachfolgerin sperrte – seit diese gilt (bei Sicherheitsrelevantem: seit der zweiten Person)."""
    things = {nr for nr, in db.query(Version.thing_object_id).filter(
        Version.content["change"]["previous"].astext == "blocked").distinct()}
    if not things:
        return []
    of, since = _counting(db, things), _confirmed(db, things)
    out = {(old.thing_object_id, old.n): Block(objects.version_nr(old.thing_object_id, old.n), old.thing_object_id,
                                               old.thing_object_id, None, since.get(new.id, new.created_at), new.reason, n=old.n)
           for found in of.values() for old, new in zip(found, found[1:])
           if (new.content.get("change") or {}).get("previous") == "blocked"}
    for p in db.query(Piece).filter(tuple_(Piece.article_object_id, Piece.version_n).in_(out)) if out else ():
        b = out[p.article_object_id, p.version_n]
        b.roots.add(p.id)
    return [b for b in out.values() if b.roots]


# ─── Wohin es ging: hinauf ──────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Site:
    """Material, das ein Auftrag ohne Stück bei seinem Kunden verbaute."""

    order_id: int


@dataclass
class _Up:
    every: dict[int, Piece] = field(default_factory=dict)
    #: Worin es verbaut ist (``pieces.id``), oder der Auftrag ohne Stück – und seit wann.
    into: dict[int, set[tuple[Any, datetime]]] = field(default_factory=lambda: defaultdict(set))
    #: In welchem Stück es liegt.
    lies: dict[int, int] = field(default_factory=dict)
    here: set[int] = field(default_factory=set)            # es gibt es noch für sich
    holders: dict[int, int] = field(default_factory=dict)  # wer es hält (Objektnummer)

    def ends(self, i: int, seen: Optional[set[int]] = None, until: Optional[datetime] = None) -> set[Any]:
        """Wo es am Ende ist: es selbst, das äusserste Gerät, der Auftrag vor Ort. ``until``: nur, was bis dahin davon genommen wurde."""
        seen = seen if seen is not None else set()
        if i in seen:
            return set()
        seen.add(i)
        out: set[Any] = set()
        for x, at in self.into[i]:
            if until is not None and at > until:
                continue
            out |= {x} if isinstance(x, Site) else self.ends(x, seen)
        if i in self.here:
            box = self.lies.get(i)
            out |= (self.ends(box, seen) if box is not None and box not in self.here else set()) or {i}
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
        got.holders |= holders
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
            got.into[u.piece_id].add((Site(f.order_id), u.created_at))
            continue
        carriers = {f.piece_id} | {p.id for p in parts[f.piece_id] if p.created_at > u.created_at}
        got.into[u.piece_id] |= {(c, u.created_at) for c in carriers}
        out |= carriers
    return out


# ─── Wer es hat ─────────────────────────────────────────────────────────────────────────────────────

@dataclass
class Thing:
    """Was ein Kunde davon hat: ein Stück (mit Inhalt) oder ein Auftrag vor Ort (ohne)."""

    object_id: int
    order: Optional[int] = None                            # orders.id: womit es zu ihm kam
    piece: Optional[Piece] = None
    person: Optional[int] = None                           # wer es in der Hand hat, wenn der Halter eine Firma ist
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
    start: datetime
    stay: Stay
    order: Optional[int]
    person: Optional[int]


def _outside(db: Session, up: _Up, ends: set[Any]) -> dict[Any, _Out]:
    """►► **Wer etwas davon hat** ◄◄ – je Stück bzw. Auftrag vor Ort: seit wann draussen, bei wem, mit welchem Auftrag."""
    rows = [up.every[i] for i in ends if not isinstance(i, Site)]
    every = {i: up.held(i) for i in (p.id for p in rows)}
    held = {j for js in every.values() for j in js}
    given = {p: found[-1].order_id for p, found in finish.handed(
        db.query(OrderFinish).filter(OrderFinish.piece_id.in_(held)).order_by(OrderFinish.id)).items()} if held else {}
    running, sold = pieces._running(db, held), finish.on_line(db, held)
    order = {i: next((o for j in js for o in (given.get(j), sold[j][1].order_id if j in sold else None,
                                              running[j].order_id if j in running else None) if o), None) for i, js in every.items()}
    keys = {x.order_id for x in ends if isinstance(x, Site)} | {o for o in order.values() if o} | set(given.values())
    orders = {o.id: o for o in db.query(Order).filter(Order.id.in_(keys))} if keys else {}
    hand = {i: up.holders.get(js[-1]) for i, js in every.items()}
    trips = {i: t for i, stays in going_out._stays(db, rows).items() if (t := dr.trip(stays))}
    bought = {j: {orders[given[j]].party_object_id} for j in held if j in given}
    for j, nr in piece_owner.at(db, held).items():
        bought.setdefault(j, set()).add(nr)
    # Wer aus dem Personal eines kaufte, ist sein Halter wie jeder Kunde; wer es nur bei sich hat, ist bei uns.
    trips |= {i: (s.start, s) for i, js in every.items() if i not in trips and any(hand[i] in bought.get(j, ()) for j in js)
              and (s := _since(db, js[-1]))}
    out: dict[Any, _Out] = {i: _Out(start, stay, order[i], hand[i]) for i, (start, stay) in trips.items()}
    firm, out_there = parties(db, {o.party_object_id for o in orders.values() if o.party_object_id})
    for x in ends:
        if isinstance(x, Site) and (nr := orders[x.order_id].party_object_id) in out_there:
            at = orders[x.order_id].created_at
            out[x] = _Out(at, Stay(at, None, firm[nr]), x.order_id, nr)
    return out


def _since(db: Session, piece_id: int) -> Optional[Stay]:
    """Die letzte Bewegung als Zeit bei ihrem Halter, für die wenigen Käufe aus dem Personal."""
    m = db.query(PieceMove).filter(PieceMove.piece_id == piece_id).order_by(PieceMove.id.desc()).first()
    return Stay(m.created_at, None, m.holder_object_id, m.reason) if m is not None else None


def parties(db: Session, nrs: set[int]) -> tuple[dict[int, int], set[int]]:
    """Je Person ihre Firma (sonst sie selbst), und wer davon nicht zu uns gehört."""
    firm = {nr: nr for nr in nrs} | {p: f for p, f in db.query(UserProfile.object_id, UserProfile.company_object_id).filter(
        UserProfile.object_id.in_(nrs)) if f}
    nodes = pieces._nodes(db, nrs)
    return firm, {nr for nr in nrs if dp.outside((nodes[nr].holder,))}


def every(db: Session) -> list[Recall]:
    """►►► **Jede Sperre, von der jemand ausserhalb etwas hat** ◄◄◄ – die älteste zuerst, auch wo schon alle informiert sind."""
    out = _of(db, [*_pieces_blocked(db), *_versions_blocked(db)])
    _named(db, out)
    _notes(db, out)
    return sorted(out, key=lambda r: (r.block.at, r.block.key))


def would(db: Session, article: int) -> Optional[str]:
    """Wen es träfe, wenn die geltende Fassung dieses Artikels jetzt gesperrt würde – der Satz vor dem Freigeben."""
    last = _counting(db, {article}).get(article)
    if not last:
        return None
    ids = {i for i, in db.query(Piece.id).filter(Piece.article_object_id == article, Piece.version_n == last[-1].n)}
    found = _of(db, [Block("", article, article, None, clock.utcnow(), "", n=last[-1].n, roots=ids)])
    return dr.sentence(found[0].count, len(found[0].customers)) if found else None


@dataclass(frozen=True)
class _Past:
    """Welche Sperre ein Stück in einem Augenblick sperrte – vor dem Abteilen gilt die des Ganzen."""

    marks: dict[int, list[PieceMark]]
    whole: dict[int, tuple[int, datetime]]

    def block(self, i: int, at: datetime) -> Optional[int]:
        while i in self.whole and at < self.whole[i][1]:
            i = self.whole[i][0]
        now = before = None
        for m in self.marks.get(i, []):
            if m.created_at >= at:
                break
            if m.kind in dp.GONE:
                now, before = None, now
            elif m.kind == "restored":
                now = before
            elif m.kind != "cleared":
                now = (m.with_id or m.id) if m.kind == "blocked" else None
        return now


def _past(db: Session, ids: set[int]) -> _Past:
    whole: dict[int, tuple[int, datetime]] = {}
    todo = set(ids)
    while todo:
        new = {i: (up, at) for i, up, at in db.query(Piece.id, Piece.parent_id, Piece.created_at).filter(Piece.id.in_(todo)) if up}
        whole |= new
        todo = {up for up, _ in new.values()} - set(whole)
    marks = defaultdict(list)
    for m in db.query(PieceMark).filter(PieceMark.piece_id.in_(ids | {up for up, _ in whole.values()})).order_by(PieceMark.id):
        marks[m.piece_id].append(m)
    return _Past(marks, whole)


def _of(db: Session, blocks: list[Block]) -> list[Recall]:
    if not blocks:
        return []
    up = _up(db, {i for b in blocks for i in b.roots})
    ends = {(b.key, i): up.ends(i, until=b.good.get(i)) for b in blocks for i in b.roots}
    there = _outside(db, up, {x for found in ends.values() for x in found})
    keys = {x.order_id for x in there if isinstance(x, Site)}
    nr_of = dict(db.query(Order.id, Order.object_id).filter(Order.id.in_(keys)).all()) if keys else {}
    past = _past(db, {i for b in blocks if b.n is None for i in b.roots})
    said: set[tuple[int, Any]] = set()
    out: list[Recall] = []
    for b in blocks:                                       # die Stücke zuerst: ist es selbst gesperrt, sagt es seine Fassung nicht nochmals
        hit = {(i, x) for i in b.roots for x in ends[b.key, i] if x in there
               and dr.concerns(there[x].start, there[x].stay, b.at, b.good.get(i) if x in up.held(i) else None,
                               b.n is not None or past.block(i, there[x].start) == b.mark_id)}
        hit -= said if b.n else set()
        said |= hit
        of: dict[int, Customer] = {}
        for x in {x for _, x in hit}:
            o = there[x]
            of.setdefault(o.stay.who, Customer(o.stay.who)).things.append(
                Thing(nr_of[x.order_id], o.order, person=o.person) if isinstance(x, Site)
                else Thing(up.every[x].object_id, o.order, up.every[x], o.person))
        if of:
            out.append(Recall(b, sorted(of.values(), key=lambda c: c.who)))
    return out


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
            for who in {x.customer_object_id, firm[x.customer_object_id]}:       # wer aus dem Personal kaufte, steht selbst da
                of[x.mark_id or (x.article_object_id, x.version_n), who].append(x)
    line = going_out._line(db, [t.piece for r in found for c in r.customers for t in c.things if t.piece is not None])
    for r in found:
        for c in r.customers:
            told = of[r.block.mark_id or (r.block.object_id, r.block.n), c.who]
            c.note = told[-1] if told else None
            for t in c.things:                             # was erst danach abgeteilt wurde, wusste er mit dem Ganzen
                t.informed = any(t.object_id in x.things for x in told) or t.piece is not None and any(
                    p.object_id in x.things and x.created_at < until for x in told for p, until in line[t.piece.id][1:])


def at(db: Session, object_id: int) -> list[Recall]:
    """Die Rückrufe an diesem Datensatz: hier gesperrt (Stück, Artikel), oder das Stück ist selbst betroffen."""
    return [r for r in every(db) if here(r, object_id) or any(t.object_id == object_id for c in r.customers for t in c.things)]


def waits(db: Session, found: Piece, mark_id: int) -> bool:
    """►► **Ist wegen dieser Sperre an diesem Stück noch jemand zu informieren?** ◄◄ Dann beendet, wer sie aufhebt, den Rückruf
    (``piece_release.lift_problem``)."""
    out = _of(db, [replace(b, roots={found.id}) for b in _pieces_blocked(db) if b.mark_id == mark_id and found.id in b.roots])
    _notes(db, out)
    return any(r.open for r in out)


def here(r: Recall, object_id: int) -> bool:
    """Wurde hier gesperrt?"""
    return object_id in (r.block.places if r.block.n is None else {r.block.object_id})


# ─── «Kunde informiert» ─────────────────────────────────────────────────────────────────────────────

def inform(db: Session, actor: UserProfile, object_id: int, block: str, customer: int, seen: Iterable[int], how: Any,
           note: Any = None) -> RecallNote:
    """►► **«Kunde informiert»** – ein Mensch hat es ihm gesagt; es gilt für das, was auf der Liste stand (``seen``) und er noch
    hat; was eben dazukam, bleibt offen. ◄◄"""
    policy.require(actor, "recall.inform")
    how, said = dr.cleaned(how, note)
    locks.xact(db, locks.RECALL)
    r = next((r for r in at(db, object_id) if r.block.key == block and here(r, object_id)), None)
    c = next((c for c in r.customers if c.who == customer), None) if r is not None else None
    if r is None or c is None:
        raise NotFound(f"{objects.obj_nr(customer)} hat davon nichts mehr. Bitte neu laden.", field="customer")
    told = [t for t in c.things if t.object_id in set(seen)]
    if all(t.informed for t in told):
        raise Conflict("Das ist schon festgehalten, oder die Liste ist inzwischen anders. Bitte neu laden.", code="informed", field="things")
    b = r.block
    row = RecallNote(mark_id=b.mark_id, article_object_id=b.object_id if b.n else None, version_n=b.n, customer_object_id=c.who,
                     things=[t.object_id for t in told], how=how, note=said, created_by=actor.id)
    db.add(row)
    db.flush()
    return row


def undo(db: Session, actor: UserProfile, object_id: int, note_id: int) -> None:
    """**Vertippt** – der Kunde ist wieder nicht informiert; beides bleibt im Verlauf."""
    policy.require(actor, "recall.inform")
    locks.xact(db, locks.RECALL)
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
