"""►►► **Was Buchhalterin und Revisor am 22.12.2026 fanden** – je Befund seine Bug-Form (Buchhaltung 3). ◄◄◄

Geschäftsjahr 2027 statt November 2026: mit EUR-Konto, Anlagen, Spesen und einem Lieferanten, der Geld zurückzahlt."""

# ruff: noqa: F811
from __future__ import annotations

import importlib.util
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import text

from app.core import clock as uhr
from app.core import report
from app.domain import accounts as ac
from app.domain import ledger as lg
from app.domain.errors import Conflict, Invalid
from app.models import BankAccount, BankLine, LedgerPost, Log, MoneyEvent, PayLine, Period, Voucher
from app.schemas.expenses import BillLineIn
from app.schemas.money import ServiceIn
from app.services import (assets, bank, bank_explain, expenses, fx, history, invoices, ledger_close, ledger_view, payments, payroll,
                          payroll_time, periods, sites, tasks, vat_returns)
from app.services import money as beleg
from app.services.ledger import Book
from tests import invariants
from tests.factories import new_person
from tests.test_ausgaben import _bill, _paper, _supplier
from tests.test_bankauszug import OTHER, account, auszug, ntry, read
from tests.test_bankzeilen import accept, month, one, rows, say
from tests.test_e14_kosten import _press
from tests.test_geld import line, make_order
from tests.test_lohn_d2a import _release, clock, office  # noqa: F401
from tests.test_lohn_d2b import _receipt
from tests.test_zahlungen import db, staff  # noqa: F401

D = Decimal
MAR, APR = date(2027, 3, 1), date(2027, 4, 1)


@pytest.fixture
def on(monkeypatch):
    def go(day):
        monkeypatch.setattr(uhr, "today", lambda: day)
    go(date(2027, 3, 10))
    return go


@pytest.fixture
def firm(db):
    return sites.find_operator(db)


def saldo(db, firm):
    book = Book(db, firm)
    assert lg.unbalanced(book.derived) == {}
    return lg.balances(book.postings, date.max.replace(day=1))


def bill(db, staff, firm, who, price, *, number, kind="office", code="normal", currency="CHF", reason=None):
    return expenses.book(db, staff, firm.object_id, _bill(
        _paper(db, firm.object_id, name=number), who.object_id, number=number, cost_kind=kind, currency=currency, reason=reason,
        day=uhr.today(), lines=[BillLineIn(kind="cost", text="x", price=price, tax_code=code)]), at_order=False)


# ── EUR-Konto ───────────────────────────────────────────────────────────────────────────────

def euro(opening, closing, amount, day, own):
    end = {3: 31, 4: 30, 5: 31}[day.month]
    return auszug(f"{day:%Y-%m}-01", f"{day:%Y-%m}-{end}", opening, closing, ntry(amount, day.isoformat(), own=own, ccy="EUR"),
                  iban=OTHER, ccy="EUR")


def rate(db, staff, when, value):
    fx.enter(db, staff, currency="EUR", month=when, rate=value)


@pytest.fixture
def euros(db, staff, firm, on):
    """1'081 EUR kommen im März zu 0.93 herein und gehen im April zu 0.95 hinaus."""
    bank.add_account(db, staff, firm.object_id, OTHER, "EUR")
    rate(db, staff, MAR, "0.93")
    o = make_order(db, staff)
    beleg.add_line(db, o.object_id, line(quantity="1", price="1000.00"))
    beleg.set_currency(db, o.object_id, "EUR")
    invoices.release(db, staff, o.object_id, ServiceIn())
    read(db, staff, firm, euro("0", "1081", "1081.00", date(2027, 3, 10), "X1"))
    accept(db, staff, firm, rows(db, staff, firm, "EUR", when="2027-03")[0])
    return firm


def spend(db, staff, firm, on):
    on(date(2027, 4, 20))
    rate(db, staff, APR, "0.95")
    bill(db, staff, firm, _supplier(db, "Berlin", country="Deutschland"), "1081.00", number="B-1", kind="it", code="none", currency="EUR")
    read(db, staff, firm, euro("1081", "0", "-1081.00", date(2027, 4, 20), "X2"))
    accept(db, staff, firm, rows(db, staff, firm, "EUR", when="2027-04")[0])


