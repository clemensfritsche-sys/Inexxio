"""Entscheide des Inhabers vom 20.12.2026 am Auftrag – je Regel ein Test mit Gegenprobe.

1. **Der Name gehört zur Fassung**: frei vor der ersten Fassung, danach nur mit einer neuen; die
   Vorlage heisst wie ihre jüngste, ein Auftrag wie **seine** Fassung.
2. **Eine Fassung heisst «Nummer-Strich»** – auch in der Suche.
3. **Die Einheit einer Position** ist eine aus der festen Liste (``money.UNITS``); leer = «Stk».
4. **Für die Firma oder privat** steht am Auftrag; fest ab dem ersten Papier, nie still umgestellt.
5. **Der Knopf** heisst vor der ersten Rechnung «Vorauszahlung erfassen».
"""

from __future__ import annotations

import importlib.util
import pathlib

import pytest
from sqlalchemy import text

from app.domain import money
from app.domain.errors import Conflict, Invalid
from app.services import address_book, offers, orders, record_labels, templates
from app.services import money as beleg
from app.services.objects import version_nr
from tests.factories import party
from tests import test_geld
from tests.test_geld import line, make_order

#: Die Fixtures von ``test_geld`` (das Haus, eine handelnde Admin-Person).
db, staff = test_geld.db, test_geld.staff

AT_END = {"billing": "at_end"}
OFFER = {"billing": "offer"}


# ---------------------------------------------------------------------------
# 1 + 2 · Der Name gehört zur Fassung, «Nummer-Strich»
# ---------------------------------------------------------------------------

def test_the_name_is_free_until_the_first_version_then_only_a_new_version_changes_it(db, staff):
    """Vor der ersten Fassung ändert PATCH den Namen; danach weist es ab (Feld ``name``), und eine
    neue Fassung trägt den neuen. Gegenprobe: ohne Fassung kein Satz."""
    tpl = templates.create(db, staff, "Service Regie")
    assert templates.name_problem(db, tpl) is None
    templates.update(db, tpl, {"name": "Service Regie Kran"})
    assert templates.name_of(db, tpl) == "Service Regie Kran"
    one = templates.release(db, staff, tpl, AT_END, "Erste Fassung")
    assert one.name == "Service Regie Kran" and tpl.name is None      # der Name steht nur einmal
    with pytest.raises(Invalid) as exc:
        templates.update(db, tpl, {"name": "Anders"})
    assert exc.value.field == "name" and "neue Fassung" in exc.value.detail
    two = templates.release(db, staff, tpl, AT_END, "Neuer Name", name="Service Regie Halle")
    assert (one.name, two.name) == ("Service Regie Kran", "Service Regie Halle")
    assert templates.name_of(db, tpl) == "Service Regie Halle"
    three = templates.release(db, staff, tpl, OFFER, "Nur Inhalt")      # leer = der bisherige
    assert three.name == "Service Regie Halle"


def test_version_unchanged_is_refused(db, staff):
    """Keine Fassung ohne Änderung (R1 Korrekturen): gleicher Inhalt und gleicher Name → 422 am Feld
    ``content`` mit «Nichts geändert»; nur der Name anders → geht durch; nur der Inhalt anders → geht durch.
    Gegenprobe: die erste Fassung kennt keine Vorgängerin."""
    tpl = templates.create(db, staff, "Service")
    templates.release(db, staff, tpl, AT_END, "Erste")
    with pytest.raises(Invalid) as exc:
        templates.release(db, staff, tpl, AT_END, "Gleich")
    assert exc.value.field == "content" and "Nichts geändert – Fassung 1 gilt schon so." == exc.value.detail
    with pytest.raises(Invalid):
        templates.release(db, staff, tpl, {"billing": "at_end", "steps": []}, "Gleich, nur anders geschrieben",
                          name="Service")
    assert templates.release(db, staff, tpl, AT_END, "Neuer Name", name="Service Kran").n == 2
    assert templates.release(db, staff, tpl, OFFER, "Neuer Inhalt").n == 3


