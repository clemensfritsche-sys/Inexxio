"""►►► **E11 «Prüfen»** – R22, R24, R29–R38, Tore T3, T4, T8, T9. ◄◄◄

Je Regel ein Test, je Tor die Gegenprobe – ein Wächter, der nie anschlägt, ist von einem kaputten nicht zu
unterscheiden."""

from __future__ import annotations

from datetime import date

import pytest

from app.core import clock
from app.core.actor import act
from app.domain import article as art
from app.domain import checks as dc
from app.domain import gates
from app.domain import template as tpl
from app.domain.errors import Conflict, Invalid
from app.models import OrderDeviation, VoucherLine
from app.schemas.step import AnswerIn, BillIn
from app.services import articles, checking, orders, pieces, steps, tasks, templates
from tests.factories import house, new_person
from tests.runner import session
from tests.test_geld import make_order

DAY = date(2027, 3, 10)
PART = {"unit": "Stk", "trace": "none", "safety": False, "asset": False, "maturity": "series", "spec": ["Träger"]}
YES = {"ask": "Naht i. O.?", "form": "yesno", "expect": True, "by": "doer", "if_bad": "rework", "rework_max": 1}
MEASURE = {"ask": "Spaltmass", "form": "number", "nominal": "2", "minus": "0.5", "plus": "0.5", "unit": "mm",
           "by": "other", "if_bad": "block"}


def flow(first_checks=(YES,), second_checks=(), sometimes=False):
    return tpl.clean({"billing": "none", "start": {"pieces": "existing"}, "finish": {"good": "stock"}, "steps": [
        {"what": "Schweissen", "who": ["Schweissen"], "where": "here", "sometimes": sometimes,
         "checks": list(first_checks)},
        {"what": "Malen", "who": ["Bauen"], "where": "here", "sometimes": False, "checks": list(second_checks)},
    ]})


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
    who = new_person(db, "admin", first_name="Rita", last_name="Beispiel")
    who.competences = ["Schweissen", "Bauen", "Konstruieren"]
    act(db, "person", who.object_id, "test")
    return who


@pytest.fixture
def welder(db):
    who = new_person(db, "employee", first_name="Sepp", last_name="Schweisser")
    who.competences = ["Schweissen"]
    db.flush()
    return who


@pytest.fixture
def painter(db):
    who = new_person(db, "employee", first_name="Paula", last_name="Maler")
    who.competences = ["Bauen"]
    db.flush()
    return who


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


def _order(db, staff, content, article=PART, count=1):
    found = articles.create(db, staff, "Kranträger")
    articles.release(db, staff, found, article, "Erste Fassung", None, art.Change())
    made = pieces.receive(db, staff, found, pieces.Incoming(origin="found", count=count, reason="Anfangsbestand"))
    order = make_order(db, staff, content=content)
    for p in made:
        pieces.grip(db, staff, order, p)
    return order, made


def _state(db, order, piece, n):
    return steps.load(db, order).prog.state[(piece.id, n)]


def ok(point=0, *values, **kw):
    return AnswerIn(point=point, values=list(values), **kw)


# ── Die Prüfpunkte in der Vorlage (R29, T1) ─────────────────────────────────────────────────────────

def test_check_points_are_cleaned_and_each_gap_names_its_field():
    content = tpl.clean({"billing": "none", "steps": [{"what": "A", "who": ["Bauen"], "sometimes": False,
                                                       "checks": [{"ask": "Mass", "form": "number", "nominal": "2"}]}]})
    fields = [f for f, _ in tpl.gap_fields(content)]
    assert "content.steps.0.checks.0.unit" in fields and "content.steps.0.checks.0.by" in fields
    assert "content.steps.0.checks.0.if_bad" in fields
    with pytest.raises(Invalid) as exc:
        dc.clean_check({"ask": "A", "form": "yesno", "nominal": "2"}, "c", "Prüfpunkt 1")
    assert exc.value.field.startswith("c")


def test_judge_needs_every_value_inside_the_tolerance():
    check = dc.clean_check(MEASURE, "c", "P")
    assert dc.judge(check, ["2.4", "1.6"]) is True
    assert dc.judge(check, ["2.4", "2.6"]) is False
    assert dc.judge({"ask": "Notiz", "form": "text", "by": "doer"}, ["frei"]) is None


# ── Erledigen mit Antworten (R29, R31) ──────────────────────────────────────────────────────────────

