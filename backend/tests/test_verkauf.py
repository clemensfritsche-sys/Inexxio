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
    assert sorted(chosen) == sorted(data["places"]) and len(set(chosen)) == len(chosen)


def test_the_public_answer_names_no_article_and_is_cached(db):
    from app.main import app
    r = TestClient(app).get("/api/v1/public/prices")
    assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=60, s-maxage=300"
    assert set(r.json()) == {"prices"}
    assert all(set(v) == {"low", "high"} for v in r.json()["prices"].values())
