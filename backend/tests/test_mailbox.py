"""►►► **Postfach – Gmail ist der Speicher, das ERP der Verlauf** (CRM Schritt 3). ◄◄◄

Gefahren über den echten Dienst (``services/mailbox``) gegen echtes PostgreSQL – ohne
Netz: ``ingest`` bekommt, was Gmail liefern würde, und ``send`` wird dort ersetzt, wo es
Google anriefe. Jede Prüfung nennt die Regel, die sie hält.
"""

import base64
import random

import pytest
from app.domain import communication as dc
from app.domain.errors import Rejected

from tests.support import after_save
from app.models import Mailbox, Message, UserProfile
from app.services import people
from app.services import mail_parse
from app.schemas.communication import MessageIn
from app.services import communication as comm
from app.services import mail_place
from app.services import mailbox as mb
from app.services import objects
from tests.runner import session
from tests.factories import by_gmail, new_person, place_of, quiet_outbox

COMPANY = "info.test@example.com"
#: Das Postfach einer (gedachten) eigenen Gesellschaft – die Form ``c<Objektnummer>``.
CH = "c999999990"


def _person(db, role="user", email=None):
    return new_person(db, role, email=email)


def _gmail(frm, to="", cc="", subject="Hallo", body="Text", labels=("INBOX",), **head):
    gid = f"g{random.randint(1, 10**12)}"
    headers = [{"name": "From", "value": frm}, {"name": "To", "value": to},
               {"name": "Cc", "value": cc}, {"name": "Subject", "value": subject},
               {"name": "Message-ID", "value": head.pop("rfc", f"<{gid}@mail>")}]
    headers += [{"name": k.replace("_", "-"), "value": v} for k, v in head.items()]
    data = base64.urlsafe_b64encode(body.encode()).decode()
    return {"id": gid, "threadId": gid, "labelIds": list(labels), "internalDate": "1760000000000",
            "payload": {"mimeType": "text/plain", "headers": headers, "body": {"data": data}}}


@pytest.fixture()
def world(db, monkeypatch):
    monkeypatch.setattr(mb, "company_address", lambda _db, _key: COMPANY)
    monkeypatch.setattr(mb, "_company_addresses", lambda _db: {COMPANY: 999999990})
    staff = _person(db, "employee")
    box = Mailbox(channel=CH, address=COMPANY, owner_object_id=staff.object_id, token="x")
    db.add(box)
    db.flush()
    yield db, staff, box


def _one(db, gid):
    m = by_gmail(db, gid)
    return comm.load(db, [m.id])[0]


def test_an_unknown_sender_becomes_a_contact_and_the_mail_is_open(world):
    """Absender unbekannt → Person angelegt (ohne Anmeldekonto); die eigene Adresse ist
    der Kanal, keine Beteiligte; von aussen = an uns = offen."""
    db, staff, box = world
    raw = _gmail('"Lea Muster" <Lea@Kunde.CH>', to=COMPANY)
    assert mb.ingest(db, box, raw)
    lea = db.query(UserProfile).filter(UserProfile.email == "lea@kunde.ch").one()
    assert (lea.first_name, lea.last_name, lea.role) == ("Lea", "Muster", "user")
    assert lea.firebase_uid == "mail:lea@kunde.ch" and lea.object_id
    out = _one(db, raw["id"])
    assert out.sender.object_id == lea.object_id and out.to == [] and out.open


def test_a_mail_to_many_links_only_whom_we_know(world):
    """Mehr als 20 Empfänger: keine Personen daraus – der Absender und wer schon da ist, stehen an der Mail."""
    db, staff, box = world
    known = _person(db, "user", email="bekannt@kunde.example")
    many = [f"m{i}@viele.example" for i in range(mb.MANY)]

    def made() -> int:
        return db.query(UserProfile).filter(UserProfile.email.like("%@viele.example")).count()
    raw = _gmail("Rund Brief <rund@brief.example>", to=", ".join([COMPANY, known.email, *many]))
    assert mb.ingest(db, box, raw)
    out = _one(db, raw["id"])
    assert made() == 0 and [p.object_id for p in out.to] == [known.object_id]
    assert db.query(UserProfile).filter(UserProfile.email == "rund@brief.example").count() == 1
    assert mb.ingest(db, box, _gmail("rund@brief.example", to=", ".join(many)))
    assert made() == mb.MANY, "bis 20 wie immer"


def test_what_we_send_from_gmail_is_ours_and_captures_the_recipient(world):
    db, staff, box = world
    raw = _gmail(f"Inexxio <{COMPANY}>", to="Neu Kunde <neu@kunde.ch>", labels=("SENT",))
    assert mb.ingest(db, box, raw)
    out = _one(db, raw["id"])
    # Wer es in Gmail tippte, weiss das ERP nicht – es schrieb die Gesellschaft.
    assert out.sender.object_id == dc.company_of(box.channel) and out.ours and not out.open
    assert [p.name for p in out.to] == ["Neu Kunde"]


