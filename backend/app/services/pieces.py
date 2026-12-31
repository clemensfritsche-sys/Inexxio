"""►►► **Das Stück – EINE Stelle** (Neubau E9, ``domain/piece``; Zielbild R2, R6–R8, R12–R15, R17, R18, R25, R27; T12). ◄◄◄

* **Entstehen** (``receive``): heute am Artikel – Eingang vom Lieferanten (Los und Zeugnis nach Rückverfolgung, die
  Belegzeile für den Einstand, sonst «ohne Preis»), vom Kunden, gefunden (mit Grund, etwa «Anfangsbestand»). Dieselbe
  Stelle ruft später der Start einer Vorlage (E10, Inhaber 21.12.2026: «am Artikel jetzt, über den Auftrag später»).
* **Ort** (``move``): ein Halter – Stück (Lagerfach), Person, Firma; ohne Zyklus, unter ``locks.PIECE``.
* **Sperre** (``block`` · ``unblock``) und **Verschrotten** (``scrap``: danach geschieht nichts mehr – auch der Trigger der
  Migration 298; ein Vertipper wird mit ``restore`` zurückgenommen); ab CHF 500 oder ohne Preis zu zweit (T12) – mit derselben zweiten Person wie für Zahlungsdateien
  (``pay_journal.checker_of``) und einem Papier, das sie unterschreibt (``scrap_paper``).
* **Im Auftrag** (``grip`` · ``let_go``, von Hand ``let_go_by_hand``): höchstens ein laufender (R8); ein gesperrtes greifen verlangt einen Grund
  und hebt die Sperre auf (R17).
* **Lesen** – eine Lesestelle (``facts_of``): die Ketten der Halter in wenigen Abfragen für alle Stücke (nie je Stück),
  daraus Zustand und «frei bei uns» (``domain/piece``).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Iterable, Optional

from sqlalchemy import BigInteger, bindparam, text, tuple_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core import clock, locks, reading
from ..core.config import get_settings
from ..domain import competences as comp
from ..domain import piece as dp
from ..domain import uses as du
from ..domain import gates, policy
from ..domain.errors import Conflict, Invalid, NotFound
from ..domain.number import decimal as decimal_of
from ..models import (Article, CompanySettings, Document, DocumentRef, Order, OrderFinish, OrderPiece, Piece, PieceMark, PieceMove,
                      PieceRemoval, StepUse, UserProfile, Version, Voucher, VoucherLine)
from . import articles, documents, lookup, objects, piece_owner, record_labels, sites, versions

CERTIFICATE_FIELD = "piece.certificate"
SCRAP_FIELD = "piece.scrap"
SCRAP_ART = "Auftrag zum Verschrotten"
COUNT_MAX = 500
LOT_MAX = 100
#: Wie tief eine Kette höchstens geht (Lagerfach im Gestell in der Halle …) – darüber stimmt etwas nicht.
DEPTH_MAX = 20
#: «Jetzt» für die Abfragen, die auch einen früheren Augenblick kennen.
FOREVER = datetime.max.replace(tzinfo=timezone.utc)


# ─── Lesen: EINE Stelle ─────────────────────────────────────────────────────────────────────────────

def get(db: Session, object_id: int) -> Piece:
    found = db.query(Piece).filter(Piece.object_id == object_id).one_or_none()
    if found is None:
        raise NotFound(f"Ein Stück «{objects.obj_nr(object_id)}» gibt es nicht.", field="piece")
    return found


def _latest_holders(db: Session, piece_ids: Iterable[int]) -> dict[int, int]:
    """Je Stück (``pieces.id``) der Halter jetzt – die jüngste Zeile in ``piece_moves``, eine Abfrage."""
    ids = list(set(piece_ids))
    if not ids:
        return {}
    rows = db.execute(text("SELECT DISTINCT ON (piece_id) piece_id, holder_object_id FROM piece_moves "
                           "WHERE piece_id = ANY(:ids) ORDER BY piece_id, id DESC"), {"ids": ids}).all()
    return {p: h for p, h in rows}


#: ►► **Die Marken, die gelten** – ohne ein Verschrotten (oder «gab es nie»), das zurückgenommen ist; so gilt danach wieder,
#: was davor war, etwa eine Sperre – und ohne eine, deren Rückruf ein Fehlalarm war. ◄◄ Jede Abfrage über Marken liest hier, auch die auf einen früheren Tag: ein Vertipper war nie.
MARKED = ("(SELECT * FROM piece_marks x WHERE x.kind NOT IN ('restored', 'cleared') AND NOT (x.kind IN ('scrapped', 'void') AND EXISTS ("
          "SELECT 1 FROM piece_marks r WHERE r.piece_id = x.piece_id AND r.kind = 'restored' AND r.id > x.id)) "
          "AND NOT (x.kind = 'blocked' AND EXISTS (SELECT 1 FROM piece_marks r WHERE r.piece_id = x.piece_id AND r.kind = 'cleared' "
          "AND r.with_id = coalesce(x.with_id, x.id) AND r.id > x.id)))")


def _latest_marks(db: Session, piece_ids: Iterable[int], at: Optional[datetime] = None) -> dict[int, str]:
    """Je Stück die Marke, die gilt – mit ``at`` die, die in jenem Augenblick galt."""
    ids = list(set(piece_ids))
    if not ids:
        return {}
    rows = db.execute(text(f"SELECT DISTINCT ON (piece_id) piece_id, kind FROM {MARKED} m "
                           "WHERE piece_id = ANY(:ids) AND created_at < :at ORDER BY piece_id, id DESC"),
                      {"ids": ids, "at": at or FOREVER}).all()
    return {p: k for p, k in rows}


@dataclass(frozen=True)
class Standing:
    """Eine Sperre an einem Stück, die kein Mensch aufhob: welche (``mark_id``: ihre erste Marke, was zusammen gesperrt ist, teilt sie),
    seit wann, warum. ``good``: seit wann das Stück danach gut abgeschlossen ist – was vorher daraus kam, bleibt gesperrt."""

    piece_id: int
    mark_id: int
    at: datetime
    reason: str
    created_by: Optional[int]
    good: Optional[datetime]


#: Je Stück und Sperre (``block``) die erste und letzte Marke; ein Aufheben beendet genau eine: ``cleared`` nennt sie, «Sperre
#: aufheben» meint die, die es eben sperrte.
_STANDING = text("""
    SELECT b.piece_id, f.id, f.created_at, f.reason, f.created_by, (
        SELECT min(g.created_at) FROM order_finishes g WHERE g.piece_id = b.piece_id AND g.outcome = 'good' AND g.created_at > b.at
        AND NOT EXISTS (SELECT 1 FROM order_finishes u WHERE u.undoes_id = g.id))
    FROM (SELECT piece_id, coalesce(with_id, id) AS block, min(created_at) AS at, max(id) AS last FROM piece_marks
          WHERE kind = 'blocked' AND (:id IS NULL OR piece_id = :id) GROUP BY 1, 2) b JOIN piece_marks f ON f.id = b.block
    WHERE NOT EXISTS (SELECT 1 FROM piece_marks r WHERE r.piece_id = b.piece_id AND r.id > b.last AND (
        r.kind = 'cleared' AND r.with_id = b.block OR r.kind = 'released' AND r.with_id IS NULL AND NOT EXISTS (
            SELECT 1 FROM piece_marks n WHERE n.piece_id = b.piece_id AND n.kind = 'blocked' AND n.id > b.last AND n.id < r.id)))
    ORDER BY f.id, b.piece_id""").bindparams(bindparam("id", type_=BigInteger))


def standing(db: Session, piece_id: Optional[int] = None) -> list[Standing]:
    """►►► **Welche Sperren gelten** ◄◄◄ – jede für sich, die älteste zuerst; für den Rückruf und für alles, was verbaut, ausgebaut oder
    abgeteilt ist (R85). Eine endet nur, wenn ein Mensch SIE aufhebt («Sperre aufheben», «Rückruf aufheben»): Greifen löst sie zur
    Arbeit, Verschrotten, Verbrauchen und Umlagern ändern nichts an ihr. Ob das Stück heute gesperrt IST, sagt ``mark_of``."""
    return [Standing(*r) for r in db.execute(_STANDING, {"id": piece_id})]


def _hold(db: Session, found: Piece, blocks: list[Standing]) -> None:
    """Das Stück ist (wieder) gesperrt, mit Grund und Namen dessen, der sperrte – ausser es ist weg."""
    if _latest_marks(db, [found.id]).get(found.id) in dp.GONE:
        return
    for b in blocks:
        db.add(PieceMark(piece_id=found.id, kind="blocked", reason=b.reason, with_id=b.mark_id, created_by=b.created_by))
        db.flush()


def _again(db: Session, found: Piece) -> None:
    """►► **Zur Arbeit gelöst, nicht gut abgeschlossen, und in keinem Auftrag mehr: es ist wieder gesperrt** ◄◄ (losgelassen, oder eine
    zweite Sperre ist aufgehoben)."""
    if found.id not in _running(db, [found.id]) and _latest_marks(db, [found.id]).get(found.id) != "blocked":
        _hold(db, found, [b for b in standing(db, found.id) if b.good is None])


def mark_of(db: Session, found: Piece) -> Optional[PieceMark]:
    """Die Marke, die gilt, mit Grund und Namen."""
    row = db.execute(text(f"SELECT id FROM {MARKED} m WHERE piece_id = :id ORDER BY id DESC LIMIT 1"), {"id": found.id}).scalar()
    return db.get(PieceMark, row) if row is not None else None


def mark_reason(db: Session, found: Piece) -> Optional[str]:
    """Warum das Stück gesperrt ist – der Grund der Marke, solange sie «gesperrt» heisst."""
    last = mark_of(db, found)
    return last.reason if last is not None and last.kind == "blocked" else None


def _running(db: Session, piece_ids: Iterable[int]) -> dict[int, OrderPiece]:
    ids = list(set(piece_ids))
    if not ids:
        return {}
    return {op.piece_id: op for op in db.query(OrderPiece).filter(
        OrderPiece.piece_id.in_(ids), OrderPiece.released_at.is_(None))}


def _assets(db: Session, pieces: Iterable[Piece]) -> dict[int, bool]:
    """Je Stück: ist sein Artikel (in seiner Fassung, R25) ein Betriebsmittel? Eine Abfrage."""
    keys = {(p.article_object_id, p.version_n) for p in pieces}
    if not keys:
        return {}
    things = {a for a, _ in keys}
    rows = db.query(Version.thing_object_id, Version.n, Version.content).filter(
        Version.thing_object_id.in_(things)).all()
    asset = {(t, n): bool((c or {}).get("asset")) for t, n, c in rows}
    return {p.id: asset.get((p.article_object_id, p.version_n), False) for p in pieces}


def left_whole(db: Session, rows: Iterable[Piece]) -> dict[int, Decimal]:
    """►► **Wie viel ein Stück als Ganzes noch zählt** (``pieces.id``) – sein Inhalt ohne das, was abgeteilt wurde; was in Schritten
    verbraucht ist, zählt weiter mit. ◄◄ So wird geliefert, verrechnet und nachgerechnet: die 97 von 100."""
    found = {p.id: Decimal(p.content) for p in rows}
    if found:
        for pid, q in db.execute(text("SELECT parent_id, sum(content) FROM pieces WHERE parent_id = ANY(:ids) GROUP BY 1"),
                                 {"ids": list(found)}):
            found[pid] -= q
    return found


def taken(db: Session, piece_ids: Iterable[int], at: Optional[datetime] = None) -> dict[int, Decimal]:
    """►► **Was aus einem Stück entnommen ist** (E12, R11) – Σ der Entnahmen an «erledigt», die gelten (nicht
    zurückgenommen); eine Abfrage für alle. ◄◄ Mit ``at``: so wie es in jenem Augenblick stand (Inventar)."""
    ids = list(set(piece_ids))
    if not ids:
        return {}
    rows = db.execute(text(
        "SELECT piece_id, sum(q) FROM ("
        "SELECT u.piece_id, u.quantity AS q FROM step_uses u WHERE u.piece_id = ANY(:ids) AND u.quantity IS NOT NULL "
        "AND u.created_at < :at AND NOT EXISTS (SELECT 1 FROM step_facts f WHERE f.undoes_id = u.fact_id AND f.created_at < :at) "
        # E13: was abgeteilt wurde (Verkauf ab Lager), ist ebenso weg.
        "UNION ALL SELECT c.parent_id, c.content FROM pieces c WHERE c.parent_id = ANY(:ids) AND c.created_at < :at "
        # E14: ein ganz verbautes Stück, das wieder ausgebaut ist, ist mit seiner Nummer zurück.
        "UNION ALL SELECT r.piece_id, -r.quantity FROM piece_removals r WHERE r.piece_id = ANY(:ids) AND r.returned AND r.created_at < :at"
        ") t GROUP BY piece_id"),
        {"ids": ids, "at": at or FOREVER}).all()
    return {p: Decimal(q) for p, q in rows}


def _removed(db: Session, ids: list[int]) -> dict[int, tuple[Any, str]]:
    """Je ausgebautes Stück (E14), wem es seither gehört – dem, dem das Gerät gehört: (wann, ``us`` · ``party``)."""
    rows = db.execute(text("SELECT DISTINCT ON (piece_id) piece_id, created_at, ours FROM piece_removals "
                           "WHERE piece_id = ANY(:ids) ORDER BY piece_id, id DESC"), {"ids": ids}).all()
    return {p: (at, "us" if ours else "party") for p, at, ours in rows}


def sold(db: Session, piece_ids: Iterable[int]) -> dict[int, str]:
    """►► **R15 aus den Tatsachen** (E13, E14): je Stück das jüngere von beiden – die Eigentumswahl des jüngsten nicht
    stornierten Belegs, auf dessen Position es steht (zurückgenommen zählt er nicht mehr), oder sein Ausbau (es folgt dem
    Gerät) – ``party`` · ``us``. ◄◄"""
    ids = list(set(piece_ids))
    if not ids:
        return {}
    rows = db.execute(text(
        "SELECT DISTINCT ON (p.piece_id) p.piece_id, v.ownership, p.created_at FROM voucher_line_pieces p "
        "JOIN voucher_lines l ON l.id = p.line_id AND l.is_active JOIN vouchers v ON v.id = l.voucher_id "
        "WHERE p.piece_id = ANY(:ids) AND p.is_active AND v.ownership IS NOT NULL "
        "AND NOT EXISTS (SELECT 1 FROM cancellations c WHERE c.voucher_id = v.id) "
        "AND NOT EXISTS (SELECT 1 FROM order_finishes r WHERE r.order_id = v.order_id AND r.piece_id = p.piece_id "
        "AND r.outcome = 'returned') "
        "ORDER BY p.piece_id, p.id DESC"), {"ids": ids}).all()
    gone = _removed(db, ids)
    out = {p: owner for p, (_, owner) in gone.items()}
    for p, owner, at in rows:
        if p not in gone or at >= gone[p][0]:
            out[p] = owner
    return out


def ours(db: Session, pieces: Iterable[Piece], *, sale: bool = False) -> dict[int, bool]:
    """►► **Gehört es uns – ohne den Verkauf** (Herkunft, nach einem Ausbau das Gerät): darüber laufen Schluss,
    Verrechnung und Garantie. Mit ``sale`` zählt auch der Beleg (R15). ◄◄"""
    rows = list(pieces)
    ids = [p.id for p in rows]
    owner = sold(db, ids) if sale else {p: o for p, (_, o) in (_removed(db, ids) if ids else {}).items()}
    return {p.id: dp.owned_by_us(p.origin, owner.get(p.id)) for p in rows}


@dataclass
class _Node:
    holder: dp.Holder
    parent: Optional[int]       # der Halter dieses Halters (nur bei einem Stück)


def _nodes(db: Session, start: set[int]) -> dict[int, _Node]:
    """►► **Die Halter und ihre Halter** – Ebene für Ebene, je Ebene eine Handvoll Abfragen (nie je Stück). ◄◄"""
    out: dict[int, _Node] = {}
    todo = set(start)
    for _ in range(DEPTH_MAX):
        todo -= set(out)
        if not todo:
            break
        kinds = objects.types_of(db, todo)
        own = {c.object_id for c in db.query(CompanySettings).filter(
            CompanySettings.object_id.in_([i for i in todo if kinds.get(i) == "organization"]),
            CompanySettings.is_own.is_(True))}
        staff = {u.object_id for u in db.query(UserProfile).filter(
            UserProfile.object_id.in_([i for i in todo if kinds.get(i) == "user"]),
            UserProfile.role.in_(policy.STAFF_ROLES))}
        held = db.query(Piece).filter(Piece.object_id.in_([i for i in todo if kinds.get(i) == "piece"])).all()
        assets = _assets(db, held)
        parents = _latest_holders(db, [p.id for p in held])
        by_oid = {p.object_id: p for p in held}
        nxt: set[int] = set()
        for oid in todo:
            kind = kinds.get(oid, "")
            p = by_oid.get(oid)
            parent = parents.get(p.id) if p is not None else None
            out[oid] = _Node(dp.Holder(oid, kind, own=oid in own, place=bool(p and assets.get(p.id)),
                                       staff=oid in staff), parent)
            if parent is not None:
                nxt.add(parent)
        todo = nxt
    return out


def _chain(nodes: dict[int, _Node], first: Optional[int]) -> tuple[dp.Holder, ...]:
    out: list[dp.Holder] = []
    at = first
    while at is not None and at in nodes and len(out) < DEPTH_MAX:
        node = nodes[at]
        if any(h.object_id == at for h in out):
            break
        out.append(node.holder)
        at = node.parent
    return tuple(out)


@dataclass(frozen=True)
class Seen:
    """Ein Stück, wie es jetzt dasteht – gelesen an EINER Stelle."""

    piece: Piece
    facts: dp.Facts
    holder: Optional[int]
    order: Optional[OrderPiece]
    #: Der Rest (E12, R11): Inhalt − Σ entnommen.
    rest: Decimal = Decimal(0)

    @property
    def state(self) -> str:
        return dp.state(self.facts)

    @property
    def free(self) -> bool:
        return dp.free_at_us(self.facts)


def facts_of(db: Session, pieces: list[Piece]) -> dict[int, Seen]:
    """►►► **Die EINE Lesestelle**: je Stück (``pieces.id``) Halter, Kette, Marke, Auftrag – für alle zusammen. ◄◄◄"""
    ids = [p.id for p in pieces]
    holders = _latest_holders(db, ids)
    marks = _latest_marks(db, ids)
    running = _running(db, ids)
    assets = _assets(db, pieces)
    gone = taken(db, ids)
    owner = sold(db, ids)
    nodes = _nodes(db, set(holders.values()))
    from . import loops
    let = loops.rented(db, [p for p in pieces if assets.get(p.id) and dp.where(_chain(nodes, holders.get(p.id))) == "customer"])
    out: dict[int, Seen] = {}
    for p in pieces:
        rest = du.rest(p.content, [gone.get(p.id, Decimal(0))])
        asset = assets.get(p.id, False)
        out[p.id] = Seen(p, dp.Facts(origin=p.origin, asset=asset, mark=marks.get(p.id), in_order=p.id in running,
                                     chain=_chain(nodes, holders.get(p.id)), used=not asset and rest <= 0,
                                     sold=owner.get(p.id), rented=p.id in let),
                         holders.get(p.id), running.get(p.id), rest)
    return out


def seen(db: Session, found: Piece) -> Seen:
    return facts_of(db, [found])[found.id]


#: Wozu ein Stück gesucht wird: im Auftrag greifen · als Ort zum Umlagern (Frage 2 b).
PURPOSES = {"grip": "greifen", "place": "Ort zum Umlagern"}

#: Höchstens so viele Stücke liest die Suche, bevor sie ordnet – und gibt so viele zurück.
SEARCH_READ, SEARCH_LIMIT = 200, 16


def search(db: Session, q: str, purpose: str) -> list[Seen]:
    """►►► **Ein Stück suchen, zu einem Zweck** (Frage 2 b, c; B16). ◄◄◄ Dieselbe Treffer-Regel wie jede Referenz
    (``record_labels.pieces_query``); je Treffer der Zustand. Verschrottete fallen weg – man greift sie nicht und
    legt nichts hinein. Geordnet: die getippte Nummer genau zuerst, dann beim Greifen die freien bei uns, beim
    Umlagern die Betriebsmittel (Lagerplätze); sonst das jüngste zuerst."""
    if purpose not in PURPOSES:
        raise Invalid(f"«{purpose}» ist kein Zweck. Möglich: {', '.join(PURPOSES)}.", field="for")
    q = (q or "").strip()
    if not q:
        return []
    rows = record_labels.pieces_query(db, q).order_by(Piece.id.desc()).limit(SEARCH_READ).all()
    hits = [s for s in facts_of(db, rows).values() if s.facts.mark not in dp.GONE]
    nr = lookup.plain(q)
    first = (lambda s: s.free) if purpose == "grip" else (lambda s: s.facts.asset)
    hits.sort(key=lambda s: (str(s.piece.object_id) != nr, not first(s)))
    return hits[:SEARCH_LIMIT]


def listing(db: Session, q: str = "", limit: int = 100, offset: int = 0) -> list[Piece]:
    """►► **Die Stücke für die Liste links** ◄◄ – das jüngste zuerst, Seite um Seite; mit ``q`` nur, was die EINE
    Treffer-Regel trifft (``record_labels.pieces_query``). Auch verschrottete und verkaufte: man sucht nach alten
    Nummern, und ausgesiebt nach dem Blättern fehlten Zeilen."""
    return record_labels.pieces_query(db, q).order_by(Piece.id.desc()).offset(offset).limit(limit).all()


def of_article(db: Session, article_object_id: int) -> list[Piece]:
    return (db.query(Piece).filter(Piece.article_object_id == article_object_id)
            .order_by(Piece.id.desc()).all())


def free_by_version(db: Session, article_object_id: int) -> dict[int, Decimal]:
    """Je Fassung der Rest der Stücke «frei bei uns» – für «aufbrauchen» (``domain/article.states``)."""
    def many(ids: list[int]) -> dict[int, dict[int, Decimal]]:
        out: dict[int, dict[int, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
        for s in facts_of(db, db.query(Piece).filter(Piece.article_object_id.in_(ids)).all()).values():
            if s.free:
                out[s.piece.article_object_id][s.piece.version_n] += s.rest
        return out
    return dict(reading.one("thing", "free", article_object_id, many) or {})


def version_locked(db: Session, rows: Iterable[Piece]) -> set[int]:
    """►► **Unsere Stücke einer gesperrten Fassung** (``pieces.id``) – Tor T10 liesse sie weder greifen noch verbauen
    noch hinaus; darum zählen sie nicht als Bestand und sind kein Vorschlag. ◄◄ Gesperrt sein kann nur eine
    abgelöste Fassung – nur solche Artikel werden gelesen."""
    from sqlalchemy import func
    from . import articles
    rows = list(rows)
    ids = {p.article_object_id for p in rows}
    if not ids:
        return set()
    newest = dict(db.query(Version.thing_object_id, func.max(Version.n))
                  .filter(Version.thing_object_id.in_(ids)).group_by(Version.thing_object_id).all())
    old = [p for p in rows if p.version_n < newest.get(p.article_object_id, 0)]
    states = {a.object_id: articles.states(db, a) for a in db.query(Article).filter(
        Article.object_id.in_({p.article_object_id for p in old}))} if old else {}
    us = ours(db, old)
    return {p.id for p in old if us[p.id] and (st := states.get(p.article_object_id, {}).get(p.version_n))
            and st.state == "blocked"}


def stock(db: Session, article_object_ids: Iterable[int]) -> dict[int, Decimal]:
    """►► **Bestand = «frei bei uns»** je Artikel – der Rest der freien Stücke (R14, R11) einer brauchbaren Fassung
    (``version_locked``), für viele Artikel zugleich. ◄◄"""
    ids = list(set(article_object_ids))
    out: dict[int, Decimal] = {a: Decimal(0) for a in ids}
    if not ids:
        return out
    rows = db.query(Piece).filter(Piece.article_object_id.in_(ids)).all()
    free = [s for s in facts_of(db, rows).values() if s.free]
    locked = version_locked(db, [s.piece for s in free])
    for s in free:
        if s.piece.id not in locked:
            out[s.piece.article_object_id] += s.rest
    return out


# ─── Der Einstand (E6-2) ────────────────────────────────────────────────────────────────────────────

def line_place(db: Session, line_id: int) -> tuple[VoucherLine, Voucher]:
    line = db.get(VoucherLine, line_id)
    if line is None:
        raise NotFound(f"Eine Belegzeile {line_id} gibt es nicht.", field="line")
    return line, db.get(Voucher, line.voucher_id)


def costs(db: Session, pieces: list[Piece], *, lines: Optional[dict[int, int]] = None,
          gone: Optional[frozenset[int]] = None) -> dict[int, Optional[Decimal]]:
    """►► **Der Einstand je Stück** in CHF – aus seiner Belegzeile (Netto in Franken + Anteil Bezugskosten,
    ``expenses.landed_of``), sonst ``None`` («ohne Preis»). Je Auftrag einmal gerechnet. ◄◄ An einem Stichtag (``services/inventory``):
    ``lines`` = Stück → seine Belegzeile von damals, ``gone`` = die Rechnungen, die damals nicht zählten."""
    out: dict[int, Optional[Decimal]] = {p.id: None for p in pieces}
    landed: dict[int, dict[int, Decimal]] = {}
    units = {p.article_object_id: _unit(db, p) for p in pieces}
    for p in pieces:
        src = _root(db, p)
        at = (lines or {}).get(src.id, src.voucher_line_id)
        if at is None or not src.content:
            continue
        line, voucher = line_place(db, at)
        # Die Position gehört vielleicht zu einem anderen Auftrag als ihre Rechnung – dort zählt sie.
        key = line.order_id or voucher.order_id or -voucher.id
        if key not in landed:
            landed[key] = _landed(db, voucher, line.order_id or voucher.order_id, gone)
        whole = dp.unit_cost(landed[key].get(line.id), line.quantity,
                             line.unit == units[p.article_object_id], src.content)
        # Ein Teil eines Stücks (abgeteilt, ausgebaut) trägt seinen Anteil am Einstand des Ganzen.
        out[p.id] = whole if whole is None or src is p else (whole * p.content / src.content).quantize(Decimal("0.01"))
    return out


def _landed(db: Session, voucher: Voucher, order_id: Optional[int], gone: Optional[frozenset[int]] = None) -> dict[int, Decimal]:
    """Der Einstand je Zeile Ware: am Auftrag mit dem Anteil an den Bezugskosten, an der Gesellschaft (eine Maschine
    ohne Auftrag, E14) das Netto in Franken."""
    from . import expenses
    if order_id is None:
        return {ln.id: chf for _, ln, chf in expenses.priced_lines(db, [voucher], gone=gone)}
    order = db.get(Order, order_id)
    return {r["line"]: Decimal(str(r["landed"])) for r in expenses.landed_of(db, order.object_id, gone=gone)["rows"]}


def _root(db: Session, p: Piece) -> Piece:
    """Das Stück, von dem ein abgeteiltes (E13) oder ausgebautes (E14) stammt – sein Einstand gilt anteilig auch für
    den Teil."""
    seen: set[int] = set()
    while p.id not in seen:
        seen.add(p.id)
        parent = p.parent_id if p.origin != dp.REMOVED else db.execute(text(
            "SELECT u.piece_id FROM piece_removals r JOIN step_uses u ON u.id = r.use_id "
            "WHERE r.piece_id = :id AND NOT r.returned ORDER BY r.id LIMIT 1"), {"id": p.id}).scalar()
        if parent is None:
            break
        p = db.get(Piece, parent)
    return p


def units(db: Session, rows: Iterable[Piece]) -> dict[int, str]:
    """Dasselbe wie ``_unit`` für viele (``pieces.id``), in einer Abfrage."""
    rows = list(rows)
    keys = {(p.article_object_id, p.version_n) for p in rows}
    found = {(v.thing_object_id, v.n): str((v.content or {}).get("unit") or "") for v in db.query(Version).filter(
        tuple_(Version.thing_object_id, Version.n).in_(keys))} if keys else {}
    return {p.id: found.get((p.article_object_id, p.version_n), "") for p in rows}


def scrapped_in(db: Session, order_ids: Iterable[int], *, ever: bool = False) -> list[tuple[int, int]]:
    """Was in diesen Aufträgen verschrottet wurde (``orders.id``, ``pieces.id``) – es verliess sie im selben Augenblick
    (``_leave``); ein Zurückgenommenes zählt nicht, ausser mit ``ever``."""
    ids = list(order_ids)
    return list(db.execute(text(
        f"SELECT DISTINCT o.order_id, o.piece_id FROM order_pieces o JOIN {'piece_marks' if ever else MARKED} m ON m.piece_id = o.piece_id AND m.kind = 'scrapped' "
        "WHERE o.order_id = ANY(:ids) AND abs(extract(epoch FROM o.released_at - m.created_at)) < :near"),
        {"ids": ids, "near": TOGETHER.total_seconds()}).tuples()) if ids else []


def _unit(db: Session, p: Piece) -> str:
    v = versions.by_n(db, p.article_object_id, p.version_n)
    return str((v.content or {}).get("unit") or "") if v is not None else ""


# ─── Entstehen (R12, R25, R27) ──────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Incoming:
    """Was ein Eingang braucht – Herkunft, wie viele, je Stück der Inhalt, Fassung, Los, wo."""

    origin: str
    count: int = 1
    content: Any = None
    n: Optional[int] = None
    lot: Optional[str] = None
    company: Optional[int] = None
    party: Optional[int] = None
    line: Optional[int] = None
    holder: Optional[int] = None
    certificate: Optional[int] = None
    reason: Optional[str] = None
    designation: Optional[str] = None
    #: «Gehört»: jemand anderem, obwohl es bei uns liegt; leer = uns.
    owner: Optional[int] = None
    #: Warum es trotzdem gleich ausserhalb liegt (``going_out.received``).
    risk: Any = None


def version_for(db: Session, found: Article, n: Optional[int]) -> Version:
    """R27: ein Stück entsteht nur nach einer freigegebenen Fassung, die gilt oder noch aufgebraucht wird."""
    rows = versions.of(db, found.object_id)
    st = articles.states(db, found, rows)
    if n is None:
        v = next((v for v in rows if st[v.n].state == "valid"), None)
        if v is None:
            raise Invalid(f"Artikel {objects.obj_nr(found.object_id)} hat noch keine gültige Fassung – zuerst "
                          f"freigeben.", field="n")
        return v
    v = next((v for v in rows if v.n == n), None)
    if v is None or st[v.n].state in ("waiting", "skipped"):
        raise Invalid(f"Die Fassung {objects.version_nr(found.object_id, n)} gilt nicht – ein Stück entsteht nur "
                      f"nach einer freigegebenen Fassung.", field="n")
    return v


def trace_needs(content: dict[str, Any]) -> tuple[bool, bool]:
    """Was die Rückverfolgung beim Eingang verlangt (R12): (Los, Zeugnis)."""
    trace = content.get("trace")
    return trace == "lot", trace == "lot" or (trace == "single" and content.get("safety") is True)


def _count(raw: Any) -> int:
    if isinstance(raw, bool) or not isinstance(raw, int) or not 1 <= raw <= COUNT_MAX:
        raise Invalid(f"Wie viele Stücke – eine ganze Zahl von 1 bis {COUNT_MAX}.", field="count")
    return raw


def _content(raw: Any) -> Decimal:
    if raw is None or raw == "":
        return Decimal(1)
    try:
        value = decimal_of(raw)
    except ValueError:
        value = None
    if value is None or value <= 0 or value >= Decimal("1e11"):
        raise Invalid("Der Inhalt je Stück ist eine Zahl über 0 (in der Einheit des Artikels).", field="content")
    if value != value.quantize(Decimal("0.001")):
        raise Invalid("Der Inhalt hat höchstens drei Nachkommastellen.", field="content")
    return value


def _party(db: Session, raw: Optional[int], need: bool, word: str) -> Optional[int]:
    if raw is None:
        if need:
            raise Invalid(f"Von welchem {word}? Eine Person oder Firma.", field="party")
        return None
    if objects.resolve_object_type(db, raw) not in ("user", "organization"):
        raise Invalid(f"«{objects.obj_nr(raw)}» ist keine Person und keine Firma.", field="party")
    return raw


def _check_line(db: Session, inc: Incoming, company: int, unit: str, count: int, content: Decimal) -> None:
    """Die Belegzeile: Ware einer Lieferantenrechnung dieser Gesellschaft und dieses Lieferanten – nie mehr
    eingegangen, als sie zählt (gleiche Einheit: der Inhalt; sonst die Stücke)."""
    from ..domain import money
    line, voucher = line_place(db, inc.line or 0)
    if voucher.direction != "out" or line.kind != money.GOODS or not line.is_active or line.money_event_id is None:
        raise Invalid("Die Belegzeile ist keine Ware einer Lieferantenrechnung.", field="line")
    if not bill_live(db, line):
        raise Invalid("Die Lieferantenrechnung dieser Belegzeile ist gegengebucht – es gilt die neue.", field="line")
    if voucher.company_object_id != company or voucher.party_object_id != inc.party:
        raise Invalid("Die Belegzeile gehört zu einem anderen Lieferanten oder einer anderen Gesellschaft.",
                      field="line")
    same = line.unit == unit
    before = db.query(Piece).filter(Piece.voucher_line_id == line.id).all()
    taken = sum((p.content for p in before), Decimal(0)) if same else Decimal(len(before))
    adds = content * count if same else Decimal(count)
    if taken + adds > line.quantity:
        left = line.quantity - taken
        raise Invalid(f"Auf dieser Belegzeile sind noch {money.qty_text(left)} {line.unit} offen – nicht mehr.", field="count")


@dataclass(frozen=True)
class OpenLine:
    """Eine Ware-Zeile einer gebuchten Lieferantenrechnung, auf der noch etwas eingehen kann."""
    id: int
    bill: str
    text: str
    quantity: Decimal
    unit: str
    left: Decimal
    same_unit: bool


def open_lines(db: Session, found: Article, company: Optional[int], party: int) -> list[OpenLine]:
    """►► **Woher der Einstand kommt** – die Ware-Zeilen der gebuchten Lieferantenrechnungen dieses Lieferanten an
    dieser Gesellschaft, auf denen noch etwas offen ist (dieselbe Zählung wie ``_check_line``). Die jüngsten
    zuerst, höchstens 50. ◄◄"""
    from ..domain import money
    from ..models import MoneyEvent
    firm = company if company is not None else getattr(sites.find_operator(db), "object_id", None)
    current = articles.valid(db, found)
    unit = str((current.content or {}).get("unit") or "") if current else ""
    rows = (db.query(VoucherLine, MoneyEvent.supplier_number)
            .join(Voucher, Voucher.id == VoucherLine.voucher_id)
            .join(MoneyEvent, MoneyEvent.id == VoucherLine.money_event_id)
            .filter(Voucher.direction == "out", Voucher.company_object_id == firm,
                    Voucher.party_object_id == party, VoucherLine.kind == money.GOODS,
                    VoucherLine.is_active.is_(True),
                    MoneyEvent.id.notin_(db.query(MoneyEvent.reverses_id).filter(MoneyEvent.reverses_id.isnot(None))))
            .order_by(VoucherLine.id.desc()).limit(50).all())
    ids = [line.id for line, _ in rows]
    taken: dict[int, list[Decimal]] = {}
    for line_id, content in (db.query(Piece.voucher_line_id, Piece.content)
                             .filter(Piece.voucher_line_id.in_(ids)).all() if ids else []):
        taken.setdefault(line_id, []).append(content)
    out = []
    for line, number in rows:
        same = line.unit == unit
        used = sum(taken.get(line.id, []), Decimal(0)) if same else Decimal(len(taken.get(line.id, [])))
        if line.quantity - used > 0:
            out.append(OpenLine(line.id, number or "", line.text, line.quantity, line.unit, line.quantity - used, same))
    return out


def _incoming_problem(content: dict[str, Any], inc: Incoming) -> Optional[tuple[str, str]]:
    need_lot, need_cert = trace_needs(content)
    if inc.origin == "found" and not str(inc.reason or "").strip():
        return "reason", "Gefunden braucht einen Grund, etwa «Anfangsbestand»."
    if inc.origin != "supplier":
        return None
    if need_lot and not str(inc.lot or "").strip():
        return "lot", "Der Artikel wird nach Los verfolgt – «Los / Charge-Nr.» des Lieferanten gehört dazu."
    if need_cert and inc.certificate is None:
        return "certificate", "Der Artikel verlangt ein Zeugnis zum Eingang – zuerst ablegen."
    return None


def receive(db: Session, actor: UserProfile, found: Article, inc: Incoming, *, made: bool = False) -> list[Piece]:
    """►►► **Stücke entstehen** – die EINE Schreibstelle, auch für den Start einer Vorlage (E10a: ``made`` – im
    Auftrag entstanden, ohne Partei; nur der Auftrag ruft so, nie ein Eingang). ◄◄◄"""
    if made and inc.origin == dp.MADE:
        pass
    elif inc.origin not in dp.ORIGINS:
        raise Invalid(f"Woher? {', '.join(dp.ORIGINS.values())}.", field="origin")
    count, content = _count(inc.count), _content(inc.content)
    version = version_for(db, found, inc.n)
    vc = dict(version.content or {})
    operator = sites.find_operator(db) if inc.company is None else None
    firm = sites.require_own(db, inc.company if inc.company is not None else (operator.object_id if operator else None))
    party = None if made else _party(db, inc.party, inc.origin != "found",
                                     "Lieferanten" if inc.origin == "supplier" else "Kunden")
    lot = str(inc.lot or "").strip() or None
    if lot is not None and len(lot) > LOT_MAX:
        raise Invalid(f"«Los / Charge-Nr.» hat höchstens {LOT_MAX} Zeichen.", field="lot")
    called = _designation(inc.designation)
    if called is not None and count != 1:
        raise Invalid("Die Bezeichnung nennt genau ein Stück – bei mehreren steht sie danach an jedem einzeln.",
                      field="designation")
    why = _incoming_problem(vc, inc)
    if why is not None:
        raise Invalid(why[1], field=why[0])
    owner = piece_owner.valid(db, inc.owner, firm.object_id)
    if owner is not None and (inc.origin == "customer" or inc.line is not None):
        raise Invalid("Ein Stück vom Kunden gehört ohnehin ihm." if inc.origin == "customer" else
                      "Mit einer Belegzeile haben wir es gekauft: Es gehört uns.", field="owner")
    locks.xact(db, locks.PIECE, found.object_id)
    if inc.line is not None:
        if inc.origin != "supplier":
            raise Invalid("Eine Belegzeile gehört nur zu einem Eingang vom Lieferanten.", field="line")
        _check_line(db, replace(inc, party=party), firm.object_id, str(vc.get("unit") or ""),
                    count, content)
    holder = _target(db, inc.holder) if inc.holder is not None else dp.Holder(firm.object_id, "organization", own=True)
    if inc.certificate is not None:
        documents.readable(db, inc.certificate, actor)
    out = []
    for oid in objects.next_object_ids(db, count, "piece"):
        p = Piece(object_id=oid, article_object_id=found.object_id, version_n=version.n, content=content, lot=lot,
                  origin=inc.origin, company_object_id=firm.object_id, party_object_id=party,
                  voucher_line_id=inc.line, reason=str(inc.reason or "").strip() or None, designation=called,
                  created_by=actor.id)
        db.add(p)
        db.flush()
        if owner is not None:
            piece_owner.write(db, actor, p, owner)
        if inc.certificate is not None:
            documents.set_field(db, document_object_id=inc.certificate, object_id=oid, part=None,
                                field=CERTIFICATE_FIELD)
        out.append(p)
    db.flush()
    from . import going_out
    why = going_out.received(db, out, holder.object_id, inc.risk) if inc.holder is not None else None
    db.add_all(PieceMove(piece_id=p.id, holder_object_id=holder.object_id, scanned=False, reason=why, created_by=actor.id) for p in out)
    db.flush()
    return out


def _designation(raw: Any) -> Optional[str]:
    text_ = str(raw or "").strip() or None
    if text_ is not None and len(text_) > dp.DESIGNATION_MAX:
        raise Invalid(f"Die Bezeichnung hat höchstens {dp.DESIGNATION_MAX} Zeichen.", field="designation")
    return text_


def describe(db: Session, actor: UserProfile, found: Piece, designation: Any) -> Piece:
    """►► **Wie das Stück heisst** – frei, jederzeit änderbar, leer erlaubt; die alte Bezeichnung steht im Verlauf. Die
    Nummer bleibt unsere, ein Abgeteiltes erbt sie nicht. ◄◄"""
    _scrapped(db, found)
    found.designation = _designation(designation)
    db.flush()
    return found


def bill_live(db: Session, line: VoucherLine) -> bool:
    """Gilt die Lieferantenrechnung dieser Belegzeile – gebucht und nicht gegengebucht?"""
    from ..models import MoneyEvent
    return line.money_event_id is not None and db.query(MoneyEvent.id).filter(
        MoneyEvent.reverses_id == line.money_event_id).first() is None


def line_problem(db: Session, found: Piece) -> Optional[str]:
    """►► **Warum die Belegzeile dieses Stücks feststeht** – oder ``None``: sie lässt sich nachtragen, solange keine gültige
    dasteht. Eine gültige wird nie ersetzt: aus ihr ist der Einstand gerechnet. ◄◄"""
    if found.origin != "supplier":
        return "Eine Belegzeile hat nur ein Stück vom Lieferanten."
    if found.voucher_line_id is not None and bill_live(db, line_place(db, found.voucher_line_id)[0]):
        return "Das Stück hat seine Belegzeile schon. Ist die Rechnung falsch, wird sie gegengebucht und neu gebucht."
    owner = piece_owner.now(db, found)[0]
    if owner is not None:
        who = record_labels.labels(db, [owner]).get(owner)
        return f"Das Stück gehört «{who.name if who else objects.obj_nr(owner)}». Zuerst «Gehört» auf uns setzen, wenn wir es gekauft haben."
    return None


def set_line(db: Session, actor: UserProfile, found: Piece, line: int) -> Piece:
    """►►► **Die Rechnung kam nach der Ware** ◄◄◄ – das Stück bekommt seine Belegzeile und damit seinen Einstand, auch verkauft
    oder verbaut. Dieselbe Prüfung wie beim Eingang (``_check_line``); Abgeschlossenes bleibt, wie es ist."""
    locks.xact(db, locks.PIECE, found.article_object_id)
    db.refresh(found)
    if why := line_problem(db, found):
        raise Conflict(why, field="line")
    _check_line(db, Incoming(origin="supplier", party=found.party_object_id, line=line), found.company_object_id,
                _unit(db, found), 1, found.content)
    found.voucher_line_id = line
    db.flush()
    return found


def follow_lines(db: Session, old: list[VoucherLine], new: list[VoucherLine]) -> None:
    """►► **Eine Rechnung ist neu gebucht** – die Stücke ihrer alten Ware-Zeilen hängen an der neuen Zeile mit gleichem Text und
    gleicher Einheit, wenn es genau eine ist und sie so viel zählt. ◄◄ Was nicht aufgeht, bleibt ohne Preis: dort wird die
    Zeile am Stück gewählt (``set_line``)."""
    def same(a: VoucherLine, b: VoucherLine) -> bool:
        return (a.text.strip().casefold(), a.unit) == (b.text.strip().casefold(), b.unit)
    used = {ln.id: Decimal(0) for ln in new}
    for was in old:
        held = db.query(Piece).filter(Piece.voucher_line_id == was.id).all()
        fits = [ln for ln in new if same(was, ln)]
        if not held or len(fits) != 1:
            continue
        taken = sum((p.content if _unit(db, p) == was.unit else Decimal(1) for p in held), Decimal(0))
        if used[fits[0].id] + taken > fits[0].quantity:
            continue
        used[fits[0].id] += taken
        for p in held:
            p.voucher_line_id = fits[0].id
    db.flush()


def tag_url(found: Piece) -> str:
    """►► **Was der QR auf Schild und Etikett öffnet** – Nummer und Code, eine Adresse für immer (U113): in der Produktion
    ``id.inexxio.com``, in der Testumgebung ihre eigene (ein Testschild öffnet nie ein echtes Gerät). Sie steht auf Metall: infra/README.md."""
    host = (get_settings().tag_base_url or sites.website_url()).rstrip("/")
    return f"{host}/{objects.obj_nr(found.object_id)}/{found.tag_code}"


def _part_problem(s: Seen, order: Any) -> Optional[str]:
    """Warum sich von diesem Stück nichts abteilen lässt – geteilt wird, wovon mehr als eines da ist, frei oder in seinem
    laufenden Auftrag (auch gesperrt oder mit Nacharbeit: 97 gut, 3 nicht). Nie, was verkauft ist: seine Menge steht im Verkauf."""
    nr = objects.obj_nr(s.piece.object_id)
    if s.facts.asset:
        return f"Das Stück {nr} ist ein Betriebsmittel – es wird nicht geteilt."
    if s.piece.origin != "customer" and not dp.owned_by_us(s.piece.origin, s.facts.sold):
        return f"Das Stück {nr} gehört nicht mehr uns. Geteilt wird, was uns gehört oder ein Kunde uns gebracht hat."
    if s.free or order is not None and s.state != "used":
        return None if s.rest > 1 else f"Vom Stück {nr} ist nur eines da oder weniger. Abteilen lässt sich, wovon mehr da ist."
    return (f"Das Stück {nr} ist {dp.STATES[s.state]}. Abteilen lässt sich, was frei bei uns ist oder "
            "in einem laufenden Auftrag steckt.")


def may_split(s: Seen) -> bool:
    """Bietet die Seite «Abteilen» an?"""
    return s.facts.mark not in dp.GONE and _part_problem(s, s.order) is None


def split(db: Session, actor: UserProfile, found: Piece, quantity: Any) -> Piece:
    """►► **Abteilen** (E13, R11) – ein Teil des Rests wird ein eigenes Stück (Herkunft «Abgeteilt», ``parent_id``)
    am selben Ort, mit derselben Fassung, demselben Los und demselben Zeugnis; der Rest bleibt im Stück (``taken`` zählt den
    Teil). Steckt es in einem laufenden Auftrag, steckt auch der Teil darin, und was dort am Ganzen geschah, steht auch an ihm
    (``steps.split``): so gehen 97 gute weiter, und 3 bleiben gesperrt. ◄◄"""
    from . import steps
    running = _running(db, [found.id]).get(found.id)
    order = db.get(Order, running.order_id) if running is not None else None
    if order is not None:
        locks.xact(db, locks.STEP, order.object_id)
    locks.xact(db, locks.PIECE, found.article_object_id)
    _scrapped(db, found)
    s = seen(db, found)
    why = _part_problem(s, order)
    if why is not None or (s.order.order_id if s.order else None) != (order.id if order is not None else None):
        raise Conflict(why or "Das Stück ist eben in einen anderen Auftrag gekommen. Bitte neu laden.", code="split", field="piece")
    try:
        amount = _content(quantity if quantity not in (None, "") else "0")
    except Invalid as e:
        raise Invalid(str(e.detail).replace("Der Inhalt je Stück", "Die Menge"), field="quantity") from None
    if amount >= s.rest:
        raise Invalid(f"Abgeteilt wird weniger als der Rest ({s.rest.normalize():f} {_unit(db, found)}).",
                      field="quantity")
    child = _part(db, actor, found, amount, order)
    db.add(PieceMove(piece_id=child.id, holder_object_id=s.holder, scanned=False, created_by=actor.id))
    theirs = piece_owner.at(db, [found.id]).get(found.id)
    if theirs is not None:                                 # ab heute hat der Teil seine eigene Geschichte
        piece_owner.write(db, actor, child, theirs)
    paper = documents.field_document(db, found.object_id, CERTIFICATE_FIELD)
    if paper is not None:
        documents.set_field(db, document_object_id=paper.object_id, object_id=child.object_id, part=None,
                            field=CERTIFICATE_FIELD)
    if order is not None:
        steps.split(db, order, found, child)
        grip(db, actor, order, child, check_version=False)
        same_block(db, found, child, child.created_at)
    db.flush()
    return child


def same_block(db: Session, whole: Piece, part: Piece, taken: datetime, only: Optional[set[int]] = None) -> None:
    """►► **Ein Teil von Gesperrtem ist gesperrt** ◄◄ (im Auftrag abgeteilt, aus dem Gerät ausgebaut): dieselben Sperren (``standing``), mit
    dem Namen dessen, der sie setzte. Nicht, was nach dem guten Schluss des Ganzen davon kam (``taken``). ``only``: nur diese."""
    if part.id == whole.id and _latest_marks(db, [part.id]).get(part.id) == "blocked":
        return
    has = {b.mark_id for b in standing(db, part.id)} if part.id != whole.id else set()
    _hold(db, part, [b for b in standing(db, whole.id) if (b.good is None or taken <= b.good) and b.mark_id not in has
                     and (only is None or b.mark_id in only)])


def _since(db: Session, whole: Piece, since: datetime) -> list[tuple[Piece, Piece, datetime]]:
    """Was seit ``since`` von ``whole`` abgeteilt oder daraus verbaut und wieder ausgebaut wurde, jede Ebene: (wovon, was, wann)."""
    out: list[tuple[Piece, Piece, datetime]] = []
    todo, seen_ = [whole], {whole.id}
    while todo:
        p = todo.pop(0)
        new = [(c, c.created_at) for c in db.query(Piece).filter(Piece.parent_id == p.id, Piece.created_at > since).order_by(Piece.id)]
        new += db.query(Piece, StepUse.created_at).join(PieceRemoval, PieceRemoval.piece_id == Piece.id).join(
            StepUse, StepUse.id == PieceRemoval.use_id).filter(StepUse.piece_id == p.id, StepUse.created_at > since).order_by(Piece.id).tuples()
        for c, at in new:
            if c.id not in seen_:
                seen_.add(c.id)
                out.append((p, c, at))
                todo.append(c)
    return out


def made_good(db: Session, whole: Piece, since: datetime) -> set[int]:
    """Welche Sperren genau der gute Schluss von ``since`` gut machte – keine frühere, keine spätere (``Standing.mark_id``)."""
    return {b.mark_id for b in standing(db, whole.id) if b.good == since}


def not_good_problem(db: Session, whole: Piece, since: datetime) -> Optional[str]:
    """Warum der gute Schluss nicht zurückgeht: was seither davon kam, wäre wieder gesperrt, ist aber verschrottet."""
    if not made_good(db, whole, since):
        return None
    rows = _since(db, whole, since)
    marks = _latest_marks(db, [c.id for _, c, _ in rows])
    gone = next((c for _, c, _ in rows if marks.get(c.id) in dp.GONE), None)
    word = "verschrottet" if gone and marks[gone.id] == "scrapped" else "als «gab es nie» gestrichen"
    return (f"Das Stück {objects.obj_nr(gone.object_id)} kam seither davon und ist {word} – der Schluss gilt. "
            "Zuerst dort zurücknehmen.") if gone else None


def not_good(db: Session, whole: Piece, since: datetime, blocks: set[int]) -> None:
    """Der gute Schluss ist zurückgenommen: was seither davon kam, kam doch aus dem Gesperrten (``blocks``: ``made_good`` davor)."""
    for p, c, at in _since(db, whole, since) if blocks else ():
        same_block(db, p, c, at, blocks)


def parts_of(db: Session, ids: Iterable[int]) -> dict[int, list[Piece]]:
    """Was von diesen Stücken abgeteilt wurde, jede Ebene."""
    whole = {i: {i} for i in ids}                          # Stück → wovon es stammt
    out: dict[int, list[Piece]] = {i: [] for i in whole}
    todo = set(whole)
    while todo:
        rows = db.query(Piece).filter(Piece.parent_id.in_(todo)).order_by(Piece.id).all()
        todo = set()
        for p in rows:
            new = whole[p.parent_id] - whole.get(p.id, set())
            whole.setdefault(p.id, set()).update(new)
            for i in new:
                out[i].append(p)
            if new:
                todo.add(p.id)
    return out


def _part(db: Session, actor: UserProfile, found: Piece, amount: Decimal, order: Optional[Order]) -> Piece:
    """Das neue Stück – wem das Ganze gehört, dem gehört auch der Teil: von einem Kunden bleibt er seins."""
    mine = ours(db, [found], sale=True)[found.id]
    party = found.party_object_id if mine or found.party_object_id or order is None else order.party_object_id
    child = Piece(object_id=objects.next_object_id(db, "piece"), article_object_id=found.article_object_id,
                  version_n=found.version_n, content=amount, lot=found.lot, origin=dp.SPLIT if mine else "customer",
                  company_object_id=found.company_object_id, party_object_id=party,
                  parent_id=found.id, reason=f"Abgeteilt von {objects.obj_nr(found.object_id)}", created_by=actor.id)
    db.add(child)
    db.flush()
    return child


# ─── Ort (R13) ──────────────────────────────────────────────────────────────────────────────────────

def _target(db: Session, object_id: int) -> dp.Holder:
    """Der Halter, wohin ein Stück kommt – ein Stück (nicht verschrottet), eine Person oder eine Firma."""
    kind = objects.resolve_object_type(db, object_id)
    if kind not in ("piece", "user", "organization"):
        raise Invalid(f"«{objects.obj_nr(object_id)}» kann nichts halten – ein Stück, eine Person oder eine Firma.",
                      field="holder")
    node = _nodes(db, {object_id})[object_id]
    if kind == "piece":
        held = get(db, object_id)
        if _latest_marks(db, [held.id]).get(held.id) in dp.GONE:
            raise Invalid(f"Das Stück {objects.obj_nr(object_id)} ist verschrottet – darin liegt nichts mehr.",
                          field="holder")
    return node.holder


def _scrapped(db: Session, found: Piece) -> None:
    mark = _latest_marks(db, [found.id]).get(found.id)
    if mark in dp.GONE:
        raise Conflict(dp.gone_text(mark), code="scrapped")


def outside(db: Session, holder: int) -> bool:
    """Liegt dieser Halter ausserhalb – endet seine Kette bei jemand anderem?"""
    return dp.outside(_chain(_nodes(db, {holder}), holder))


def move_by_hand(db: Session, actor: UserProfile, found: Piece, holder: int, *, scanned: bool = False,
                 reason: Any = None) -> Piece:
    """►► **«Umlagern»** – wie ``move``, durch die eine Kontrolle (``going_out.by_hand``): hinaus geht, was offen ist, nur mit
    Grund, bei jedem Empfänger; Gesperrtes nie als erste Lieferung. ◄◄"""
    from ..domain import going_out as dg
    from . import going_out
    why = _reason(reason) if str(reason or "").strip() else None
    _scrapped(db, found)
    _target(db, holder)
    order, look = going_out.by_hand(db, found, holder)
    dg.assert_out(look, why, "reason")
    move(db, actor, found, holder, scanned, going_out.written(why, look.ask) or why)
    if look.unsafe and why and order is not None:
        going_out.note(db, actor, order, found, why, look.unsafe)
    return found


def move(db: Session, actor: UserProfile, found: Piece, holder: int, scanned: bool = False,
         reason: Optional[str] = None) -> Piece:
    """►► **Umlagern** – ein neuer Halter, ohne Zyklus; mit Ziel-Scan bestätigt (``scanned``). Die eine Schreibstelle,
    auch für den Schluss. ◄◄"""
    locks.xact(db, locks.PIECE, found.article_object_id)
    _scrapped(db, found)
    target = _target(db, holder)
    nodes = _nodes(db, {holder})
    dp.assert_move(found.object_id, target, _chain(nodes, holder))
    if _latest_holders(db, [found.id]).get(found.id) == holder:
        raise Invalid(f"Das Stück liegt schon bei {objects.obj_nr(holder)}.", field="holder")
    db.add(PieceMove(piece_id=found.id, holder_object_id=holder, scanned=bool(scanned), reason=reason,
                     created_by=actor.id))
    db.flush()
    return found


# ─── Sperre und Verschrotten (R6, R7, T12) ──────────────────────────────────────────────────────────

def _reason(raw: Any) -> str:
    reason = str(raw or "").strip()
    if not reason:
        raise Invalid("Mit Grund.", field="reason")
    if len(reason) > 500:
        raise Invalid("Der Grund hat höchstens 500 Zeichen.", field="reason")
    return reason


def _mark(db: Session, actor: UserProfile, found: Piece, kind: str, reason: Any, with_id: Optional[int] = None) -> PieceMark:
    why = _reason(reason)
    locks.xact(db, locks.PIECE, found.article_object_id)
    problem = dp.mark_problem(_latest_marks(db, [found.id]).get(found.id), kind)
    if problem is not None:
        raise Conflict(problem, code="mark")
    row = PieceMark(piece_id=found.id, kind=kind, reason=why, with_id=with_id, created_by=actor.id)
    db.add(row)
    db.flush()
    return row


def block(db: Session, actor: UserProfile, found: Piece, reason: Any, also: Iterable[int] = ()) -> Piece:
    """**Sperren**, mit Grund – ``also``: was davon abgeteilt oder aus demselben Los ist (Objektnummern, ``related``) und mitgesperrt
    wird. Zusammen ist es EINE Sperre (``with_id``), also ein Rückruf."""
    wanted = set(also)
    rest = [p for p in related(db, found) if p.object_id in wanted] if wanted else []
    if missing := wanted - {p.object_id for p in rest}:
        raise Conflict(f"Das Stück {objects.obj_nr(min(missing))} lässt sich hier nicht mitsperren: Es ist schon gesperrt oder gehört "
                       "nicht dazu. Bitte neu laden.", code="mark", field="also")
    first = _mark(db, actor, found, "blocked", reason)
    for p in rest:
        _mark(db, actor, p, "blocked", reason, first.id)
    return found


def related(db: Session, found: Piece) -> list[Piece]:
    """►► **Was beim Sperren zur Wahl steht** ◄◄ – was früher davon abgeteilt oder verbaut und wieder ausgebaut wurde, und die übrigen
    Stücke desselben Loses. Nie von selbst: wer 3 schlechte von 97 guten abteilt, meint nur die 3."""
    rows, todo = {found.id: found}, {found.id}
    while todo:
        split = [p for ps in parts_of(db, todo).values() for p in ps]
        out = db.query(Piece).join(PieceRemoval, PieceRemoval.piece_id == Piece.id).join(StepUse, StepUse.id == PieceRemoval.use_id).filter(
            StepUse.piece_id.in_(todo | {p.id for p in split})).all()
        new = {p.id: p for p in [*split, *out] if p.id not in rows}
        rows, todo = rows | new, set(new)
    if found.lot:
        rows |= {p.id: p for p in db.query(Piece).filter(Piece.article_object_id == found.article_object_id, Piece.lot == found.lot)}
    rows.pop(found.id, None)
    marks = _latest_marks(db, rows)
    return [p for i, p in sorted(rows.items()) if marks.get(i) not in (*dp.GONE, "blocked")]


def unblock(db: Session, actor: UserProfile, found: Piece, reason: Any) -> Piece:
    """Die Sperre aufheben – mit Grund; bei einem sicherheitsrelevanten Artikel die zweite Person, und beendet es einen
    offenen Rückruf, nur das Büro (``piece_release.lift_problem``)."""
    from . import piece_release
    piece_release.require_lift(db, actor, found, "reason")
    _mark(db, actor, found, "released", reason)
    _again(db, found)
    return found


def clear(db: Session, actor: UserProfile, found: Piece, reason: Any, mark_id: Optional[int] = None) -> None:
    """►► **«Rückruf aufheben»** ◄◄ – es war ein Fehlalarm, und das Stück ist schon gegriffen, gut oder verschrottet: diese eine Sperre
    (``mark_id``, sonst die jüngste) endet auch für den Rückruf, am Zustand ändert sich nichts. Mit Grund, und zu zweit wie ``unblock``."""
    from . import piece_release
    policy.require(actor, piece_release.LIFT)
    why = _reason(reason)
    locks.xact(db, locks.PIECE, found.article_object_id)
    rest = clearing(db, actor, found)
    key = mark_id if mark_id is not None else max(rest, default=None)
    dp.assert_clear(key in rest, rest.get(key))
    db.add(PieceMark(piece_id=found.id, kind="cleared", reason=why, with_id=key, created_by=actor.id))
    db.flush()


def clearing(db: Session, actor: UserProfile, found: Piece) -> dict[int, Optional[str]]:
    """Welche Sperren sich hier als Rückruf aufheben lassen – und warum ``actor`` es nicht darf (die zweite Person). Die, die das Stück eben
    sperrt, hat «Sperre aufheben»."""
    from . import piece_release
    last = mark_of(db, found)
    now = (last.with_id or last.id) if last is not None and last.kind == "blocked" else None
    return {b.mark_id: piece_release.problem(db, actor, found, piece_release.hold(db, found, db.get(PieceMark, b.mark_id)))
            for b in standing(db, found.id) if b.mark_id != now}


def scrap_part(n: int) -> str:
    return f"piece:scrap-{n}"


def _papers(db: Session, found: Piece) -> list[tuple[Document, int]]:
    """Die Aufträge zum Verschrotten dieses Stücks, der jüngste zuletzt."""
    rows = (db.query(Document, DocumentRef.part).join(DocumentRef, DocumentRef.document_id == Document.id)
            .filter(DocumentRef.object_id == found.object_id, DocumentRef.field == SCRAP_FIELD,
                    DocumentRef.is_active.is_(True)).order_by(DocumentRef.id).all())
    return [(d, int((part or "-0").rsplit("-", 1)[-1])) for d, part in rows]


def paper_state(db: Session, found: Piece, checker: Optional[int]) -> dp.Paper:
    """Der Stand des jüngsten Auftrags zum Verschrotten – unterschrieben gilt nur die Unterschrift der zweiten
    Person von heute, auf genau diesem Papier."""
    papers = _papers(db, found)
    if not papers:
        return dp.Paper("none")
    doc, _ = papers[-1]
    back = db.query(PieceMark.created_at).filter(PieceMark.piece_id == found.id, PieceMark.kind == "restored").order_by(
        PieceMark.id.desc()).limit(1).scalar()
    # Ein zurückgenommenes Verschrotten verbraucht seinen Auftrag: das nächste braucht einen neuen.
    if doc.deleted_at is not None or back is not None and doc.created_at < back:
        return dp.Paper("none")
    mine = next((s for s in documents.signatures_of(db, [doc.id])[doc.id] if s.person_object_id == checker), None)
    if mine is not None and mine.declined_at is not None:
        return dp.Paper("declined", doc.object_id)
    if mine is not None and mine.signed_at is not None and mine.sha256 == doc.sha256:
        return dp.Paper("signed", doc.object_id)
    return dp.Paper("waiting", doc.object_id)


def checker_of(db: Session, found: Piece) -> Optional[UserProfile]:
    from . import pay_journal
    firm = sites.by_object_id(db, found.company_object_id)
    return pay_journal.checker_of(db, firm) if firm is not None else None


def scrap_problem(db: Session, actor: UserProfile, found: Piece) -> Optional[str]:
    """►► **Warum dieses Stück (noch) nicht verschrottet wird** – Tor T12 (Auskunft für das Schloss). ◄◄"""
    mark = _latest_marks(db, [found.id]).get(found.id)
    if mark in dp.GONE:
        return f"Das Stück {'gab es nie' if mark == 'void' else 'ist verschrottet'}."
    checker = checker_of(db, found)
    value = costs(db, [found])[found.id]
    paper = paper_state(db, found, checker.object_id if checker else None)
    return gates.check("T12", value, checker.display_name if checker else None,
                       bool(checker and checker.object_id == actor.object_id), paper)


def scrap(db: Session, actor: UserProfile, found: Piece, reason: Any) -> Piece:
    """►►► **Verschrotten** (R7) – danach geschieht an ihm nichts mehr, ausser es war ein Versehen (``restore``); ab CHF 500 oder ohne Preis nur mit dem unterschriebenen Auftrag der
    zweiten Person (T12). ◄◄◄"""
    why = _reason(reason)
    locks.xact(db, locks.PIECE, found.article_object_id)
    checker = checker_of(db, found)
    value = costs(db, [found])[found.id]
    paper = paper_state(db, found, checker.object_id if checker else None)
    gates.require("T12", value, checker.display_name if checker else None,
                  bool(checker and checker.object_id == actor.object_id), paper)
    if paper.state == "signed":
        why = f"{why} (Auftrag {objects.obj_nr(paper.number)})"
    return _leave(db, actor, found, "scrapped", why)


def _leave(db: Session, actor: UserProfile, found: Piece, kind: str, why: str) -> Piece:
    """Verschrottet oder «gab es nie»: das Stück verlässt seinen Auftrag im selben Augenblick – daran erkennt ``restore``, wohin
    es zurückgehört."""
    _mark(db, actor, found, kind, why)
    running = _running(db, [found.id]).get(found.id)
    if running is not None:
        mark = mark_of(db, found)
        assert mark is not None
        running.released_at, running.released_by = mark.created_at, actor.id
        db.flush()
    return found


def _signed_for_two(db: Session, found: Piece) -> bool:
    """Ging dieses Verschrotten nur zu zweit – mit einem Auftrag, den jemand unterschrieb?"""
    papers = [d for d, _ in _papers(db, found)][-1:]
    return bool(papers) and paper_state(db, found, None).state != "none" and any(
        s.signed_at is not None and s.sha256 == papers[0].sha256 for s in documents.signatures_of(db, [papers[0].id])[papers[0].id])


#: So nah beieinander stehen «verschrottet» und «aus dem Auftrag» bei derselben Handlung (vor 2027 nicht aufs Haar gleich).
TOGETHER = timedelta(seconds=5)


def restore_problem(db: Session, actor: UserProfile, found: Piece) -> Optional[str]:
    """Warum ``actor`` das Verschrotten (oder «gab es nie») nicht zurücknimmt – Auskunft für den Knopf."""
    mark = mark_of(db, found)
    checker = checker_of(db, found)
    if mark is not None and checker is not None and checker.id == mark.created_by:
        checker = None                                     # wer verschrottet hat, ist nie die zweite Person
    return dp.restore_problem(mark.kind if mark is not None else None, mark is not None and mark.created_by == actor.id,
                              _signed_for_two(db, found), checker.display_name if checker else None,
                              bool(checker and checker.object_id == actor.object_id))


def restore(db: Session, actor: UserProfile, found: Piece, reason: Any) -> Piece:
    """►►► **Zurücknehmen** – das Stück war aus Versehen Ausschuss (oder «gab es nie»): mit Grund, als neue Zeile, die alte
    bleibt im Verlauf. ◄◄◄ Danach gilt wieder, was davor war – auch eine Sperre –, und steckte es in einem Auftrag, steckt es
    wieder darin: sonst wäre ein angefangenes frei. Ist der schon verrechnet, bleibt es draussen und gesperrt: zum Kunden ginge es
    sonst ohne Rechnung. Eine schon festgeschriebene Abschreibung gleicht der nächste Monat aus."""
    from . import finish
    from . import money as beleg
    why = _reason(reason)
    locks.xact(db, locks.PIECE, found.article_object_id)
    dp.assert_restore(restore_problem(db, actor, found))
    was = mark_of(db, found)
    assert was is not None
    _mark(db, actor, found, "restored", why)
    last = (db.query(OrderPiece).filter(OrderPiece.piece_id == found.id).order_by(OrderPiece.id.desc()).first())
    if last is not None and last.released_at is not None and last.released_by == was.created_by \
            and abs(last.released_at - was.created_at) < TOGETHER:
        order = db.get(Order, last.order_id)
        if order is None or found.id in finish.live_of(db, order):    # abgeschlossen war es schon draussen
            return found
        if beleg.issued(db, beleg.voucher_of(db, order)):
            if _latest_marks(db, [found.id]).get(found.id) != "blocked":
                _mark(db, actor, found, "blocked", f"Zurückgenommen nach der Schlussrechnung von Auftrag {objects.obj_nr(order.object_id)}")
        else:
            grip(db, actor, order, found, check_version=False)
    return found


def scrap_paper(db: Session, actor: UserProfile, found: Piece, reason: Any) -> Document:
    """►► **Auftrag zum Verschrotten erstellen** – das Papier für die zweite Person (Stück, Einstand, Grund) mit einem
    Block für ihre Unterschrift; um sie bittet die Mail (Senden, wie jedes Papier). ◄◄"""
    why = _reason(reason)
    _scrapped(db, found)
    checker = checker_of(db, found)
    if checker is None:
        raise Invalid("An der Gesellschaft ist keine zweite Person gesetzt – verschrotten geht allein.", field="reason")
    if checker.object_id == actor.object_id:
        raise Invalid(dp.loss_problem(None, checker.display_name, True, dp.Paper("none")) or "", field="reason")
    paper = paper_state(db, found, checker.object_id)
    if paper.state in ("waiting", "signed"):
        raise Invalid(f"Für dieses Stück gibt es schon den Auftrag {objects.obj_nr(paper.number)}.", field="reason")
    n = len(_papers(db, found)) + 1
    raw = _paper_html(db, found, checker, why, n).encode("utf-8")
    name = f"Stück {objects.obj_nr(found.object_id)}" + (f" ({n})" if n > 1 else "")
    doc, _ = documents.file(db, raw=raw, filename=f"verschrotten-{found.object_id}-{n}.html", mime="text/html",
                            art=SCRAP_ART, name=name, source="piece", refs=[], actor=actor,
                            facts={"reason": why, "n": n})
    documents.set_field(db, document_object_id=doc.object_id, object_id=found.object_id, part=scrap_part(n),
                        field=SCRAP_FIELD)
    return doc


def _paper_html(db: Session, found: Piece, checker: UserProfile, why: str, n: int) -> str:
    from . import a4, legal
    firm = sites.by_object_id(db, found.company_object_id)
    owner = sites.legal_name(firm) if firm else ""
    value = costs(db, [found])[found.id]
    label = record_labels.labels(db, [found.object_id]).get(found.object_id)
    worth = "ohne Preis" if value is None else f"Einstand CHF {value:,.2f}".replace(",", "'")
    w = a4.Writing(word=SCRAP_ART, title=f"Stück {objects.obj_nr(found.object_id)}" + (f" ({n})" if n > 1 else ""),
                   day=clock.day(clock.today()),
                   intro=[f"{owner} verschrottet das Stück {objects.obj_nr(found.object_id)} "
                          f"({label.name if label else ''}), {worth}.", f"Grund: {why}",
                          "Verschrottet wird erst mit der Unterschrift unten – endgültig."])
    return a4.written(w, sender=legal.sender_line(legal.values_of(firm)) if firm else "", signers=[
        a4.Sign(object_id=checker.object_id, name=checker.display_name or checker.email or "",
                party="Bestätigt als zweite Person", firm=owner or "")])


# ─── Im Auftrag (R8, R17) ───────────────────────────────────────────────────────────────────────────

def grip(db: Session, actor: UserProfile, order: Order, found: Piece, reason: Any = None, *,
         check_version: bool = True) -> OrderPiece:
    """►► **Ein Stück in einen Auftrag nehmen** – in höchstens einem laufenden (R8); ein gesperrtes nur mit Grund,
    und das hebt die Sperre auf (R17; sicherheitsrelevant nur die zweite Person, ``piece_release``); ein Stück von uns
    einer gesperrten Fassung nie (T10, E13), ausser es ist schon beim Kunden (Reparatur nach einem Rückruf). ``check_version=False``: es kommt nur zurück (Schluss zurückgenommen,
    Ausbau) – dann wird die Fassung nicht gefragt, und eine Sperre bleibt, wie sie ist. ◄◄"""
    if order.loop_to is not None:
        raise Conflict("Eine Mietperiode trägt nur Zeitraum und Rechnung – ein Stück greift ein eigener Auftrag, der "
                       "zum Mietvertrag gehört.", code="loop", field="piece")
    locks.xact(db, locks.PIECE, found.article_object_id)
    _scrapped(db, found)
    if check_version:
        from . import finish
        # Was schon beim Kunden ist, darf zur Reparatur oder zurückgeholt werden, auch nach einer inzwischen gesperrten Fassung.
        if found.id not in finish.at_customer(db.query(OrderFinish).filter(OrderFinish.piece_id == found.id).order_by(OrderFinish.id)):
            finish.require_version(db, found)
    running = _running(db, [found.id]).get(found.id)
    if running is not None:
        other = db.get(Order, running.order_id)
        raise Conflict(f"Das Stück steckt schon im Auftrag {objects.obj_nr(other.object_id)}.", code="running",
                       field="piece")
    why = str(reason or "").strip() or None
    held = mark_of(db, found) if check_version else None
    if held is not None and held.kind == "blocked":
        from . import piece_release
        piece_release.require(db, actor, found, "piece")
        if why is None:
            raise Invalid("Das Stück ist gesperrt – wer es greift, nennt den Grund.", field="reason")
        # ``with_id``: zur Arbeit gelöst, nicht aufgehoben – wer es hat, muss es weiterhin erfahren (``services/recall``).
        db.add(PieceMark(piece_id=found.id, kind="released", created_by=actor.id, with_id=held.with_id or held.id,
                         reason=f"Gegriffen für Auftrag {objects.obj_nr(order.object_id)}: {why}"))
    row = OrderPiece(order_id=order.id, piece_id=found.id, reason=why, created_by=actor.id)
    db.add(row)
    try:
        with db.begin_nested():
            db.flush()
    except IntegrityError:
        raise Conflict("Das Stück steckt schon in einem anderen Auftrag.", code="running", field="piece")
    return row


def let_go(db: Session, actor: UserProfile, order: Order, found: Piece) -> None:
    """Ein Stück aus dem Auftrag nehmen: es ist wieder, was es war – frei, oder gesperrt (``_again``)."""
    row = db.query(OrderPiece).filter(OrderPiece.order_id == order.id, OrderPiece.piece_id == found.id,
                                      OrderPiece.released_at.is_(None)).one_or_none()
    if row is None:
        raise NotFound(f"Das Stück {objects.obj_nr(found.object_id)} steckt nicht in diesem Auftrag.", field="piece")
    row.released_at, row.released_by = clock.utcnow(), actor.id
    db.flush()
    _again(db, found)


@dataclass(frozen=True)
class Hand:
    """Wie ein Stück für «Loslassen» dasteht: angefangen (und nicht frei zu geben; ``undone``: alles ist zurückgenommen) · hier
    entstanden und nie begonnen · hier ausgebaut."""

    begun: bool
    made: bool
    removed: bool
    undone: bool = False

    def problem(self, reason: Optional[str]) -> Optional[tuple[str, str]]:
        return dp.let_go_problem(self.begun, self.made, self.removed, reason, undone=self.undone)


def by_hand(db: Session, order: Order, rows: list[Piece]) -> dict[int, Hand]:
    """►► **Was «Loslassen» an diesen Stücken hiesse** (``pieces.id``), für alle zusammen. ◄◄ Im stornierten Auftrag darf ein
    fertiges, gutes Stück frei werden: ein Ziel hat es dort nicht mehr."""
    from . import finish, steps
    from . import money as beleg
    if not rows:
        return {}
    got = steps.load(db, order)
    worked = {unit for unit, _ in got.prog.done}
    ever = {f.piece_id for f in got.facts if f.kind == "done"}
    first = dict(db.execute(text("SELECT DISTINCT ON (piece_id) piece_id, order_id FROM order_pieces WHERE piece_id = ANY(:ids) "
                                 "ORDER BY piece_id, id"), {"ids": [p.id for p in rows]}).tuples().all())
    out_of = {i for (i,) in db.query(PieceRemoval.piece_id).filter(PieceRemoval.order_id == order.id)}
    ended = beleg.cancellation_of(db, beleg.voucher_of(db, order)) is not None
    seen_ = facts_of(db, rows) if ended else {}

    def one(p: Piece) -> Hand:
        begun = p.id in worked
        if begun and ended and finish.good_problem(db, order, got, seen_[p.id], "stock") is None \
                and not finish.is_blocked(got, seen_[p.id]):
            return Hand(False, False, False)
        made = p.origin == dp.MADE and first.get(p.id) == order.id
        undone = made and not begun and p.id in ever       # «gab es nie» ginge sonst am Verschrotten zu zweit (T12) vorbei
        return Hand(begun or undone, made and not begun and not undone, p.id in out_of, undone)
    return {p.id: one(p) for p in rows}


def let_go_by_hand(db: Session, actor: UserProfile, order: Order, rows: list[Piece], reason: Any = None) -> None:
    """►►► **«Loslassen»** ◄◄◄ – nur, was falsch gegriffen ist: es ist wieder, was es war. Angefangenes bleibt im Auftrag. Was
    hier angelegt und nie begonnen wurde (20 statt 2 getippt), «gab es nie» – mit Grund, sichtbar im Verlauf, ohne Kosten.
    Mehrere zusammen: alle oder keines."""
    locks.xact(db, locks.STEP, order.object_id)
    why = _reason(reason) if str(reason or "").strip() else None
    inside = {p.id for p in of_order(db, order)}
    for found in rows:
        if found.id not in inside:
            raise NotFound(f"Das Stück {objects.obj_nr(found.object_id)} steckt nicht in diesem Auftrag.", field="piece")
    hands = by_hand(db, order, rows)
    for found in rows:
        dp.assert_let_go(hands[found.id].problem(why))
        if hands[found.id].made:
            _leave(db, actor, found, "void", why)
        else:
            let_go(db, actor, order, found)


def of_order(db: Session, order: Order) -> list[Piece]:
    ids = [op.piece_id for op in db.query(OrderPiece).filter(OrderPiece.order_id == order.id,
                                                              OrderPiece.released_at.is_(None))]
    return db.query(Piece).filter(Piece.id.in_(ids)).order_by(Piece.id).all() if ids else []


def running_order(db: Session, object_id: int) -> Optional[int]:
    """Die Nummer des laufenden Auftrags eines Stücks – die Suche öffnet ihn (Zielbild 7.1.3)."""
    row = (db.query(Order.object_id).join(OrderPiece, OrderPiece.order_id == Order.id)
           .join(Piece, Piece.id == OrderPiece.piece_id)
           .filter(Piece.object_id == object_id, OrderPiece.released_at.is_(None)).first())
    return row[0] if row else None


# ─── Angemeldet bei anderen Stellen ─────────────────────────────────────────────────────────────────

def _holds(db: Session, person: int) -> bool:
    """Liegt ein Stück bei dieser Person (sie hält es direkt, es ist nicht weg)? – für «Rückgabe»."""
    return bool(db.execute(text(
        "SELECT 1 FROM (SELECT DISTINCT ON (piece_id) piece_id, holder_object_id FROM piece_moves "
        "ORDER BY piece_id, id DESC) m WHERE m.holder_object_id = :p AND NOT EXISTS (SELECT 1 "
        f"FROM {MARKED} k WHERE k.piece_id = m.piece_id AND k.kind IN ('scrapped', 'void')) LIMIT 1"), {"p": person}).first())


#: Was den Bestand seit dem letzten Eingang minderte (gegriffen · verbraucht · gesperrt oder verschrottet), das Jüngste
#: zuerst, dazu als ``floor`` der letzte Eingang bzw. die letzte Änderung des Mindestbestands.
_SHRANK = text(f"""
WITH floor AS (
  SELECT a.object_id AS article, greatest(a.created_at,
         (SELECT max(p.created_at) FROM pieces p WHERE p.article_object_id = a.object_id AND p.origin <> 'customer'),
         (SELECT max(l.at) FROM log l WHERE l.object_id = a.object_id AND l.table_name = 'articles'
             AND l.changes ? 'min_stock')) AS at
    FROM articles a WHERE a.object_id = ANY(:ids))