def test_the_euro_account_ends_at_zero_francs(db, staff, euros, on):
    spend(db, staff, euros, on)
    periods.close(db, staff, euros.object_id, date(2027, 4, 30))
    got = saldo(db, euros)
    assert account(db, staff, euros, "EUR")["balance"] == 0
    assert ac.BANK_EUR not in got and got[ac.RATES] == D("-21.62") and ac.BRIDGE not in got


def test_the_euro_account_stands_at_the_rate_of_its_month(db, staff, euros, on):
    on(date(2027, 4, 5))
    rate(db, staff, APR, "0.95")
    periods.close(db, staff, euros.object_id, date(2027, 3, 31))
    assert saldo(db, euros)[ac.BANK_EUR] == D("1005.33")
    on(date(2027, 5, 5))
    read(db, staff, euros, auszug("2027-04-01", "2027-04-30", "1081", "1081", iban=OTHER, ccy="EUR", nr=2))
    periods.close(db, staff, euros.object_id, date(2027, 4, 30))              # kein Euro bewegt sich, nur der Kurs
    assert saldo(db, euros)[ac.BANK_EUR] == D("1026.95")


def test_the_rate_of_a_written_month_stays(db, staff, euros, on):
    rate(db, staff, MAR, "0.94")                                              # vorher darf er berichtigt werden
    ledger_close.close(db, staff, euros.object_id, date(2027, 3, 31))
    assert db.query(LedgerPost).filter(LedgerPost.account == ac.BANK_EUR).count()
    with pytest.raises(Conflict, match="festgeschrieben") as e:
        rate(db, staff, MAR, "0.95")
    assert e.value.field == "rate"
    rate(db, staff, APR, "0.95")
    assert ledger_view.view(db, staff, euros.object_id, None)["halt"] is None


def test_a_late_line_of_a_written_month_never_moves_its_rate(db, staff, euros, on):
    """Bug-Form: der April ist mit seiner Kursdifferenz festgeschrieben, danach kommen noch Zeilen vom 30.4. – neu gerechnet war
    die Differenz einen Rappen anders, und das Festschreiben hielt für immer an."""
    nr = euros.object_id
    on(date(2027, 5, 5))
    rate(db, staff, APR, "0.95")
    read(db, staff, euros, auszug("2027-04-01", "2027-04-30", "1081", "1081", iban=OTHER, ccy="EUR", nr=2))
    ledger_close.close(db, staff, nr, date(2027, 4, 30))
    assert db.query(LedgerPost).filter(LedgerPost.source.like("r%:2027-04"), LedgerPost.chf == D("21.62")).count() == 1
    first = db.query(BankLine).join(BankAccount, BankAccount.id == BankLine.account_id).filter(BankAccount.currency == "EUR").first()
    for n in range(4):
        db.add(BankLine(account_id=first.account_id, statement_id=first.statement_id, booked_on=date(2027, 4, 30), amount=D("1.05"),
                        entry=f"spät-{n}", key=f"spät-{n}", text="Zins", position=n + 90, value_on=date(2027, 4, 30), reversal=False))
    db.flush()
    assert ledger_close.differs(Book(db, euros)) is None
    on(date(2027, 6, 5))
    rate(db, staff, date(2027, 5, 1), "0.95")
    db.add(Period(company_object_id=nr, closed_until=date(2027, 5, 31)))
    db.flush()
    assert saldo(db, euros)[ac.BANK_EUR] == D("1030.94")                     # 1'085.20 EUR zu 0.95


def test_a_missing_rate_is_a_task_and_says_so(db, staff, firm, on):
    bank.add_account(db, staff, firm.object_id, OTHER, "EUR")
    read(db, staff, firm, euro("0", "50", "50.00", date(2027, 3, 10), "X1"))
    assert "money-rate:EUR:2027-03" in {t.key for t in tasks.collect(db)}
    with pytest.raises(Conflict, match="Kurs EUR März 2027 fehlt"):
        ledger_view.view(db, staff, firm.object_id, None)


# ── Anlagen ─────────────────────────────────────────────────────────────────────────────────

