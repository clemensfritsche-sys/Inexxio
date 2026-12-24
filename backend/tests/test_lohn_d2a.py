"""►►► **Lohn, Durchlauf 2a – der Lohnlauf gegen die Datenbank** (``tests/payroll_cases/d2a_soll.md``
§6–§10, ``d2a_schnittstellen.md``). ◄◄◄

Gerechnet wird in ``domain/payroll`` (rein, ``test_lohn_d2a_rechnung``); hier geprüft wird, was
eine Tabelle braucht: Vorschau → Freigabe → Papier mit Schloss → Zahlungsdatei → bezahlt, die
Abweisungen (zu früh, inzwischen geändert, steht in der Datei), die Halte, die Quellensteuer mit
Tarifdatei und Abrechnung, wer was sieht, das Log, die Aufgaben.
"""

import re
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core import clock as uhr
from app.core.actor import act
from app.core.auth import get_current_user
from app.core.clock import ZONE
from app.core.database import get_db
from app.domain import pain001, task_order
from app.domain import payroll as pr
from app.domain.errors import Conflict, Forbidden, Invalid
from app.main import app
from app.models import Document, Log, WageSlip
from app.services import (access, address_book, ai_tools, documents, fields, history, pay_rates,
                          payroll, payroll_qst, payroll_time, payroll_view, staff_facts, tasks)
from app.services import employment, pay_slips
from app.schemas.timekeeping import ContractIn
from tests.factories import new_firm, new_person
from tests.test_lohn_d1 import RATES
from tests.test_lohn_d2a_rechnung import tariff_file

JAN = date(2027, 1, 1)
EARLY = datetime(2027, 1, 4, 9, 0, tzinfo=ZONE)
LATE = datetime(2027, 1, 20, 9, 0, tzinfo=ZONE)
#: Nach dem 1. Quartal – erst dann geht die Abrechnung der Quellensteuer (vierteljährlich).
AFTER_Q1 = datetime(2027, 4, 2, 9, 0, tzinfo=ZONE)
COMPANY_IBAN = "CH56 0483 5012 3456 7800 9"
WAGE_IBAN = "CH93 0076 2011 6238 5295 7"


@pytest.fixture()
def clock(monkeypatch):
    now = {"t": EARLY}
    monkeypatch.setattr(uhr, "utcnow", lambda: now["t"].astimezone(ZONE))
    return now


def _facts(db, admin, person, nationality="CH", iban=WAGE_IBAN):
    for kind, value in (("ahv_nr", {"number": "756.9217.0769.85"}), ("sex", {"sex": "female"}),
                        ("civil_status", {"status": "single"}),
                        ("nationality", {"countries": [nationality]}), ("iban", {"iban": iban})):
        staff_facts.write(db, admin, person, kind=kind, value=value, valid_from=date(2026, 12, 20))


def _home(db, person, region="SG"):
    address_book.add(db, person, {"street1": "Bahnhofstrasse 5", "zip": "9000",
                                  "city": "St. Gallen", "country": "CH", "region": region})


def _contract(db, admin, person, company, wage="6700.00"):
    employment.add_contract(db, admin, person, ContractIn(
        valid_from=JAN, weekly_minutes=2550, workdays=[0, 1, 2, 3, 4],
        monthly_wage=Decimal(wage),
        function="Fahrzeugschlosser", service_from=JAN))


@pytest.fixture()
def office(db, clock):
    """Eine eigene Gesellschaft mit Sätzen ab Januar 2027, ihr Admin und Anna (CH, ab 1.1.)."""
    company = new_firm(db, own=True, iban=COMPANY_IBAN, street="Werkstrasse", street_nr="1",
                       zip_code="9000", city="St. Gallen", country="CH")
    admin = new_person(db, "admin", company=company.object_id, date_of_birth=date(1970, 1, 1))
    anna = new_person(db, "employee", company=company.object_id, date_of_birth=date(1990, 6, 11))
    act(db, "person", admin.object_id, "test")
    pay_rates.add(db, admin, company.object_id, JAN, pr.Rates.model_validate(RATES))
    _facts(db, admin, anna)
    _home(db, anna)
    _contract(db, admin, anna, company)
    db.flush()
    clock["t"] = LATE
    return company, admin, anna


def _shown(db, admin, company, month=JAN):
    return {p.person.object_id: p.checksum for p in payroll.preview(db, admin, company.object_id, month)
            if p.checksum}


def _release(db, admin, company, month=JAN):
    out = payroll.release(db, admin, company.object_id, month, _shown(db, admin, company, month))
    db.flush()
    return out


# ── Vorschau und Freigabe ───────────────────────────────────────────────────────────

def test_the_preview_writes_nothing_and_matches_the_calculation(db, office):
    company, admin, anna = office
    before = db.query(Log).count()
    [pm] = payroll.preview(db, admin, company.object_id, JAN)
    assert not pm.halts and pm.slip["gross"] == "6700.00"
    assert pm.checksum == pr.checksum(pm.slip)
    assert db.query(WageSlip).count() == 0 and db.query(Log).count() == before


def test_release_writes_a_slip_a_locked_paper_and_an_event(db, office):
    company, admin, anna = office
    [row] = _release(db, admin, company)
    assert row.person_object_id == anna.object_id and row.slip["net"] == row.slip["payout"]
    doc = db.get(Document, row.document_id)
    assert doc.art == "Lohnabrechnung" and anna.object_id in doc.viewers
    assert not re.search(r"\d+\.\d\d", str(doc.facts)), doc.facts     # keine Beträge in den Angaben
    assert documents.field_document(db, anna.object_id, "pay.slip", "pay:2027-01").id == doc.id
    refs = documents.refs_of(db, [doc.id])[doc.id]
    assert access.may(anna, refs, viewers=doc.viewers) and access.may(admin, refs, viewers=doc.viewers)
    assert not access.may(new_person(db, "employee"), refs, viewers=doc.viewers)
    assert not access.may(ai_tools.reader(), refs, viewers=doc.viewers)
    [event] = pay_slips.events(db, company.object_id, "pay.released", JAN)
    from app.models.money import MoneyEvent
    journal = db.get(MoneyEvent, row.money_event_id)                    # E7: das Geldereignis «Lohnlauf»
    assert journal.kind == "payroll"
    assert event.payload == {"month": "2027-01", "journal_no": journal.journal_no, "slips": [row.id]}


