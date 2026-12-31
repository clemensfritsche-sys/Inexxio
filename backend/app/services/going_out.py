"""►►► **Eine Kontrolle, bevor etwas hinausgeht – EINE Stelle für alle Ausgänge** (Inhaber U131, U89; T5, T10). ◄◄◄

Die Ausgänge: der **Schluss** «zum Kunden» (``finish``, auch «Versendet» für die Website), das **Umlagern** von Hand
(``pieces.move_by_hand``) und das **Material an einem Auftrag ohne Stück** (``steps.done``): dort ist es verbaut und beim
Kunden, ohne dass je ein Schluss käme. Was in ein Gerät eingebaut wird, prüft der Schluss des Geräts.

Jeder fragt ``look`` und weist mit ``domain/going_out.assert_out`` ab. Zum Lieferanten geht alles frei; bei jemandem, von
dem wir nicht wissen, ob er Kunde ist, wird aus «nie» ein «nur mit Grund» (ein neuer Prüfer). Der Grund steht als Abweichung am
Auftrag und am Stück (``noted``); er gilt, bis wieder daran gearbeitet wird."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from typing import Any, Iterable, Optional

from sqlalchemy import text, tuple_
from sqlalchemy.orm import Session

from ..core import clock
from ..domain import finish as dfin
from ..domain import gates, words
from ..domain import going_out as dg
from ..domain import piece as dp
from ..domain.errors import Invalid
from ..models import (CheckAnswer, Document, DocumentRef, MoneyEvent, Order, OrderDeviation, Piece, PieceMove, StepFact, StepUse,
                      UserProfile, Version)
from . import objects, people, pieces, removals

_LIVE_FACT = "NOT EXISTS (SELECT 1 FROM step_facts x WHERE x.undoes_id = step_facts.id)"
_LIVE_ANSWER = "NOT EXISTS (SELECT 1 FROM check_answers x WHERE x.corrects_id = check_answers.id)"


# ─── Was am Stück geschah ───────────────────────────────────────────────────────────────────────────

def _facts(db: Session, rows: Iterable[Piece]) -> dict[int, list[StepFact]]:
    """►► **Jedes gültige «erledigt» am Stück**, in jedem Auftrag – an einem abgeteilten auch, was am Ganzen geschah, bevor
    es abgeteilt wurde (``pieces.split`` nimmt nur den laufenden Auftrag mit). ◄◄"""
    rows = list(rows)
    by_id, todo = {p.id: p for p in rows}, rows
    for _ in range(pieces.DEPTH_MAX):
        up = {p.parent_id for p in todo if p.parent_id} - set(by_id)
        if not up:
            break
        todo = db.query(Piece).filter(Piece.id.in_(up)).all()
        by_id |= {p.id: p for p in todo}
    of = defaultdict(list)
    for f in db.query(StepFact).filter(StepFact.piece_id.in_(by_id), StepFact.kind == "done", text(_LIVE_FACT)).order_by(StepFact.id):
        of[f.piece_id].append(f)
    out: dict[int, list[StepFact]] = {}
    for p in rows:
        found, at = list(of[p.id]), p
        while at.parent_id in by_id:
            found += [f for f in of[at.parent_id] if f.created_at < at.created_at]
            at = by_id[at.parent_id]
        out[p.id] = found
    return out


def _inside(db: Session, rows: list[Piece]) -> tuple[dict[int, list[Piece]], dict[int, list[StepFact]]]:
    """Je Stück alles, was darin steckt (auch das, was in einem Teil steckt; ohne Ausgebautes und Betriebsmittel), und je
    Stück und Teil, was daran geschah."""
    facts: dict[int, list[StepFact]] = {}
    parts: dict[int, dict[int, Piece]] = {}
    todo = rows
    for _ in range(pieces.DEPTH_MAX):
        todo = [p for p in todo if p.id not in facts]
        if not todo:
            break
        new = _facts(db, todo)
        facts |= new
        carrier = defaultdict(set)
        for p, found in new.items():
            for f in found:
                carrier[f.id].add(p)
        took = db.query(StepUse).filter(StepUse.fact_id.in_(carrier), StepUse.quantity.isnot(None)).all() if carrier else []
        gone = removals.gone(db, [u.id for u in took])
        took = [u for u in took if u.quantity > gone.get(u.id, 0)]
        found_ = {p.id: p for p in db.query(Piece).filter(Piece.id.in_({u.piece_id for u in took}))} if took else {}
        parts |= {p: {} for p in new}
        for u in took:
            for p in carrier[u.fact_id]:
                parts[p][u.piece_id] = found_[u.piece_id]
        todo = list(found_.values())

    def all_in(at: int, seen: dict[int, Piece]) -> dict[int, Piece]:
        for i, p in parts.get(at, {}).items():
            if i not in seen:
                seen[i] = p
                all_in(i, seen)
        return seen
    return {p.id: list(all_in(p.id, {}).values()) for p in rows}, facts


def _safety(db: Session, rows: Iterable[Piece]) -> set[int]:
    rows = list(rows)
    keys = {(p.article_object_id, p.version_n) for p in rows}
    safe = {(v.thing_object_id, v.n) for v in db.query(Version).filter(tuple_(Version.thing_object_id, Version.n).in_(keys))
            if (v.content or {}).get("safety")} if keys else set()
    return {p.id for p in rows if (p.article_object_id, p.version_n) in safe}


def _work(db: Session, facts: dict[int, list[StepFact]]) -> dict[int, list[dg.Work]]:
    ids = {f.id for found in facts.values() for f in found}
    judged: dict[int, bool] = {}
    for a in (db.query(CheckAnswer).filter(CheckAnswer.fact_id.in_(ids), CheckAnswer.good.isnot(None), text(_LIVE_ANSWER)) if ids else []):
        judged[a.fact_id] = judged.get(a.fact_id, True) and bool(a.good)
    return {p: [dg.Work(f.order_id, f.step, f.created_at, judged.get(f.id)) for f in found] for p, found in facts.items()}


def _certificates(db: Session, rows: list[Piece]) -> dict[int, Any]:
    """Je Stück, von wann sein Zeugnis ist – das Dokument, nicht der Eintrag: ein Teil trägt das des Ganzen."""
    found = dict(db.query(DocumentRef.object_id, Document.created_at).join(Document, Document.id == DocumentRef.document_id).filter(
        DocumentRef.object_id.in_([p.object_id for p in rows]), DocumentRef.field == pieces.CERTIFICATE_FIELD,
        DocumentRef.is_active.is_(True), Document.deleted_at.is_(None)).order_by(DocumentRef.id).all()) if rows else {}
    return {p.id: found.get(p.object_id) for p in rows}


# ─── Die Kontrolle ──────────────────────────────────────────────────────────────────────────────────

def look(db: Session, rows: Iterable[Piece], order: Optional[Order] = None) -> dict[int, dg.Look]:
    """►►► **Was an diesen Stücken gegen «hinaus» spricht** ◄◄◄ (je ``pieces.id``): ein gesperrtes Teil darin (nie);
    Tragendes – das Stück selbst oder ein Teil darin – ohne gute Prüfung (mit Grund). Eine gute Prüfung des Ganzen gilt
    auch für das, was darin steckt. ``order``: ein dort schon gegebener Grund gilt, bis wieder daran gearbeitet wird. Die
    Zahl der Abfragen wächst mit den Ebenen, nie mit den Stücken."""
    rows = list(rows)
    if not rows:
        return {}
    inside, facts = _inside(db, rows)
    every = {p.id: p for p in [*rows, *(q for found in inside.values() for q in found)]}
    marks, safe = pieces._latest_marks(db, every), _safety(db, every.values())
    work, papers = _work(db, facts), _certificates(db, list(every.values()))
    mine, given = pieces.ours(db, rows), noted(db, rows, order)
    good = {i: dg.checked(work.get(i, []), papers[i]) for i in every}

    def ask(p: Piece) -> Optional[str]:
        done = [w.at for w in work[p.id]]
        if good[p.id] or not mine[p.id] and not done:      # ein Stück des Kunden, an dem niemand etwas tat, geht, wie es kam
            return None
        if p.id in given and all(at < given[p.id] for at in done):
            return None
        if p.id in safe:
            return dg.unchecked_text(work[p.id])
        part = next((q for q in inside[p.id] if q.id in safe and not good[q.id]), None)
        return dg.unchecked_text(work[part.id], objects.obj_nr(part.object_id)) if part else None

    def never(p: Piece) -> Optional[str]:
        part = next((q for q in inside[p.id] if marks.get(q.id) == "blocked"), None)
        return gates.check("T5", objects.obj_nr(p.object_id), False, objects.obj_nr(part.object_id) if part else None)

    return {p.id: dg.Look(never=never(p), ask=(why := ask(p)), unchecked=why is not None) for p in rows}


def by_hand(db: Session, found: Piece, holder: int) -> tuple[Optional[Order], dg.Look]:
    """►► **Umlagern**: der laufende Auftrag und was dagegen spricht. ◄◄ Zum Kunden seines Auftrags zählt auch, was dort offen
    ist (das Schloss, sonst der erste offene Schritt, U89)."""
    from . import finish, steps
    seen = pieces.seen(db, found)
    order = db.get(Order, seen.order.order_id) if seen.order is not None else None
    who = _recipient(db, order, seen.facts.chain, holder)
    if who in ("inside", "supplier"):
        return order, dg.Look()
    got = look(db, [found], order)[found.id]
    if who == "own_customer" and order is not None:
        state = steps.load(db, order)
        open_ = finish.lock_of(db, order) or dfin.open_step(state.steps, state.prog, found.id)
        got = replace(got, ask=" ".join(x for x in (open_, got.ask) if x) or None)
    if not pieces.ours(db, [found], sale=True)[found.id]:   # sein eigenes Stück bekommt der Kunde immer zurück
        return order, _softer(got)
    stop, version = gates.check("T5", objects.obj_nr(found.object_id), seen.facts.mark == "blocked"), None
    if not stop:
        version = gates.check("T10", *finish.version_args(db, found))
    if stop or version:
        got = replace(got, never=stop or version, gate="T5" if stop else "T10")
    return order, _softer(got) if who == "unknown" else got


def _softer(got: dg.Look) -> dg.Look:
    """Aus «nie» wird «nur mit Grund»."""
    return replace(got, never=None, ask=" ".join(x for x in (got.never, got.ask) if x) or None)


def _recipient(db: Session, order: Optional[Order], now: tuple[dp.Holder, ...], holder: int) -> str:
    """►► **Wer es bekommt** ◄◄ – ``inside`` (bei uns, oder es ist schon bei ihm) · ``own_customer`` (der Kunde des laufenden
    Auftrags oder seine Firma) · ``customer`` (hatte je einen Auftrag) · ``supplier`` (schickte uns eine Rechnung oder Ware) ·
    ``unknown`` (keines davon, oder beides). Steckt das Stück in einem Auftrag, geht es zu jemandem, der nie Kunde war, zur
    Arbeit: wie zum Lieferanten."""
    chain = pieces._chain(pieces._nodes(db, {holder}), holder)
    if not dp.outside(chain):
        return "inside"
    to = _house(db, chain[-1].object_id)
    if dp.outside(now) and now[-1].object_id in to:
        return "inside"
    if order is not None and order.party_object_id in to:
        return "own_customer"
    customer = db.query(Order.id).filter(Order.party_object_id.in_(to)).first() is not None
    if order is not None and not customer:
        return "supplier"
    supplier = (db.query(MoneyEvent.id).filter(MoneyEvent.party_object_id.in_(to),
                                               MoneyEvent.kind.in_(("supplier_invoice", "import"))).first() is not None
                or db.query(Piece.id).filter(Piece.party_object_id.in_(to), Piece.origin == "supplier").first() is not None)
    return "unknown" if customer == supplier else "customer" if customer else "supplier"


def _house(db: Session, nr: int) -> set[int]:
    """Die Person oder Firma, mit ihrer Firma und allen, die dazu gehören."""
    firm = db.query(UserProfile.company_object_id).filter(UserProfile.object_id == nr).scalar() or nr
    return {nr, firm} | {i for i, in db.query(UserProfile.object_id).filter(UserProfile.company_object_id == firm)}


def built_in(db: Session, actor: UserProfile, order: Order, unit: Optional[Piece], taken: list[StepUse], risk: Any) -> None:
    """►► **Material, das ein Schritt nimmt** ◄◄ – ein gesperrtes Teil darin nie. Hat der Auftrag kein Stück und ist er für
    jemanden ausserhalb, ist es damit beim Kunden: Tragendes ohne gute Prüfung nur mit Grund."""
    ids = {u.piece_id for u in taken if u.quantity is not None}
    if not ids:
        return
    rows, why = db.query(Piece).filter(Piece.id.in_(ids)).order_by(Piece.id).all(), reason_of(risk)
    out = unit is None and pieces.outside(db, order.party_object_id)
    looks = look(db, rows, order)
    for p in rows:
        got = looks[p.id]
        got = got if out else replace(got, ask=None)
        dg.assert_out(got, why, "risk")
        if got.ask and why:
            note(db, actor, order, p, why)


# ─── Der Grund ──────────────────────────────────────────────────────────────────────────────────────

def reason_of(raw: Any, field: str = "risk") -> Optional[str]:
    why = str(raw or "").strip()
    if len(why) > dg.REASON_MAX:
        raise Invalid(f"Der Grund hat höchstens {dg.REASON_MAX} Zeichen.", field=field)
    return why or None


def note(db: Session, actor: UserProfile, order: Order, found: Piece, why: str) -> None:
    """Der Grund als Abweichung am Auftrag, mit Namen und Stück."""
    db.add(OrderDeviation(order_id=order.id, kind="other", piece_id=found.id, reason=dg.MARK + why, created_by=actor.id))
    db.flush()


def noted(db: Session, rows: Iterable[Piece], order: Optional[Order]) -> dict[int, Any]:
    """Je Stück, wann in diesem Auftrag zuletzt ein Grund gegeben wurde."""
    if order is None:
        return {}
    return dict(db.query(OrderDeviation.piece_id, OrderDeviation.created_at).filter(
        OrderDeviation.order_id == order.id, OrderDeviation.piece_id.in_([p.id for p in rows]),
        OrderDeviation.reason.startswith(dg.MARK, autoescape=True)).order_by(OrderDeviation.id).all())


def shown(db: Session, found: Piece) -> Optional[str]:
    """►► **«Ohne gute Prüfung hinaus»** am Stück ◄◄ – der jüngste Grund mit Name und Tag, aus einem Auftrag oder vom
    Umlagern. Bleibt stehen, auch wenn das Stück zurückkommt."""
    last = max((r for model in (OrderDeviation, PieceMove) if (r := db.query(model).filter(
        model.piece_id == found.id, model.reason.startswith(dg.MARK, autoescape=True)).order_by(model.id.desc()).first())),
        key=lambda r: r.created_at, default=None)
    if last is None:
        return None
    who = db.get(UserProfile, last.created_by) if last.created_by else None
    return words.joined([last.reason.removeprefix(dg.MARK), people.name(who) if who else None, clock.day(clock.local_day(last.created_at))])
