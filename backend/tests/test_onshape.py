"""►►► **Onshape – ein Teil übernehmen** (Etappe 3). Onshape ist hier nachgestellt. ◄◄◄"""

import httpx
import pytest

from app.core.config import get_settings
from app.domain.errors import Invalid, Unavailable
from app.services import handgriff, onshape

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
            {"partId": "JHD", "name": "Platte", "partNumber": "P-1", "material": {"displayName": "Stahl"}},
            {"partId": "JKD", "name": "Lasche"}])
    if p.endswith("/boundingboxes"):
        return httpx.Response(200, json={"lowX": 0, "lowY": -0.01, "lowZ": 0,
                                         "highX": 0.12, "highY": 0.07, "highZ": 0.015})
    if p.endswith("/massproperties"):
        pid = p.split("/partid/")[1].split("/")[0]
        has = pid == "JHD"
        return httpx.Response(200, json={"bodies": {pid: {"mass": [1.0137, 1, 1] if has else [0, 0, 0],
                                                          "hasMass": has}}})
    return httpx.Response(404)


@pytest.fixture
def fake(monkeypatch):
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
