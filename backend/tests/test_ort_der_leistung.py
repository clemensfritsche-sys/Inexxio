"""►►► **E5 Runde 2 G – Ort der Leistung, Steuercodes, Ausfuhrnachweis, Quittung** (Soll
``docs/konzept/neubau/mwst-ort-und-codes.md``, Entscheide H1–H3). ◄◄◄

Die Entscheidungstabelle selbst prüft das MWST-Soll (``money_cases``, Art ``ort_der_leistung``) rein; hier
dasselbe am Auftrag: Positionsart und Ort der Arbeit, die Pflichtwahl der Montage, die Halte mit Aufgabe
``money-register``, der Ausfuhrnachweis als Feld und Aufgabe (ohne Altersfilter – Befund 3), die Pflichtzeile
der Quittung, die neue Fassung der AGB als Aufgabe. Je Regel die Gegenprobe."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.core import clock
from app.core.actor import act
from app.domain import vat_place
from app.domain.errors import Conflict, Invalid
from app.models import CompanySettings, Document
from app.routers.admin import _company_response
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
    who = new_person(db, "admin", first_name="Rita", last_name="Beispiel")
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
    """Eine Ware – mit Zollangaben (E5b-2: ohne sie hält ein Papier mit Ausfuhr)."""
    kw = {"text": "Schwenkkran", "quantity": "1", "price": "8000.00", "hs_code": "8426.19", "origin": "CH", **kw}
    return line(kind="goods", **kw)


def _dap(db, order):
    """Die Lieferbedingung mit Ort – mit Ausfuhr Pflicht (E5b-2, A3)."""
    beleg.set_abroad(db, order.object_id, incoterm="DAP", incoterm_place="Konstanz", assembly=None)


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
    zeigt die Wahl (ohne «nur geliefert»). «dort nur aufgestellt» → Ausfuhr für alle; «fest verbunden» → Lieferung im Ausland für alle, auf dem
    Papier «Steuerschuldnerschaft des Leistungsempfängers». Gegenprobe: in CH gibt es keine Wahl."""
    order = _order(db, staff, lines=[_goods(), _site()])
    beleg.set_ownership(db, order.object_id, "party")
    view = beleg.view(db, order.object_id, staff)
    assert view["needs_assembly"] and view["place_halt"] == vat_place.NEED_ASSEMBLY and not view["may_issue"]
    assert view["assembly_choices"] == ["attach", "build", "install"]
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


def _mount(db, order, answer: str) -> None:
    beleg.set_abroad(db, order.object_id, incoterm="DAP", incoterm_place="Konstanz", assembly=answer)


def test_built_at_the_customer_halts_in_germany_and_says_what_works(db, staff):
    """Erst beim Kunden zusammengebaut, nicht fest verbunden: in DE kein Papier, auch an eine Firma; der Satz nennt
    den Weg, der Admin hat die Aufgabe. «dort nur aufgestellt» löst es."""
    order = _order(db, staff, lines=[_goods(), _site()])
    beleg.set_ownership(db, order.object_id, "party")
    _mount(db, order, "build")
    view = beleg.view(db, order.object_id, staff)
    assert view["place_halt"] == vat_place.REGISTER_BUILD.format(country="DE") and not view["may_issue"]
    assert "bei uns fertig bauen und probelaufen" in view["place_halt"]
    with pytest.raises(Invalid) as e:
        invoices.release(db, staff, order.object_id, ServiceIn())
    assert e.value.field == "assembly"
    key = f"money-register:{beleg.voucher_of(db, order).id}"
    assert _tasks(db, key)
    _mount(db, order, "attach")
    assert beleg.view(db, order.object_id, staff)["place_halt"] is None and not _tasks(db, key)


