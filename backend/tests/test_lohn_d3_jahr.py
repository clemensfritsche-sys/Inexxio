"""►►► **Lohn, Durchlauf 3 B – das Jahresende gegen die Datenbank** (``tests/payroll_cases/d3_soll.md``
§3–§5). ◄◄◄

Gerechnet wird in ``domain/payroll_year`` (rein, ``test_lohn_d3_jahr_rechnung``); hier geprüft wird,
was eine Tabelle braucht: freigebbar erst mit jeder Datei, Papier mit Schloss und ohne Beträge,
Rektifikat, Jahreslisten mit Akonto-Betrag (geheim im Log), die Türen und die Aufgaben.
"""

import re
from datetime import date, datetime
from decimal import Decimal

import pytest

from app.domain.errors import Conflict, Invalid
from app.core import clock as uhr
from app.core.clock import ZONE
from app.models import Attachment, Log
from app.services import pay_slips
from app.services import access, ai_tools, attachments, documents, payroll, payroll_qst, payroll_year, tasks
from tests.factories import new_person
from tests.test_lohn_d2a import as_who, clock, office  # noqa: F401 – die Fixtures

YEAR = 2027


def _month(db, admin, company, clock, m, file=True):  # noqa: F811
    month = date(YEAR, m, 1)
    clock["t"] = datetime(YEAR, m, 20, 9, 0, tzinfo=ZONE)
    shown = {p.person.object_id: p.checksum
             for p in payroll.preview(db, admin, company.object_id, month) if p.checksum}
    payroll.release(db, admin, company.object_id, month, shown)
    db.flush()
    if file:
        payroll.make_file(db, admin, company.object_id, month)
        db.flush()


def _year(db, admin, company, clock, last_filed=12):  # noqa: F811
    for m in range(1, 13):
        _month(db, admin, company, clock, m, file=m <= last_filed)
    clock["t"] = datetime(YEAR + 1, 1, 5, 9, 0, tzinfo=ZONE)


def _cert(db, anna, company):
    return payroll_year.certificate(db, anna, company.object_id, YEAR)


def _keys(db, company, *prefixes):
    return sorted(x.key for x in tasks.collect(db) if x.key.split(":")[0] in prefixes
                  and str(company.object_id) in x.key)


# ── Lohnausweis ───────────────────────────────────────────────────────────────────

