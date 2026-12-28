"""►►► **Was eine Mail über ihren Absender sagt** (28.12.2026) – ein Vorschlag, den ein Mensch übernimmt. ◄◄◄

Jeder Test trägt eine Bug-Form: der Text kommt von einem Fremden."""

from __future__ import annotations

import uuid
from datetime import timedelta
from types import SimpleNamespace

import pytest

from app.core import clock
from app.domain.errors import NotFound
from app.models import Log, Mailbox, Message
from app.services import ai, handgriff, log, mail_parse, mailbox, people, sender_read, sites, tasks, tick
from tests import factories
from tests.runner import session

SIGNED = "Guten Tag\n\nFreundliche Grüsse\nLea Muster\nBeispiel{x} AG\nSeestrasse 5\n8400 Winterthur\nTel. 052 378 22 47"


@pytest.fixture()
def w(monkeypatch):
    """Festgeschrieben: der Probelauf läuft in eigener Sitzung."""
    db = session()
    x = uuid.uuid4().hex[:6]
    w = SimpleNamespace(db=db, x=x, boss=factories.new_person(db, "admin"), staff=factories.new_person(db, "employee"),
                        other=factories.new_person(db, "admin"), own=factories.new_firm(db, own=True))
    w.box = Mailbox(channel=f"c{w.own.object_id}", address=f"info@{x}.test", owner_object_id=w.boss.object_id, token="x")
    db.add(w.box)
    w.sender = people.ensure(db, f"lea@beispiel{x}.test")
    db.commit()
    w.read = {}
    monkeypatch.setattr(ai, "available", lambda _db: True)
    monkeypatch.setattr(ai, "ask", lambda _db, **kw: w.asked.append(kw) or sender_read.Read(**w.read))
    monkeypatch.setattr(mailbox, "proven", lambda *_a: False)
    w.asked = []
    yield w
    db.rollback()
    # Festgeschrieben heisst: wegräumen – sonst zählen diese Mails anderswo als offen.
    db.query(Message).filter(Message.sender_object_id == w.sender.object_id).update({"is_active": False})
    w.box.is_active = w.own.is_active = False
    db.commit()
    db.close()


def _mail(w, body=None, **kw) -> Message:
    msg = Message(sender_object_id=w.sender.object_id, channel=w.box.channel, subject="Anfrage", at=clock.utcnow(),
                  body=(body or SIGNED).replace("{x}", w.x), inbound=True, **kw)
    w.db.add(msg)
    w.db.commit()
    return msg


FULL = {"first_name": "Lea", "last_name": "Muster", "phone": "052 378 22 47", "legal_form": "AG",
        "street": "Seestrasse 5", "zip": "8400", "city": "Winterthur"}


def _run(w, body=None, read=None, **kw):
    w.read = {**FULL, "company": f"Beispiel{w.x}"} if read is None else read
    msg = _mail(w, body, **kw)
    got = sender_read.read_one(w.db, msg.id)
    w.db.commit()
    return msg, got


def _cards(w, who):
    return handgriff.open_at(w.db, w.sender.object_id, who)


def test_one_proposal_with_everything_taken_in_one_step(w):
    """Bug-Form: Firma und Geschäftsadresse brauchten zwei Vorschläge, der zweite scheiterte am ersten."""
    msg, got = _run(w)
    assert got == 1 and "tools" not in w.asked[0]
    card, = _cards(w, w.staff)
    assert card.source == "Mail" and card.opens == "take" and w.sender.email in card.line
    assert {v.field for v in card.values} == {"first_name", "last_name", "phone", "new_company", "new_address"}
    _h, out = handgriff.run(w.db, w.staff, card.id, card.rev)
    assert out.ok, out.detail
    w.db.expire_all()
    p = people.get(w.db, w.sender.object_id)
    assert (p.first_name, p.last_name, p.phone) == ("Lea", "Muster", "+41 52 378 22 47")
    assert p.company.company_name == f"Beispiel{w.x}" and [(a.account, a.city) for a in p.addresses] == [("business", "Winterthur")]
    assert not _cards(w, w.staff) and msg.id not in sender_read.due(w.db, 1000)


def test_only_what_stands_in_the_mail(w):
    """Bug-Form: die KI ergänzt eine Nummer, die niemand schrieb."""
    _run(w, "Gruss Lea Muster", {**FULL, "company": "Erfunden"})
    card, = _cards(w, w.staff)
    assert {v.field for v in card.values} == {"first_name", "last_name"}
    assert not sender_read.stands("AG", "Magazin") and not sender_read._rings("052 378 22 48", "052 378 22 47")


def test_what_is_there_stays(w):
    """Bug-Form (Rückruf-Betrug): «meine neue Nummer» ersetzt die richtige; ein von Hand geschriebener Name kippt."""
    w.sender.phone, w.sender.last_name = "+41 44 111 22 33", "Keller"
    w.db.commit()
    _run(w)
    card, = _cards(w, w.staff)
    assert {v.field for v in card.values} == {"new_company", "new_address"}


def test_a_known_person_needs_a_proven_sender(w, monkeypatch):
    """Bug-Form: jemand schreibt unter der Adresse einer Kundin."""
    w.sender.created_at = clock.utcnow() - timedelta(days=3)
    w.db.commit()
    assert _run(w)[1] == 0 and not w.asked and not _cards(w, w.staff)
    monkeypatch.setattr(mailbox, "proven", lambda *_a: True)
    assert _run(w)[1] == 1