SELECT f.article, f.at AS floor, e.at, e.q FROM floor f LEFT JOIN LATERAL (
  SELECT o.created_at AS at, p.content AS q FROM order_pieces o JOIN pieces p ON p.id = o.piece_id
   WHERE p.article_object_id = f.article AND o.created_at > f.at
  UNION ALL
  SELECT u.created_at, u.quantity FROM step_uses u JOIN pieces p ON p.id = u.piece_id
   WHERE p.article_object_id = f.article AND u.quantity IS NOT NULL AND u.created_at > f.at
     AND NOT EXISTS (SELECT 1 FROM step_facts x WHERE x.undoes_id = u.fact_id)
  UNION ALL
  SELECT m.created_at, p.content FROM {MARKED} m JOIN pieces p ON p.id = m.piece_id
   WHERE p.article_object_id = f.article AND m.kind IN ('blocked', 'scrapped') AND m.created_at > f.at
) e ON true ORDER BY f.article, e.at DESC
""")


def below_since(db: Session, short: dict[int, tuple[Decimal, Decimal]]) -> dict[int, Any]:
    """►► **Seit wann ein Artikel unter dem Mindestbestand liegt** – ``{Artikel: (Bestand, Mindestbestand)}``. ◄◄ Vom
    heutigen Bestand rückwärts durch die Entnahmen seit dem letzten Eingang: die, vor der es noch reichte. Weitere
    Entnahmen verschieben das Datum nicht. Vorher stand das Anlegedatum des Artikels da – ein alter Artikel rückte an
    dem Tag, an dem er knapp wurde, an die Spitze jeder Liste."""
    out: dict[int, Any] = {}
    level = {a: have for a, (have, _) in short.items()}
    for row in db.execute(_SHRANK, {"ids": list(short)}) if short else []:
        if row.article not in out:
            out[row.article] = row.floor
        if row.at is None or level[row.article] >= short[row.article][1]:
            continue
        level[row.article] += row.q
        out[row.article] = row.at if level[row.article] >= short[row.article][1] else row.floor
    return out


def _reorder(db: Session, staff: list, now) -> list:
    """►► **Nachbestellen** (Inhaber 21.12.2026): eine Aufgabe «Büro» am Artikel, solange «frei bei uns» (und was als
    «Bestellt» unterwegs ist, E15) unter dem Mindestbestand liegt. ◄◄"""
    from . import tasks
    rows = db.query(Article).filter(Article.min_stock.isnot(None), Article.min_stock > 0).all()
    if not rows:
        return []
    from . import leadtime
    have = {a: q + leadtime.coming(db, a).due for a, q in stock(db, [a.object_id for a in rows]).items()}
    short = {a.object_id: (have.get(a.object_id, Decimal(0)), a.min_stock) for a in rows
             if have.get(a.object_id, Decimal(0)) < a.min_stock}
    since = below_since(db, short)
    return [tasks.Task(key=f"article-stock:{a}", object_id=a, part="bestand", competence=comp.BUERO, since=since[a])
            for a in short]


def _certificate(db: Session, actor: UserProfile, doc: Document, object_id: int, part: Optional[str],
                 extra: dict[str, Any]) -> Optional[str]:
    """Das Pflichtfeld «Zeugnis» – nur an einem Stück."""
    get(db, object_id)
    return None


def _scrap_field(db: Session, actor: UserProfile, doc: Document, object_id: int, part: Optional[str],
                 extra: dict[str, Any]) -> Optional[str]:
    """Der Auftrag zum Verschrotten entsteht nur über ``scrap_paper`` – von Hand legt ihn niemand ab."""
    raise Invalid("Den Auftrag zum Verschrotten erstellt das ERP am Stück («Auftrag zum Verschrotten erstellen»).", field="field")


def _register() -> None:
    from . import fields, payroll_exit, tasks
    fields.handler(CERTIFICATE_FIELD, _certificate)
    fields.handler(SCRAP_FIELD, _scrap_field)
    payroll_exit.HOLDS.append(_holds)
    tasks.source(_reorder)


_register()
