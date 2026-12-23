"""►►► **E10a «Schritte, Aufgaben, Zeit, Jetzt»** – R10, R28, R29, R36, R44, R49, R50, R57, Tor T2 am Schritt. ◄◄◄

Je Regel ein Test, je Wächter die Gegenprobe – ein Wächter, der nie anschlägt, ist von einem kaputten nicht zu
unterscheiden."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core import clock
from app.core.actor import act
from app.domain import article as art
from app.domain import piece as dp
from app.domain import steps as ds
from app.domain import template as tpl
from app.domain.errors import Conflict, Invalid
from app.models import StepFact, TaskTake
from app.services import articles, now, offers, orders, pieces, steps, task_time, tasks, templates
from tests.factories import house, new_person
from tests.runner import session
from tests.test_geld import make_order

DAY = date(2027, 3, 10)
PART = {"unit": "Stk", "trace": "none", "safety": False, "asset": False, "maturity": "series", "spec": ["Träger"]}
LOT = {**PART, "trace": "lot"}
FLOW = [
    {"what": "Demontieren", "who": ["Bauen"], "where": "here", "sometimes": False},
    {"what": "Strahlen", "who": ["Bauen"], "where": "away", "sometimes": True},
    {"what": "Prüfen", "who": ["Kranprüfung", "Elektrik"], "where": "here", "sometimes": False},
]
PLAIN = {"billing": "none", "start": {"pieces": "existing"}, "steps": FLOW, "finish": {"good": "stock"}}


@pytest.fixture
def db():
    s = session()
    house(s)
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture
def staff(db):
    who = new_person(db, "admin", first_name="Clemens", last_name="Fritsche")
    who.competences = ["Bauen", "Konstruieren"]
    act(db, "person", who.object_id, "test")
    return who


@pytest.fixture
def builder(db):
    who = new_person(db, "employee", first_name="Ueli", last_name="Bauer")
    who.competences = ["Bauen"]
    db.flush()
    return who


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


def _article(db, staff, content=PART, name="Kranträger"):
    found = articles.create(db, staff, name)
    articles.release(db, staff, found, content, "Erste Fassung", None, art.Change())
    return found


def _with_pieces(db, staff, count=2, content=PART, flow=PLAIN):
    found = _article(db, staff, content)
    made = pieces.receive(db, staff, found, pieces.Incoming(origin="found", count=count, reason="Anfangsbestand"))
    order = make_order(db, staff, content=flow)
    for p in made:
        pieces.grip(db, staff, order, p)
    return order, made


def _state(db, order, piece, n):
    _, prog, _ = steps.state(db, order)
    return prog.state[(piece.id if piece else None, n)]


# ── Die Vorlage (R28, T1) ───────────────────────────────────────────────────────────────────────────

def test_template_steps_are_cleaned_and_each_gap_names_its_field():
    """T1 je Feld: «Was», «Wer» und «immer oder manchmal» sind Pflicht – ohne Vorbelegung (R9)."""
    content = tpl.clean({"billing": "none", "steps": [{"what": "Demontieren"}]})
    assert content["steps"][0]["sometimes"] is None and content["start"]["pieces"] == "none"
    assert [f for f, _ in tpl.gap_fields(content)] == ["content.steps.0.who", "content.steps.0.sometimes"]
    with pytest.raises(Invalid) as exc:
        tpl.clean({"billing": "none", "steps": [{"what": "A", "who": ["Zaubern"]}]})
    assert exc.value.field == "content.steps.0.who"
    with pytest.raises(Invalid) as exc:
        tpl.clean({"billing": "none", "steps": [{"what": "A" * (tpl.WHAT_MAX + 1)}]})
    assert exc.value.field == "content.steps.0.what"


def test_a_version_with_a_gap_in_a_step_is_not_released(db, staff):
    regie = templates.create(db, staff, "Revision Heckkran")
    with pytest.raises(Invalid) as exc:
        templates.release(db, staff, regie, {"billing": "none", "steps": [{"what": "A", "who": ["Bauen"]}]},
                          "Erste Fassung")
    assert exc.value.field == "content.steps.0.sometimes"
    assert templates.release(db, staff, regie, PLAIN, "Erste Fassung").n == 1


# ── Der Reihe nach, je Stück (R28, R29) ─────────────────────────────────────────────────────────────

def test_r28_steps_run_in_order_per_piece(db, staff):
    order, (a, b) = _with_pieces(db, staff)
    with pytest.raises(Invalid) as exc:
        steps.done(db, staff, order, 3, a.object_id, scanned=True)
    assert "Demontieren" in exc.value.detail and exc.value.field == "step"
    steps.done(db, staff, order, 1, a.object_id, scanned=True)
    assert _state(db, order, a, 1) == "done" and _state(db, order, a, 2) == "next"
    assert _state(db, order, b, 1) == "next"           # jedes Stück für sich
    with pytest.raises(Invalid):
        steps.done(db, staff, order, 1, a.object_id, scanned=True)     # genau einmal


def test_an_order_without_pieces_is_one_unit(db, staff):
    order = make_order(db, staff, content={**PLAIN, "start": {"pieces": "none"}})
    steps.done(db, staff, order, 1, None, scanned=False)
    assert _state(db, order, None, 2) == "next"


def test_a_piece_outside_the_order_is_rejected(db, staff):
    order, _ = _with_pieces(db, staff)
    found = _article(db, staff, name="Andere Konsole")
    [other] = pieces.receive(db, staff, found, pieces.Incoming(origin="found", count=1, reason="Anfangsbestand"))
    with pytest.raises(Invalid) as exc:
        steps.done(db, staff, order, 1, other.object_id, scanned=True)
    assert exc.value.field == "piece"


def test_r44_finished_when_every_step_of_every_piece_is_done_or_not_needed(db, staff):
    order, (a, b) = _with_pieces(db, staff)
    for p in (a, b):
        steps.done(db, staff, order, 1, p.object_id, scanned=True)
    steps.skip(db, staff, order, 2, "Kein Rost")
    assert not steps.finished(db, order)
    for p in (a, b):
        steps.done(db, staff, order, 3, p.object_id, scanned=True)
    assert steps.finished(db, order)


# ── Ohne Scan (R10, R57) ────────────────────────────────────────────────────────────────────────────

def test_r57_a_traced_piece_without_scan_needs_a_reason(db, staff, monkeypatch):
    order, (a, _) = _with_pieces(db, staff, content=LOT)
    with pytest.raises(Invalid) as exc:
        steps.done(db, staff, order, 1, a.object_id, scanned=False)
    assert exc.value.field == "reason"
    fact = steps.done(db, staff, order, 1, a.object_id, scanned=False, reason="Etikett unlesbar")
    assert not fact.scanned and fact.reason == "Etikett unlesbar"


def test_r57_counterproof_without_the_rule_it_would_pass(db, staff, monkeypatch):
    order, (a, _) = _with_pieces(db, staff, content=LOT)
    monkeypatch.setattr(ds, "scan_problem", lambda *a, **k: None)
    assert steps.done(db, staff, order, 1, a.object_id, scanned=False).reason is None


def test_a_piece_without_trace_needs_no_scan(db, staff):
    order, (a, _) = _with_pieces(db, staff)
    assert steps.done(db, staff, order, 1, a.object_id, scanned=False).reason is None


# ── «Nicht nötig» (R36) ─────────────────────────────────────────────────────────────────────────────

def test_r36_only_a_sometimes_step_can_be_not_needed_and_only_with_a_reason(db, staff):
    order, (a, b) = _with_pieces(db, staff)
    with pytest.raises(Invalid) as exc:
        steps.skip(db, staff, order, 1, "Geht nicht")
    assert "immer nötig" in exc.value.detail
    with pytest.raises(Invalid) as exc:
        steps.skip(db, staff, order, 2, "  ")
    assert exc.value.field == "reason"
    steps.skip(db, staff, order, 2, "Kein Rost am Träger")
    steps.done(db, staff, order, 1, a.object_id, scanned=True)
    assert _state(db, order, a, 2) == "skipped" and _state(db, order, a, 3) == "next"


# ── Zurücknehmen ────────────────────────────────────────────────────────────────────────────────────

def test_undo_right_after_by_the_same_person_needs_no_reason(db, staff, builder):
    order, (a, _) = _with_pieces(db, staff)
    fact = steps.done(db, staff, order, 1, a.object_id, scanned=True)
    with pytest.raises(Invalid) as exc:
        steps.undo(db, builder, order, fact.id)          # jemand anderes: mit Grund
    assert exc.value.field == "reason"
    steps.undo(db, staff, order, fact.id)
    assert _state(db, order, a, 1) == "next"
    with pytest.raises(Conflict):
        steps.undo(db, staff, order, fact.id)            # schon zurückgenommen


def test_undo_later_needs_a_reason(db, staff, monkeypatch):
    order, (a, _) = _with_pieces(db, staff)
    fact = steps.done(db, staff, order, 1, a.object_id, scanned=True)
    later = clock.utcnow() + timedelta(seconds=ds.UNDO_SECONDS + 5)
    monkeypatch.setattr(clock, "utcnow", lambda: later)
    with pytest.raises(Invalid):
        steps.undo(db, staff, order, fact.id)
    steps.undo(db, staff, order, fact.id, "Falsches Stück")


def test_undo_is_refused_while_a_later_step_is_done(db, staff):
    order, (a, _) = _with_pieces(db, staff)
    first = steps.done(db, staff, order, 1, a.object_id, scanned=True)
    steps.done(db, staff, order, 2, a.object_id, scanned=True)
    with pytest.raises(Conflict) as exc:
        steps.undo(db, staff, order, first.id, "Doch nicht")
    assert "Strahlen" in exc.value.detail


def test_step_facts_are_append_only(db, staff):
    order, (a, _) = _with_pieces(db, staff)
    fact = steps.done(db, staff, order, 1, a.object_id, scanned=True)
    point = db.begin_nested()
    with pytest.raises(DBAPIError):
        db.execute(text("UPDATE step_facts SET reason = 'x' WHERE id = :i"), {"i": fact.id})
    point.rollback()


# ── Tor T2 am Schritt (R45) ─────────────────────────────────────────────────────────────────────────

def test_t2_no_step_and_no_task_before_the_money(db, staff, builder):
    order, (a, _) = _with_pieces(db, staff, flow={**PLAIN, "billing": "offer"})
    with pytest.raises(Conflict) as exc:
        steps.done(db, staff, order, 1, a.object_id, scanned=True)
    assert exc.value.code == "gate_T2"
    # Die Schritte warten auf die Zusage; am Geld ist die Offerte zu stellen (Runde A).
    assert {t.key.split(":")[0] for t in tasks.collect(db) if t.object_id == order.object_id} == {"money-next"}


def test_t2_counterproof_without_the_lock_the_step_would_pass(db, staff, monkeypatch):
    order, (a, _) = _with_pieces(db, staff, flow={**PLAIN, "billing": "offer"})
    monkeypatch.setattr(offers, "order_lock", lambda db, order: None)
    assert steps.done(db, staff, order, 1, a.object_id, scanned=True).kind == "done"


# ── Aufgaben am Schritt (R49) ───────────────────────────────────────────────────────────────────────

def _step_tasks(db, order):
    return {t.key: t for t in tasks.collect(db) if t.object_id == order.object_id}


def test_r49_one_task_per_order_and_step_while_a_piece_stands_there(db, staff):
    order, (a, b) = _with_pieces(db, staff)
    got = _step_tasks(db, order)
    assert list(got) == [steps.key_of(order, 1)] and got[steps.key_of(order, 1)].part == "step:1"
    steps.done(db, staff, order, 1, a.object_id, scanned=True)
    assert set(_step_tasks(db, order)) == {steps.key_of(order, 1), steps.key_of(order, 2)}
    steps.done(db, staff, order, 1, b.object_id, scanned=True)
    assert set(_step_tasks(db, order)) == {steps.key_of(order, 2)}


def test_r49_a_step_task_needs_one_of_its_skills(db, staff, builder):
    order, (a, b) = _with_pieces(db, staff)
    for p in (a, b):
        steps.done(db, staff, order, 1, p.object_id, scanned=True)
    steps.skip(db, staff, order, 2, "Kein Rost")
    task = _step_tasks(db, order)[steps.key_of(order, 3)]
    assert task.competence == ("Kranprüfung", "Elektrik")
    assert not tasks.may(builder, task)
    builder.competences = ["Elektrik"]
    assert tasks.may(builder, task)


def test_r50_taking_and_letting_go_are_recorded_with_time(db, staff, builder):
    order, _ = _with_pieces(db, staff)
    tasks.take(db, builder, steps.key_of(order, 1))
    tasks.let_go(db, builder)
    rows = db.query(TaskTake).filter(TaskTake.person_object_id == builder.object_id).order_by(TaskTake.id).all()
    assert [(r.task_key, r.object_id) for r in rows] == [(steps.key_of(order, 1), order.object_id), (None, None)]
    tasks.let_go(db, builder)                     # nichts genommen: nichts geschrieben
    assert db.query(TaskTake).filter(TaskTake.person_object_id == builder.object_id).count() == 2


def test_now_shows_my_task_and_the_next_without_a_button(db, staff, builder):
    order, _ = _with_pieces(db, staff)
    assert now.both(db, builder).now.mine is None
    tasks.take(db, builder, steps.key_of(order, 1))
    seen = now.both(db, builder).now
    assert (seen.mine.key, seen.mine.what, seen.mine.count) == (steps.key_of(order, 1), "Demontieren", "0/6")
    assert steps.key_of(order, 1) not in [m.key for m in seen.next] and len(seen.next) <= now.NEXT
    assert [o.object_id for o in seen.orders] == []      # der Auftrag meiner Aufgabe steht nicht zweimal


# ── Die Zeit auf der Aufgabe (R50) ──────────────────────────────────────────────────────────────────

def _at(h, m=0):
    return datetime(2027, 3, 10, h, m, tzinfo=timezone.utc)


def test_r50_stamped_time_goes_to_the_task_taken_before():
    blocks = [(_at(7), _at(12)), (_at(13), _at(17))]
    takes = [(_at(8), 1), (_at(10, 30), 2), (_at(12, 30), None), (_at(15), 1)]
    got = ds.assign(blocks, takes)
    assert got == {None: 60 + 120, 1: 150 + 120, 2: 90}
    assert sum(got.values()) == 5 * 60 + 4 * 60       # I39: Summe = gestempelt, nie mehr


def test_r50_hours_per_person_at_an_order(db, staff, builder, monkeypatch):
    order, _ = _with_pieces(db, staff)
    db.add(TaskTake(person_object_id=builder.object_id, task_key="x", object_id=order.object_id, at=_at(8)))
    db.flush()
    monkeypatch.setattr(task_time, "_blocks", lambda book, now: [(_at(7), _at(12))])
    assert task_time.of_objects(db, [order.object_id]) == {builder.object_id: 240}
    hours = steps.view(db, builder, order).hours
    assert [(h.person, h.minutes) for h in hours] == [(builder.object_id, 240)]


# ── Neue Stücke am Start (R25) ──────────────────────────────────────────────────────────────────────

def _template(db, staff, content):
    found = templates.create(db, staff, "Bau Heckkran")
    templates.release(db, staff, found, content, "Erste Fassung")
    return found


def test_r25_new_pieces_are_made_with_the_order_and_held_by_it(db, staff):
    found = _article(db, staff)
    regie = _template(db, staff, {**PLAIN, "start": {"pieces": "new"}})
    customer = new_person(db, "user", first_name="Kunde")
    order = orders.create(db, staff, {"template": regie.object_id, "party": customer.object_id,
                                      "article": found.object_id, "count": 2})
    made = pieces.of_order(db, order)
    assert len(made) == 2 and {p.origin for p in made} == {dp.MADE}
    assert steps.view(db, staff, order).total == 6


def test_r25_new_needs_article_and_count_and_others_take_none(db, staff):
    found = _article(db, staff)
    customer = new_person(db, "user", first_name="Kunde")
    new = _template(db, staff, {**PLAIN, "start": {"pieces": "new"}})
    with pytest.raises(Invalid) as exc:
        orders.create(db, staff, {"template": new.object_id, "party": customer.object_id, "count": 1})
    assert exc.value.field == "article"
    plain = _template(db, staff, PLAIN)
    with pytest.raises(Invalid) as exc:
        orders.create(db, staff, {"template": plain.object_id, "party": customer.object_id,
                                  "article": found.object_id, "count": 1})
    assert exc.value.field == "article"


def test_made_is_no_choice_at_an_incoming(db, staff):
    """«Im Auftrag entstanden» ist keine Herkunft eines Eingangs – nur der Auftrag ruft so."""
    found = _article(db, staff)
    with pytest.raises(Invalid) as exc:
        pieces.receive(db, staff, found, pieces.Incoming(origin=dp.MADE, count=1))
    assert exc.value.field == "origin"
    assert dp.MADE not in dp.ORIGINS


def test_the_view_has_steps_units_and_protocol(db, staff):
    order, (a, _) = _with_pieces(db, staff)
    steps.done(db, staff, order, 1, a.object_id, scanned=True)
    seen = steps.view(db, staff, order)
    assert [s.what for s in seen.steps] == ["Demontieren", "Strahlen", "Prüfen"]
    assert seen.steps[0].task.offered and seen.steps[1].may_skip and not seen.steps[0].may_skip
    assert seen.facts[0].piece == a.object_id and seen.facts[0].may_undo and not seen.facts[0].undo_needs_reason
    assert (seen.done, seen.total, seen.finished) == (1, 6, False)
    assert db.query(StepFact).count() >= 1


def test_the_place_of_a_step_is_one_of_the_template_keys():
    """Die Antwort nennt den Ort als Schlüssel aus ``domain/template.WHERE`` – die Oberfläche
    sagt das Wort («Bei uns»), nie «here» (Chrome-Befund B24)."""
    from typing import get_args
    from app.domain import template as tpl_domain
    from app.schemas.step import OrderStepOut
    keys = get_args(get_args(OrderStepOut.model_fields["where"].annotation)[0])
    assert set(keys) == set(tpl_domain.WHERE) == set(tpl_domain.WORDS["where"])


def test_now_shows_one_row_per_place_so_the_step_is_not_hidden():
    """B27: drei fehlende Angaben im Lohn derselben Person sind EINE Zeile mit Anzahl – die Aufgabe am Auftrag,
    später entstanden, bleibt unter den nächsten drei sichtbar. Gegenprobe: ohne Zusammenfassen fiele sie weg."""
    from datetime import datetime, timezone
    from app.schemas.tasks import TaskMark
    from app.services import now as now_service
    at = lambda h: datetime(2027, 3, 10, h, tzinfo=timezone.utc)  # noqa: E731
    marks = [TaskMark(key=f"field:5:{k}", object_id=5, part="lohn", what="", what_many="", since=at(8)) for k in ("ahv", "civil", "iban")]
    marks += [TaskMark(key="step:7:1", object_id=7, part="step:1", what="", what_many="", since=at(9))]
    places = now_service._places(marks)
    assert [(m.object_id, n) for m, n in places] == [(5, 3), (7, 1)]
    assert [m.object_id for m in marks[:now_service.NEXT]] == [5, 5, 5]
