"""►►► **Der Schluss eines Auftrags – EINE Stelle** (Neubau E13; Zielbild R15, R26, R27, R41–R48, R62; Tore T2, T5,
T6, T7, T10). ◄◄◄

Ein Auftrag mit Stücken endet je Stück mit «Abschliessen» (``finish``): gut dorthin, wo die Vorlage es will
(``content.finish.good``: ins Lager · zum Kunden), gesperrt bleibt es bei uns oder geht – nur ein Stück des Kunden –
zu ihm zurück (R41). Gespeichert wird nur die Tatsache (``order_finishes``, append-only) unter ``locks.STEP`` je
Auftrag; das Stück verlässt den Auftrag (``pieces.let_go``) und wechselt den Halter (``pieces.move``).
Zurücknehmen (``undo``) ist eine neue Zeile – nur, solange das Stück auf keiner Position, keinem Lieferschein steht
und keine Schlussrechnung gestellt ist.

Die Tore: **T2** (zum Kunden nur ohne Schloss, ``lock_of``), **T5** (ein gesperrtes Stück geht nie als gut hinaus), **T6** (offen: ein Schritt, eine Prüfung, ein
Befund ohne Nachweis, ein Vorschlag einer neueren Fassung, beim Kunden ein Papier), **T10** (Fassung gesperrt – nur
unsere Stücke zum Kunden, beim Greifen und beim Verbauen), **T7** am Schluss der Rechnung (``halt_problem``).

**Die Position trägt Stücke** (S3, ``voucher_line_pieces``): ``assign`` · ``remove``, geprüft von
``domain/finish.line_piece_problem``. **Der Schluss setzt nie Eigentum** – das liest ``pieces.sold`` aus dem Beleg.
Die Papiere (Lieferschein, Prüfprotokoll, Konformitätserklärung) stehen in ``services/finish_papers``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Iterable, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core import clock, locks, reading
from ..domain import competences, gates, policy
from ..domain import currency as cur
from ..domain import finish as dfin
from ..domain import going_out as dg
from ..domain import money as dm
from ..domain import piece as dp
from ..domain import steps as ds
from ..domain import template as tpl
from ..domain.errors import Conflict, Invalid, NotFound
from ..domain.task_order import Timing
from ..models import (Article, Log, Order, OrderDeviation, OrderFinish, OrderPiece, Piece, PieceMove, UserProfile, Voucher, VoucherLine,
                      VoucherLinePiece, WebOrder)
from . import log, objects, pieces, record_labels, tasks

#: Die Aufgabe «Abschliessen» – je Auftrag EINE, solange ein Stück durch (oder gesperrt) und nicht abgeschlossen ist.
KEY = "finish:{order}"
PART = "schluss"
#: Das Ereignis «Nur Geliefertes verrechnen» (Beleg, Position) – gelesen in ``short_many``.
SHORT = "order.short"


# ─── Lesen ──────────────────────────────────────────────────────────────────────────────────────────

def _rows(db: Session, order_ids: list[int]) -> dict[int, list[OrderFinish]]:
    out: dict[int, list[OrderFinish]] = {i: [] for i in order_ids}
    if order_ids:
        for r in db.query(OrderFinish).filter(OrderFinish.order_id.in_(order_ids)).order_by(OrderFinish.id):
            out[r.order_id].append(r)
    return out


def _as_rows(rows: Iterable[OrderFinish]) -> list[dfin.Row]:
    return [dfin.Row(r.id, r.piece_id, r.outcome, r.target, r.day, r.undoes_id, r.created_by) for r in rows]


def live_of(db: Session, order: Order) -> dict[Optional[int], dfin.Done]:
    """►► **Der gültige Schluss je Stück** (``pieces.id``) dieses Auftrags. ◄◄"""
    return dfin.live(_as_rows(rows_of(db, order)))


def worked_on(db: Session, order: Order) -> list[Piece]:
    """►► **Die Stücke, um die es in diesem Auftrag geht** – die noch darin stecken und die er abgeschlossen hat. ◄◄"""
    held = pieces.of_order(db, order)
    done = {i for i in live_of(db, order) if i is not None} - {p.id for p in held}
    return held + (db.query(Piece).filter(Piece.id.in_(done)).order_by(Piece.id).all() if done else [])


def went_out(db: Session, order: Order) -> bool:
    """Ging aus diesem Auftrag je etwas an den Kunden (nicht zurückgenommen im Sinn von «rückgängig»)? Auch, wenn das Stück
    später zurückkam."""
    rows = rows_of(db, order)
    undone = {r.undoes_id for r in rows}
    return any(r.outcome == "good" and r.target == "customer" and r.id not in undone for r in rows)


def rows_of(db: Session, order: Order) -> list[OrderFinish]:
    """Jeder Eintrag am Schluss dieses Auftrags, der älteste zuerst (auch zurückgenommene)."""
    return list(reading.one("order", "finishes", order.id, lambda ids: _rows(db, ids)))


def at_customer(rows: Iterable[OrderFinish]) -> dict[int, OrderFinish]:
    """►► **Welche Stücke geliefert und nicht zurückgekommen sind** – je Stück der jüngste gültige Schluss «zum Kunden»
    (``handed``). ◄◄"""
    return {p: found[-1] for p, found in handed(rows).items()}


def handed(rows: Iterable[OrderFinish]) -> dict[int, list[OrderFinish]]:
    """►► **Jede gültige Übergabe an den Kunden** – je Stück der Reihe nach: der Verkauf, danach jede Reparatur; eine
    Rücknahme hebt alle davor auf. ``rows`` der Reihe nach (``id``). ◄◄"""
    rows = list(rows)
    gone = {r.undoes_id for r in rows if r.outcome == "undone"}
    out: dict[int, list[OrderFinish]] = {}
    for r in rows:
        if r.piece_id is None or r.id in gone:
            continue
        if r.outcome == "returned":
            out.pop(r.piece_id, None)
        elif r.outcome == "good" and r.target == "customer":
            out.setdefault(r.piece_id, []).append(r)
    return out


def brought_before(db: Session, order: Order, piece_ids: Iterable[int]) -> set[int]:
    """►► **Welche dieser Stücke schon ein anderer Auftrag verkaufte** (``pieces.id``) – dieser gab sie nur zurück, nach einer
    Reparatur. ◄◄ Eine Miete verkauft nichts."""
    from . import loops
    ids = list(piece_ids)
    rows = db.query(OrderFinish).filter(OrderFinish.piece_id.in_(ids)).order_by(OrderFinish.id).all() if ids else []
    elsewhere = {r.piece_id for r in rows if r.order_id != order.id}
    if not elsewhere or loops.rent_of(db, order) is not None:
        return set()
    return {p.id for p in db.query(Piece).filter(Piece.id.in_(elsewhere))
            if (sold := _sold_in(db, p)) is not None and sold.id != order.id}


def came_back(until: Optional[date] = None) -> Any:
    """Die Bedingung «dieses Stück kam aus dem Auftrag dieses Belegs zurück» – für Abfragen über ``voucher_line_pieces``
    mit ``voucher_lines``; ``until``: bis zu diesem Tag."""
    back = (select(OrderFinish.id).join(Voucher, Voucher.order_id == OrderFinish.order_id)
            .where(Voucher.id == VoucherLine.voucher_id, OrderFinish.piece_id == VoucherLinePiece.piece_id,
                   OrderFinish.outcome == "returned")
            .correlate(VoucherLine, VoucherLinePiece))
    return (back.where(OrderFinish.day <= until) if until is not None else back).exists()


def bought(db: Session, piece_ids: Iterable[int], party: Optional[int]) -> set[int]:
    """►► **Welche dieser Stücke schon dieser Partei gehören** ◄◄ (``pieces.id``): Sie kaufte sie und hatte sie schon. Eine Miete
    oder «bleibt unseres» am Beleg verkauft nichts, zurückgenommen gehört es wieder uns."""
    from . import going_out, loops
    ids = list(piece_ids)
    trips = handed(db.query(OrderFinish).filter(OrderFinish.piece_id.in_(ids)).order_by(OrderFinish.id)) if ids else {}
    if not trips:
        return set()
    there = going_out.house(db, party)
    keys = {r.order_id for found in trips.values() for r in found}
    kept = {o for o, in db.query(Voucher.order_id).filter(Voucher.order_id.in_(keys), Voucher.ownership == "us")}
    theirs = {o.id for o in db.query(Order).filter(Order.id.in_(keys - kept))
              if o.party_object_id in there and loops.rent_of(db, o) is None}
    return {p for p, found in trips.items() if any(r.order_id in theirs for r in found)}


def delivered(db: Session, piece_ids: Iterable[int]) -> dict[int, date]:
    """►► **Das Lieferdatum je Stück** – der Tag des jüngsten gültigen Schlusses «zum Kunden» (in irgendeinem
    Auftrag). Davon zählen Gewährleistung und Garantie (``domain/warranty``). ◄◄"""
    ids = list(set(piece_ids))
    if not ids:
        return {}
    rows = db.query(OrderFinish).filter(OrderFinish.piece_id.in_(ids)).order_by(OrderFinish.id).all()
    out = {p: r.day for p, r in at_customer(rows).items()}
    return out


def finished_customer(db: Session, order: Order) -> dict[int, dfin.Done]:
    """Die Stücke, die in diesem Auftrag gut zum Kunden abgeschlossen sind."""
    return {p: d for p, d in live_of(db, order).items()
            if p is not None and d.outcome == "good" and d.target == "customer"}


def applies(content: dict[str, Any]) -> bool:
    """Hat der Auftrag einen Schluss je Stück? Nur mit Stücken (Start ``new`` · ``existing``)."""
    return tpl.start_pieces(content) != "none"


# ─── Was ein Stück am Schluss darf ──────────────────────────────────────────────────────────────────

def content_of(got: Any) -> dict[str, Any]:
    return dict(got.version.content or {}) if got.version is not None and not got.bare else {}


def is_blocked(got: Any, seen: pieces.Seen) -> bool:
    """Gesperrt – eine Prüfung sperrte es (T4) oder es trägt die Marke «gesperrt»."""
    return got.prog.blocked(seen.piece.id) or seen.facts.mark == "blocked"


def good_target(got: Any, found: Piece, ours: bool) -> str:
    """Wohin ein gutes Stück geht – die Wahl der Vorlage; vor E13 nach der Herkunft (``tpl.fallback_good``)."""
    return tpl.fallback_good(content_of(got), not ours)


def version_args(db: Session, found: Piece) -> tuple[str, str, bool, Optional[str], Optional[tuple[str, str]]]:
    """►► Was Tor T10 liest – ist die Fassung des Stücks gesperrt, welche gilt, und wo liegt ein freies Stück von
    ihr. Ein Stück des Kunden fragt das Tor nie (seine Reparatur ist erlaubt). ◄◄"""
    from . import articles
    word = objects.obj_nr(found.object_id)
    nr = objects.version_nr(found.article_object_id, found.version_n)
    article = db.query(Article).filter(Article.object_id == found.article_object_id).one_or_none()
    if article is None or not pieces.ours(db, [found])[found.id]:
        return word, nr, False, None, None
    states = articles.states(db, article)
    here = states.get(found.version_n)
    if here is None or here.state != "blocked":
        return word, nr, False, None, None
    valid = next((n for n, s in sorted(states.items()) if s.state == "valid"), None)
    if valid is None:
        return word, nr, True, None, None
    rows = db.query(Piece).filter(Piece.article_object_id == found.article_object_id, Piece.version_n == valid)
    free = next((s for s in pieces.facts_of(db, rows.order_by(Piece.id).all()).values() if s.free), None)
    where = None
    if free is not None and free.holder is not None:
        label = record_labels.labels(db, [free.holder]).get(free.holder)
        where = (objects.obj_nr(free.piece.object_id), label.name if label else objects.obj_nr(free.holder))
    return word, nr, True, objects.version_nr(found.article_object_id, valid), where


def require_version(db: Session, found: Piece) -> None:
    """Tor T10 als Abweisung – beim Greifen, Verbauen und beim Schluss zum Kunden."""
    gates.require("T10", *version_args(db, found))


def lock_of(db: Session, order: Order) -> Optional[str]:
    """►► **Das Schloss vor «zum Kunden»** (T2) – das des Auftrags (``offers.order_lock``); gehört er zu einem
    Mietvertrag, auch dessen, mit seiner Nummer. ◄◄ Nicht für jedes «gehört zu»: ein stornierter alter Auftrag hielte
    sonst seine Garantiearbeit auf."""
    from . import loops, offers
    own = offers.order_lock(db, order)
    if own or order.belongs_to is None:
        return own
    rent = loops.rent_of(db, order)
    lock = offers.order_lock(db, rent.root) if rent is not None and rent.root.id != order.id else None
    return f"Mietvertrag {objects.obj_nr(rent.root.object_id)}: {lock}" if lock else None


def good_problem(db: Session, order: Order, got: Any, seen: pieces.Seen, target: str,
                 found_proofs: Optional[list[Any]] = None, lock: Optional[str] = None,
                 look: Optional[dg.Look] = None) -> Optional[str]:
    """►► **Warum dieses Stück (noch) nicht gut hinausgeht** – beim Kunden zuerst das Schloss (``lock_of``, einmal je
    Auftrag gelesen), ein gesperrtes Teil darin (T5, ``look`` aus ``going_out``), dann T6 (Schritte, Prüfung, Befund, Vorschlag, beim Kunden die Papiere) und beim Kunden T10;
    ``None``: es geht. ◄◄"""
    if target == "customer" and lock:
        return lock
    if look is not None and look.never:
        return look.never
    from . import checking, finish_papers, proofs, steps
    found = proofs.findings(db, order, got) if found_proofs is None else found_proofs
    names = steps.names(db, {f.by for f in found})
    papers = finish_papers.papers_problem(db, order, got, seen.piece) if target == "customer" else None
    why = gates.check("T6", got.steps, got.prog, seen.piece.id, proof=proofs.unit_problem(found, seen.piece.id, names),
                      proposal=checking.proposal_holds(db, order, got), papers=papers)
    if why or target != "customer":
        return why
    why = gates.check("T10", *version_args(db, seen.piece))
    # Was ihm schon gehört, geht zurück – dann sagt es ``look`` und verlangt den Grund.
    return None if why and seen.piece.id in bought(db, [seen.piece.id], order.party_object_id) else why


def barred(db: Session, order: Order, rows: list[Piece]) -> Optional[str]:
    """►► **Darf eines dieser Stücke das Haus nicht verlassen?** ◄◄ – der Satz des Tors: gesperrt, auch ein Teil darin (T5), oder seine
    Fassung ist es (T10). Ohne Schritte und Papiere (``good_problem``)."""
    from . import going_out
    marks, looks = pieces.facts_of(db, rows), going_out.look(db, rows, order.party_object_id, order=order)
    for p in rows:
        why = (gates.check("T5", objects.obj_nr(p.object_id), marks[p.id].facts.mark == "blocked") or looks[p.id].never
               or gates.check("T10", *version_args(db, p)))
        if why:
            return why
    return None


@dataclass(frozen=True)
class Unit:
    """Ein Stück am Schluss, wie es jetzt dasteht."""

    seen: pieces.Seen
    blocked: bool
    done: Optional[dfin.Done]
    targets: list[str]
    problem: Optional[str]
    locked: bool = False       # der Satz ist das Schloss (T2)
    risk: Optional[str] = None  # hinaus nur mit Grund (U131)


def units(db: Session, order: Order, got: Any) -> list[Unit]:
    """►► **Jedes Stück am Schluss** – gesperrt, abgeschlossen, wohin es kann und warum (noch) nicht. ◄◄"""
    from . import going_out, proofs
    if not applies(content_of(got)):
        return []
    rows = steps_pieces(db, got)
    seen = pieces.facts_of(db, rows)
    live = live_of(db, order)
    found = proofs.findings(db, order, got)
    ours, lock = pieces.ours(db, rows), lock_of(db, order)
    his = {p.id for p in rows if not ours[p.id]} | bought(db, [p.id for p in rows], order.party_object_id)
    ways = {p.id: dfin.targets(is_blocked(got, seen[p.id]), good_target(got, p, ours[p.id]), p.id in his) for p in rows}
    todo = [p for p in rows if p.id not in live]
    looks = {**going_out.look(db, [p for p in todo if ways[p.id][0] == "customer"], order.party_object_id, order=order),
             **going_out.look(db, [p for p in todo if "back" in ways[p.id]], order.party_object_id, going_out.BACK, order)}
    out: list[Unit] = []
    for p in rows:
        s, look = seen[p.id], looks.get(p.id)
        blocked, allowed = is_blocked(got, s), ways[p.id]
        why = None if blocked or p.id in live else good_problem(db, order, got, s, allowed[0], found, lock, look)
        out.append(Unit(s, blocked, live.get(p.id), allowed, why, why is not None and why == lock, look.ask if look else None))
    return out


def complete(db: Session, order: Order, got: Any) -> bool:
    """Ist jedes Stück des Auftrags abgeschlossen (R41)? – ohne Schluss in der Fassung zählen nur die Schritte."""
    return complete_many(db, {order.id: got})[order.id]


def complete_many(db: Session, loaded: dict[int, Any]) -> dict[int, bool]:
    """Dasselbe für mehrere (``orders.id`` → Stand aus ``steps.load_many``) – EINE Abfrage
    (im Lesedurchgang für alle erwarteten zusammen)."""
    asked = [i for i, got in loaded.items() if applies(content_of(got))]
    rows = ({i: reading.one("order", "finishes", i, lambda ids: _rows(db, ids)) for i in asked}
            if reading.active() else _rows(db, asked))
    out = dict.fromkeys(loaded, True)
    for i in asked:
        done = dfin.live(_as_rows(rows[i]))
        out[i] = all(u is None or u in done for u in loaded[i].prog.units)
    return out


def spent(db: Session, got: Any, order: Order) -> bool:
    """►► **Ist ein verrechneter Auftrag ohne Stück zu Ende?** ◄◄ Sein einziges war Ausschuss (auch wenn es danach doch gut war: es
    kommt nicht zurück), und die Schlussrechnung ist gestellt. Gefragt nur für einen verrechneten (``order_status`` · ``order_next``)."""
    return got.begin is not None and bool(pieces.scrapped_in(db, [order.id], ever=True))


def steps_pieces(db: Session, got: Any) -> list[Piece]:
    """Die Stücke des Ablaufs in ihrer Reihenfolge (die Einheiten von ``steps.load``)."""
    ids = [u for u in got.prog.units if u is not None]
    by_id = {p.id: p for p in db.query(Piece).filter(Piece.id.in_(ids))} if ids else {}
    return [by_id[i] for i in ids if i in by_id]


# ─── Abschliessen und zurücknehmen ──────────────────────────────────────────────────────────────────

def _reason(raw: Any) -> Optional[str]:
    text = str(raw or "").strip()
    if len(text) > 500:
        raise Invalid("Der Grund hat höchstens 500 Zeichen.", field="reason")
    return text or None


def _holder(db: Session, order: Order, target: str, holder: Optional[int]) -> Optional[int]:
    """Wohin das Stück kommt: zum Kunden die Person des Auftrags; ins Lager ein Lagerplatz (sonst die Gesellschaft);
    «bleibt» nirgendwohin."""
    if target in ("customer", "back"):
        return order.party_object_id
    if target == "stock":
        if holder is not None and pieces.outside(db, holder):
            raise Invalid(f"«{objects.obj_nr(holder)}» ist nicht bei uns – «Ins Lager» heisst: an einen Platz bei uns.",
                          field="holder")
        return holder or order.company_object_id
    return None


def finish(db: Session, actor: UserProfile, order: Order, piece_nr: int, target: str, *, holder: Optional[int] = None,
           scanned: bool = False, reason: Any = None, risk: Any = None) -> OrderFinish:
    """►►► **«Abschliessen»** – ein Stück verlässt den Auftrag: gut dorthin, wo die Vorlage es will, gesperrt bleibt
    es oder geht (gehört es dem Kunden) zurück. Ohne Scan mit Grund bei Rückverfolgung (R57). Tore T2, T5, T6, T10. ``risk``: der Grund,
    warum es trotzdem hinausgeht (``going_out``, U131) – nie derselbe wie «ohne Scan». ◄◄◄"""
    from . import going_out, steps
    locks.xact(db, locks.STEP, order.object_id)
    got = steps.load(db, order)
    if not applies(content_of(got)):
        raise Conflict("Dieser Auftrag hat keine Stücke – er hat keinen Schluss je Stück.", code="finish")
    found = steps._piece(db, piece_nr)
    if found is None or found.id not in got.prog.units:
        raise Invalid(f"Das Stück {objects.obj_nr(piece_nr)} gehört nicht zu diesem Auftrag.", field="piece")
    if found.id in live_of(db, order):
        raise Conflict(f"Das Stück {objects.obj_nr(piece_nr)} ist schon abgeschlossen.", code="finish", field="piece")
    text = _reason(reason)
    missing = ds.scan_problem(steps._trace(db, found), scanned, text)
    if missing:
        raise Invalid(missing, field="reason")
    seen = pieces.seen(db, found)
    blocked = is_blocked(got, seen)
    ours = pieces.ours(db, [found])[found.id]
    good = good_target(got, found, ours)
    if target == good:
        gates.require("T5", objects.obj_nr(found.object_id), blocked)
    allowed = dfin.targets(blocked, good, not ours or found.id in bought(db, [found.id], order.party_object_id))
    wrong = dfin.target_problem(target, allowed)
    if wrong:
        raise Invalid(wrong, field="target")
    look = going_out.look(db, [found], order.party_object_id, going_out.BACK, order)[found.id] if target == "back" else dg.Look()
    if not blocked:
        out = target == "customer"
        lock = lock_of(db, order) if out else None
        look = going_out.look(db, [found], order.party_object_id, order=order)[found.id] if out else dg.Look()
        why = good_problem(db, order, got, seen, target, lock=lock, look=look)
        if why:
            raise Conflict(why, code="gate_T2" if lock else "gate_T5" if look.never and look.gate == "T5" else
                           "gate_T10" if look.never else "gate_T10" if why.startswith("Dieses Stück (") else "gate_T6", field="piece")
    bold = going_out.reason_of(risk)
    dg.assert_out(look, bold, "risk")
    to = _holder(db, order, target, holder)
    row = OrderFinish(order_id=order.id, piece_id=found.id, outcome="blocked" if blocked else "good", target=target,
                      holder_object_id=to, day=clock.today(), scanned=bool(scanned), reason=text, created_by=actor.id)
    db.add(row)
    db.flush()
    if bold and look.ask:
        going_out.note(db, actor, order, found, bold, look.ask)
    if seen.order is not None and seen.order.order_id == order.id:
        pieces.let_go(db, actor, order, found)
    if to is not None and seen.holder != to:
        # Der Grund steht auch am Weg: wer Gesperrtes so bekam, weiss es (``services/recall``); «zurück» nennt den der Sperre.
        pieces.move(db, actor, found, to, scanned=bool(scanned),
                    reason=going_out.written(bold, look.ask) or (pieces.mark_reason(db, found) if target == "back" else None))
    return row


def undo_problem(db: Session, order: Order, row: OrderFinish) -> Optional[str]:
    """►► **Warum dieser Schluss nicht mehr zurückgenommen wird** – das Stück steht auf einer Position, einem
    Lieferschein, oder die Schlussrechnung ist gestellt. ◄◄"""
    from . import finish_papers, money
    word = objects.obj_nr(db.get(Piece, row.piece_id).object_id) if row.piece_id else ""
    if on_line(db, [row.piece_id]).get(row.piece_id):
        return f"Das Stück {word} steht auf einer Position – zuerst dort wegnehmen."
    if row.piece_id in finish_papers.on_delivery(db, order):
        return f"Das Stück {word} steht auf einem Lieferschein – der Schluss gilt."
    if money.issued(db, money.voucher_of(db, order)):
        return "Die Schlussrechnung ist gestellt – der Schluss gilt."
    return pieces.not_good_problem(db, db.get(Piece, row.piece_id), row.created_at) if row.piece_id and row.outcome == "good" else None


def undo(db: Session, actor: UserProfile, order: Order, finish_id: int, reason: Any) -> OrderFinish:
    """►► **Schluss zurücknehmen** – mit Grund; das Stück kommt an seinen vorigen Halter und wieder in den Auftrag.
    ◄◄"""
    locks.xact(db, locks.STEP, order.object_id)
    row = db.get(OrderFinish, finish_id)
    live = live_of(db, order)
    if row is None or row.order_id != order.id or live.get(row.piece_id) is None or live[row.piece_id].id != row.id:
        raise NotFound("Diesen Schluss gibt es an diesem Auftrag nicht (mehr).", field="finish")
    text = _reason(reason)
    if text is None:
        raise Invalid("Warum zurücknehmen? Ein Satz genügt.", field="reason")
    why = undo_problem(db, order, row)
    if why:
        raise Conflict(why, code="finish")
    found = db.get(Piece, row.piece_id)
    good = pieces.made_good(db, found, row.created_at) if row.outcome == "good" else set()
    back = OrderFinish(order_id=order.id, piece_id=row.piece_id, outcome="undone", target=row.target,
                       day=clock.today(), reason=text, undoes_id=row.id, created_by=actor.id)
    db.add(back)
    db.flush()
    before = (db.query(PieceMove.holder_object_id).filter(PieceMove.piece_id == found.id,
                                                          PieceMove.created_at < row.created_at)
              .order_by(PieceMove.id.desc()).first())
    seen = pieces.seen(db, found)
    if before is not None and seen.holder != before[0]:
        pieces.move(db, actor, found, before[0])
    pieces.grip(db, actor, order, found, reason=f"Schluss zurückgenommen: {text}", check_version=False)
    pieces.not_good(db, found, row.created_at, good)
    return back


# ─── Zurückgenommen (Produkte, Stufe 2) ─────────────────────────────────────────────────────────────

def return_problem(db: Session, found: Piece) -> Optional[str]:
    """►► **Warum dieses Stück nicht zurückgenommen wird** – oder ``None`` (``domain/finish.return_problem``). ◄◄"""
    return _return_state(db, found)[1]


def sold_order(db: Session, found: Piece) -> Optional[int]:
    """Die Nummer des Auftrags, mit dem das Stück zum Kunden kam – auch nach der Rücknahme (dort steht das Geld)."""
    order = _sold_in(db, found)
    return order.object_id if order is not None else None


def _sold_in(db: Session, found: Piece) -> Optional[Order]:
    """►► **Der Auftrag, der das Stück verkaufte** – nie eine Reparatur danach; nach der Rücknahme der, an dem sie steht. ◄◄"""
    rows = db.query(OrderFinish).filter(OrderFinish.piece_id == found.id).order_by(OrderFinish.id).all()
    trips = handed(rows).get(found.id)
    last = sale_of(db, found, trips) if trips else next((r for r in reversed(rows) if r.outcome == "returned"), None)
    return db.get(Order, last.order_id) if last is not None else None


def _return_state(db: Session, found: Piece) -> tuple[Optional[OrderFinish], Optional[str]]:
    from . import loops, money
    seen = pieces.seen(db, found)
    rows = db.query(OrderFinish).filter(OrderFinish.piece_id == found.id).order_by(OrderFinish.id).all()
    last = at_customer(rows).get(found.id)
    order = db.get(Order, last.order_id) if last is not None else None
    placed = on_line(db, [found.id]).get(found.id)
    unbilled_line = placed is not None and not money.issued(db, placed[1])
    may_undo = order is not None and placed is None and undo_problem(db, order, last) is None \
        and money.cancellation_of(db, money.voucher_of(db, order)) is None
    return last, dfin.return_problem(
        word=objects.obj_nr(found.object_id), scrapped=seen.state in dp.GONE,
        running=objects.obj_nr(running) if (running := pieces.running_order(db, found.object_id)) else None,
        ours=pieces.ours(db, [found])[found.id], delivered=last is not None,
        rented=found.id in loops.rented(db, [found]),
        undo=objects.obj_nr(order.object_id) if may_undo else None,
        on_open_line=_where(db, *placed) if unbilled_line else None)


def take_back(db: Session, actor: UserProfile, found: Piece, *, reason: Any, blocked: bool,
              holder: Optional[int] = None, scanned: bool = False) -> OrderFinish:
    """►►► **«Zurückgenommen»** – ein verkauftes Stück ist wieder bei uns und gehört wieder uns: eine neue Zeile
    ``returned`` am Auftrag, der es verkaufte (nie an einer Reparatur danach: ``came_back``), der Ort bei uns und, wenn es zuerst geprüft werden soll, die Sperre. Geld
    fliesst hier keines: die Gutschrift oder Erstattung ist ein eigener Schritt am Auftrag. ◄◄◄"""
    locks.xact(db, locks.PIECE, found.article_object_id)
    text = _reason(reason)
    if text is None:
        raise Invalid("Warum kommt es zurück? Ein Satz genügt.", field="reason")
    last, why = _return_state(db, found)
    if why or last is None:
        raise Conflict(why or "", code="return", field="piece")
    order = _sold_in(db, found)
    to = _holder(db, order, "stock", holder)
    row = OrderFinish(order_id=order.id, piece_id=found.id, outcome="returned", target="stock", holder_object_id=to,
                      day=clock.today(), scanned=bool(scanned), reason=text, created_by=actor.id)
    db.add(row)
    db.flush()
    seen = pieces.seen(db, found)
    if seen.holder != to:
        pieces.move(db, actor, found, to, scanned=bool(scanned))
    if blocked and seen.facts.mark != "blocked":
        pieces.block(db, actor, found, f"Zurückgenommen: {text}"[:500])
    return row


# ─── Die Position trägt Stücke (S3, R62) ────────────────────────────────────────────────────────────

def on_line(db: Session, piece_ids: Iterable[Optional[int]],
            except_line: Optional[int] = None) -> dict[int, tuple[VoucherLine, Voucher]]:
    """Je Stück die Position (aktiv, Beleg nicht storniert, das Stück nicht zurückgenommen), auf der es steht."""
    from ..models import Cancellation
    ids = [i for i in set(piece_ids) if i is not None]
    if not ids:
        return {}
    rows = (db.query(VoucherLinePiece.piece_id, VoucherLine, Voucher)
            .join(VoucherLine, VoucherLine.id == VoucherLinePiece.line_id)
            .join(Voucher, Voucher.id == VoucherLine.voucher_id)
            .filter(VoucherLinePiece.piece_id.in_(ids), VoucherLinePiece.is_active.is_(True),
                    VoucherLine.is_active.is_(True), ~came_back(),
                    ~db.query(Cancellation.id).filter(Cancellation.voucher_id == Voucher.id).exists()).all())
    return {p: (ln, v) for p, ln, v in rows if ln.id != except_line}


def line_pieces(db: Session, line_ids: Iterable[int]) -> dict[int, list[Piece]]:
    """Die Stücke je Position (aktiv), in der Reihenfolge der Zuordnung."""
    ids = list(set(line_ids))
    out: dict[int, list[Piece]] = {i: [] for i in ids}
    if ids:
        rows = (db.query(VoucherLinePiece.line_id, Piece).join(Piece, Piece.id == VoucherLinePiece.piece_id)
                .filter(VoucherLinePiece.line_id.in_(ids), VoucherLinePiece.is_active.is_(True))
                .order_by(VoucherLinePiece.id).all())
        for line_id, p in rows:
            out[line_id].append(p)
    return out


def _amount(db: Session, line: VoucherLine, found: Piece) -> Decimal:
    """Was ein Stück von der Menge der Position braucht: in derselben Einheit sein Inhalt, sonst eins."""
    return pieces.left_whole(db, [found])[found.id] if pieces._unit(db, found) == line.unit else Decimal(1)


def _where(db: Session, line: VoucherLine, voucher: Voucher) -> str:
    place = db.query(Order.object_id).filter(Order.id == voucher.order_id).scalar() if voucher.order_id else None
    return f"Position {line.pos}" + (f" im Auftrag {objects.obj_nr(place)}" if place else "")


def _sample(db: Session, found: Piece) -> bool:
    from . import versions
    v = versions.by_n(db, found.article_object_id, found.version_n)
    return bool(v is not None and (v.content or {}).get("maturity") == "sample")


def other_article(db: Session, line: VoucherLine, found: Piece) -> Optional[str]:
    """Der verkaufte Artikel, wenn das Stück ein anderer ist (sein Nachfolger zählt als derselbe) – sonst ``None``."""
    if line.article_object_id in (None, found.article_object_id):
        return None
    mine = db.query(Article.replaces_object_id).filter(Article.object_id == found.article_object_id).scalar()
    if mine == line.article_object_id:
        return None
    label = record_labels.labels(db, [line.article_object_id]).get(line.article_object_id)
    return f"«{objects.obj_nr(line.article_object_id)}{f' {label.name}' if label else ''}»"


def assign(db: Session, actor: UserProfile, order: Order, line_id: int, piece_nr: int) -> VoucherLinePiece:
    """►►► **Ein Stück auf eine Position** (S3) – gut zum Kunden abgeschlossen in diesem Auftrag, nie gesperrt (T5),
    höchstens auf einer Position, ein Muster nur gratis (R27), die Menge reicht; bis zur Schlussrechnung. ◄◄◄"""
    from . import money
    money.lock(db, order)
    voucher, line = money._line(db, order, line_id)
    money.assert_not_cancelled(db, order, voucher)
    if money.issued(db, voucher):
        raise Conflict("Die Schlussrechnung ist gestellt – die Stücke der Positionen stehen fest.", code="issued")
    found = db.query(Piece).filter(Piece.object_id == piece_nr).one_or_none()
    if found is None:
        raise Invalid(f"Ein Stück {objects.obj_nr(piece_nr)} gibt es nicht.", field="piece")
    done = finished_customer(db, order).get(found.id)
    other = on_line(db, [found.id], except_line=line.id).get(found.id)
    here = line_pieces(db, [line.id])[line.id]
    if any(p.id == found.id for p in here):
        raise Conflict(f"Das Stück {objects.obj_nr(piece_nr)} steht schon auf dieser Position.", code="line_piece",
                       field="piece")
    used = sum((_amount(db, line, p) for p in here), Decimal(0))
    why = dfin.line_piece_problem(
        word=objects.obj_nr(piece_nr), other_article=other_article(db, line, found), finished_here=done is not None, to_customer=done is not None,
        blocked=pieces.seen(db, found).facts.mark == "blocked" or (done is not None and done.outcome != "good"),
        on_other=_where(db, *other) if other else None, sample=_sample(db, found), line_price=line.price,
        zero_reason=line.zero_reason, room=line.quantity - used, amount=_amount(db, line, found))
    if why:
        raise Conflict(why, code="gate_T5" if "gesperrt" in why else "line_piece", field="piece")
    row = VoucherLinePiece(line_id=line.id, piece_id=found.id, created_by=actor.id)
    db.add(row)
    db.flush()
    return row


def remove(db: Session, actor: UserProfile, order: Order, line_id: int, piece_nr: int) -> None:
    """Ein Stück von einer Position nehmen – bis zur Schlussrechnung."""
    from . import money
    money.lock(db, order)
    voucher, line = money._line(db, order, line_id)
    if money.issued(db, voucher):
        raise Conflict("Die Schlussrechnung ist gestellt – die Stücke der Positionen stehen fest.", code="issued")
    row = (db.query(VoucherLinePiece).join(Piece, Piece.id == VoucherLinePiece.piece_id)
           .filter(VoucherLinePiece.line_id == line.id, Piece.object_id == piece_nr,
                   VoucherLinePiece.is_active.is_(True)).one_or_none())
    if row is None:
        raise NotFound(f"Das Stück {objects.obj_nr(piece_nr)} steht nicht auf dieser Position.", field="piece")
    row.is_active = False
    db.flush()


def unbilled(db: Session, order: Order) -> list[Piece]:
    """►► **Gut zum Kunden geliefert, unser, auf keiner Position** – der Vorschlag für die Positionen (S3) und der
    Halt T7 bei «Eigentum geht an die Partei». ◄◄"""
    done = finished_customer(db, order)
    if not done:
        return []
    rows = db.query(Piece).filter(Piece.id.in_(list(done))).order_by(Piece.id).all()
    placed = on_line(db, [p.id for p in rows])
    ours = pieces.ours(db, rows)
    return [p for p in rows if ours[p.id] and p.id not in placed and done[p.id].outcome == "good"]


def sample_hint(db: Session, order: Order, voucher: Optional[Voucher], rows: list[VoucherLine]) -> Optional[str]:
    """►► **Ein Muster im Auftrag, eine Ware mit Preis** – gesagt vor dem Bauen, nicht erst beim Zuordnen (R27). ◄◄ Nur
    unsere Stücke; bis zur Schlussrechnung."""
    from . import money, steps
    if not any(ln.kind == "goods" and ln.price != 0 for ln in rows) or money.issued(db, voucher) \
            or money.cancelled_problem(db, order, voucher):
        return None
    found = steps_pieces(db, steps.load(db, order))
    ours = pieces.ours(db, found)
    hit = next((p for p in found if ours[p.id] and _sample(db, p)), None)
    return dfin.sample_hint(objects.obj_nr(hit.object_id)) if hit is not None else None


def halt_problem(db: Session, order: Order, voucher: Optional[Voucher]) -> Optional[str]:
    """►► **Tor T7 am Schluss** (E13) – vor der Schlussrechnung: jedes Stück des Auftrags ist abgeschlossen; geht das
    Eigentum an die Partei, steht jedes gelieferte Stück von uns auf einer Position; und keine Position zählt mehr, als gut
    geliefert ist (``short_lines``). ◄◄"""
    why = _open_piece(db, order, voucher)
    if why is not None:
        return why
    short = short_lines(db, voucher)
    if not short:
        return None
    line, there = short[0]
    return dfin.short_problem(line.pos, line.quantity, there, line.unit, rest=_rest_to_bill(db, voucher, short))


def _rest_to_bill(db: Session, voucher: Optional[Voucher], short: list[tuple[VoucherLine, Decimal]]) -> bool:
    """Bleibt etwas zu verrechnen ohne die Positionen, von denen nichts geliefert ist? Eine Rechnung über 0 gibt es nicht."""
    from . import money
    gone = {ln.id for ln, q in short if q <= 0}
    return sum((dm.line_net(ln.quantity, ln.price, voucher.currency) for ln in money.lines_of(db, voucher)
                if ln.id not in gone), Decimal(0)) > 0 if voucher is not None else False


def _open_piece(db: Session, order: Order, voucher: Optional[Voucher]) -> Optional[str]:
    """Das erste Stück, das noch nicht abgeschlossen oder keiner Position zugeordnet ist – als Satz."""
    from . import steps
    got = steps.load(db, order)
    if not applies(content_of(got)):
        return None
    live = live_of(db, order)
    for p in steps_pieces(db, got):
        if p.id not in live:
            return f"Das Stück {objects.obj_nr(p.object_id)} ist nicht abgeschlossen – zuerst «Abschliessen»."
    if voucher is not None and voucher.ownership == "party":
        left = unbilled(db, order)
        if left:
            return (f"Das Stück {objects.obj_nr(left[0].object_id)} ist geliefert und geht an die Partei – es steht "
                    "auf keiner Position.")
    return None


def short_lines(db: Session, voucher: Optional[Voucher]) -> list[tuple[VoucherLine, Decimal]]:
    """Die Lücken eines Belegs (``short_many``)."""
    return short_many(db, [voucher])[voucher.id] if voucher is not None else []


def short_many(db: Session, vouchers: list[Voucher]) -> dict[int, list[tuple[VoucherLine, Decimal]]]:
    """►►► **Die Positionen, die mehr zählen, als gut geliefert ist** – je Beleg (Position, gelieferte Menge). ◄◄◄ EINE Lücke:
    sie hält die Schlussrechnung an (T7) und lässt den Auftrag offen (``order_status``). Verglichen wird nur in derselben Einheit:
    mit den zugeordneten Stücken; ohne eines ist nichts geliefert, wenn ein passendes Stück Ausschuss wurde und keines hinausging
    (sonst weiss es das ERP nicht). Hat das Büro am Beleg einmal «Nur Geliefertes verrechnen» entschieden (``SHORT``), gilt eine
    Position ohne Artikel und ohne Stück nicht mehr als Lücke: zu welcher der Ausschuss gehörte, ist damit gesagt."""
    from . import money
    out: dict[int, list[tuple[VoucherLine, Decimal]]] = {v.id: [] for v in vouchers}
    reading.expect("voucher", out)
    lines = {v.id: money.lines_of(db, v) for v in vouchers}
    held = line_pieces(db, [ln.id for rows in lines.values() for ln in rows])
    bare = {v.order_id for v in vouchers if v.order_id and any(ln.kind == "goods" and not held[ln.id] for ln in lines[v.id])}
    lost, went = _fates(db, bare)
    known = {p.id: p for rows in (*held.values(), *lost.values(), *went.values()) for p in rows}
    units, whole = pieces.units(db, known.values()), pieces.left_whole(db, known.values())
    before = dict(db.query(Article.object_id, Article.replaces_object_id).filter(
        Article.object_id.in_({p.article_object_id for p in known.values()})).tuples()) if bare and known else {}
    settled = {int(v) for (v,) in db.query(Log.payload["voucher"].astext).filter(
        Log.event == SHORT, Log.payload["voucher"].astext.in_([str(i) for i in out]))} if lost else set()

    def fits(ln: VoucherLine, p: Piece) -> bool:
        return units[p.id] == ln.unit and ln.article_object_id in (None, p.article_object_id, before.get(p.article_object_id))
    for v in vouchers:
        for ln in lines[v.id]:
            here = held[ln.id]
            if here:
                there = sum((whole[p.id] for p in here), Decimal(0))
                if there < ln.quantity and all(units[p.id] == ln.unit for p in here):
                    out[v.id].append((ln, there))
            elif ln.kind == "goods" and (ln.article_object_id is not None or v.id not in settled) \
                    and any(fits(ln, p) for p in lost.get(v.order_id, ())) \
                    and not any(fits(ln, p) for p in went.get(v.order_id, ())):
                out[v.id].append((ln, Decimal(0)))
    return out


def _fates(db: Session, order_ids: set[int]) -> tuple[dict[int, list[Piece]], dict[int, list[Piece]]]:
    """Unsere Stücke, die in diesen Aufträgen nicht gut wurden (verschrottet, oder gesperrt abgeschlossen) – und die gut zum
    Kunden gingen. Was es nie gab, zählt nirgends."""
    ends = {i: dfin.live(_as_rows(rows)) for i, rows in _rows(db, sorted(order_ids)).items()}
    lost = {(o, p) for o, p in pieces.scrapped_in(db, order_ids) if p not in ends[o]}
    lost |= {(o, p) for o, done in ends.items() for p, d in done.items() if p is not None and d.outcome == "blocked"}
    went = {(o, p) for o, done in ends.items() for p, d in done.items() if p is not None and d.outcome == "good" and d.target == "customer"}
    ids = {p for _, p in lost | went}
    rows = {p.id: p for p in db.query(Piece).filter(Piece.id.in_(ids))} if ids else {}
    ours = pieces.ours(db, rows.values())

    def by_order(pairs: set[tuple[int, int]]) -> dict[int, list[Piece]]:
        out: dict[int, list[Piece]] = {}
        for o, p in sorted(pairs):
            if ours[p]:
                out.setdefault(o, []).append(rows[p])
        return out
    return by_order(lost), by_order(went)


def short_of(db: Session, order: Order, voucher: Optional[Voucher]) -> dict[int, Decimal]:
    """Die Positionen, die sich jetzt auf das Gelieferte kürzen lassen (``voucher_lines.id`` → gelieferte Menge)."""
    rows = short_lines(db, voucher)
    rest = _rest_to_bill(db, voucher, rows)
    short = {ln.id: q for ln, q in rows if q > 0 or rest}
    return short if short and _open_piece(db, order, voucher) is None else {}


def bill_delivered(db: Session, actor: UserProfile, order: Order, line_id: int, reason: Any) -> VoucherLine:
    """►►► **«Nur das Gelieferte verrechnen»** ◄◄◄ – die Position zählt danach, was gut geliefert ist (18 statt 20): weniger als
    zugesagt geht mit Grund, mehr nie. Ist von ihr nichts geliefert und bleibt sonst etwas zu verrechnen, fällt sie weg. Ist schon
    mehr angezahlt, als übrig bliebe, hält es an (``_assert_covered``). Der Grund steht als Abweichung am Auftrag. Bis zur Schlussrechnung."""
    from . import money
    policy.require(actor, "money.issue")
    text = _reason(reason)
    if text is None:
        raise Invalid("Warum wird weniger geliefert? Ein Satz genügt.", field="reason")
    money.lock(db, order)
    voucher, line = money._line(db, order, line_id)
    money.assert_not_cancelled(db, order, voucher)
    if money.issued(db, voucher):
        raise Conflict("Die Schlussrechnung ist gestellt – korrigiert wird mit einer Gutschrift.", code="issued")
    there = short_of(db, order, voucher).get(line.id)
    if there is None:
        raise Conflict(_open_piece(db, order, voucher) or f"Position {line.pos}: Alles ist geliefert, oder noch nichts zugeordnet. "
                       "Hier gibt es nichts zu kürzen.", code="short")
    was, now = dfin.counted(line.quantity, line.unit), dfin.counted(there, line.unit)
    said = (f"Position {line.pos}: {now} statt {was} geliefert und verrechnet." if there > 0 else
            f"Position {line.pos} «{line.text}»: {now} statt {was} geliefert, sie fällt weg.")
    with db.begin_nested():
        if there > 0:
            line.quantity = there
        else:
            line.is_active = False
            db.flush()
            money._recode(db, order, voucher)            # wie beim Entfernen einer Position (``money.drop_line``)
        db.flush()
        _assert_covered(db, voucher)
        db.add(OrderDeviation(order_id=order.id, kind="other", money=False, created_by=actor.id, reason=f"{said} {text}"))
        log.event(db, SHORT, order.object_id, {"voucher": voucher.id, "line": line.id})
    return line


def _assert_covered(db: Session, voucher: Voucher) -> None:
    """Ist mit Anzahlung und Teilrechnungen schon mehr gestellt, als der Auftrag jetzt zählt? Dann ginge die Schlussrechnung
    unter 0 – zuerst die frühere gutschreiben (``money.counted``: ganz gutgeschrieben zählt sie nicht mehr)."""
    from . import invoices
    over = -invoices.billable(db, voucher)
    if over <= 0:
        return
    last = invoices.earlier(db, voucher)[-1]
    raise Conflict(f"Schon gestellt sind {voucher.currency} {cur.shown(over, voucher.currency)} mehr, als danach übrig bleibt. Zuerst die "
                   f"{last['word']} {last['number']} ganz gutschreiben, dann hier kürzen.", code="invoiced")


# ─── Die Aufgabe ────────────────────────────────────────────────────────────────────────────────────

def _tasks(db: Session, staff: list) -> list[tasks.Task]:
    """►► **«Abschliessen»** (Lager) – je Auftrag EINE, solange ein Stück durch ist (oder gesperrt) und keinen Schluss
    hat. ◄◄"""
    from . import money as beleg
    from . import piece_release, shipping, steps
    open_ids = {o for (o,) in db.query(OrderPiece.order_id).filter(OrderPiece.released_at.is_(None)).distinct()}
    out: list[tasks.Task] = []
    # Eine Bestellung der Website hat ihre eigene Aufgabe («Bestellung versenden», ``shipping``) – bis ein Stück einzeln hinausging.
    web = {o for (o,) in db.query(WebOrder.order_id).filter(WebOrder.order_id.isnot(None))} - {o for (o,) in shipping.gone(db)}
    orders = db.query(Order).filter(Order.id.in_(open_ids - web)).all() if open_ids - web else []
    beleg.expect(orders)
    for order in orders:
        got = steps.load(db, order)
        if not applies(content_of(got)) or lock_of(db, order):
            continue
        live = live_of(db, order)
        ready = [u for u in got.prog.units if u is not None and u not in live and
                 (got.prog.blocked(u) or dfin.open_step(got.steps, got.prog, u) is None)]
        barred = [u for u in ready if got.prog.blocked(u)]
        if barred:                     # wartet eine Sperre nur auf die zweite Person, ist zuerst sie dran (am Stück)
            waiting = {p.id for p in db.query(Piece).filter(Piece.id.in_(barred)) if piece_release.waits(db, p)}
            ready = [u for u in ready if u not in waiting]
        if ready:
            since = max((f.created_at for f in got.facts), default=order.created_at)
            out.append(tasks.Task(key=KEY.format(order=order.object_id), object_id=order.object_id, part=PART,
                                  competence=competences.LAGER, since=since,
                                  timing=Timing(due=order.due, start=order.due)))
        out += proof_tasks(db, order, got, staff)
    return out


def proof_tasks(db: Session, order: Order, got: Any, staff: list) -> list[tasks.Task]:
    """R47: je Befund ohne Nachweis eine Aufgabe «bestätigen» – für die Fähigkeiten des Schritts, nie für wer es
    machte, und nur für wen sie auch bestätigen kann (``proofs.confirm``: gültiger Nachweis – oder der Admin)."""
    from . import proofs, steps
    found = proofs.findings(db, order, got)
    who = steps._object_ids(db, {f.by for f in found})
    facts = {f.id: f for f in got.facts}
    admins = {p.object_id for p in staff if policy.is_admin(p)}

    def skills(f: Any) -> tuple[str, ...]:
        return tuple(got.steps.get(f.step).get("who") or [])

    return [tasks.Task(key=f"proof:{order.object_id}:{f.fact}", object_id=order.object_id, part=PART,
                       competence=skills(f) or None, second=True,
                       since=facts[f.fact].created_at if f.fact in facts else order.created_at,
                       not_for=((who[f.by],) if f.by in who else ())
                       + tuple(o for o in proofs.unfit(db, order, skills(f), staff) if o not in admins))
            for f in found]


tasks.source(lambda db, staff, now: _tasks(db, staff))


# ─── Garantie und Gewährleistung am Stück (E13, U41) ────────────────────────────────────────────────

@dataclass(frozen=True)
class Cover:
    """Was ein geliefertes Stück deckt: Lieferdatum, «Gewährleistung bis», «Garantie bis» (ohne Garantie leer) – und, nach
    einer Reparatur, bis wann ihre Arbeit gedeckt ist."""

    delivered: Optional[date] = None
    legal_until: Optional[date] = None
    warranty_until: Optional[date] = None
    work_from: Optional[date] = None
    work_until: Optional[date] = None

    @property
    def device_until(self) -> Optional[date]:
        """Bis wann das Gerät selbst gedeckt ist – das spätere von Gewährleistung und Garantie."""
        return max((d for d in (self.legal_until, self.warranty_until) if d is not None), default=None)

    @property
    def until(self) -> Optional[date]:
        """Bis wann irgendetwas deckt – das Gerät oder die Arbeit der letzten Reparatur."""
        return max((d for d in (self.device_until, self.work_until) if d is not None), default=None)


def _extended(db: Session, found: Piece) -> int:
    """Die verkauften Verlängerungen eines Stücks in Monaten (Positionen auf nicht stornierten Belegen) – nach einer
    Rücknahme beginnt es neu."""
    from ..models import Cancellation
    back = (select(OrderFinish.id).where(OrderFinish.order_id == Voucher.order_id, OrderFinish.piece_id == found.id,
                                         OrderFinish.outcome == "returned").correlate(Voucher).exists())
    rows = (db.query(VoucherLine.warranty_months).join(Voucher, Voucher.id == VoucherLine.voucher_id)
            .filter(VoucherLine.warranty_piece_object_id == found.object_id, VoucherLine.is_active.is_(True), ~back,
                    ~db.query(Cancellation.id).filter(Cancellation.voucher_id == Voucher.id).exists()).all())
    return sum(m or 0 for (m,) in rows)


def cover(db: Session, found: Piece) -> Cover:
    """►► **Garantie und Gewährleistung eines Stücks** – das Gerät ab dem **Verkauf** bzw. der ersten Übergabe
    (``_sale``), nach ``domain/warranty``: privat oder Firma aus dem Auftrag der Lieferung, die AGB gelten mit einer
    angenommenen Offerte, die Garantie des Artikels plus jede Verlängerung. **Eine Reparatur danach deckt nur ihre
    Arbeit**, ab ihrem Abschluss; am Gerät des Kunden gibt es nur sie. Nie geliefert: leer. ◄◄"""
    from ..domain import warranty
    from . import loops
    rows = db.query(OrderFinish).filter(OrderFinish.piece_id == found.id).order_by(OrderFinish.id).all()
    trips = handed(rows).get(found.id)
    if not trips:
        return Cover()
    last = trips[-1]
    if found.id in loops.rented(db, [found]):
        return Cover(last.day)  # E15: vermietet ist nicht verkauft – es bleibt unseres, wir halten es instand
    if not pieces.ours(db, [found])[found.id]:
        return Cover(last.day, _legal_until(db, last, work=True))
    sale = sale_of(db, found, trips)
    article = db.query(Article).filter(Article.object_id == found.article_object_id).one_or_none()
    later = last if last.id != sale.id else None
    return Cover(sale.day, _legal_until(db, sale, work=False),
                 warranty.warranty_until(sale.day, article.warranty_months if article else None, _extended(db, found)),
                 work_from=later.day if later else None,
                 work_until=_legal_until(db, later, work=True) if later else None)


def sale_of(db: Session, found: Piece, trips: list[OrderFinish]) -> OrderFinish:
    """Mit welcher Übergabe das Gerät zum Kunden kam: die des Auftrags, auf dessen Position es steht, sonst die erste,
    die keine Miete war."""
    from . import loops
    placed = on_line(db, [found.id]).get(found.id)
    sold_in = placed[1].order_id if placed is not None else None
    by_line = next((r for r in trips if r.order_id == sold_in), None)
    return by_line or next((r for r in trips if loops.rent_of(db, db.get(Order, r.order_id)) is None), trips[-1])


def _legal_until(db: Session, trip: OrderFinish, *, work: bool) -> date:
    """«Gewährleistung bis» einer Übergabe – nach dem Auftrag, zu dem sie gehört; ``work``: nur die Arbeit daran."""
    from ..domain import warranty
    from . import money, offers
    order = db.get(Order, trip.order_id)
    accepted = offers.acceptance_of(db, money.voucher_of(db, order)) is not None
    return warranty.legal_until(trip.day, private=not order.business, used=False, terms_accepted=accepted,
                                country=money.billing(db, order).get("country") or None, work=work)


def claim_problem(db: Session, line: VoucherLine, day: date) -> Optional[tuple[str, str]]:
    """►► **Ein Garantiefall an einer Position** – Preis 0, Grund «Garantie», das Stück geliefert und noch gedeckt
    (``domain/finish.claim_problem``); (Feld, Satz) oder ``None``. Geprüft beim Speichern der Position. ◄◄"""
    if line.claim_piece_object_id is None:
        return None
    found = db.query(Piece).filter(Piece.object_id == line.claim_piece_object_id).one_or_none()
    if found is None:
        return "claim_piece", f"Ein Stück {objects.obj_nr(line.claim_piece_object_id)} gibt es nicht."
    c = cover(db, found)
    return dfin.claim_problem(price=line.price, zero_reason=line.zero_reason,
                              word=objects.obj_nr(found.object_id), delivered=c.delivered is not None,
                              covered_until=c.until, day=day)


# ─── Die Ansicht ────────────────────────────────────────────────────────────────────────────────────

@reading.once()
def view(db: Session, actor: UserProfile, order: Order) -> Any:
    """►► **Der Schluss eines Auftrags** – je Stück Stand, Ziele, warum nicht, die KE; die Papiere; die Befunde. ◄◄"""
    from ..schemas.finish import FindingOut, FinishOut, FinishPaperOut, FinishUnitOut
    from . import finish_papers as fp
    from . import piece_release, proofs, steps
    got = steps.load(db, order)
    content = content_of(got)
    if not applies(content):
        return FinishOut(applies=False, papers=[], units=[], deliveries=[], protocols=[], delivery_due=[],
                         findings=[], unbilled=[])
    rows = units(db, order, got)
    labels = record_labels.labels(db, {u.seen.piece.object_id for u in rows})
    who = steps.names(db, {u.done.by for u in rows if u.done and u.done.by})
    nr = {p.id: p.object_id for p in steps_pieces(db, got)}
    out: list[FinishUnitOut] = []
    for u in rows:
        p = u.seen.piece
        ke = fp.conformity_of(db, p)
        named = labels.get(p.object_id)
        row = db.get(OrderFinish, u.done.id) if u.done else None
        out.append(FinishUnitOut(
            piece=p.object_id, origin=p.origin, blocked=u.blocked, targets=u.targets, problem=u.problem, locked=u.locked,
            risk=u.risk if not u.done else None,
            hold=piece_release.waits(db, p) if u.blocked and not u.done else None,
            label=named.name if named else "",
            trace=steps._trace(db, p), finish=u.done.id if u.done else None, target=u.done.target if u.done else None,
            day=u.done.day if u.done else None, by=who.get(u.done.by) if u.done else None,
            undo_problem=undo_problem(db, order, row) if row else None, conformity=ke.state, conformity_doc=ke.number,
            conformity_needed=fp.conformity_wanted(db, got, p),
            conformity_problem=fp.conformity_problem(db, order, got, p) if ke.state not in ("waiting", "signed")
            else None))
    paper = lambda r: FinishPaperOut(number=r.doc.object_id, n=r.n, pieces=[nr.get(i, i) for i in r.pieces])  # noqa: E731
    found = proofs.findings(db, order, got)
    names = steps.names(db, {f.by for f in found})
    through = fp._through(db, order, got)
    return FinishOut(
        applies=True, good=tpl.finish_good(content), papers=tpl.finish_papers(content), units=out,
        deliveries=[paper(r) for r in fp.papers_of(db, order.object_id, fp.DELIVERY_FIELD)],
        protocols=[paper(r) for r in fp.papers_of(db, order.object_id, fp.PROTOCOL_FIELD)],
        delivery_due=[p.object_id for p in fp.delivery_due(db, order)],
        protocol_rows=_protocol_rows(db, actor, order, got, through, labels),
        protocol_problem=None if through else "Kein Stück ist durch jeden Schritt.",
        findings=[FindingOut(fact=f.fact, step=f.step, place=got.steps.place(f.step), what=f.what, piece=nr.get(f.piece) if f.piece else None,
                             by=names.get(f.by, "")) for f in found],
        unbilled=[p.object_id for p in unbilled(db, order)])


def _protocol_rows(db: Session, actor: UserProfile, order: Order, got: Any, through: list[Piece],
                   labels: dict[int, Any]) -> list[Any]:
    """Je Stück, das durch ist: das Protokoll, das gilt, der Vorschlag für «gültig bis» und was es ablöst – nur, wenn die
    Vorlage Prüfprotokolle wählt."""
    from ..schemas.finish import ProtocolRowOut
    from . import deadlines
    from . import finish_papers as fp
    if "protocol" not in tpl.finish_papers(content_of(got)):
        return []
    good = fp.counting(db, order)
    out = []
    for p in through:
        paper, named = good.get((order.object_id, p.id)), labels.get(p.object_id)
        out.append(ProtocolRowOut(
            piece=p.object_id, label=named.name if named else "", document=paper.doc.object_id if paper else None,
            exam=bool(deadlines.exam_arts(db, order, p)), proposed=deadlines.proposal(db, p, fp.tested_on(got, p.id))["until"],
            replaces=[f"{r.art} (gültig bis {clock.day(r.until)})" for r in deadlines.replaced_by(db, order, p, actor)]))
    return out


def claims(db: Session, company: int, year: int) -> list[Any]:
    """►► **Die Garantiefälle eines Jahres** an einer eigenen Gesellschaft – je Position mit Stück und Grund
    «Garantie» auf einem nicht stornierten Beleg: Auftrag, Stück, Artikel, Tag, Minuten des Auftrags. ◄◄"""
    from ..models import Cancellation
    from ..schemas.finish import ClaimOut
    from . import task_time
    rows = (db.query(VoucherLine, Order).join(Voucher, Voucher.id == VoucherLine.voucher_id)
            .join(Order, Order.id == Voucher.order_id)
            .filter(Voucher.company_object_id == company, VoucherLine.is_active.is_(True),
                    VoucherLine.claim_piece_object_id.isnot(None),
                    ~db.query(Cancellation.id).filter(Cancellation.voucher_id == Voucher.id).exists())
            .order_by(VoucherLine.id).all())
    hits = [(ln, o) for ln, o in rows if clock.local_day(ln.created_at).year == year]
    labels = record_labels.labels(db, {ln.claim_piece_object_id for ln, _ in hits})
    out = []
    for ln, o in hits:
        named = labels.get(ln.claim_piece_object_id)
        out.append(ClaimOut(order=o.object_id, piece=ln.claim_piece_object_id, day=clock.local_day(ln.created_at),
                            label=named.name if named else "",
                            minutes=sum(task_time.of_objects(db, [o.object_id]).values())))
    return out
