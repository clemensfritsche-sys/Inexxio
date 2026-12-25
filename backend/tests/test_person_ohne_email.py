"""►►► **Eine Person ohne E-Mail** – angelegt vom Büro, erreichbar über Telefon oder Anschrift, nie über eine Mail. ◄◄◄

Bug-Formen: eine leere Adresse als leerer Text (die zweite Person stiesse an die Eindeutigkeit) · eine Mail an «None» ·
eine gezogene Papiernummer für eine Mail, die nie entsteht · neun von zehn Rundschreiben · ein Papier, das auf einen Link
verweist, den niemand bekommt · eine Seite, die an der leeren Adresse scheitert · eine Adresse, die an der doppelten Person
festsitzt.
"""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.core import clock
from app.core.actor import act
from app.core.auth import _resolve_user, get_current_user
from app.core.database import get_db
from app.domain import template as tpl
from app.domain.errors import Forbidden, Invalid
from app.main import app
from app.models import Document, Message, NewsletterConsent, UserProfile
from app.schemas.communication import MessageIn
from app.schemas.money import ReminderIn, ServiceIn
from app.services import a4, communication, documents, invoices, mailbox, newsletter, offers, outbox, payments, people, reminders
from app.services import sending, unsent
from app.services import money as beleg
from tests.factories import new_firm, new_person, party, quiet_outbox
from tests.test_e13_schluss import db, staff  # noqa: F401
from tests.test_geld import _channel, line, make_order
from tests.test_offerte_schluss import _accept

HOME = {"account": "private", "street1": "Weg 1", "zip": "9500", "city": "Wil", "country": "CH"}


@pytest.fixture
def client(db, staff):  # noqa: F811
    """Die echten Routen auf der Testsitzung; ``client.who`` ist, wer handelt. Eine Abweisung rollt zurück wie im Betrieb."""
    def session():
        with db.begin_nested():
            yield db

    def who():
        act(db, "person", c.who.object_id, "ui")
        return db.get(UserProfile, c.who.id)
    c = TestClient(app)
    c.who = staff
    app.dependency_overrides.update({get_db: session, get_current_user: who})
    yield c
    app.dependency_overrides.pop(get_db)
    app.dependency_overrides.pop(get_current_user)


def _tag() -> str:
    return "x" + uuid.uuid4().hex[:8]


def _phone() -> str:
    return f"+41 79 {uuid.uuid4().int % 10**7:07d}"


def _new(client, **kw):
    return client.post("/api/v1/erp/records", json={"first_name": "Max", "last_name": _tag(), **kw})


def _mute(db, name="Muster", **kw):  # noqa: F811
    """Eine Partei mit Anschrift und ohne E-Mail."""
    who = party(db, name, **kw)
    who.email, who.firebase_uid = None, people.contact_uid(None, who.object_id)
    db.flush()
    return who


# ─── Anlegen ─────────────────────────────────────────────────────────────────

def test_ohne_email_braucht_es_telefon_oder_anschrift(client, db):  # noqa: F811
    for kw in ({"phone": _phone()}, {"addresses": [HOME]}, {"email": "  ", "phone": _phone()}):
        r = _new(client, **kw)
        assert r.status_code == 201, r.text
        made = people.get(db, r.json()["object_id"])
        assert r.json()["email"] is None and made.email is None
        assert made.firebase_uid == f"mail:{made.object_id}" and not people.has_login(made)
    for kw in ({}, {"phone": " "}, {"phone": "intern 12"}):
        r = _new(client, **kw)
        assert (r.status_code, r.json()["field"]) == (400, "phone") and "Telefon oder eine Anschrift" in r.json()["detail"]
    assert _new(client, email="keine-adresse", phone=_phone()).json()["field"] == "email"


def test_personal_hat_immer_eine_email(client, db, staff, own_company):  # noqa: F811
    own = own_company.object_id
    r = _new(client, role="employee", phone=_phone(), company_object_id=own)
    assert (r.status_code, r.json()["field"], r.json()["detail"]) == (400, "email", people.STAFF_EMAIL)
    nr = _new(client, phone=_phone()).json()["object_id"]
    r = client.patch(f"/api/v1/erp/records/{nr}", json={"role": "employee", "company_object_id": own})
    assert (r.status_code, r.json()["field"]) == (400, "email")
    client.post(f"/api/v1/erp/records/{nr}/email", json={"email": f"{_tag()}@x.ch"})
    assert client.patch(f"/api/v1/erp/records/{nr}", json={"role": "employee", "company_object_id": own}).status_code == 200
    r = client.post(f"/api/v1/erp/records/{nr}/email", json={"email": ""})
    assert (r.status_code, r.json()["detail"]) == (400, people.STAFF_EMAIL)