def test_assembly_inside_the_goods_price_is_asked_but_never_holds(db, staff):
    """Nur Ware nach DE: dieselbe Frage mit «nur geliefert» steht da, aber kein Papier wartet darauf (Postversand).
    Steckt die Montage im Preis, sagt es die Antwort – ohne eigene Position. In CH gibt es keine Frage."""
    order = _order(db, staff, lines=[_goods()])
    beleg.set_ownership(db, order.object_id, "party")
    _dap(db, order)
    view = beleg.view(db, order.object_id, staff)
    assert view["assembly_choices"] == ["deliver", "attach", "build", "install"]
    assert not view["needs_assembly"] and view["may_issue"] and _codes(db, order) == ["export"]
    assert not set(vat_place.HINT_TRAVEL.values()) & set(view["place_hints"])
    _mount(db, order, "deliver")
    assert _codes(db, order) == ["export"] and beleg.view(db, order.object_id, staff)["may_issue"]
    _mount(db, order, "install")
    assert _codes(db, order) == ["abroad"]
    assert vat_place.NOTE_SHIFT in invoices.preview(db, order.object_id, ServiceIn())["html"]
    _mount(db, order, "build")
    assert beleg.view(db, order.object_id, staff)["place_halt"] == vat_place.REGISTER_BUILD.format(country="DE")
    home = _order(db, staff, "CH", "9450", lines=[_goods()])
    assert beleg.view(db, home.object_id, staff)["assembly_choices"] == []


def test_a_fixed_installation_names_what_to_clear_first():
    """Fester Einbau in DE/AT: kein Halt, aber je Land eine Zeile (Bauabzug bzw. eigene Rechnung und UID, Landwirt)
    und eine für die Meldungen vor der Fahrt. Gegenprobe: nur aufgestellt nennt nur die Fahrt, nur geliefert nichts,
    ein anderes Land ebenso nichts davon."""
    rows = [("goods", None)]

    def of(country: str, answer: str, code: str) -> list[str]:
        p = vat_place.Place(delivery_country=country, business=True, uid="X", assembly=answer)
        return [h for h in vat_place.hints([code], p, rows)
                if h in (*vat_place.HINT_INSTALL.values(), *vat_place.HINT_TRAVEL.values())]
    de, at = vat_place.HINT_INSTALL["DE"], vat_place.HINT_INSTALL["AT"]
    assert "15 % Bauabzug" in de and "Freistellungsbescheinigung" in de and "Landwirt" in de
    assert "eigene Rechnung" in at and "UID" in at and "Landwirt" in at and "Bauabzug" not in at
    assert "A1" in vat_place.HINT_TRAVEL["AT"] and "ZKO" in vat_place.HINT_TRAVEL["AT"]
    assert of("DE", "install", "abroad") == [de, vat_place.HINT_TRAVEL["DE"]]
    assert of("AT", "install", "abroad") == [at, vat_place.HINT_TRAVEL["AT"]]
    assert of("DE", "attach", "export") == [vat_place.HINT_TRAVEL["DE"]]
    assert of("DE", "deliver", "export") == [] and of("FR", "install", "abroad") == []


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
    _dap(db, order)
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
    assert any("60 Tage nach der Ausfuhr" in h and "XML-Datei" in h for h in view["place_hints"])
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
    _dap(db, order)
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
    """Gilt eine neuere Vorlage als die AGB im Feld, steht die Aufgabe «Rechtstexte» an der
    Gesellschaft; «Aus Vorlage» erledigt sie. Gegenprobe: am Tag davor keine."""
    company = sites.find_operator(db)
    had, newer = legal.versions("agb")[-2:]
    doc = legal._file_template(db, company, "agb", legal.template("agb", had), had, None)
    documents.set_field(db, document_object_id=doc.object_id, object_id=company.object_id, part=None, field="company.agb")
    monkeypatch.setattr(clock, "today", lambda: newer - timedelta(days=1))
    assert legal.outdated(db, company, "agb") is None
    monkeypatch.setattr(clock, "today", lambda: newer)
    assert legal.outdated(db, company, "agb") == newer
    # Der Knopf an der Gesellschaft liest dieselbe Regel (``legal_updates``) – sonst fehlte er zur Aufgabe.
    assert _company_response(db, company).legal_updates == {"agb": newer}
    key = f"legal:{company.object_id}:agb:{newer}"
    assert [t.rule for t in tasks.collect(db) if t.key == key] == ["admin"]
    legal.from_template(db, company, "agb", staff)
    assert legal.outdated(db, company, "agb") is None
    assert _company_response(db, company).legal_updates == {}