def test_a_user_with_our_address_is_never_the_sender_and_never_created(world):
    """Die Frage des Nutzers: trägt ein Benutzer dieselbe Adresse wie das Unternehmen,
    zählt sie trotzdem als «wir» – der Absender ist die Gesellschaft hinter dem Postfach."""
    db, staff, box = world
    twin = _person(db, "user", email=COMPANY)
    raw = _gmail(COMPANY, to="a@b.ch", labels=("SENT",))
    mb.ingest(db, box, raw)
    assert _one(db, raw["id"]).sender.object_id == dc.company_of(box.channel) != twin.object_id
    # Auch als persönliches Postfach nicht: die Adresse gehört der Gesellschaft.
    assert "bereits" in mb._store(db, f"u{twin.object_id}", twin, COMPANY, "t", "1")


def test_a_reply_in_gmail_answers_the_message_of_its_subject(world):
    """Wer direkt in Gmail antwortet, erledigt die Nachricht im ERP – über den Betreff."""
    db, staff, box = world
    first = _gmail("x@kunde.ch", to=COMPANY, subject="Seilwinde", rfc="<a1@kunde>")
    mb.ingest(db, box, first)
    assert _one(db, first["id"]).open
    answer = _gmail(COMPANY, to="x@kunde.ch", subject="Re: Seilwinde", labels=("SENT",),
                    rfc="<b2@inexxio>")
    mb.ingest(db, box, answer)
    assert not _one(db, first["id"]).open


def test_the_same_mail_in_two_mailboxes_is_one_message(world):
    db, staff, box = world
    raw = _gmail("y@kunde.ch", to=COMPANY, rfc="<same@kunde>")
    assert mb.ingest(db, box, raw)
    again = dict(raw, id="other")
    assert not mb.ingest(db, box, again)


def test_bulk_mail_creates_no_contact(world):
    db, _, box = world
    for raw in (_gmail("news@shop.ch", list_unsubscribe="<mailto:u@shop.ch>"),
                _gmail("noreply@bank.ch"),
                _gmail("promo@shop.ch", labels=("INBOX", "CATEGORY_PROMOTIONS"))):
        assert not mb.ingest(db, box, raw)
    assert db.query(UserProfile).filter(UserProfile.email.like("%shop.ch")).count() == 0


def test_the_quoted_history_is_cut():
    text = ("Gerne, Donnerstag passt.\n\nAm Mo., 13. Okt. 2026 um 10:00 Uhr schrieb Lea "
            "<lea@kunde.ch>:\n> Wann kommt der Techniker?\n")
    assert mail_parse.split_quote(text)[0] == "Gerne, Donnerstag passt."


def test_a_forged_state_connects_nothing(db):
    """Der ``state`` der Rückkehr von Google ist signiert (``core/signed``) – gefälscht oder
    für einen anderen Zweck ausgestellt, verbindet er nichts."""
    from app.core import signed
    state = signed.sign({"c": CH, "a": 1}, mb.STATE_PURPOSE, 600)
    forged = state[:-1] + ("0" if state[-1] != "0" else "1")
    assert "ungültig" in mb.callback(db, "code", forged)
    other = signed.sign({"c": CH, "a": 1}, "unsubscribe")
    assert "ungültig" in mb.callback(db, "code", other)


def test_an_outward_mail_goes_out_through_its_mailbox(world, monkeypatch):
    """Mit Anbindung: ohne verbundenes Postfach keine Mail nach aussen (400); mit ihm
    wird sie gesendet – und bis dahin steht sie als «muss hinaus» da."""
    db, staff, box = world
    quiet_outbox(db)
    lea = _person(db)
    sent = []
    monkeypatch.setattr(mb, "ready", lambda: True)
    monkeypatch.setattr(mb, "send", lambda _db, m, *_: sent.append(m.id) or False)
    m = comm.create(db, MessageIn(channel=CH, sender=staff.object_id, to=[lea.object_id],
                                  subject="Offerte", body="Offerte"), staff)
    assert sent == [] and comm.load(db, [m.id])[0].pending, "erst nach dem Speichern"
    after_save(db)
    assert sent == [m.id] and comm.load(db, [m.id])[0].pending
    box.is_active = False
    db.flush()
    with pytest.raises(Rejected):
        comm.create(db, MessageIn(channel=CH, sender=staff.object_id,
                                  to=[lea.object_id], subject="x", body="x"), staff)
    with pytest.raises(Rejected):          # ein persönliches nur mit seinem Besitzer
        comm.create(db, MessageIn(channel=f"u{lea.object_id}", sender=staff.object_id,
                                  to=[lea.object_id], subject="x", body="x"), staff)


def test_every_own_company_has_its_own_mailbox():
    """Ein Postfach je eigener Gesellschaft (``c<Objektnummer>``) – seine Adresse ist ihre
    Kontakt-E-Mail; einen Kanal ``info`` gibt es nicht."""
    from app.domain import communication as dc
    assert dc.channel(dc.company(100000001)).kind == "email"
    assert dc.is_mail("c100000001") and dc.company_of("c100000001") == 100000001
    assert not dc.is_mail("phone") and dc.company_of("u100000001") is None
    with pytest.raises(ValueError):
        dc.channel("info")


