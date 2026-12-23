"""►►► **«Heute nötig zuerst»** (Entscheid des Inhabers 22.12.2026; ``domain/task_order``) – EINE Reihenfolge. ◄◄◄"""

from __future__ import annotations

from datetime import date, timedelta

from app.core import clock
from app.domain import competences as comp
from app.domain import task_order as to
from app.domain.task_order import Timing, place
from app.models import Message, MessageParty
from app.services import leadtime, now, planning, steps, tasks
from tests.factories import new_person, party
from tests.test_e13_schluss import _order, db, staff  # noqa: F401

TODAY = date(2026, 12, 22)
D = timedelta(days=1)
ME, OTHER = 100_000_001, 100_000_002


def _at(timing=None, since=TODAY - 30 * D, **k):
    return place(timing, since, ME, TODAY, **k)


def test_four_groups_and_one_sentence_each():
    cases = [
        (_at(Timing(term=TODAY, people=(ME,))), to.MINE, "Dein Termin: heute"),
        (_at(Timing(term=TODAY - 3 * D, people=(ME,))), to.MINE, "Dein Termin: 19.12.2026"),
        (_at(Timing(term=TODAY, people=(OTHER,))), to.TODAY, "Termin: heute"),
        (_at(Timing(due=TODAY + D, start=TODAY)), to.TODAY, "Fertig bis morgen"),
        (_at(Timing(due=TODAY + 6 * D, start=TODAY - D, run=5)), to.TODAY, "Fertig bis 28.12.2026, dauert sonst 5 Arbeitstage"),
        (_at(Timing(due=TODAY - D, start=TODAY - D, run=5)), to.TODAY, "Fertig bis gestern"),
        (_at(second=True), to.TODAY, "Jemand wartet auf die zweite Person"),
        (_at(Timing(due=TODAY + 30 * D, start=TODAY + 25 * D)), to.AGE, "Wartet seit 22.11.2026"),
        (_at(), to.AGE, "Wartet seit 22.11.2026"),
        (_at(Timing(term=TODAY + D, people=(ME,))), to.LATER, "Termin morgen"),
        (_at(since=TODAY + D), to.LATER, "Erst ab morgen")]
    for got, group, why in cases:
        assert (got.group, got.why) == (group, why)


def test_a_deadline_waits_first_and_is_urgent_two_weeks_before():
    """MWST, Quellensteuer, AHV, Jahresende: ``since`` ist der erste Tag, an dem es geht, die Frist steht im Termin."""
    for left, group, why in [(15, to.AGE, "Wartet seit 22.11.2026"), (14, to.TODAY, "Fertig bis 05.01.2027"),
                             (-1, to.TODAY, "Fertig bis gestern")]:
        got = _at(to.deadline(TODAY + left * D))
        assert (got.group, got.why) == (group, why)
    assert to.deadline(None) is None


def test_a_date_of_the_step_is_more_precise_than_the_calculation():
    """Die Planung sagt Donnerstag – dann drängt «Fertig bis» den Schritt nicht nach vorn."""
    assert _at(Timing(term=TODAY + 2 * D, due=TODAY + D)).group == to.LATER


def _worker(db):  # noqa: F811
    who = new_person(db, "employee", first_name="Ueli", last_name="Bau")
    who.competences = list(comp.SKILLS)
    return who


def test_the_owners_example_the_bracket_for_tomorrow_beats_the_old_request(db, staff):  # noqa: F811
    """Eine Konsole muss bis morgen fertig sein, daneben wartet eine Kundenanfrage seit drei Wochen. Gegenprobe: ohne
    «Fertig bis» steht die Anfrage zuerst (das ältere Datum)."""
    who, customer = _worker(db), party(db, "Anfrage")
    msg = Message(channel="c999999990", subject="Zaun", body="Bitte melden.", inbound=True, sender_object_id=customer.object_id,
                  at=clock.utcnow() - 21 * D)
    db.add(msg)
    db.flush()
    db.add(MessageParty(message_id=msg.id, object_id=customer.object_id, role="about"))
    bracket, _ = _order(db, staff, count=1)
    db.flush()
    step = steps.key_of(bracket, 1)
    ask = next(t.key for t in tasks.collect(db) if t.object_id == customer.object_id)
    seen = lambda: [m.key for m in tasks.view(db, who).visible if m.key in (ask, step)]  # noqa: E731
    assert seen() == [ask, step]
    bracket.due = clock.today() + D
    db.flush()
    assert seen() == [step, ask]


def test_the_usual_duration_comes_from_the_last_runs(db, staff, monkeypatch):  # noqa: F811
    """Fertig in 20 Tagen: ohne Erfahrung drängt es nicht; dauerten die letzten Läufe 30 Arbeitstage, schon."""
    order, _ = _order(db, staff, count=1)
    order.due = clock.today() + 20 * D
    db.flush()
    place_now = lambda: tasks.place_of(next(t for t in tasks.collect(db) if t.key == steps.key_of(order, 1)), None)  # noqa: E731
    assert place_now().group == to.AGE
    monkeypatch.setattr(leadtime, "runs", lambda *a, **k: [30])
    assert place_now().group == to.TODAY and "dauert sonst 30 Arbeitstage" in place_now().why


def test_the_feed_and_now_read_the_same_order(db, staff):  # noqa: F811
    """Runde A, K3: der Feed zeigte Auftrag 1, «Jetzt» Auftrag 2. Heute ist die erste angebotene Aufgabe dieselbe."""
    who = _worker(db)
    orders = [_order(db, staff, count=1)[0] for _ in range(3)]
    planning.set_date(db, staff, orders[2], 1, day=clock.today(), people_nrs=[who.object_id])
    seen = now.both(db, who)
    offered = [m for m in seen.visible if m.offered]
    assert offered[0].key == seen.now.next[0].key == steps.key_of(orders[2], 1)
    assert offered[0].why == seen.now.next[0].why == "Dein Termin: heute"
