"""►►► **Der Anmeldelink im Kleid des Hauses** (``services/login_link``, ``POST /api/v1/auth/link``). ◄◄◄

Gefahren über die echte Route gegen echtes PostgreSQL, ohne Netz: Firebase und das Postfach
sind Ersatz, der festhält, was hinausginge. Jede Prüfung nennt die Regel, die sie hält.
"""

import random
from datetime import timedelta
from types import SimpleNamespace
from typing import get_args

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core import clock
from app.core.database import get_db
from app.models import AutoMail, UserProfile
from app.routers import auth as router
from app.schemas.admin import Language
from app.services import auto_mail, login_link, visitor
from app.services import mailbox as mb
from app.services import newsletter as nl
from tests.factories import quiet_outbox

CH = "c999999993"


@pytest.fixture
def world(db, monkeypatch):
    db.commit = db.flush            # zurückrollbar bleiben
    quiet_outbox(db)
    box = SimpleNamespace(problem=None, address="info@example.ch")
    monkeypatch.setattr(mb, "active", lambda _db, ch: box if ch == CH else None)
    monkeypatch.setattr(mb, "company", lambda _db, _ch: None)
    monkeypatch.setattr(nl, "sending_channel", lambda _db, _c=None: CH)
    asked: list = []
    monkeypatch.setattr(login_link, "make_link", lambda email, lang="de": asked.append((email, lang)) or
                        f"https://example.firebaseapp.com/__/auth/action?mode=signIn&oobCode=X&e={email}")
    out: list = []
    monkeypatch.setattr(mb, "send_direct", lambda _db, ch, to, subj, mail: out.append(
        (ch, to, subj, mail)) or True)
    app = FastAPI()
    app.include_router(router.router)
    app.dependency_overrides[get_db] = lambda: db
    visitor.reset()
    yield SimpleNamespace(db=db, out=out, asked=asked, client=TestClient(app))


def _email() -> str:
    return f"anmelden{random.randint(1, 10**9)}@kunde.ch"


def test_the_link_goes_out_in_the_house_mail_and_creates_nobody(world):
    """►►► **Der Link kommt vom Haus, nicht von Google** – aus dem Postfach der Gesellschaft, in
    der einen Vorlage, mit EINEM Knopf; angelegt wird nichts (die Person entsteht bei der
    Anmeldung). Bug-Form: die Mail kam von noreply@…firebaseapp.com im Kleid von Google."""
    email = _email()
    res = world.client.post("/api/v1/auth/link", json={"email": f"  {email.upper()} "})
    assert res.status_code == 200 and res.json() == {"sent": True}
    (ch, to, subject, mail), = world.out
    assert ch == CH and to == email and world.asked == [(email, "de")]
    assert subject == login_link.WORDS["de"]["subject"]
    assert "oobCode=X" in mail.html and login_link.WORDS["de"]["button"] in mail.html
    assert "oobCode=X" in mail.text, "die Textfassung trägt den Link auch"
    assert world.db.query(UserProfile).filter(UserProfile.email == email).count() == 0


def test_without_a_mailbox_the_answer_says_so(world, monkeypatch):
    """Ohne verbundenes Postfach geht nichts hinaus – und die Antwort sagt es (``sent=false``),
    damit die Oberfläche den Link über Firebase schickt. Bug-Form: «gesendet», aber nichts kam."""
    monkeypatch.setattr(nl, "sending_channel", lambda _db, _c=None: None)
    res = world.client.post("/api/v1/auth/link", json={"email": _email()})
    assert res.json() == {"sent": False} and world.out == [] and world.asked == []


def test_without_a_mailbox_staff_gets_the_same_answer(world, monkeypatch, make_person):
    """Ohne Postfach ist die Antwort auch für Personal ``sent=false`` (der Browser schickt den Link)."""
    monkeypatch.setattr(nl, "sending_channel", lambda _db, _c=None: None)
    monkeypatch.setattr(login_link, "by_firebase", lambda *_a: True)
    res = world.client.post("/api/v1/auth/link", json={"email": make_person("employee").email})
    assert res.json() == {"sent": False}


def test_a_failing_firebase_or_gmail_falls_back(world, monkeypatch):
    """Erzeugt Firebase keinen Link oder weist Gmail ab: ``sent=false`` statt eines Fehlers."""
    def broken(_email, _lang="de"):
        raise RuntimeError("identitytoolkit unreachable")
    monkeypatch.setattr(login_link, "make_link", broken)
    assert world.client.post("/api/v1/auth/link", json={"email": _email()}).json() == {"sent": False}
    monkeypatch.setattr(login_link, "make_link", lambda e, lang="de": "https://x/y")
    monkeypatch.setattr(mb, "send_direct", lambda *_a: False)
    assert world.client.post("/api/v1/auth/link", json={"email": _email()}).json() == {"sent": False}


def test_nonsense_and_floods_send_nothing(world):
    """Keine Adresse → nichts; mehr als ``LINK_LIMIT`` je Absender und Stunde → nichts (die
    Oberfläche nimmt dann Firebase, das selbst begrenzt). Bug-Form: das Formular als Mail-Kanone."""
    assert world.client.post("/api/v1/auth/link", json={"email": "kein-mail"}).json() == {"sent": False}
    for _ in range(router.LINK_LIMIT):
        assert world.client.post("/api/v1/auth/link", json={"email": _email()}).json()["sent"]
    assert world.client.post("/api/v1/auth/link", json={"email": _email()}).json() == {"sent": False}
    assert len(world.out) == router.LINK_LIMIT