def test_a_machine_booked_as_cost_is_said_and_holds(db, staff, firm, on):
    who = _supplier(db, "Maschinen AG")
    bill(db, staff, firm, who, "12000.00", number="M-1", kind="repair")
    assets.enter(db, staff, _press(db, staff), {"asset_class": "machine", "day": MAR, "value": "12000"})
    seen = lambda: ledger_view.view(db, staff, firm.object_id, None)  # noqa: E731
    assert any("doppelt als Aufwand" in d for d in seen()["differences"])
    assert any("zuerst den Kauf des Betriebs erfassen" in d for d in seen()["differences"])
    on(date(2027, 4, 10))
    ledger_close.close(db, staff, firm.object_id, date(2027, 3, 31))
    assert "doppelt als Aufwand" in seen()["halt"] and not db.query(LedgerPost).count()
    ledger_view.rebook(db, staff, firm.object_id, day=date(2027, 3, 31), origin=702, to=ac.FIXED, amount=D(12000), reason="Ist eine Anlage")
    assert seen()["differences"] == [] and seen()["halt"] is None
    ledger_close.catch_up(db, staff, firm.object_id)
    got = saldo(db, firm)
    assert got[ac.FIXED] == D(12000) - got[ac.WEAR] and got[ac.WEAR] > 0


def test_a_machine_nobody_wears_off_is_said_but_does_not_hold(db, staff, firm, on):
    bill(db, staff, firm, _supplier(db, "Maschinen AG"), "12000.00", number="M-1", kind="asset")
    on(date(2027, 4, 10))
    ledger_close.close(db, staff, firm.object_id, date(2027, 3, 31))
    seen = ledger_view.view(db, staff, firm.object_id, None)
    assert any("nicht abgeschrieben" in d for d in seen["differences"]) and seen["halt"] is None and seen["written"]


# ── Ein Lieferant zahlt zurück ──────────────────────────────────────────────────────────────

def test_a_supplier_pays_back_through_its_bank_line(db, staff, firm, on):
    who = _supplier(db, "Zurück AG")
    first = bill(db, staff, firm, who, "100.00", number="Z-1")
    voucher = db.get(Voucher, first.voucher_id)
    payments.record(db, staff, voucher, day=uhr.today(), amount=D("108.10"), method="cash")
    bill(db, staff, firm, who, "-100.00", number="Z-2", reason="Rücksendung")
    assert saldo(db, firm)[ac.SUPPLIERS] == D("108.10")
    on(date(2027, 3, 20))
    with pytest.raises(Invalid, match="Bankzeile"):
        payments.refund(db, staff, voucher, day=uhr.today(), amount=D("108.10"), method="bank")
    read(db, staff, firm, month("0", one("108.10", "2027-03-12"), start="2027-03-01", end="2027-03-31"))
    row, = rows(db, staff, firm, when="2027-03")
    assert "Rückzahlung von Zurück AG" in row["suggestion"]["about"]
    accept(db, staff, firm, row)
    got = saldo(db, firm)
    assert ac.SUPPLIERS not in got and ac.BRIDGE not in got and got[ac.BANK] == D("108.10")
    assert vat_returns.view(db, staff, firm.object_id, "2027-Q1")["payable"] == 0
    assert bank_explain.Pool(db, firm.object_id).invoices == []
    assert [f.violations for f in invariants.run(db, only={"I39", "I40", "I41", "I42"})] == [[], [], [], []]
    row, = rows(db, staff, firm, when="2027-03")
    bank_explain.undo(db, staff, firm.object_id, row["explained"]["id"], "Falsch")
    assert saldo(db, firm)[ac.SUPPLIERS] == D("108.10") and len(bank_explain.Pool(db, firm.object_id).invoices) == 1


# ── Spesen ──────────────────────────────────────────────────────────────────────────────────

