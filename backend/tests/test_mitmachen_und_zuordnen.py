"""►►► **Mitmachen, Mitnehmen, Zuordnen** (Inhaber 22.12.2026) – mehrere an einem Schritt, jede Stunde am richtigen
Auftrag. ◄◄◄ Je Regel die Gegenprobe."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy.exc import IntegrityError

from app.core import clock
from app.domain import steps as ds
from app.domain.errors import Conflict, Forbidden, Invalid, NotFound
from app.models import TaskFocus, TaskTake, TimeEntry
from app.services import checking, steps, task_time, tasks, time_book, time_view
from tests.factories import new_person

from . import test_e11_pruefen as e11
from .test_e11_pruefen import MEASURE, YES, _order, flow, ok

db, staff, welder, painter = e11.db, e11.staff, e11.welder, e11.painter


@pytest.fixture
def karl(db):
    who = new_person(db, "employee", first_name="Karl", last_name="Kern")
    who.competences = ["Schweissen"]
    db.flush()
    return who


def _key(order, n=1):
    return steps.key_of(order, n)


def _held(db, order, n=1):
    return tasks._holders(db, {t.key: t for t in tasks.collect(db)}, tasks.staff_of(db)).get(_key(order, n), [])


def _offered(db, who):
    return {m.key for m in tasks.view(db, who).visible if m.offered}


def _task(db, who, order, n=1):
    return steps.view(db, who, order).steps[n - 1].task


# ── Mitmachen ───────────────────────────────────────────────────────────────────────────────────────

def test_two_people_at_one_step_each_with_one_task(db, staff, welder, karl):
    order, _ = _order(db, staff, flow())
    other, _ = _order(db, staff, flow())
    assert _key(order) in _offered(db, karl)
    tasks.take(db, welder, _key(order))
    assert _key(order) not in _offered(db, karl)                     # genommen: nicht mehr in der Liste …
    seen = _task(db, karl, order)
    assert seen.join and not seen.offered and seen.holder_names == ["Sepp Schweisser"]     # … am Auftrag «Mitmachen»
    tasks.take(db, karl, _key(order))
    assert _held(db, order) == [welder.object_id, karl.object_id]
    assert _task(db, karl, order).mine and _task(db, karl, order).holder_names == ["Sepp Schweisser"]
    tasks.take(db, karl, _key(other))                                # je Person genau eine
    assert _held(db, order) == [welder.object_id] and _held(db, other) == [karl.object_id]


def test_the_apprentice_joins_but_never_takes_alone(db, staff, welder, painter):
    order, _ = _order(db, staff, flow())
    seen = _task(db, painter, order)
    assert not seen.offered and not seen.join
    with pytest.raises(Forbidden) as exc:
        tasks.take(db, painter, _key(order))
    assert "mitmachen" in exc.value.detail
    tasks.take(db, welder, _key(order))
    assert _task(db, painter, order).join
    tasks.take(db, painter, _key(order))
    tasks.settle(db)
    assert _held(db, order) == [welder.object_id, painter.object_id]
    # Geht die Fachperson, bleibt, wer hilft – und der Schritt ist wieder frei für jemanden, der ihn kann.
    tasks.let_go(db, welder)
    tasks.settle(db)
    assert _held(db, order) == [painter.object_id] and _key(order) in _offered(db, welder)


def test_only_a_step_is_shared(db, staff, welder, painter, karl):
    """Jede andere Aufgabe hat eine Person – der Dienst weist ab, und die Datenbank auch (Gegenprobe: am Schritt nicht)."""
    order, (a,) = _order(db, staff, flow(first_checks=(MEASURE,)))
    steps.done(db, welder, order, 1, a.object_id, scanned=True)
    key = steps.check_key_of(order, 1)
    tasks.take(db, karl, key)
    with pytest.raises(Conflict) as exc:
        tasks.take(db, staff, key)
    assert exc.value.code == "task_taken"
    db.add(TaskFocus(person_object_id=painter.object_id, task_key="step:1:1"))
    db.add(TaskFocus(person_object_id=staff.object_id, task_key="step:1:1"))
    db.flush()
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(TaskFocus(person_object_id=welder.object_id, task_key=key))
        db.flush()


def test_an_absent_holder_does_not_hide_the_step(db, staff, welder, karl, monkeypatch):
    """«Fällt der erste krank aus, sieht sie sonst kein Mitarbeiter mehr.»"""
    order, _ = _order(db, staff, flow())
    tasks.take(db, welder, _key(order))
    assert _key(order) not in _offered(db, karl)
    monkeypatch.setattr(time_book, "absence_on", lambda book, d: SimpleNamespace(minutes=None)
                        if book.person.object_id == welder.object_id else None)
    assert _key(order) in _offered(db, karl) and _task(db, karl, order).offered
    monkeypatch.setattr(time_book, "absence_on", lambda book, d: SimpleNamespace(minutes=120))   # zwei Stunden beim Arzt
    assert _key(order) not in _offered(db, karl)


def test_who_joined_is_never_the_second_person(db, staff, welder, karl, monkeypatch):
    """T3: Karl hat mitgeschweisst, «erledigt» tippt Sepp – ohne Grund prüft Karl nicht. Gegenproben: wer nicht dabei war,
    darf; wer nur daneben tippte (unter einer Minute), darf auch."""
    order, (a,) = _order(db, staff, flow(first_checks=(MEASURE,)))
    tasks.take(db, welder, _key(order))
    note = _task(db, karl, order).join_note
    assert note == "Wer mitmacht, prüft diesen Schritt nur noch allein und mit Grund."
    tasks.take(db, karl, _key(order))
    steps.done(db, welder, order, 1, a.object_id, scanned=True)
    check = lambda: next(t for t in tasks.collect(db) if t.key == steps.check_key_of(order, 1))  # noqa: E731
    assert tasks.may(karl, check())                                  # eine Minute war es noch nicht
    monkeypatch.setattr(ds, "JOINED", timedelta(0))
    assert not tasks.may(karl, check()) and not tasks.may(welder, check()) and tasks.may(staff, check())
    with pytest.raises(Conflict) as exc:
        checking.second(db, karl, order, 1, a.object_id, [ok(0, "2")])
    assert exc.value.code == "gate_T3" and "mitgemacht" in exc.value.detail
    checking.second(db, staff, order, 1, a.object_id, [ok(0, "2")])


def test_two_people_are_told_before_nobody_can_check(db, staff, welder, monkeypatch):
    """Eine Firma mit zwei Leuten: machen beide mit, prüft niemand anderes mehr – das steht vorher da."""
    monkeypatch.setattr(tasks, "staff_of", lambda _db: [staff, welder])
    order, _ = _order(db, staff, flow(first_checks=(MEASURE,)))
    tasks.take(db, welder, _key(order))
    assert _task(db, staff, order).join_note.endswith("Danach bleibt niemand anderes zum Prüfen.")
    plain, _ = _order(db, staff, flow())
    tasks.take(db, welder, _key(plain))
    assert _task(db, staff, plain).join and _task(db, staff, plain).join_note is None


def test_helpers_count_only_for_what_came_after_they_joined():
    at = lambda m: datetime(2027, 3, 10, 8, m, tzinfo=timezone.utc)  # noqa: E731
    facts = [ds.Fact(id=1, step=1, piece=7, kind=ds.DONE, by=1), ds.Fact(id=2, step=1, piece=8, kind=ds.DONE, by=1)]
    prog = ds.progress(ds.Line.of([{"what": "Schweissen"}]), [7, 8], facts)
    ds.with_helpers(prog, [(1, at(10)), (2, at(30))], [(1, 2, at(15), at(40)), (1, 3, at(1), at(1)), (2, 4, at(1), at(9))])
    assert prog.doers == {(7, 1): {1}, (8, 1): {1, 2}}


# ── Mitnehmen ───────────────────────────────────────────────────────────────────────────────────────

def _stamp(db, who, kind, at):
    db.add(TimeEntry(person_object_id=who.object_id, kind=kind, day=clock.local_day(at), at=at, source="manual"))
    db.flush()


def test_done_takes_the_step_along_only_without_a_task(db, staff, welder, karl):
    order, (a, b) = _order(db, staff, flow(first_checks=()), count=2)
    other, _ = _order(db, staff, flow())
    steps.done(db, welder, order, 1, a.object_id, scanned=True)
    assert _held(db, order) == []                                    # nicht eingestempelt: es läuft keine Zeit
    for who in (welder, karl):
        _stamp(db, who, "in", clock.utcnow() - timedelta(minutes=30))
    tasks.take(db, karl, _key(other))
    order2, (c, d) = _order(db, staff, flow(first_checks=()), count=2)
    steps.done(db, karl, order2, 1, c.object_id, scanned=True)
    assert _held(db, other) == [karl.object_id] and _held(db, order2) == []     # er hat eine: sie bleibt
    steps.done(db, welder, order2, 1, d.object_id, scanned=True)
    assert _held(db, order2) == []                                   # der Schritt ist fertig: nichts mitzunehmen
    order3, (e, f) = _order(db, staff, flow(first_checks=()), count=2)
    steps.done(db, welder, order3, 1, e.object_id, scanned=True)
    assert _held(db, order3) == [welder.object_id]


# ── Zuordnen ────────────────────────────────────────────────────────────────────────────────────────

def _t(h, m=0):
    return datetime(2027, 3, 10, h, m, tzinfo=timezone.utc)


def test_the_latest_assignment_wins_and_the_sum_stays_what_was_stamped():
    blocks = [(_t(7), _t(12)), (_t(13), _t(17))]
    takes = [(_t(8), 1)]
    fixes = [(_t(9), _t(14), 2), (_t(10), _t(11), None), (_t(16), _t(20), 3)]
    got = ds.assign(blocks, takes, fixes)
    assert got == {None: 60 + 60, 1: 60 + 120, 2: 60 + 60 + 60, 3: 60}
    assert sum(got.values()) == 9 * 60 == sum(ds.assign(blocks, takes).values())      # I39
    assert [(x.hour, y.hour, o) for _, x, y, o in ds.stretches(blocks[:1], takes, fixes)] == [
        (7, 8, None), (8, 9, 1), (9, 10, 2), (10, 11, None), (11, 12, 2)]


@pytest.fixture
def worked(db, staff, welder, monkeypatch):
    """Gestern 07:00–12:00 gestempelt, ohne eine Aufgabe."""
    from .test_e11_pruefen import clock as same
    assert same is clock
    monkeypatch.setattr(clock, "today", lambda: clock.local_day(clock.utcnow()))
    order, _ = _order(db, staff, flow(first_checks=(YES,)))
    day = clock.today() - timedelta(days=1)
    at = lambda h, m=0: time_book.instant(day, h * 60 + m)  # noqa: E731
    _stamp(db, welder, "in", at(7))
    _stamp(db, welder, "out", at(12) + timedelta(seconds=20))
    return order, day


def _work(db, who, day):
    rows = task_time.by_day(db, who, day, day).get(day, [])
    return [(r.start, r.end, r.object_id) for r in rows]


def test_a_gap_is_assigned_by_the_person_and_the_hours_follow(db, staff, welder, worked):
    order, day = worked
    assert _work(db, welder, day) == [("07:00", "12:00", None)]
    task_time.assign(db, welder, welder, day, "0930", "11:00", order.object_id)
    assert _work(db, welder, day) == [("07:00", "09:30", None), ("09:30", "11:00", order.object_id), ("11:00", "12:00", None)]
    assert task_time.of_objects(db, [order.object_id]) == {welder.object_id: 90}
    stamps = db.query(TimeEntry).filter(TimeEntry.person_object_id == welder.object_id).count()
    assert stamps == 2                                               # Stempel und Lohn unberührt
    task_time.assign(db, welder, welder, day, "07:00", "12:00", order.object_id)       # bis ans «Gehen» um 12:00:20
    assert _work(db, welder, day) == [("07:00", "12:00", order.object_id)]
    task_time.assign(db, welder, welder, day, "07:00", "12:00", None)
    assert _work(db, welder, day) == [("07:00", "12:00", None)]
    assert db.query(TaskTake).filter(TaskTake.person_object_id == welder.object_id).count() == 3   # nichts gelöscht


def test_only_own_stamped_time_of_seven_days(db, staff, welder, worked):
    order, day = worked
    nr = order.object_id
    with pytest.raises(Forbidden):
        task_time.assign(db, staff, welder, day, "07:00", "08:00", nr)                 # auch der Admin nicht
    for start, end, field in (("06:00", "08:00", "start"), ("11:00", "13:00", "end"), ("8h", "09:00", "start")):
        with pytest.raises(Invalid) as exc:
            task_time.assign(db, welder, welder, day, start, end, nr)
        assert exc.value.field == field
    with pytest.raises(NotFound):
        task_time.assign(db, welder, welder, day, "07:00", "08:00", welder.object_id)
    with pytest.raises(Conflict) as exc:
        task_time.assign(db, welder, welder, day - timedelta(days=7), "07:00", "08:00", nr)
    assert exc.value.code == "closed"
    shown = lambda who: next(d for d in time_view.view(db, who, welder, f"{day:%Y-%m}").days if d.day == day)  # noqa: E731
    assert shown(welder).may_assign and not shown(staff).may_assign and shown(staff).work


def test_a_gap_is_no_task_but_knows_what_was_done_in_it(db, staff, welder, worked, monkeypatch):
    order, day = worked
    before = {t.key for t in tasks.collect(db)}
    task_time.assign(db, welder, welder, day, "08:00", "09:00", order.object_id)
    assert {t.key for t in tasks.collect(db)} == before
    from sqlalchemy import text
    piece = steps.load(db, order).prog.units[0]
    db.execute(text("INSERT INTO step_facts (order_id, step, piece_id, kind, scanned, created_by, created_at, updated_at) "
                    "VALUES (:o, 1, :p, 'done', true, :u, :at, :at)"),
               {"o": order.id, "p": piece, "u": welder.id, "at": time_book.instant(day, 11 * 60)})
    rows = task_time.by_day(db, welder, day, day)[day]
    assert [(r.start, r.guess) for r in rows] == [("07:00", None), ("08:00", None), ("09:00", order.object_id)]
