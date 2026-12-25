"""►►► **Eine Erinnerung ohne Empfänger geht an die Person, die sie setzt** (``communication.create``). ◄◄◄

Bug-Form (gegengeprüft): ohne die Zeile in ``create`` wird aus «in drei Monaten nachfragen» eine stille Notiz, und
niemand erfährt am Tag davon.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from app.core import clock
from app.domain.errors import Invalid
from app.schemas.communication import MessageIn
from app.services import communication
from tests.factories import party
from tests.test_e13_schluss import db, staff  # noqa: F401


def _write(db, staff, **kw):  # noqa: F811
    about = party(db, "Keller").object_id
    return communication.create(db, MessageIn(channel="intern", about=[about], body="Nachfragen", **kw), staff)


def test_with_a_day_it_waits_and_then_asks_me(db, staff, monkeypatch):  # noqa: F811
    day = clock.utcnow() + timedelta(days=90)
    msg = _write(db, staff, subject="Prüfung", at=day)
    assert msg.channel == "intern"
    assert communication.load(db, [msg.id])[0].to[0].object_id == staff.object_id
    assert communication.open_threads(db) == []
    monkeypatch.setattr(clock, "utcnow", lambda: day + timedelta(minutes=1))
    [mine] = communication.open_threads(db)
    assert (mine.place, mine.topic, mine.only) == (staff.object_id, msg.topic, staff.object_id)


def test_without_a_time_or_in_the_past_it_stays_a_note(db, staff):  # noqa: F811
    assert _write(db, staff).channel == "note"
    assert _write(db, staff, at=clock.utcnow() - timedelta(days=1)).channel == "note"


def test_a_reminder_needs_its_subject(db, staff):  # noqa: F811
    with pytest.raises(Invalid) as e:
        _write(db, staff, at=clock.utcnow() + timedelta(days=1))
    assert e.value.field == "subject"


def test_who_is_asked_must_see_the_question(db, staff):  # noqa: F811
    """Bug-Form: hinter dem Schloss bekam die gefragte Person still keine Aufgabe."""
    from tests.factories import new_person
    mia = new_person(db, "employee", first_name="Mia", last_name="Roth")
    ask = {"subject": "Frage", "to": [mia.object_id]}
    with pytest.raises(Invalid) as e, db.begin_nested():
        _write(db, staff, viewers=[staff.object_id], **ask)
    assert e.value.field == "to" and "Mia Roth" in str(e.value)
    msg = _write(db, staff, viewers=[staff.object_id, mia.object_id], **ask)
    assert [t.only for t in communication.open_threads(db)] == [mia.object_id] and msg.viewers


def test_an_inherited_lock_does_not_swallow_my_reminder(db, staff):  # noqa: F811
    from tests.factories import new_person
    mia = new_person(db, "employee", first_name="Mia", last_name="Roth")
    first = _write(db, staff, subject="Heikel", to=[mia.object_id], viewers=[mia.object_id])
    first.viewers = [mia.object_id]
    db.flush()
    mine = _write(db, staff, subject="Heikel", at=clock.utcnow() + timedelta(days=1), answers=first.id)
    assert staff.object_id in mine.viewers