def test_r31_every_doer_point_is_answered(db, staff):
    order, (a,) = _order(db, staff, flow())
    with pytest.raises(Invalid) as exc:
        steps.done(db, staff, order, 1, a.object_id, scanned=True)
    assert exc.value.field == "answers" and "Naht" in exc.value.detail
    steps.done(db, staff, order, 1, a.object_id, scanned=True, answers=[ok(0, True)])
    assert _state(db, order, a, 1) == "done" and _state(db, order, a, 2) == "next"


def test_r32_not_good_is_rework_then_the_piece_is_blocked_t4(db, staff):
    order, (a,) = _order(db, staff, flow())
    steps.done(db, staff, order, 1, a.object_id, scanned=True, answers=[ok(0, False)])
    assert _state(db, order, a, 1) == "rework"
    steps.done(db, staff, order, 1, a.object_id, scanned=True, answers=[ok(0, False)])
    assert _state(db, order, a, 1) == "blocked"
    assert pieces._latest_marks(db, [a.id]).get(a.id) == "blocked"
    with pytest.raises(Invalid) as exc:
        steps.done(db, staff, order, 1, a.object_id, scanned=True, answers=[ok(0, True)])
    assert "gesperrt" in exc.value.detail
    assert steps.load(db, order).prog.finished       # R41: ein gesperrtes Stück hält den Schluss nicht auf


def test_what_is_lost_stands_at_the_order_with_reason_name_and_step(db, staff):
    """Gesperrt und verschrottet stehen am Auftrag, am Schritt, an dem das Stück gerade war; ein zurückgenommenes Verschrotten war nie."""
    order, (a, b, c) = _order(db, staff, flow(), count=3)
    for p in (a, b):
        steps.done(db, staff, order, 1, p.object_id, scanned=True, answers=[ok(0, True)])
    pieces.scrap(db, staff, b, "Verschnitten")
    pieces.scrap(db, staff, c, "Falsches Stück")
    pieces.block(db, staff, a, "Riss")
    lost = {x.piece: x for x in steps.view(db, staff, order).lost}
    assert {k: (x.kind, x.step, x.reason) for k, x in lost.items()} == {
        a.object_id: ("blocked", 2, "Riss"), b.object_id: ("scrapped", 2, "Verschnitten"),
        c.object_id: ("scrapped", 1, "Falsches Stück")}
    assert all(x.by == "Rita Beispiel" for x in lost.values())
    pieces.restore(db, staff, c, "Vertippt")
    assert c.object_id not in {x.piece for x in steps.view(db, staff, order).lost}


def test_t4_counter_check_without_the_gate_nothing_is_blocked(db, staff):
    order, (a,) = _order(db, staff, flow(first_checks=({**YES, "if_bad": "block", "rework_max": None},)))
    with gates.off("T4"):
        steps.done(db, staff, order, 1, a.object_id, scanned=True, answers=[ok(0, False)])
    assert pieces._latest_marks(db, [a.id]).get(a.id) != "blocked"


def test_a_lot_piece_takes_the_sample(db, staff):
    sample = {**MEASURE, "by": "doer", "sample": 3}
    order, (a,) = _order(db, staff, flow(first_checks=(sample,)), article={**PART, "trace": "lot"})
    with pytest.raises(Invalid) as exc:
        steps.done(db, staff, order, 1, a.object_id, scanned=True, answers=[ok(0, "2")])
    assert "3 Werte" in exc.value.detail
    steps.done(db, staff, order, 1, a.object_id, scanned=True, answers=[ok(0, "2", "2.1", "1.9")])
    assert _state(db, order, a, 1) == "done"


# ── Die zweite Person (R33, T3) ─────────────────────────────────────────────────────────────────────

def test_r33_the_second_check_waits_and_the_next_step_waits(db, staff, welder):
    order, (a,) = _order(db, staff, flow(first_checks=(MEASURE,)))
    steps.done(db, welder, order, 1, a.object_id, scanned=True)
    assert _state(db, order, a, 1) == "check" and _state(db, order, a, 2) == "wait"
    with pytest.raises(Conflict) as exc:
        checking.second(db, welder, order, 1, a.object_id, [ok(0, "2")])
    assert exc.value.code == "gate_T3"
    checking.second(db, staff, order, 1, a.object_id, [ok(0, "2.2")])
    assert _state(db, order, a, 1) == "done" and _state(db, order, a, 2) == "next"


