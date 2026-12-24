"""►►► **Die MWST eines Quartals über den echten Weg** (Buchhaltung 1a) – Rechnung, Zahlung, Einkauf, Spesen, Lohn, von Hand. ◄◄◄

Die Rechnung selbst prüft ``test_mwst_abrechnung`` (rein); hier steht, dass die Dienste ihr das Richtige geben: Soll A2 · A4 ·
A5 · A8 aus ``docs/konzept/buchhaltung-start.md`` §5."""

from datetime import date
from decimal import Decimal as D

import pytest

from app.core import clock as uhr
from app.domain.errors import Conflict, Forbidden, Invalid, NotFound
from app.models import Log, MoneyEvent, VatEntry
from app.schemas.money import ServiceIn
from app.services import expenses, invoices, payments, payroll, payroll_time, periods, sites, staff_facts, vat_returns
from app.services import money as beleg
from tests.test_ausgaben import _bill, _paper, _supplier
from tests.test_lohn_d2a import JAN, _release, clock, office  # noqa: F401 – die Fixtures
from tests.test_lohn_d2b import _receipt
from tests.test_zahlungen import _invoiced, _order, _pay, as_who, db, line, staff  # noqa: F401


@pytest.fixture
def on(monkeypatch):
    def go(y, m, d):
        monkeypatch.setattr(uhr, "today", lambda: date(y, m, d))
    go(2027, 3, 10)
    return go


def home(db):  # noqa: F811
    return sites.find_operator(db).object_id


def vat(db, staff, quarter="2027-Q1"):  # noqa: F811
    got = vat_returns.view(db, staff, home(db), quarter)
    return got, {ln["box"]: ln for ln in got["lines"]}


def test_an_empty_quarter_owes_nothing(db, staff, on):  # noqa: F811
    got, lines = vat(db, staff)
    assert (got["payable"], got["due"], got["provisional"]) == (D("0"), date(2027, 5, 31), True)
    assert list(lines) == ["299", "399", "479", "500"]


def test_an_invoice_counts_once_and_its_payment_never(db, staff, on):  # noqa: F811
    _, v = _invoiced(db, staff, line(quantity="1", price="1000.00"))
    _pay(db, staff, v, "1081.00")
    got, lines = vat(db, staff)
    assert (lines["200"]["net"], lines["303"]["tax"], got["payable"]) == (D("1000.00"), D("81.00"), D("81.00"))
    [item] = lines["200"]["items"]
    paper = db.query(MoneyEvent).filter(MoneyEvent.voucher_id == v.id, MoneyEvent.kind == "invoice").one()
    assert item["object_id"] and item["day"] == paper.doc_date and item["word"].startswith("Rechnung")


def test_a2_the_prepayment_in_march_and_its_invoice_in_april(db, staff, on):  # noqa: F811
    order = _order(db, staff, line(quantity="1", price="1000.00"))
    _pay(db, staff, beleg.voucher_of(db, order), "500.00")
    on(2027, 4, 6)
    invoices.release(db, staff, order.object_id, ServiceIn())
    assert vat(db, staff)[1]["200"]["net"] == D("462.53")
    q2 = vat(db, staff, "2027-Q2")[1]
    assert q2["200"]["net"] == D("537.47")
    assert "Vorauszahlung schon abgerechnet" in {i["note"] for i in q2["200"]["items"]}


def test_a4_a_prepayment_reversed_later_leaves_the_old_quarter(db, staff, on):  # noqa: F811
    order = _order(db, staff, line(quantity="1", price="1000.00"))
    paid = _pay(db, staff, beleg.voucher_of(db, order), "1081.00")
    on(2027, 4, 6)
    payments.reverse(db, staff, paid.id, reason="Doppelt erfasst")
    assert vat(db, staff)[0]["payable"] == D("81.00")
    assert vat(db, staff, "2027-Q2")[0]["payable"] == D("-81.00")


def _buy(db, staff, number="R-1", **kw):  # noqa: F811
    order = _order(db, staff)
    return expenses.book(db, staff, order.object_id, _bill(
        _paper(db, order.object_id, name=number), _supplier(db, f"Lieferant {number}").object_id, number=number,
        taxes=[("normal", "32.00")], **kw), at_order=True)


