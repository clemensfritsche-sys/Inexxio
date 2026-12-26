"""Aus einer Anfrage der Website wird eine Offerte (Produkte, Stufe 1; ``services/wishes``): niemand tippt ab, niemand rät einen Preis."""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest

from app.domain import competences
from app.domain.errors import Conflict, Invalid, NotFound
from app.models import Message, MessageParty
from app.schemas.process import OrderIn
from app.services import communication as comm
from app.services import inquiry, orders, spam, templates, wishes
from tests.test_contact import FIRM, JSON, form, inquiries, world  # noqa: F401 – die Fixture
from tests.test_spam import spammy  # noqa: F401
from tests.test_verkauf import _picture, builder, chute  # noqa: F401

CRANE = {"message": "", "product": "heukran", "choice_stock": "mehrere", "choice_gut": "ballen", "choice_bau": "unsure"}


def _post(world, lang="de", **extra) -> Message:  # noqa: F811
    data = form(**extra)
    assert world.client.post(f"/api/v1/contact?lang={lang}", data=data, headers=JSON).json()["ok"]
    return inquiries(world.db, data["email"])[0]


def _shown(world, msg):  # noqa: F811
    return comm.load(world.db, [msg.id], world.staff)[0]


@pytest.fixture
def offering(world, own_company):  # noqa: F811
    world.staff.competences = [competences.RELEASE]
    world.db.flush()
    found = templates.create(world.db, world.staff, "Verkauf")
    templates.release(world.db, world.staff, found, {"billing": "offer", "steps": []}, "Erste")
    return found


def _order(world, msg, template, **more):  # noqa: F811
    d = wishes.draft(world.db, msg.id, world.staff)
    return orders.create(world.db, world.staff, OrderIn(template=template.object_id, party=d.party, title=d.title,
                                                        inquiry=msg.id, **more).model_dump())


def test_a_part_becomes_a_line_with_the_net_price_the_customer_saw(world, builder, chute):  # noqa: F811
    from app.services import sales
    _picture(world.db, builder, chute)
    msg = _post(world, message="", part=str(chute.object_id))
    sales.update(world.db, chute, {"price_from": Decimal("600")})       # später teurer: es gilt, was er sah
    d = wishes.draft(world.db, msg.id, world.staff)
    assert (d.party, d.title, d.lines) == (msg.sender_object_id, "Auslaufrinne für Fahrmischer",
                                           [("Auslaufrinne für Fahrmischer", "444.03", chute.object_id)])


def test_the_line_speaks_the_language_of_the_person(world, builder, chute):  # noqa: F811
    from app.services import sales
    _picture(world.db, builder, chute)
    msg = _post(world, lang="fr", message="", part=str(chute.object_id))
    assert wishes.draft(world.db, msg.id, world.staff).lines[0].text == "Auslaufrinne für Fahrmischer", "ohne Übersetzung deutsch"
    sales.set_translations(world.db, chute, {lang: {"name": "Goulotte", "sentence": "S"} for lang in sales.LANGS})
    d = wishes.draft(world.db, msg.id, world.staff)
    assert (d.title, d.lines[0].text) == ("Auslaufrinne für Fahrmischer", "Goulotte")


def test_a_choice_becomes_one_line_and_the_guide_price_never_a_price(world):  # noqa: F811
    d = wishes.draft(world.db, _post(world, **CRANE).id, world.staff)
    assert d.title == "Heukran" and d.lines == [("Heukran, Brückenkran, Greifer für Ballen", "", None)]
    assert "Scheune: Weiss ich nicht" in d.text


def test_every_answer_with_words_for_the_offer_exists():
    """«offers» in products.mjs nennt nur echte Antworten, und jedes Produkt beschreibt sich selbst."""
    for product in inquiry.PRODUCTS["products"].values():
        assert any(o.get("offer") for q in product["questions"] for o in q["options"])
        assert all(o.get("offer") for o in product["questions"][0]["options"]), "die erste Frage wählt das Produkt"


def test_plain_words_bring_the_person_and_nothing_invented(world):  # noqa: F811
    d = wishes.draft(world.db, _post(world).id, world.staff)
    assert d.lines == [] and d.title == "" and d.text.startswith("Hubwerk bleibt stehen.")


def test_an_ordinary_message_is_no_inquiry(world):  # noqa: F811
    msg = _post(world)
    msg.wish = None
    world.db.flush()
    assert _shown(world, msg).offer is False
    with pytest.raises(Invalid):
        wishes.draft(world.db, msg.id, world.staff)