def test_t3_who_worked_on_it_checks_alone_only_with_a_reason(db, staff, welder, painter):
    """Entscheid 2 (31.12.2026): allein prüfen geht mit Grund; Grund und Name stehen an der Prüfung, im Verlauf und im
    Prüfprotokoll. Gegenproben: ein leerer Grund, jemand ohne die Fähigkeit, ein Grund ohne eigene Arbeit; die
    zweite Person bleibt ohne Vermerk."""
    from app.services import finish_papers, history
    order, (a, b) = _order(db, staff, flow(first_checks=(MEASURE,)), count=2)
    for p in (a, b):
        steps.done(db, welder, order, 1, p.object_id, scanned=True)
    with pytest.raises(Conflict) as exc:
        checking.second(db, welder, order, 1, a.object_id, [ok(0, "2")], "  ")
    assert exc.value.code == "gate_T3" and exc.value.field == "reason"
    with pytest.raises(Conflict):
        checking.second(db, painter, order, 1, a.object_id, [ok(0, "2")], "Niemand da")
    with pytest.raises(Invalid) as odd:
        checking.second(db, staff, order, 1, a.object_id, [ok(0, "2")], "Niemand da")
    assert odd.value.field == "reason"
    checking.second(db, welder, order, 1, a.object_id, [ok(0, "2")], "Heute niemand sonst im Betrieb")
    checking.second(db, staff, order, 1, b.object_id, [ok(0, "2.1")])
    assert _state(db, order, a, 1) == "done"
    theirs, mine = steps.view(db, staff, order).answers
    assert (mine.alone, mine.reason, theirs.alone) == (True, "Heute niemand sonst im Betrieb", False) and mine.by
    got = steps.load(db, order)
    said = [" ".join(t for _, t in finish_papers._protocol_blocks(db, got, p)) for p in (a, b)]
    assert "allein geprüft, Grund: Heute niemand sonst im Betrieb" in said[0] and "allein" not in said[1]
    seen = [c.new for e in history.page(db, order.object_id, staff).entries if e.change for r in e.change.rows
            if r.word == "Prüfung" for c in r.changes]
    assert "Heute niemand sonst im Betrieb" in seen
    # Berichtigen: der Grund der Berichtigung genügt dem Tor, der Vermerk bleibt.
    again = checking.correct(db, welder, order, theirs.id, ok(0, "2.2"), "Falsch abgelesen")
    assert steps.view(db, staff, order).answers[0].id == again.id and steps.view(db, staff, order).answers[0].alone


def test_t3_counter_check_without_the_gate_the_doer_checks_himself(db, staff, welder):
    order, (a,) = _order(db, staff, flow(first_checks=(MEASURE,)))
    steps.done(db, welder, order, 1, a.object_id, scanned=True)
    with gates.off("T3"):
        checking.second(db, welder, order, 1, a.object_id, [ok(0, "2")])
    assert _state(db, order, a, 1) == "done"


def test_t3_needs_a_skill_of_the_step(db, staff, welder, painter):
    order, (a,) = _order(db, staff, flow(first_checks=(MEASURE,)))
    steps.done(db, welder, order, 1, a.object_id, scanned=True)
    with pytest.raises(Conflict) as exc:
        checking.second(db, painter, order, 1, a.object_id, [ok(0, "2")])
    assert "Fähigkeit" in exc.value.detail


def test_the_check_task_is_never_offered_to_the_doer(db, staff, welder):
    order, (a,) = _order(db, staff, flow(first_checks=(MEASURE,)))
    steps.done(db, welder, order, 1, a.object_id, scanned=True)
    task = next(t for t in steps._tasks(db, []) if t.key == f"check:{order.object_id}:1")
    assert not tasks.may(welder, task) and tasks.may(staff, task)