def test_an_own_document_offers_the_template_without_a_task(db, staff):
    """Bug-Form: waren die AGB ein eigenes Dokument, fehlte der Knopf – die neue Vorlage liess sich nie übernehmen."""
    company = sites.find_operator(db)
    doc, _ = documents.file(db, raw=b"<p>Eigene AGB</p>", filename="AGB.html", mime="text/html", art="AGB",
                            name="Eigene AGB", source="compose", refs=[], actor=staff, facts={})
    documents.set_field(db, document_object_id=doc.object_id, object_id=company.object_id, part=None, field="company.agb")
    newest = legal.template("agb")[0]
    assert legal.outdated(db, company, "agb") is None
    assert _company_response(db, company).legal_updates.get("agb") == newest
    assert not [t for t in tasks.collect(db) if t.key.startswith(f"legal:{company.object_id}:agb")]
    legal.from_template(db, company, "agb", staff)
    assert "agb" not in _company_response(db, company).legal_updates


def test_an_issued_order_cannot_change_its_place(db, staff):
    """Nach der Rechnung ändern sich Lieferbedingung und Montage nicht mehr (409 ``issued``)."""
    order = _exported(db, staff)
    with pytest.raises(Conflict):
        beleg.set_abroad(db, order.object_id, incoterm="EXW", incoterm_place=None, assembly=None)


# ---------------------------------------------------------------------------
# E5b-2 «Zoll, Proforma, Ausfuhrnachweis» (Bau-Soll e5b-e6 §3)
# ---------------------------------------------------------------------------

def _muster(**kw):
    """Zwei Muster ohne Preis, Zollwert je Einheit 150.00 – die Proforma-Rechnung der Abnahme (300.00)."""
    kw = {"zero_reason": "muster", "customs_value": "150.00", **kw}
    return _goods(text="Muster Laufrolle", quantity="2", price="0", **kw)


def test_proforma_gets_the_proof_task(db, staff):
    """►► Abnahme E5b-2: zwei Muster nach DE ohne Preis → «Proforma stellen»; das Papier heisst
    «Proforma-Rechnung», zeigt je Position Zolltarif und Ursprung, «Wert für Zollzwecke 300.00» und den Satz «Ohne
    Berechnung …» – ohne «Zahlbar bis» und ohne Zahlteil; die Geldzeile ist ``export`` 0.00/0.00 (D6), danach steht
    die Aufgabe «Ausfuhrnachweis ablegen» und die Anforderung mit Nummer und Datum der Verfügung (A5), I28 hält.
    Gegenprobe (Bug-Form): die Abfrage ohne «oder 0» verliert die Proforma – die Aufgabe fehlt, I28 wird rot. ◄◄"""
    from app.domain import papers
    from app.services import requirements
    from tests import invariants
    order = _order(db, staff, lines=[_muster()])
    beleg.set_ownership(db, order.object_id, "party")
    _dap(db, order)
    view = beleg.view(db, order.object_id, staff)
    assert view["may_issue"], view["why"]
    assert (view["invoice_word"], view["invoice_lead"]) == (papers.PROFORMA_WORD, papers.PROFORMA_LEAD)
    event, doc = invoices.release(db, staff, order.object_id, ServiceIn())
    html = documents.raw_of(db, doc).decode()
    assert doc.art == papers.PROFORMA_WORD and doc.name.startswith(f"{papers.PROFORMA_WORD} ")
    assert papers.PROFORMA_TOTAL in html and "300.00" in html and "150.00" in html and "Ohne Berechnung" in html
    assert "Zolltarif 8426.19" in html and "Ursprung CH" in html and "Muster" in html
    assert "Zahlbar bis" not in html and "Zahlteil" not in html and "DAP Konstanz" in html
    from app.models import MoneyLine
    rows = db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id).all()
    assert [(r.tax_code, r.net, r.tax) for r in rows] == [("export", D("0.00"), D("0.00"))]
    key = f"money-export-proof:{order.object_id}"
    assert [t.competence for t in _tasks(db, key)] == ["Büro"]
    req = [r for r in requirements.open_for(db, staff) if r.key == f"{place.EXPORT_PROOF}:{order.object_id}"]
    assert len(req) == 1 and req[0].fields == ("Nummer der Veranlagungsverfügung", "Datum")
    [i28] = invariants.run(db, only={"I28"})
    assert i28.ok, i28.violations
    old = place._PROOF_SQL.replace("(l.net = 0\n        OR l.net >", "(l.net >")       # Bug-Form: ohne «oder 0»
    assert old != place._PROOF_SQL
    real = place._PROOF_SQL
    place._PROOF_SQL = old
    try:
        assert not _tasks(db, key)
        [i28] = invariants.run(db, only={"I28"})
        assert not i28.ok and str(order.object_id) in i28.violations[0]
    finally:
        place._PROOF_SQL = real


