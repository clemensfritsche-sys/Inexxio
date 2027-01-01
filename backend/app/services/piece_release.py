"""►►► **Wer hebt eine Sperre auf?** (Inhaber 22.12.2026) – EINE Regel für alle Wege. ◄◄◄

Bei einem **sicherheitsrelevanten** Artikel hebt die Sperre eine **zweite Person** auf, nie wer gesperrt oder den
Befund gegeben hat; sonst genügt eine Person mit Grund (R17). Die Regel steht in ``domain/piece.release_problem``; hier
steht nur, wer beteiligt war und wer es darf (``competences.able`` – dieselbe Form wie bei T3, T8, T9). Gefragt wird sie
beim Berichtigen und Zurücknehmen (``checking.lift_if_gone``: die Antwort gilt, die Sperre bleibt), am Stück
(``pieces.unblock``) und beim Greifen (``pieces.grip``).

**Der kurze Weg nach einem Vertipper**: gilt der Befund nicht mehr und das Stück ist noch gesperrt, entsteht von selbst
eine Aufgabe am Stück für die zweite Person (``piece-release:<Stück>``) – abgeleitet, nichts gespeichert.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..domain import competences as comp
from ..domain import gates, policy
from ..domain import piece as dp
from ..models import CheckAnswer, Order, Piece, PieceMark, StepFact, UserProfile
from . import objects, people, tasks, versions

KEY = "piece-release:{piece}"
PART = "sperre"
#: Wer einen Rückruf beendet (``policy.RULES``) – hier und bei «Rückruf aufheben».
LIFT = "recall.clear"


@dataclass(frozen=True)
class Hold:
    """Eine geltende Sperre: ihre Marke, der Befund dahinter (leer: von Hand), wer beteiligt war, wer sie aufheben darf."""

    mark: PieceMark
    order: Optional[Order]
    step: int
    fact_id: Optional[int]
    involved: frozenset[int]
    skills: tuple[str, ...]


def safety(db: Session, found: Piece) -> bool:
    v = versions.by_n(db, found.article_object_id, found.version_n)
    return bool(v is not None and (v.content or {}).get("safety"))


def hold(db: Session, found: Piece, mark: Optional[PieceMark] = None) -> Optional[Hold]:
    """Die geltende Sperre des Stücks – ``None``: es ist nicht gesperrt. ``mark``: eine, die nur noch für den Rückruf gilt."""
    from . import pieces
    mark = mark or pieces.mark_of(db, found)
    if mark is None or mark.kind != "blocked":
        return None
    by = {mark.created_by} - {None}
    row = (db.query(CheckAnswer, StepFact, Order).join(StepFact, StepFact.id == CheckAnswer.fact_id)
           .join(Order, Order.id == StepFact.order_id)
           .filter(StepFact.piece_id == found.id, CheckAnswer.good.is_(False)).order_by(CheckAnswer.id.desc()).first())
    if row is None or not mark.reason.startswith(f"Auftrag {objects.obj_nr(row[2].object_id)}: "):
        return Hold(mark, None, 0, None, frozenset(by), ())
    from . import steps
    _, fact, order = row
    rows = steps.load(db, order).steps
    skills = tuple(rows[fact.step - 1].get("who") or ()) if fact.step <= len(rows) else ()
    return Hold(mark, order, fact.step, fact.id, frozenset(by | _judges(db, fact.id)), skills)


def _judges(db: Session, fact_id: int) -> set[int]:
    """Wer den Befund gab: jede Antwort auf einen Prüfpunkt, der einmal nicht gut war – ausser der gültigen guten."""
    rows = db.query(CheckAnswer).filter(CheckAnswer.fact_id == fact_id).all()
    bad = {a.point for a in rows if a.good is False}
    corrected = {a.corrects_id for a in rows}
    return {a.created_by for a in rows if a.point in bad and (a.id in corrected or a.good is False)
            and a.created_by is not None}


def problem(db: Session, actor: UserProfile, found: Piece, held: Optional[Hold] = None) -> Optional[str]:
    """►► **Warum ``actor`` die Sperre nicht aufhebt** – oder ``None`` (auch: nicht gesperrt). ◄◄"""
    held = held or hold(db, found)
    if held is None or not safety(db, found):
        return None

    def able(p: UserProfile) -> bool:
        return comp.able(p.competences, held.skills, admin=policy.is_admin(p))

    others = [people.name(p) for p in tasks.staff_of(db) if p.id not in held.involved and able(p)]
    return dp.release_problem(True, actor.id in held.involved, able(actor), others, held.skills)


def require(db: Session, actor: UserProfile, found: Piece, field: str) -> None:
    """Zweite Form von ``problem`` – weist ab (``domain/piece.assert_release``)."""
    dp.assert_release(problem(db, actor, found), field)


def recalls(db: Session, found: Piece, held: Optional[Hold]) -> bool:
    """Beendete das Aufheben einen offenen Rückruf?"""
    from . import recall
    return held is not None and recall.waits(db, found, held.mark.with_id or held.mark.id)


def lift_problem(db: Session, actor: UserProfile, found: Piece, held: Optional[Hold] = None) -> Optional[str]:
    """►► **Warum ``actor`` diese Sperre nicht AUFHEBT** ◄◄ – ``problem`` und dazu: ist noch jemand zu informieren, beendet es den Rückruf,
    und das macht das Büro (R85). Greifen fragt nur ``problem``: es beendet nichts."""
    held = held or hold(db, found)
    if (why := policy.problem(actor, LIFT)) and recalls(db, found, held):
        return why
    return problem(db, actor, found, held)


def require_lift(db: Session, actor: UserProfile, found: Piece, field: str) -> None:
    """Zweite Form von ``lift_problem`` – weist ab."""
    if not policy.may(actor, LIFT) and recalls(db, found, hold(db, found)):
        policy.require(actor, LIFT)
    require(db, actor, found, field)


def gone(db: Session, found: Piece, held: Optional[Hold]) -> bool:
    """►► **Gilt der Befund hinter der Sperre nicht mehr?** – berichtigt oder zurückgenommen, die Sperre steht noch. ◄◄"""
    if held is None or held.order is None:
        return False
    from . import steps
    got = steps.load(db, held.order)
    return found.id in got.prog.units and not any(
        gates.check("T4", got.steps, got.prog, n, found.id) for n in range(1, len(got.steps) + 1))


def waits(db: Session, found: Piece) -> Optional[str]:
    """►► **Wartet das Stück nur noch auf die zweite Person, oder aufs Büro?** – der Satz dazu, sonst ``None``. ◄◄ Dieselbe Bedingung
    wie die Aufgabe: solange gilt am Auftrag die Sperre als das Nächste, nicht «Abschliessen»."""
    held = hold(db, found)
    if not gone(db, found, held):
        return None
    second, office = safety(db, found), recalls(db, found, held)
    if not second and not office:
        return None
    who = "eine zweite Person" if second else f"«{comp.BUERO}»"
    return f"{note(db, found, held)}. Die Sperre hebt {who} auf, am Stück {objects.obj_nr(found.object_id)}."


def note(db: Session, found: Piece, held: Optional[Hold]) -> Optional[str]:
    """Was die zweite Person wissen muss: wer berichtigt oder zurückgenommen hat, und warum."""
    if not gone(db, found, held):
        return None
    last: Any = (db.query(CheckAnswer).filter(CheckAnswer.fact_id == held.fact_id, CheckAnswer.corrects_id.isnot(None))
                 .order_by(CheckAnswer.id.desc()).first())
    undone: Any = db.query(StepFact).filter(StepFact.undoes_id == held.fact_id).first()
    row, word = (undone, "zurückgenommen") if undone is not None else (last, "berichtigt")
    if row is None:
        return "Der Befund gilt nicht mehr."
    who = db.get(UserProfile, row.created_by) if row.created_by else None
    by = f" von {people.name(who)}" if who is not None else ""
    return f"Der Befund gilt nicht mehr: {word}{by}{f' – {row.reason}' if row.reason else ''}"


def _tasks(db: Session, staff: list, now: Any) -> list[tasks.Task]:
    """►► **«Sperre»** – je Stück, dessen Befund nicht mehr gilt, EINE Aufgabe für die zweite Person (sicherheitsrelevant) oder das Büro
    (Rückruf offen). ◄◄ Nur Sperren einer Prüfung: eine von Hand ist eine Entscheidung, keine offene Arbeit."""
    from . import pieces
    ids = [r[0] for r in db.execute(text(
        f"SELECT piece_id FROM (SELECT DISTINCT ON (piece_id) piece_id, kind, reason FROM {pieces.MARKED} k "
        "ORDER BY piece_id, id DESC) m WHERE kind = 'blocked' AND reason LIKE 'Auftrag %'"))]
    out: list[tasks.Task] = []
    for found in db.query(Piece).filter(Piece.id.in_(ids)).order_by(Piece.id) if ids else ():
        if waits(db, found) is None:
            continue
        held = hold(db, found)
        second, office = safety(db, found), recalls(db, found, held)
        never = db.query(UserProfile.object_id).filter(UserProfile.id.in_(held.involved)).all() if held.involved and second else []
        out.append(tasks.Task(key=KEY.format(piece=found.object_id), object_id=found.object_id, part=PART,
                              competence=comp.BUERO if office else held.skills or None, since=held.mark.created_at, second=second,
                              not_for=tuple(r[0] for r in never)))
    return out


tasks.source(_tasks)