def test_two_people_the_admin_without_the_skill_checks_and_is_asked_to(db, staff, welder, painter):
    """**Vier Augen bei zwei Leuten** (Runde A): prüfen darf der Admin immer (T3) – also bekommt er die Aufgabe auch
    ohne die Fähigkeit. Vorher war sie niemandem angeboten («!») und blieb liegen. Die Arbeit selbst: nie ohne."""
    staff.competences = ["Büro"]
    order, (a,) = _order(db, staff, flow(first_checks=(MEASURE,)))
    [work] = [t for t in steps._tasks(db, []) if t.key == f"step:{order.object_id}:1"]
    assert not tasks.may(staff, work) and tasks.may(welder, work)
    steps.done(db, welder, order, 1, a.object_id, scanned=True)
    key = f"check:{order.object_id}:1"
    mark = next(m for m in tasks.view(db, staff).visible if m.key == key)
    assert mark.offered and not mark.orphan
    # Dieselbe Regel für Aufgabe und Tor – für jede Person: angeboten genau dann, wenn sie prüfen darf.
    task = next(t for t in steps._tasks(db, []) if t.key == key)
    got = steps.load(db, order)
    for who in (staff, welder, painter):
        assert tasks.may(who, task) == (checking.check_problem(who, got.steps.get(1), got.prog, 1, a.id) is None)
    tasks.take(db, staff, key)
    checking.second(db, staff, order, 1, a.object_id, [ok(0, "2.2")])


def test_r34_done_before_the_check_is_a_deviation(db, staff, welder, painter):
    order, (a,) = _order(db, staff, flow(first_checks=(MEASURE,)))
    steps.done(db, welder, order, 1, a.object_id, scanned=True)
    steps.done(db, painter, order, 2, a.object_id, scanned=True)
    early = [d for d in steps.load(db, order).devs if d.kind == "early"]
    assert len(early) == 1 and early[0].step == 2
    assert _state(db, order, a, 2) == "done" and _state(db, order, a, 1) == "check"


def test_r35_remote_only_where_allowed_and_never_on_a_safety_part(db, staff, welder):
    remote = {**MEASURE, "photo_ok": True}
    order, (a,) = _order(db, staff, flow(first_checks=(remote,)), article={**PART, "safety": True})
    steps.done(db, welder, order, 1, a.object_id, scanned=True)
    with pytest.raises(Invalid) as exc:
        checking.second(db, staff, order, 1, a.object_id, [ok(0, "2", remote=True)])
    assert "sicherheitsrelevant" in exc.value.detail


# ── Berichtigen (R30) ───────────────────────────────────────────────────────────────────────────────

def test_an_expired_gauge_measures_nothing(db, staff, monkeypatch):
    """Dieselbe Prüfung wie beim Belegen (R18); berichtigen lässt sich, was mit ihm gemessen ist, als es noch galt."""
    from tests.test_e12_womit import PRESS, _article, _paper
    gauge = pieces.receive(db, staff, _article(db, staff, PRESS, "Messschieber"), pieces.Incoming(origin="found", reason="Halle 1"))[0]
    _paper(db, gauge, DAY, "Kalibrierung")
    order, (a, b) = _order(db, staff, flow(), count=2)
    steps.done(db, staff, order, 1, a.object_id, scanned=True, answers=[ok(0, True, tool=gauge.object_id)])
    monkeypatch.setattr(clock, "today", lambda: date(2027, 3, 11))
    with pytest.raises(Invalid) as exc:
        steps.done(db, staff, order, 1, b.object_id, scanned=True, answers=[ok(0, True, tool=gauge.object_id)])
    assert exc.value.field == "answers" and "seit dem 10.03.2027 abgelaufen" in exc.value.detail
    first = steps.load(db, order).answers[0]
    checking.correct(db, staff, order, first.id, ok(0, False, tool=gauge.object_id), "Falsch abgelesen")


def test_r30_a_correction_is_a_new_answer_with_reason(db, staff):
    order, (a,) = _order(db, staff, flow())
    steps.done(db, staff, order, 1, a.object_id, scanned=True, answers=[ok(0, True)])
    first = steps.load(db, order).answers[0]
    with pytest.raises(Invalid):
        checking.correct(db, staff, order, first.id, ok(0, False), "")
    checking.correct(db, staff, order, first.id, ok(0, False), "Falsch abgelesen")
    got = steps.load(db, order)
    assert len(got.answers) == 2 and got.prog.state[(a.id, 1)] == "rework"
    with pytest.raises(Conflict):
        checking.correct(db, staff, order, first.id, ok(0, True), "Nochmals")


# ── «Nicht nötig» und Wegfall mit zweiter Person (R36, R37, T8) ────────────────────────────────────

