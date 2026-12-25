"""►►► **«Nachfragen»** (``services/unsent.asks``) – zehn Tage nach dem ersten Versand der geltenden, offenen Offerte steht
genau eine Aufgabe am Auftrag; der erste Anruf oder die erste Mail mit der Kundschaft dazu ab diesem Tag beendet sie. ◄◄◄

Bug-Formen (je gegengeprüft): (a) das Anliegen zählt nicht – die Antwort «Re: Offerte …» lässt die Aufgabe stehen;
(b) wer beteiligt ist, zählt nicht – die Mail an den Lieferanten beendet sie; (c) ein Kontakt vor dem Tag beendet sie;
(d) eine wartende, gescheiterte oder zurückgekommene Mail zählt.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import event

from app.core import clock
from app.core.database import engine
from app.domain import competences as comp
from app.models import Document, Message, MessageCopy
from app.schemas.communication import MessageIn
from app.schemas.money import CancelIn, RejectIn
from app.services import communication, credits, log, offers, tasks, unsent
from app.services import money as beleg
from tests.factories import party
from tests.test_e13_schluss import db, staff  # noqa: F401
from tests.test_geld import _channel
from tests.test_gestellt_nicht_gesendet import _order
from tests.test_offerte_schluss import _accept

#: Heute um 10:00 Ortszeit – fest, damit kein Lauf über Mitternacht einen Tag verschiebt.
START = datetime.combine(clock.today(), datetime.min.time(), clock.ZONE) + timedelta(hours=10)


@pytest.fixture()
def at(monkeypatch):
    """``at(n)``: es ist der n-te Tag nach dem Start."""
    def go(days, hours=0):
        now = START + timedelta(days=days, hours=hours)
        monkeypatch.setattr(clock, "utcnow", lambda: now)
        monkeypatch.setattr(clock, "today", lambda: clock.local_day(now))
        return now
    go(0)
    return go


def _asks(db):  # noqa: F811
    return [t for t in tasks.collect(db) if t.key.startswith("offer-ask:")]


def _offer(db, staff, order=None, until=None):  # noqa: F811
    order = order or _order(db, staff, "offer")
    offers.release(db, staff, order.object_id, until)
    paper = offers.current(db, beleg.voucher_of(db, order))
    doc = db.get(Document, paper.document_id)
    return SimpleNamespace(order=order, doc=doc, party=order.party_object_id, nr=order.object_id,
                           subject=f"Offerte {doc.object_id}")


def _msg(db, staff, to, subject, *, channel=None, out=True, **kw):  # noqa: F811
    """Eine Mail (oder ein Anruf) – ``out``: sie ging hinaus."""
    msg = communication.create(db, MessageIn(channel=channel or _channel(db, staff), to=[to], subject=subject, body="Text", **kw),
                               staff)
    if msg.outgoing and out:
        msg.outgoing = False
        db.add(MessageCopy(message_id=msg.id, channel=msg.channel, gmail_id=f"g{msg.id}"))
    db.flush()
    return msg


def _send(db, staff, o, **kw):  # noqa: F811
    return _msg(db, staff, kw.pop("to", o.party), o.subject, documents=[o.doc.object_id], **kw)


def _call(db, staff, o, **kw):  # noqa: F811
    return _msg(db, staff, o.party, "Rückfrage", channel="phone", about=[o.nr], **kw)


def _reply(db, sender, subject):  # noqa: F811
    """Eine Antwort, wie das Postfach sie ablegt."""
    msg = Message(sender_object_id=sender, channel="c1", subject=f"Re: {subject}", body="Hallo", at=clock.utcnow(),
                  inbound=True)
    return communication.write(db, msg, {"to": [], "cc": [], "bcc": [], "about": []})


def _lost(db, msg, event_name):  # noqa: F811
    msg.outgoing = False
    if event_name == "mail.gave_up":
        db.query(MessageCopy).filter(MessageCopy.message_id == msg.id).delete()
    log.event(db, event_name, msg.sender_object_id, {"reason": "unbekannt"}, table="messages", row=msg.id)
    db.flush()


@pytest.mark.parametrize("by_hand", [False, True])
def test_the_tenth_day_asks_once_at_the_order(db, staff, at, by_hand):  # noqa: F811
    o = _offer(db, staff)
    if by_hand:
        unsent.hand_over(db, staff, o.doc)
        # Das Log schreibt die Datenbank mit ihrer Uhr – sein Tag ist der echte.
    else:
        _send(db, staff, o)
    at(9)
    assert _asks(db) == [] and not offers._offers_out(db, beleg.voucher_of(db, o.order))[0]["ask"]
    at(10)
    [task] = _asks(db)
    assert (task.key, task.object_id, task.part, task.competence, task.since) == (
        f"offer-ask:{o.doc.object_id}", o.nr, "geld", comp.BUERO, tasks.start_of(clock.today()))
    assert offers._offers_out(db, beleg.voucher_of(db, o.order))[0]["ask"]


def test_never_sent_never_asks(db, staff, at):  # noqa: F811
    _offer(db, staff)
    at(20)
    assert _asks(db) == []


def test_a_second_mail_does_not_start_again(db, staff, at):  # noqa: F811
    o = _offer(db, staff)
    _send(db, staff, o)
    at(5)
    _send(db, staff, o)
    at(10)
    assert len(_asks(db)) == 1


def test_a_call_ends_it_for_good(db, staff, at):  # noqa: F811
    o = _offer(db, staff)
    _send(db, staff, o)
    at(12)
    _call(db, staff, o)
    assert _asks(db) == []
    at(29)
    assert _asks(db) == []


def test_the_reply_by_subject_ends_it(db, staff, at):  # noqa: F811
    """(a): die Antwort trägt nur das Anliegen der Offerten-Mail."""
    o = _offer(db, staff)
    _send(db, staff, o)
    at(11)
    _reply(db, party(db, "Fremd").object_id, o.subject)
    assert len(_asks(db)) == 1, "gleicher Betreff, andere Kundschaft"
    _reply(db, o.party, o.subject)
    assert _asks(db) == []


def test_a_contact_before_the_day_changes_nothing(db, staff, at):  # noqa: F811
    o = _offer(db, staff)
    _send(db, staff, o)
    at(1)
    _reply(db, o.party, o.subject)
    at(9)
    _call(db, staff, o)
    at(10)
    assert len(_asks(db)) == 1


def test_only_the_customer_counts(db, staff, at):  # noqa: F811
    """(b): die Mail an den Lieferanten betrifft den Auftrag, spricht aber nicht mit der Kundschaft."""
    o = _offer(db, staff)
    _send(db, staff, o)
    at(11)
    _msg(db, staff, party(db, "Stahl").object_id, "Material", about=[o.nr])
    assert len(_asks(db)) == 1


def test_who_received_the_offer_counts_too(db, staff, at):  # noqa: F811
    o = _offer(db, staff)
    other = party(db, "Einkauf")
    _msg(db, staff, o.party, "Rundfrage", documents=[o.doc.object_id])
    _send(db, staff, o, to=other.object_id)
    at(11)
    _reply(db, other.object_id, o.subject)
    assert _asks(db) == []


def test_a_plan_counts_when_its_time_comes(db, staff, at):  # noqa: F811
    o = _offer(db, staff)
    _send(db, staff, o)
    now = at(11)
    _call(db, staff, o, at=now + timedelta(days=2))
    mail = _msg(db, staff, o.party, "Nachfrage", about=[o.nr], out=False, at=now + timedelta(days=3))
    at(12)
    assert mail.outgoing and len(_asks(db)) == 1
    at(13, 1)
    assert _asks(db) == []


@pytest.mark.parametrize("why", ["mail.gave_up", "mail.bounced", "waiting"])
def test_what_reached_nobody_does_not_count(db, staff, at, why):  # noqa: F811
    """(d): weder als Versand noch als Kontakt."""
    o = _offer(db, staff)
    first = _send(db, staff, o, out=False)
    if why != "waiting":
        _lost(db, first, why)
    at(3)
    _send(db, staff, o)
    at(10)
    assert _asks(db) == [], "gezählt wird ab der Mail, die ankam"
    at(13)
    assert len(_asks(db)) == 1
    second = _msg(db, staff, o.party, "Nachfrage", about=[o.nr], out=False)
    if why != "waiting":
        _lost(db, second, why)
    assert len(_asks(db)) == 1


def test_notes_and_internal_messages_do_not_count(db, staff, at):  # noqa: F811
    o = _offer(db, staff)
    _send(db, staff, o)
    at(11)
    for channel, to in (("note", []), ("intern", [staff.object_id])):
        communication.create(db, MessageIn(channel=channel, to=to, about=[o.nr, o.party], subject=o.subject, body="Notiz"), staff)
    assert len(_asks(db)) == 1


@pytest.mark.parametrize("end", ["accept", "reject", "cancel", "expire"])
def test_the_answer_ends_it(db, staff, at, end):  # noqa: F811
    o = _offer(db, staff)
    _send(db, staff, o)
    at(11)
    assert len(_asks(db)) == 1
    if end == "accept":
        _accept(db, staff, o.order)
    elif end == "reject":
        offers.reject_by_hand(db, staff, o.nr, RejectIn(name="Hans Muster", via="phone"))
    elif end == "cancel":
        credits.cancel(db, staff, o.nr, CancelIn(reason="Irrtum"))
    else:
        at(60)
        assert any(t.key.startswith("money-next:") for t in tasks.collect(db) if t.object_id == o.nr), "sonst verstummte er"
    assert _asks(db) == []


def test_a_new_offer_starts_again(db, staff, at):  # noqa: F811
    o = _offer(db, staff)
    _send(db, staff, o)
    at(11)
    new = _offer(db, staff, o.order)
    assert _asks(db) == [], "die neue ist noch nicht draussen, die alte gilt nicht mehr"
    _send(db, staff, new)
    at(20)
    assert _asks(db) == []
    at(21)
    assert [t.key for t in _asks(db)] == [f"offer-ask:{new.doc.object_id}"]


def test_a_short_offer_never_asks(db, staff, at):  # noqa: F811
    o = _offer(db, staff, until=clock.today() + timedelta(days=5))
    _send(db, staff, o)
    for n in range(15):
        at(n)
        assert _asks(db) == []


def test_two_orders_of_the_same_person_stay_apart(db, staff, at):  # noqa: F811
    from tests.test_geld import line, make_order
    from app.domain import template as tpl
    one = _offer(db, staff)
    order = make_order(db, staff, content=tpl.clean({"billing": "offer"}), customer=beleg.people.by_object_id(db, one.party))
    beleg.add_line(db, order.object_id, line())
    two = _offer(db, staff, order)
    _send(db, staff, one)
    _send(db, staff, two)
    at(11)
    assert {t.object_id for t in _asks(db)} == {one.nr, two.nr}
    _call(db, staff, one)
    assert [t.object_id for t in _asks(db)] == [two.nr]


def test_the_number_of_queries_does_not_grow(db, staff, at):  # noqa: F811
    from app.core import reading

    def count(more):
        for _ in range(more):
            _send(db, staff, _offer(db, staff))
        at(11)
        db.flush()
        db.expire_all()
        seen = []
        hook = lambda *a: seen.append(a[2])  # noqa: E731
        event.listen(engine, "before_cursor_execute", hook)
        try:
            with reading.once():
                found = unsent.asks(db)
        finally:
            event.remove(engine, "before_cursor_execute", hook)
        at(0)
        return len(found), len(seen)
    few, many = count(2), count(6)
    assert (few[0], many[0]) == (2, 8)
    assert many[1] == few[1]
