"""**«Welchen Datensatz meinst du?» – Nummer ODER Name, an jeder Suche gleich** (#738).

Die Bedingung steht einmal (``services/lookup.matches``); geprüft wird, dass jede Suche sie
wirklich anwendet: ein **Teil** der Objektnummer findet, und ebenso ein Teil des Namens, gross
oder klein. Bug-Form: eine Stelle sucht nur den Namen – wer «100000743» tippte, fand nichts,
obwohl die Nummer darunter stand.

**Der Feed der Dokumente blättert** (``search``, ``limit``, ``offset``). Bug-Form: der Feed
fragte einmal mit ``limit=200`` und lud nie nach – was darüber lag, fehlte, ohne dass es
jemand merkte.
"""

import pytest
from fastapi.testclient import TestClient

from tests.factories import document, new_firm, new_person


@pytest.fixture
def client(db, monkeypatch):
    from app.core.auth import get_current_user
    from app.core.database import get_db
    from app.main import app

    staff = new_person(db, "employee")
    monkeypatch.setattr(db, "commit", db.flush)
    app.dependency_overrides[get_current_user] = lambda: staff
    app.dependency_overrides[get_db] = lambda: db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_db, None)


SEARCHES = ("/api/v1/erp/people", "/api/v1/erp/companies", "/api/v1/erp/documents")


@pytest.mark.parametrize("path", SEARCHES)
def test_every_search_finds_by_part_of_the_number_and_by_name(db, client, path):
    if path.endswith("people"):
        wanted = new_person(db, last_name="Kugellager Spezial").object_id
    elif path.endswith("companies"):
        wanted = new_firm(db, "Kugellager Spezial").object_id
    else:
        wanted = document(db, name="Kugellager Spezial").object_id
    db.flush()

    def found(q: str) -> set[int]:
        r = client.get(path, params={"search": q})
        assert r.status_code == 200, r.text
        return {row["object_id"] for row in r.json()}

    assert wanted in found(str(wanted)[3:8]), f"{path}: ein Teil der Nummer findet nichts"
    assert wanted in found("lager spez"), f"{path}: ein Teil des Namens findet nichts"
    assert wanted not in found("gibt-es-nicht"), f"{path}: die Suche filtert nicht"


@pytest.mark.parametrize("path", SEARCHES)
@pytest.mark.parametrize("gap", [" ", "\u00a0", "\u202f", "'", "’"])
def test_a_number_with_gaps_is_the_same_number(db, client, path, gap):
    """«100 000 216», eingefügt mit geschütztem Leerzeichen oder Apostroph (U56). Bug-Form: wörtlich gesucht – die
    Nummer, wie das ERP sie zeigt, fand nichts."""
    make = {"people": lambda: new_person(db, last_name="Abstand"), "companies": lambda: new_firm(db, "Abstand"),
            "documents": lambda: document(db, name="Abstand")}[path.rsplit("/", 1)[1]]
    wanted = str(make().object_id)
    db.flush()
    for q in (gap.join((wanted[:3], wanted[3:6], wanted[6:])), gap.join((wanted[3:6], wanted[6:]))):
        got = client.get(path, params={"search": q})
        assert int(wanted) in {row["object_id"] for row in got.json()}, (path, q)


def test_plain_touches_only_numbers():
    from app.services.lookup import plain

    assert plain(" 100 000 216 ") == "100000216" == plain("100.000.216")
    assert plain("100 000 216-3") == "100000216-3"
    for other in ("Kran 12 500", "10 000", "12 500", "10-2", "+41 44 000 00 00", "CHE-109.322.551", "", "12.5"):
        assert plain(other) == other


def test_the_feed_pages_past_200(db, client):
    """Mehr als 200 Dokumente: wer seitenweise fragt, bekommt jedes genau einmal."""
    made = {document(db, name=f"Seite {i}").object_id for i in range(205)}
    db.flush()
    seen: list[int] = []
    while True:
        r = client.get("/api/v1/erp/documents", params={"limit": 100, "offset": len(seen)})
        assert r.status_code == 200, r.text
        page = [row["object_id"] for row in r.json()]
        seen += page
        if len(page) < 100:
            break
    assert made <= set(seen), f"{len(made - set(seen))} Dokumente nie geliefert"
    assert len(seen) == len(set(seen)), "eine Seite wiederholt eine andere"


def test_the_number_of_a_firm_finds_its_people(db):
    """B26: wer die Nummer der Firma tippt, findet ihre Personen (es bestellt immer eine Person). Gegenprobe: eine
    Person ohne diese Firma nicht."""
    from app.services import people
    firm = new_firm(db, "Kranbau Gerber")   # ohne Nummer im Namen – sonst fände sie schon der Name
    inside = new_person(db, company=firm.object_id)
    outside = new_person(db)
    found = {u.object_id for u in people.search(db, str(firm.object_id))}
    assert inside.object_id in found and outside.object_id not in found
