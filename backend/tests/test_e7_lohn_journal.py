"""►►► **E7 – Lohn als Geldereignis, die Zahlungsdatei zu zweit** (Bauplan E7, R69, Tor T11). ◄◄◄

Abnahme: (1) derselbe Lohnlauf, dieselben Prüfsummen; (2) die Freigabe schreibt ein Geldereignis «Lohnlauf» ohne
Beträge im Log; (3) die Zahlungsdatei verlangt die zweite Person, wenn eine gesetzt ist – sonst allein
(Inhaber 21.12.2026); (4) bestätigte Spesen stehen im Journal.
"""

import base64
import io
from datetime import date
from decimal import Decimal as D

import pytest

from app.domain import gates
from app.domain import pay_check as pc
from app.domain.errors import Conflict, Forbidden, Invalid
from app.models import Log, MoneyEvent, MoneyLine, Period, WageSlip
from app.services import documents, pay_journal, payroll, payroll_time, payroll_view, signing
from tests.factories import new_person
from tests.test_lohn_d2a import JAN, _release, _shown, clock, office  # noqa: F401
from tests.test_lohn_d2b import _receipt


def _png() -> str:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (60, 20), (20, 20, 20)).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _events(db, company, kind):
    return db.query(MoneyEvent).filter(MoneyEvent.company_object_id == company.object_id,
                                       MoneyEvent.kind == kind).order_by(MoneyEvent.id).all()


def _treuhand(db, admin, company):
    """Die zweite Person: ein Treuhänder von aussen, mit E-Mail."""
    t = new_person(db, "user", first_name="Tina", last_name="Treu", email="treu@treuhand.ch")
    db.flush()
    pay_journal.set_checker(db, admin, company.object_id, t.object_id)
    db.flush()
    return t


def _sign(db, doc, person):
    signing.ask(db, doc, [person.object_id])
    signing.sign(db, doc, person.object_id, _png())
    db.flush()


# ── (1)(2) Der Lohnlauf im Journal, ohne Beträge ────────────────────────────────────────────

def test_a_release_writes_one_payroll_event_without_amounts(db, office):  # noqa: F811
    company, admin, anna = office
    before = _shown(db, admin, company)
    [row] = _release(db, admin, company)
    assert row.checksum == before[anna.object_id]          # derselbe Lauf, dieselbe Prüfsumme
    [event] = _events(db, company, "payroll")
    assert row.money_event_id == event.id and event.journal_no >= 1
    assert event.doc_date == date(2027, 1, 25) and event.period == JAN and event.currency == "CHF"
    assert event.voucher_id is None and event.party_object_id is None
    assert db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id).count() == 0
    # Im Log steht das Geldereignis – aber kein Betrag des Lohns.
    rows = db.query(Log).filter(Log.table_name == "money_events", Log.row_key == str(event.id)).all()
    assert rows and all(row.slip["payout"] not in str(r.changes) for r in rows)
    [released] = db.query(Log).filter(Log.event == "pay.released").all()
    assert released.payload["journal_no"] == event.journal_no
    assert payroll_view.run(db, admin, company.object_id, JAN)["journal_no"] == [event.journal_no]


def test_releasing_the_same_slips_again_writes_no_second_event(db, office):  # noqa: F811
    company, admin, anna = office
    _release(db, admin, company)
    assert _release(db, admin, company) == []
    assert len(_events(db, company, "payroll")) == 1


def test_a_payroll_in_a_closed_period_is_booked_in_the_next_open_one(db, office):  # noqa: F811
    company, admin, anna = office
    db.add(Period(company_object_id=company.object_id, closed_until=date(2027, 1, 31), created_by=admin.id))
    db.flush()
    _release(db, admin, company)
    [event] = _events(db, company, "payroll")
    assert event.doc_date == date(2027, 1, 25) and event.period == date(2027, 2, 1)