def test_one_answer_in_gmail_closes_every_mail_of_its_subject(world):
    """Zwei Mails desselben Kunden zum selben Betreff – eine Antwort erledigt beide; eine
    Mail mit anderem Betreff bleibt offen."""
    db, staff, box = world
    first = _gmail("z@kunde.ch", to=COMPANY, subject="Kran 3", rfc="<f1@kunde>")
    second = _gmail("z@kunde.ch", to=COMPANY, subject="AW: Kran 3", rfc="<f2@kunde>")
    other = _gmail("z@kunde.ch", to=COMPANY, subject="Offerte", rfc="<f9@kunde>")
    for raw in (first, second, other):
        mb.ingest(db, box, raw)
    mb.ingest(db, box, _gmail(COMPANY, to="z@kunde.ch", subject="Re: Kran 3",
                              labels=("SENT",), rfc="<f3@inexxio>"))
    assert not _one(db, first["id"]).open and not _one(db, second["id"]).open
    assert _one(db, other["id"]).open


def test_a_reply_goes_out_in_the_thread_of_its_subject(world):
    """Der Faden einer ausgehenden Mail ist die jüngste frühere Mail mit demselben
    Anliegen und einem der Empfänger – wie Gmail über den Betreff."""
    db, staff, box = world
    first = _gmail("t@kunde.ch", to=COMPANY, subject="Kran 3", rfc="<t1@kunde>")
    mb.ingest(db, box, first)
    lea = db.query(UserProfile).filter(UserProfile.email == "t@kunde.ch").one()
    msg = comm.create(db, MessageIn(channel=CH, to=[lea.object_id], subject="Re: Kran 3",
                                    body="Ok"), staff)
    parent = mb._parent(db, msg)
    assert parent is not None and parent.rfc_id == "<t1@kunde>"
    mime = mb._mime(db, box, msg, parent)
    assert mime["Subject"] == "Re: Kran 3" and mime["In-Reply-To"] == "<t1@kunde>"


def test_last_comma_first_is_turned_around():
    """«Beispiel, Rita» ist «Nachname, Vorname» – gedreht, ohne Komma."""
    assert people.split_name('"Beispiel, Rita"') == ("Rita", "Beispiel")
    assert people.split_name("Lea  Maria Muster") == ("Lea", "Maria Muster")
    assert people.split_name("  ") is None


def test_the_signature_folds_and_greeting_and_name_stay():
    from app.domain.communication import split_signature
    text = ("Hallo\n\n\n\nDanke für die Offerte.\n\nFreundliche Grüsse\n\nRita Beispiel"
            "\n\n\nINEXXIO GmbH\n\nStrasse 1\n\nwww.inexxio.com <http://www.inexxio.com>")
    body, sig = split_signature(text, "Rita Beispiel")
    assert body == "Hallo\n\nDanke für die Offerte.\n\nFreundliche Grüsse\n\nRita Beispiel"
    assert sig == "INEXXIO GmbH\nStrasse 1\nwww.inexxio.com <http://www.inexxio.com>"
    assert split_signature("Kurz.\n--\nCF\nTel 1") == ("Kurz.", "CF\nTel 1")
    # Nichts erkannt → der Text bleibt, wie er ist; lieber zu viel zeigen als verschlucken.
    assert split_signature("Danke.\nBeste Grüsse\nMax") == ("Danke.\nBeste Grüsse\nMax", None)


def test_the_contact_email_of_an_own_company_is_its_mailbox(monkeypatch):
    """Gesetzt allein durch Verbinden, geleert allein durch Trennen – und die normale
    Pflege schreibt sie nicht (ein zweiter Weg wäre die Adresse, die nie hinausgeht)."""
    from app.models import CompanySettings
    from app.services import sites
    db = session()
    monkeypatch.setattr(db, "commit", db.flush)
    monkeypatch.setattr(mb, "_open", lambda _t: None)
    try:
        oid = objects.next_object_id(db, "organization")
        firm = CompanySettings(company_name=f"T{oid}", legal_form="AG", is_own=True,
                               email="alt@firma.ch", country="CH", object_id=oid)
        db.add(firm)
        admin = _person(db, "admin")
        db.flush()
        key = f"c{oid}"
        assert mb._store(db, key, admin, f"neu{oid}@firma.ch", "t", "1") == ""
        assert firm.email == f"neu{oid}@firma.ch"
        sites._apply_entity_fields(firm, {"email": "x@y.ch"}, db)
        assert firm.email == f"neu{oid}@firma.ch"
        mb.disconnect(db, key, admin)
        assert firm.email == "" and mb.active(db, key) is None
    finally:
        db.rollback()
        db.close()


def test_a_sent_mail_stays_sent_when_the_follow_up_read_fails(world, monkeypatch):
    """Ist die Mail bei Gmail draussen, darf nichts danach den Versand ungeschehen machen:
    scheitert der Abruf der ``Message-ID``, bleibt sie trotzdem «gesendet» – sonst schickte
    der nächste Abgleich sie ein zweites Mal."""
    import httpx
    db, staff, box = world
    lea = _person(db)
    msg = comm.create(db, MessageIn(channel=CH, to=[lea.object_id], subject="Offerte",
                                    body="Offerte"), staff)
    msg.outgoing = True

    class Sent:
        status_code, text = 200, ""
        def json(self):
            return {"id": "g-sent", "threadId": "t-sent"}

    def down(*_a, **_k):
        raise httpx.ConnectError("weg")
    monkeypatch.setattr(mb, "_access", lambda _mb: "tok")
    monkeypatch.setattr(mb.httpx, "post", lambda *_a, **_k: Sent())
    monkeypatch.setattr(mb, "_get", down)
    assert mb.send(db, msg)
    assert (msg.outgoing, place_of(db, msg).gmail_id) == (False, "g-sent")
    assert msg.rfc_id is None, "ohne Gmails Kennung fehlt nur der Faden – gesendet bleibt sie"