def test_purchases_at_an_order_are_400_and_office_costs_405(db, staff, on):  # noqa: F811
    _buy(db, staff, day=date(2027, 3, 1))
    doc = _paper(db, home(db), name="Büro")
    expenses.book(db, staff, home(db), _bill(doc, _supplier(db, "Papeterie").object_id, number="P-1", cost_kind="office",
                                             taxes=[("normal", "32.00")], day=date(2027, 3, 1)), at_order=False)
    got, lines = vat(db, staff)
    assert (lines["400"]["tax"], lines["405"]["tax"], got["payable"]) == (D("32.00"), D("32.00"), D("-64.00"))
    assert lines["510"]["tax"] == D("64.00") and "500" not in lines


def test_a5_a_late_supplier_invoice_counts_in_the_open_quarter_and_says_so(db, staff, on):  # noqa: F811
    on(2027, 6, 2)
    periods.close(db, staff, home(db), date(2027, 3, 31))
    _buy(db, staff, day=date(2027, 3, 12))
    assert "400" not in vat(db, staff)[1]
    [item] = vat(db, staff, "2027-Q2")[1]["400"]["items"]
    assert item["tax"] == D("32.00") and "Beleg vom 12.03.2027" in item["note"]


def test_what_is_missing_names_the_paper(db, staff, on):  # noqa: F811
    doc = _paper(db, home(db), name="Unverbucht")
    found = {m["object_id"]: m["word"] for m in vat(db, staff)[0]["missing"]}
    assert found[doc.object_id] == "Lieferantenrechnung buchen"
    other = _supplier(db, "Unsere Zweite", own=True)
    elsewhere = _paper(db, other.object_id, name="Der Zweiten")
    assert elsewhere.object_id not in {m["object_id"] for m in vat(db, staff)[0]["missing"]}


# ── Von Hand ────────────────────────────────────────────────────────────────────────────────────────

def _enter(db, staff, **kw):  # noqa: F811
    data = {"quarter": "2027-Q1", "box": "410", "amount": D("81.00"), "reason": "Hebezeug von vor der Gründung",
            "document": None, "cost_kind": "office", **kw}
    data["document"] = data["document"] or _paper(db, home(db), art="Quittung", name="Alt").object_id
    return vat_returns.enter(db, staff, home(db), **data)


def test_by_hand_with_reason_and_paper_and_taken_back_once(db, staff, on):  # noqa: F811
    row = _enter(db, staff)
    got, lines = vat(db, staff)
    assert got["payable"] == D("-81.00") and lines["410"]["items"][0]["entry"] == row.id
    logged = str([r.changes for r in db.query(Log).filter(Log.table_name == "vat_entries")])
    assert "81.00" not in logged and "Hebezeug" not in logged and "[geheim]" in logged
    vat_returns.void(db, staff, home(db), row.id, "Falscher Beleg")
    assert vat(db, staff)[0]["payable"] == 0 and db.query(VatEntry).filter(
        VatEntry.company_object_id == home(db)).count() == 2
    with pytest.raises(Conflict):
        vat_returns.void(db, staff, home(db), row.id, "Nochmals")
    with pytest.raises(NotFound):
        vat_returns.void(db, staff, home(db), 0, "Gibt es nicht")


@pytest.mark.parametrize("field,value", [("box", "400"), ("amount", D(0)), ("reason", " "), ("quarter", "2027"),
                                         ("quarter", "2026-Q4"), ("document", 999_999_998), ("cost_kind", "xyz")])
def test_by_hand_every_rejection_names_its_field(db, staff, on, field, value):  # noqa: F811
    with pytest.raises(Invalid) as e:
        _enter(db, staff, **{field: value})
    assert e.value.field == field


def test_a8_only_the_admin(db, staff, on, as_who, make_person):  # noqa: F811
    path = f"/api/v1/erp/companies/{home(db)}/vat"
    ok = as_who(staff).get(path)
    assert ok.status_code == 200 and ok.json()["quarter"] == "2027-Q1" and ok.json()["quarters"] == ["2027-Q1"]
    clerk = make_person("employee", competences=["buero"])
    assert as_who(clerk).get(path).status_code == 403
    assert as_who(clerk).post(f"{path}/entries", json={}).status_code == 403
    with pytest.raises(Forbidden):
        vat_returns.view(db, clerk, home(db), None)


