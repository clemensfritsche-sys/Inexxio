"""►►► **Eine Sperre an einem sicherheitsrelevanten Stück hebt eine zweite Person auf** (Inhaber 22.12.2026). ◄◄◄

EINE Regel (``domain/piece.release_problem``) auf jedem Weg: Berichtigen, Zurücknehmen (auch gleich danach), am Stück
aufheben, Greifen – und nicht über einen zurückgenommenen Schluss. Sonst genügt eine Person mit Grund."""

from __future__ import annotations

import pytest

from app.domain import piece as dp
from app.domain.errors import Conflict
from app.schemas.step import AnswerIn
from app.services import checking, finish, piece_release, pieces, steps, tasks

from . import test_e11_pruefen as e11
from .test_e11_pruefen import PART, YES, _order, _state, flow, make_order, ok

db, staff, welder, painter, _today = e11.db, e11.staff, e11.welder, e11.painter, e11._today

SAFE = {**PART, "safety": True}
STOP = {**YES, "if_bad": "block", "rework_max": None}
KEY = "piece-release:{}"


def _blocked(db, who, article=SAFE):
    """Ein Stück, das ``who`` mit «nicht gut» gesperrt hat."""
    order, (a,) = _order(db, who, flow(first_checks=(STOP,)), article=article)
    fact = steps.done(db, who, order, 1, a.object_id, scanned=True, answers=[ok(0, False)])
    assert _mark(db, a) == "blocked"
    return order, a, fact


def _mark(db, piece):
    return pieces._latest_marks(db, [piece.id]).get(piece.id)


def _correct(db, who, order, value=True):
    last = steps.load(db, order).answers[-1]
    return checking.correct(db, who, order, last.id, AnswerIn(point=0, values=[value]), "Vertippt")


def _task(db, piece):
    return next((t for t in tasks.collect(db) if t.key == KEY.format(piece.object_id)), None)


def test_the_rule_names_who_may_and_what_is_missing():
    assert dp.release_problem(False, True, False, []) is None
    assert dp.release_problem(True, False, True, []) is None
    assert "Lena oder Karl" in dp.release_problem(True, True, True, ["Lena", "Karl"])
    nobody = dp.release_problem(True, True, True, [], ["Schweissen"])
    assert "niemand" in nobody and "Schweissen" in nobody and "bleibt" in nobody


def test_correcting_a_slip_is_recorded_but_the_second_person_lifts(db, staff, welder):
    order, a, _ = _blocked(db, staff)
    assert _task(db, a) is None                      # der Befund gilt: nichts zu tun
    _correct(db, staff, order)
    assert _state(db, order, a, 1) == "done" and _mark(db, a) == "blocked"
    task = _task(db, a)
    assert task.object_id == a.object_id and tasks.may(welder, task) and not tasks.may(staff, task)
    row = next(p for p in steps.view(db, staff, order).pieces if p.object_id == a.object_id)
    assert row.release_waits and "Sepp Schweisser" in row.release_problem
    assert "Vertippt" in piece_release.note(db, a, piece_release.hold(db, a))
    with pytest.raises(Conflict) as exc:
        pieces.unblock(db, staff, a, "Vertippt")
    assert exc.value.code == "second_person" and "Sepp Schweisser" in exc.value.detail
    pieces.unblock(db, welder, a, "Nachgemessen")
    assert _mark(db, a) == "released" and _task(db, a) is None
    assert _state(db, order, a, 2) == "next"


def test_the_second_person_correcting_lifts_at_once(db, staff, welder):
    order, a, _ = _blocked(db, staff)
    _correct(db, welder, order)
    assert _mark(db, a) == "released" and _task(db, a) is None


def test_who_judged_first_is_never_the_second_person(db, staff, welder):
    """Gut (A), berichtigt auf nicht gut (B, sperrt), wieder gut (A): A hat hier geprüft – die Sperre bleibt."""
    order, (a,) = _order(db, staff, flow(first_checks=(STOP,)), article=SAFE)
    steps.done(db, staff, order, 1, a.object_id, scanned=True, answers=[ok(0, True)])
    _correct(db, welder, order, False)
    assert _mark(db, a) == "blocked"
    _correct(db, staff, order, True)
    assert _mark(db, a) == "blocked"


def test_undo_within_a_minute_does_not_lift_alone(db, staff, welder):
    order, a, fact = _blocked(db, staff)
    steps.undo(db, staff, order, fact.id)            # gleich danach, ohne Grund
    assert _mark(db, a) == "blocked" and _task(db, a) is not None
    order, b, fact = _blocked(db, staff)
    steps.undo(db, welder, order, fact.id, "Falsches Stück")
    assert _mark(db, b) == "released"


def test_grip_needs_the_second_person_too(db, staff, welder):
    order, a, _ = _blocked(db, staff)
    pieces.let_go(db, staff, order, a)
    other = make_order(db, staff)
    with pytest.raises(Conflict) as exc:
        pieces.grip(db, staff, other, a, "Brauche ich")
    assert exc.value.code == "second_person" and exc.value.field == "piece"
    pieces.grip(db, welder, other, a, "Nachgemessen")
    assert _mark(db, a) == "released"


def test_a_finish_taken_back_leaves_the_block(db, staff):
    order, a, _ = _blocked(db, staff)
    row = finish.finish(db, staff, order, a.object_id, "stay", scanned=True)
    finish.undo(db, staff, order, row.id, "Doch nicht")
    assert _mark(db, a) == "blocked"
    assert a.id in [p.id for p in pieces.of_order(db, order)]


def test_blocked_by_hand_any_other_staff_lifts_and_nobody_is_said(db, staff, painter, monkeypatch):
    _, (a,) = _order(db, staff, flow(), article=SAFE)
    pieces.block(db, staff, a, "Riss")
    assert _task(db, a) is None                      # von Hand gesperrt ist eine Entscheidung
    with monkeypatch.context() as m:
        m.setattr(tasks, "staff_of", lambda _db: [staff])
        assert "niemand" in piece_release.problem(db, staff, a)
    pieces.unblock(db, painter, a, "Kein Riss, Schmutz")
    assert _mark(db, a) == "released"


def test_without_safety_one_person_with_a_reason_is_enough(db, staff):
    order, a, _ = _blocked(db, staff, article=PART)
    _correct(db, staff, order)
    assert _mark(db, a) == "released"
    pieces.block(db, staff, a, "Kratzer")
    pieces.unblock(db, staff, a, "Poliert")
    assert _mark(db, a) == "released"


def test_a_waiting_release_comes_before_the_finish(db, staff, welder):
    """Wartet die Sperre nur noch auf die zweite Person, bietet der Auftrag nicht «Abschliessen: Bleibt bei uns» als das
    Nächste an, sondern nennt die Sperre. Gegenprobe: gilt der Befund, ist der Schluss dran."""
    order, a, _ = _blocked(db, staff)
    todo = lambda: {t.key for t in tasks.collect(db)}  # noqa: E731
    unit = lambda: finish.view(db, staff, order).units[0]  # noqa: E731
    assert finish.KEY.format(order=order.object_id) in todo() and unit().hold is None
    _correct(db, staff, order)
    assert finish.KEY.format(order=order.object_id) not in todo() and KEY.format(a.object_id) in todo()
    assert "Vertippt" in unit().hold and "zweite Person" in unit().hold
    pieces.unblock(db, welder, a, "Nachgemessen")
    assert unit().hold is None
