"""►►► **E5 Runde 2 G – Ort der Leistung, Steuercodes, Ausfuhrnachweis, Quittung** (Soll
``docs/konzept/neubau/mwst-ort-und-codes.md``, Entscheide H1–H3). ◄◄◄

Die Entscheidungstabelle selbst prüft das MWST-Soll (``money_cases``, Art ``ort_der_leistung``) rein; hier
dasselbe am Auftrag: Positionsart und Ort der Arbeit, die Pflichtwahl der Montage, die Halte mit Aufgabe
``money-register``, der Ausfuhrnachweis als Feld und Aufgabe (ohne Altersfilter – Befund 3), die Pflichtzeile
der Quittung, die neue Fassung der AGB als Aufgabe. Je Regel die Gegenprobe."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.core import clock
from app.core.actor import act
from app.domain import vat_place
from app.domain.errors import Conflict, Invalid
from app.models import CompanySettings, Document
from app.schemas.money import LinePatch, ServiceIn
from app.services import documents, invoices, legal, offers, payments, place, sites, tasks
from app.services import money as beleg
from tests.factories import document, house, new_person, party
from tests.runner import session
from tests.test_geld import line, make_order

D = Decimal


@pytest.fixture
def db():
    s = session()
    house(s)
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture
def staff(db):
    who = new_person(db, "admin", first_name="Clemens", last_name="Fritsche")
    act(db, "person", who.object_id, "test")
    return who


def _customer(db, country: str, zip_code: str, *, firm: bool = True, vat: str | None = None):
    who = party(db, "Kunde", country=country, zip_code=zip_code, firm=firm)
    if vat:
        db.query(CompanySettings).filter(CompanySettings.object_id == who.company_object_id).one().vat_number = vat
        db.flush()
    return who


def _order(db, staff, country="DE", zip_code="78462", *, firm=True, vat="DE123456789", lines=()):
    order = make_order(db, staff, customer=_customer(db, country, zip_code, firm=firm, vat=vat))
    # Seit E5b-1 bekäme ein Kunde in DE/AT den Beleg in EUR (W1); der Ort der Leistung hängt nicht an der
    # Währung – diese Fälle rechnen in CHF wie zuvor (W2: die Wahl bis zum ersten Papier).
    beleg.set_currency(db, order.object_id, "CHF")
    for ln in lines:
        beleg.add_line(db, order.object_id, ln)
    return order


def _goods(**kw):
    return line(kind="goods", text="Schwenkkran", quantity="1", price="8000.00", **kw)


def _site(**kw):
    return line(kind="work", work_place="site", text="Montage", quantity="8", price="120.00", **kw)


def _codes(db, order):
    return [ln.tax_code for ln in beleg.lines_of(db, beleg.voucher_of(db, order))]


def _tasks(db, prefix):
    return [t for t in tasks.collect(db) if t.key.startswith(prefix)]


# ---------------------------------------------------------------------------
# Positionsart und Ort der Arbeit
# ---------------------------------------------------------------------------

def test_work_inland_needs_no_place_and_only_work_has_one(db, staff):
    """Im Inland ist «Arbeit» ohne Ort richtig (R1 Korrekturen): kein Halt, Inlandsätze. Ein Ort an einer Ware
    ist abgewiesen am Feld ``work_place``. Gegenprobe: mit Ort geht es; wird die Arbeit zur Planung
    (``service``), fällt der Ort weg."""
    order = make_order(db, staff)
    ln = beleg.add_line(db, order.object_id, line(kind="work"))
    assert ln.tax_code == "normal" and ln.work_place is None
    view = beleg.view(db, order.object_id, staff)
    assert view["place_halt"] is None and not view["abroad"] and view["lines"][0]["problem"] is None
    with pytest.raises(Invalid) as e:
        beleg.add_line(db, order.object_id, line(kind="goods", work_place="site"))
    assert e.value.field == "work_place"
    beleg.change_line(db, order.object_id, ln.id, LinePatch(work_place="workshop"))
    assert ln.work_place == "workshop"
    beleg.change_line(db, order.object_id, ln.id, LinePatch(kind="service"))
    assert ln.work_place is None


def test_work_abroad_without_answer_halts_at_its_field(db, staff):
    """Mit Bezug zum Ausland hält eine Arbeit ohne Antwort auf «Wo und woran?»: die Ansicht fragt
    (``abroad``), die Position nennt den Satz, «Rechnung stellen» ist gesperrt, und ein Papier über einen anderen
    Weg wird am Feld ``lines.0.work_place`` abgewiesen. Gegenprobe: mit der Antwort «beim Kunden» geht es."""
    order = _order(db, staff, lines=[line(kind="work", text="Prüfung", quantity="1", price="900.00")])
    view = beleg.view(db, order.object_id, staff)
    assert view["abroad"] and view["place_halt"] == vat_place.NEED_WHERE and not view["may_issue"]
    assert view["lines"][0]["problem"] == vat_place.NEED_WHERE
    with pytest.raises(Invalid) as e:
        beleg.assert_place(db, order, beleg.voucher_of(db, order))
    assert e.value.field == "lines.0.work_place"
    ln = beleg.lines_of(db, beleg.voucher_of(db, order))[0]
    beleg.change_line(db, order.object_id, ln.id, LinePatch(work_place="site"))
    view = beleg.view(db, order.object_id, staff)
    assert view["place_halt"] is None and _codes(db, order) == ["abroad"]


def test_every_paper_refuses_at_the_line_that_asks_where(db, staff):
    """R1-Prüfung 6: der Halt «Wo und woran?» kommt bei **jedem** Papier am Feld ``lines.0.work_place`` an –
    Rechnung (auch Schluss), Offerte, Anzahlung, Teil, Quittung einer Vorauszahlung, Stornogebühr (EINE Regel,
    ``money.halt_field`` über ``invoices.common_field`` bzw. ``assert_place``). Gegenprobe: ein anderer Halt
    (Montage) behält das Feld der Eingabe bzw. des Auftrags."""
    from app.schemas.money import CancelIn, FeeIn, PartIn
    from app.services import credits
    order = _order(db, staff, lines=[line(kind="work", text="Prüfung", quantity="1", price="900.00")])
    nr, v = order.object_id, beleg.voucher_of(db, order)
    tries = {
        "Rechnung": lambda: invoices.preview(db, nr, ServiceIn()),
        "Offerte": lambda: offers.preview(db, nr, None),
        "Anzahlung": lambda: invoices.part_preview(db, nr, "deposit", PartIn(percent=30)),
        "Teil": lambda: invoices.part_preview(db, nr, "partial", PartIn(percent=30)),
        "Quittung": lambda: payments.record(db, staff, v, day=clock.today(), amount=Decimal("100.00"),
                                            method="bank"),
        "Stornogebühr": lambda: credits.cancel_preview(db, staff, nr, CancelIn(
            reason="Kunde tritt zurück", fee=FeeIn(net="100.00", kind="remuneration"))),
    }
    for what, go in tries.items():
        with pytest.raises(Invalid) as e:
            go()
        assert (what, e.value.field, str(e.value)) == (what, "lines.0.work_place", vat_place.NEED_WHERE)
    ln = beleg.lines_of(db, v)[0]
    beleg.change_line(db, nr, ln.id, LinePatch(work_place="site"))
    beleg.add_line(db, nr, _goods())
    with pytest.raises(Invalid) as e:
        payments.record(db, staff, v, day=clock.today(), amount=Decimal("100.00"), method="bank")
    assert e.value.field == "amount" and str(e.value) == vat_place.NEED_ASSEMBLY


def test_the_database_holds_a_place_only_at_work(db, staff):
    """Der Check der Datenbank (Migration 226): ein Ort nur bei ``work``, eine Arbeit ohne Ort geht (die alte
    Regel aus 225 hätte sie abgewiesen – Gegenprobe der Lockerung). Bug-Form: Ware mit Ort → abgewiesen."""
    order = make_order(db, staff)
    ln = beleg.add_line(db, order.object_id, line(kind="work", work_place="site"))
    with db.begin_nested():
        db.execute(text("UPDATE voucher_lines SET work_place = NULL WHERE id = :i"), {"i": ln.id})
    with pytest.raises(Exception):
        with db.begin_nested():
            db.execute(text("UPDATE voucher_lines SET kind = 'goods', work_place = 'site' WHERE id = :i"),
                       {"i": ln.id})


def test_buesingen_and_liechtenstein_are_inland(db, staff):
    """Ware nach Büsingen (DE 78266) und nach LI: Inlandsätze. Gegenprobe: DE 78462 (Konstanz) ist Ausfuhr."""
    assert _codes(db, _order(db, staff, "DE", "78266", lines=[_goods()])) == ["normal"]
    assert _codes(db, _order(db, staff, "LI", "9490", lines=[_goods()])) == ["normal"]
    assert _codes(db, _order(db, staff, "DE", "78462", lines=[_goods()])) == ["export"]


# ---------------------------------------------------------------------------
# Montage im Ausland – Pflichtwahl ohne Vorgabe
# ---------------------------------------------------------------------------

def test_assembly_abroad_is_a_choice_without_default_for_the_whole_order(db, staff):
    """Ware und Montage beim Kunden in DE: ohne Wahl hält jedes Papier an (Satz der Pflichtwahl), die Ansicht
    zeigt die Wahl. «nur aufstellen» → Ausfuhr für alle; «eingebaut» → Lieferung im Ausland für alle, auf dem
    Papier «Steuerschuldnerschaft des Leistungsempfängers». Gegenprobe: in CH gibt es keine Wahl."""
    order = _order(db, staff, lines=[_goods(), _site()])
    beleg.set_ownership(db, order.object_id, "party")
    view = beleg.view(db, order.object_id, staff)
    assert view["needs_assembly"] and view["place_halt"] == vat_place.NEED_ASSEMBLY and not view["may_issue"]
    with pytest.raises(Invalid) as e:
        offers.preview(db, order.object_id, None)
    assert "Montage im Ausland" in e.value.detail
    beleg.set_abroad(db, order.object_id, incoterm="DAP", incoterm_place="Konstanz", assembly="attach")
    assert _codes(db, order) == ["export", "export"]
    beleg.set_abroad(db, order.object_id, incoterm="DAP", incoterm_place="Konstanz", assembly="install")
    assert _codes(db, order) == ["abroad", "abroad"]
    html = invoices.preview(db, order.object_id, ServiceIn())["html"]
    assert vat_place.NOTE_SHIFT in html and "Art. 7 Abs. 1 Bst. a MWSTG" in html and "DAP Konstanz" in html
    home = _order(db, staff, "CH", "9450", lines=[_goods(), _site()])
    assert not beleg.view(db, home.object_id, staff)["needs_assembly"]


def test_a_wrong_assembly_or_incoterm_is_refused_at_its_field(db, staff):
    """Eine unbekannte Klausel bzw. Wahl der Montage wird abgewiesen, am Feld – nie umgedeutet."""
    order = _order(db, staff, lines=[_goods()])
    with pytest.raises(Invalid) as e:
        beleg.set_abroad(db, order.object_id, incoterm="XXX", incoterm_place=None, assembly=None)
    assert e.value.field == "incoterm"
    with pytest.raises(Invalid) as e:
        beleg.set_abroad(db, order.object_id, incoterm=None, incoterm_place=None, assembly="weld")
    assert e.value.field == "assembly"


# ---------------------------------------------------------------------------
# Halt «Registrierung DE/AT nötig» – Aufgabe money-register (Admin)
# ---------------------------------------------------------------------------

def test_a_private_customer_in_de_with_work_on_site_halts_with_a_task_for_the_admin(db, staff):
    """Privatkunde in DE, Arbeit beim Kunden: kein Papier, Aufgabe ``money-register`` am Auftrag, nur Admin.
    Gegenprobe: dieselbe Arbeit an eine Firma geht (Lieferung im Ausland), keine Aufgabe."""
    order = _order(db, staff, firm=False, vat=None, lines=[_site()])
    view = beleg.view(db, order.object_id, staff)
    assert "Registrierung DE nötig" in view["place_halt"] and not view["may_issue"]
    found = [t for t in _tasks(db, "money-register:") if t.object_id == order.object_id]
    assert len(found) == 1 and found[0].rule == "admin" and found[0].part == place.PART
    firm = _order(db, staff, lines=[_site()])
    assert beleg.view(db, firm.object_id, staff)["place_halt"] is None
    assert not [t for t in _tasks(db, "money-register:") if t.object_id == firm.object_id]


def test_ddp_with_goods_to_de_halts_and_dap_does_not(db, staff):
    """DDP mit Ware nach DE: Halt «DAP statt DDP» und Aufgabe. Gegenprobe: DAP geht, die Aufgabe ist weg."""
    order = _order(db, staff, lines=[_goods()])
    beleg.set_abroad(db, order.object_id, incoterm="DDP", incoterm_place="Konstanz", assembly=None)
    assert "DAP statt DDP" in beleg.view(db, order.object_id, staff)["place_halt"]
    assert [t for t in _tasks(db, "money-register:") if t.object_id == order.object_id]
    beleg.set_abroad(db, order.object_id, incoterm="DAP", incoterm_place="Konstanz", assembly=None)
    assert beleg.view(db, order.object_id, staff)["place_halt"] is None
    assert not [t for t in _tasks(db, "money-register:") if t.object_id == order.object_id]


def test_an_austrian_business_needs_its_uid(db, staff):
    """Dienstleistung an ein Unternehmen in AT ohne UID: Halt am Feld ``uid``. Gegenprobe: mit UID geht es."""
    order = _order(db, staff, "AT", "6900", vat=None, lines=[line()])
    assert beleg.view(db, order.object_id, staff)["place_halt"] == vat_place.NEED_UID
    ok = _order(db, staff, "AT", "6900", vat="ATU12345678", lines=[line()])
    assert beleg.view(db, ok.object_id, staff)["place_halt"] is None and _codes(db, ok) == ["reverse"]


# ---------------------------------------------------------------------------
# Ausfuhrnachweis – Feld und Aufgabe, ohne Altersfilter (Befund 3)
# ---------------------------------------------------------------------------

def _exported(db, staff, **kw):
    order = _order(db, staff, lines=[_goods()], **kw)
    beleg.set_ownership(db, order.object_id, "party")
    invoices.release(db, staff, order.object_id, ServiceIn())
    return order


def test_an_export_invoice_asks_for_the_proof_until_it_is_filed(db, staff, monkeypatch):
    """Rechnung mit Ausfuhr → Aufgabe ``money-export-proof`` («Büro»), der Hinweis «8.1 % im Hundert»; auch
    nach 200 Tagen steht sie da (Befund 3: eine Aufgabe verschwindet nie still). Ein Dokument im Feld
    «Ausfuhrnachweis» erledigt sie. Gegenprobe: eine Rechnung im Inland fragt nicht."""
    order = _exported(db, staff)
    key = f"money-export-proof:{order.object_id}"
    view = beleg.view(db, order.object_id, staff)
    assert view["export_proof_open"] and any("8.1 % im Hundert" in h for h in view["place_hints"])
    assert [t.competence for t in _tasks(db, key)] == ["Büro"]
    later = clock.today() + timedelta(days=200)
    monkeypatch.setattr(clock, "today", lambda: later)
    assert _tasks(db, key)
    monkeypatch.undo()
    from app.services import fields
    fields.apply(db, actor=staff, doc=document(db), object_id=order.object_id, part=None,
                 field=place.EXPORT_PROOF)
    assert not _tasks(db, key) and not beleg.view(db, order.object_id, staff)["export_proof_open"]
    home = _order(db, staff, "CH", "9450", lines=[_goods()])
    beleg.set_ownership(db, home.object_id, "party")
    invoices.release(db, staff, home.object_id, ServiceIn())
    assert not _tasks(db, f"money-export-proof:{home.object_id}")


def test_the_proof_belongs_to_an_order(db, staff):
    """Das Feld «Ausfuhrnachweis» nur an einem Auftrag – an einer Person abgewiesen."""
    with pytest.raises(Exception):
        from app.services import fields
        fields.apply(db, actor=staff, doc=document(db), object_id=staff.object_id, part=None,
                     field=place.EXPORT_PROOF)


def test_exw_and_workshop_work_carry_their_hints(db, staff):
    """EXW: «Kopie der Ausfuhrverfügung anfordern»; Arbeit bei INEXXIO mit Ausfuhr: die 48-h-Regel.
    Gegenprobe: DAP ohne Arbeit bei INEXXIO nennt keins von beiden."""
    order = _order(db, staff, lines=[line(kind="work", work_place="workshop")])
    beleg.set_abroad(db, order.object_id, incoterm="EXW", incoterm_place="St. Margrethen", assembly=None)
    hints = beleg.view(db, order.object_id, staff)["place_hints"]
    assert vat_place.HINT_EXW in hints and vat_place.HINT_48H in hints
    other = _order(db, staff, lines=[_goods()])
    beleg.set_abroad(db, other.object_id, incoterm="DAP", incoterm_place="Konstanz", assembly=None)
    hints = beleg.view(db, other.object_id, staff)["place_hints"]
    assert vat_place.HINT_EXW not in hints and vat_place.HINT_48H not in hints


# ---------------------------------------------------------------------------
# Quittung – Pflichtzeile «Für» und der rote Faden um die Offerte
# ---------------------------------------------------------------------------

def test_a_receipt_names_what_it_is_for_and_the_offer(db, staff):
    """Vorauszahlung nach einer Offerte: «Für: <erste Position> gemäss Offerte <Nr> vom <Datum>», die Offerte im
    roten Faden – der Titel des Auftrags nie (intern, B3). Mit Ausfuhr: keine Zeile MWST, der Pflichtsatz steht.
    Gegenprobe: ohne Offerte nur die Position."""
    order = _order(db, staff, lines=[_goods()])
    beleg.set_ownership(db, order.object_id, "party")
    offers.release(db, staff, order.object_id, None)
    v = beleg.voucher_of(db, order)
    for_line, offer_nr = payments.receipt_for(db, v)
    assert for_line.startswith("Schwenkkran gemäss Offerte ") and offer_nr and "Kran Halle 2" not in for_line
    payments.record(db, staff, v, day=clock.today(), amount=D("8000.00"), method="bank")
    doc = db.query(Document).filter(Document.art == payments.RECEIPT_ART).order_by(Document.id.desc()).first()
    html = documents.raw_of(db, doc).decode()
    assert f"Offerte {offer_nr}" in html and "gemäss Offerte" in html and "Kran Halle 2" not in html
    assert "darin MWST" not in html and "Steuerfreie Ausfuhr" in html
    bare = _order(db, staff, "CH", "9450", lines=[line()])
    first = beleg.lines_of(db, beleg.voucher_of(db, bare))[0].text
    assert payments.receipt_for(db, beleg.voucher_of(db, bare)) == (first, None)


# ---------------------------------------------------------------------------
# Die neue Fassung der AGB – eine Aufgabe für den Admin
# ---------------------------------------------------------------------------

def test_a_newer_template_becomes_a_task_for_the_admin(db, staff, monkeypatch):
    """Gilt eine neuere Vorlage als die AGB im Feld (ab 1.1.2027), steht die Aufgabe «Rechtstexte» an der
    Gesellschaft; «Aus Vorlage» erledigt sie. Gegenprobe: vor dem 1.1.2027 keine."""
    company = sites.find_operator(db)
    assert legal.outdated(db, company, "agb") is None
    monkeypatch.setattr(clock, "today", lambda: date(2027, 1, 2))
    assert legal.outdated(db, company, "agb") == date(2027, 1, 1)
    key = f"legal:{company.object_id}:agb:2027-01-01"
    assert [t.rule for t in tasks.collect(db) if t.key == key] == ["admin"]
    legal.from_template(db, company, "agb", staff)
    assert legal.outdated(db, company, "agb") is None


def test_an_issued_order_cannot_change_its_place(db, staff):
    """Nach der Rechnung ändern sich Lieferbedingung und Montage nicht mehr (409 ``issued``)."""
    order = _exported(db, staff)
    with pytest.raises(Conflict):
        beleg.set_abroad(db, order.object_id, incoterm="EXW", incoterm_place=None, assembly=None)