# ── (3) Die Zahlungsdatei: allein ohne zweite Person, sonst nur mit ihrer Unterschrift ──────

def test_without_a_second_person_the_file_goes_alone_and_is_journaled(db, office):  # noqa: F811
    company, admin, anna = office
    _release(db, admin, company)
    doc, _ = payroll.make_file(db, admin, company.object_id, JAN)
    db.flush()
    [event] = _events(db, company, "payment_file")
    assert event.document_id == doc.id and event.doc_date == date(2027, 1, 22)
    view = payroll_view.run(db, admin, company.object_id, JAN)
    assert view["checker"] is None and view["file_problem"] is None
    assert view["files"][0]["journal_no"] == event.journal_no


def test_with_a_second_person_the_file_waits_for_her_signature(db, office):  # noqa: F811
    company, admin, anna = office
    treu = _treuhand(db, admin, company)
    _release(db, admin, company)
    with pytest.raises(Conflict) as e:
        payroll.make_file(db, admin, company.object_id, JAN)
    assert e.value.code == "gate_T11" and "Zahlungsauftrag erstellen" in str(e.value)
    order = pay_journal.make_order(db, admin, company.object_id, JAN)
    db.flush()
    assert signing_blocks(db, order) == [treu.object_id]
    assert set(order.viewers) == {admin.object_id, treu.object_id}
    view = payroll_view.run(db, admin, company.object_id, JAN)
    assert view["order"] == {"state": "waiting", "document": order.object_id}
    assert "Unterschrift von «Tina Treu»" in view["file_problem"]
    with pytest.raises(Conflict, match="wartet auf die Unterschrift"):
        payroll.make_file(db, admin, company.object_id, JAN)
    with pytest.raises(Invalid, match="schon den Zahlungsauftrag"):
        pay_journal.make_order(db, admin, company.object_id, JAN)
    _sign(db, order, treu)
    assert payroll_view.run(db, admin, company.object_id, JAN)["file_problem"] is None
    doc, _ = payroll.make_file(db, admin, company.object_id, JAN)
    db.flush()
    [filed] = db.query(Log).filter(Log.event == "pay.file").all()
    assert filed.payload["order"] == order.object_id
    assert _events(db, company, "payment_file")[0].document_id == doc.id


def signing_blocks(db, doc):
    from app.services import a4
    return a4.signers_on(documents.raw_of(db, doc).decode("utf-8"))


def test_the_paper_shows_each_payout_and_the_total(db, office):  # noqa: F811
    company, admin, anna = office
    _treuhand(db, admin, company)
    [row] = _release(db, admin, company)
    order = pay_journal.make_order(db, admin, company.object_id, JAN)
    from html import unescape
    html = unescape(documents.raw_of(db, order).decode("utf-8")).replace("\xa0", " ")
    payout = f"{D(row.slip['payout']):,.2f}".replace(",", "'")
    assert "Zahlungsauftrag" in html and anna.display_name in html and payout in html
    assert "22. Januar 2027" in html


def test_a_declined_or_outdated_order_needs_a_new_one(db, office, clock):  # noqa: F811
    company, admin, anna = office
    treu = _treuhand(db, admin, company)
    _release(db, admin, company)
    order = pay_journal.make_order(db, admin, company.object_id, JAN)
    signing.ask(db, order, [treu.object_id])
    signing.decline(db, order, treu.object_id, "Betrag prüfen")
    db.flush()
    with pytest.raises(Conflict, match="abgelehnt"):
        payroll.make_file(db, admin, company.object_id, JAN)
    second = pay_journal.make_order(db, admin, company.object_id, JAN)
    _sign(db, second, treu)
    # Ändert sich die Auszahlung danach, gilt der Auftrag nicht mehr.
    payroll.add_line(db, admin, anna, JAN, "bonus", D("100.00"), "Einsatz")
    db.flush()
    _release(db, admin, company)
    with pytest.raises(Conflict, match="geändert, was ausbezahlt wird"):
        payroll.make_file(db, admin, company.object_id, JAN)


