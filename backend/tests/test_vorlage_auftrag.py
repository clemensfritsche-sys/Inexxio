"""Vorlage, Fassung, Auftrag (Neubau E2) – R3, R4, R19, R21 (T1), R23, R24, R84.

Je Regel ein gezielter Test, je Tor eine Gegenprobe (Tor aus → das Falsche ginge durch)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.domain import competences, gates, template
from app.domain.errors import Forbidden, Invalid
from app.services import objects, orders, record_labels, templates

AT_END = {"end": {"invoice": "at_end"}}


@pytest.fixture
def builder(make_person):
    return make_person("employee", competences=[competences.RELEASE])


@pytest.fixture
def regie(db, builder):
    return templates.create(db, builder, "Service Regie")


def test_versions_count_from_one_per_thing_and_read_as_nr_dash_n(db, builder, regie):
    """R3 + R4: die erste Fassung ist «-1», die nächste «-2» – je Vorlage für sich."""
    other = templates.create(db, builder, "Montage")
    one = templates.release(db, builder, regie, AT_END, "Erste Fassung")
    two = templates.release(db, builder, regie, {"end": {"invoice": "none"}}, "Ohne Rechnung")
    first_other = templates.release(db, builder, other, AT_END, "Erste")
    assert (one.n, two.n, first_other.n) == (1, 2, 1)
    assert objects.version_nr(regie.object_id, two.n) == f"{regie.object_id:09d}-2"
    assert objects.version_nr(regie.object_id, None) == f"{regie.object_id:09d}"     # ohne Fassung kein Strich


def test_t1_without_reason_says_its_sentence(db, builder, regie):
    """R21 · T1: ohne Grund → der Satz, am Feld ``reason``."""
    with pytest.raises(Invalid) as exc:
        templates.release(db, builder, regie, AT_END, "  ")
    assert exc.value.detail == template.NO_REASON and exc.value.field == "reason"
    assert exc.value.code == "gate_T1"


def test_t1_a_gap_is_rejected_and_without_the_gate_it_would_pass(db, builder, regie, monkeypatch):
    """R21 · T1: fehlt die Pflichtwahl «Rechnung am Schluss», wird nicht freigegeben. Gegenprobe:
    Tor aus → die Fassung mit Lücke ginge durch."""
    with pytest.raises(Invalid) as exc:
        templates.release(db, builder, regie, template.empty(), "Erste Fassung")
    assert exc.value.detail == template.gaps(template.empty())[0] and exc.value.field == "content"
    monkeypatch.setattr(gates, "OFF", {"T1"})
    assert templates.release(db, builder, regie, template.empty(), "Erste Fassung").n == 1


def test_only_who_can_construct_releases(db, make_person, regie):
    """R23: ohne «Konstruieren» → Forbidden; der Admin immer."""
    with pytest.raises(Forbidden, match=competences.RELEASE):
        templates.release(db, make_person("employee"), regie, AT_END, "Erste")
    assert templates.release(db, make_person("admin"), regie, AT_END, "Erste").n == 1


def test_a_released_version_never_changes(db, builder, regie):
    """R19: die Fassung ist append-only – die Datenbank weist eine Änderung ab."""
    v = templates.release(db, builder, regie, AT_END, "Erste")
    with pytest.raises(DBAPIError):
        with db.begin_nested():
            db.execute(text("UPDATE versions SET reason = 'anders' WHERE id = :i"), {"i": v.id})


def test_an_order_keeps_its_version(db, builder, regie, make_person, own_company):
    """R24: der Auftrag läuft nach der Fassung, die beim Anlegen galt – eine neue erreicht ihn nicht,
    und die Datenbank lässt sie nicht tauschen."""
    templates.release(db, builder, regie, AT_END, "Erste")
    lea = make_person()
    order = orders.create(db, builder, {"template": regie.object_id, "party": lea.object_id,
                                        "company": own_company.object_id, "title": "Kran Halle 2"})
    newer = templates.release(db, builder, regie, {"end": {"invoice": "none"}}, "Ohne Rechnung")
    version, _ = orders.version_of(db, order)
    assert version.n == 1 and template.invoices_at_end(version.content)
    with pytest.raises(DBAPIError):
        with db.begin_nested():
            db.execute(text("UPDATE orders SET version_id = :v WHERE id = :i"),
                       {"v": newer.id, "i": order.id})
    assert record_labels.labels(db, [order.object_id])[order.object_id].label == "Auftrag · Kran Halle 2"


def test_an_order_has_no_branch(db, builder, regie, make_person, own_company):
    """Die Sparte fällt weg (Inhaber 19.12.2026): am Auftrag lässt sie sich nicht mehr setzen."""
    templates.release(db, builder, regie, AT_END, "Erste")
    order = orders.create(db, builder, {"template": regie.object_id, "party": make_person().object_id,
                                        "company": own_company.object_id})
    with pytest.raises(Invalid) as exc:
        orders.update(db, order, {"branch": "Service"})
    assert exc.value.field == "branch"


def test_an_order_is_for_a_person_never_a_firm(db, builder, regie, make_firm):
    """Es bestellt immer eine Person; ohne freigegebene Fassung kein Auftrag."""
    with pytest.raises(Invalid, match="noch keine freigegebene Fassung"):
        orders.create(db, builder, {"template": regie.object_id, "party": builder.object_id})
    templates.release(db, builder, regie, AT_END, "Erste")
    with pytest.raises(Invalid, match="ist eine Firma") as exc:
        orders.create(db, builder, {"template": regie.object_id, "party": make_firm().object_id})
    assert exc.value.field == "party"


def test_the_routes_show_the_lock_and_the_version_nr(db, builder, make_person, own_company,
                                                     monkeypatch):
    """R84: die Vorlage zeigt das Schloss mit Satz; der Auftrag trägt «Nr-n» und «Rechnung am Schluss»."""
    from app.core.auth import get_current_user
    from app.core.database import get_db
    from app.main import app

    staff = make_person("employee")
    who = {"me": builder}
    monkeypatch.setattr(db, "commit", db.flush)
    app.dependency_overrides[get_current_user] = lambda: who["me"]
    app.dependency_overrides[get_db] = lambda: db
    try:
        c = TestClient(app)
        t = c.post("/api/v1/erp/templates", json={"name": "Service Regie"}).json()
        assert t["release_problem"] == template.gaps(template.empty())[0] and t["may_release"]
        r = c.post(f"/api/v1/erp/templates/{t['object_id']}/versions",
                   json={"content": AT_END, "reason": ""})
        assert r.status_code == 400 and r.json()["code"] == "gate_T1"
        r = c.post(f"/api/v1/erp/templates/{t['object_id']}/versions",
                   json={"content": AT_END, "reason": "Erste Fassung"})
        assert r.status_code == 201 and r.json()["versions"][0]["version_nr"].endswith("-1")
        assert r.json()["versions"][0]["n"] == 1 and "branch" not in r.json()     # an der Vorlage: die Zahl
        o = c.post("/api/v1/erp/orders", json={"template": t["object_id"], "party": staff.object_id,
                                                "company": own_company.object_id,
                                                "due": "2027-01-31"}).json()
        assert o["version_nr"] == f"{t['object_id']:09d}-1" and o["invoices_at_end"] is True
        assert o["version"] == 1 and "branch" not in o
        assert c.get(f"/api/v1/erp/objects/{o['object_id']}").json()["object_type"] == "order"
        who["me"] = staff
        seen = c.get(f"/api/v1/erp/templates/{t['object_id']}").json()
        assert not seen["may_release"] and competences.RELEASE in seen["release_problem"]
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_db, None)