def test_die_rueckfrage_wo_die_email_nicht_schuetzt(client, db):  # noqa: F811
    last, phone = _tag(), _phone()
    first = _new(client, last_name=last, phone=phone, addresses=[HOME]).json()["object_id"]
    same_name = {"last_name": last.upper(), "phone": _phone()}
    same_phone = {"phone": phone.replace("+41 ", "0").replace(" ", "")}
    for kw in (same_name, same_phone, {**same_name, "email": f"{_tag()}@x.ch"}):
        r = _new(client, **kw)
        assert (r.status_code, r.json()["code"], r.json()["field"]) == (409, "ask", "sure"), kw
        said = r.json()["detail"]
        assert said.startswith("Vielleicht gibt es sie schon: ") and said.endswith(". Trotzdem neu anlegen?")
        assert f"{first}, Max {last}, Wil" in said
        assert _new(client, **kw, sure=True).status_code == 201
    # «+41 (0)79 …» ist dieselbe Nummer – auch zweimal genau so getippt.
    end = _phone()[4:]
    assert _new(client, phone=f"+41 (0){end}").status_code == 201
    assert [_new(client, phone=p).status_code for p in (f"+41 (0){end}", f"0{end}", f"+41 {end}")] == [409] * 3
    # Beide mit E-Mail: die Adresse ist der Schlüssel, niemand fragt.
    twin = _tag()
    assert [_new(client, last_name=twin, email=f"{_tag()}@x.ch").status_code for _ in range(2)] == [201, 201]
    taken = f"{_tag()}@x.ch"
    assert [_new(client, email=taken).json().get("field") for _ in range(2)] == [None, "email"]


def test_eine_leere_adresse_legt_sonst_niemanden_an(db, staff):  # noqa: F811
    for empty in ("", "  ", None):
        with pytest.raises(Invalid):
            people.ensure(db, empty, "Max Muster")
    assert db.query(UserProfile).filter(UserProfile.firebase_uid == "mail:").count() == 0


# ─── Die E-Mail eintragen, ändern, leeren ────────────────────────────────────

def test_die_erste_traegt_das_buero_ein_eine_vorhandene_aendert_der_admin(client, db, staff):  # noqa: F811
    nr = _new(client, phone=_phone()).json()["object_id"]
    url, client.who = f"/api/v1/erp/records/{nr}", new_person(db, "employee")
    assert client.get(url).json()["may_email"] is True
    mail = f"{_tag()}@x.ch"
    assert client.post(f"{url}/email", json={"email": mail.upper()}).status_code == 204
    assert client.get(url).json()["may_email"] is False
    for wish in (f"{_tag()}@x.ch", ""):
        assert client.post(f"{url}/email", json={"email": wish}).status_code == 403
    assert people.get(db, nr).firebase_uid == f"mail:{mail}"
    assert db.query(NewsletterConsent).filter(NewsletterConsent.person_object_id == nr).count() == 0
    client.who = staff
    assert client.get(url).json()["may_email"] is True
    assert client.post(f"{url}/email", json={"email": f"{_tag()}@x.ch"}).status_code == 204


def test_die_adresse_wandert_von_der_doppelten_zur_richtigen_person(client, db, staff):  # noqa: F811
    """Der Kunde schrieb selbst und wurde eine zweite Person: Admin leert dort, trägt hier ein, die Anmeldung landet hier."""
    mail = f"{_tag()}@x.ch"
    right = _new(client, phone=_phone()).json()["object_id"]
    double = people.ensure(db, mail, "Max").object_id
    newsletter.set_state(db, double, True, "invitation")
    r = client.post(f"/api/v1/erp/records/{right}/email", json={"email": mail})
    assert r.status_code == 400 and str(double) in r.json()["detail"] and "leert der Admin" in r.json()["detail"]
    assert client.post(f"/api/v1/erp/records/{double}/email", json={"email": ""}).status_code == 204
    assert people.get(db, double).email is None and newsletter.subscribed(db, [double]) == set()
    with pytest.raises(ValueError):       # die alte Bitte um den Newsletter gilt nicht mehr
        newsletter.confirm(db, newsletter.Link(person=double, source="invitation"))
    assert client.post(f"/api/v1/erp/records/{right}/email", json={"email": mail}).status_code == 204
    who = _resolve_user(db, f"uid-{_tag()}", mail, {"email_verified": True})
    assert who.object_id == right and people.has_login(who)
    assert client.post(f"/api/v1/erp/records/{right}/email", json={"email": ""}).status_code == 409    # nie mit Anmeldekonto


