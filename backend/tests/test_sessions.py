"""►►► **Eine Anmeldung gilt nicht ewig – und lässt sich beenden** (``core/auth.assert_login``, ``services/sessions``). ◄◄◄

Gefahren über die echten Routen mit einem nachgestellten Token; die Uhr setzt ``core/clock``.
"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.core import auth, clock
from app.core.actor import act
from app.core.database import get_db
from app.main import app
from app.services import mcp, sessions, visitor
from tests.test_mcp import REDIRECT, _code, _connect, _pkce

NOW = datetime(2027, 3, 10, 9, 30, 15, 700_000, tzinfo=timezone.utc)
ME = "/api/v1/auth/me"


@pytest.fixture
def at(db, monkeypatch):
    """``at(person, auth_time)`` – die Antwort auf «wer bin ich» mit einer Anmeldung von diesem Zeitpunkt."""
    monkeypatch.setattr(db, "commit", db.flush)
    monkeypatch.setattr(clock, "utcnow", lambda: NOW)
    app.dependency_overrides[get_db] = lambda: db
    token: dict = {}
    monkeypatch.setattr(auth, "_verify_firebase_token", lambda _t: dict(token))

    def ask(person, login, method="GET", path=ME, **kw):
        token.clear()
        token.update(uid=person.firebase_uid, email=person.email, email_verified=True)
        if login is not None:
            token["auth_time"] = int(login.timestamp())
        return TestClient(app).request(method, path, headers={"Authorization": "Bearer t"}, **kw)
    yield ask
    app.dependency_overrides.pop(get_db, None)


@pytest.mark.parametrize("role, days", [("admin", 7), ("employee", 90), ("user", 90)])
def test_a_login_ends_after_its_days_at_midnight(at, make_person, role, days):
    """Admin 7 Tage, alle übrigen 90 – und nie mitten am Tag. Bug-Form: eine Anmeldung galt für immer."""
    person = make_person(role)
    last = NOW - timedelta(days=days - 1, hours=9)              # früh am ersten Tag: heute gilt noch ganz
    assert at(person, last).status_code == 200
    late = (NOW - timedelta(days=days)).replace(hour=22, minute=30)      # 23.30 Uhr in Zürich
    for gone in (late, None):
        r = at(person, gone)
        assert r.status_code == 401 and r.json()["code"] == "login_again"
        assert r.json()["detail"] == "Bitte neu anmelden."
    assert at(person, NOW).status_code == 200                    # neu angemeldet


def test_signing_out_everywhere_ends_every_login_and_claude(db, at, make_person):
    """Danach gilt keine frühere Anmeldung mehr, auch kein offener Code von Claude; wer sich in derselben
    Sekunde neu anmeldet, kommt hinein. Bug-Form: es gab keinen Weg, fremde Geräte abzumelden."""
    person = make_person("employee")
    client_id, _ = _connect(db, person)
    verifier, challenge = _pkce()
    pending = _code(person, client_id, challenge)                # erlaubt, aber noch nicht getauscht
    earlier = NOW - timedelta(minutes=5)
    assert at(person, earlier).status_code == 200
    later = NOW + timedelta(minutes=1)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(clock, "utcnow", lambda: later)
        assert at(person, earlier, "POST", f"{ME}/sign-out").status_code == 204
        r = at(person, earlier)
        assert r.status_code == 401 and r.json()["code"] == "login_again" and "überall abgemeldet" in r.json()["detail"]
        assert at(person, later).status_code == 200              # abgerundet, dieselbe Sekunde
        act(db, "external", None, "mcp")
        with pytest.raises(mcp.Problem, match="überall abgemeldet"):
            mcp.token(db, {"grant_type": "authorization_code", "code": pending, "client_id": client_id,
                           "redirect_uri": REDIRECT, "code_verifier": verifier})
        assert _connect(db, person)                              # neu verbinden geht


def test_signing_out_everywhere_cuts_every_connection_with_claude(db, make_person):
    person, other = make_person("employee"), make_person("employee")
    _connect(db, person), _connect(db, person)
    _connect(db, other)
    assert len(mcp.grants(db, person)) == 2
    sessions.end_all(db, person)
    assert mcp.grants(db, person) == [] and len(mcp.grants(db, other)) == 1


def test_the_admin_ends_the_logins_of_a_person_an_employee_does_not(db, at, make_person):
    person, admin, colleague = make_person("employee"), make_person("admin"), make_person("employee")
    path = f"/api/v1/erp/records/{person.object_id}/sign-out"
    assert at(colleague, NOW, "POST", path).status_code == 403
    assert person.sessions_since is None
    assert at(admin, NOW, "POST", path).status_code == 204
    assert at(person, NOW - timedelta(minutes=1)).status_code == 401
    assert at(admin, NOW - timedelta(minutes=1)).status_code == 200      # nur diese Person


def test_checking_a_new_email_is_limited(at, make_person):
    """Wenige Prüfungen je Person und Stunde – die nächste Person hat ihre eigenen."""
    from app.routers.auth import EMAIL_CHECK_LIMIT
    visitor.reset()
    person, other = make_person("user"), make_person("user")

    def ask(who):
        return at(who, NOW, "POST", f"{ME}/email-check", json={"email": "neu@example.ch"}).status_code
    codes = [ask(person) for _ in range(EMAIL_CHECK_LIMIT + 1)]
    assert 429 not in codes[:-1] and codes[-1] == 429
    assert ask(other) != 429
