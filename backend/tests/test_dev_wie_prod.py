"""►► **Dev trägt den Inhalt der Produktion** (``scripts/copy-prod-to-dev.sh``) – zwei Regeln: Dev behält seine Anmeldungen
und Postfächer, und von Dev geht keine Mail an echte Kunden. ◄◄"""

import re
from pathlib import Path

import pytest

from app.models import Mailbox, Message, MessageCopy, UserProfile, WebAuthnCredential
from app.schemas.communication import MessageIn
from app.services import communication as comm
from app.services import mailbox as mb

from .runner import session

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


@pytest.fixture
def db():
    s = session()
    yield s
    s.rollback()
    s.close()


def _run(db, name):
    # Ohne Platzhalter: «:» und «%» im Skript sind SQL.
    db.flush()
    db.connection().connection.cursor().execute((SCRIPTS / name).read_text())
    db.expire_all()


def _dev(db, make_person, own_company, uid="uid-dev"):
    """Dev, bevor kopiert wird: ein Admin mit Anmeldung, Passkey und Postfächern."""
    who = make_person(role="admin", first_name="Adapa", last_name="Zikkurat", email="dev-adapa@example.com", company=own_company.object_id)
    who.firebase_uid = uid
    db.flush()
    db.add(WebAuthnCredential(user_id=who.id, credential_id="cred-dev", public_key=b"k", rp_id="dev"))
    db.query(Mailbox).delete()
    for channel in (f"c{own_company.object_id}", f"u{who.object_id}"):
        db.add(Mailbox(channel=channel, address=f"{channel}@example.com", owner_object_id=who.object_id, token="t-dev"))
    own_company.email = "dev-haus@example.com"
    db.flush()
    return who


def test_dev_keeps_its_logins_and_mailboxes(db, make_person, own_company):
    """Bug-Form: die Anmeldung und das Postfach der Produktion blieben stehen – auf Dev käme niemand hinein, und Dev schriebe
    aus einem fremden Postfach."""
    who = _dev(db, make_person, own_company)
    _run(db, "dev-keep.sql")
    # Jetzt steht «die Produktion» da: dieselben Leute mit ihren echten Anmeldungen …
    who.email, who.firebase_uid = "echt@example.com", "uid-prod"
    own_company.email = "haus@example.com"
    other = make_person(first_name="Andere", last_name="Person", email="besetzt@example.com")
    db.flush()
    other.email, other.firebase_uid = "dev-adapa@example.com", "uid-prod-2"     # … und die Dev-Adresse gehört jemand anderem
    waiting = Message(sender_object_id=who.object_id, channel="intern", subject="x", body="y", outgoing=True)
    db.add(waiting)
    db.query(Mailbox).delete()
    db.add(Mailbox(channel=f"c{own_company.object_id}", address="haus@example.com", owner_object_id=who.object_id, token="t-prod"))
    db.flush()
    db.add(MessageCopy(message_id=waiting.id, channel=f"c{own_company.object_id}", gmail_id="g-prod"))
    _run(db, "dev-adapt.sql")

    assert (who.email, who.firebase_uid) == ("dev-adapa@example.com", "uid-dev")
    assert (other.email, other.firebase_uid) == (None, f"mail:{other.object_id}")
    assert own_company.email == "dev-haus@example.com"
    assert {(m.channel, m.token) for m in db.query(Mailbox)} == {
        (f"c{own_company.object_id}", "t-dev"), (f"u{who.object_id}", "t-dev")}
    assert [c.credential_id for c in db.query(WebAuthnCredential)] == ["cred-dev"]
    assert not waiting.outgoing                     # die Produktion sendet sie, nicht Dev
    assert db.query(MessageCopy).filter_by(gmail_id="g-prod").one().channel == f"prod:c{own_company.object_id}"
    assert not db.query(UserProfile).filter(UserProfile.firebase_uid.like("uid-prod%")).count()


def test_without_an_admin_who_can_sign_in_nothing_is_replaced(db, make_person, own_company):
    # Andere Tests lassen Admins mit Anmeldung zurück – hier zählt nur dieser eine.
    db.query(UserProfile).filter(UserProfile.role == "admin").update({"role": "user"})
    _dev(db, make_person, own_company, uid="mail:dev-adapa@example.com")
    _run(db, "dev-keep.sql")
    with pytest.raises(Exception, match="niemand käme danach hinein"):
        _run(db, "dev-adapt.sql")


def test_the_copy_only_reads_the_production():
    """Die Produktion wird nur gelesen: jede Verbindung dorthin ist nur lesend, geleert und eingespielt wird nur in Dev."""
    script = (SCRIPTS / "copy-prod-to-dev.sh").read_text()
    assert "default_transaction_read_only=on" in re.search(r"^from\(\).*$", script, re.M)[0]
    assert "inexxio_dev" in (SCRIPTS / "reset-dev-db.sql").read_text()
    assert 'to psql -X -q -v ON_ERROR_STOP=1 --single-transaction' in script


@pytest.mark.parametrize("env, login, goes", [("development", False, False), ("development", True, True),
                                              ("production", False, True)])
def test_a_test_environment_never_writes_to_a_real_customer(db, make_person, own_company, monkeypatch, env, login, goes):
    """Bug-Form: nach der Kopie stehen echte Kunden in Dev, und jede Testofferte ginge an sie hinaus."""
    staff = _dev(db, make_person, own_company)
    lea = make_person(first_name="Lea", last_name="Kundin", email="lea-kundin@example.com")
    lea.firebase_uid = "uid-lea" if login else "mail:lea-kundin@example.com"
    channel = f"c{own_company.object_id}"
    db.flush()
    msg = comm.create(db, MessageIn(channel=channel, to=[lea.object_id], subject="Offerte 7", body="Offerte"), staff)
    msg.outgoing = True
    posted = []
    monkeypatch.setattr(mb.get_settings(), "app_env", env)
    monkeypatch.setattr(mb, "_token", lambda _mb, _t=None: "tok")
    monkeypatch.setattr(mb, "_note_sent", lambda *_a: None)
    monkeypatch.setattr(mb, "_gmail_message_id", lambda *_a: None)
    monkeypatch.setattr(mb, "_post", lambda *a: posted.append(a) or ({"id": "g-1", "threadId": "t-1"}, ""))
    assert mb.send(db, msg) is goes
    assert bool(posted) is goes
    assert not msg.outgoing
    assert (msg.id in comm.failed(db, [msg.id])) is not goes
    notes = db.query(Message).filter(Message.channel == "intern", Message.subject == "Offerte 7").all()
    assert [("Lea Kundin" in n.body) for n in notes] == ([] if goes else [True])