def test_two_syncs_never_send_the_same_mail_twice(monkeypatch):
    """Zwei offene ERP-Tabs gleichen gleichzeitig ab. Eine Mail, die der eine gerade
    sendet (gesperrt), überspringt der andere – und jede gesendete Mail steht sofort fest,
    auch wenn eine andere im selben Lauf scheitert."""
    from datetime import datetime, timezone
    from sqlalchemy import text
    from app.core.database import engine
    from app.models import MessageParty
    a, b = session(), session()
    # Eine eigene Verbindung, am Schluss weggeworfen: ``send_due`` speichert unterwegs, und eine
    # Einstellung der Verbindung (unten) erbte sonst der nächste Test aus dem Pool.
    own = engine.connect()
    a.bind = own
    staff = _person(a, "employee")
    old = datetime(2000, 1, 1, tzinfo=timezone.utc)
    mails = [Message(sender_object_id=staff.object_id, channel=CH, subject=f"Test {i}",
                     body="x", at=old, outgoing=True) for i in range(2)]
    box = Mailbox(channel=CH, address=f"two{staff.object_id}@x.ch",
                  owner_object_id=staff.object_id, token="x")
    a.add_all([*mails, box])
    a.commit()
    ids = [m.id for m in mails]
    sent: list[int] = []
    broken = [ids[0]]                    # scheitert genau beim ersten Versuch

    def fake(_db, m, _tokens=None):
        if m.id in broken:
            broken.remove(m.id)
            raise RuntimeError("kaputt")
        sent.append(m.id)
        m.outgoing = False
        return True
    monkeypatch.setattr(mb, "send", fake)
    try:
        a.execute(text("SET lock_timeout = '2s'"))     # ohne SKIP LOCKED: Fehler statt Hängen
        b.query(Message).filter(Message.id == ids[1]).with_for_update().one()
        mb.send_due(a)                                   # ids[0] scheitert, ids[1] gesperrt
        assert sent == []
        b.rollback()
        mb.send_due(a)
        assert sent == [ids[0], ids[1]] or sent == [ids[1], ids[0]]
        mb.send_due(a)                                   # beide stehen fest: nichts doppelt
        assert sorted(sent) == sorted(ids)
        assert not any(o for (o,) in b.query(Message.outgoing).filter(Message.id.in_(ids)))
    finally:
        b.rollback()
        a.rollback()
        a.query(MessageParty).filter(MessageParty.message_id.in_(ids)).delete()
        a.query(Message).filter(Message.id.in_(ids)).delete()
        a.query(Mailbox).filter(Mailbox.id == box.id).delete()
        a.query(UserProfile).filter(UserProfile.id == staff.id).delete()
        a.commit()
        a.close()
        b.close()
        own.invalidate()
        own.close()


def test_marking_read_asks_once_not_once_per_mail(world, monkeypatch):
    """►►► **«Gelesen in Gmail» fragt EINMAL, was beantwortet ist** (Cleanup B-50). ◄◄◄
    Die Ableitung stand als Bedingung in der Auswahl (``if m.id in answered(…)``) und lief
    damit für **jede** Mail erneut über alle – quadratisch, alle 30 Sekunden je Postfach.

    Bug-Form: ``answered`` wird je Mail gefragt."""
    from datetime import datetime, timezone
    db, _staff, box = world
    raws = [_gmail("q@kunde.ch", to=COMPANY, subject=f"Frage {i}", rfc=f"<q{i}@kunde>")
            for i in range(4)]
    for raw in raws:
        mb.ingest(db, box, raw)
    db.query(Message).filter(Message.id.in_([by_gmail(db, r["id"]).id for r in raws])).update(
        {Message.at: datetime.now(timezone.utc)}, synchronize_session=False)
    db.flush()
    calls = {"n": 0}
    real = comm.answered

    def counted(*a, **k):
        calls["n"] += 1
        return real(*a, **k)
    monkeypatch.setattr(comm, "answered", counted)
    monkeypatch.setattr(mb, "_access", lambda _box: None)
    mb._mark_read(db, box)
    assert calls["n"] == 1, f"answered wurde {calls['n']}-mal gefragt, für vier Mails."


# ------------------------------------------------------------------ Abgleich robust

class _Resp:
    def __init__(self, data, status=200):
        self.status_code, self._data, self.text = status, data, ""

    def json(self):
        return self._data