def test_customs_halt_only_with_export(db, staff):
    """►► A2: eine Ware mit Ausfuhr ohne Zolltarifnummer hält die Rechnung am Feld ``lines.0.hs_code`` mit dem
    Satz «Zolltarifnummer fehlt – 6 bis 8 Ziffern, z. B. 8306.29.»; dann der Ursprung (``lines.0.origin``), bei
    Preis 0 der Zollwert je Einheit (``lines.0.customs_value``); die Position nennt den Satz und ihr Feld.
    Gegenprobe: dieselbe Ware im Inland fragt nichts – die Rechnung geht ohne Zollangaben. ◄◄"""
    order = _order(db, staff, lines=[_goods(hs_code=None, origin=None)])
    beleg.set_ownership(db, order.object_id, "party")
    _dap(db, order)
    view = beleg.view(db, order.object_id, staff)
    assert not view["may_issue"] and view["lines"][0]["customs"]
    assert view["lines"][0]["problem_field"] == "hs_code" and "Zolltarifnummer fehlt" in view["lines"][0]["problem"]
    ln = beleg.lines_of(db, beleg.voucher_of(db, order))[0]
    for patch, field in ((None, "lines.0.hs_code"), (LinePatch(hs_code="842619"), "lines.0.origin"),
                         (LinePatch(origin="ch", price="0", zero_reason="muster"), "lines.0.customs_value")):
        if patch is not None:
            beleg.change_line(db, order.object_id, ln.id, patch)
        with pytest.raises(Invalid) as e:
            invoices.preview(db, order.object_id, ServiceIn())
        assert e.value.field == field
    assert str(e.value).startswith("Position 1 «Schwenkkran»: Zollwert je Einheit fehlt")
    assert ln.hs_code == "8426.19" and ln.origin == "CH"
    beleg.change_line(db, order.object_id, ln.id, LinePatch(customs_value="7500.00"))
    assert "Proforma-Rechnung" in invoices.preview(db, order.object_id, ServiceIn())["html"]
    home = _order(db, staff, "CH", "9450", lines=[_goods(hs_code=None, origin=None)])
    beleg.set_ownership(db, home.object_id, "party")
    view = beleg.view(db, home.object_id, staff)
    assert view["may_issue"] and not view["lines"][0]["customs"] and view["incoterm_need"] is None
    html = invoices.preview(db, home.object_id, ServiceIn())["html"]
    assert "Zolltarif" not in html


