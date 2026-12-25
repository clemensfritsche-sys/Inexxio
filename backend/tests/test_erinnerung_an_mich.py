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
