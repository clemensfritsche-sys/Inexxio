"""►►► **Onshape – ein Teil übernehmen** (Etappe 3). Onshape ist hier nachgestellt. ◄◄◄"""

import json

import httpx
import pytest

from app.core.config import get_settings
from app.domain.errors import Invalid, Unavailable
from app.services import handgriff, onshape, tasks
from tests.scenes.voucher import article

D, W, V1, V2, E = "a" * 24, "b" * 24, "c" * 24, "d" * 24, "e" * 24
URL = f"https://cad.onshape.com/documents/{D}/w/{W}/e/{E}"


def _fake(request: httpx.Request) -> httpx.Response:
    p = request.url.path
    if p == f"/api/v10/documents/{D}":
        return httpx.Response(200, json={"name": "Kopfplatte"})
    if p.endswith("/versions"):
        return httpx.Response(200, json=[
            {"id": "s" * 24, "name": "Start", "createdAt": "2026-01-01"},
            {"id": V1, "name": "V1", "createdAt": "2026-11-01"},
            {"id": V2, "name": "V2", "createdAt": "2026-12-01"}])
    if p == f"/api/v10/parts/d/{D}/v/{V2}/e/{E}":
        return httpx.Response(200, json=[
            {"partId": "JHD", "name": "Platte", "partNumber": "P-1", "material": {"displayName": "Stahl"},
             "bodyType": "sheet"},
            {"partId": "JKD", "name": "Lasche"}])
    if p.endswith("/elements"):
        kind = ELEMENT["kind"]
        return httpx.Response(200, json=[{"id": E, "name": "Haken", "elementType": kind}] if kind else [])
    if p.endswith("/boundingboxes"):
        return httpx.Response(200, json={"lowX": 0, "lowY": -0.01, "lowZ": 0,
                                         "highX": 0.12, "highY": 0.07, "highZ": 0.015})
    if p.endswith("/massproperties"):
        pid = p.split("/partid/")[1].split("/")[0]
        has = pid == "JHD"
        return httpx.Response(200, json={"bodies": {pid: {"mass": [1.0137, 1, 1] if has else [0, 0, 0],
                                                          "hasMass": has}}})
    return _writes(request) or _exports(request) or httpx.Response(404)


#: Worauf der Link zeigt (``elementType``) – leer: den Reiter gibt es in der Version nicht.
ELEMENT = {"kind": "PARTSTUDIO"}

#: Was Onshape nachgestellt geschrieben bekam (``Part number``) – und ob es das darf.
STORE = {"number": "", "writable": True, "posts": 0}


def _writes(request: httpx.Request):
    if request.url.path != f"/api/v10/metadata/d/{D}/w/{W}/e/{E}/p/JHD":
        return None
    if request.method == "GET":
        return httpx.Response(200, json={"properties": [
            {"name": "Description", "propertyId": "p-desc", "value": ""},
            {"name": "Part number", "propertyId": "p-nr", "value": STORE["number"]}]})
    if not STORE["writable"]:
        return httpx.Response(403)
    STORE["posts"] += 1
    body = json.loads(request.content)
    assert body["partId"] == "JHD" and body["properties"][0]["propertyId"] == "p-nr"
    STORE["number"] = body["properties"][0]["value"]
    return httpx.Response(200, json={})


def _exports(request: httpx.Request):
    """Der Export: anstossen, Onshape meldet fertig, die Datei holen."""
    p = request.url.path
    if p == f"/api/v10/partstudios/d/{D}/v/{V2}/e/{E}/translations":
        assert json.loads(request.content)["formatName"] == "STEP"
        return httpx.Response(200, json={"id": "t1"})
    if p == "/api/v10/translations/t1":
        return httpx.Response(200, json={"requestState": "DONE", "resultExternalDataIds": ["f1"]})
    if p == f"/api/v10/documents/d/{D}/externaldata/f1":
        return httpx.Response(200, content=b"ISO-10303-21;")
    return None