# ── Spesen und Privatanteil (Lohn) ──────────────────────────────────────────────────────────────────

def _of(db, admin, company, quarter="2027-Q1"):  # noqa: F811
    got = vat_returns.view(db, admin, company.object_id, quarter)
    return got, {ln["box"]: ln for ln in got["lines"]}


def test_the_tax_on_a_receipt_comes_back_and_leaves_with_its_line(db, office, clock):  # noqa: F811
    company, admin, anna = office
    doc = _receipt(db, anna, anna)
    assert "Spesenquittung bestätigen" in {m["word"] for m in _of(db, admin, company)[0]["missing"]}

    def confirm(vat_amount):
        return payroll_time.confirm_expense(db, admin, anna, doc.object_id, payroll_time.ExpenseIn(
            D("86.40"), "travel", date(2027, 1, 18), "", D(vat_amount)))
    with pytest.raises(Invalid) as e:
        confirm("7.00")
    assert e.value.field == "vat"
    row = confirm("6.47")
    db.flush()
    got, lines = _of(db, admin, company)
    assert lines["405"]["tax"] == D("6.47") and lines["405"]["items"][0]["object_id"] == doc.object_id
    assert "Spesenquittung bestätigen" not in {m["word"] for m in got["missing"]}
    assert "6.47" not in str([r.changes for r in db.query(Log).filter(Log.table_name == "pay_lines")])
    payroll.void_line(db, admin, anna, row.id, "Falsch")
    assert _of(db, admin, company)[0]["payable"] == 0


def _car(db, admin, anna, price, *, day=JAN):  # noqa: F811
    staff_facts.write(db, admin, anna, kind="company_car", value={"price": price}, valid_from=day)


def test_the_private_use_of_the_car_comes_from_the_payslip_and_counts_the_difference(db, office, clock):  # noqa: F811
    """A7: der Lohn rechnet 0.9 % des Kaufpreises (Bruttolohn, nach dem Netto wieder ab), die MWST liest ihn."""
    company, admin, anna = office
    [plain] = payroll.preview(db, admin, company.object_id, JAN)
    _car(db, admin, anna, "43000.00")
    [pm] = payroll.preview(db, admin, company.object_id, JAN)
    assert {ln["kind"]: ln["amount"] for ln in pm.slip["earnings"]}["benefit_car"] == "387.00"
    assert D(pm.slip["gross"]) == D(plain.slip["gross"]) + 387
    assert [ln["amount"] for ln in pm.slip["after_net"] if ln["kind"] == "benefit_back"] == ["-387.00"]
    assert D(pm.slip["payout"]) < D(plain.slip["payout"]), "Beiträge auf den Privatanteil, aber kein Geld dafür"
    _release(db, admin, company)
    got, lines = _of(db, admin, company)
    assert (lines["200"]["net"], got["booked"]) == (D("358.00"), D("29.00"))
    row = staff_facts.at(db, anna.object_id, "company_car", JAN)
    staff_facts.write(db, admin, anna, kind="company_car", value={"price": "10000.00"}, valid_from=JAN, correction=True)
    assert row is not None
    _release(db, admin, company)
    got, lines = _of(db, admin, company)
    assert got["booked"] == D("11.24") and len(lines["200"]["items"]) == 2, "150 (Mindestbetrag): 387 und minus 237"


def test_money_from_before_the_invoice_read_in_late_is_said(db, staff, on):  # noqa: F811
    """Zahlung vom 30.3., Rechnung vom 2.4., eingelesen danach: die Steuer gehörte ins erste Quartal (MWSTG 40)."""
    on(2027, 4, 2)
    _, v = _invoiced(db, staff, line(quantity="1", price="1000.00"))
    on(2027, 4, 6)
    payments.record(db, staff, v, day=date(2027, 3, 30), amount=D("1081.00"), method="cash")
    hint, = vat(db, staff, "2027-Q2")[0]["early"]
    assert "30.03.2027" in hint["word"] and "02.04.2027" in hint["word"] and hint["object_id"]
    assert vat(db, staff)[0]["early"] == []
    _, other = _invoiced(db, staff, line(quantity="1", price="500.00"))
    _pay(db, staff, other, "540.50")
    assert len(vat(db, staff, "2027-Q2")[0]["early"]) == 1, "eine Zahlung nach der Rechnung ist gewöhnlich"