def test_der_weg_zum_umhaengen_steht_nur_da_wo_er_geht(db):  # noqa: F811
    """Eine Adresse bei Personal oder mit Anmeldekonto lässt sich dort nicht leeren – dann sagt der Satz es auch nicht."""
    mute, mail = _mute(db), f"{_tag()}@x.ch"
    other = people.ensure(db, mail, "Max")
    assert "leert der Admin" in people.contact_email_problem(db, mute, mail)
    for role, uid in (("employee", other.firebase_uid), ("user", f"uid-{_tag()}")):
        other.role, other.firebase_uid = role, uid
        db.flush()
        assert "leert der Admin" not in people.contact_email_problem(db, mute, mail)


# ─── Das Tor vor jeder Mail ──────────────────────────────────────────────────

@pytest.mark.parametrize("role", ["to", "cc", "bcc"])
def test_keine_mail_ohne_adresse(client, db, staff, role):  # noqa: F811
    """Kein Datensatz und keine Papiernummer – die Folge der Nummern läuft auch nach dem Zurückrollen weiter."""
    mute = _mute(db)
    order = make_order(db, staff, customer=mute)
    beleg.add_line(db, order.object_id, line())
    to = {"to": [new_person(db).object_id], role: [mute.object_id]}
    data = {"channel": _channel(db, staff), "subject": "Rechnung", "body": "Anbei.", **to,
            "invoice": {"order": order.object_id}}
    count, last = db.query(Message).count(), _last_number(db)
    for path in ("", "/preview"):
        r = client.post(f"/api/v1/erp/messages{path}", json=data)
        assert (r.status_code, r.json()["field"]) == (400, role) and mute.display_name in r.json()["detail"], r.text
    assert (db.query(Message).count(), _last_number(db)) == (count, last)


def _last_number(db):  # noqa: F811
    from sqlalchemy import text
    from app.services.objects import OBJECT_ID_SEQUENCE
    return db.execute(text(f"SELECT last_value FROM {OBJECT_ID_SEQUENCE}")).scalar()


def test_ein_rundschreiben_geht_an_alle_oder_niemanden(db, staff):  # noqa: F811
    ids = [new_person(db).object_id for _ in range(9)]
    mute, before = _mute(db), db.query(Message).count()
    data = MessageIn(channel=_channel(db, staff), to=[*ids, mute.object_id], subject="Ferien", body="Zu.", delivery="circular")
    with pytest.raises(Invalid) as e:
        communication.create(db, data, staff)
    assert e.value.field == "to" and db.query(Message).count() == before
    communication.create(db, data.model_copy(update={"to": ids}), staff)
    assert db.query(Message).count() == before + 9


def test_auch_eine_mail_des_hauses_braucht_eine_adresse(db, staff):  # noqa: F811
    mute, channel = _mute(db), _channel(db, staff)
    with pytest.raises(Invalid):
        outbox.deliver(db, channel=channel, to=[mute.object_id], subject="x", lead="x")
    with pytest.raises(Invalid):
        newsletter.invite(db, mute.object_id, "invitation")


def test_die_adresse_wird_geleert_waehrend_die_mail_wartet(db, staff, monkeypatch):  # noqa: F811
    """Sie geht an niemanden: dreimal versucht, dann sagt eine interne Nachricht den Grund; «Neu senden» nennt ihn auch."""
    quiet_outbox(db)
    who, posted = new_person(db, uid=f"mail:{_tag()}"), []
    monkeypatch.setattr(mailbox, "send_after", lambda _db: None)
    monkeypatch.setattr(mailbox, "_token", lambda mb, tokens=None: "t")
    monkeypatch.setattr(mailbox, "_post", lambda *a: posted.append(a) or (None, "x"))
    msg = communication.create(db, MessageIn(channel=_channel(db, staff), to=[who.object_id], subject="Später", body="x"), staff)
    people.change_contact_email(db, who, "")
    assert [mailbox.send(db, msg) for _ in range(mailbox.MAX_ATTEMPTS)] == [False] * mailbox.MAX_ATTEMPTS
    assert posted == [] and msg.outgoing is False
    note = db.query(Message).order_by(Message.id.desc()).first()
    assert note.channel == "intern" and "hat keine E-Mail" in note.body
    with pytest.raises(Invalid):
        communication.resend(db, msg.id, staff)


# ─── Der Weg ohne Mail ───────────────────────────────────────────────────────

def _html(db, doc: Document) -> str:  # noqa: F811
    return documents.raw_of(db, doc).decode()