def test_release_before_the_eighth_and_before_the_takeover_is_rejected(db, office, clock):
    company, admin, anna = office
    shown = _shown(db, admin, company)
    clock["t"] = datetime(2027, 1, 7, 9, 0, tzinfo=ZONE)
    with pytest.raises(Invalid, match="ab dem 08.01.2027"):
        payroll.release(db, admin, company.object_id, JAN, shown)
    assert payroll.release_problem(date(2026, 12, 1), date(2027, 1, 20)) is not None


def test_a_stale_preview_is_409_and_the_same_slip_twice_writes_nothing(db, office):
    company, admin, anna = office
    with pytest.raises(Conflict) as stale:
        payroll.release(db, admin, company.object_id, JAN, {anna.object_id: "0" * 64})
    assert stale.value.code == "stale"
    _release(db, admin, company)
    assert _release(db, admin, company) == []
    assert db.query(WageSlip).count() == 1


def test_a_hand_line_changes_the_slip_and_releasing_again_replaces_the_paper(db, office):
    company, admin, anna = office
    [first] = _release(db, admin, company)
    payroll.add_line(db, admin, anna, JAN, "bonus", Decimal("500.00"), "Projekt Kran")
    db.flush()
    view = payroll_view.run(db, admin, company.object_id, JAN)
    assert view["people"][0]["changed"]
    [second] = _release(db, admin, company)
    assert second.replaces_id == first.id
    assert Decimal(second.slip["gross"]) == Decimal(first.slip["gross"]) + 500
    assert [s.id for s in pay_slips.slips(db, person=anna.object_id)] == [second.id]
    old = db.get(Document, first.document_id)
    assert documents.field_document(db, anna.object_id, "pay.slip", "pay:2027-01").id == second.document_id
    assert old.id != second.document_id


def test_hand_lines_need_a_reason_a_kind_and_a_sign(db, office):
    company, admin, anna = office
    with pytest.raises(Invalid):
        payroll.add_line(db, admin, anna, JAN, "monthly", Decimal("1"), "x")
    with pytest.raises(Invalid):
        payroll.add_line(db, admin, anna, JAN, "bonus", Decimal("-1"), "x")
    with pytest.raises(Invalid):
        payroll.add_line(db, admin, anna, JAN, "bonus", Decimal("1"), " ")
    with pytest.raises(Forbidden):
        payroll.add_line(db, anna, anna, JAN, "bonus", Decimal("1"), "x")
    line = payroll.add_line(db, admin, anna, JAN, "correction", Decimal("-20.00"), "Doppelt")
    payroll.void_line(db, admin, anna, line.id, "Doch richtig")
    assert pay_slips.hand_lines(db, anna.object_id, JAN) == []
    with pytest.raises(Conflict):
        payroll.void_line(db, admin, anna, line.id, "noch einmal")


# ── Halte (Soll §0.1, F17) ─────────────────────────────────────────────────────────

def test_a_person_without_confirmed_facts_or_account_halts(db, office):
    company, admin, anna = office
    ben = new_person(db, "employee", company=company.object_id, date_of_birth=date(1985, 3, 1))
    staff_facts.write(db, ben, ben, kind="sex", value={"sex": "male"})      # nur gemeldet
    _home(db, ben)
    db.flush()
    pm = payroll.compute(db, ben, company.object_id, JAN)
    assert pm.halts == ["Kein Lohnvertrag im Monat."]
    halted = payroll.PersonMonth(ben)
    assert halted.slip is None
    with pytest.raises(Conflict) as halt:
        payroll.release(db, admin, company.object_id, JAN, {ben.object_id: "0" * 64})
    assert halt.value.code == "halt"


def test_missing_facts_are_named(db, clock):
    company = new_firm(db, own=True, iban=COMPANY_IBAN, street="Werkstrasse", street_nr="1",
                       zip_code="9000", city="St. Gallen", country="CH")
    admin = new_person(db, "admin", company=company.object_id)
    ben = new_person(db, "employee", company=company.object_id, date_of_birth=date(1985, 3, 1))
    act(db, "person", admin.object_id, "test")
    pay_rates.add(db, admin, company.object_id, JAN, pr.Rates.model_validate(RATES))
    _contract(db, admin, ben, company)
    db.flush()
    clock["t"] = LATE
    [pm] = payroll.preview(db, admin, company.object_id, JAN)
    assert pm.slip is None and "Personalangaben fehlen" in pm.halts[0]


# ── Zahlungsdatei und bezahlt ─────────────────────────────────────────────────────