def test_a_locked_inquiry_stays_locked(world, make_person):  # noqa: F811
    msg = _post(world)
    msg.viewers = [world.staff.object_id]
    world.db.flush()
    with pytest.raises(NotFound):
        wishes.draft(world.db, msg.id, make_person("employee"))


def test_one_inquiry_is_one_order_and_stands_there(world, offering):  # noqa: F811
    msg = _post(world, **CRANE)
    assert _shown(world, msg).offer is True
    order = _order(world, msg, offering)
    out = _shown(world, msg)
    assert out.offer is False and [r.object_id for r in out.about] == [order.object_id]
    assert out.open, "angelegt ist nicht beantwortet"
    with pytest.raises(Conflict) as exc:
        _order(world, msg, offering)
    assert exc.value.field == "inquiry" and str(order.object_id) in str(exc.value).replace("'", "")


def _mail(world, to, order=None, *, outgoing=False, **extra):  # noqa: F811
    mail = Message(sender_object_id=world.staff.object_id, channel=extra.pop("channel", "c999999991"), subject="Offerte 1",
                   body="Guten Tag", at=extra.pop("at"), created_by=world.staff.id, inbound=False, outgoing=outgoing)
    comm.write(world.db, mail, {"to": [to], "cc": [], "bcc": [], "about": [order.object_id] if order else []})
    world.db.flush()
    return mail


def test_the_offer_of_its_order_answers_the_inquiry(world, offering, make_person):  # noqa: F811
    msg = _post(world, **CRANE)
    order = _order(world, msg, offering)
    ago = msg.at - timedelta(seconds=1)
    msg.at = msg.at - timedelta(minutes=5)
    world.db.flush()
    _mail(world, msg.sender_object_id, at=ago)
    assert _shown(world, msg).open, "eine Mail zu etwas anderem beantwortet sie nicht"
    _mail(world, make_person("customer").object_id, order, at=ago)
    assert _shown(world, msg).open, "an jemand anderen"
    waiting = _mail(world, msg.sender_object_id, order, at=ago, outgoing=True)
    assert _shown(world, msg).open, "noch nicht hinaus"
    waiting.outgoing = False
    world.db.flush()
    assert not _shown(world, msg).open
    assert msg.sender_object_id not in {t.place for t in comm.open_threads(world.db)}


def test_an_order_named_in_another_mail_changes_nothing(world, offering):  # noqa: F811
    """Die Regel gilt nur für Anfragen der Website: eine Mail, die einen Auftrag betrifft, braucht weiter ihre Antwort."""
    msg = _post(world, **CRANE)
    order = _order(world, msg, offering)
    msg.wish, msg.at = None, msg.at - timedelta(minutes=5)
    world.db.flush()
    _mail(world, msg.sender_object_id, order, at=msg.at + timedelta(minutes=1))
    assert _shown(world, msg).open


def test_the_template_is_the_only_one_with_an_offer_then_the_last_one_used(world, offering):  # noqa: F811
    from app.models import Template
    others = [t.object_id for t in world.db.query(Template) if t.object_id != offering.object_id]
    msg = _post(world, **CRANE)
    if not others:
        assert wishes.draft(world.db, msg.id, world.staff).template == offering.object_id
    second = templates.create(world.db, world.staff, "Kranbau")
    templates.release(world.db, world.staff, second, {"billing": "offer", "steps": []}, "Erste")
    assert wishes.draft(world.db, msg.id, world.staff).template is None, "zwei passen: der Mensch wählt"
    _order(world, msg, second)
    assert wishes.draft(world.db, _post(world, **CRANE).id, world.staff).template == second.object_id
    assert wishes.draft(world.db, _post(world).id, world.staff).template is None, "nur Text sagt nichts über die Vorlage"


def test_a_sorted_out_inquiry_keeps_its_choice(spammy):  # noqa: F811
    data = form(**CRANE)
    assert spammy.client.post("/api/v1/contact", data=data, headers=JSON).json()["ok"]
    (held,) = [h for h in spam.open_held(spammy.db, FIRM) if h.payload["email"] == data["email"]]
    msg_id = spam.release(spammy.db, held.id)
    assert spammy.db.get(Message, msg_id).wish == {"product": "heukran", "choice": {
        "stock": "mehrere", "gut": "ballen", "bau": "unsure"}}


def test_the_link_is_one_row(world, offering):  # noqa: F811
    msg = _post(world, **CRANE)
    order = _order(world, msg, offering)
    assert world.db.query(MessageParty).filter_by(message_id=msg.id, object_id=order.object_id, role="about").count() == 1
