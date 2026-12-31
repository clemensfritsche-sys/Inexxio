"""►►► **Womit – EINE Stelle** (Neubau E12; R11, R16, R18, R39, R40, R72). ◄◄◄

Ein Schritt nennt, womit er gemacht wird (``domain/uses``). Beim «erledigt» wird je Eintrag die **Quelle gescannt**
(Inhaber 21.12.2026: Material immer mit Scan, ohne Scan nur mit Grund; ein Betriebsmittel ist vorbelegt, wenn es
nur eines gibt – der Scan freiwillig):

* **Material** – aus den genannten Stücken wird der Reihe nach genommen, jedes höchstens bis zu seinem Rest (R11).
  Eine Quelle ist frei bei uns oder in diesem Auftrag gegriffen (so auch Material des Kunden), nie ein
  Betriebsmittel, nie gesperrt, verschrottet oder aufgebraucht. Reicht es nicht, geht «erledigt» nicht – der Satz
  ist die Zeile «gebraucht | frei | fehlt» (R39). Welche Stücke der Server vorschlägt: die ältesten zuerst (R40,
  ``suggest``).
* **Betriebsmittel** – genau ein Stück wird belegt, nie verbraucht (R18), und keines, dessen Prüfung abgelaufen ist
  (``deadlines.expired``; ohne Papier mit «gültig bis» gilt nichts als abgelaufen).

Gespeichert wird je Quelle eine Zeile ``step_uses`` am «erledigt» (append-only); wird es zurückgenommen, gilt sie
nicht mehr – der Rest ist abgeleitet (``pieces.taken``). «Steckt in» und «enthält» sind dieselben Zeilen von beiden
Seiten.

Fehlt Material, nennt die Abweisung zuerst den Eingang der offenen Bestellung, sonst «gefunden» (``absent``).

**Verrechnen** (R16, Expertenrunde 21.12.2026): ``domain/uses.direction`` und ``asks``. Unser Material in einem Stück
des Kunden hält bei «Rechnung am Schluss» die Rechnung, bis jede Entnahme entschieden ist (``halt_problem``);
Material des Kunden in unserem Stück ist immer eine Aufgabe ``material:<Auftrag>`` (Büro). Entschieden wird je
Entnahme genau einmal (``order_deviations.use_id``): eine Position (``bill``) oder im Preis (``included``).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Iterable, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import competences, money, policy, words
from ..domain import currency as cur
from ..domain import piece as dp
from ..domain import steps as ds
from ..domain import template as tpl
from ..domain import uses as du
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import Article, Order, OrderDeviation, Piece, StepFact, StepUse, UserProfile
from . import articles, deadlines, objects, pieces, tasks

#: Der Schlüssel der Aufgabe «Material des Kunden entscheiden» – je Auftrag EINE.
KEY = "material:{order}"
#: Die Stelle am Auftrag (``data-todo``).
PART = "material"


# ─── Die Artikel des «Womit» ────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Kind:
    """Ein Artikel, wie «Womit» ihn braucht: Betriebsmittel oder Material, Einheit, Name."""

    asset: bool
    unit: str
    name: str


def kinds(db: Session, nrs: set[int]) -> dict[int, Optional[Kind]]:
    """Je Artikelnummer die gültige Fassung als ``Kind`` – ``None``: kein Artikel oder keine gültige Fassung."""
    out: dict[int, Optional[Kind]] = {}
    found = {a.object_id: a for a in db.query(Article).filter(Article.object_id.in_(list(nrs)))} if nrs else {}
    for nr in nrs:
        art = found.get(nr)
        v = articles.valid(db, art) if art is not None else None
        content = dict(v.content or {}) if v is not None else {}
        out[nr] = Kind(bool(content.get("asset")), str(content.get("unit") or ""), v.name or "") if v else None
    return out


def release_problem(db: Session, content: dict[str, Any]) -> Optional[tuple[str, str]]:
    """Passt jedes «Womit» einer Vorlage zu seinem Artikel? (Feld, Satz) – sonst ``None``."""
    steps = tpl.steps(content)
    nrs = {u["article"] for s in steps for u in s.get("uses") or []}
    if not nrs:
        return None
    found = kinds(db, nrs)
    return du.release_problem(steps, {nr: (k.asset if k else None) for nr, k in found.items()})


def assert_release(db: Session, content: dict[str, Any]) -> None:
    why = release_problem(db, content)
    if why:
        raise Invalid(why[1], field=why[0])


# ─── Die Quellen ────────────────────────────────────────────────────────────────────────────────────

def _source_problem(s: pieces.Seen, order: Order, article: int, asset: bool) -> Optional[str]:
    """Warum ein Stück keine Quelle sein kann – ``None``, wenn es eine ist."""
    nr = objects.obj_nr(s.piece.object_id)
    if s.piece.article_object_id != article:
        return f"Das Stück {nr} ist kein Stück des Artikels {objects.obj_nr(article)}."
    if s.facts.asset != asset:
        return (f"Das Stück {nr} ist ein Betriebsmittel – es wird belegt, nie verbraucht." if s.facts.asset
                else f"Das Stück {nr} ist Material, kein Betriebsmittel.")
    if s.state in (*dp.GONE, "blocked", "used"):
        return f"Das Stück {nr}: {dp.STATES[s.state]}." if s.state == "void" else f"Das Stück {nr} ist {dp.STATES[s.state]}."
    if asset:
        return None if dp.owned_by_us(s.piece.origin, s.facts.sold) else f"Das Stück {nr} gehört nicht uns."
    mine = s.order is not None and s.order.order_id == order.id
    if not (s.free or mine):
        return f"Das Stück {nr} ist {dp.STATES[s.state]} – Material kommt von frei bei uns oder aus diesem Auftrag."
    return None


def candidates(db: Session, order: Order, article: int) -> list[pieces.Seen]:
    """►► **Woraus genommen werden kann** – Material des Artikels mit Rest, frei bei uns oder in diesem Auftrag
    gegriffen; die ältesten zuerst (R40). Ein Betriebsmittel ist nie darunter (R18), ein Stück einer gesperrten
    Fassung auch nicht (T10 wiese es ab). ◄◄"""
    rows = db.query(Piece).filter(Piece.article_object_id == article).order_by(Piece.id).all()
    seen, locked = pieces.facts_of(db, rows), pieces.version_locked(db, rows)
    return [seen[p.id] for p in rows if seen[p.id].rest > 0 and p.id not in locked
            and _source_problem(seen[p.id], order, article, asset=False) is None]


def suggest(found: list[pieces.Seen], need: Decimal) -> list[pieces.Seen]:
    """Die Stücke, die der Server vorschlägt: die ältesten, bis die Menge gedeckt ist."""
    out, left = [], need
    for s in found:
        if left <= 0:
            break
        out.append(s)
        left -= s.rest
    return out


def _pieces(db: Session, nrs: list[int], at: str) -> list[Piece]:
    if len(set(nrs)) != len(nrs):
        raise Invalid("Ein Stück steht zweimal da.", field=f"{at}.pieces")
    rows = {p.object_id: p for p in db.query(Piece).filter(Piece.object_id.in_(nrs))} if nrs else {}
    for nr in nrs:
        if nr not in rows:
            raise Invalid(f"Ein Stück «{objects.obj_nr(nr)}» gibt es nicht.", field=f"{at}.pieces")
    return [rows[nr] for nr in nrs]


def _given(raw: Optional[list[Any]], count: int) -> dict[int, Any]:
    out: dict[int, Any] = {}
    for k, g in enumerate(raw or []):
        if g.use in out:
            raise Invalid(f"«Womit» {g.use + 1} steht zweimal da.", field=f"uses.{k}.use")
        if g.use >= count:
            raise Invalid(f"Diesen Eintrag «Womit» ({g.use + 1}) hat der Schritt nicht.", field=f"uses.{k}.use")
        out[g.use] = g
    return out


def _need(use: dict[str, Any], g: Any, rework: bool, at: str, label: str) -> Decimal:
    """Wie viel dieses Mal genommen wird: beim ersten Mal die Menge der Vorlage, bei Nacharbeit die angegebene."""
    from ..domain.number import decimal as parse_decimal
    given = str(g.quantity or "").strip()
    if not rework:
        if given:
            raise Invalid(f"{label}: Die Menge steht in der Vorlage. Eine eigene gibt es nur bei Nacharbeit.", field=f"{at}.quantity")
        return Decimal(use["quantity"])
    try:
        amount = parse_decimal(given)
    except ValueError as exc:
        raise Invalid(str(exc), field=f"{at}.quantity") from exc
    if amount is None or amount <= 0 or amount != amount.quantize(Decimal("0.001")):
        raise Invalid(f"{label}: Das Material vom ersten Mal ist schon verbaut. Wie viel kam jetzt dazu?", field=f"{at}.quantity")
    return amount


def prepare(db: Session, order: Order, step: dict[str, Any], unit: Optional[Piece],
            raw: Optional[list[Any]], rework: bool = False) -> list[StepUse]:
    """►►► **Die Entnahmen eines «erledigt» prüfen** – noch nichts gespeichert (R11, R18, R39). ◄◄◄ Bei Nacharbeit (R32)
    steckt das Material schon darin: genommen wird nur, was jemand zusätzlich angibt; ein Betriebsmittel wird wieder belegt."""
    planned = step.get("uses") or []
    given = _given(raw, len(planned))
    found = kinds(db, {u["article"] for u in planned})
    out: list[StepUse] = []
    for j, use in enumerate(planned):
        at, label = f"uses.{j}", f"Womit {j + 1}"
        kind = found.get(use["article"])
        if kind is None:
            raise Invalid(f"{label}: den Artikel {objects.obj_nr(use['article'])} gibt es nicht mehr gültig.",
                          field=at)
        g = given.get(j)
        if rework and not kind.asset and (g is None or not g.pieces and not str(g.quantity or "").strip()):
            continue
        if g is None or not g.pieces:
            if not kind.asset and not candidates(db, order, use["article"]):
                raise Invalid(f"{label} «{kind.name}»: nichts frei. {absent(db, use['article'], kind)}", field=f"{at}.pieces")
            raise Invalid(f"{label} «{kind.name}»: welches Stück? Bitte scannen.", field=f"{at}.pieces")
        reason = (g.reason or "").strip() or None
        if not g.scanned and reason is None and not kind.asset:
            raise Invalid(f"{label} «{kind.name}»: ohne Scan nur mit Grund.", field=f"{at}.reason")
        rows = _pieces(db, list(g.pieces), at)
        if unit is not None and any(p.id == unit.id for p in rows):
            raise Invalid(f"{label}: das Stück selbst ist keine Quelle.", field=f"{at}.pieces")
        seen = pieces.facts_of(db, rows)
        for p in rows:
            why = _source_problem(seen[p.id], order, use["article"], kind.asset)
            if why:
                raise Invalid(f"{label}: {why}", field=f"{at}.pieces")
        common = dict(order_id=order.id, use=j, scanned=bool(g.scanned), reason=reason)
        if kind.asset:
            if str(g.quantity or "").strip():
                raise Invalid(f"{label} «{kind.name}»: Ein Betriebsmittel wird belegt, nicht verbraucht. Es hat keine Menge.",
                              field=f"{at}.quantity")
            if len(rows) != 1:
                raise Invalid(f"{label} «{kind.name}»: genau ein Stück wird belegt.", field=f"{at}.pieces")
            if why := deadlines.expired_problem(db, rows[0].object_id):
                raise Invalid(f"{label} «{kind.name}»: {why}", field=f"{at}.pieces")
            out.append(StepUse(piece_id=rows[0].id, quantity=None, **common))
            continue
        out += [StepUse(piece_id=pid, quantity=q, **common)
                for pid, q in _take(db, order, j, kind, _need(use, g, rework, at, f"{label} «{kind.name}»"), rows, seen)]
    return out


def absent(db: Session, article: int, kind: Kind) -> str:
    """►► **Was zuerst zu tun ist, wenn das System nichts mehr frei hat** ◄◄ – ist der Artikel bestellt, der Eingang dieser
    Bestellung: als «gefunden» erfasst, käme dieselbe Ware mit der Lieferung ein zweites Mal herein."""
    from . import leadtime
    open_ = [] if kind.asset else leadtime.delivery(db, article)[1]
    if open_:
        rest = money.qty_text(sum((Decimal(o.quantity) for o in open_), Decimal(0)))
        return (f"Bestellt sind noch {rest} {kind.unit}: Ist die Lieferung da, zuerst am Artikel ihren Eingang «Vom Lieferanten» "
                "erfassen.")
    return f"Ist {'eines' if kind.asset else 'Material'} da, zuerst am Artikel als Eingang «gefunden» erfassen."


def _take(db: Session, order: Order, j: int, kind: Kind, need: Decimal, rows: list[Piece],
          seen: dict[int, pieces.Seen]) -> list[tuple[int, Decimal]]:
    """Aus den gescannten Stücken nehmen – reicht es nicht, die Zeile statt eines Zustands (R39)."""
    at, label = f"uses.{j}", f"Womit {j + 1} «{kind.name}»"
    takes, missing = du.allocate(need, [(p.id, seen[p.id].rest) for p in rows])
    if missing > 0:
        scanned = sum((seen[p.id].rest for p in rows), Decimal(0))
        others = sum((s.rest for s in candidates(db, order, rows[0].article_object_id)
                      if s.piece.id not in seen), Decimal(0))
        if scanned + others >= need:
            raise Invalid(f"{label}: {du.need_line(need, scanned, kind.unit)} – ein weiteres Stück scannen.",
                          field=at)
        raise Invalid(f"{label}: {du.need_line(need, scanned + others, kind.unit)}. "
                      f"{absent(db, rows[0].article_object_id, kind)}", field=at)
    used = {pid for pid, _ in takes}
    for p in rows:
        if p.id not in used:
            raise Invalid(f"{label}: das Stück {objects.obj_nr(p.object_id)} wird nicht gebraucht – es reicht schon.",
                          field=f"{at}.pieces")
    from ..domain import gates
    from ..domain.errors import Conflict
    from . import finish
    for p in rows:
        stop = gates.check("T10", *finish.version_args(db, p))
        if stop:
            raise Conflict(f"{label}: {stop}", code="gate_T10", field=f"{at}.pieces")
    return takes


def write(db: Session, rows: list[StepUse], fact: StepFact, actor: UserProfile) -> None:
    for r in rows:
        r.fact_id = fact.id
        r.created_by = actor.id
        db.add(r)
    if rows:
        db.flush()


# ─── Lesen ──────────────────────────────────────────────────────────────────────────────────────────

_LIVE = "NOT EXISTS (SELECT 1 FROM step_facts x WHERE x.undoes_id = step_uses.fact_id)"


def live(db: Session, order_ids: list[int]) -> dict[int, list[StepUse]]:
    """Die Entnahmen je Auftrag, die gelten (ihr «erledigt» ist nicht zurückgenommen)."""
    out: dict[int, list[StepUse]] = {i: [] for i in order_ids}
    if order_ids:
        for u in (db.query(StepUse).filter(StepUse.order_id.in_(order_ids), text(_LIVE)).order_by(StepUse.id)):
            out[u.order_id].append(u)
    return out


def of_fact(db: Session, fact_id: int) -> list[StepUse]:
    return db.query(StepUse).filter(StepUse.fact_id == fact_id).order_by(StepUse.id).all()


@dataclass(frozen=True)
class Open:
    """Eine Entnahme, über die entschieden wird (R16) – mit Richtung und Entscheid (``None``: offen)."""

    use: StepUse
    way: str
    decision: Optional[OrderDeviation]


def billing_of(db: Session, order: Order) -> Optional[str]:
    from . import steps
    v = steps.effective(db, order)
    return tpl.billing(dict(v.content or {})) if v is not None else None


def to_decide(db: Session, order: Order, rows: Optional[list[StepUse]] = None) -> list[Open]:
    """►► **Die Entnahmen, über die entschieden wird** – Eigentum wechselt, und die Verrechnung fragt (``asks``). ◄◄"""
    rows = live(db, [order.id])[order.id] if rows is None else rows
    rows = [u for u in rows if u.quantity is not None]
    if not rows:
        return []
    billing = billing_of(db, order)
    ids = {u.piece_id for u in rows} | {f.piece_id for f in db.query(StepFact).filter(
        StepFact.id.in_({u.fact_id for u in rows})) if f.piece_id}
    by_id = {p.id: p for p in db.query(Piece).filter(Piece.id.in_(ids))}
    carrier = {f.id: f.piece_id for f in db.query(StepFact).filter(StepFact.id.in_({u.fact_id for u in rows}))}
    decisions = {d.use_id: d for d in db.query(OrderDeviation).filter(
        OrderDeviation.use_id.in_([u.id for u in rows]))}
    owner = pieces.ours(db, by_id.values())
    out: list[Open] = []
    for u in rows:
        held = by_id.get(carrier.get(u.fact_id)) if carrier.get(u.fact_id) else None
        way = du.direction(owner[u.piece_id], owner[held.id] if held is not None else False)
        if way and du.asks(way, billing):
            out.append(Open(u, way, decisions.get(u.id)))
    return out


def halt_problem(db: Session, order: Order) -> Optional[str]:
    """►► **Die Rechnung am Schluss hält**, solange unser Material in einem Stück des Kunden nicht entschieden ist
    (R16, «Rechnung am Schluss»). ◄◄"""
    if billing_of(db, order) != "at_end":
        return None
    found = [o for o in to_decide(db, order) if o.way == du.TO_CUSTOMER and o.decision is None]
    n = len(found)
    if not n:
        return None
    from . import steps
    rows = steps.load(db, order).steps
    at = {f.id: f.step for f in db.query(StepFact).filter(StepFact.id.in_({o.use.fact_id for o in found}))}
    where = " und ".join(f"«{rows[s - 1].get('what')}»" for s in sorted(set(at.values())) if s <= len(rows))
    return (f"{'Eine Entnahme' if n == 1 else f'{n} Entnahmen'} unseres Materials beim Kunden "
            f"{'ist' if n == 1 else 'sind'} noch nicht entschieden – verrechnen oder im Preis enthalten"
            f"{f' (bei {where})' if where else ''}.")


def value_of(db: Session, u: StepUse) -> Optional[Decimal]:
    """Der Einstand der Entnahme in CHF (R72): Einstand des Stücks × Menge ÷ Inhalt – ohne Preis ``None``."""
    p = db.get(Piece, u.piece_id)
    cost = pieces.costs(db, [p])[p.id]
    if cost is None or not p.content or u.quantity is None:
        return None
    return cur.round_to(cost * u.quantity / p.content, money.HOME_CURRENCY)


# ─── Entscheiden (R16) ──────────────────────────────────────────────────────────────────────────────

def _open(db: Session, order: Order, use_id: int) -> Open:
    found = next((o for o in to_decide(db, order) if o.use.id == use_id), None)
    if found is None:
        raise NotFound("Diese Entnahme gibt es an diesem Auftrag nicht zu entscheiden.", field="use")
    if found.decision is not None:
        raise Conflict("Über diese Entnahme ist schon entschieden.", code="decided")
    return found


def bill(db: Session, actor: UserProfile, order: Order, use_id: int, data: Any) -> OrderDeviation:
    """►► **Verrechnen bzw. Anrechnen** – eine Position am Auftrag (``money.add_line``): unser Material beim Kunden
    mit Preis, Material des Kunden in unserem Stück als Abzug (Minus). Genau einmal je Entnahme. ◄◄"""
    from ..domain.number import decimal as parse_decimal
    from ..schemas.money import LineIn
    from . import money
    policy.require(actor, "money.payment")
    locks.xact(db, locks.STEP, order.object_id)
    found = _open(db, order, use_id)
    try:
        price = parse_decimal(data.price)
    except ValueError as exc:
        raise Invalid(str(exc), field="price") from exc
    if price is None or price == 0:
        raise Invalid("Ein Preis – ohne Preis ist es «im Preis enthalten».", field="price")
    if found.way == du.TO_CUSTOMER and price < 0:
        raise Invalid("Verrechnen heisst ein Preis über 0.", field="price")
    if found.way == du.FROM_CUSTOMER and price > 0:
        raise Invalid("Anrechnen ist ein Abzug – der Preis mit Minus («-12.50»).", field="price")
    line = money.add_line(db, order.object_id, LineIn(kind="goods", text=data.text, quantity=data.quantity,
                                                      unit=data.unit, price=data.price))
    row = OrderDeviation(order_id=order.id, kind="bill", use_id=found.use.id, voucher_line_id=line.id,
                         created_by=actor.id)
    db.add(row)
    db.flush()
    return row


def include(db: Session, actor: UserProfile, order: Order, use_ids: list[int]) -> list[OrderDeviation]:
    """►► **Im Preis enthalten** bzw. **beigestellt** – je Entnahme genau einmal, auch alle zugleich. ◄◄"""
    policy.require(actor, "money.payment")
    locks.xact(db, locks.STEP, order.object_id)
    if not use_ids:
        raise Invalid("Welche Entnahmen?", field="uses")
    if len(set(use_ids)) != len(use_ids):
        raise Invalid("Eine Entnahme steht zweimal da.", field="uses")
    found = [_open(db, order, i) for i in use_ids]
    rows = [OrderDeviation(order_id=order.id, kind="included", use_id=o.use.id, created_by=actor.id) for o in found]
    db.add_all(rows)
    db.flush()
    return rows


def undo_problem(db: Session, fact_id: int) -> Optional[str]:
    """Ein «erledigt», dessen Entnahme schon entschieden ist, wird nicht zurückgenommen – erst die Position weg."""
    ids = [u.id for u in of_fact(db, fact_id)]
    if ids and db.query(OrderDeviation.id).filter(OrderDeviation.use_id.in_(ids)).first() is not None:
        return ("Über das Material dieses Eintrags ist schon entschieden (verrechnet oder im Preis) – zurücknehmen "
                "geht nicht mehr.")
    return None


def shared(db: Session, order: Order, facts: Iterable[Any]) -> set[int]:
    """►► **Die «erledigt», deren Material im Ganzen UND in seinem Teil steckt** (danach abgeteilt, ``steps.split``). ◄◄ Verbucht ist
    es am Ganzen. Nähme man eines zurück, käme es für beide ans Lager, oder der Teil nähme es ein zweites Mal: sie bleiben."""
    first: dict[tuple[int, int], int] = {}
    for f in sorted(ds.live(facts), key=lambda f: f.id):
        if f.kind == ds.DONE and f.piece is not None:
            first.setdefault((f.piece, f.step), f.id)
    up = dict(db.query(Piece.id, Piece.parent_id).filter(Piece.id.in_({p for p, _ in first}), Piece.parent_id.isnot(None)).all()) \
        if first else {}
    took = {u.fact_id for u in live(db, [order.id])[order.id] if u.quantity is not None} if up else set()
    out: set[int] = set()
    for (piece, n), fact in first.items():
        path, at = [fact], piece
        while path[-1] not in took and (up.get(at), n) in first:
            at = up[at]
            path.append(first[(at, n)])
        if len(path) > 1 and path[-1] in took:
            out.update(path)
    return out


# ─── «Steckt in» und «enthält» ──────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Link:
    """Eine Entnahme von einer Seite gesehen: das andere Stück (oder ``None`` am Auftrag), Menge, Auftrag."""

    piece: Optional[int]       # Objektnummer
    #: Wie viel noch darin steckt (E14: ohne das wieder Ausgebaute).
    quantity: Optional[Decimal]
    order: int                 # Objektnummer des Auftrags
    use: StepUse


def _links(db: Session, rows: list[StepUse], other: dict[int, Optional[int]]) -> list[Link]:
    from . import removals
    orders = {o.id: o.object_id for o in db.query(Order).filter(Order.id.in_({u.order_id for u in rows}))}
    out = removals.gone(db, [u.id for u in rows])
    left = {u.id: u.quantity if u.quantity is None else u.quantity - out.get(u.id, Decimal(0)) for u in rows}
    return [Link(other.get(u.id), left[u.id], orders[u.order_id], u) for u in rows
            if left[u.id] is None or left[u.id] > 0]


def inside(db: Session, piece_ids: list[int]) -> list[Link]:
    """►► **Steckt in** – wohin aus diesen Stücken genommen wurde (der Träger, sonst der Auftrag); auch für ein ganzes
    Los. Ein Betriebsmittel steckt nirgends, es war belegt. ◄◄"""
    if not piece_ids:
        return []
    rows = (db.query(StepUse).filter(StepUse.piece_id.in_(piece_ids), StepUse.quantity.isnot(None), text(_LIVE))
            .order_by(StepUse.id).all())
    facts = {f.id: f.piece_id for f in db.query(StepFact).filter(StepFact.id.in_({u.fact_id for u in rows}))}
    carriers = {p.id: p.object_id for p in db.query(Piece).filter(Piece.id.in_({v for v in facts.values() if v}))}
    return _links(db, rows, {u.id: carriers.get(facts.get(u.fact_id)) for u in rows})


def contains(db: Session, piece: Piece) -> list[Link]:
    """►► **Enthält** – was in dieses Stück verbaut wurde (und welches Betriebsmittel dabei belegt war). ◄◄"""
    facts = [f.id for f in db.query(StepFact).filter(StepFact.piece_id == piece.id, StepFact.kind == "done")]
    rows = (db.query(StepUse).filter(StepUse.fact_id.in_(facts), text(_LIVE)).order_by(StepUse.id).all()
            if facts else [])
    sources = {p.id: p.object_id for p in db.query(Piece).filter(Piece.id.in_({u.piece_id for u in rows}))}
    return _links(db, rows, {u.id: sources[u.piece_id] for u in rows})


def lot_pieces(db: Session, piece: Piece) -> list[Piece]:
    """Die Stücke desselben Loses (gleicher Artikel, gleiches Los) – ohne Los nur das Stück selbst."""
    if not piece.lot:
        return [piece]
    return (db.query(Piece).filter(Piece.article_object_id == piece.article_object_id, Piece.lot == piece.lot)
            .order_by(Piece.id).all())


# ─── Für die Ansicht ────────────────────────────────────────────────────────────────────────────────

def assets_of(db: Session, article: int) -> list[pieces.Seen]:
    """Die Stücke eines Betriebsmittels, die belegt werden können – unsere, nicht gesperrt oder verschrottet."""
    rows = db.query(Piece).filter(Piece.article_object_id == article).order_by(Piece.id).all()
    seen = pieces.facts_of(db, rows)
    return [seen[p.id] for p in rows if seen[p.id].facts.asset and seen[p.id].state not in (*dp.GONE, "blocked")
            and dp.owned_by_us(p.origin, seen[p.id].facts.sold)]


def plans(db: Session, order: Order, step: dict[str, Any], todo: int, needs: int) -> list[Any]:
    """►► **«Womit» am Schritt** – je Eintrag die Menge je Stück, die Zeile «gebraucht | frei | fehlt» (R39) für die
    ``needs`` Einheiten, die ihr Material noch nicht haben (Nacharbeit hat es), und die Stücke, die der Server für die nächste
    vorschlägt (R40). Ist nichts mehr zu tun (``todo``), wird nichts gesucht und keine Zeile gesagt. ◄◄"""
    from ..schemas.step import SourceOut, UsePlanOut
    planned = step.get("uses") or []
    found = kinds(db, {u["article"] for u in planned})
    out = []
    for j, u in enumerate(planned):
        kind = found.get(u["article"]) or Kind(False, "", "")
        pool = (assets_of(db, u["article"]) if kind.asset else candidates(db, order, u["article"])) if todo else []
        names = _holder_names(db, pool)
        hint = absent(db, u["article"], kind) if todo and not pool else None
        if kind.asset:
            over = deadlines.expired(db, [s.piece.object_id for s in pool]) if pool else {}
            pool = sorted(pool, key=lambda s: s.piece.object_id in over)       # was abgelaufen ist, steht hinten und sagt es
            good = len(pool) - len(over)
            line = f"{good} zum Belegen" if todo else ""
            out.append(UsePlanOut(j=j, article=u["article"], name=kind.name, unit=kind.unit, asset=True,
                                  free=Decimal(good), line=line, missing=bool(todo) and not good, absent=hint,
                                  suggest=[SourceOut(object_id=s.piece.object_id, lot=s.piece.lot,
                                                     where=_place(names.get(s.holder), over.get(s.piece.object_id)))
                                           for s in pool[:20]]))
            continue
        need = Decimal(u["quantity"])
        free = sum((s.rest for s in pool), Decimal(0))
        out.append(UsePlanOut(j=j, article=u["article"], name=kind.name, unit=kind.unit, asset=False, quantity=need,
                              free=free, line=du.need_line(need * needs, free, kind.unit) if needs else "",
                              missing=free < need * needs, absent=hint,
                              suggest=[SourceOut(object_id=s.piece.object_id, rest=s.rest, lot=s.piece.lot,
                                                 where=names.get(s.holder)) for s in suggest(pool, need)]))
    return out


def _place(where: Optional[str], over: Any) -> Optional[str]:
    """Wo ein Betriebsmittel ist – und seit wann seine Prüfung abgelaufen ist."""
    return words.joined([where, f"abgelaufen seit {clock.day(over.until)}" if over is not None else None]) or None


def _holder_names(db: Session, pool: list[pieces.Seen]) -> dict[int, str]:
    from . import record_labels
    ids = [s.holder for s in pool if s.holder]
    return {i: r.name for i, r in record_labels.labels(db, ids).items()} if ids else {}


def fact_uses(db: Session, facts: list[StepFact], steps: list[dict[str, Any]]) -> dict[int, list[Any]]:
    """Je «erledigt» seine Entnahmen – fürs Protokoll."""
    from ..schemas.step import FactUseOut
    rows = (db.query(StepUse).filter(StepUse.fact_id.in_([f.id for f in facts])).order_by(StepUse.id).all()
            if facts else [])
    if not rows:
        return {}
    step_of = {f.id: f.step for f in facts}
    nrs = {p.id: p.object_id for p in db.query(Piece).filter(Piece.id.in_({u.piece_id for u in rows}))}
    arts = {u["article"] for s in steps for u in s.get("uses") or []}
    found = kinds(db, arts)
    out: dict[int, list[Any]] = {}
    for u in rows:
        n = step_of[u.fact_id]
        planned = (steps[n - 1].get("uses") or []) if n <= len(steps) else []
        kind = found.get(planned[u.use]["article"]) if u.use < len(planned) else None
        out.setdefault(u.fact_id, []).append(FactUseOut(
            id=u.id, use=u.use, piece=nrs[u.piece_id], quantity=u.quantity, unit=kind.unit if kind else "",
            name=kind.name if kind else "", scanned=u.scanned, reason=u.reason))
    return out


def material(db: Session, actor: UserProfile, order: Order) -> list[Any]:
    """►► **Die Entnahmen mit Eigentumswechsel** (R16) – je mit Wert (R72), Entscheid und ob ich entscheiden darf. ◄◄"""
    from ..models import VoucherLine
    from ..schemas.step import MaterialOut
    found = to_decide(db, order)
    if not found:
        return []
    facts = {f.id: f for f in db.query(StepFact).filter(StepFact.id.in_({o.use.fact_id for o in found}))}
    nrs = {p.id: p for p in db.query(Piece).filter(
        Piece.id.in_({o.use.piece_id for o in found} | {f.piece_id for f in facts.values() if f.piece_id}))}
    kind = kinds(db, {nrs[o.use.piece_id].article_object_id for o in found})
    may = policy.may(actor, "money.payment")
    out = []
    for o in reversed(found):
        src, fact = nrs[o.use.piece_id], facts[o.use.fact_id]
        k = kind.get(src.article_object_id)
        line = db.get(VoucherLine, o.decision.voucher_line_id) if o.decision and o.decision.voucher_line_id else None
        out.append(MaterialOut(
            id=o.use.id, step=fact.step, source=src.object_id, name=k.name if k else "", quantity=o.use.quantity,
            unit=k.unit if k else "", carrier=nrs[fact.piece_id].object_id if fact.piece_id else None, way=o.way,
            value=value_of(db, o.use), decision=o.decision.kind if o.decision else None,
            line=line.text if line else None, may_decide=o.decision is None and may))
    return out


# ─── Die Aufgabe (Material des Kunden) ──────────────────────────────────────────────────────────────

def _tasks(db: Session) -> list[tasks.Task]:
    """►► **Material des Kunden in unserem Stück** – je Auftrag EINE Aufgabe für das Büro, solange eine solche
    Entnahme nicht entschieden ist (anrechnen oder beigestellt). ◄◄"""
    order_ids = [i for (i,) in db.query(StepUse.order_id).filter(StepUse.quantity.isnot(None)).distinct()]
    if not order_ids:
        return []
    out: list[tasks.Task] = []
    rows = live(db, order_ids)
    for order in db.query(Order).filter(Order.id.in_(order_ids)):
        waiting = [o for o in to_decide(db, order, rows[order.id])
                   if o.way == du.FROM_CUSTOMER and o.decision is None]
        if waiting:
            out.append(tasks.Task(key=KEY.format(order=order.object_id), object_id=order.object_id, part=PART,
                                  competence=competences.BUERO, since=min(o.use.created_at for o in waiting)))
    return out


tasks.source(lambda db, staff, now: _tasks(db))
