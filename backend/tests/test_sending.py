"""►►► **Senden – Dokumente gehen in einer Mail an der Person hinaus** (Änderungsakte U20,
Durchlauf 2, ``services/sending``). ◄◄◄ Gegen ihre Fehlerform geprüft."""

import re
import uuid

import pytest

from app.core.actor import act
from app.domain import communication as dc
from app.domain import voucher as vo
from app.domain.errors import Rejected
from app.models import Document, MailLink, Message, MessageParty
from app.schemas.communication import MessageIn, MessageVoucher
from app.schemas.voucher import VoucherUpdate
from app.services import communication, documents, mailbox, sites
from app.services import voucher as svc
from tests.runner import session
from tests.test_zahlung_ablauf import _house, _person, _ready, _scene, _staff


@pytest.fixture
def db():
    s = session()
    _house(s)
    try:
        yield s
    finally:
        s.rollback()
        s.close()


def _channel(db, staff):
    from app.models import Mailbox
    channel = dc.company(sites.find_operator(db).object_id)
    if mailbox.usable(db, channel) is None:
        db.add(Mailbox(channel=channel, address=f"info+{channel}@example.ch",
                       owner_object_id=staff.object_id, token="x"))
        db.flush()
    return channel


def _doc(db, staff, viewers=None):
    doc, _ = documents.file(db, raw=b"<p>Hallo</p>" + uuid.uuid4().hex.encode(), filename="h.html",
                            mime="text/html", art="Brief", name="Hallo", source="file", refs=[],
                            actor=staff)
    doc.viewers = viewers
    db.flush()
    return doc


def _about(db, msg):
    return {oid for (oid,) in db.query(MessageParty.object_id)
            .filter(MessageParty.message_id == msg.id, MessageParty.role == "about")}


def test_a_document_rides_in_the_mail_and_the_lock_holds(db):
    """Bug-Formen: (a) die Mail trägt das Dokument nicht als «Betrifft» und hat keinen Link;
    (b) ein vertrauliches Dokument geht an jemanden ausserhalb des Schlosses; (c) die Mail mit
    einem vertraulichen Dokument ist offen; (d) ein Rundschreiben trägt Dokumente."""
    staff = _staff(db)
    act(db, "person", staff.object_id, "ui")
    channel, who = _channel(db, staff), _person(db, "Kunde Muster")
    doc = _doc(db, staff)
    msg = communication.create(db, MessageIn(channel=channel, to=[who.object_id], subject="Hallo",
                                             body="Gerne.", documents=[doc.object_id]), staff)
    assert doc.object_id in _about(db, msg), "(a)"
    assert db.query(MailLink).filter(MailLink.message_id == msg.id).count() == 1, "(a)"
    assert "Brief ansehen" in (msg.html or ""), "(a) der eine Knopf"
    secret = _doc(db, staff, viewers=[staff.object_id])
    with pytest.raises(Rejected) as e:
        communication.create(db, MessageIn(channel=channel, to=[who.object_id], subject="Geheim",
                                           body="x", documents=[secret.object_id]), staff)
    assert e.value.field == "documents", "(b)"
    msg = communication.create(db, MessageIn(channel=channel, to=[staff.object_id], subject="Intern",
                                             body="x", documents=[secret.object_id]), staff)
    assert msg.viewers == [staff.object_id], "(c)"
    with pytest.raises(Rejected) as e:
        communication.create(db, MessageIn(channel=channel, to=[who.object_id], subject="Alle",
                                           body="x", delivery="circular",
                                           documents=[doc.object_id]), staff)
    assert e.value.field == "documents", "(d)"


def test_the_offer_goes_out_in_the_mail_written_at_the_person(db):
    """Anbieten aus der Eingabe. Bug-Formen: (a) das Papier geht in einer zweiten, automatischen
    Mail hinaus; (b) die Mail trägt das Papier nicht; (c) scheitert die Mail, bleibt das Papier
    trotzdem ausgestellt (nicht ganz oder gar nicht)."""
    staff = _staff(db)
    act(db, "person", staff.object_id, "ui")
    channel = _channel(db, staff)
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    before = db.query(Message).count()
    msg = communication.create(db, MessageIn(
        channel=channel, to=[who.object_id], subject="Offerte", body="Gerne.",
        voucher=MessageVoucher(order=order.object_id, step=step.id,
                               update=VoucherUpdate(action="ask"))), staff)
    (offer,) = svc.documents_of(db, svc.of_step(db, step.id), vo.OFFER_DOC)
    assert db.query(Message).count() == before + 1, "(a) genau eine Mail"
    paper = db.get(Document, offer.document_id)
    assert paper.object_id in _about(db, msg), "(b)"
    sp = db.begin_nested()
    with pytest.raises(Rejected):
        communication.create(db, MessageIn(
            channel=channel, to=[], subject="Mahnung", body="x",
            voucher=MessageVoucher(order=order.object_id, step=step.id,
                                   update=VoucherUpdate(action="revoke"))), staff)
    sp.rollback()
    assert svc.of_step(db, step.id).stage != vo.CANCELLED, "(c)"