@pytest.fixture
def fake(monkeypatch):
    ELEMENT["kind"] = "PARTSTUDIO"
    monkeypatch.setattr(get_settings(), "onshape_access_key", "k")
    monkeypatch.setattr(get_settings(), "onshape_secret_key", "s")
    monkeypatch.setattr(onshape, "_client", lambda: httpx.Client(
        base_url=onshape.BASE, transport=httpx.MockTransport(_fake)))


def test_the_link_of_a_part_studio():
    assert onshape.parse(URL) == onshape.Link(D, "w", W, E)
    assert onshape.parse(URL.replace("/w/", "/v/")).kind == "v"
    with pytest.raises(Invalid):
        onshape.parse("https://cad.onshape.com/documents/123")


def test_reads_the_newest_version_size_in_mm_and_weight_only_with_material(fake):
    out = onshape.look(URL)
    assert out["document"] == "Kopfplatte" and out["version"] == V2
    assert [v["name"] for v in out["versions"]] == ["V2", "V1"]  # «Start» ist keine Version
    plate, tab = out["parts"]
    assert plate["size"] == [120.0, 80.0, 15.0] and plate["number"] == "P-1"
    assert plate["mass_kg"] == 1.014 and plate["material"] == "Stahl"
    # Fehlerform: ohne Material wäre das Gewicht 0 kg – ein falscher Wert statt keiner
    assert tab["mass_kg"] is None


def test_without_key_there_is_no_onshape(monkeypatch):
    monkeypatch.setattr(get_settings(), "onshape_access_key", "")
    with pytest.raises(Unavailable):
        onshape.look(URL)


def test_the_ai_never_reads_onshape():
    """Die Route liefert die rohe STEP-Datei – die KI liest nur die Zusammenfassung eines Dokuments."""
    paths = {o.path for o in (*handgriff.operations(), *handgriff.reads())}
    assert not [p for p in paths if "/onshape" in p]


def test_a_part_comes_as_step(fake):
    assert onshape.step(URL, V2, "JHD").startswith(b"ISO-10303-21")


def test_the_article_number_goes_to_onshape_or_stays_a_task(db, fake):
    """Nimmt Onshape die Nummer nicht, ist das ein Satz und eine Aufgabe – nie still, nie ein
    Fehler nach der Freigabe; «Nochmal» nimmt die festgehaltene Verbindung."""
    art = article(db)
    STORE.update(number="", writable=False, posts=0)
    problem = onshape.number_article(db, art.object_id, URL, "JHD")
    assert problem and "Write" in problem and onshape.numbered(db, art.object_id) is False
    assert [t for t in tasks.collect(db) if t.key == f"onshape:{art.object_id}"]
    STORE["writable"] = True
    assert onshape.number_article(db, art.object_id) is None  # Nochmal
    assert STORE["number"] == str(art.object_id) and onshape.numbered(db, art.object_id)
    assert not [t for t in tasks.collect(db) if t.key == f"onshape:{art.object_id}"]
    onshape.number_article(db, art.object_id)  # steht schon da → nichts geschrieben
    assert STORE["posts"] == 1
    assert onshape.numbered(db, article(db).object_id) is None  # nicht aus Onshape


@pytest.mark.parametrize("kind, said", [("ASSEMBLY", "Baugruppe"), ("DRAWING", "«Haken»"),
                                        (None, "neue Version")])
def test_a_link_to_something_else_says_what_it_is(fake, kind, said):
    """Befund T3 17: eine Baugruppe ist ein Satz, keine Abweisung von Onshape (400)."""
    ELEMENT["kind"] = kind
    with pytest.raises(Invalid) as e:
        onshape.look(URL)
    assert said in str(e.value) and e.value.field == "url"


def test_open_in_onshape_is_the_version_it_came_from(db, fake):
    """Befund T3 8: kein CAD-Link am Artikel – «In Onshape öffnen» leitet sich aus der
    Verbindung ab und zeigt die Version, nie den Arbeitsstand, der sich weiter ändert."""
    art = article(db)
    assert onshape.opening(db, art.object_id) is None
    STORE.update(number="", writable=True, posts=0)
    onshape.number_article(db, art.object_id, URL, "JHD", V2)
    assert onshape.opening(db, art.object_id) == f"https://cad.onshape.com/documents/{D}/v/{V2}/e/{E}"
