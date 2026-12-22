"""►►► **Gestellt, aber nicht gesendet** (``services/unsent``, Runde A) – das Papier liegt, und jemand muss es merken. ◄◄◄"""

from __future__ import annotations

from datetime import timedelta

import pytest

from app.core import clock
from app.domain import competences as comp
from app.domain import template as tpl
from app.domain.errors import Conflict, Forbidden
from app.models import Document, Offer
from app.schemas.communication import MessageIn
from app.schemas.money import CancelIn, ServiceIn
from app.services import communication, credits, invoices, log, offers, tasks, unsent
from app.services import money as beleg
from tests.factories import new_person, party
from tests.test_e13_schluss import db, staff  # noqa: F401
from tests.test_geld import _channel, line, make_order
from tests.test_offerte_schluss import _accept


def _order(db, staff, billing="at_end"):  # noqa: F811
    order = make_order(db, staff, content=tpl.clean({"billing": billing}), customer=party(db, "Keller"))
    beleg.add_line(db, order.object_id, line())
    return order


def _todo(db):  # noqa: F811
    return {t.object_id: t for t in tasks.collect(db) if t.key.startswith("money-send:")}


def _invoice(db, staff):  # noqa: F811
    order = _order(db, staff)
    _, doc = invoices.release(db, staff, order.object_id, ServiceIn())
    return order, doc


def _mail(db, staff, order, doc):  # noqa: F811
    return communication.create(db, MessageIn(channel=_channel(db, staff), to=[order.party_object_id], subject="Rechnung",
                                              body="Anbei.", documents=[doc.object_id]), staff)


def test_an_invoice_without_a_mail_is_a_task_until_it_goes_out(db, staff):  # noqa: F811
    order, doc = _invoice(db, staff)
    task = _todo(db)[doc.object_id]
    assert (task.key, task.part, task.competence, task.since) == (
        f"money-send:{doc.object_id}", "senden", comp.BUERO, doc.created_at)
    assert unsent.of(db, doc).party == order.party_object_id
    msg = _mail(db, staff, order, doc)
    assert _todo(db) == {} and unsent.of(db, doc) is None
    # Ein Rückläufer: niemand hat sie – sie ist wieder zu senden.
    log.event(db, "mail.bounced", order.party_object_id, {"reason": "unbekannt"}, table="messages", row=msg.id)
    assert doc.object_id in _todo(db)


def test_by_hand_needs_the_right_and_counts_once(db, staff):  # noqa: F811
    _, doc = _invoice(db, staff)
    other = new_person(db, "employee", first_name="Pia", last_name="Bau")
    other.competences = [comp.BAUEN]
    with pytest.raises(Forbidden):
        unsent.hand_over(db, other, doc)
    unsent.hand_over(db, staff, doc)
    assert _todo(db) == {}
    with pytest.raises(Conflict):
        unsent.hand_over(db, staff, doc)


def test_an_offer_asks_only_while_it_stands(db, staff, monkeypatch):  # noqa: F811
    """Angenommen, abgelöst oder abgelaufen braucht sie niemand mehr; die neue Offerte schon."""
    order = _order(db, staff, "offer")
    first = offers.release(db, staff, order.object_id, None)
    papers = lambda: [db.get(Document, o.document_id).object_id for o in  # noqa: E731
                      db.query(Offer).filter(Offer.voucher_id == beleg.voucher_of(db, order).id).order_by(Offer.id)]
    assert first is not None and set(_todo(db)) == set(papers())
    offers.release(db, staff, order.object_id, None)
    assert set(_todo(db)) == {papers()[1]}
    last = db.query(Offer).order_by(Offer.id.desc()).first()
    monkeypatch.setattr(clock, "today", lambda: last.valid_until + timedelta(days=1))
    assert _todo(db) == {}
    monkeypatch.undo()
    _accept(db, staff, order)
    assert _todo(db) == {}


def test_a_cancelled_or_older_paper_stays_quiet(db, staff, monkeypatch):  # noqa: F811
    order, doc = _invoice(db, staff)
    monkeypatch.setattr(unsent, "SINCE", clock.today() + timedelta(days=2))
    assert _todo(db) == {}
    monkeypatch.undo()
    assert doc.object_id in _todo(db)
    credits.cancel(db, staff, order.object_id, CancelIn(reason="Irrtum"))
    assert _todo(db) == {}