def test_the_second_person_never_makes_the_file_herself(db, office):  # noqa: F811
    company, admin, anna = office
    pay_journal.set_checker(db, admin, company.object_id, admin.object_id)
    _release(db, admin, company)
    with pytest.raises(Invalid, match="macht darum jemand anderes"):
        pay_journal.make_order(db, admin, company.object_id, JAN)
    with pytest.raises(Conflict, match="macht darum jemand anderes"):
        payroll.make_file(db, admin, company.object_id, JAN)


def test_gate_T11_counter_check(db, office):  # noqa: F811
    """Gegenprobe: ohne das Tor ginge die Datei ohne Unterschrift hinaus."""
    company, admin, anna = office
    _treuhand(db, admin, company)
    _release(db, admin, company)
    with gates.off("T11"):
        doc, _ = payroll.make_file(db, admin, company.object_id, JAN)
    assert doc is not None


def test_only_the_admin_sets_the_second_person_and_she_needs_an_email(db, office):  # noqa: F811
    company, admin, anna = office
    with pytest.raises(Forbidden):
        pay_journal.set_checker(db, anna, company.object_id, anna.object_id)
    nobody = new_person(db, "user")
    nobody.email = ""
    db.flush()
    with pytest.raises(Invalid) as e:
        pay_journal.set_checker(db, admin, company.object_id, nobody.object_id)
    assert e.value.field == "person"
    treu = _treuhand(db, admin, company)
    assert company.pay_checker_object_id == treu.object_id
    pay_journal.set_checker(db, admin, company.object_id, None)
    assert company.pay_checker_object_id is None
    with pytest.raises(Invalid, match="keine zweite Person"):
        pay_journal.make_order(db, admin, company.object_id, JAN)


def test_the_gate_sentences():
    assert pc.second_problem(None, False, pc.Order("none")) is None
    assert pc.second_problem("Tina", False, pc.Order("signed", 1)) is None
    for state in ("none", "waiting", "declined", "changed"):
        assert pc.second_problem("Tina", False, pc.Order(state, 100000123))


# ── (4) Spesen im Journal ───────────────────────────────────────────────────────────────

def test_a_confirmed_receipt_stands_in_the_journal_without_amount(db, office):  # noqa: F811
    company, admin, anna = office
    doc = _receipt(db, anna, anna)
    line = payroll_time.confirm_expense(db, admin, anna, doc.object_id, payroll_time.ExpenseIn(
        D("86.40"), "travel", date(2027, 1, 18)))
    db.flush()
    [event] = _events(db, company, "expenses")
    assert event.document_id == doc.id and event.party_object_id == anna.object_id
    assert event.doc_date == date(2027, 1, 18)
    assert db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id).count() == 0
    [ok] = db.query(Log).filter(Log.event == "pay.expense_ok").all()
    assert ok.payload["journal_no"] == event.journal_no and "86.4" not in str(ok.payload) and "amount" not in ok.payload
    assert line.amount == D("86.40")


def test_journal_numbers_stay_gapless_across_wage_and_expenses(db, office):  # noqa: F811
    company, admin, anna = office
    doc = _receipt(db, anna, anna)
    payroll_time.confirm_expense(db, admin, anna, doc.object_id, payroll_time.ExpenseIn(
        D("20.00"), "travel", date(2027, 1, 18)))
    _release(db, admin, company)
    payroll.make_file(db, admin, company.object_id, JAN)
    db.flush()
    numbers = [e.journal_no for e in db.query(MoneyEvent).filter(
        MoneyEvent.company_object_id == company.object_id).order_by(MoneyEvent.journal_no)]
    assert numbers == list(range(1, len(numbers) + 1)) and len(numbers) == 3
    assert {s.money_event_id for s in db.query(WageSlip)} == {_events(db, company, "payroll")[0].id}