def test_t8_skipping_a_step_with_checks_waits_for_a_second_person(db, staff, welder):
    order, (a,) = _order(db, staff, flow(sometimes=True))
    steps.skip(db, welder, order, 1, "Keine Naht nötig")
    assert _state(db, order, a, 1) == "confirm"
    dev = next(d for d in steps.load(db, order).devs if d.kind == "skip")
    with pytest.raises(Conflict) as exc:
        checking.confirm(db, welder, order, dev.id)
    assert exc.value.code == "gate_T8"
    checking.confirm(db, staff, order, dev.id)
    assert _state(db, order, a, 1) == "skipped"


def test_t8_counter_check_without_the_gate_the_same_person_confirms(db, staff, welder):
    order, (a,) = _order(db, staff, flow(sometimes=True))
    steps.skip(db, welder, order, 1, "Keine Naht nötig")
    dev = next(d for d in steps.load(db, order).devs if d.kind == "skip")
    with gates.off("T8"):
        checking.confirm(db, welder, order, dev.id)
    assert _state(db, order, a, 1) == "skipped"


def test_r37_a_dropped_point_falls_away_only_once_confirmed(db, staff, welder):
    order, (a,) = _order(db, staff, flow())
    dev = checking.drop(db, welder, order, 1, 0, "Kunde verzichtet")
    with pytest.raises(Invalid):
        steps.done(db, welder, order, 1, a.object_id, scanned=True)        # gilt noch
    checking.confirm(db, staff, order, dev.id)
    steps.done(db, welder, order, 1, a.object_id, scanned=True)
    assert _state(db, order, a, 1) == "done"


def _open(db, dev):
    return f"deviation:{dev.id}" in {t.key for t in steps._tasks(db, [])}


def test_a_wanted_drop_can_be_taken_back(db, staff, welder, painter):
    """Bug-Form (Chrome-Test 21.12.2026): aus Versehen verlangt – die Aufgabe blieb für immer, Bestätigen war der
    einzige Ausweg. Wer es verlangte, zieht es zurück; wer bestätigen dürfte, lehnt es ab; sonst niemand."""
    order, (a,) = _order(db, staff, flow())
    dev = checking.drop(db, welder, order, 1, 0, "Verklickt")
    assert _open(db, dev)
    with pytest.raises(Conflict, match="Schweissen"):
        checking.withdraw(db, painter, order, dev.id, "Will ich nicht")
    with pytest.raises(Invalid) as e:
        checking.withdraw(db, welder, order, dev.id, " ")
    assert e.value.field == "reason"
    checking.withdraw(db, welder, order, dev.id, "Verklickt")
    assert not _open(db, dev)
    out = steps.view(db, staff, order)
    [shown] = [d for d in out.deviations if d.kind == "drop"]
    assert shown.withdrawn_reason == "Verklickt" and not shown.may_confirm and not shown.may_withdraw
    assert not out.steps[0].checks[0].drop_waiting and not out.steps[0].checks[0].dropped
    with pytest.raises(Conflict):
        checking.confirm(db, staff, order, dev.id)                         # nie nachträglich bestätigt
    with pytest.raises(Conflict):
        checking.withdraw(db, welder, order, dev.id, "Nochmals")
    with pytest.raises(Invalid):
        steps.done(db, welder, order, 1, a.object_id, scanned=True)        # der Prüfpunkt gilt
    again = checking.drop(db, welder, order, 1, 0, "Kunde verzichtet")     # neu verlangen geht
    checking.withdraw(db, staff, order, again.id, "Abgelehnt, wird gebraucht")
    last = checking.drop(db, welder, order, 1, 0, "Kunde verzichtet schriftlich")
    checking.confirm(db, staff, order, last.id)
    with pytest.raises(Conflict, match="schon entschieden"):
        checking.withdraw(db, welder, order, last.id, "Doch nicht")


def test_the_view_says_what_a_bad_answer_means(db, staff):
    order, (a,) = _order(db, staff, flow((YES, {**MEASURE, "by": "doer"})))
    out = steps.view(db, staff, order)
    yes, num = out.steps[0].checks
    assert (yes.expect, yes.low) == (True, None) and (num.expect, num.low, num.high) == (None, "1.5", "2.5")
    assert out.steps[0].units[0].passes == 0
    steps.done(db, staff, order, 1, a.object_id, scanned=True, answers=[ok(0, False), ok(1, "2")])
    assert steps.view(db, staff, order).steps[0].units[0].passes == 1


# ── «Anders gemacht» und «verrechnen?» (R38) ────────────────────────────────────────────────────────