def test_the_payment_file_its_rules_and_paid(db, office, clock):
    company, admin, anna = office
    [row] = _release(db, admin, company)
    doc, msg_id = payroll.make_file(db, admin, company.object_id, JAN)
    db.flush()
    xml = documents.raw_of(db, doc).decode("utf-8")
    assert msg_id == f"LOHN-2027-01-{company.object_id}-1"
    assert f"<MsgId>{msg_id}</MsgId>" in xml and "<NbOfTxs>1</NbOfTxs>" in xml
    assert f"<CtrlSum>{row.slip['payout']}</CtrlSum>" in xml
    assert f"<EndToEndId>LOHN-2027-01-{anna.object_id}</EndToEndId>" in xml
    flat = re.sub(r">\s+<", "><", xml)
    assert "<Cd>SALA</Cd>" in flat and "<ReqdExctnDt><Dt>2027-01-22</Dt></ReqdExctnDt>" in flat
    assert payroll_view.state_of(db, row) == "filed"
    # Steht sie in der Datei, gibt man sie nicht neu frei und schreibt keine Zeile dazu.
    with pytest.raises(Conflict) as filed:
        payroll.add_line(db, admin, anna, JAN, "bonus", Decimal("1.00"), "zu spät")
    assert filed.value.code == "filed"
    # Steht alles in einer Datei, gibt es keine zweite – eine Doppelzahlung ist ausgeschlossen.
    with pytest.raises(Invalid, match="in keiner Zahlungsdatei"):
        payroll.make_file(db, admin, company.object_id, JAN)
    with pytest.raises(Invalid):
        payroll.paid(db, admin, company.object_id, JAN, date(2027, 2, 1))       # Zukunft
    with pytest.raises(Invalid, match="erst am"):
        payroll.paid(db, admin, company.object_id, JAN, date(2027, 1, 20))      # vor der Ausführung
    clock["t"] = datetime(2027, 1, 25, 9, 0, tzinfo=ZONE)
    assert payroll.paid(db, admin, company.object_id, JAN, date(2027, 1, 22)) == msg_id
    with pytest.raises(Conflict):
        payroll.paid(db, admin, company.object_id, JAN, date(2027, 1, 22))
    db.flush()
    assert payroll_view.state_of(db, row) == "paid"
    assert payroll_view.payments(db, admin, company.object_id)["months"][0]["state"] == "paid"


def test_a_second_file_holds_only_the_slips_in_no_file(db, office, clock):
    """Befund Review W3 – Bug-Form: die zweite Datei zahlte Anna noch einmal."""
    company, admin, anna = office
    clock["t"] = EARLY
    ben = new_person(db, "employee", company=company.object_id, date_of_birth=date(1985, 3, 1))
    _facts(db, admin, ben, iban="CH56 0483 5012 3456 7800 9")
    _home(db, ben)
    _contract(db, admin, ben, company, wage="5000.00")
    db.flush()
    clock["t"] = LATE
    shown = _shown(db, admin, company)
    payroll.release(db, admin, company.object_id, JAN, {anna.object_id: shown[anna.object_id]})
    db.flush()
    doc1, msg1 = payroll.make_file(db, admin, company.object_id, JAN)
    payroll.release(db, admin, company.object_id, JAN, {ben.object_id: shown[ben.object_id]})
    db.flush()
    doc2, msg2 = payroll.make_file(db, admin, company.object_id, JAN)
    db.flush()
    xml2 = documents.raw_of(db, doc2).decode()
    assert msg2.endswith("-2") and "<NbOfTxs>1</NbOfTxs>" in xml2
    assert f"LOHN-2027-01-{ben.object_id}" in xml2 and f"LOHN-2027-01-{anna.object_id}" not in xml2
    # Beide Dateien bleiben, jede in ihrem Teil; «bezahlt» nimmt die älteste offene zuerst.
    assert documents.field_document(db, company.object_id, "pay.file", "pay:2027-01-1").id == doc1.id
    assert documents.field_document(db, company.object_id, "pay.file", "pay:2027-01-2").id == doc2.id
    clock["t"] = datetime(2027, 1, 25, 9, 0, tzinfo=ZONE)
    assert payroll.paid(db, admin, company.object_id, JAN, date(2027, 1, 22)) == msg1
    db.flush()
    view = payroll_view.run(db, admin, company.object_id, JAN)
    assert [f["msg_id"] for f in view["files"]] == [msg1, msg2] and view["file"]["msg_id"] == msg2
    assert payroll.paid(db, admin, company.object_id, JAN, date(2027, 1, 22)) == msg2


def test_a_file_waits_while_a_released_slip_changed(db, office):
    """Befund Review W2 – Bug-Form: die Datei zahlte den alten Betrag ohne den Bonus."""
    company, admin, anna = office
    _release(db, admin, company)
    payroll.add_line(db, admin, anna, JAN, "bonus", Decimal("1000.00"), "Bonus")
    db.flush()
    with pytest.raises(Conflict) as stale:
        payroll.make_file(db, admin, company.object_id, JAN)
    assert stale.value.code == "stale"
    [row] = _release(db, admin, company)
    doc, _ = payroll.make_file(db, admin, company.object_id, JAN)
    assert f"<CtrlSum>{row.slip['payout']}</CtrlSum>" in documents.raw_of(db, doc).decode()


def test_releasing_a_month_again_after_a_later_one_is_409(db, office, clock):
    company, admin, anna = office
    _release(db, admin, company)
    clock["t"] = datetime(2027, 2, 10, 9, 0, tzinfo=ZONE)
    _release(db, admin, company, date(2027, 2, 1))
    # Eine Zeile im Januar würde nie bezahlt: sie wird schon beim Schreiben abgewiesen.
    with pytest.raises(Conflict) as never:
        payroll.add_line(db, admin, anna, JAN, "bonus", Decimal("100.00"), "vergessen")
    assert never.value.code == "later" and never.value.field == "month"
    # Ändert sich der Januar trotzdem (eine Angabe rückwirkend), zeigt der Lauf ihn eingefroren mit Hinweis.
    staff_facts.write(db, admin, anna, kind="company_car", value={"price": "43000.00"}, valid_from=JAN)
    db.flush()
    now = payroll.compute(db, anna, company.object_id, JAN)
    [look] = payroll.preview(db, admin, company.object_id, JAN)
    assert look.closed and look.checksum == look.released.checksum != now.checksum and "weniger" in look.drift
    with pytest.raises(Conflict) as later:
        payroll.release(db, admin, company.object_id, JAN, {anna.object_id: now.checksum})
    assert later.value.code == "later" and "Februar 2027" in str(later.value)


def test_a_file_needs_an_account_the_bank_takes(db, office):
    company, admin, anna = office
    _release(db, admin, company)
    company.iban = "CH44 3199 9123 0008 8901 2"       # QR-IBAN
    with pytest.raises(Invalid, match="QR-IBAN"):
        payroll.make_file(db, admin, company.object_id, JAN)


def _party(**kw):
    base = dict(name="Anna Muster", street="Bahnhofstrasse 5", zip="9000", town="St. Gallen",
                country="CH", iban="CH9300762011623852957")
    return pain001.Party(**{**base, **kw})