def test_a_broken_mail_does_not_hold_up_the_sync(world, monkeypatch):
    """Eine Mail, die sich nicht verarbeiten lässt, steht im Log und wird übersprungen; die
    übrigen kommen an, und der Stand rückt vor. Bug-Form: eine Ausnahme in einer Mail rollte
    das ganze Postfach zurück – jeder Lauf scheiterte an derselben Mail, für immer."""
    db, _staff, box = world
    raws = [_gmail(f"k{i}@kunde.ch", to=COMPANY, subject=f"Frage {i}") for i in range(3)]
    by_id = {r["id"]: r for r in raws}
    monkeypatch.setattr(mb, "_token", lambda _mb, _t=None: "tok")
    monkeypatch.setattr(mb, "_new_ids", lambda _t, _s, *_r: (list(by_id), "h-neu"))
    monkeypatch.setattr(mb, "_get", lambda _t, path, **_k: _Resp(by_id[path.split("/")[1]]))
    real = mb.ingest

    def flaky(db_, mb_, raw, ours=None):
        if raw["id"] == raws[1]["id"]:
            raise ValueError("kaputte Mail")
        return real(db_, mb_, raw, ours)
    monkeypatch.setattr(mb, "ingest", flaky)
    assert mb._sync_one(db, box, mb._ours(db)) == 2
    assert box.history_id == "h-neu"
    got = {g for g in by_id if by_gmail(db, g) is not None}
    assert got == {raws[0]["id"], raws[2]["id"]}


def test_a_failed_fetch_keeps_the_position(world, monkeypatch):
    """Scheitert das Holen (Gmail antwortet nicht), bleibt der Stand stehen – der nächste Lauf
    holt die Mail nach, statt sie zu verlieren."""
    db, _staff, box = world
    box.history_id = "h-alt"
    monkeypatch.setattr(mb, "_token", lambda _mb, _t=None: "tok")
    monkeypatch.setattr(mb, "_new_ids", lambda _t, _s, *_r: (["g-x"], "h-neu"))
    monkeypatch.setattr(mb, "_get", lambda *_a, **_k: _Resp({}, 503))
    assert mb._sync_one(db, box, {}) == 0 and box.history_id == "h-alt"


def test_a_disconnected_mailbox_does_not_hold_up_sending(world, monkeypatch):
    """Mails an einem gestörten (oder getrennten) Postfach warten – ohne die übrigen
    aufzuhalten. Bug-Form: die ältesten 20 «fälligen» Mails eines toten Postfachs belegten
    jeden Lauf, und keine andere Mail ging je hinaus."""
    from datetime import datetime, timezone
    db, staff, box = world
    db.commit = db.flush
    box.problem = mb.EXPIRED
    other = Mailbox(channel="c999999989", address="ok@example.com",
                    owner_object_id=staff.object_id, token="x")
    db.add(other)
    old = datetime(2000, 1, 1, tzinfo=timezone.utc)
    stuck = [Message(sender_object_id=staff.object_id, channel=CH, subject=f"S{i}", body="x",
                     at=old, outgoing=True) for i in range(25)]
    fine = Message(sender_object_id=staff.object_id, channel=other.channel, subject="ok",
                   body="x", at=datetime(2001, 1, 1, tzinfo=timezone.utc), outgoing=True)
    db.add_all([*stuck, fine])
    db.flush()
    tried: list[int] = []
    monkeypatch.setattr(mb, "send", lambda _db, m, _t=None: tried.append(m.id) or True)
    mb.send_due(db)
    assert fine.id in tried and not set(tried) & {m.id for m in stuck}


def test_a_mail_gmail_keeps_rejecting_gives_up_visibly(world, monkeypatch):
    """Weist Gmail eine Mail immer wieder ab, gibt der Versand nach ``MAX_ATTEMPTS`` auf, und
    der Grund steht als interne Nachricht unter ihrem Betreff im Verlauf. Bug-Form: sie blieb
    für immer «wartet auf Versand» und wurde alle 30 Sekunden erneut versucht."""
    db, staff, box = world
    lea = _person(db)
    msg = comm.create(db, MessageIn(channel=CH, to=[lea.object_id], subject="Offerte 7",
                                    body="Offerte"), staff)
    msg.outgoing = True
    monkeypatch.setattr(mb, "_token", lambda _mb, _t=None: "tok")
    monkeypatch.setattr(mb, "_post", lambda *_a: (None, "Gmail hat sie abgewiesen (400)."))
    for i in range(mb.MAX_ATTEMPTS):
        assert msg.outgoing, f"gibt zu früh auf ({i})"
        assert not mb.send(db, msg)
    assert not msg.outgoing
    note = db.query(Message).filter(Message.channel == "intern",
                                    Message.subject == "Offerte 7").one()
    assert "abgewiesen" in note.body
    assert lea.object_id in {p.object_id for p in comm.load(db, [note.id])[0].about}


def test_a_subject_is_one_line(world):
    """Ein Umbruch im Betreff bräche den Mail-Kopf – angelegt wird er einzeilig."""
    db, staff, _box = world
    lea = _person(db)
    m = comm.create(db, MessageIn(channel="intern", to=[staff.object_id], about=[lea.object_id],
                                  subject="Frage\r\nBcc: x@y.ch", body="x"), staff)
    assert m.subject == "Frage Bcc: x@y.ch"


def test_reconnecting_the_same_mailbox_goes_on_where_it_stopped(world):
    """Änderungsakte V3 – Bug-Form: neu verbunden, begann der Abgleich «ab jetzt»; was dazwischen
    kam, fehlte für immer."""
    db, staff, box = world
    box.address, box.history_id = "postfach@beispiel.ch", "4711"
    box.is_active = False                       # getrennt
    db.flush()
    assert mb._store(db, CH, staff, box.address, "refresh", "9999") == ""
    assert mb.active(db, CH).history_id == "4711"


