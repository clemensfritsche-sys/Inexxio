"""►►► **Ein Auftrag wird auch über seine Person gefunden, eine Person auch über Telefon, Firma und Ort.** ◄◄◄

EINE Bedingung (``people.matching``) für die Personensuche, die Aufträge im Feed und das Werkzeug ``find`` der KI.
Bug-Formen: «Max Muster» fand niemanden (jede Spalte einzeln geprüft) · der Feed fand den Auftrag, die KI nicht ·
«00787» traf fremde Telefonnummern · ein Ort verdrängte den Menschen, der so heisst · «%» fand alles.
"""

import uuid
from types import SimpleNamespace

import pytest

from app.domain import competences
from app.models import Address, Order, Template
from app.services import address_book, ai_tools, orders, people, record_labels, templates
from tests.factories import new_firm, new_person


@pytest.fixture
def case(db, own_company):
    """Eine Person mit Firma, Telefon, zwei Anschriften und drei Aufträgen; daneben eine fremde mit einem."""
    tag = uuid.uuid4().hex[:6]
    staff = new_person(db, "admin", company=own_company.object_id, competences=[competences.RELEASE])
    template = templates.create(db, staff, "Regie")
    templates.release(db, staff, template, {"billing": "at_end"}, "Erste Fassung")
    firm = new_firm(db, f"Sagewerk{tag}")
    person = new_person(db, first_name="Max", last_name=f"Muster{tag}", company=firm.object_id, phone="+41 79 123 45 67")
    other = new_person(db, first_name="Max", last_name=f"Fremd{tag}", phone="+41 79 765 43 21")
    for city in (f"Ort{tag}", f"Ort{tag} West"):
        address_book.add(db, person, {"account": "private", "street1": "Feldweg 1", "zip": "8000", "city": city, "country": "CH"})
    made = [orders.create(db, staff, {"template": template.object_id, "party": p.object_id, "title": t})
            for p, t in ((person, f"Kran{tag}"), (person, None), (person, None), (other, None))]
    db.flush()
    return SimpleNamespace(db=db, tag=tag, staff=staff, firm=firm, person=person, other=other,
                           mine=[o.object_id for o in made[:3]], foreign=made[3].object_id)


def _orders(c, q, **kw):
    return [o.object_id for o in orders.listing(c.db, q, **kw)]


def _people(c, q, **kw):
    return [u.object_id for u in people.search(c.db, q, **kw)]


def test_ein_auftrag_ueber_person_firma_titel_und_nummer(case):
    c = case
    for q in (f"muster{c.tag}", f"Max Muster{c.tag}", c.firm.company_name, f"ort{c.tag}"):
        assert sorted(_orders(c, q)) == sorted(c.mine), q
        assert c.person.object_id in _people(c, q), q
    assert _orders(c, f"Kran{c.tag}") == c.mine[:1]
    assert _orders(c, str(c.mine[1])) == [c.mine[1]]
    assert _orders(c, f"nichts{c.tag}") == []


def test_die_zweite_seite_wiederholt_keine_zeile(case):
    """Zwei Anschriften im gesuchten Ort – mit einem Join stünde jeder Auftrag zweimal da."""
    c = case
    pages = [_orders(c, f"ort{c.tag}", limit=2, offset=at) for at in (0, 2, 4)]
    assert pages == [c.mine[:0:-1], c.mine[:1], []]


@pytest.mark.parametrize("q", ["079 123 45 67", "+41791234567", "0041 79 123 4", "123 45 67", "+41 (0)79 123 45 67", "079/123.45-67"])
def test_beim_telefon_zaehlen_nur_die_ziffern(case, q):
    c = case
    assert c.person.object_id in _people(c, q, limit=1000) and c.other.object_id not in _people(c, q, limit=1000)
    assert set(c.mine) <= set(_orders(c, q)) and c.foreign not in _orders(c, q)


def test_was_kein_telefon_ist():
    """Unter sechs Ziffern im Kern meint die Eingabe eine Objektnummer; Text mit Ziffern ist Text."""
    for q in ("00787", "0079123", "12345", "", "Halle 1234567", "CHE-109.322.551"):
        assert people.phone_core(q) == "", q
    assert people.phone_core("0791234") == "791234"


def test_fuenf_ziffern_finden_keine_fremde_nummer(case):
    c = case
    c.person.phone, c.person.email = "+41 79 007 87 11", f"a{c.tag}@x.ch"
    c.db.flush()
    assert c.person.object_id not in _people(c, "00787", limit=1000)


def test_eine_geloeschte_anschrift_zaehlt_nicht(case):
    c = case
    c.db.query(Address).filter(Address.owner_id == c.person.id).update({"is_active": False})
    c.db.flush()
    assert _people(c, f"ort{c.tag}") == [] and _orders(c, f"ort{c.tag}") == []


def test_wer_so_heisst_steht_vor_dem_ort(db):
    """Neun Personen in «Wil…» und ein Wilhelm, älter als alle: er ist unter acht Treffern dabei, und zwar zuerst."""
    town = f"Wil{uuid.uuid4().hex[:6]}"
    wilhelm = new_person(db, first_name=f"{town}helm", last_name="Z")
    for _ in range(9):
        address_book.add(db, new_person(db), {"account": "private", "street1": "Weg 1", "zip": "9500", "city": town, "country": "CH"})
    db.flush()
    found = [u.object_id for u in people.search(db, town, limit=8)]
    assert found[0] == wilhelm.object_id and len(found) == 8


def test_wer_im_titel_steht_kommt_vor_den_personen(case):
    """Acht jüngere Aufträge von Leuten im Ort verdrängen den nicht, der selbst so heisst – die Referenz zeigt nur acht."""
    c = case
    template = c.db.query(Template).order_by(Template.id.desc()).first()
    named = orders.create(c.db, c.staff, {"template": template.object_id, "party": c.other.object_id, "title": f"Halle ort{c.tag}"})
    for _ in range(8):
        orders.create(c.db, c.staff, {"template": template.object_id, "party": c.person.object_id})
    assert _orders(c, f"ort{c.tag}", limit=8)[0] == named.object_id
    assert named.object_id in record_labels.numbers(c.db, f"ort{c.tag}")


def test_prozent_und_unterstrich_sind_gewoehnliche_zeichen(case):
    c = case
    c.person.last_name = f"Mu_ster%{c.tag}"
    c.db.flush()
    assert _people(c, f"mu_ster%{c.tag}") == [c.person.object_id]
    assert _people(c, f"m%{c.tag}") == [] == _orders(c, f"m%{c.tag}")
    assert _people(c, f"mu_ster_{c.tag}") == []


def test_die_ki_findet_denselben_auftrag_wie_der_feed(case):
    c = case
    q = f"Max Muster{c.tag}"
    text = ai_tools.find(c.db, c.staff, q)
    assert all(str(o) in text for o in _orders(c, q))
    assert set(c.mine) <= set(record_labels.numbers(c.db, q))


def test_ohne_eingabe_kommen_alle(case):
    c = case
    assert _orders(c, "  ", limit=1) == [c.db.query(Order.object_id).order_by(Order.id.desc()).limit(1).scalar()]