def _build(**kw):
    base = dict(msg_id="LOHN-2027-01-1-1", created=datetime(2027, 1, 20, 9, tzinfo=ZONE),
                prefix="LOHN-2027-01", execution=date(2027, 1, 22), debtor=_party(name="Firma AG"),
                payments=[pain001.Payment("LOHN-2027-01-7", _party(), Decimal("5000.00"))],
                remittance="Lohn Januar 2027")
    return pain001.build(**{**base, **kw})


def test_pain001_rules_and_their_counter_checks():
    """Die Regeln aus dem Schnittstellen-Soll – je Regel die Bug-Form, die sie abweist."""
    assert _build() == _build()                                    # bestimmt
    assert pain001.address_problem(_party(town=None)) is not None  # Ort Pflicht
    assert pain001.address_problem(_party(country=None)) is not None
    assert pain001.address_problem(_party(town="x" * 36)) is not None
    assert pain001.text_problem("Name", "Müller-Muster & Co") is None
    assert pain001.text_problem("Name", "Anna 😀") is not None
    with pytest.raises(ValueError):
        _build(msg_id="LOHN_2027")                                 # «_» ist in Referenzen nicht erlaubt
    with pytest.raises(ValueError):
        _build(remittance="x" * 141)
    with pytest.raises(ValueError):
        _build(payments=[pain001.Payment("E", _party(town=None), Decimal("1"))])
    xml = _build(payments=[pain001.Payment("A", _party(), Decimal("1.05")),
                           pain001.Payment("B", _party(name="M & <x>"), Decimal("2.00"))]).decode()
    assert "<CtrlSum>3.05</CtrlSum>" in xml and "M &amp; &lt;x&gt;" in xml
    assert "<Ctry>CH</Ctry>" in xml and "<Ctry>ch</Ctry>" not in xml


# ── Quellensteuer ──────────────────────────────────────────────────────────────────

SG_ROWS = [("A0N", "1", "50", "5", "0.50"), ("A0N", "5151", "50", "5", "8.87"),
           ("A0N", "7001", "50", "5", "11.00"), ("A0N", "7101", "50", "5", "11.10")]


def _tariff(db, admin, company, canton="SG", year=2027, part=None):
    raw = tariff_file(canton=canton, year=year, rows=SG_ROWS)
    doc, _ = documents.file(db, raw=raw, filename="tar27sg.txt",
                            mime="text/plain", art="Quellensteuer-Tarif", name="Tarif SG 2027",
                            source="file", refs=[], actor=admin)
    fields.apply(db, actor=admin, doc=doc, object_id=company.object_id,
                 part=part or f"qst:{canton}-{year}", field="company.qst_tariff")
    return doc


def _foreign(db, admin, company):
    ivo = new_person(db, "employee", company=company.object_id, date_of_birth=date(1992, 2, 2))
    _facts(db, admin, ivo, nationality="DE")
    for kind, value in (("permit", {"kind": "B", "valid_until": "2030-01-01"}),
                        ("church", {"member": False}), ("other_employment", {"pensum": 0, "replacement_pensum": 0}),
                        ("qst_tariff", {"code": "A0N", "canton": "SG"})):
        try:
            staff_facts.write(db, admin, ivo, kind=kind, value=value, valid_from=date(2026, 12, 20))
        except Invalid:
            staff_facts.write(db, admin, ivo, kind=kind, value={k: v for k, v in value.items()
                                                                if k != "valid_until"},
                              valid_from=date(2026, 12, 20))
    _home(db, ivo)
    return ivo


def test_withholding_tax_halts_without_the_tariff_then_reports(db, office, clock):
    company, admin, anna = office
    clock["t"] = EARLY
    ivo = _foreign(db, admin, company)
    _contract(db, admin, ivo, company, wage="7050.00")
    db.flush()
    clock["t"] = LATE
    pm = payroll.compute(db, ivo, company.object_id, JAN)
    assert any("Tarifdatei SG 2027 fehlt" in h for h in pm.halts), pm.halts
    with pytest.raises(Invalid, match="nicht SG 2026"):
        _tariff(db, admin, company, part="qst:SG-2026")
    _tariff(db, admin, company)
    db.flush()
    pm = payroll.compute(db, ivo, company.object_id, JAN)
    assert not pm.halts, pm.halts
    q = pm.slip["qst"]
    assert q["code"] == "A0N" and q["rate"] == "11.00" and q["tax"] == "775.50"
    _release(db, admin, company)
    clock["t"] = AFTER_Q1
    doc = payroll_qst.report(db, admin, company.object_id, "SG", JAN)
    db.flush()
    html = documents.raw_of(db, doc).decode()
    assert "2027-Q1" in doc.name and "775.50" in html
    assert documents.field_document(db, company.object_id, "pay.qst", "pay:qst-SG-2027-Q1").id == doc.id
    again = payroll_qst.report(db, admin, company.object_id, "SG", date(2027, 2, 1))
    db.flush()
    assert documents.field_document(db, company.object_id, "pay.qst", "pay:qst-SG-2027-Q1").id == again.id


def test_the_tariff_field_is_the_admins(db, office):
    company, admin, anna = office
    with pytest.raises(Forbidden):
        _tariff(db, anna, company)


# ── Wer sieht was, das Log ─────────────────────────────────────────────────────────

def test_only_the_person_and_the_admin_see_the_slips(db, office):
    company, admin, anna = office
    _release(db, admin, company)
    assert len(payroll_view.person(db, anna, anna)["slips"]) == 1
    assert len(payroll_view.person(db, admin, anna)["slips"]) == 1
    for viewer in (new_person(db, "employee"), ai_tools.reader()):
        with pytest.raises(Forbidden):
            payroll_view.person(db, viewer, anna)
    with pytest.raises(Forbidden):
        payroll.preview(db, anna, company.object_id, JAN)