def test_a_receipt_taken_back_is_confirmed_again(db, office, clock):
    company, admin, anna = office
    doc = _receipt(db, anna, anna)

    def confirm(amount, vat):
        return payroll_time.confirm_expense(db, admin, anna, doc.object_id, payroll_time.ExpenseIn(
            D(amount), "travel", date(2027, 1, 18), "", D(vat)))
    wrong = confirm("54.05", "4.05")
    with pytest.raises(Conflict, match="schon bestätigt"):
        confirm("45.05", "3.38")
    payroll.void_line(db, admin, anna, wrong.id, "Betrag falsch")
    assert payroll_time.open_expenses(db, company.object_id) == []            # entschieden ist entschieden: keine Aufgabe
    right = confirm("45.05", "3.38")
    assert payroll_time.confirmed(db, anna.object_id) == {doc.id: right.id}
    db.flush()
    _release(db, admin, company)
    got = saldo(db, company)
    assert (got[603], got[ac.VAT_FIRM]) == (D("41.67"), D("3.38"))
    box = {ln["box"]: ln["tax"] for ln in vat_returns.view(db, admin, company.object_id, "2027-Q1")["lines"]}
    assert box["405"] == got[ac.VAT_FIRM], "405 zählt die richtige Bestätigung einmal, wie Konto 122"
    assert [f.violations for f in invariants.run(db, only={"I21"})] == [[]], "eine zurückgenommene Spesenzeile ist kein Fehler"
    payroll.void_line(db, admin, anna, right.id, "Doch privat")
    assert 603 not in saldo(db, company)


def test_the_migration_books_back_an_expense_taken_back_before(db, office, clock):
    """Bug-Form: die Zeile ohne ``created_at`` liess die Migration – und damit den Start – scheitern, sobald es so eine gab."""
    company, admin, anna = office
    doc = _receipt(db, anna, anna)
    row = payroll_time.confirm_expense(db, admin, anna, doc.object_id, payroll_time.ExpenseIn(D("50.00"), "travel", date(2027, 1, 18)))
    db.add(PayLine(person_object_id=anna.object_id, month=row.month, art="expenses", amount=row.amount, reason="weg", voids_id=row.id))
    db.flush()
    path = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "254_ledger.py"
    spec = importlib.util.spec_from_file_location("m254", path)
    found = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(found)
    for _ in range(2):                                                        # ein zweites Mal ändert nichts
        db.execute(text(found.BACKFILL))
    [event] = db.query(MoneyEvent).filter(MoneyEvent.kind == "expenses").all()
    [back] = db.query(MoneyEvent).filter(MoneyEvent.reverses_id == event.id).all()
    assert back.kind == "offset" and back.journal_no == event.journal_no + 1
    assert saldo(db, company) == {}


# ── Festschreiben hält nie etwas auf ────────────────────────────────────────────────────────

@pytest.fixture
def ready(db, staff, firm, on):
    read(db, staff, firm, month("0", one("20000.00", "2027-03-02"), start="2027-03-01", end="2027-03-31"))
    say(db, staff, firm, rows(db, staff, firm, when="2027-03")[0], "capital")
    on(date(2027, 4, 10))
    return firm


def test_a_very_long_name_does_not_stop_the_closing(db, staff, ready):
    ledger_view.rebook(db, staff, ready.object_id, day=date(2027, 3, 5), origin=705, to=703, amount=D(1), reason="x" * 200)
    who = _supplier(db, "L" * 240)
    bill(db, staff, ready, who, "10.00", number="L-1")
    ledger_close.close(db, staff, ready.object_id, date(2027, 3, 31))
    assert ledger_view.view(db, staff, ready.object_id, None)["written"] == date(2027, 3, 31)


def test_a_bug_while_writing_is_reported_and_the_books_are_closed(db, staff, ready, monkeypatch):
    said = []
    monkeypatch.setattr(report, "error", lambda *a, **k: said.append(a[0]))

    def broken(*_a, **_k):
        raise KeyError("x")
    monkeypatch.setattr(ledger_close, "_digest", broken)
    ledger_close.close(db, staff, ready.object_id, date(2027, 3, 31))
    assert periods.closed_until(db, ready.object_id) == date(2027, 3, 31)
    assert said == ["Festschreiben gescheitert"] and not db.query(LedgerPost).count()


def test_several_months_at_once_form_one_chain(db, staff, ready, on):
    on(date(2027, 5, 10))
    read(db, staff, ready, month("20000", one("-5.00", "2027-04-02", "E2"), start="2027-04-01", end="2027-04-30"))
    say(db, staff, ready, rows(db, staff, ready, when="2027-04")[0], "fee")
    ledger_close.close(db, staff, ready.object_id, date(2027, 4, 30))
    book = Book(db, ready)
    assert [c.month for c in book.closings] == [MAR, APR] and book.closings[1].previous == book.closings[0].sha256
    assert ledger_close.broken(book) is None and ledger_close.differs(book) is None