def test_an_order_is_named_after_its_own_version(db, staff):
    """Ein Auftrag nach -1 behält den Namen von -1, auch wenn -2 anders heisst; die Vorlage selbst
    heisst wie die jüngste (auch als Referenz, ``record_labels``)."""
    from app.routers.orders import view
    tpl = templates.create(db, staff, "Alt")
    templates.release(db, staff, tpl, AT_END, "Erste")
    cust = party(db, "Kunde")
    old = orders.create(db, staff, {"template": tpl.object_id, "party": cust.object_id})
    templates.release(db, staff, tpl, AT_END, "Umbenannt", name="Neu")
    out = view(db, old)
    assert out.template.name == "Alt" and out.version_nr == version_nr(tpl.object_id, 1)
    assert record_labels.labels(db, [tpl.object_id])[tpl.object_id].name == "Neu"


def test_a_version_number_finds_its_template(db, staff):
    """«100000202-2» in der Suche findet die Vorlage 100000202 – und ihren Namen der Fassung."""
    tpl = templates.create(db, staff, "Rechnung Test 1")
    templates.release(db, staff, tpl, AT_END, "Erste")
    nr = version_nr(tpl.object_id, 1)
    assert [t.object_id for t in templates.listing(db, nr)] == [tpl.object_id]
    assert [t.object_id for t in templates.listing(db, "Rechnung Test")] == [tpl.object_id]
    assert templates.listing(db, "gibt es nicht") == []


# ---------------------------------------------------------------------------
# 3 · Die Einheit
# ---------------------------------------------------------------------------

def test_a_unit_is_one_of_the_list_empty_is_a_piece(db, staff):
    """Leer → «Stk»; «m²» geht; «Stück» (Freitext) wird abgewiesen mit den erlaubten, am Feld."""
    order = make_order(db, staff)
    assert beleg.add_line(db, order.object_id, line()).unit == "Stk"
    assert beleg.add_line(db, order.object_id, line(unit="m²")).unit == "m²"
    with pytest.raises(Invalid) as exc:
        beleg.add_line(db, order.object_id, line(unit="Stück"))
    assert exc.value.field == "unit" and "Pauschal" in exc.value.detail
    assert {u.code for u in money.UNITS.values()} >= {"H87", "HUR", "LS"}