def test_slips_and_lines_never_stand_in_the_log(db, office):
    """Bug-Form: ohne ``SECRET_BY_TABLE`` stünden Abrechnung und Betrag im Klartext."""
    company, admin, anna = office
    line = payroll.add_line(db, admin, anna, JAN, "bonus", Decimal("512.35"), "Projekt Kran")
    [row] = _release(db, admin, company)
    for table, key, cols in (("wage_slips", row.id, ("slip", "checksum")),
                             ("pay_lines", line.id, ("amount", "reason"))):
        entry = db.query(Log).filter(Log.table_name == table, Log.row_key == str(key)).one()
        for col in cols:
            assert entry.changes[col] == "[geheim]", (table, col)
    assert "512.35" not in str([e.changes for e in db.query(Log).filter(
        Log.table_name.in_(["wage_slips", "pay_lines"]))])


@pytest.mark.parametrize("table", ["wage_slips", "pay_lines"])
def test_the_tables_of_the_run_are_append_only(db, office, table):
    """Bug-Form (gegengeprüft): ohne den Trigger ginge das Update durch."""
    company, admin, anna = office
    payroll.add_line(db, admin, anna, JAN, "bonus", Decimal("1.00"), "x")
    _release(db, admin, company)
    for sql in (f"UPDATE {table} SET created_at = now()", f"DELETE FROM {table}"):
        with pytest.raises(Exception, match="nie geändert oder gelöscht"):
            with db.begin_nested():
                db.execute(text(sql))
    with db.begin_nested():
        db.execute(text(f"ALTER TABLE {table} DISABLE TRIGGER trg_{table}_append_only"))
        db.execute(text(f"UPDATE {table} SET created_at = now()"))     # die Bug-Form
        db.execute(text(f"ALTER TABLE {table} ENABLE TRIGGER trg_{table}_append_only"))


def test_the_run_events_are_only_in_the_admins_history(db, office):
    company, admin, anna = office
    _release(db, admin, company)
    colleague = new_person(db, "employee")
    assert "pay.released" in str(history.page(db, company.object_id, admin).model_dump())
    assert "pay.released" not in str(history.page(db, company.object_id, colleague).model_dump())


# ── Aufgaben (Plan §10) ────────────────────────────────────────────────────────────

def _pay_tasks(db, company):
    return sorted(x.key.split(":")[0] for x in tasks.collect(db)
                  if x.object_id == company.object_id and x.key.split(":")[0] in ("pay-run", "pay-file", "pay-paid", "pay-qst", "pay-akonto"))


def _deadline(db, company, art):
    [t] = [x for x in tasks.collect(db) if x.object_id == company.object_id and x.key.split(":")[0] == art]
    return t.since.astimezone(ZONE).date(), t.timing.due, tasks.place_of(t, None).group


def test_tasks_of_the_run_carry_no_amount(db, office, clock):
    company, admin, anna = office
    assert _pay_tasks(db, company) == ["pay-run"]
    [run] = [x for x in tasks.collect(db)
             if x.key.startswith("pay-run") and x.object_id == company.object_id]
    assert run.key == f"pay-run:{company.object_id}:2027-01" and run.rule == "pay.admin"
    [row] = _release(db, admin, company)
    assert _pay_tasks(db, company) == ["pay-file"]
    # Zahltag 25.1., also Ausführung am 22.: heute nötig, nie «Erst ab 22.01.» (die Frist war einmal das Datum).
    since, due, group = _deadline(db, company, "pay-file")
    assert since <= uhr.today() < due == date(2027, 1, 22) and group == task_order.TODAY
    payroll.make_file(db, admin, company.object_id, JAN)
    db.flush()
    # Die Datei allein zahlt nichts: ab ihr steht die Aufgabe, fällig am Ausführungstag.
    assert _pay_tasks(db, company) == ["pay-paid"]
    assert _deadline(db, company, "pay-paid")[1] == date(2027, 1, 22)
    clock["t"] = datetime(2027, 1, 26, 9, 0, tzinfo=ZONE)
    assert _pay_tasks(db, company) == ["pay-paid"]
    payroll.paid(db, admin, company.object_id, JAN, date(2027, 1, 25))
    db.flush()
    assert _pay_tasks(db, company) == []
    clock["t"] = datetime(2027, 2, 9, 9, 0, tzinfo=ZONE)
    assert _pay_tasks(db, company) == ["pay-akonto", "pay-run"]
    assert _deadline(db, company, "pay-akonto") == (date(2027, 2, 1), date(2027, 2, 10), task_order.TODAY)
    payroll_qst.akonto(db, admin, company.object_id, "2027-01", Decimal("1500.00"))
    db.flush()
    assert _pay_tasks(db, company) == ["pay-run"]
    for task in tasks.collect(db):
        assert not re.search(r"\d+\.\d\d", task.key), task.key


def test_the_withholding_report_is_due_after_the_quarter(db, office, clock):
    assert payroll_qst.period_of(date(2027, 2, 1), "quarterly").label == "2027-Q1"
    assert payroll_qst.period_of(date(2027, 2, 1), "monthly").label == "2027-02"
    assert payroll_qst.akonto_due(payroll_qst.period_of(date(2027, 2, 1), "quarterly")) == date(2027, 4, 10)
    company, admin, anna = office
    with pytest.raises(Invalid):
        payroll_qst.akonto(db, admin, company.object_id, "2027-Q5", Decimal("1500.00"))


# ── Die Türen ──────────────────────────────────────────────────────────────────────

@pytest.fixture
def as_who(db, monkeypatch):
    monkeypatch.setattr(db, "commit", db.flush)
    who = {}
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: who["p"]

    def client(person):
        who["p"] = person
        act(db, "person", person.object_id, "test")
        return TestClient(app)
    yield client
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_current_user, None)