def test_discount_to_zero_is_no_proforma(db, staff):
    """►► A4: eine Ausfuhr, die erst ein Abzug auf 0 bringt, wird keine Proforma mit «Wert für Zollzwecke» 0.00 –
    sie hält am Preis des Abzugs (``lines.1.price``). Gegenprobe: ein Abzug, der nicht auf 0 bringt, hält nicht;
    die Ware mit Preis 0 und Zollwert ist die Proforma. ◄◄"""
    order = _order(db, staff, lines=[_goods(), _goods(text="Rabatt", price="-8000.00")])
    beleg.set_ownership(db, order.object_id, "party")
    _dap(db, order)
    with pytest.raises(Invalid) as e:
        invoices.preview(db, order.object_id, ServiceIn())
    assert e.value.field == "lines.1.price" and "Abzug" in str(e.value)
    assert not beleg.view(db, order.object_id, staff)["may_issue"]
    rabatt = beleg.lines_of(db, beleg.voucher_of(db, order))[1]
    beleg.change_line(db, order.object_id, rabatt.id, LinePatch(price="-1000.00"))
    assert "Proforma" not in invoices.preview(db, order.object_id, ServiceIn())["html"]


def test_export_needs_an_incoterm_with_its_place_on_every_paper(db, staff):
    """A3: mit Ausfuhr ist die Lieferbedingung samt Ort Pflicht – Rechnung und Offerte halten am Feld
    ``incoterm``, ohne Ort an ``incoterm_place``; die Ansicht nennt den Satz am Feld. Gegenprobe: mit «DAP
    Konstanz» geht es, und im Inland fragt niemand."""
    order = _order(db, staff, lines=[_goods()])
    beleg.set_ownership(db, order.object_id, "party")
    view = beleg.view(db, order.object_id, staff)
    assert view["incoterm_need"] == vat_place.NEED_INCOTERM and view["incoterm_field"] == "incoterm"
    for go in (lambda: invoices.preview(db, order.object_id, ServiceIn()),
               lambda: offers.preview(db, order.object_id, None)):
        with pytest.raises(Invalid) as e:
            go()
        assert (e.value.field, str(e.value)) == ("incoterm", vat_place.NEED_INCOTERM)
    beleg.set_abroad(db, order.object_id, incoterm="DAP", incoterm_place=None, assembly=None)
    with pytest.raises(Invalid) as e:
        invoices.preview(db, order.object_id, ServiceIn())
    assert e.value.field == "incoterm_place"
    _dap(db, order)
    html = invoices.preview(db, order.object_id, ServiceIn())["html"]
    assert "DAP Konstanz" in html and "Zolltarif 8426.19" in html and beleg.view(
        db, order.object_id, staff)["incoterm_need"] is None


def test_customs_belong_to_goods_only(db, staff):
    """Zollangaben gibt es nur an einer Ware – an einer Arbeit am Feld abgewiesen; wird eine Ware zur Arbeit,
    fallen sie weg; eine falsche Zolltarifnummer oder ein unbekanntes Land wird abgewiesen, nie umgedeutet.
    Gegenprobe: an der Ware bleiben sie stehen."""
    order = _order(db, staff, lines=[_goods()])
    with pytest.raises(Invalid) as e:
        beleg.add_line(db, order.object_id, line(kind="work", work_place="site", hs_code="8426.19"))
    assert e.value.field == "hs_code"
    ln = beleg.lines_of(db, beleg.voucher_of(db, order))[0]
    for patch, field in ((LinePatch(hs_code="84"), "hs_code"), (LinePatch(origin="XX"), "origin"),
                         (LinePatch(customs_value="-1"), "customs_value")):
        with pytest.raises(Invalid) as e:
            beleg.change_line(db, order.object_id, ln.id, patch)
        assert e.value.field == field
    assert (ln.hs_code, ln.origin) == ("8426.19", "CH")
    beleg.change_line(db, order.object_id, ln.id, LinePatch(kind="work", work_place="site"))
    assert (ln.hs_code, ln.origin, ln.customs_value) == (None, None, None)