def test_offerte_bis_zahlung_ohne_mail(client, db, staff):  # noqa: F811
    mute = _mute(db, "Keller")
    order = make_order(db, staff, content=tpl.clean({"billing": "offer"}), customer=mute)
    beleg.add_line(db, order.object_id, line())
    view = client.get(f"/api/v1/erp/orders/{order.object_id}/money").json()
    assert view["mail"] is None and view["receipt_mail"] is None
    _, offer = offers.release(db, staff, order.object_id, None)
    page = client.get(f"/api/v1/erp/documents/{offer.object_id}").json()
    assert page["unsent_to"]["object_id"] == mute.object_id and page["unsent_by_mail"] is False
    mute.email = f"{_tag()}@x.ch"           # Gegenprobe: mit E-Mail geht es per Mail
    db.flush()
    assert client.get(f"/api/v1/erp/documents/{offer.object_id}").json()["unsent_by_mail"] is True
    assert client.get(f"/api/v1/erp/orders/{order.object_id}/money").json()["mail"] is not None
    mute.email = None
    db.flush()
    unsent.hand_over(db, staff, offer)
    assert unsent.of(db, offer) is None
    _accept(db, staff, order)
    event, bill = invoices.release(db, staff, order.object_id, ServiceIn())
    voucher = beleg.voucher_of(db, order)
    with pytest.MonkeyPatch.context() as mp:
        later = clock.today() + timedelta(days=60)
        mp.setattr(clock, "today", lambda: later)
        _, reminder = reminders.release(db, staff, order.object_id, ReminderIn(invoice=str(bill.object_id)))
        assert "Mahnung" in reminder.art or "erinnerung" in reminder.art.lower()
        paid = payments.record(db, staff, voucher, day=later, amount=payments._gross_of(db, event), method="bank")
        assert "keine E-Mail" in payments.confirm_problem(db, paid)


@pytest.mark.parametrize("lang,by_link", [("de", "Link"), ("fr", "lien"), ("en", "link"), ("it", "link")])
def test_das_papier_verweist_auf_keinen_link(db, staff, lang, by_link):  # noqa: F811
    for who, named in ((_mute(db, "Stumm"), False), (party(db, "Keller"), True)):
        order = make_order(db, staff, content=tpl.clean({"billing": "offer"}), customer=who)
        beleg.set_language(db, order.object_id, lang)
        beleg.add_line(db, order.object_id, line())
        _, doc = offers.release(db, staff, order.object_id, None)
        text = _html(db, doc)
        assert a4.language_of(text) == lang
        said = text[text.index("</style>"):] if "</style>" in text else text
        assert (f" {by_link} " in said) is named, (lang, named)


# ─── Jede Seite, jede Liste ──────────────────────────────────────────────────

def test_ohne_namen_und_ohne_email_zeigt_jede_seite_die_nummer(client, db, staff):  # noqa: F811
    firm = new_firm(db)
    nobody = _mute(db, "Niemand")
    nobody.first_name = nobody.last_name = None
    nobody.company_object_id = firm.object_id
    db.flush()
    nr = nobody.object_id
    assert nobody.display_name == str(nr) and people.billing_name(nobody, firm=False) == [str(nr)]
    order = make_order(db, staff, content=tpl.clean({"billing": "offer"}), customer=nobody)
    beleg.add_line(db, order.object_id, line())
    _, doc = offers.release(db, staff, order.object_id, None)
    communication.create(db, MessageIn(channel="phone", to=[nr], subject="Anruf", body="Ruft zurück."), staff)
    o, d = order.object_id, doc.object_id
    for path in ("/erp/records", f"/erp/records/{nr}", f"/erp/records/{nr}/orders", f"/erp/people?search={nr}", f"/erp/history/{nr}",
                 f"/erp/history/{o}", f"/erp/documents/of/{nr}", f"/erp/documents/{d}", f"/erp/orders/{o}", "/erp/orders",
                 f"/erp/orders/{o}/money", f"/erp/orders/{o}/steps", f"/erp/orders/{o}/finish", f"/erp/deadlines/{nr}",
                 f"/admin/companies/{firm.object_id}", "/admin/companies", "/erp/tasks", f"/erp/newsletter/{nr}",
                 f"/erp/records/{nr}/passkeys", f"/erp/records/{nr}/mcp"):
        r = client.get(f"/api/v1{path}")
        assert r.status_code == 200, (path, r.text[:300])
    found = client.get(f"/api/v1/erp/people?search={nr}").json()
    assert found == [{"object_id": nr, "name": str(nr)}]


def test_das_tor_nennt_feld_und_person(db, staff):  # noqa: F811
    """Zwei Formen einer Regel (``address_problem`` ↔ ``assert_address``); «Betrifft» bekommt nichts und darf jeder sein."""
    mute, reachable = _mute(db), new_person(db)
    ok = {"to": [reachable.object_id], "cc": [], "bcc": [], "about": [mute.object_id]}
    assert sending.address_problem(db, ok) is None
    assert sending.address_problem(db, {**ok, "cc": [mute.object_id]})[0] == "cc"
    with pytest.raises(Invalid):
        sending.assert_address(db, {"to": [mute.object_id]})
    with pytest.raises(Forbidden):
        from app.domain import policy
        policy.require(new_person(db, "employee"), people.email_rule(reachable))