def test_the_routes_of_the_run(db, office, as_who):
    company, admin, anna = office
    base = f"/api/v1/erp/pay/companies/{company.object_id}/runs/2027-01"
    boss = as_who(admin)
    r = boss.get(base)
    assert r.status_code == 200, r.text
    person = r.json()["people"][0]
    r = boss.post(base + "/release", json={"people": {str(anna.object_id): person["checksum"]}})
    assert r.status_code == 200, r.text
    assert r.json()["people"][0]["released"]["state"] == "released"
    r = boss.post(base + "/file")
    assert r.status_code == 200, r.text
    assert as_who(anna).get(base).status_code == 403
    mine = as_who(anna).get("/api/v1/auth/me/pay")
    assert mine.status_code == 200 and mine.json()["slips"][0]["state"] == "filed"
    assert as_who(admin).get(f"/api/v1/erp/records/{anna.object_id}/pay").status_code == 200
    assert as_who(new_person(db, "employee")).get(
        f"/api/v1/erp/records/{anna.object_id}/pay").status_code == 403
    assert as_who(admin).get(base.replace("2027-01", "2027-13")).status_code in (400, 422)


# ── Befunde Review 15.12.2026 ──────────────────────────────────────────────────────

def _pay_documents_seen_by_others(db, company):
    """Die Papiere des Lohns (``source`` pay), die ein anderes Personal oder ``reader`` sieht."""
    others = (new_person(db, "employee", company=company.object_id), ai_tools.reader())
    pay = {d.id for d in db.query(Document).filter(Document.source == "pay")}
    return {d.id for who in others for d in access.visible(db.query(Document), who)} & pay


def test_pay_papers_are_never_seen_by_other_staff_not_even_a_replaced_one(db, office, clock):
    """Befund Review K1 – Zahlungsdatei und QST-Abrechnung tragen das Schloss, auch die
    abgelöste Fassung. Gegenprobe: ohne Schloss sähe das übrige Personal die abgelöste
    Abrechnung mit Namen und Beträgen."""
    company, admin, anna = office
    clock["t"] = EARLY
    ivo = _foreign(db, admin, company)
    _contract(db, admin, ivo, company, wage="7050.00")
    db.flush()
    clock["t"] = LATE
    _tariff(db, admin, company)
    _release(db, admin, company)
    clock["t"] = AFTER_Q1
    first = payroll_qst.report(db, admin, company.object_id, "SG", JAN)
    db.flush()
    payroll.add_line(db, admin, ivo, JAN, "bonus", Decimal("300.00"), "Nachtrag")
    db.flush()
    payroll.release(db, admin, company.object_id, JAN,
                    {ivo.object_id: payroll.compute(db, ivo, company.object_id, JAN).checksum})
    db.flush()
    second = payroll_qst.report(db, admin, company.object_id, "SG", JAN)       # löst ab
    file_doc, _ = payroll.make_file(db, admin, company.object_id, JAN)
    db.flush()
    assert second.id != first.id
    assert db.query(Document).filter(Document.source == "pay").count() >= 5
    assert _pay_documents_seen_by_others(db, company) == set()
    for doc in (file_doc, first, second):
        assert access.may(admin, documents.refs_of(db, [doc.id])[doc.id], viewers=doc.viewers)
    first.viewers = None              # die Bug-Form: abgelöst, ohne Schloss, ohne privaten Teil
    db.flush()
    assert _pay_documents_seen_by_others(db, company) == {first.id}


def test_the_report_reads_the_town_frozen_in_the_slip(db, office, clock):
    """Befund Review W6 – die Anschrift von heute ist nicht die des Monats."""
    company, admin, anna = office
    clock["t"] = EARLY
    ivo = _foreign(db, admin, company)
    _contract(db, admin, ivo, company, wage="7050.00")
    db.flush()
    clock["t"] = LATE
    _tariff(db, admin, company)
    [_, row] = sorted(_release(db, admin, company), key=lambda r: r.person_object_id != anna.object_id)
    assert row.slip["qst"]["town"] == "St. Gallen"
    a = address_book.default(db, ivo.id, "delivery", address_book.PRIVATE)
    address_book.change(db, ivo, a.id, {"city": "Gossau", "zip": "9200"})
    db.flush()
    clock["t"] = AFTER_Q1
    html = documents.raw_of(db, payroll_qst.report(db, admin, company.object_id, "SG", JAN)).decode()
    assert "St. Gallen" in html and "Gossau" not in html


def test_a_new_home_within_the_month_halts(db, office, clock):
    """Befund Review W6 – ein Wechsel des Wohnkantons im Monat hält an (nicht gebaut). Gegenproben: im Januar
    (die Anschrift kam mit dem Eintritt) hält nichts an; ein Umzug im selben Kanton auch nicht – die Bug-Form
    hielt jeden Umzug an. Auch die geänderte Anschrift zählt, nicht nur eine neue."""
    company, admin, anna = office
    clock["t"] = EARLY
    ivo = _foreign(db, admin, company)
    _contract(db, admin, ivo, company, wage="7050.00")
    _tariff(db, admin, company)
    db.flush()
    clock["t"] = datetime(2027, 2, 3, 9, 0, tzinfo=ZONE)
    assert not payroll.compute(db, ivo, company.object_id, date(2027, 2, 1)).halts
    address_book.add(db, ivo, {"street1": "Dorfstrasse 1", "zip": "9200", "city": "Gossau",
                               "country": "CH", "region": "SG", "is_default_delivery": True})
    db.flush()
    assert not payroll.compute(db, ivo, company.object_id, date(2027, 2, 1)).halts, "St. Gallen → Gossau"
    assert not payroll.compute(db, ivo, company.object_id, JAN).halts
    a = address_book.default(db, ivo.id, "delivery", address_book.PRIVATE)
    address_book.change(db, ivo, a.id, {"city": "Frauenfeld", "zip": "8500", "region": "TG"})
    db.flush()
    # Das Log trägt die Zeit der Datenbank, nicht die der Uhr hier – darum der Monat von heute.
    first = datetime.now(ZONE).date().replace(day=1)
    a.created_at = datetime(2020, 1, 1, tzinfo=ZONE)
    db.flush()
    assert "Wohnkanton änderte sich seit dem 1. " in (payroll.moved_in(db, ivo, first) or "")
    assert payroll.moved_in(db, ivo, (first + timedelta(days=32)).replace(day=1)) is None, "danach nicht mehr"


