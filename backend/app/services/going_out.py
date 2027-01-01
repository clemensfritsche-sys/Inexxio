"""►►► **Eine Kontrolle, bevor etwas hinausgeht – EINE Stelle für alle Ausgänge** (Inhaber U131, U89; T5, T10). ◄◄◄

Hinaus ist jeder Halter ausserhalb unserer Gesellschaften; ob er Kunde, Lieferant oder Prüfstelle ist, spielt keine Rolle.

* **Als gut geliefert** (``GOOD``: Schluss «zum Kunden», «Versendet», Material an einem Auftrag ohne Stück, die Website):
  Gesperrtes nie, auch darin; Sicherheitsrelevantes ohne gute Prüfung nur mit Grund.
* **Umlagern** (``HAND``, auch der Eingang direkt ausserhalb): was offen ist, nur mit Grund – gesperrt, nicht gut geprüft,
  offene Arbeit, offenes Geld. Gesperrtes nie zur Partei seines laufenden Auftrags: Das wäre die erste Lieferung. Ist ein Schritt
  «Auswärts» dran, ist der Weg dorthin die Arbeit selbst und fragt nur bei Gesperrtem.
* **Zurück zum Kunden** (``BACK``, gesperrt): ein gesperrtes Teil darin nur mit Grund.

Was er kaufte und schon hatte (``finish.bought``), geht auch gesperrt zu ihm zurück, mit Grund.
Sein eigenes Stück bekommt der Besitzer immer zurück, auch gesperrt. Zum Stück gehört, was darin steckt: verbaut, und was mit
seinem Halter darin liegt, jede Ebene. Der Grund steht am Stück (``shown``) und, wo es am Stück selbst liegt, als Abweichung am
Auftrag; für die Prüfung gilt er, bis wieder daran gearbeitet wird oder es zurückkommt."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Iterable, Optional

from sqlalchemy import text, tuple_
from sqlalchemy.orm import Session

from ..core import clock
from ..domain import finish as dfin
from ..domain import gates, words
from ..domain import going_out as dg
from ..domain import piece as dp
from ..domain.errors import Invalid
from ..models import (CheckAnswer, DocumentRef, Order, OrderDeviation, Piece, PieceMove, PieceRemoval, StepFact, StepUse, UserProfile,
                      Version)
from . import objects, people, piece_owner, pieces, removals

GOOD, HAND, BACK = "good", "hand", "back"
_LIVE_FACT = "NOT EXISTS (SELECT 1 FROM step_facts x WHERE x.undoes_id = step_facts.id)"
_LIVE_ANSWER = "NOT EXISTS (SELECT 1 FROM check_answers x WHERE x.corrects_id = check_answers.id)"


# ─── Lesen: das Stück, was darin ist, was geschah ───────────────────────────────────────────────────

@dataclass
class _Read:
    """Alles für die Kontrolle, je ``pieces.id`` – je Ebene eine Handvoll Abfragen, nie je Stück."""

    every: dict[int, Piece] = field(default_factory=dict)
    #: Verbaut bzw. liegt darin – je mit dem Zeitpunkt.
    built: dict[int, list[tuple[int, datetime]]] = field(default_factory=lambda: defaultdict(list))
    lying: dict[int, list[tuple[int, datetime]]] = field(default_factory=lambda: defaultdict(list))
    #: Woher es abgeteilt ist: (Vorfahr, bis wann seine Geschichte auch die des Teils ist); zuerst es selbst.
    line: dict[int, list[tuple[Piece, Optional[datetime]]]] = field(default_factory=dict)
    work: dict[int, list[dg.Work]] = field(default_factory=dict)
    marks: dict[int, str] = field(default_factory=dict)
    safe: set[int] = field(default_factory=set)
    old: set[int] = field(default_factory=set)               # eine gesperrte Fassung
    good: dict[int, Optional[datetime]] = field(default_factory=dict)
    stays: dict[int, list[dg.Stay]] = field(default_factory=dict)


def _read(db: Session, rows: list[Piece]) -> _Read:
    got = _Read()
    facts: dict[int, list[StepFact]] = {}
    todo = rows
    for _ in range(pieces.DEPTH_MAX):
        todo = list({p.id: p for p in todo if p.id not in got.every}.values())
        if not todo:
            break
        got.every |= {p.id: p for p in todo}
        got.line |= (line := _line(db, todo))
        facts |= (new := _facts(db, line))
        todo = [*_built(db, got, new), *_lying(db, got, todo)]
    every = list(got.every.values())
    got.marks, got.safe, got.old = pieces._latest_marks(db, got.every), _safety(db, every), pieces.version_locked(db, every)
    got.work, papers = _work(db, facts), _certificates(db, got.line)
    got.good = {i: dg.checked(got.work[i], papers.get(i)) for i in got.every}
    got.stays = _stays(db, every) if got.safe else {}
    return got


def _line(db: Session, rows: list[Piece]) -> dict[int, list[tuple[Piece, Optional[datetime]]]]:
    """Jedes Stück mit dem, wovon es abgeteilt ist: was am Ganzen vorher geschah, geschah auch am Teil."""
    by_id, todo = {p.id: p for p in rows}, rows
    for _ in range(pieces.DEPTH_MAX):
        up = {p.parent_id for p in todo if p.parent_id} - set(by_id)
        if not up:
            break
        todo = db.query(Piece).filter(Piece.id.in_(up)).all()
        by_id |= {p.id: p for p in todo}
    out: dict[int, list[tuple[Piece, Optional[datetime]]]] = {}
    for p in rows:
        out[p.id], at = [(p, None)], p
        while at.parent_id in by_id:
            out[p.id].append((by_id[at.parent_id], at.created_at))
            at = by_id[at.parent_id]
    return out


def _of_line(line: dict[int, list[tuple[Piece, Optional[datetime]]]], rows: Iterable[Any], key: str = "piece_id") -> dict[int, list[Any]]:
    """Zeilen je Stück – die eines Vorfahren nur, soweit sie älter sind als das Teil."""
    of = defaultdict(list)
    for r in rows:
        of[getattr(r, key)].append(r)
    return {p: [r for q, until in up for r in of[q.id] if until is None or r.created_at < until] for p, up in line.items()}


def _ids(line: dict[int, list[tuple[Piece, Optional[datetime]]]]) -> set[int]:
    return {q.id for up in line.values() for q, _ in up}


def _facts(db: Session, line: dict[int, Any]) -> dict[int, list[Any]]:
    """Jedes gültige «erledigt» am Stück, in jedem Auftrag, und jeder Ausbau – aus ihm und seiner aus einem Gerät."""
    ids = _ids(line)
    done = _of_line(line, db.query(StepFact).filter(StepFact.piece_id.in_(ids), StepFact.kind == "done", text(_LIVE_FACT))
                    .order_by(StepFact.id))
    out = db.query(PieceRemoval).filter(PieceRemoval.carrier_id.in_(ids) | PieceRemoval.piece_id.in_(ids)).all()
    away, came = _of_line(line, out, "carrier_id"), _of_line(line, out)
    return {p: [*done[p], *away[p], *came[p]] for p in line}


def _work(db: Session, facts: dict[int, list[Any]]) -> dict[int, list[dg.Work]]:
    ids = {f.id for found in facts.values() for f in found if isinstance(f, StepFact)}
    judged: dict[int, bool] = {}
    for a in (db.query(CheckAnswer).filter(CheckAnswer.fact_id.in_(ids), CheckAnswer.good.isnot(None), text(_LIVE_ANSWER)) if ids else []):
        judged[a.fact_id] = judged.get(a.fact_id, True) and bool(a.good)
    from . import steps
    lines = steps.own_lines(db, {f.order_id for found in facts.values() for f in found if isinstance(f, StepFact)})
    return {p: [dg.Work(f.order_id, lines[f.order_id].place(f.step) if f.order_id in lines else f.step, f.created_at, judged.get(f.id)) if isinstance(f, StepFact)
                else dg.Work(f.order_id, 0, f.created_at) for f in found] for p, found in facts.items()}


def _built(db: Session, got: _Read, facts: dict[int, list[Any]]) -> list[Piece]:
    """Was in diese Stücke verbaut ist – ohne Ausgebautes und Betriebsmittel."""
    carrier = defaultdict(set)
    for p, found in facts.items():
        for f in found:
            if isinstance(f, StepFact):
                carrier[f.id].add(p)
    took = db.query(StepUse).filter(StepUse.fact_id.in_(carrier), StepUse.quantity.isnot(None)).all() if carrier else []
    gone = removals.gone(db, [u.id for u in took])
    took = [u for u in took if u.quantity > gone.get(u.id, 0)]
    for u in took:
        for p in carrier[u.fact_id]:
            got.built[p].append((u.piece_id, u.created_at))
    return db.query(Piece).filter(Piece.id.in_({u.piece_id for u in took})).all() if took else []


def _lying(db: Session, got: _Read, rows: list[Piece]) -> list[Piece]:
    """Was mit seinem Halter in diesen Stücken liegt (Kiste, Lagerfach, Maschine) – ohne Verschrottetes und Aufgebrauchtes."""
    into = {p.object_id: p.id for p in rows}
    maybe = {i for i, in db.query(PieceMove.piece_id).filter(PieceMove.holder_object_id.in_(into)).distinct()}
    last = {i: h for i, h in pieces._latest_holders(db, maybe).items() if h in into} if maybe else {}
    if not last:
        return []
    marks, taken = pieces._latest_marks(db, last), pieces.taken(db, last)
    found = [p for p in db.query(Piece).filter(Piece.id.in_(last)) if marks.get(p.id) not in dp.GONE and p.content > taken.get(p.id, 0)]
    since: dict[int, datetime] = {}
    for i, at in db.query(PieceMove.piece_id, PieceMove.created_at).filter(PieceMove.piece_id.in_(last)).order_by(PieceMove.id):
        since[i] = at
    for p in found:
        got.lying[into[last[p.id]]].append((p.id, since[p.id]))
    return found


def _safety(db: Session, rows: list[Piece]) -> set[int]:
    keys = {(p.article_object_id, p.version_n) for p in rows}
    safe = {(v.thing_object_id, v.n) for v in db.query(Version).filter(tuple_(Version.thing_object_id, Version.n).in_(keys))
            if (v.content or {}).get("safety")}
    return {p.id for p in rows if (p.article_object_id, p.version_n) in safe}


def _certificates(db: Session, line: dict[int, list[tuple[Piece, Optional[datetime]]]]) -> dict[int, datetime]:
    """Je Stück, seit wann sein Zeugnis bei ihm liegt – nachgereicht zählt ab dann; ein Teil trägt das des Ganzen."""
    of = defaultdict(list)
    for r in db.query(DocumentRef).filter(DocumentRef.object_id.in_({q.object_id for up in line.values() for q, _ in up}),
                                          DocumentRef.field == pieces.CERTIFICATE_FIELD).order_by(DocumentRef.id):
        of[r.object_id].append(r)
    out = {}
    for i, up in line.items():
        now = next((r for r in reversed(of[up[0][0].object_id]) if r.is_active), None)
        if now is not None:
            out[i] = min(r.created_at for q, _ in up for r in of[q.object_id] if r.document_id == now.document_id)
    return out


def _stays(db: Session, rows: list[Piece]) -> dict[int, list[dg.Stay]]:
    """►► **Wann ein Stück ausserhalb war und bei wem** ◄◄ – auch in einer Kiste, die hinausging, und als Teil des Ganzen, von dem es
    abgeteilt ist."""
    parent: dict[int, int] = {}
    moves: dict[int, list[PieceMove]] = {}
    todo, nr = {p.id for p in rows}, {p.object_id: p.id for p in rows}
    for _ in range(pieces.DEPTH_MAX):
        todo -= set(moves)
        if not todo:
            break
        moves |= {i: [] for i in todo}
        for m in db.query(PieceMove).filter(PieceMove.piece_id.in_(todo)).order_by(PieceMove.id):
            moves[m.piece_id].append(m)
        parent |= {i: up for i, up in db.query(Piece.id, Piece.parent_id).filter(Piece.id.in_(todo)) if up}
        held = {m.holder_object_id for i in todo for m in moves[i]} - set(nr)
        nr |= dict(db.query(Piece.object_id, Piece.id).filter(Piece.object_id.in_(held)).all()) if held else {}
        todo = {nr[h] for h in held if h in nr} | {parent[i] for i in todo if i in parent}
    who = {m.holder_object_id for found in moves.values() for m in found} - set(nr)
    nodes = pieces._nodes(db, who)
    firm = dict(db.query(UserProfile.object_id, UserProfile.company_object_id).filter(UserProfile.object_id.in_(who)).all()) if who else {}
    out: dict[int, list[dg.Stay]] = {}

    def stays(i: int) -> list[dg.Stay]:
        if i in out:
            return out[i]
        out[i], found = [], []
        rows_ = moves.get(i, [])
        if i in parent and rows_:                          # bis zum Abteilen seine Geschichte
            cut = rows_[0].created_at
            found += [dg.Stay(s.start, min(s.end or cut, cut), s.who, s.reason) for s in stays(parent[i]) if s.start < cut]
        for m, end in zip(rows_, [*(m.created_at for m in rows_[1:]), None]):
            h = m.holder_object_id
            if h in nr:
                cut = [dg.Stay(max(s.start, m.created_at), min((e for e in (s.end, end) if e), default=None), s.who,
                               s.reason if s.start >= m.created_at else m.reason) for s in stays(nr[h])]
                found += [s for s in cut if s.end is None or s.start < s.end]
            elif dp.outside((nodes[h].holder,)):
                found.append(dg.Stay(m.created_at, end, firm.get(h) or h, m.reason))
        for s in found:                                    # beim selben von Person zu Firma: es war nie zurück
            if out[i] and out[i][-1].who == s.who and out[i][-1].end == s.start:
                s = replace(out[i].pop(), end=s.end)
            out[i].append(s)
        return out[i]
    return {p.id: stays(p.id) for p in rows}


# ─── Die Kontrolle ──────────────────────────────────────────────────────────────────────────────────

def house(db: Session, nr: Optional[int]) -> frozenset[int]:
    """Die Person oder Firma, mit ihrer Firma und allen, die dazu gehören."""
    if nr is None:
        return frozenset()
    firm = db.query(UserProfile.company_object_id).filter(UserProfile.object_id == nr).scalar() or nr
    return frozenset({nr, firm} | {i for i, in db.query(UserProfile.object_id).filter(UserProfile.company_object_id == firm)})


def look(db: Session, rows: Iterable[Piece], to: Optional[int], way: str = GOOD, order: Optional[Order] = None) -> dict[int, dg.Look]:
    """►►► **Was dagegen spricht, dass diese Stücke zu ``to`` hinausgehen** ◄◄◄ (je ``pieces.id``, ``way``: wie). ``order``: ein
    dort schon gegebener Grund gilt weiter. Als gut geliefert fragt das Stück selbst T5 und T10 am Schluss."""
    rows = list(rows)
    if not rows:
        return {}
    got, there = _read(db, rows), house(db, to)
    every = list(got.every.values())
    ours, theirs = pieces.ours(db, every), piece_owner.at(db, got.every)
    own = {p.id for p in every if (theirs.get(p.id) if ours[p.id] else p.party_object_id if p.origin == "customer" else None) in there}
    given = _given(db, got, rows, order)
    from . import finish
    his = finish.bought(db, [p.id for p in rows if p.id in got.old or got.marks.get(p.id) == "blocked"], to)
    buyers, opens, away = _in_orders(db, got, there) if way == HAND else (set(), {}, set())
    return {p.id: _one(db, got, p, way, there, own, his, buyers, opens, given.get(p.id), p.id in away) for p in rows}


def _one(db: Session, got: _Read, root: Piece, way: str, there: frozenset[int], own: set[int], his: set[int], buyers: set[int],
         opens: dict[int, str], given: Optional[datetime], away: bool) -> dg.Look:
    never: list[tuple[str, str]] = []
    unsafe: list[str] = []
    missing: list[str] = []
    times: list[datetime] = [w.at for w in got.work[root.id]]
    works: list[str] = []
    seen: set[int] = set()

    def walk(p: Piece, covered: bool, stays: list[dg.Stay], sold: bool) -> None:
        if p.id in seen:
            return
        seen.add(p.id)
        sold = sold or p.id in buyers
        mine = p is root and p.id in his                   # sein gekauftes Stück: nie «nie»
        if (p is not root or way == HAND or mine) and not (p.id in own and way != GOOD):
            for gate, stop, note in _blocked(db, got, root, p):
                if not mine and (way == GOOD or way == HAND and sold and root.id not in own | his):
                    never.append((gate, stop))
                else:
                    unsafe.append(note)
        if p.id in opens and not away:
            works.append(opens[p.id])
        since = got.good[p.id]
        out = since is not None and dg.been_out(stays, since, there)
        fine = covered or since is not None and not out or p.id in own and not got.work[p.id]
        if p.id in got.safe and not fine:
            missing.append(dg.unchecked_text(got.work[p.id], out, None if p is root else objects.obj_nr(p.object_id)))
        for q, at in got.built[p.id]:                      # die gute Prüfung des Ganzen gilt für das Verbaute
            before = [s for s in got.stays.get(q, []) if s.end is not None and s.end <= at]
            walk(got.every[q], since is not None and not out, before + [s for s in stays if s.end is None or s.end > at], sold)
        for q, at in got.lying[p.id]:
            times.append(at)
            walk(got.every[q], False, got.stays.get(q, []), sold)

    walk(root, False, got.stays.get(root.id, []), False)
    if way != BACK and not away and missing and not (given is not None and all(at < given for at in times)
                                        and not dg.been_out(got.stays.get(root.id, []), given, there)):
        unsafe.append(missing[0])
    said = [*works, *unsafe]
    gate, stop = never[0] if never else ("T5", None)
    return dg.Look(never=stop, gate=gate, ask=" ".join(said) or None, unsafe=" ".join(unsafe) or None)


def _blocked(db: Session, got: _Read, root: Piece, p: Piece) -> list[tuple[str, str, str]]:
    """Gesperrt, oder nach einer gesperrten Fassung – je (Tor, der Satz der Abweisung, der Satz vor dem Grund)."""
    nr, whole = objects.obj_nr(p.object_id), objects.obj_nr(root.object_id)
    inside = None if p is root else nr
    out = []
    if got.marks.get(p.id) == "blocked" and (stop := gates.check("T5", whole, p is root, inside)):
        out.append(("T5", stop, f"Darin ist das gesperrte Stück {nr}." if inside else f"Das Stück {nr} ist gesperrt."))
    if p.id in got.old:
        from . import finish
        if stop := gates.check("T10", *finish.version_args(db, p)):
            of = f"das Stück {nr} der gesperrten Fassung {objects.version_nr(p.article_object_id, p.version_n)}"
            out.append(("T10", f"Im Stück {whole} ist {of} – es geht nicht hinaus. Zuerst ausbauen.", f"Darin ist {of}.") if inside
                       else ("T10", stop, f"Es ist {of}."))
    return out


def _in_orders(db: Session, got: _Read, there: frozenset[int]) -> tuple[set[int], dict[int, str], set[int]]:
    """►► **Wessen Auftraggeber es bekommt, was in den laufenden Aufträgen offen ist, und was auswärts muss** ◄◄ – offen: das Schloss
    und der erste offene Schritt (auch eine Prüfung, die auf die zweite Person wartet)."""
    from . import finish, steps
    running = pieces._running(db, got.every)
    orders = {o.id: o for o in db.query(Order).filter(Order.id.in_({r.order_id for r in running.values()}))} if running else {}
    state = {i: (steps.load(db, o), finish.lock_of(db, o)) for i, o in orders.items()}
    buyers, opens, away = set(), {}, set()
    for i, r in running.items():
        if orders[r.order_id].party_object_id in there:
            buyers.add(i)
        loaded, lock = state[r.order_id]
        if i not in buyers and dfin.goes_away(loaded.steps, loaded.prog, i):
            away.add(i)
        said = " ".join(x for x in (lock, dfin.open_step(loaded.steps, loaded.prog, i)) if x)
        if said:
            opens[i] = said
    return buyers, opens, away


def by_hand(db: Session, found: Piece, holder: int) -> tuple[Optional[Order], dg.Look]:
    """►► **Umlagern**: der laufende Auftrag und was dagegen spricht. ◄◄ Frei ist, was bei uns bleibt oder schon dort ist."""
    seen = pieces.seen(db, found)
    order = db.get(Order, seen.order.order_id) if seen.order is not None else None
    end, now = pieces._chain(pieces._nodes(db, {holder}), holder), seen.facts.chain
    if not dp.outside(end) or dp.outside(now) and now[-1].object_id in house(db, end[-1].object_id):
        return order, dg.Look()
    return order, look(db, [found], end[-1].object_id, HAND, order)[found.id]


def received(db: Session, rows: list[Piece], holder: int, risk: Any) -> Optional[str]:
    """►► **Ein Eingang, der gleich ausserhalb liegt** ◄◄ (vom Lieferanten direkt zum Kunden) – dieselbe Kontrolle; der Grund, so
    wie er an die Bewegung kommt."""
    end = pieces._chain(pieces._nodes(db, {holder}), holder)
    if not dp.outside(end):
        return None
    why, asked = reason_of(risk), None
    for got in look(db, rows, end[-1].object_id, HAND).values():
        dg.assert_out(got, why, "risk")
        asked = asked or got.ask
    return written(why, asked)


def built_in(db: Session, actor: UserProfile, order: Order, unit: Optional[Piece], taken: list[StepUse], risk: Any) -> None:
    """►► **Material, das ein Schritt nimmt** ◄◄ – mit Gesperrtem darin nie. Hat der Auftrag kein Stück und ist er für jemanden
    ausserhalb, ist es damit beim Kunden: Sicherheitsrelevantes ohne gute Prüfung nur mit Grund."""
    ids = {u.piece_id for u in taken if u.quantity is not None}
    if not ids:
        return
    rows, why = db.query(Piece).filter(Piece.id.in_(ids)).order_by(Piece.id).all(), reason_of(risk)
    out = unit is None and pieces.outside(db, order.party_object_id)
    looks = look(db, rows, order.party_object_id, order=order)
    for p in rows:
        got = looks[p.id]
        dg.assert_out(got if out else dg.Look(got.never, got.gate), why, "risk")
        if out and got.ask and why:
            note(db, actor, order, p, why, got.ask)


# ─── Der Grund ──────────────────────────────────────────────────────────────────────────────────────

def reason_of(raw: Any, at: str = "risk") -> Optional[str]:
    why = str(raw or "").strip()
    if len(why) > dg.REASON_MAX:
        raise Invalid(f"Der Grund hat höchstens {dg.REASON_MAX} Zeichen.", field=at)
    return why or None


def written(why: Optional[str], asked: Optional[str]) -> Optional[str]:
    """Der Grund, wie er steht: warum, und was dagegen sprach. ``None``: es sprach nichts dagegen."""
    return f"{dg.MARK}{why.rstrip('.')}. Dagegen sprach: {asked}" if why and asked else None


def note(db: Session, actor: UserProfile, order: Order, found: Piece, why: str, asked: str) -> None:
    """Der Grund als Abweichung am Auftrag, mit Namen und Stück."""
    db.add(OrderDeviation(order_id=order.id, kind="other", piece_id=found.id, reason=written(why, asked), created_by=actor.id))
    db.flush()


def _given(db: Session, got: _Read, rows: list[Piece], order: Optional[Order]) -> dict[int, datetime]:
    """Je Stück, wann in diesem Auftrag zuletzt ein Grund gegeben wurde – auch am Ganzen, bevor es abgeteilt wurde."""
    if order is None:
        return {}
    line = {p.id: got.line[p.id] for p in rows}
    found = _of_line(line, db.query(OrderDeviation).filter(
        OrderDeviation.order_id == order.id, OrderDeviation.piece_id.in_(_ids(line)),
        OrderDeviation.reason.startswith(dg.MARK, autoescape=True)))
    return {p: max(d.created_at for d in devs) for p, devs in found.items() if devs}


def shown(db: Session, found: Piece) -> Optional[str]:
    """►► **«Hinaus mit Grund»** am Stück ◄◄ – der jüngste mit Name und Tag, vom Schluss oder vom Umlagern. Bleibt stehen, auch
    wenn das Stück zurückkommt."""
    line = _line(db, [found])
    rows = [r for model in (OrderDeviation, PieceMove) for r in _of_line(line, db.query(model).filter(
        model.piece_id.in_(_ids(line)), model.reason.startswith(dg.MARK, autoescape=True)))[found.id]]
    last = max(rows, key=lambda r: r.created_at, default=None)
    if last is None:
        return None
    who = db.get(UserProfile, last.created_by) if last.created_by else None
    return words.joined([last.reason.removeprefix(dg.MARK), people.name(who), clock.day(clock.local_day(last.created_at))])
