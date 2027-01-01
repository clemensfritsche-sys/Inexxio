"""►►► **Der Ausbau – EINE Stelle** (Neubau E14; W15, R11, R16, Start «Aus einem Stück»). ◄◄◄

Ein Auftrag, dessen Vorlage «Aus einem Stück» beginnt, nennt beim Anlegen das **Gerät** und was daraus kommt:

* **aus einer Entnahme** (was laut ERP im Gerät steckt, ``step_uses``) – ganz oder ein Teil der Menge. Steckte das
  Stück ganz im Gerät, kommt es **mit seiner Nummer** zurück (R11: ein Stück entsteht nie zweimal); sonst entsteht ein
  neues mit derselben Fassung und demselben Los (Herkunft «Ausgebaut»);
* **nie erfasst** (ein älteres Gerät) – Artikel und Anzahl: neue Stücke, ohne Preis.

**Wem es gehört, folgt dem Gerät** (R16): aus dem Kran des Kunden gehört das Teil ihm, auch wenn es einmal unser
Material war. Der Einstand bleibt der der Quelle, anteilig (``pieces.costs``). Die Teile stecken im Auftrag und gehen
durch seine Schritte bis zum Schluss. Gespeichert je Teil eine Zeile ``piece_removals`` (append-only).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Iterable, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..core import locks
from ..domain import piece as dp
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import Order, Piece, PieceMove, PieceRemoval, StepFact, StepUse, UserProfile

#: So viele Teile nennt ein Auftrag höchstens, so viele nie erfasste Stücke entstehen je Zeile.
ROWS_MAX, COUNT_MAX = 50, 50


def gone(db: Session, use_ids: Iterable[int]) -> dict[int, Decimal]:
    """Je Entnahme, wie viel schon wieder ausgebaut ist – eine Abfrage."""
    ids = list(set(use_ids))
    if not ids:
        return {}
    return {u: Decimal(q) for u, q in db.execute(text(
        "SELECT use_id, sum(quantity) FROM piece_removals WHERE use_id = ANY(:ids) GROUP BY use_id"), {"ids": ids})}


@dataclass(frozen=True)
class Inside:
    """Was noch in einem Gerät steckt: die Entnahme, die Quelle, wie viel."""

    use: StepUse
    source: Piece
    left: Decimal


def inside(db: Session, device: Piece) -> list[Inside]:
    """►► **Was laut ERP noch im Gerät steckt** – Material, ohne das wieder Ausgebaute. ◄◄"""
    from . import uses
    rows = [x.use for x in uses.contains(db, device) if x.use.quantity is not None]
    out = gone(db, [u.id for u in rows])
    sources = {p.id: p for p in db.query(Piece).filter(Piece.id.in_({u.piece_id for u in rows}))}
    return [Inside(u, sources[u.piece_id], u.quantity - out.get(u.id, Decimal(0))) for u in rows
            if u.quantity - out.get(u.id, Decimal(0)) > 0]


def _quantity(raw: Any, field: str) -> Optional[Decimal]:
    from ..domain import number
    try:
        found = number.decimal(raw)
    except ValueError as exc:
        raise Invalid(str(exc), field=field) from exc
    if found is not None and (found <= 0 or found != found.quantize(Decimal("0.001"))):
        raise Invalid("Die Menge ist eine Zahl über 0 mit höchstens drei Nachkommastellen.", field=field)
    return found


def _device(db: Session, nr: Optional[int]) -> Piece:
    from . import objects, pieces
    if nr is None:
        raise Invalid("Aus welchem Gerät? Die Vorlage beginnt mit «Aus einem Stück».", field="device")
    found = db.query(Piece).filter(Piece.object_id == nr).one_or_none()
    if found is None:
        raise Invalid(f"Ein Stück «{objects.obj_nr(nr)}» gibt es nicht.", field="device")
    state = pieces.seen(db, found).state
    if state in dp.GONE:
        raise Invalid(f"Das Stück {objects.obj_nr(nr)}: {dp.STATES[state]}.", field="device")
    return found


def start(db: Session, actor: UserProfile, order: Order, device_nr: Optional[int],
          rows: Optional[list[dict[str, Any]]]) -> list[Piece]:
    """►►► **Was aus dem Gerät kommt** – beim Anlegen des Auftrags, ganz oder gar nicht. ◄◄◄"""
    device = _device(db, device_nr)
    if not rows:
        raise Invalid("Was kommt heraus? Mindestens ein Teil.", field="removals")
    if len(rows) > ROWS_MAX:
        raise Invalid(f"Höchstens {ROWS_MAX} Teile.", field="removals")
    locks.xact(db, locks.REMOVAL, device.object_id)
    from . import pieces
    ours = pieces.ours(db, [device], sale=True)[device.id]
    known = {x.use.id: x for x in inside(db, device)}
    out: list[Piece] = []
    for i, row in enumerate(rows):
        at = f"removals.{i}"
        if (row.get("use") is None) == (row.get("article") is None):
            raise Invalid("Ein Teil ist entweder eine Entnahme (use) oder ein Artikel (article).", field=at)
        if row.get("use") is not None:
            out.append(_known(db, actor, order, device, ours, known, row, at))
        else:
            out += _unknown(db, actor, order, device, ours, row, at)
    for p in out:
        pieces.grip(db, actor, order, p, reason=f"Ausgebaut aus {device.object_id}", check_version=False)
    return out


def _known(db: Session, actor: UserProfile, order: Order, device: Piece, ours: bool, known: dict[int, Inside],
           row: dict[str, Any], at: str) -> Piece:
    """Ein Teil aus einer Entnahme – das Stück selbst, wenn es ganz darin steckte, sonst ein neues."""
    from . import objects, pieces
    if row.get("count") is not None:
        raise Invalid("Eine Anzahl gibt es nur bei einem nie erfassten Teil.", field=f"{at}.count")
    found = known.pop(int(row["use"]), None)
    if found is None:
        raise Invalid(f"Diese Entnahme steckt nicht (mehr) im Stück {objects.obj_nr(device.object_id)} – oder sie steht "
                      "zweimal da.", field=f"{at}.use")
    amount = _quantity(row.get("quantity"), f"{at}.quantity") or found.left
    if amount > found.left:
        raise Invalid(f"Darin stecken noch {found.left.normalize():f} – nicht mehr.", field=f"{at}.quantity")
    whole = amount == found.use.quantity == found.source.content
    if whole:
        part = found.source
        pieces._scrapped(db, part)
        if _in_order(db, part):
            raise Conflict(f"Das Stück {objects.obj_nr(part.object_id)} steckt noch in einem laufenden Auftrag – dort "
                           "zuerst abschliessen.", code="running", field=f"{at}.use")
    else:
        part = _new(db, actor, order, device, found.source.article_object_id, found.source.version_n, amount, ours,
                    found.source.lot)
    _write(db, actor, order, device, part, amount, ours, use=found.use, returned=whole)
    pieces.same_block(db, found.source, part, found.use.created_at)
    return part


def _in_order(db: Session, found: Piece) -> bool:
    from . import pieces
    return pieces.running_order(db, found.object_id) is not None


def _unknown(db: Session, actor: UserProfile, order: Order, device: Piece, ours: bool, row: dict[str, Any],
             at: str) -> list[Piece]:
    """Ein Teil, das nie erfasst wurde – neue Stücke des Artikels, ohne Preis."""
    from . import articles, pieces
    count = row.get("count") or 1
    if not 1 <= int(count) <= COUNT_MAX:
        raise Invalid(f"Wie viele? 1 bis {COUNT_MAX}.", field=f"{at}.count")
    try:
        found = articles.get(db, int(row["article"]))
        version = pieces.version_for(db, found, None)
    except (Invalid, NotFound) as exc:
        raise Invalid(exc.detail, field=f"{at}.article") from exc
    amount = _quantity(row.get("quantity"), f"{at}.quantity") or Decimal(1)
    out = []
    for _ in range(int(count)):
        part = _new(db, actor, order, device, found.object_id, version.n, amount, ours, None)
        _write(db, actor, order, device, part, amount, ours, use=None, returned=False)
        out.append(part)
    return out


def _new(db: Session, actor: UserProfile, order: Order, device: Piece, article: int, n: int, content: Decimal,
         ours: bool, lot: Optional[str]) -> Piece:
    from . import objects
    party = None if ours else (device.party_object_id or order.party_object_id)
    p = Piece(object_id=objects.next_object_id(db, "piece"), article_object_id=article, version_n=n, content=content,
              lot=lot, origin=dp.REMOVED, company_object_id=order.company_object_id, party_object_id=party,
              reason=f"Ausgebaut aus {objects.obj_nr(device.object_id)}", created_by=actor.id)
    db.add(p)
    db.flush()
    return p


def _write(db: Session, actor: UserProfile, order: Order, device: Piece, part: Piece, amount: Decimal, ours: bool, *,
           use: Optional[StepUse], returned: bool) -> None:
    """Die Tatsache – und das Teil liegt wieder bei uns."""
    db.add(PieceRemoval(order_id=order.id, carrier_id=device.id, piece_id=part.id, use_id=use.id if use else None,
                        quantity=amount, ours=ours, returned=returned, created_by=actor.id))
    db.add(PieceMove(piece_id=part.id, holder_object_id=order.company_object_id, scanned=False, created_by=actor.id))
    db.flush()


def device_of(db: Session, order: Order) -> Optional[Piece]:
    """Das Gerät, aus dem dieser Auftrag ausbaut."""
    row = db.query(PieceRemoval.carrier_id).filter(PieceRemoval.order_id == order.id).first()
    return db.get(Piece, row[0]) if row else None


def undo_problem(db: Session, fact: StepFact) -> Optional[str]:
    """Ein «erledigt», dessen Material schon wieder ausgebaut ist, wird nicht zurückgenommen."""
    ids = [u.id for u in db.query(StepUse).filter(StepUse.fact_id == fact.id)]
    return "Ein Teil davon ist wieder ausgebaut – zurücknehmen geht nicht mehr." if gone(db, ids) else None


def of_piece(db: Session, found: Piece) -> list[tuple[PieceRemoval, Piece, Piece, Order]]:
    """Der Ausbau von beiden Seiten – was aus dem Stück kam und woraus es selbst kam: (Zeile, Gerät, Teil, Auftrag)."""
    rows = (db.query(PieceRemoval).filter((PieceRemoval.carrier_id == found.id) | (PieceRemoval.piece_id == found.id))
            .order_by(PieceRemoval.id).all())
    held = {p.id: p for p in db.query(Piece).filter(
        Piece.id.in_({r.carrier_id for r in rows} | {r.piece_id for r in rows}))} if rows else {}
    orders = {o.id: o for o in db.query(Order).filter(Order.id.in_({r.order_id for r in rows}))} if rows else {}
    return [(r, held[r.carrier_id], held[r.piece_id], orders[r.order_id]) for r in rows]