def test_r38_other_with_money_is_billed_or_kulanz(db, staff):
    order, _ = _order(db, staff, flow())
    dev = checking.other(db, staff, order, 1, None, "Zusätzliche Verstärkung", True)
    assert any(t.key == f"deviation-bill:{dev.id}" for t in steps._tasks(db, []))
    checking.bill(db, staff, order, dev.id, BillIn(text="Verstärkung", price="0"))
    bill = next(d for d in steps.load(db, order).devs if d.kind == "bill")
    line = db.get(VoucherLine, bill.voucher_line_id)
    assert line.price == 0 and line.zero_reason == "kulanz"
    with pytest.raises(Conflict):
        checking.bill(db, staff, order, dev.id, BillIn(text="Nochmals", price="50"))
    assert not any(t.key == f"deviation-bill:{dev.id}" for t in steps._tasks(db, []))


# ── T9 an der Vorlage (R22) und die neuere Fassung im Auftrag (R24) ────────────────────────────────

def _template(db, staff, welder):
    found = templates.create(db, staff, "Schweissen")
    templates.release(db, staff, found, flow(), "Erste Fassung")
    v2 = flow(first_checks=({**YES, "ask": "Naht dicht?"},))
    templates.release(db, staff, found, v2, "Prüfung geändert")
    return found


def test_t9_a_version_that_changes_a_check_waits_for_a_second_person(db, staff, welder):
    found = _template(db, staff, welder)
    assert templates.states(db, found.object_id) == {1: "valid", 2: "waiting"}
    with pytest.raises(Conflict) as exc:
        templates.confirm(db, staff, found, 2)          # wer freigab, bestätigt nie
    assert exc.value.code == "gate_T9"
    with pytest.raises(Conflict) as exc:
        orders._version(db, found.object_id, 2)
    assert exc.value.code == "gate_T9"
    assert orders._version(db, found.object_id, None)[1].n == 1       # bis dahin gilt die alte


def test_t9_counter_check_without_the_gate_the_new_version_counts(db, staff, welder):
    found = _template(db, staff, welder)
    with gates.off("T9"):
        assert templates.states(db, found.object_id)[2] == "valid"


def test_a_version_without_a_changed_check_needs_nobody(db, staff):
    found = templates.create(db, staff, "Schweissen")
    templates.release(db, staff, found, flow(), "Erste Fassung")
    changed = flow()
    changed["steps"][1]["what"] = "Lackieren"
    templates.release(db, staff, found, changed, "Nur der Name des Schritts")
    assert templates.states(db, found.object_id) == {1: "old", 2: "valid"}


def _again(changed_check=True, name="Lackieren"):
    """Noch eine Fassung: nur ein Name anders – mit der geänderten Prüfung oder wieder mit der alten."""
    content = flow(first_checks=({**YES, "ask": "Naht dicht?"},)) if changed_check else flow()
    content["steps"][1]["what"] = name
    return content


def test_t9_a_waiting_check_does_not_slip_through_with_the_next_version(db, staff, welder):
    """Fassung 2 wartet; Fassung 3 bringt dieselbe geänderte Prüfung mit und wartet darum auch."""
    found = _template(db, staff, welder)
    templates.release(db, staff, found, _again(), "Nur der Name des Schritts")
    assert templates.states(db, found.object_id) == {1: "valid", 2: "waiting", 3: "waiting"}
    assert templates.needs_second(db, found.object_id) == {1: False, 2: True, 3: True}
    assert orders._version(db, found.object_id, None)[1].n == 1
    keys = {t.key for t in templates._confirm_tasks(db)}
    assert {f"template-confirm:{found.object_id}:{n}" for n in (2, 3)} <= keys


@pytest.mark.parametrize("n,after", [(2, {1: "old", 2: "old", 3: "valid"}), (3, {1: "old", 2: "skipped", 3: "valid"})])
def test_t9_one_confirmation_is_enough_for_the_same_check(db, staff, welder, n, after):
    """Bestätigt ist die Prüfung, einmal: an Fassung 2 gilt auch Fassung 3, an Fassung 3 ist 2 überholt."""
    found = _template(db, staff, welder)
    templates.release(db, staff, found, _again(), "Nur der Name des Schritts")
    welder.competences = ["Konstruieren"]
    templates.confirm(db, welder, found, n)
    assert templates.states(db, found.object_id) == after