def test_the_migration_maps_old_units_onto_the_list(db):
    """Migration 220: gängige Schreibweisen → die Liste, leer und Unbekanntes → «Stk»."""
    path = pathlib.Path(__file__).resolve().parents[1] / "alembic" / "versions" / "220_name_einheit_besteller.py"
    spec = importlib.util.spec_from_file_location("m220", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    raw = ["Stück", "St.", "pce", "Std", "Stunden", "psch", "pauschal", "m2", "", None, "Rolle"]
    got = db.execute(text(f"SELECT {mod._unit_case()} FROM unnest(CAST(:r AS text[])) AS t(unit)"),
                     {"r": raw}).scalars().all()
    assert got == ["Stk", "Stk", "Stk", "h", "h", "Pauschal", "Pauschal", "m²", "Stk", "Stk", "Stk"]
    assert set(got) <= set(money.UNITS)


# ---------------------------------------------------------------------------
# 4 · Für die Firma oder privat
# ---------------------------------------------------------------------------

def test_with_a_firm_the_order_bills_the_firm_or_the_person_as_chosen(db, staff):
    """Vorbelegt «Firma»; «privat» schickt die Rechnung an die Person (privates Konto). Gegenprobe:
    ohne Firma gibt es die Wahl nicht."""
    tpl = templates.create(db, staff, "Regie")
    templates.release(db, staff, tpl, AT_END, "Erste")
    cust = party(db, "Muster")
    address_book.add(db, cust, {"account": "private", "street1": "Dorfweg 1", "zip": "9450",
                                "city": "Altstätten", "country": "CH"})
    order = orders.create(db, staff, {"template": tpl.object_id, "party": cust.object_id})
    assert order.business is True and beleg.billing(db, order)["business"] is True
    orders.update(db, order, {"business": False})
    bill = beleg.billing(db, order)
    assert bill["business"] is False and "Dorfweg 1" in bill["address"]
    alone = party(db, "Privat", firm=False)
    solo = orders.create(db, staff, {"template": tpl.object_id, "party": alone.object_id})
    assert solo.business is False and "keiner fremden Firma" in beleg.buyer_problem(db, solo)
    with pytest.raises(Invalid) as exc:
        orders.update(db, solo, {"business": True})
    assert exc.value.field == "business"


def test_our_own_company_never_orders_its_staff_orders_privately(db, staff):
    """Wer bei uns angestellt ist (seine Firma ist eine unserer Gesellschaften), bestellt privat:
    vorbelegt «privat», keine Firma am Auftrag, «Firma» abgewiesen – eine Gesellschaft stellt
    sich keine Rechnung (Chrome-Befund B11)."""
    tpl = templates.create(db, staff, "Regie")
    templates.release(db, staff, tpl, AT_END, "Erste")
    worker = party(db, "Haus", own=True, role="employee")
    order = orders.create(db, staff, {"template": tpl.object_id, "party": worker.object_id})
    assert order.business is False and beleg.firm_of(db, order) is None
    assert beleg.billing(db, order)["business"] is False
    with pytest.raises(Invalid) as exc:
        orders.update(db, order, {"business": True})
    assert exc.value.field == "business"


def test_the_choice_is_fixed_once_a_paper_is_released(db, staff):
    """Nach der Offerte: abgewiesen (409 ``issued``) – vorher ging es. Gegenprobe: dasselbe vor der
    Offerte geht durch."""
    order = make_order(db, staff, content=OFFER)
    beleg.add_line(db, order.object_id, line())
    assert beleg.buyer_problem(db, order) is None
    offers.release(db, staff, order.object_id, None)
    assert "Papier" in beleg.buyer_problem(db, order)
    with pytest.raises(Conflict) as exc:
        orders.update(db, order, {"business": False})
    assert exc.value.code == "issued"


def test_a_switch_that_would_break_a_tax_code_is_refused_never_corrected(db, staff):
    """Firma im Ausland, Dienstleistung mit Reverse Charge: «privat» ginge nur mit «nicht im Inland
    steuerbar» – abgewiesen mit der Position, der Code bleibt. Gegenprobe: ohne Position geht es."""
    cust = party(db, "Ausland", country="DE")
    address_book.add(db, cust, {"account": "private", "street1": "Ring 3", "zip": "80331",
                                "city": "München", "country": "DE"})
    order = make_order(db, staff, customer=cust)
    ln = beleg.add_line(db, order.object_id, line(text="Fernwartung"))
    assert ln.tax_code == "reverse" and beleg.billing(db, order)["business"]
    with pytest.raises(Invalid) as exc:
        orders.update(db, order, {"business": False})
    assert exc.value.field == "business" and "Fernwartung" in exc.value.detail
    assert order.business is True and ln.tax_code == "reverse"
    beleg.drop_line(db, order.object_id, ln.id)
    orders.update(db, order, {"business": False})
    assert order.business is False


# ---------------------------------------------------------------------------
# 5 · Der Knopf
# ---------------------------------------------------------------------------

def test_the_pay_button_says_prepayment_before_the_first_invoice(db, staff):
    """Vor jeder Rechnung «Vorauszahlung erfassen», danach «Zahlung erfassen»."""
    assert money.pay_word(False) == "Vorauszahlung erfassen"
    assert money.pay_word(True) == "Zahlung erfassen"
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line())
    assert beleg.view(db, order.object_id, staff)["pay_word"] == "Vorauszahlung erfassen"