def test_the_link_always_leads_to_our_own_page(monkeypatch):
    """Wohin der Link führt, bestimmt der Server – nie eine Adresse aus der Anfrage."""
    from app.core import config
    monkeypatch.setattr(config.get_settings(), "frontend_base_url", "https://inexxio.com/")
    assert login_link.continue_url() == "https://inexxio.com/login/verify?lang=de"
    assert login_link.continue_url("fr") == "https://inexxio.com/login/verify?lang=fr"


def test_the_mail_speaks_the_language_of_the_page(world):
    """►►► **Wer sich auf der französischen Seite anmeldet, bekommt die Mail auf Französisch** –
    und der Link führt in derselben Sprache zurück. Bug-Form: Konto übersetzt, Mail deutsch. ◄◄◄"""
    email = _email()
    assert world.client.post("/api/v1/auth/link", json={"email": email, "lang": "fr"}).json() == {"sent": True}
    (_ch, _to, subject, mail), = world.out
    assert world.asked == [(email, "fr")]
    assert subject == login_link.WORDS["fr"]["subject"] and login_link.WORDS["fr"]["button"] in mail.html
    assert world.client.post("/api/v1/auth/link", json={"email": email, "lang": "xx"}).status_code == 422


def test_every_language_has_every_word():
    """Jede Sprache trägt dieselben Wörter wie das Deutsch – keine bleibt still zurück."""
    assert set(login_link.WORDS) == set(get_args(Language))
    for lang, words in login_link.WORDS.items():
        assert words.keys() == login_link.WORDS["de"].keys() and all(v.strip() for v in words.values()), lang


@pytest.mark.parametrize("who", ["employee", "admin", "first"])
def test_staff_gets_the_link_from_firebase_and_nobody_can_tell(world, monkeypatch, make_person, who):
    """Für Personal (und die Adresse des ersten Admins) geht der Link nicht durch das Postfach der
    Gesellschaft; die Antwort ist dieselbe wie für alle. Geht er nicht hinaus, sagt sie es – dann
    schickt ihn der Browser. Bug-Form: er ging über das Postfach der Gesellschaft."""
    from app.core import auth
    if who == "first":
        email = _email()
        monkeypatch.setattr(auth.settings, "initial_admin_email", email)
    else:
        email = make_person(who).email
    sent: list = []
    monkeypatch.setattr(login_link, "by_firebase", lambda e, lang="de": sent.append((e, lang)) or True)
    res = world.client.post("/api/v1/auth/link", json={"email": email, "lang": "it"})
    assert res.json() == {"sent": True} and sent == [(email, "it")]
    assert world.out == [] and world.asked == []
    monkeypatch.setattr(login_link, "by_firebase", lambda e, lang="de": False)
    assert world.client.post("/api/v1/auth/link", json={"email": email}).json() == {"sent": False}
    assert world.out == []


def test_firebase_sends_the_link_itself(monkeypatch):
    """Der Aufruf verlangt den Link nicht zurück (sonst verschickt Firebase nichts) und nennt Sprache und Rückweg."""
    import firebase_admin
    from google.auth.transport import requests as gr
    from app.core import auth
    calls: list = []

    class Http:
        def __init__(self, _cred): pass
        def __enter__(self): return self
        def __exit__(self, *_a): return False

        def post(self, url, json, headers, timeout):
            calls.append((url, json, headers))
            return SimpleNamespace(raise_for_status=lambda: None)
    monkeypatch.setattr(auth, "_init_firebase", lambda: None)
    monkeypatch.setattr(firebase_admin, "get_app", lambda: SimpleNamespace(
        project_id="haus", credential=SimpleNamespace(get_credential=lambda: None)))
    monkeypatch.setattr(gr, "AuthorizedSession", Http)
    assert login_link.by_firebase("a@x.ch", "fr") is True
    (url, body, headers), = calls
    assert url.endswith("/projects/haus/accounts:sendOobCode") and headers["X-Firebase-Locale"] == "fr"
    assert body["requestType"] == "EMAIL_SIGNIN" and body["continueUrl"].endswith("lang=fr")
    assert "returnOobLink" not in body
    monkeypatch.setattr(Http, "post", lambda *_a, **_k: 1 / 0)
    assert login_link.by_firebase("a@x.ch") is False


def test_an_address_gets_only_a_few_links_then_firebase_takes_over(world, monkeypatch):
    """Höchstens 3 je Zieladresse und Stunde, 10 je Tag – von wem auch immer verlangt, über Neustarts hinweg; darüber
    ``sent=false`` (die Oberfläche schickt den Link über Firebase). Eine andere Adresse bekommt ihren weiter."""
    email, at = _email(), clock.utcnow()
    monkeypatch.setattr(auto_mail.clock, "utcnow", lambda: at)

    def ask(to=email):
        visitor.reset()
        return world.client.post("/api/v1/auth/link", json={"email": to}).json()["sent"]
    assert [ask() for _ in range(4)] == [True, True, True, False]
    assert ask(_email())
    got = 3
    for _ in range(4):
        at += timedelta(minutes=61)
        got += sum(ask() for _ in range(4))
    assert got == 10
    row = world.db.query(AutoMail).order_by(AutoMail.id.desc()).first()
    assert email not in row.recipient and len(row.recipient) == 32
    at += timedelta(days=1)
    assert ask()
    auto_mail.prune(world.db)
    assert world.db.query(AutoMail).filter(AutoMail.recipient == row.recipient).count() == 1
