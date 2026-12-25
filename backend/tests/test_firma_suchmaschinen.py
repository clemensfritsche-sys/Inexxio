"""Was Suchmaschinen über die Gesellschaft lesen, kommt aus dem ERP: Öffnungszeiten, Google-Maps-Profil, Anschrift."""

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.domain import opening
from app.domain.errors import Invalid
from app.models import CompanySettings
from app.routers import website
from app.services import sites

NEXT = {"Mo–Fr 07:30–17:00": [((1, 2, 3, 4, 5), "07:30", "17:00")],
        "Mo-Fr 7.30 - 17": [((1, 2, 3, 4, 5), "07:30", "17:00")],
        "Mo–Do 07:30–12:00, 13:00–17:00, Fr 07:30–12:00": [
            ((1, 2, 3, 4), "07:30", "12:00"), ((1, 2, 3, 4), "13:00", "17:00"), ((5,), "07:30", "12:00")]}


@pytest.mark.parametrize("text, want", NEXT.items())
def test_opening_hours_are_read_and_written_in_one_form(text, want):
    assert [(s.days, s.opens, s.closes) for s in opening.spans(text)] == want
    kept = opening.tidy(text)
    assert opening.spans(kept) == opening.spans(text) and opening.tidy(kept) == kept
    assert opening.tidy("Mo-Fr 7.30 - 17") == "Mo–Fr 07:30–17:00"
    assert opening.tidy("  ") is None and opening.tidy(None) is None


@pytest.mark.parametrize("text", [
    "werktags 8-17", "07:30–17:00", "Mo–Fr", "Mo–Fr 17:00–07:30", "Mo–Fr 07:30–25:00", "Fr–Mo 08:00–12:00", "Mo–Fr 08:00–12:00,",
    "Mo–Fr 07:30–17:00, Fr 07:30–12:00", "Mo–Fr 07:30–17:00 und nach Vereinbarung", ","])
def test_wrong_opening_hours_are_refused_with_field_and_example(text):
    """Bug-Formen: still übernommen (dann stünden falsche Zeiten bei Google), still leer, zwei Zeiten für denselben Tag."""
    with pytest.raises(Invalid) as e:
        opening.tidy(text)
    assert e.value.field == "opening_hours" and "Mo–Fr 07:30–17:00" in e.value.detail


@pytest.mark.parametrize("link", [
    "https://maps.app.goo.gl/AbC123", "https://goo.gl/maps/AbC", "https://g.page/inexxio", "https://www.google.com/maps/place/INEXXIO/@47,8",
    "https://www.google.ch/maps?cid=123", "https://maps.google.com/?cid=123", "https://maps.google.co.uk/maps?cid=1"])
def test_a_link_to_google_maps_is_taken(link):
    assert opening.maps_link(f" {link} ") == link


@pytest.mark.parametrize("link", [
    "http://maps.app.goo.gl/AbC123", "https://maps.app.goo.gl", "https://goo.gl/AbC", "https://www.google.com/search?q=maps",
    "https://www.google.com/maps", "https://google.com.evil.ch/maps/place/x", "https://www.google.com@evil.ch/maps/place/x",
    "https://evil.ch/maps/place/x", "javascript:alert(1)", "https://[x", "INEXXIO", "https://maps.app.goo.gl/a b"])
def test_any_other_link_is_refused_at_its_field(link):
    with pytest.raises(Invalid) as e:
        opening.maps_link(link)
    assert e.value.field == "maps_url"


def _ask(db, monkeypatch, company):
    monkeypatch.setattr(sites, "company_for_country", lambda _db, _country: company)
    app = FastAPI()
    app.include_router(website.router)
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app).get("/api/v1/public/contact?country=").json()


def test_the_website_reads_what_the_company_carries(db, own_company, monkeypatch):
    sites.apply_update(db, own_company, {
        "street": "Waldweg", "street_nr": "1", "zip_code": "9546", "city": "Tuttwil", "country": "Schweiz",
        "opening_hours": "Mo-Fr 7:30-17:00", "maps_url": "https://maps.app.goo.gl/AbC123"}, admin=True)
    said = _ask(db, monkeypatch, own_company)
    assert said["address"] == {"street": "Waldweg 1", "zip": "9546", "city": "Tuttwil", "country": "CH"}
    assert said["opening_hours"] == [{"days": [1, 2, 3, 4, 5], "opens": "07:30", "closes": "17:00"}]
    assert said["maps_url"] == "https://maps.app.goo.gl/AbC123"
    sites.apply_update(db, own_company, {"opening_hours": "", "maps_url": None, "zip_code": "", "city": ""}, admin=True)
    said = _ask(db, monkeypatch, own_company)
    assert (said["opening_hours"], said["maps_url"], said["address"]) == ([], None, None)


def test_a_foreign_company_has_neither(db, make_firm):
    with pytest.raises(Invalid):
        sites.apply_update(db, make_firm("Kunde"), {"opening_hours": "Mo–Fr 08:00–12:00"}, admin=True)


def test_the_migration_fills_only_the_operator(db, make_firm):
    """Dieselbe Regel wie ``sites.find_operator``. Bug-Formen: jede eigene Gesellschaft bekommt die Zeiten; eine
    eingetragene Zeit wird überschrieben."""
    from sqlalchemy import text
    raw = (Path(__file__).resolve().parents[1] / "alembic/versions/271_firma_bei_google.py").read_text(encoding="utf-8")
    fill = text("UPDATE" + raw.split("UPDATE", 1)[1].split('"""', 1)[0])
    make_firm("Eins", own=True), make_firm("Zwei", own=True), make_firm("Kunde")
    db.query(CompanySettings).update({CompanySettings.opening_hours: None})
    db.flush()
    op = sites.find_operator(db)
    db.execute(fill)
    db.expire_all()
    got = {c.id: c.opening_hours for c in db.query(CompanySettings) if c.opening_hours}
    assert got == {op.id: "Mo–Fr 07:30–17:00"} and opening.tidy(got[op.id]) == got[op.id]
    op.opening_hours = "Mo 08:00–09:00"
    db.flush()
    db.execute(fill)
    db.refresh(op)
    assert op.opening_hours == "Mo 08:00–09:00"
