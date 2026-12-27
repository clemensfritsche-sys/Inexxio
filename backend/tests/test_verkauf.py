"""Der Verkauf am Artikel (Produkte, Stufe 1): Platz und Spanne – was öffentlich steht und was nie."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.domain import article as art
from app.domain import competences
from app.domain.errors import Conflict, Invalid
from app.services import articles, sales

BRIDGE = {"place": "heukran-bruecke", "price_from": Decimal("41000"), "price_to": Decimal("69000")}
CONTENT = {"unit": "Stk", "trace": "single", "safety": False, "asset": False, "maturity": "series", "spec": ["S355"]}


@pytest.fixture
def builder(make_person):
    return make_person("employee", competences=[competences.RELEASE])


@pytest.fixture
def crane(db, builder, own_company):
    return articles.create(db, builder, "Heukran Brücke")


def test_a_complete_sale_is_public(db, crane):
    row = sales.update(db, crane, BRIDGE)
    assert sales.public_problem(db, crane, row) is None
    assert sales.spans(db)["heukran-bruecke"] == (Decimal("41000"), Decimal("69000"))


@pytest.mark.parametrize("missing", ["place", "price_from", "price_to"])
def test_half_a_sale_is_kept_but_never_public(db, crane, missing):
    row = sales.update(db, crane, {**BRIDGE, missing: None})
    assert row is not None and sales.public_problem(db, crane, row)
    assert "heukran-bruecke" not in sales.spans(db)


def test_the_website_invites_only_when_every_place_has_its_price(db, builder, crane):
    assert sales.waiting_for(db, None) == []
    row = sales.update(db, crane, BRIDGE)
    assert sales.waiting_for(db, row) == ["Heukran: Einschienenkran", "Heukran: Drehkran"]
    for name, place in (("Schiene", "heukran-schiene"), ("Dreh", "heukran-drehkran")):
        sales.update(db, articles.create(db, builder, name), {**BRIDGE, "place": place})
    assert sales.waiting_for(db, row) == []
    sales.update(db, crane, {"price_to": None})
    assert sales.waiting_for(db, row) == ["Heukran: Brückenkran"], "ohne Preis verschwindet er wieder"


def test_what_is_not_sent_stays(db, crane):
    sales.update(db, crane, BRIDGE)
    row = sales.update(db, crane, {"price_to": Decimal("70000")})
    assert (row.place, row.price_from, row.price_to) == ("heukran-bruecke", Decimal("41000"), Decimal("70000"))


@pytest.mark.parametrize("low,high", [("41000", "40000"), ("3", "35000")])
def test_a_typing_error_does_not_go_out(db, crane, low, high):
    with pytest.raises(Invalid) as exc:
        sales.update(db, crane, {**BRIDGE, "price_from": Decimal(low), "price_to": Decimal(high)})
    assert exc.value.field == "price_to"


def test_one_place_holds_one_article_and_says_which(db, builder, crane):
    sales.update(db, crane, BRIDGE)
    other = articles.create(db, builder, "Zweiter Kran")
    with pytest.raises(Conflict) as exc:
        sales.update(db, other, BRIDGE)
    assert exc.value.field == "place" and "Heukran Brücke" in str(exc.value)
    with pytest.raises(Invalid):
        sales.update(db, other, {"place": "gibt-es-nicht"})


def test_a_replaced_article_and_our_own_equipment_are_never_public(db, builder, crane):
    sales.update(db, crane, BRIDGE)
    articles.release(db, builder, crane, CONTENT, "Erste", None, art.Change())
    articles.release(db, builder, crane, {**CONTENT, "spec": ["S460"]}, "Neu", None, art.Change("no", None, None))
    assert "heukran-bruecke" not in sales.spans(db)
    tool = articles.create(db, builder, "Mietkran")
    articles.release(db, builder, tool, {**CONTENT, "asset": True}, "Erste", None, art.Change())
    sales.update(db, tool, {**BRIDGE, "place": "heukran-drehkran"})
    assert "heukran-drehkran" not in sales.spans(db)


def test_every_place_belongs_to_a_choice_of_the_website():
    """Die Plätze im ERP sind genau die, die eine Wahl auf der Website trägt."""
    import json
    from pathlib import Path
    data = json.loads((Path(sales.__file__).parents[1] / "assets" / "website_products.json").read_text("utf-8"))
    chosen = [o["place"] for p in data["products"].values() for q in p["questions"] for o in q["options"] if "place" in o]
    assert not set(data["places"]) & set(data["shelves"]) and all(k.startswith("teile-") for k in data["shelves"])
    assert sorted(chosen) == sorted(data["places"]) and len(set(chosen)) == len(chosen)


def test_the_public_answer_names_no_article_and_is_cached(db):
    from app.main import app
    r = TestClient(app).get("/api/v1/public/prices")
    assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=60, s-maxage=300"
    assert set(r.json()) == {"prices"}
    assert all(set(v) == {"low", "high"} for v in r.json()["prices"].values())


# ─── Teile ────────────────────────────────────────────────────────────────────

def _jpg(size=(2000, 1000)) -> bytes:
    import io
    from PIL import Image
    out = io.BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(out, format="JPEG")
    return out.getvalue()


def _picture(db, actor, part, view="frei", mime="image/jpeg", viewers=None):
    from app.services import documents, fields
    raw = _jpg((2000 + len(view), 1000)) if mime == "image/jpeg" else b"%PDF-1.4 kein Bild"
    doc, _ = documents.file(db, raw=raw, filename="bild.jpg", mime=mime, art="Foto", name=f"Rinne {view}", source="file",
                            refs=[], actor=actor, viewers=viewers)
    fields.apply(db, actor=actor, doc=doc, object_id=part.object_id, part=f"article:{view}", field=sales.PICTURE_FIELD, extra={})
    return doc


@pytest.fixture
def chute(db, builder, own_company):
    found = articles.create(db, builder, "Auslaufrinne für Fahrmischer")
    sales.update(db, found, {"place": "teile-fahrmischer", "price_from": Decimal("480"), "price_to": Decimal("999"),
                             "sentence": " Leitet den  Beton. ", "fits": "Liebherr HTM 904"})
    return found


def _one(db, found, lang="de"):
    return next((p for p in sales.parts(db, lang) if p.number == found.object_id), None)


def test_a_part_is_public_with_its_picture_and_carries_one_price(db, builder, chute):
    assert _one(db, chute) is None and "Bild" in sales.public_problem(db, chute, sales.of(db, chute))
    _picture(db, builder, chute)
    part = _one(db, chute)
    assert (part.price, part.sentence, part.slug) == (Decimal("480"), "Leitet den Beton.", "auslaufrinne-fuer-fahrmischer")
    assert sales.of(db, chute).price_to is None and "teile-fahrmischer" not in sales.spans(db)
    sales.update(db, chute, {"price_from": None})
    assert _one(db, chute).price is None, "ohne Preis steht es mit «Preis auf Anfrage» da"


def test_a_shelf_carries_many_parts(db, builder, chute):
    other = articles.create(db, builder, "Verlängerungsrinne")
    sales.update(db, other, {"place": "teile-fahrmischer"})
    for x in (chute, other):
        _picture(db, builder, x)
    assert _one(db, chute) and _one(db, other), "auch dasselbe Bild darf an zwei Teilen stehen"


def test_a_translation_belongs_to_the_german_text(db, builder, chute):
    _picture(db, builder, chute)
    said = {lang: {"name": f"N-{lang}", "sentence": f"S-{lang}"} for lang in sales.LANGS}
    sales.set_translations(db, chute, said)
    assert _one(db, chute, "fr").name == "N-fr" and _one(db, chute).name == "Auslaufrinne für Fahrmischer"
    sales.update(db, chute, {"price_from": Decimal("500")})
    assert _one(db, chute, "it").sentence == "S-it", "der Preis ändert keinen Text"
    sales.update(db, chute, {"sentence": "Neu."})
    assert _one(db, chute, "fr").sentence == "Neu." and not sales.translated(db, chute, sales.of(db, chute))
    sales.set_translations(db, chute, said)
    assert _one(db, chute, "fr").sentence == "S-fr"
    with pytest.raises(Invalid) as exc:
        sales.set_translations(db, chute, {**said, "it": {"name": "x", "sentence": " "}})
    assert exc.value.field == "it.sentence"


def test_only_a_public_picture_goes_out(db, builder, chute):
    with pytest.raises(Invalid):
        _picture(db, builder, chute, mime="application/pdf")
    with pytest.raises(Invalid):
        _picture(db, builder, chute, viewers=[builder.object_id])


def test_the_picture_is_served_small_and_only_while_the_part_is_public(db, builder, chute):
    import io
    from PIL import Image
    from app.domain.errors import NotFound
    doc = _picture(db, builder, chute)
    img = Image.open(io.BytesIO(sales.picture(db, chute.object_id, "frei", 700)))
    assert img.format == "JPEG" and img.width == 700
    for bad in (("frei", 5000), ("masse", 700), ("geheim", 700)):
        with pytest.raises(NotFound):
            sales.picture(db, chute.object_id, *bad)
    doc.viewers = [builder.object_id]
    db.flush()
    assert _one(db, chute) is None, "wird das Dokument vertraulich, ist das Bild sofort nicht mehr öffentlich"
    with pytest.raises(NotFound):
        sales.picture(db, chute.object_id, "frei", 700)
    doc.viewers = None
    sales.update(db, chute, {"place": None})
    with pytest.raises(NotFound):
        sales.picture(db, chute.object_id, "frei", 700)


def test_an_inquiry_names_the_part_with_its_price(db, builder, chute):
    from app.services import inquiry
    _picture(db, builder, chute)
    form = {"name": "A", "email": "a@example.org", "message": "", "part": str(chute.object_id)}
    inq, errors = inquiry.read(form, [])
    assert not errors
    inquiry.with_price(db, inq)
    assert "Teil: Artikel" in inq.message and "Auslaufrinne für Fahrmischer" in inq.message and "CHF 480" in inq.message
    inq, errors = inquiry.read({**form, "part": "abc"}, [])
    assert "message" in errors, "ohne echtes Teil braucht es das Anliegen"


def test_the_public_parts_answer(db):
    from app.main import app
    r = TestClient(app).get("/api/v1/public/parts?lang=fr")
    assert r.status_code == 200 and "max-age=60" in r.headers["cache-control"] and set(r.json()) == {"parts"}