def test_the_certificate_waits_until_every_slip_is_in_a_file(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _year(db, admin, company, clock, last_filed=11)
    view = _cert(db, anna, company)
    assert view.problem == "Die Abrechnung Dezember 2027 steht noch in keiner Zahlungsdatei."
    with pytest.raises(Conflict) as e:
        payroll_year.release_certificate(db, admin, anna, company.object_id, YEAR, view.checksum)
    assert (e.value.code, e.value.field) == ("not_filed", "year")
    assert _keys(db, company, "pay-cert") == []                     # noch keine Aufgabe
    payroll.make_file(db, admin, company.object_id, date(YEAR, 12, 1))
    db.flush()
    assert _cert(db, anna, company).problem is None
    assert _keys(db, company, "pay-cert") == [f"pay-cert:{company.object_id}:{anna.object_id}:{YEAR}"]


def test_release_files_a_locked_paper_without_amounts_and_an_event_without_amounts(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _year(db, admin, company, clock)
    view = _cert(db, anna, company)
    assert view.data["shown"]["1"] == 13 * 6700 and view.data["shown"]["8"] == 87100
    with pytest.raises(Conflict) as stale:
        payroll_year.release_certificate(db, admin, anna, company.object_id, YEAR, "0" * 64)
    assert stale.value.code == "stale"
    doc = payroll_year.release_certificate(db, admin, anna, company.object_id, YEAR, view.checksum)
    db.flush()
    assert doc.art == "Lohnausweis" and anna.object_id in doc.viewers
    assert not re.search(r"\d{3,}", str({k: v for k, v in doc.facts.items() if k != "year"}))
    assert documents.field_document(db, anna.object_id, "pay.certificate", f"pay:{YEAR}").id == doc.id
    refs = documents.refs_of(db, [doc.id])[doc.id]
    assert access.may(anna, refs, viewers=doc.viewers) and access.may(admin, refs, viewers=doc.viewers)
    assert not access.may(new_person(db, "employee"), refs, viewers=doc.viewers)
    assert not access.may(ai_tools.reader(), refs, viewers=doc.viewers)
    [event] = pay_slips.events(db, anna.object_id, "pay.certificate")
    assert set(event.payload) == {"year", "company", "document", "slips", "head"}
    assert "6700" not in str(event.payload) and "87100" not in str(event.payload)
    assert _cert(db, anna, company).current and _keys(db, company, "pay-cert") == []
    with pytest.raises(Conflict) as twice:
        payroll_year.release_certificate(db, admin, anna, company.object_id, YEAR,
                                         _cert(db, anna, company).checksum)
    assert twice.value.code == "released"


def test_a_changed_master_record_makes_a_rectification_that_replaces_the_old(db, office, clock):  # noqa: F811
    """Rz 66a: ein neuer Lohnausweis ersetzt den alten – Bemerkung mit dem Datum, ``replace``."""
    company, admin, anna = office
    _year(db, admin, company, clock)
    first = payroll_year.release_certificate(db, admin, anna, company.object_id, YEAR,
                                             _cert(db, anna, company).checksum)
    db.flush()
    anna.last_name = "Neuname"
    db.flush()
    view = _cert(db, anna, company)
    assert not view.current
    assert _keys(db, company, "pay-cert") != []                      # wieder offen
    [done] = pay_slips.events(db, anna.object_id, "pay.certificate")
    d = uhr.local_day(done.at)
    assert view.data["remarks"][0] == f"Dieser Lohnausweis ersetzt den Lohnausweis vom {d.day}.{d.month}.{d.year}."
    clock["t"] = datetime(YEAR + 1, 1, 9, 9, 0, tzinfo=ZONE)
    second = payroll_year.release_certificate(db, admin, anna, company.object_id, YEAR,
                                              _cert(db, anna, company).checksum)
    db.flush()
    assert documents.field_document(db, anna.object_id, "pay.certificate", f"pay:{YEAR}").id == second.id
    assert documents.hanging_at(db, [first.id])[first.id] == second.object_id   # hängt am neuen
    assert "ersetzt den Lohnausweis" in _cert(db, anna, company).data["remarks"][0]
    from app.services import payroll_view
    [shown] = payroll_view.person(db, anna, anna)["certificates"]             # nur der gültige
    assert (shown["year"], shown["company"], shown["document"]) == (YEAR, company.object_id,
                                                                    second.object_id)


# ── Jahreslisten ─────────────────────────────────────────────────────────────────

def test_the_ahv_list_reconciles_the_akonto_amounts_and_files_a_paper_for_the_admin(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _year(db, admin, company, clock)
    for m in range(1, 13):
        payroll_qst.akonto(db, admin, company.object_id, f"{YEAR}-{m:02d}", Decimal("800.00"))
    db.flush()
    view = payroll_year.year_list(db, company.object_id, YEAR, "ahv")
    assert view.problem is None and view.data["akonto_total"] == "9600.00"
    total = sum(Decimal(c["amount"]) for c in view.data["contributions"])
    assert Decimal(view.data["balance"]) == total - Decimal("9600.00")
    assert view.data["totals"]["ahv_base"] == "87100.00"
    due = _keys(db, company, "pay-year")
    assert f"pay-year:{company.object_id}:{YEAR}-ahv" in due
    doc = payroll_year.release_list(db, admin, company.object_id, YEAR, "ahv", view.checksum)
    db.flush()
    assert doc.art == "AHV-Lohnbescheinigung" and anna.object_id not in (doc.viewers or [])
    refs = documents.refs_of(db, [doc.id])[doc.id]
    assert access.may(admin, refs, viewers=doc.viewers)
    assert not access.may(anna, refs, viewers=doc.viewers)
    assert documents.field_document(db, company.object_id, "pay.year", f"pay:{YEAR}-ahv").id == doc.id
    [event] = pay_slips.events(db, company.object_id, "pay.year")
    # Keine Beträge im Ereignis – je Wert geprüft, nicht als Textstück (eine Objektnummer wie
    # 100001800 enthielte «800»).
    def leaves(v):
        if isinstance(v, dict):
            return [x for w in v.values() for x in leaves(w)]
        if isinstance(v, list):
            return [x for w in v for x in leaves(w)]
        return [v]
    amounts = {"800", "800.00", "9600", "9600.00", 800, 9600}
    assert not amounts & set(map(lambda x: x if isinstance(x, (int, str)) else str(x),
                                 leaves(event.payload)))
    assert f"pay-year:{company.object_id}:{YEAR}-ahv" not in _keys(db, company, "pay-year")


def test_the_akonto_amount_is_secret_in_the_log_and_not_in_the_event(db, office, clock):  # noqa: F811
    """Bug-Form: ohne ``SECRET_BY_TABLE["pay_akontos"]`` stünde der Betrag im Klartext."""
    company, admin, anna = office
    payroll_qst.akonto(db, admin, company.object_id, f"{YEAR}-01", Decimal("1234.55"))
    db.flush()
    entry = db.query(Log).filter(Log.table_name == "pay_akontos").one()
    assert entry.changes["amount"] == "[geheim]"
    [event] = pay_slips.events(db, company.object_id, "pay.akonto")
    assert "1234.55" not in str(event.payload) and "1234.55" not in str(entry.changes)
    assert payroll_qst.akonto_amounts(db, company.object_id, YEAR) == {f"{YEAR}-01": Decimal("1234.55")}


@pytest.mark.parametrize("amount", [Decimal(0), Decimal("-1"), Decimal("1.005"), None])
def test_an_akonto_needs_a_positive_amount_in_cents(db, office, amount):  # noqa: F811
    company, admin, anna = office
    with pytest.raises(Invalid) as e:
        payroll_qst.akonto(db, admin, company.object_id, f"{YEAR}-01", amount)
    assert e.value.field == "amount"


def test_the_suva_list_takes_the_admins_expected_sum_on_the_paper_not_in_the_event(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _year(db, admin, company, clock)
    view = payroll_year.year_list(db, company.object_id, YEAR, "suva")
    assert view.data["expected"]["proposal"] == "87100.00"          # Vertrag läuft über den 1.1.
    doc = payroll_year.release_list(db, admin, company.object_id, YEAR, "suva", view.checksum,
                                    Decimal("91234.00"))
    db.flush()
    raw = attachments.bytes_of(db.get(Attachment, doc.file_id)).decode()
    assert "91&#x27;234.00" in raw and "eingetragen vom Arbeitgeber" in raw
    [event] = pay_slips.events(db, company.object_id, "pay.year")
    assert "91234" not in str(event.payload)
    with pytest.raises(Invalid):
        payroll_year.release_list(db, admin, company.object_id, YEAR, "ahv",
                                  payroll_year.year_list(db, company.object_id, YEAR, "ahv").checksum,
                                  Decimal("1"))


# ── Die Türen ─────────────────────────────────────────────────────────────────────

def test_the_routes_of_the_year_end(db, office, clock, as_who):  # noqa: F811
    company, admin, anna = office
    _year(db, admin, company, clock)
    cert = f"/api/v1/erp/records/{anna.object_id}/pay/certificates/{company.object_id}/{YEAR}"
    assert as_who(anna).get(cert).status_code == 403
    shown = as_who(admin).get(cert)
    assert shown.status_code == 200, shown.text
    body = shown.json()
    assert body["kind"] == "certificate" and body["problem"] is None and not body["current"]
    done = as_who(admin).post(cert + "/release", json={"checksum": body["checksum"]})
    assert done.status_code == 200, done.text
    assert done.json()["current"] and done.json()["released_document"]
    lst = f"/api/v1/erp/pay/companies/{company.object_id}/years/{YEAR}/suva"
    view = as_who(admin).get(lst).json()
    bad = as_who(admin).post(lst + "/release", json={"checksum": view["checksum"], "expected": "-5"})
    assert bad.status_code == 422
    ok = as_who(admin).post(lst + "/release", json={"checksum": view["checksum"], "expected": "90000"})
    assert ok.status_code == 200, ok.text
    assert as_who(admin).get(f"/api/v1/erp/pay/companies/{company.object_id}/years/{YEAR}/x"
                             ).status_code == 404
    akonto = f"/api/v1/erp/pay/companies/{company.object_id}/akonto"
    assert as_who(admin).post(akonto, json={"period": f"{YEAR + 1}-01"}).status_code == 422


# ── Aufgaben am Jahresende ────────────────────────────────────────────────────────

def test_the_year_end_tasks_are_for_the_admin_only_and_carry_no_amount(db, office, clock):  # noqa: F811
    company, admin, anna = office
    for m in range(1, 12):
        _month(db, admin, company, clock, m)
    clock["t"] = datetime(YEAR, 12, 2, 9, 0, tzinfo=ZONE)
    new_year = _keys(db, company, "pay-rates", "pay-tariff", "pay-year")
    assert f"pay-rates:{company.object_id}:{YEAR + 1}" in new_year    # Sätze mit Stichtag 1.1.
    assert not any(k.startswith("pay-tariff") for k in new_year)       # keine QST-Person
    found = [x for x in tasks.collect(db) if x.key.split(":")[0] in ("pay-rates", "pay-year")
             and str(company.object_id) in x.key]
    assert all(x.rule == "pay.admin" for x in found)
    assert {(x.since.astimezone(ZONE).date(), x.timing.due) for x in found if x.key.startswith("pay-rates")} == {
        (date(YEAR, 12, 1), date(YEAR, 12, 31))}
    assert not any(re.search(r"\d+\.\d\d", x.key) for x in found)
    clock["t"] = datetime(YEAR, 11, 30, 9, 0, tzinfo=ZONE)
    assert not any(k.startswith("pay-rates") for k in _keys(db, company, "pay-rates"))


# ── Invariante I16 (§4.4) ─────────────────────────────────────────────────────────

def test_i16_every_year_list_is_the_sum_of_the_slips(db, office, clock, monkeypatch):  # noqa: F811
    """Die Liste = Σ Abrechnungen, auf den Rappen – mit unabhängigem SQL geprüft; die Bug-Form
    (eine Liste, die eine Abrechnung verliert) schlägt an."""
    from app.domain import payroll_year as py
    from tests import invariants
    company, admin, anna = office
    for m in range(1, 4):
        _month(db, admin, company, clock, m)
    [found] = invariants.run(db, only={"I16"})
    assert found.ok, found.violations
    real = py.PersonYear.total
    monkeypatch.setattr(py.PersonYear, "total", lambda self, key: real(self, key) - Decimal("0.05"))
    [found] = invariants.run(db, only={"I16"})
    assert not found.ok and "ahv.ahv_due" in found.violations[0]