def test_a_known_firm_only_with_its_own_domain(w):
    """Bug-Form: ein Fremder nennt eine Kundin als Arbeitgeberin und steht als deren Angestellter da."""
    firm = sites.create(w.db, {"company_name": f"Beispiel{w.x}", "legal_form": "AG"})
    w.db.commit()
    _run(w)
    card, = _cards(w, w.staff)
    assert not {"new_company", "company_object_id"} & {v.field for v in card.values} and firm.company_name in card.line
    handgriff.drop(w.db, w.staff, card.id)
    factories.new_person(w.db, company=firm.object_id, email=f"kollege@beispiel{w.x}.test")
    w.db.commit()
    _run(w)
    card, = _cards(w, w.staff)
    assert [v.field for v in card.values] == ["company_object_id"], "Weggelegtes kommt nicht wieder"


def test_the_same_free_provider_says_nothing_about_the_firm(w):
    firm = factories.new_firm(w.db)
    factories.new_person(w.db, company=firm.object_id, email=f"a{w.x}@bluewin.ch")
    stranger = factories.new_person(w.db, email=f"b{w.x}@bluewin.ch")
    assert sender_read._firm_of_domain(w.db, stranger) is None


def test_a_personal_mail_shows_it_only_to_its_people(w):
    """Bug-Form: der Vorschlag verrät dem zweiten Admin eine Mail, die er nicht sieht."""
    _run(w, personal=[w.boss.object_id])
    card, = _cards(w, w.boss)
    assert not _cards(w, w.other) and not _cards(w, w.staff)
    with pytest.raises(NotFound):
        handgriff.assert_may(w.db, card.id, w.other)


def test_it_is_no_task_of_its_own_and_goes_with_its_mail(w):
    msg, _ = _run(w)
    card, = _cards(w, w.staff)
    assert not [t for t in tasks._proposals(w.db) if t.object_id == w.sender.object_id]
    msg.is_active = False
    w.db.commit()
    assert not _cards(w, w.staff)
    with pytest.raises(NotFound):
        handgriff.assert_may(w.db, card.id, w.staff)


def test_which_mails_are_read(w):
    """Je Mail einmal; nie Vertrauliches, nie Personal, nie solange ein Vorschlag offen ist, höchstens dreimal am Tag."""
    locked, first = _mail(w, viewers=[w.boss.object_id]), _mail(w)
    assert first.id in sender_read.due(w.db, 1000) and locked.id not in sender_read.due(w.db, 1000)
    _run(w)
    assert first.id not in sender_read.due(w.db, 1000), "erst entscheiden, dann weiterlesen"
    handgriff.drop(w.db, w.staff, _cards(w, w.staff)[0].id)
    w.db.commit()
    assert first.id in sender_read.due(w.db, 1000)
    for _ in range(2):
        log.event(w.db, "mail.followed", w.sender.object_id, {"message": 0})
    w.db.commit()
    assert first.id not in sender_read.due(w.db, 1000)


def test_without_ai_it_waits_and_a_failure_counts(w, monkeypatch):
    msg = _mail(w)
    monkeypatch.setattr(ai, "available", lambda _db: False)
    assert sender_read.read_one(w.db, msg.id) is tick.STOP
    monkeypatch.setattr(ai, "available", lambda _db: True)
    monkeypatch.setattr(ai, "ask", lambda *_a, **_k: None)
    for _ in range(3):
        sender_read.read_one(w.db, msg.id)
    w.db.commit()
    assert msg.id not in sender_read.due(w.db, 1000)
    assert w.db.query(Log).filter(Log.event == "mail.follow_failed", Log.object_id == w.sender.object_id).count() == 3


def test_a_firm_chosen_meanwhile_is_not_overwritten(w):
    _run(w)
    card, = _cards(w, w.staff)
    people.get(w.db, w.sender.object_id).company_object_id = factories.new_firm(w.db).object_id
    w.db.commit()
    with pytest.raises(Exception, match="Inzwischen geändert: Firma"):
        handgriff.run(w.db, w.staff, card.id, card.rev)


GOOD = "mx.google.com; dkim=pass header.i=@firma.ch header.s=a header.b=x; dmarc=pass (p=NONE sp=NONE dis=NONE) header.from=firma.ch"


@pytest.mark.parametrize("value,ok", [
    (GOOD, True), ("mx.google.com; dkim=pass header.i=@firma.ch header.s=a header.b=x", True),
    ("mx.google.com; dkim=pass header.i=@post.example.com header.s=a", False), ("evil.test; dmarc=pass header.from=firma.ch", False),
    ('mx.google.com; spf=pass (x; dmarc=pass header.from=firma.ch ) smtp.mailfrom="; dmarc=pass header.from=firma.ch "@evil.test', False),
    ("mx.google.com; dmarc=fail (p=NONE) header.from=firma.ch", False)])
def test_only_googles_own_word_proves_a_sender(value, ok):
    head = [{"name": "Authentication-Results", "value": value}, {"name": "Authentication-Results", "value": GOOD}]
    assert mail_parse.proven(head, "lea@firma.ch") is ok, "der zweite Kopf kommt vom Absender"
    assert not mail_parse.proven([], "lea@firma.ch")


def test_a_receipt_does_not_open_the_door_for_adverts():
    """Bug-Form: «noreply» schickt einmal ein PDF, danach kommt auch seine Werbung."""
    def goes(addr, head=None, labels=()):
        return mail_parse.belongs(set(labels), head or {}, addr, {}, answer=False, known=True)
    assert not goes("noreply@shop.ch", {"list-unsubscribe": "x"}) and not goes("no-reply@shop.ch", labels=["CATEGORY_PROMOTIONS"])
    assert goes("noreply@shop.ch") and goes("lea@shop.ch", {"list-unsubscribe": "x"})