def test_a_stale_mailbox_catches_up_since_the_last_sync_page_by_page(monkeypatch):
    """Ist Gmails Stand zu alt, kommen ALLE Mails seit dem letzten Abgleich – Seite für Seite."""
    from datetime import datetime, timezone
    pages = {None: {"messages": [{"id": "a"}, {"id": "b"}], "nextPageToken": "p2"},
             "p2": {"messages": [{"id": "c"}]}}
    seen = []

    def gmail(_t, path, **kw):
        if path == "history":
            return _Resp({}, 404)
        if path == "profile":
            return _Resp({"historyId": "77"})
        seen.append(kw["q"])
        return _Resp(pages[kw.get("pageToken")])
    monkeypatch.setattr(mb, "_get", gmail)
    since = datetime(2026, 11, 1, tzinfo=timezone.utc)
    ids, latest = mb._new_ids("tok", "1", since)
    assert sorted(ids) == ["a", "b", "c"] and latest == "77"
    assert seen[0] == f"after:{int(since.timestamp()) - 3600}"


def _b64(text):
    return base64.urlsafe_b64encode(text.encode()).decode()


def _bounce_of(rfc, to="lea@gmai.com", frm="Mail Delivery Subsystem <mailer-daemon@googlemail.com>"):
    """Ein Rückläufer, wie Gmail ihn liefert: ``multipart/report`` mit dem Grund und den
    Kopfzeilen der Mail, die nicht ankam."""
    gid = f"g{random.randint(1, 10**12)}"
    status = (f"Reporting-MTA: dns; googlemail.com\n\nFinal-Recipient: rfc822; {to}\n"
              "Action: failed\nStatus: 5.1.1\nDiagnostic-Code: smtp; 550 5.1.1 The email account "
              "that you tried to reach does not exist.\n")
    return {"id": gid, "threadId": gid, "labelIds": ["INBOX"], "internalDate": "1760000000000",
            "payload": {"mimeType": "multipart/report", "headers": [
                {"name": "From", "value": frm}, {"name": "To", "value": COMPANY},
                {"name": "Subject", "value": "Delivery Status Notification (Failure)"},
                {"name": "Message-ID", "value": f"<{gid}@mx.google.com>"},
                {"name": "Content-Type", "value": "multipart/report; report-type=delivery-status"},
                {"name": "X-Failed-Recipients", "value": to}],
                "parts": [
                    {"mimeType": "text/plain", "body": {"data": _b64("Address not found")}},
                    {"mimeType": "message/delivery-status", "body": {"data": _b64(status)}},
                    {"mimeType": "text/rfc822-headers",
                     "body": {"data": _b64(f"From: {COMPANY}\nTo: {to}\nMessage-ID: {rfc}\n")}}]}}


def _sent(db, box, to_person, subject="Angekommen – danke für Ihre Anfrage"):
    """Eine Mail, die das ERP hinausschickte (mit unserer Kennung)."""
    from app.core import clock
    msg = Message(sender_object_id=dc.company_of(box.channel), channel=box.channel, subject=subject,
                  body="Danke.", at=clock.utcnow(), rfc_id=f"<CA{random.randint(1, 10**12)}@mail.gmail.com>", inbound=False)
    comm.write(db, msg, {"to": [to_person.object_id], "cc": [], "bcc": [], "about": []})
    mail_place.place(db, msg.id, box.channel, f"s{random.randint(1, 10**12)}")
    return msg


def test_a_bounce_marks_the_mail_that_did_not_arrive(world):
    """►►► **Ein Rückläufer steht an der Mail, die nicht ankam** – mit Adresse und Grund, dazu
    eine interne Nachricht; er selbst wird keine Nachricht und keine Person, und zweimal
    abgeholt gibt es den Vermerk einmal. Bug-Form: die Unzustellbar-Mail fiel als Massenpost
    still weg, und im ERP sah die Bestätigung aus wie angekommen. ◄◄◄"""
    db, staff, box = world
    lea = _person(db, email="lea@gmai.com")
    msg = _sent(db, box, lea)
    back = _bounce_of(msg.rfc_id)
    assert not mb.ingest(db, box, back)
    assert not mb.ingest(db, box, dict(back, id="again"))
    out = comm.load(db, [msg.id])[0]
    assert out.undelivered and "lea@gmai.com" in out.undelivered and "550" in out.undelivered
    notes = db.query(Message).filter(Message.channel == "intern", Message.subject == msg.subject).all()
    assert len(notes) == 1 and "nicht an" in notes[0].body
    assert db.query(UserProfile).filter(UserProfile.email.like("mailer-daemon%")).count() == 0


def test_a_bounced_reply_answers_nothing(world):
    """Eine Antwort, die nicht ankam, erledigt die Frage nicht – sie bleibt offen."""
    db, staff, box = world
    ask = _gmail("Lea <lea@kunde.ch>", to=COMPANY, subject="Heukran", rfc="<q1@kunde>")
    mb.ingest(db, box, ask)
    lea = db.query(UserProfile).filter(UserProfile.email == "lea@kunde.ch").one()
    reply = _sent(db, box, lea, subject="Re: Heukran")
    assert not _one(db, ask["id"]).open
    mb.ingest(db, box, _bounce_of(reply.rfc_id, to="lea@kunde.ch"))
    assert _one(db, ask["id"]).open


