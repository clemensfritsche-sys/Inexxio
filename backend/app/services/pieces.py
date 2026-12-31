"""►►► **Das Stück – EINE Stelle** (Neubau E9, ``domain/piece``; Zielbild R2, R6–R8, R12–R15, R17, R18, R25, R27; T12). ◄◄◄

* **Entstehen** (``receive``): heute am Artikel – Eingang vom Lieferanten (Los und Zeugnis nach Rückverfolgung, die
  Belegzeile für den Einstand, sonst «ohne Preis»), vom Kunden, gefunden (mit Grund, etwa «Anfangsbestand»). Dieselbe
  Stelle ruft später der Start einer Vorlage (E10, Inhaber 21.12.2026: «am Artikel jetzt, über den Auftrag später»).
* **Ort** (``move``): ein Halter – Stück (Lagerfach), Person, Firma; ohne Zyklus, unter ``locks.PIECE``.
* **Sperre** (``block`` · ``unblock``) und **Verschrotten** (``scrap``, endgültig – auch der Trigger der Migration 234);
  ab CHF 500 oder ohne Preis zu zweit (T12) – mit derselben zweiten Person wie für Zahlungsdateien
  (``pay_journal.checker_of``) und einem Papier, das sie unterschreibt (``scrap_paper``).
* **Im Auftrag** (``grip`` · ``let_go``): höchstens ein laufender (R8); ein gesperrtes greifen verlangt einen Grund
  und hebt die Sperre auf (R17).
* **Lesen** – eine Lesestelle (``facts_of``): die Ketten der Halter in wenigen Abfragen für alle Stücke (nie je Stück),
  daraus Zustand und «frei bei uns» (``domain/piece``).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Iterable, Optional

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core import clock, locks, reading
from ..core.config import get_settings
from ..domain import competences as comp
from ..domain import finish as dfin
from ..domain import piece as dp
from ..domain import uses as du
from ..domain import gates, policy
from ..domain.errors import Conflict, Invalid, NotFound
from ..domain.number import decimal as decimal_of
from ..models import (Article, CompanySettings, Document, DocumentRef, Order, OrderPiece, Piece, PieceMark, PieceMove,
                      UserProfile, Version, Voucher, VoucherLine)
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


def _latest_marks(db: Session, piece_ids: Iterable[int], at: Optional[datetime] = None) -> dict[int, str]:
    """Je Stück die jüngste Marke – mit ``at`` die, die in jenem Augenblick galt."""
    ids = list(set(piece_ids))
    if not ids:
        return {}
    rows = db.execute(text("SELECT DISTINCT ON (piece_id) piece_id, kind FROM piece_marks "
                           "WHERE piece_id = ANY(:ids) AND created_at < :at ORDER BY piece_id, id DESC"),
                      {"ids": ids, "at": at or FOREVER}).all()
    return {p: k for p, k in rows}


def mark_reason(db: Session, found: Piece) -> Optional[str]:
    """Warum das Stück gesperrt ist – der Grund der jüngsten Marke, solange sie «gesperrt» heisst."""
    last = db.query(PieceMark).filter(PieceMark.piece_id == found.id).order_by(PieceMark.id.desc()).first()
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
    hits = [s for s in facts_of(db, rows).values() if s.state != "scrapped"]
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


def costs(db: Session, pieces: list[Piece]) -> dict[int, Optional[Decimal]]:
    """►► **Der Einstand je Stück** in CHF – aus seiner Belegzeile (Netto in Franken + Anteil Bezugskosten,
    ``expenses.landed_of``), sonst ``None`` («ohne Preis»). Je Auftrag einmal gerechnet. ◄◄"""
    out: dict[int, Optional[Decimal]] = {p.id: None for p in pieces}
    landed: dict[int, dict[int, Decimal]] = {}
    units = {p.article_object_id: _unit(db, p) for p in pieces}
    for p in pieces:
        src = _root(db, p)
        if src.voucher_line_id is None or not src.content:
            continue
        line, voucher = line_place(db, src.voucher_line_id)
        # Die Position gehört vielleicht zu einem anderen Auftrag als ihre Rechnung – dort zählt sie.
        key = line.order_id or voucher.order_id or -voucher.id
        if key not in landed:
            landed[key] = _landed(db, voucher, line.order_id or voucher.order_id)
        whole = dp.unit_cost(landed[key].get(line.id), line.quantity,
                             line.unit == units[p.article_object_id], src.content)
        # Ein Teil eines Stücks (abgeteilt, ausgebaut) trägt seinen Anteil am Einstand des Ganzen.
        out[p.id] = whole if whole is None or src is p else (whole * p.content / src.content).quantize(Decimal("0.01"))
    return out


def _landed(db: Session, voucher: Voucher, order_id: Optional[int]) -> dict[int, Decimal]:
    """Der Einstand je Zeile Ware: am Auftrag mit dem Anteil an den Bezugskosten, an der Gesellschaft (eine Maschine
    ohne Auftrag, E14) das Netto in Franken."""
    from . import expenses
    if order_id is None:
        return {ln.id: chf for _, ln, chf in expenses.priced_lines(db, [voucher])}
    order = db.get(Order, order_id)
    return {r["line"]: Decimal(str(r["landed"])) for r in expenses.landed_of(db, order.object_id)["rows"]}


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
        db.add(PieceMove(piece_id=p.id, holder_object_id=holder.object_id, scanned=False, created_by=actor.id))
        if owner is not None:
            piece_owner.write(db, actor, p, owner)
        if inc.certificate is not None:
            documents.set_field(db, document_object_id=inc.certificate, object_id=oid, part=None,
                                field=CERTIFICATE_FIELD)
        out.append(p)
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


def split(db: Session, actor: UserProfile, found: Piece, quantity: Any) -> Piece:
    """►► **Abteilen** (E13, R11) – ein Teil des Rests wird ein eigenes Stück (Herkunft «Abgeteilt», ``parent_id``)
    am selben Ort, mit derselben Fassung und demselben Los; der Rest bleibt im Stück (``taken`` zählt den Teil). So
    geht ein Teil einer Stange in einen Auftrag, etwa zum Verkauf ab Lager. Nur ein freies Stück bei uns. ◄◄"""
    locks.xact(db, locks.PIECE, found.article_object_id)
    _scrapped(db, found)
    s = seen(db, found)
    if not s.free:
        raise Conflict(f"Das Stück {objects.obj_nr(found.object_id)} ist nicht frei bei uns – abgeteilt wird nur "
                       "ein freies.", code="split", field="piece")
    try:
        amount = _content(quantity if quantity not in (None, "") else "0")
    except Invalid as e:
        raise Invalid(str(e.detail).replace("Der Inhalt je Stück", "Die Menge"), field="quantity") from None
    if amount >= s.rest:
        raise Invalid(f"Abgeteilt wird weniger als der Rest ({s.rest.normalize():f} {_unit(db, found)}).",
                      field="quantity")
    child = Piece(object_id=objects.next_object_id(db, "piece"), article_object_id=found.article_object_id,
                  version_n=found.version_n, content=amount, lot=found.lot, origin=dp.SPLIT,
                  company_object_id=found.company_object_id, party_object_id=found.party_object_id,
                  parent_id=found.id, reason=f"Abgeteilt von {objects.obj_nr(found.object_id)}", created_by=actor.id)
    db.add(child)
    db.flush()
    db.add(PieceMove(piece_id=child.id, holder_object_id=s.holder, scanned=False, created_by=actor.id))
    theirs = piece_owner.at(db, [found.id]).get(found.id)
    if theirs is not None:                                 # ab heute hat der Teil seine eigene Geschichte
        piece_owner.write(db, actor, child, theirs)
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
        if _latest_marks(db, [held.id]).get(held.id) == "scrapped":
            raise Invalid(f"Das Stück {objects.obj_nr(object_id)} ist verschrottet – darin liegt nichts mehr.",
                          field="holder")
    return node.holder


def _scrapped(db: Session, found: Piece) -> None:
    if _latest_marks(db, [found.id]).get(found.id) == "scrapped":
        raise Conflict("Das Stück ist verschrottet – an ihm geschieht nichts mehr.", code="scrapped")


def outside(db: Session, holder: int) -> bool:
    """Liegt dieser Halter ausserhalb – endet seine Kette bei jemand anderem?"""
    return dp.outside(_chain(_nodes(db, {holder}), holder))


def _leaving(db: Session, found: Piece, holder: int) -> Optional[str]:
    """►► **Was im Auftrag noch offen ist, wenn das Stück jetzt zu dessen Kunden geht** – das Schloss, sonst der erste
    offene Schritt. ``None``: es geht nicht zu ihm (oder zu seiner Firma), steckt in keinem Auftrag, oder nichts ist
    offen. ◄◄"""
    from . import finish, steps
    running = _running(db, [found.id]).get(found.id)
    chain = _chain(_nodes(db, {holder}), holder)
    if running is None or not dp.outside(chain):
        return None
    order = db.get(Order, running.order_id)
    firm = db.query(UserProfile.company_object_id).filter(UserProfile.object_id == order.party_object_id).scalar()
    if not {h.object_id for h in chain} & {order.party_object_id, firm}:
        return None
    got = steps.load(db, order)
    return finish.lock_of(db, order) or dfin.open_step(got.steps, got.prog, found.id)


def move_by_hand(db: Session, actor: UserProfile, found: Piece, holder: int, *, scanned: bool = False,
                 reason: Any = None) -> Piece:
    """**«Umlagern»** – wie ``move``; zum Kunden seines Auftrags, obwohl Arbeit oder Geld offen ist, nur mit Grund."""
    why = _reason(reason) if str(reason or "").strip() else None
    _target(db, holder)
    dp.assert_leave(_leaving(db, found, holder), why)
    return move(db, actor, found, holder, scanned, why)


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


def _mark(db: Session, actor: UserProfile, found: Piece, kind: str, reason: Any) -> Piece:
    why = _reason(reason)
    locks.xact(db, locks.PIECE, found.article_object_id)
    problem = dp.mark_problem(_latest_marks(db, [found.id]).get(found.id), kind)
    if problem is not None:
        raise Conflict(problem, code="mark")
    db.add(PieceMark(piece_id=found.id, kind=kind, reason=why, created_by=actor.id))
    db.flush()
    return found


def block(db: Session, actor: UserProfile, found: Piece, reason: Any) -> Piece:
    return _mark(db, actor, found, "blocked", reason)


def unblock(db: Session, actor: UserProfile, found: Piece, reason: Any) -> Piece:
    """Die Sperre aufheben – mit Grund; bei einem sicherheitsrelevanten Artikel die zweite Person (``piece_release``)."""
    from . import piece_release
    piece_release.require(db, actor, found, "reason")
    _mark(db, actor, found, "released", reason)
    return found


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
    if doc.deleted_at is not None:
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
    if _latest_marks(db, [found.id]).get(found.id) == "scrapped":
        return "Das Stück ist verschrottet."
    checker = checker_of(db, found)
    value = costs(db, [found])[found.id]
    paper = paper_state(db, found, checker.object_id if checker else None)
    return gates.check("T12", value, checker.display_name if checker else None,
                       bool(checker and checker.object_id == actor.object_id), paper)


def scrap(db: Session, actor: UserProfile, found: Piece, reason: Any) -> Piece:
    """►►► **Verschrotten** – endgültig (R7); ab CHF 500 oder ohne Preis nur mit dem unterschriebenen Auftrag der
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
    running = _running(db, [found.id]).get(found.id)
    if running is not None:
        running.released_at, running.released_by = clock.utcnow(), actor.id
    return _mark(db, actor, found, "scrapped", why)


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
    einer gesperrten Fassung nie (T10, E13). ``check_version=False``: es kommt nur zurück (Schluss zurückgenommen,
    Ausbau) – dann wird die Fassung nicht gefragt, und eine Sperre bleibt, wie sie ist. ◄◄"""
    if order.loop_to is not None:
        raise Conflict("Eine Mietperiode trägt nur Zeitraum und Rechnung – ein Stück greift ein eigener Auftrag, der "
                       "zum Mietvertrag gehört.", code="loop", field="piece")
    locks.xact(db, locks.PIECE, found.article_object_id)
    _scrapped(db, found)
    if check_version:
        from . import finish
        finish.require_version(db, found)
    running = _running(db, [found.id]).get(found.id)
    if running is not None:
        other = db.get(Order, running.order_id)
        raise Conflict(f"Das Stück steckt schon im Auftrag {objects.obj_nr(other.object_id)}.", code="running",
                       field="piece")
    why = str(reason or "").strip() or None
    if check_version and _latest_marks(db, [found.id]).get(found.id) == "blocked":
        from . import piece_release
        piece_release.require(db, actor, found, "piece")
        if why is None:
            raise Invalid("Das Stück ist gesperrt – wer es greift, nennt den Grund.", field="reason")
        db.add(PieceMark(piece_id=found.id, kind="released", created_by=actor.id,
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
    """Ein Stück aus dem Auftrag nehmen (es ist wieder frei, wenn nichts anderes es hält)."""
    row = db.query(OrderPiece).filter(OrderPiece.order_id == order.id, OrderPiece.piece_id == found.id,
                                      OrderPiece.released_at.is_(None)).one_or_none()
    if row is None:
        raise NotFound(f"Das Stück {objects.obj_nr(found.object_id)} steckt nicht in diesem Auftrag.", field="piece")
    row.released_at, row.released_by = clock.utcnow(), actor.id
    db.flush()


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
    """Liegt ein Stück bei dieser Person (sie hält es direkt, es ist nicht verschrottet)? – für «Rückgabe»."""
    return bool(db.execute(text(
        "SELECT 1 FROM (SELECT DISTINCT ON (piece_id) piece_id, holder_object_id FROM piece_moves "
        "ORDER BY piece_id, id DESC) m WHERE m.holder_object_id = :p AND NOT EXISTS (SELECT 1 FROM piece_marks k "
        "WHERE k.piece_id = m.piece_id AND k.kind = 'scrapped') LIMIT 1"), {"p": person}).first())


#: Was den Bestand seit dem letzten Eingang minderte (gegriffen · verbraucht · gesperrt oder verschrottet), das Jüngste
#: zuerst, dazu als ``floor`` der letzte Eingang bzw. die letzte Änderung des Mindestbestands.
_SHRANK = text("""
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
  SELECT m.created_at, p.content FROM piece_marks m JOIN pieces p ON p.id = m.piece_id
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
