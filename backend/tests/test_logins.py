"""►►► **Konten bei Anbietern** (U116, ``services/logins``) – womit wir angemeldet sind, nie ein Geheimnis. ◄◄◄"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.actor import act
from app.core.auth import get_current_user
from app.core.database import get_db
from app.domain import logins as rules
from app.domain.errors import Conflict, Forbidden, Invalid, NotFound
from app.main import app
from app.schemas.login import LoginIn
from app.services import handgriff, history, logins, proposal_view, sites
from tests.factories import new_firm, new_person
from tests.runner import session


@pytest.fixture
def db():
    s = session()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture
def admin(db):
    who = new_person(db, "admin")
    act(db, "person", who.object_id, "test")
    return who


@pytest.fixture
def firm(db, admin):
    return new_firm(db)


def _in(**values):
    return LoginIn(**{"via": "password", **values})


def _mine(db, admin, firm):
    return [r for r in logins.view(db, admin) if r["company_object_id"] == firm.object_id]


def test_an_account_is_entered_changed_and_removed(db, admin, firm):
    row = logins.add(db, admin, firm.object_id, _in(email=" Info@X.ch ", second="sms", phone="079 000 00 00"))
    assert (row["email"], row["phone"]) == ("info@x.ch", "+41 79 000 00 00")
    logins.change(db, admin, firm.object_id, row["id"], _in(email="info@x.ch", via="google"))
    assert _mine(db, admin, firm) == [{**row, "via": "google", "second": None, "phone": None}]
    logins.remove(db, admin, firm.object_id, row["id"])
    assert _mine(db, admin, firm) == []
    with pytest.raises(NotFound):
        logins.remove(db, admin, firm.object_id, row["id"])
    logins.add(db, admin, firm.object_id, _in(email="info@x.ch"))       # entfernt heisst frei


@pytest.mark.parametrize("values, field", [
    ({"email": "Sommer2027!"}, "email"),                    # Bug-Form: ein Passwort im Feld der E-Mail
    ({"phone": "Code 4711-0815"}, "phone"), ({"phone": "4711"}, "phone"), ({"phone": "Sommer079 000 00 00"}, "phone"),
    ({"via": "google", "second": "app"}, "second"), ({"via": "passkey", "second": "none"}, "second"),
    ({"via": "swissid", "phone": "079 000 00 00"}, "phone"),
])
def test_what_does_not_belong_is_refused_at_its_field(db, admin, firm, values, field):
    with pytest.raises(Invalid) as said:
        logins.add(db, admin, firm.object_id, _in(**values))
    assert said.value.field == field and _mine(db, admin, firm) == []


def test_each_address_once_and_only_one_without(db, admin, firm):
    first = logins.add(db, admin, firm.object_id, _in(email="a@x.ch"))
    logins.add(db, admin, firm.object_id, _in(via="other"))
    for again in ({"email": "A@x.ch"}, {"via": "other"}):
        with pytest.raises(Conflict):
            logins.add(db, admin, firm.object_id, _in(**again))
    logins.change(db, admin, firm.object_id, first["id"], _in(email="a@x.ch", second="none"))    # sich selbst nicht im Weg
    logins.add(db, admin, new_firm(db).object_id, _in(email="a@x.ch"))


def test_only_the_admin_and_only_at_a_foreign_company(db, admin, firm):
    staff = new_person(db, "employee")
    for call in (lambda: logins.view(db, staff), lambda: logins.add(db, staff, firm.object_id, _in())):
        with pytest.raises(Forbidden):
            call()
    with pytest.raises(Invalid):
        logins.add(db, admin, new_firm(db, own=True).object_id, _in())
    logins.add(db, admin, firm.object_id, _in())
    with pytest.raises(Conflict):
        sites.apply_update(db, firm, {"is_own": True}, admin=True)


def test_the_routes_ask_for_the_admin(db, admin, firm):
    app.dependency_overrides[get_db] = lambda: db
    try:
        for who, code in ((new_person(db, "employee"), 403), (new_person(db, "user"), 403), (admin, 200)):
            app.dependency_overrides[get_current_user] = lambda who=who: who
            assert TestClient(app).get("/api/v1/erp/logins").status_code == code
    finally:
        app.dependency_overrides.clear()


def test_the_history_shows_it_to_the_admin_only(db, admin, firm):
    """Bug-Form: der Verlauf der Firma nannte jedem Personal E-Mail und Telefonnummer."""
    logins.add(db, admin, firm.object_id, _in(email="geheimer.weg@x.ch"))
    assert db.execute(text("SELECT count(*) FROM log WHERE table_name = 'logins' AND object_id = :o"),
                      {"o": firm.object_id}).scalar() == 1
    assert "geheimer.weg" in str(history.page(db, firm.object_id, admin).entries)
    assert "geheimer.weg" not in str(history.page(db, firm.object_id, new_person(db, "employee")).entries)


def test_the_ai_proposes_it_and_the_card_speaks_words():
    op = handgriff.operation("POST /api/v1/erp/companies/{object_id}/logins")
    assert op and op.admin and handgriff.opens(op, {}) == "take"
    assert handgriff.operation("GET /api/v1/erp/logins") is None        # lesen tut sie die Liste nicht
    for method in ("PUT", "DELETE"):                                    # ihre Karte sagte nicht, welches Konto sie trifft
        assert handgriff.operation(f"{method} /api/v1/erp/companies/{{object_id}}/logins/{{login_id}}") is None
    h = handgriff.Handgriff(1, None, 100000300, None, {"method": "POST", "path": "/api/v1/erp/companies/100000300/logins"})
    said = {v.field: v.after for v in proposal_view._values(h, op, {"email": "a@x.ch", "via": "passkey"}, None, {})}
    assert said["via"] == "Passkey" and said["email"] == "a@x.ch"
    assert set(rules.WITHOUT_SECOND) < set(rules.VIA) and set(rules.ON_PHONE) < set(rules.SECOND)
