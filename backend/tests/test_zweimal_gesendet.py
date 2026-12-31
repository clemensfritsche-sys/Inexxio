"""►►► **Zweimal gesendet zählt nicht doppelt** ◄◄◄ – Auftrag anlegen, Anzahlungs- und Teilrechnung stellen.

Kommt die Antwort nicht an (schlechtes Netz), tippt man noch einmal. Der Server fragt dann nach wie bei einer Zahlung
(409 ``ask``, ``sure``). Bug-Formen: zwei gleiche Aufträge mit doppelten Stücken; dieselbe Teilrechnung mit zwei Nummern."""

from __future__ import annotations

import threading
from datetime import timedelta

import pytest

from app.core import clock
from app.core.actor import act
from app.domain import article as art
from app.domain.errors import Conflict
from app.models import Order, UserProfile
from app.schemas.communication import MessageIn
from app.schemas.money import CreditIn, InvoiceIn, PartIn
from app.services import articles, credits, invoices, orders, sending, templates
from tests.factories import house, new_person, party
from tests.runner import session
from tests.test_e13_schluss import PART
from tests.test_offerte_schluss import _order, content

FLOW = {"billing": "none", "start": {"pieces": "new"}, "finish": {"good": "stock", "papers": []},
        "steps": [{"what": "Bauen", "who": ["Bauen"], "where": "here", "sometimes": False}]}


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
    who.competences = ["Bauen", "Konstruieren", "Büro"]
    act(db, "person", who.object_id, "test")
    return who


def _data(db, staff, **kw):
    found = templates.create(db, staff, "Konsolen bauen")
    templates.release(db, staff, found, FLOW, "Erste")
    console = articles.create(db, staff, "Konsole")
    articles.release(db, staff, console, PART, "Erste Fassung", None, art.Change())
    return {"template": found.object_id, "party": party(db, "Kunde").object_id, "article": console.object_id, "count": 2, **kw}


def _asks(run):
    with pytest.raises(Conflict) as e:
        run()
    assert (e.value.code, e.value.field) == ("ask", "sure")
    return e.value.detail


def test_the_same_order_twice_asks_first(db, staff):
    data = _data(db, staff, title="Konsolen Halle 2")
    first = orders.create_by_hand(db, staff, data)
    with db.begin_nested() as sp:
        assert str(first.object_id) in _asks(lambda: orders.create_by_hand(db, staff, data))
        sp.rollback()
    assert orders.create_by_hand(db, staff, {**data, "sure": True}).object_id != first.object_id


@pytest.mark.parametrize("other", [
    {"title": "Konsolen Halle 3"}, {"count": 3}, {"due": clock.today() + timedelta(days=9)},
    {"currency": "EUR", "lines": []},
    {"lines": [{"kind": "goods", "text": "Konsole", "quantity": "2", "price": "80.00"}]}])
def test_another_order_is_never_asked(db, staff, other):
    """Gegenprobe: jede andere Angabe ist ein anderer Auftrag."""
    data = _data(db, staff, title="Konsolen Halle 2")
    orders.create_by_hand(db, staff, data)
    assert orders.create_by_hand(db, staff, {**data, **other}).object_id


def test_another_person_or_later_is_never_asked(db, staff):
    data = _data(db, staff)
    first = orders.create_by_hand(db, staff, data)
    other = new_person(db, "admin", first_name="Ute", last_name="Prüfer")
    assert orders.create_by_hand(db, other, data).object_id
    first.created_at = clock.utcnow() - timedelta(minutes=orders.TWIN_MINUTES + 1)
    db.flush()
    assert orders.create_by_hand(db, staff, data).object_id


def test_two_requests_at_once_are_one_order(monkeypatch):
    """Beide zugleich: ohne die Sperre sähe keine die andere – beide fragen, bevor eine speichert."""
    s = session()
    house(s)
    who = new_person(s, "admin", first_name="Rita", last_name="Rennen")
    who.competences = ["Bauen", "Konstruieren", "Büro"]
    act(s, "person", who.object_id, "test")
    # Ohne Artikel: neue Stücke warten schon an der Sperre ihres Artikels, das verdeckte die Bug-Form.
    found = templates.create(s, who, "Service")
    templates.release(s, who, found, content("nothing"), "Erste")
    data, me = {"template": found.object_id, "party": party(s, "Kunde").object_id}, who.id
    s.commit()
    out, met = [], threading.Barrier(2)
    real = orders.twin_question

    def slow(*a):
        said = real(*a)
        try:
            met.wait(2)
        except threading.BrokenBarrierError:
            pass
        return said
    monkeypatch.setattr(orders, "twin_question", slow)

    def one():
        t = session()
        try:
            person = t.get(UserProfile, me)
            act(t, "person", person.object_id, "test")
            orders.create_by_hand(t, person, data)
            t.commit()
            out.append("ok")
        except Conflict as e:
            t.rollback()
            out.append(e.code)
        finally:
            t.close()
    threads = [threading.Thread(target=one) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert sorted(out) == ["ask", "ok"]
    assert s.query(Order).filter(Order.created_by == me).count() == 1
    s.close()


def test_the_same_part_invoice_twice_asks_first(db, staff):
    order = _order(db, staff)
    release = lambda **kw: invoices.part_release(db, staff, order.object_id, "partial", PartIn(**kw))[1]  # noqa: E731
    first = release(percent=10)
    assert str(first.object_id) in _asks(lambda: release(percent=10))
    assert release(percent=20).object_id                                  # ein anderer Betrag ist eine andere Rechnung
    assert release(percent=10, sure=True).object_id != first.object_id


def test_a_credited_part_invoice_is_no_twin(db, staff):
    order = _order(db, staff)
    first = invoices.part_release(db, staff, order.object_id, "partial", PartIn(percent=10))[1]
    credits.release(db, staff, order.object_id, CreditIn(invoice=str(first.object_id), reason="Falscher Zeitraum"))
    assert invoices.part_release(db, staff, order.object_id, "partial", PartIn(percent=10))[1]


def test_the_mail_that_issues_it_asks_too(db, staff):
    """«Freigeben und senden» stellt dieselbe Rechnung – und fragt genauso; die Vorschau fragt nie."""
    order = _order(db, staff)
    mail = lambda **kw: sending.invoice_paper(db, staff, InvoiceIn(order=order.object_id, paper="partial", percent=10, **kw))  # noqa: E731
    first = mail()
    _asks(mail)
    seen = sending.PREVIEW.set(True)
    try:
        assert mail()
    finally:
        sending.PREVIEW.reset(seen)
    assert mail(sure=True)[0].object_id != first[0].object_id
    assert "sure" in MessageIn.model_json_schema()["$defs"]["InvoiceIn"]["properties"]