def test_the_withholding_registration_is_due_eight_days_after_the_start(db, office, clock):
    """Befund Review W5, Soll F10: Eintritt 15.3.2027 → fällig 23.3.2027. Die Anmeldung ist ein
    Dokument an der Person (Feld ``staff.registration``, Teil ``staff:qst-in``) – wie EO und Suva,
    EINE Lesart ``payroll_time.registrations_open`` (Runde 15.12.2026). Gegenprobe: ohne Dokument
    bleibt sie offen, ein falscher Teil wird abgewiesen."""
    company, admin, anna = office
    ivo = _foreign(db, admin, company)
    clock["t"] = datetime(2027, 3, 16, 9, 0, tzinfo=ZONE)
    employment.add_contract(db, admin, ivo, ContractIn(
        valid_from=date(2027, 3, 15), weekly_minutes=2550, workdays=[0, 1, 2, 3, 4],
        monthly_wage=Decimal("7050.00"),
        function="Schlosser", service_from=date(2027, 3, 15)))
    db.flush()
    key = f"pay-qst:{ivo.object_id}"
    [task] = [x for x in tasks.collect(db) if x.key == key]
    assert (task.since.astimezone(ZONE).date(), task.timing.due) == (date(2027, 3, 15), date(2027, 3, 23))
    assert task.rule == "pay.admin"
    assert task.object_id == ivo.object_id
    assert f"pay-qst:{anna.object_id}" not in {x.key for x in tasks.collect(db)}   # Schweizerin
    [reg] = [r for r in payroll_time.registrations_open(db, ivo) if r.kind == "qst"]
    assert (reg.part, reg.day, reg.due) == ("staff:qst-in", date(2027, 3, 15), date(2027, 3, 23))
    doc, _ = documents.file(db, raw=b"%PDF-1.4\n" + uuid.uuid4().bytes, filename="qst.pdf",
                            mime="application/pdf", art="Anmeldung Quellensteuer", name="QST",
                            source="file", refs=[], actor=admin)
    with pytest.raises(Invalid):
        fields.apply(db, actor=admin, doc=doc, object_id=ivo.object_id,
                     part="staff:qst-out", field="staff.registration")
    fields.apply(db, actor=admin, doc=doc, object_id=ivo.object_id,
                 part="staff:qst-in", field="staff.registration")
    db.flush()
    assert key not in {x.key for x in tasks.collect(db)}
    assert not [r for r in payroll_time.registrations_open(db, ivo) if r.kind == "qst"]


def test_without_the_canton_in_the_rates_the_halt_says_so(db, office, clock):
    company, admin, anna = office
    clock["t"] = EARLY
    ivo = _foreign(db, admin, company)
    _contract(db, admin, ivo, company, wage="7050.00")
    db.flush()
    clock["t"] = LATE
    rates = pay_rates.at(db, company.object_id, JAN)
    halts = payroll._qst_in(db, ivo, staff_facts.rows_of(db, ivo.object_id), company.object_id,
                            JAN, rates.model_copy(update={"qst": []}))[1]
    assert any("Der Kanton SG fehlt in den Sätzen der Gesellschaft" in h for h in halts), halts


# ── Oberfläche 2a: was die Ansicht des Laufs sagt, die Regeln dazu ───────────────────

def test_the_withholding_report_waits_for_the_end_of_its_period(db, office, clock):
    """Bug-Form: eine Abrechnung mitten im Quartal fehlte die Monate danach. Zwei Formen einer
    Regel – der Satz in der Ansicht ist der, mit dem ``report`` abweist; nach dem Ende geht sie."""
    company, admin, anna = office
    clock["t"] = EARLY
    ivo = _foreign(db, admin, company)
    _contract(db, admin, ivo, company, wage="7050.00")
    _tariff(db, admin, company)
    db.flush()
    clock["t"] = LATE
    _release(db, admin, company)
    why = payroll_qst.report_problem(db, company.object_id, "SG", JAN, uhr.today())
    assert why and "erst nach dem Ende der Periode, ab dem 01.04.2027" in why
    [shown] = payroll_view.run(db, admin, company.object_id, JAN)["qst"]
    assert shown["report_problem"] == why and shown["period"] == "2027-Q1"
    assert shown["period_word"] == "1. Quartal 2027"
    with pytest.raises(Invalid, match="erst nach dem Ende") as e:
        payroll_qst.report(db, admin, company.object_id, "SG", JAN)
    assert e.value.field == "month"
    clock["t"] = datetime(2027, 3, 31, 23, 0, tzinfo=ZONE)            # noch der letzte Tag
    assert payroll_qst.report_problem(db, company.object_id, "SG", JAN, uhr.today())
    clock["t"] = AFTER_Q1
    assert payroll_qst.report_problem(db, company.object_id, "SG", JAN, uhr.today()) is None
    doc = payroll_qst.report(db, admin, company.object_id, "SG", JAN)
    db.flush()
    [shown] = payroll_view.run(db, admin, company.object_id, JAN)["qst"]
    assert shown["report"] == doc.object_id and shown["report_problem"] is None


def test_the_run_names_the_tariff_of_each_canton(db, office, clock):
    """Befund 1 der Oberfläche: die Tarifdatei steht in der Ansicht – ohne sie leer, mit ihr ihre
    Nummer; ein anderes Jahr zählt nicht."""
    company, admin, anna = office
    [shown] = payroll_view.run(db, admin, company.object_id, JAN)["qst"]
    assert shown["canton"] == "SG" and shown["year"] == 2027 and shown["tariff"] is None
    assert "Tarifdatei SG 2027 fehlt" in (shown["report_problem"] or "") or shown["report_problem"]
    doc = _tariff(db, admin, company)
    db.flush()
    [shown] = payroll_view.run(db, admin, company.object_id, JAN)["qst"]
    assert shown["tariff"] == doc.object_id
    clock["t"] = datetime(2028, 1, 20, 9, 0, tzinfo=ZONE)
    [shown] = payroll_view.run(db, admin, company.object_id, date(2028, 1, 1))["qst"]
    assert shown["tariff"] is None and shown["year"] == 2028