def test_a_bounce_of_someone_else_is_ignored(world):
    """Gilt er keiner Mail im ERP, ist es kein Rückläufer einer unserer Mails – und eine
    gewöhnliche Mail ist nie einer."""
    from app.services.mail_parse import bounce
    db, _staff, _box = world
    other = _bounce_of("<x@elsewhere.com>")
    head = {h["name"].lower(): h["value"] for h in other["payload"]["headers"]}
    assert mb._bounced(db, bounce(other["payload"], head)) is False
    plain = _gmail("lea@kunde.ch", to=COMPANY, body="Siehe Message-ID: <CA1@mail.gmail.com>")
    head = {h["name"].lower(): h["value"] for h in plain["payload"]["headers"]}
    assert bounce(plain["payload"], head) is None


# ─── Was in den Verlauf gehört, und das Schloss des wirklichen Fadens ─────────────────


def _pdf(raw):
    """Dieselbe Mail mit einem PDF daran."""
    inner = dict(raw["payload"], headers=[])
    raw["payload"] = {"mimeType": "multipart/mixed", "headers": raw["payload"]["headers"], "parts": [
        inner, {"mimeType": "application/pdf", "filename": "Rechnung.pdf", "partId": "1", "body": {"size": 9}}]}
    return raw


def test_what_someone_wrote_us_is_never_dropped(world):
    """Bug-Form: «Benachrichtigungen» und ``List-Unsubscribe`` warfen auch Mails bekannter Kunden weg – still."""
    db, _, box = world
    _person(db, email="kunde@bekannt.example")
    news = {"list_unsubscribe": "<mailto:u@x.example>"}
    for raw in (_gmail("kunde@bekannt.example", labels=("INBOX", "CATEGORY_UPDATES")),
                _gmail("kunde@bekannt.example", **news),
                _gmail("neu@fremd.example", labels=("INBOX", "CATEGORY_UPDATES")),
                _pdf(_gmail("noreply@lieferant.example", labels=("INBOX", "CATEGORY_UPDATES"), **news))):
        assert mb.ingest(db, box, raw), raw["payload"]["headers"]


def test_an_answer_to_our_mail_always_comes_in(world):
    db, staff, box = world
    db.add(Message(sender_object_id=staff.object_id, channel=CH, subject="Bestellung", rfc_id="<unsere@mail>"))
    db.flush()
    raw = _gmail("noreply@shop.example", In_Reply_To="<unsere@mail>", list_unsubscribe="<mailto:u@shop.example>")
    assert mb.ingest(db, box, raw)
    strange = _gmail("noreply@shop.example", In_Reply_To="<andere@mail>")
    db.query(UserProfile).filter(UserProfile.email == "noreply@shop.example").one().email = "x@weg.example"
    db.flush()
    assert not mb.ingest(db, box, strange)


@pytest.mark.parametrize("head", [{"auto_submitted": "auto-replied"}, {"X_Autoreply": "yes"},
                                  {"precedence": "auto_reply"}])
def test_an_absence_note_is_no_message(world, head):
    """Eine Abwesenheitsnotiz ist keine Aufgabe – auch nicht von jemandem, den wir kennen."""
    db, _, box = world
    _person(db, email="weg@bekannt.example")
    assert not mb.ingest(db, box, _gmail("weg@bekannt.example", **head))


def _locked(db, staff, box, frm="k1@kunde.example", rfc="<erste@k1>"):
    raw = _gmail(frm, to=COMPANY, subject="Offerte", rfc=rfc)
    assert mb.ingest(db, box, raw)
    msg = db.query(Message).filter(Message.rfc_id == rfc).one()
    msg.viewers = [staff.object_id]
    db.flush()
    return msg


def _in(db, box, raw):
    assert mb.ingest(db, box, raw)
    return by_gmail(db, raw["id"])


def test_a_lock_does_not_spread_to_a_stranger_with_the_same_subject(world):
    """Bug-Form: eine abgeschlossene «Offerte» schloss jede weitere «Offerte» ab – auch fremder Kunden."""
    db, staff, box = world
    first = _locked(db, staff, box)
    us = _in(db, box, _gmail(COMPANY, to="k1@kunde.example", subject="Re: Offerte", labels=("SENT",),
                             In_Reply_To="<erste@k1>"))
    assert us.viewers == first.viewers
    other = _in(db, box, _gmail("k2@fremd.example", to=COMPANY, subject="Offerte"))
    assert other.viewers is None
    answer = _in(db, box, _gmail(COMPANY, to="k2@fremd.example", subject="Re: Offerte", labels=("SENT",)))
    assert answer.viewers is None
    again = _in(db, box, _gmail("k1@kunde.example", to=COMPANY, subject="Offerte"))
    assert again.viewers is None, "eine neue Anfrage, keine Antwort"