def test_the_page_opens_by_the_lock_and_names_who_acts(db):
    """Die Seite eines Links (Durchlauf 3, Entscheide 5 und 9). Bug-Formen: (a) ein vertrauliches
    Dokument öffnet ohne Anmeldung; (b) die Seite bittet nicht um die Anmeldung; (c) wer im Schloss
    steht, sieht es angemeldet nicht; (d) wer herausgenommen wurde, sieht es weiter; (e) bei einer
    Mail an zwei Personen handelt jemand ohne Anmeldung; (f) angemeldet mit einer anderen Adresse
    hat jemand den Knopf einer genannten Person."""
    from app.routers import public_documents as page
    from app.services import signing
    staff = _staff(db)
    act(db, "person", staff.object_id, "ui")
    channel, hans, eva = _channel(db, staff), _person(db, "Hans Aussen"), _person(db, "Eva Aussen")
    secret = _doc(db, staff, viewers=[staff.object_id, hans.object_id])
    msg = communication.create(db, MessageIn(channel=channel, to=[hans.object_id], subject="Vertrag",
                                             body="Gerne.", documents=[secret.object_id]), staff)
    token = db.query(MailLink.token).filter(MailLink.message_id == msg.id).scalar()
    act(db, "external", None, "link")
    out = page.view(token, db=db, login=None)
    assert out["documents"] == [], "(a)"
    assert out["login"] is True, "(b)"
    out = page.view(token, db=db, login=hans)
    assert [d["object_id"] for d in out["documents"]] == [secret.object_id], "(c)"
    assert out["person"] == hans.object_id and out["login"] is False
    secret.viewers = [staff.object_id]
    db.flush()
    with pytest.raises(Rejected) as e:
        page.view(token, db=db, login=hans)
    assert e.value.status == 404, "(d)"
    act(db, "person", staff.object_id, "ui")
    contract = _doc(db, staff)
    signing.ask(db, contract, [hans.object_id])
    two = communication.create(db, MessageIn(channel=channel, to=[hans.object_id, eva.object_id],
                                             subject="Vertrag", body="Gerne.",
                                             documents=[contract.object_id]), staff)
    token = db.query(MailLink.token).filter(MailLink.message_id == two.id).scalar()
    act(db, "external", None, "link")
    (shown,) = page.view(token, db=db, login=None)["documents"]
    assert shown["actions"] == [], "(e)"
    (shown,) = page.view(token, db=db, login=eva)["documents"]
    assert shown["actions"] == [], "(f)"
    out = page.view(token, db=db, login=hans)
    assert out["documents"][0]["actions"] == ["sign", "decline"]
    from app.services import people
    assert out["person_name"] == people.name(hans)


def test_the_closing_stands_in_the_draft_and_goes_out_as_left(db):
    """Entscheid 12: der Gruss ist im Entwurf sichtbar und änderbar, die Unterschrift kommt aus
    den Stammdaten. Bug-Formen: (a) die Eingabe kennt Gruss und Unterschrift nicht; (b) ein
    geänderter Gruss geht nicht hinaus oder steht doppelt da; (c) «kein Gruss» setzt trotzdem
    einen; (d) ohne Angabe fehlt der Gruss der Gesellschaft."""
    from app.services import mail_layout as layout, outbox
    staff = _staff(db)
    act(db, "person", staff.object_id, "ui")
    channel, who = _channel(db, staff), _person(db)
    (box,) = [c for c in communication.channels(db, staff) if c.key == channel]
    default = layout.closing(outbox.firm(db, channel))
    assert box.closing == default and box.signature[0] == staff.display_name, "(a)"

    def sent(**kw):
        return communication.create(db, MessageIn(channel=channel, to=[who.object_id],
                                                  subject="Termin", body="Passt Montag?", **kw), staff)
    mine = sent(closing="Herzlich, bis bald")
    assert "Herzlich, bis bald" in mine.html and default not in mine.html, "(b)"
    assert sent(closing="").html.count(default) == 0, "(c)"
    assert default in sent().html, "(d)"


def test_the_preview_is_the_mail_and_leaves_nothing(db):
    """«Vorschau» zeigt die Mail selbst (Entscheid 12). Bug-Formen: (a) die Vorschau weicht von
    der Mail ab (zweite Vorlage); (b) sie legt etwas an – Mail, Papier, Link."""
    staff = _staff(db)
    act(db, "person", staff.object_id, "ui")
    channel = _channel(db, staff)
    order, step, row, who = _scene(db, first=True)
    _ready(db, order, step, row)
    data = MessageIn(channel=channel, to=[who.object_id], subject="Offerte", body="Gerne.",
                     closing="Herzlich",
                     voucher=MessageVoucher(order=order.object_id, step=step.id,
                                            update=VoucherUpdate(action="ask")))
    before = (db.query(Message).count(), db.query(MailLink).count(), db.query(Document).count())
    html = communication.preview(db, data, staff)
    assert (db.query(Message).count(), db.query(MailLink).count(),
            db.query(Document).count()) == before, "(b)"
    assert "Offerte ansehen" in html and "Herzlich" in html and "Gerne." in html, "(a)"
    sent = communication.create(db, data, staff)
    strip = lambda h: re.sub(r"t=[\w-]+|<[^>]*Message-ID[^>]*>", "", h)  # noqa: E731
    assert strip(sent.html) == strip(html), "(a) dieselbe Mail bis auf den Link"