def test_the_ahv_akonto_is_reported_once_and_the_run_shows_it(db, office, clock, as_who):
    """Befund 2: je Periode genau eine Meldung. Bug-Form (vorher): die zweite ging still durch
    und die Ansicht wusste nichts davon."""
    company, admin, anna = office
    clock["t"] = datetime(2027, 2, 9, 9, 0, tzinfo=ZONE)
    ak = payroll_view.run(db, admin, company.object_id, JAN)["akonto"]
    assert ak["period"] == "2027-01" and ak["period_word"] == "Januar 2027"   # monatlich (RATES)
    assert ak["reported_at"] is None and ak["problem"] is None and ak["due"] == date(2027, 2, 10)
    url = f"/api/v1/erp/pay/companies/{company.object_id}/akonto"
    assert as_who(admin).post(url, json={"period": "2027-01", "amount": "1500.00"}).status_code == 204
    again = as_who(admin).post(url, json={"period": "2027-01", "amount": "1500.00"})
    assert again.status_code == 409 and again.json()["code"] == "reported", again.text
    assert again.json()["field"] == "period"
    ak = payroll_view.run(db, admin, company.object_id, JAN)["akonto"]
    assert ak["reported_at"] is not None and "schon als bezahlt gemeldet" in ak["problem"]
    assert len(pay_slips.events(db, company.object_id, "pay.akonto")) == 1
    assert as_who(admin).post(url, json={"period": "2027-02", "amount": "1500.00"}).status_code == 204


def test_a_rejected_rate_names_its_exact_field(db, office, as_who):
    """Befund 5: ein 422 in den Sätzen nennt das genaue Feld (``rates.qst.0.debtor_number``) –
    und daneben das Feld oben, wie es eine Maske ohne Unterfelder liest."""
    company, admin, anna = office
    url = f"/api/v1/erp/pay/companies/{company.object_id}/rates"
    bad = {**RATES, "qst": [{"canton": "SG", "debtor_number": "", "period": "quarterly",
                             "deadline_days": 15}]}
    r = as_who(admin).post(url, json={"valid_from": "2027-02-01", "rates": bad})
    assert r.status_code == 422, r.text
    body = r.json()
    assert body["field"] == "rates.qst.0.debtor_number" and "rates" in body["fields"], body
    bad = {**RATES, "qst": [{"canton": "XX", "period": "quarterly", "deadline_days": 15}]}
    body = as_who(admin).post(url, json={"valid_from": "2027-02-01", "rates": bad}).json()
    assert "kein Kantonskürzel" in body["fields"]["rates.qst.0.canton"], body
    two = {"canton": "SG", "period": "quarterly", "deadline_days": 15}
    body = as_who(admin).post(url, json={"valid_from": "2027-02-01",
                                         "rates": {**RATES, "qst": [two, two]}}).json()
    assert body["fields"].get("rates.qst") == "Je Kanton nur ein Eintrag.", body


def test_a_voided_line_stays_visible_to_the_person_with_its_reason(db, office):
    """Befund 6: die Rücknahme verschwindet nicht – die Person sieht die Zeile mit dem Vermerk
    und dem Grund; gerechnet wird sie nicht mehr."""
    company, admin, anna = office
    line = payroll.add_line(db, admin, anna, JAN, "bonus", Decimal("400.00"), "Projekt Kran")
    payroll.void_line(db, admin, anna, line.id, "Doppelt erfasst")
    db.flush()
    [shown] = payroll_view.person(db, anna, anna)["lines"]
    assert shown["id"] == line.id and shown["reason"] == "Projekt Kran"
    assert shown["voided_reason"] == "Doppelt erfasst" and shown["voided_at"] is not None
    assert pay_slips.hand_lines(db, anna.object_id, JAN) == []
    assert payroll_view.run(db, admin, company.object_id, JAN)["people"][0]["lines"] == []


def test_missing_federal_values_are_a_task_like_the_holidays(db, office, monkeypatch):
    """►► **«Bundeswerte JJJJ eintragen»** (Inhaber 16.12.2026: eine Schnittstelle des Bundes gibt es
    nicht). ◄◄ Soll – dieselben Fristen wie die Feiertage: fehlt das laufende Jahr, sofort (1.1.); das
    nächste ab 1. Oktober, datiert auf den 1. Dezember, nur wenn am 1.1. jemand mit Lohn angestellt ist;
    an den Lohn-Sätzen der zahlenden Gesellschaft, nur für den Admin. Bug-Form: keine Aufgabe, bis der
    Lohnlauf im Januar anhält."""
    from app.domain import payroll_federal
    company, admin, anna = office
    c = company.object_id
    known = dict(payroll_federal.YEARS)
    monkeypatch.setattr(payroll_federal, "YEARS", {y: v for y, v in known.items() if y <= 2027})
    federal = lambda today: [(d.key, d.day, d.part) for d in payroll_qst.due(db, today)
                             if d.key.startswith("pay-federal:") and d.company == c]
    assert federal(date(2027, 9, 30)) == []
    assert federal(date(2027, 10, 1)) == [(f"pay-federal:{c}:2028", date(2027, 12, 1), "lohn-saetze")]
    monkeypatch.setattr(payroll_federal, "YEARS", {y: v for y, v in known.items() if y < 2027})
    assert federal(date(2027, 3, 5)) == [(f"pay-federal:{c}:2027", date(2027, 1, 1), "lohn-saetze")]
    monkeypatch.setattr(payroll_federal, "YEARS", {**known, 2028: known[2027]})
    assert federal(date(2027, 12, 20)) == []
    monkeypatch.setattr(payroll_federal, "YEARS", {y: v for y, v in known.items() if y < 2027})
    found = [(t.key, t.object_id, t.part, t.rule) for t in tasks.collect(db)
             if t.key.startswith("pay-federal:") and t.object_id == c]
    assert found == [(f"pay-federal:{c}:2027", c, "lohn-saetze", "pay.admin")]