def test_t9_back_to_the_valid_check_needs_nobody(db, staff, welder):
    found = _template(db, staff, welder)
    templates.release(db, staff, found, _again(changed_check=False), "Prüfung wie vorher")
    assert templates.states(db, found.object_id) == {1: "old", 2: "skipped", 3: "valid"}


def _old_order(db, staff, welder):
    """Ein Auftrag nach Fassung 1, während Fassung 2 (bestätigt) gilt."""
    found = _template(db, staff, welder)
    welder.competences = ["Konstruieren"]
    templates.confirm(db, welder, found, 2)
    assert templates.states(db, found.object_id) == {1: "old", 2: "valid"}
    customer = new_person(db, "user", first_name="Kurt", last_name="Kunde")
    order = orders.create(db, staff, {"template": found.object_id, "version": 1, "party": customer.object_id})
    article = articles.create(db, staff, "Kranträger")
    articles.release(db, staff, article, PART, "Erste Fassung", None, art.Change())
    [a] = pieces.receive(db, staff, article, pieces.Incoming(origin="found", count=1, reason="Anfangsbestand"))
    pieces.grip(db, staff, order, a)
    return order, a


def test_r24_a_newer_version_is_adopted_only_before_anything_is_done(db, staff, welder):
    order, _ = _old_order(db, staff, welder)
    assert checking.proposal(db, order, steps.load(db, order)).n == 2
    checking.decide(db, staff, order, True, None)
    assert steps.load(db, order).steps.get(1)["checks"][0]["ask"] == "Naht dicht?"
    assert checking.proposal(db, order, steps.load(db, order)) is None


def test_r24_after_work_only_keep_with_reason(db, staff, welder):
    order, a = _old_order(db, staff, welder)
    steps.done(db, staff, order, 1, a.object_id, scanned=True, answers=[ok(0, True)])
    with pytest.raises(Conflict):
        checking.decide(db, staff, order, True, None)
    with pytest.raises(Invalid):
        checking.decide(db, staff, order, False, "")
    checking.decide(db, staff, order, False, "Läuft schon")
    assert [d.kind for d in db.query(OrderDeviation).filter(OrderDeviation.order_id == order.id)] == ["keep"]


# ── Die Ansicht (was die Oberfläche liest) ──────────────────────────────────────────────────────────

def test_the_view_shows_points_answers_deviations_and_the_check(db, staff, welder):
    order, (a,) = _order(db, staff, flow(first_checks=(YES, MEASURE)))
    steps.done(db, welder, order, 1, a.object_id, scanned=True, answers=[ok(0, True)])
    checking.other(db, welder, order, 1, None, "Zusätzliche Verstärkung", True)
    seen = steps.view(db, staff, order)
    first = seen.steps[0]
    assert [p.ask for p in first.checks] == ["Naht i. O.?", "Spaltmass"]
    assert first.checks[1].soll == "2 mm −0.5 +0.5" and first.checks[1].by == "other"
    assert first.units[0].state == "check" and first.units[0].may_check
    assert first.check_task is not None
    assert seen.answers[0].ask == "Naht i. O.?" and seen.answers[0].good is True
    assert seen.answers[0].may_correct
    assert [d.kind for d in seen.deviations] == ["other"] and seen.deviations[0].may_bill
    assert seen.proposal is None
    # wer den Schritt machte, prüft nur allein und mit Grund (T3) – der Satz steht an der Einheit
    mine = steps.view(db, welder, order).steps[0].units[0]
    assert mine.may_check and mine.check_alone and mine.check_problem and not first.units[0].check_alone


def test_the_view_offers_a_newer_version(db, staff, welder):
    order, _ = _old_order(db, staff, welder)
    seen = steps.view(db, staff, order)
    assert seen.proposal is not None and seen.proposal.may_adopt and seen.proposal.checks_changed
    assert seen.version_nr and seen.version_nr.endswith("-1")


def test_the_versions_of_a_template_carry_their_state(db, staff, welder):
    from app.routers.templates import _versions_out
    found = _template(db, staff, welder)
    mine = {v.n: v for v in _versions_out(db, found, staff)}
    assert mine[2].state == "waiting" and not mine[2].may_confirm and mine[2].confirm_problem
    welder.competences = ["Konstruieren"]
    theirs = {v.n: v for v in _versions_out(db, found, welder)}
    assert theirs[2].may_confirm and theirs[1].state == "valid"