def test_the_reason_of_taking_back_a_move_is_only_for_the_admin(db, staff, firm, on):
    nr = firm.object_id
    row = ledger_view.rebook(db, staff, nr, day=date(2027, 3, 5), origin=609, to=601, amount=D(1), reason="Lohn Meier")
    ledger_view.take_back(db, staff, nr, row.id, "Lohn Meier 9000")
    seen = lambda who: str(history.page(db, nr, who, limit=50))  # noqa: E731
    assert "Meier 9000" not in seen(new_person(db, "employee")) and "Meier 9000" in seen(staff)
    assert "Meier" not in str(db.query(MoneyEvent.reason).all())
    assert db.query(Log).filter(Log.event == "books.undone").count() == 1


# ── Ein Konto, das es bei der Bank nicht mehr gibt ──────────────────────────────────────────

def test_a_written_account_is_dissolved_not_removed(db, staff, ready, on):
    nr = ready.object_id
    ledger_close.close(db, staff, nr, date(2027, 3, 31))
    assert account(db, staff, ready)["kept"]
    with pytest.raises(Conflict, match="Stand 0"):
        bank.remove_account(db, staff, nr, account(db, staff, ready)["id"])
    on(date(2027, 5, 10))
    read(db, staff, ready, month("20000", one("-20000.00", "2027-04-02", "E2"), start="2027-04-01", end="2027-04-02"))
    say(db, staff, ready, rows(db, staff, ready, when="2027-04")[0], "tax")
    with pytest.raises(Conflict, match="reicht bis 02.04.2027"):
        ledger_close.close(db, staff, nr, date(2027, 4, 30))
    bank.remove_account(db, staff, nr, account(db, staff, ready)["id"])
    assert account(db, staff, ready)["closed_on"] == date(2027, 4, 2)
    ledger_close.close(db, staff, nr, date(2027, 4, 30))
    assert ledger_view.view(db, staff, nr, None)["written"] == date(2027, 4, 30)
    assert not {t.key for t in tasks.collect(db) if t.key.startswith("bank-statement")}
    read(db, staff, ready, month("0", one("7.00", "2027-05-03", "E3"), start="2027-04-03", end="2027-05-04"))
    assert account(db, staff, ready)["closed_on"] is None                     # es kam doch noch etwas


# ── Kundensicht 24.12.2026 ──────────────────────────────────────────────────────────────────

def test_a_discount_at_a_supplier_is_no_customer_credit(db, staff, firm, on):
    """Bug-Form: I30 las den Skonto beim Lieferanten als Minderung ohne Rechnung – ein Fehlalarm."""
    first = bill(db, staff, firm, _supplier(db, "Skonto AG"), "100.00", number="S-1")
    voucher = db.get(Voucher, first.voucher_id)
    payments.record(db, staff, voucher, day=uhr.today(), amount=D("105.94"), method="cash")
    payments.write_off(db, staff, voucher, day=uhr.today(), reason="Skonto")
    assert [f.violations for f in invariants.run(db, only={"I21", "I30"})] == [[], []]


def test_a_month_that_halts_is_a_task_until_it_is_written(db, staff, firm, on):
    """Bug-Form: hielt das Festschreiben an, sagte es nur die Seite «Bücher» – niemand sah es."""
    key = f"books-post:{firm.object_id}"
    due = lambda: key in {t.key for t in tasks.collect(db)}  # noqa: E731
    read(db, staff, firm, month("0", one("-50.00", "2027-03-12"), start="2027-03-01", end="2027-03-31"))
    bill(db, staff, firm, _supplier(db, "Büro AG"), "50.00", number="B-9")
    assert not due()
    on(date(2027, 4, 5))
    db.add(Period(company_object_id=firm.object_id, closed_until=date(2027, 3, 31), created_by=staff.object_id))
    db.flush()
    assert due()
    say(db, staff, firm, rows(db, staff, firm, when="2027-03")[0], "fee")
    ledger_close.catch_up(db, staff, firm.object_id)
    assert not due()