def test_a_thread_keeps_its_lock_and_loses_it_when_opened(world):
    """Der wirkliche Faden trägt das Schloss weiter; wieder für alle geöffnet, bleibt auch die Antwort offen."""
    db, staff, box = world
    first = _locked(db, staff, box)
    refs = _in(db, box, _gmail("k1@kunde.example", to=COMPANY, subject="Anderer Betreff",
                               References="<erste@k1>"))
    assert refs.viewers == first.viewers
    thread = dict(_gmail("k1@kunde.example", to=COMPANY, subject="Noch einer"), threadId=place_of(db, first).thread_id)
    assert _in(db, box, thread).viewers == first.viewers
    bare = _in(db, box, _gmail("k1@kunde.example", to=COMPANY, subject="AW: Offerte"))
    assert bare.viewers == first.viewers, "ohne Kennung entscheidet «AW:» mit derselben Person"
    first.viewers = None
    db.flush()
    opened = _in(db, box, _gmail("k1@kunde.example", to=COMPANY, subject="Re: Offerte", In_Reply_To="<erste@k1>"))
    assert opened.viewers is None


def test_an_answer_in_the_erp_follows_the_message_it_answers(world):
    db, staff, box = world
    quiet_outbox(db)
    first = _locked(db, staff, box)
    k1 = first.sender_object_id
    said = comm.create(db, MessageIn(channel=CH, to=[k1], subject="Ganz anders", body="Ja", answers=first.id), staff)
    assert said.viewers == first.viewers
    stranger = _person(db, "employee")
    with pytest.raises(Rejected) as no:
        comm.create(db, MessageIn(channel=CH, to=[k1], subject="Re: Offerte", body="x", answers=first.id), stranger)
    assert no.value.field == "answers"
    # Ohne Angabe worauf: derselbe Betreff an dieselbe Kundin bleibt zu – lieber einmal zu viel als offen.
    same = comm.create(db, MessageIn(channel=CH, to=[k1], subject="Offerte", body="Nochmals"), staff)
    assert same.viewers == first.viewers
    # Dieselbe Mitarbeiterin, derselbe Betreff, ein anderer Kunde: ein anderes Gespräch.
    other = comm.create(db, MessageIn(channel=CH, to=[_person(db).object_id], subject="Offerte", body="Neu"), staff)
    assert other.viewers is None


def test_what_a_message_says_never_stands_in_the_log(world):
    from sqlalchemy import text
    db, _, box = world
    msg = _in(db, box, _gmail("geheim@kunde.example", to=COMPANY, subject="Betreff-Xq7", body="Inhalt-Xq7"))
    rows = [str(p) for (p,) in db.execute(text(
        "SELECT changes FROM log WHERE table_name = 'messages' AND row_key = :i"), {"i": str(msg.id)})]
    assert rows and "[geheim]" in rows[0] and not any("xq7" in r.lower() for r in rows)


class _Gone:
    status_code, text = 200, ""

    def json(self):
        return {"id": "g-weg", "threadId": "t-weg"}


def test_a_mail_that_went_out_is_never_sent_again(world, monkeypatch):
    """Scheitert nach Gmails Antwort das Speichern, wartet die Mail noch – hinaus geht sie nicht ein zweites Mal."""
    from app.services import log
    db, staff, box = world
    msg = comm.create(db, MessageIn(channel=CH, to=[_person(db).object_id], subject="Offerte", body="Offerte"), staff)
    calls = []
    monkeypatch.setattr(mb, "_access", lambda _mb: "tok")
    monkeypatch.setattr(mb.httpx, "post", lambda *a, **_k: calls.append(a) or _Gone())
    log.event(db, mb.SENT, None, {"channel": CH, "gmail_id": "g-weg", "message": msg.id})
    assert not mb.send(db, msg)
    assert calls == [] and (msg.outgoing, place_of(db, msg).gmail_id) == (False, "g-weg")


def test_a_known_message_id_does_not_undo_the_sending(world, monkeypatch):
    """Bug-Form: die Kennung stand schon an einer anderen Nachricht (zweites Postfach) – der Fehler machte den Versand
    ungeschehen, und der nächste Lauf sandte noch einmal."""
    db, staff, box = world
    monkeypatch.setattr(mb, "_note_sent", lambda *_a, **_k: None)
    monkeypatch.setattr(mb, "_access", lambda _mb: "tok")
    monkeypatch.setattr(mb.httpx, "post", lambda *_a, **_k: _Gone())
    monkeypatch.setattr(mb, "_gmail_message_id", lambda *_a: "<schon@da>")
    _in(db, box, _gmail("k@kunde.example", to=COMPANY, rfc="<schon@da>"))
    msg = comm.create(db, MessageIn(channel=CH, to=[_person(db).object_id], subject="Offerte", body="Offerte"), staff)
    assert mb.send(db, msg)
    db.refresh(msg)
    assert (msg.outgoing, place_of(db, msg).gmail_id, msg.rfc_id) == (False, "g-weg", None)


def test_an_expired_mailbox_is_a_task_of_the_admin(world):
    from app.services import tasks
    db, staff, box = world

    def mine(who):
        return [t for t in tasks.collect(db) if t.key == f"mailbox:{CH[1:]}" and tasks.may(who, t)]
    boss = _person(db, "admin")
    assert mine(boss) == []
    box.problem = mb.EXPIRED
    db.flush()
    assert len(mine(boss)) == 1 and mine(staff) == []
