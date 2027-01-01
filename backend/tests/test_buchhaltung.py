"""►►► **Bilanz und Gewinn über den echten Weg** (Buchhaltung 3a · 3b, Soll ``docs/konzept/buchhaltung-start.md`` D1–D6, E1–E4). ◄◄◄

Die Übersetzung selbst prüft ``test_buchhaltung_rechnen`` (rein); hier steht, dass das Buch sie aus Journal, Bank und Lohn richtig
füttert, und dass Festgeschriebenes bleibt."""

# ruff: noqa: F811
from __future__ import annotations

import csv
import io
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core import clock
from app.core.auth import get_current_user
from app.core.database import get_db
from app.domain import accounts as ac
from app.domain import ledger as lg
from app.domain import ledger_plan as plan
from app.domain.errors import Conflict, Forbidden, Invalid
from app.main import app
from app.models import LedgerClosing, LedgerPost, Log, MoneyEvent
from app.services import bank, bank_explain, history, ledger_close, ledger_view, payments, periods, takeover
from app.services.ledger import Book
from tests import invariants
from tests.factories import document, new_person
from tests.test_bankauszug import account, db, firm, read, staff  # noqa: F401
from tests.test_bankdatei import _supplier_bill
from tests.test_bankzeilen import accept, by_card, month, one, rows, say, sold, wages

D = Decimal
pytestmark = pytest.mark.usefixtures("end_of_2026")
NOV = date(2026, 11, 1)


def saldo(db, firm):
    return {a: chf for a, chf in lg.balances(Book(db, firm).postings, date.max.replace(day=1)).items()}


@pytest.fixture
def november(db, staff, firm, monkeypatch):
    """Ein Monat: Stammkapital, eine bezahlte und eine offene Rechnung, Einkauf, Karte, Lohnzahlung, Gebühr – jede Zeile erklärt."""
    with monkeypatch.context() as m:
        m.setattr(clock, "today", lambda: date(2026, 11, 5))
        for net in ("10000.00", "300.00"):
            sold(db, staff, net)
        by_card(db, sold(db, staff, "500.00"), "540.50")
        _supplier_bill(db, staff, "Stahl AG", price="1000.00", number="R-1")
    read(db, staff, firm, month("0", *[one(a, d, f"E{i}") for i, (a, d) in enumerate((
        ("20000.00", "2026-11-02"), ("10810.00", "2026-11-04"), ("524.53", "2026-11-10"), ("-1081.00", "2026-11-11"),
        ("-15.00", "2026-11-30")))]))
    free = {D("20000.00"): "capital", D("-15.00"): "fee"}
    for row in reversed(rows(db, staff, firm)):
        if row["amount"] in free:
            say(db, staff, firm, row, free[row["amount"]])
        else:
            accept(db, staff, firm, row)
    return firm


# ── D · Der Stand ───────────────────────────────────────────────────────────────────────────

def test_d_a_month_translates_and_matches_everything_beside_it(db, staff, november):
    got = saldo(db, november)
    assert got[ac.BANK] == account(db, staff, november)["balance"] == D("30238.53")
    assert got[ac.CUSTOMERS] == D("324.30") == sum(r["open"] for r in payments.open_rows(db, november.object_id))
    assert {a: got.get(a, D(0)) for a in (ac.BRIDGE, ac.CARDS, ac.SUPPLIERS)} == {ac.BRIDGE: 0, ac.CARDS: 0, ac.SUPPLIERS: 0}
    assert (got[301], got[ac.FEES], got[ac.SALES]) == (D("-20000.00"), D("30.97"), D("-10800.00"))
    seen = ledger_view.view(db, staff, november.object_id, "2026-11")
    assert (seen["profit"], seen["bank"], seen["own"]) == (D("9769.03"), D("30238.53"), D("29769.03"))
    parts = {p["key"]: p["amount"] for p in seen["parts"]}
    assert parts["assets"] - parts["debts"] == seen["own"] and parts["profit"] == seen["profit"]
    assert seen["differences"] == [] and seen["unclear"] == 0 and seen["warning"] is None


def test_the_sheet_leads_to_the_record(db, staff, november):
    got = ledger_view.sheet(db, staff, november.object_id, ac.CUSTOMERS, "2026-12")
    assert got["opening"] + sum(r["amount"] for r in got["rows"]) == got["closing"] == D("324.30")
    fees = ledger_view.sheet(db, staff, november.object_id, ac.FEES, "2026-11")
    assert fees["closing"] == D("-30.97") and all(r["journal_no"] for r in fees["rows"])


def test_a_link_with_another_rate_leaves_the_bridge_empty(db, staff, firm):
    """Von Hand als CHF 100 erfasst und verknüpft, dann aufgelöst: nichts bleibt auf der Brücke hängen, was nicht dorthin gehört."""
    voucher = sold(db, staff, "100.00")
    payments.record(db, staff, voucher, day=date(2026, 11, 9), amount=D("108.10"), method="bank")
    assert saldo(db, firm)[ac.BRIDGE] == D("108.10")                       # erfasst, noch nicht auf dem Auszug
    read(db, staff, firm, month("0", one("108.10")))
    row, = rows(db, staff, firm)
    accept(db, staff, firm, row)
    assert ac.BRIDGE not in saldo(db, firm)


def test_d3_every_scenario_balances(db, staff, november):
    book = Book(db, november)
    assert lg.unbalanced(book.derived) == {} and [f.violations for f in invariants.run(db, only={"I41", "I42"})] == [[], []]


def test_wages_are_one_line_without_names(db, staff, firm):
    event = wages(db, staff, firm, ["4400.00", "3900.00"])
    book = Book(db, firm)
    assert book.about[f"e{event.id}"].text == "Lohnzahlungen 11.2026"
    assert saldo(db, firm) == {601: D("8300.00"), ac.BRIDGE: D("-8300.00")}
    assert "Geheim" not in str(book.about)


def test_goodwill_wears_only_with_closed_months_and_stops_when_taken_back(db, staff, firm):
    parts = {"assets": D(0), "goods": D(0), "claims": D(0), "goodwill": D(6000), "debts": D(0)}
    takeover.enter(db, staff, firm.object_id, day=date(2026, 10, 5), seller="Alt AG", price=D(6000), parts=parts,
                   document=document(db, raw=b"vertrag").object_id)
    assert saldo(db, firm)[171] == D(6000)
    periods.close(db, staff, firm.object_id, date(2026, 11, 30))
    assert (saldo(db, firm)[171], saldo(db, firm)[ac.WEAR]) == (D(5800), D(200))
    takeover.undo(db, staff, firm.object_id, "Falscher Preis")
    assert saldo(db, firm) == {}


def test_d6_the_loss_of_half_the_capital_is_said(db, staff, firm):
    read(db, staff, firm, month("0", one("20000.00", "2026-11-02", "A")))
    say(db, staff, firm, rows(db, staff, firm)[0], "capital")
    _supplier_bill(db, staff, "Teuer AG", price="9000.00", number="R-1")
    seen = lambda: ledger_view.view(db, staff, firm.object_id, None)["warning"]  # noqa: E731
    assert seen() is None
    _supplier_bill(db, staff, "Teuer AG", price="1500.00", number="R-2")
    assert "Hälfte des Kapitals" in seen()
    _supplier_bill(db, staff, "Teuer AG", price="10000.00", number="R-3")
    assert "Schulden sind grösser" in seen()


# ── Umbuchen ────────────────────────────────────────────────────────────────────────────────

def test_rebooking_with_reason_and_back(db, staff, firm):
    nr = firm.object_id
    row = ledger_view.rebook(db, staff, nr, day=date(2026, 11, 30), origin=705, to=703, amount=D("120.00"), reason="War fürs Auto")
    assert saldo(db, firm) == {703: D("120.00"), 705: D("-120.00")}
    [shown] = ledger_view.view(db, staff, nr, None)["moves"]
    assert (shown["origin"], shown["to"], shown["reason"]) == ("Büro und Informatik", "Fahrzeuge", "War fürs Auto")
    ledger_view.take_back(db, staff, nr, row.id, "Doch Büro")
    assert saldo(db, firm) == {} and ledger_view.view(db, staff, nr, None)["moves"] == []
    with pytest.raises(Conflict, match="schon zurückgenommen"):
        ledger_view.take_back(db, staff, nr, row.id, "Noch einmal")


@pytest.mark.parametrize("origin,to,debit,credit", [
    (705, 703, 703, 705), (ac.FIXED, ac.SOLD, ac.SOLD, ac.FIXED), (702, ac.FIXED, ac.FIXED, 702),
    (ac.SALES, ac.SOLD, ac.SALES, ac.SOLD), (ac.SOLD, ac.SALES, ac.SOLD, ac.SALES), (ac.SALES, ac.OTHER_INCOME, ac.SALES, ac.OTHER_INCOME),
    (243, ac.CAPITAL, 243, ac.CAPITAL), (229, 831, 229, 831), (ac.CARRIED, ac.RESERVE, ac.CARRIED, ac.RESERVE),
    (709, 831, 831, 709), (ac.SOLD, 831, 831, ac.SOLD), (243, 112, 112, 243), (ac.DISCOUNT, ac.LOST, ac.LOST, ac.DISCOUNT)])
def test_from_and_to_mean_what_they_say(db, staff, firm, origin, to, debit, credit):
    """Bug-Form: «Von» ging immer ins Haben – der Verkauf einer Anlage stand danach doppelt im Ertrag statt beim Einmaligen."""
    nr, day = firm.object_id, date(2026, 11, 30)
    seen = ledger_view.preview_move(db, staff, nr, origin=origin, to=to, amount=D("10.00"), day=day, year=None)
    ledger_view.rebook(db, staff, nr, day=day, origin=origin, to=to, amount=D("10.00"), reason="x")
    assert saldo(db, firm) == {debit: D("10.00"), credit: D("-10.00")}
    [shown] = ledger_view.view(db, staff, nr, None)["moves"]
    assert (shown["origin"], shown["to"]) == (ac.ACCOUNTS[origin].name, ac.ACCOUNTS[to].name)
    assert not any(x["before"].is_signed() for x in seen["lines"]), "nie «-0.00»"
    assert [(x["account"], x["before"]) for x in seen["lines"]] == [(origin, 0), (to, 0)] and seen["month"] == "2026-11"
    assert [x["after"] for x in seen["lines"]] == [ledger_view.sheet(db, staff, nr, a, "2026-11")["closing"] for a in (origin, to)]


@pytest.mark.parametrize("more,field", [
    ({"to": ac.BANK}, "to"), ({"origin": ac.VAT_OUT}, "origin"), ({"origin": 703}, "to"), ({"to": 999}, "to"),
    ({"amount": D(0)}, "amount"), ({"reason": " "}, "reason"), ({"day": date(2099, 1, 1)}, "day")])
def test_what_cannot_be_rebooked_names_its_field(db, staff, firm, more, field):
    data = {"day": date(2026, 11, 30), "origin": 705, "to": 703, "amount": D("1.00"), "reason": "x", **more}
    with pytest.raises(Invalid) as e:
        ledger_view.rebook(db, staff, firm.object_id, **data)
    assert e.value.field == field and not db.query(MoneyEvent).filter(MoneyEvent.kind == "rebook").count()


# ── E · Festschreiben ────────────────────────────────────────────────────────

def test_e3_closing_writes_the_month_and_the_view_stays_the_same(db, staff, november):
    nr = november.object_id
    before = saldo(db, november)
    ledger_close.close(db, staff, nr, date(2026, 11, 30))
    [closing] = db.query(LedgerClosing).filter(LedgerClosing.company_object_id == nr).all()
    assert closing.posts == db.query(LedgerPost).filter(LedgerPost.closing_id == closing.id).count() > 5
    assert closing.plan == plan.checksum()
    assert saldo(db, november) == before
    seen = ledger_view.view(db, staff, nr, None)
    assert (seen["written"], seen["due"], seen["halt"]) == (date(2026, 11, 30), 0, None)
    [event] = db.query(Log).filter(Log.event == "books.posted", Log.object_id == nr).all()
    assert event.payload["sha256"] == closing.sha256 and "10810" not in str(event.payload)
    rows_ = db.query(Log).filter(Log.table_name == "ledger_posts").all()
    assert rows_ and "10810.00" not in str([r.changes for r in rows_])


def test_e1_what_comes_later_stands_in_the_next_month(db, staff, november):
    nr = november.object_id
    ledger_close.close(db, staff, nr, date(2026, 11, 30))
    ledger_view.rebook(db, staff, nr, day=date(2026, 11, 20), origin=705, to=703, amount=D("9.00"), reason="Spät")
    late = [p for p in Book(db, november).postings if p.account == 703]
    assert [p.period for p in late] == [date(2026, 12, 1)]
    assert db.query(LedgerPost).filter(LedgerPost.account == 703).count() == 0


def test_e4_written_rows_never_change(db, staff, november):
    ledger_close.close(db, staff, november.object_id, date(2026, 11, 30))
    for sql in ("UPDATE ledger_posts SET chf = chf + 1", "DELETE FROM ledger_closings", "DELETE FROM ledger_moves"):
        if "moves" in sql:
            ledger_view.rebook(db, staff, november.object_id, day=date(2026, 12, 1), origin=705, to=703, amount=D(1), reason="x")
        with pytest.raises(DBAPIError, match="nie geändert"), db.begin_nested():
            db.execute(text(sql))


def test_e4_a_changed_translation_or_row_holds(db, staff, november, monkeypatch):
    nr = november.object_id
    ledger_close.close(db, staff, nr, date(2026, 11, 30))
    old = plan.checksum()
    monkeypatch.setattr(plan, "checksum", lambda: old)                     # der Plan gilt als derselbe, bucht aber anders
    monkeypatch.setitem(ac.WORDS, "fee", 709)
    assert "rechnen heute anders" in ledger_view.view(db, staff, nr, None)["halt"] or "rechnet heute anders" in ledger_view.view(
        db, staff, nr, None)["halt"]
    monkeypatch.undo()
    book = Book(db, november)
    p = book.written[0]
    book.written[0] = lg.Posting(p.source, p.period, p.account, p.chf + 1)
    assert "Prüfsumme" in ledger_close.broken(book)


def test_a_changed_plan_corrects_the_difference_in_the_next_month(db, staff, november, monkeypatch):
    """Bug-Formen: (a) der Vergleich schaltet sich mit dem neuen Plan still ab, der alte Fehler bleibt für immer stehen; (b) die
    Berichtigung kommt ein zweites Mal; (c) der alte Plan ist nach der Änderung nirgends mehr zu finden."""
    from app.services import ledger as buch
    nr = november.object_id
    ledger_close.close(db, staff, nr, date(2026, 11, 30))
    before = saldo(db, november)
    monkeypatch.setitem(ac.WORDS, "fee", ac.VAT_FIRM)                      # ein Kontrollkonto: umbuchen geht dort nicht
    monkeypatch.setattr(plan, "checksum", lambda: "b" * 64)
    seen = ledger_view.view(db, staff, nr, None)
    assert seen["halt"] is None and any("im nächsten Monat berichtigt" in d for d in seen["differences"])
    after = saldo(db, november)
    assert after.get(ac.VAT_FIRM, 0) - before.get(ac.VAT_FIRM, 0) == before[ac.FEES] - after.get(ac.FEES, 0) != 0, "(a)"
    book = Book(db, november)
    fixed = book.corrected
    assert {p.period for p in fixed} == {date(2026, 12, 1)} and all(p.source.endswith(":c2026-12") for p in fixed)
    assert lg.unbalanced(book.postings) == {} and "Berichtigung der Übersetzung" in book.about[fixed[0].source].text
    ledger_close._write(db, staff, book, date(2026, 12, 1))
    book = buch.Book(db, november)
    assert book.corrected == [] and ledger_close.differs(book) is None and ledger_close.broken(book) is None, "(b)"
    assert saldo(db, november) == after, "(b)"
    kept = db.query(Log).filter(Log.event == "books.plan", Log.object_id == nr).order_by(Log.id).all()
    assert [k.payload["from"] for k in kept] == ["2026-11", "2026-12"] and "Goodwill" in str(kept[0].payload["tables"]), "(c)"


def test_a_written_account_cannot_be_removed(db, staff, november):
    ledger_close.close(db, staff, november.object_id, date(2026, 11, 30))
    with pytest.raises(Conflict, match="festgeschrieben"):
        bank.remove_account(db, staff, november.object_id, account(db, staff, november)["id"])


def test_the_bank_holds_the_writing_never_the_closing(db, staff, november):
    nr = november.object_id
    periods.close(db, staff, nr, date(2026, 11, 30), bank=False)
    row = rows(db, staff, november)[0]
    bank_explain.undo(db, staff, nr, row["explained"]["id"], "Falsch")
    assert "ohne Erklärung" in ledger_close.post_due(db, staff, november)
    with pytest.raises(Conflict, match="ohne Erklärung"):
        ledger_close.catch_up(db, staff, nr)
    seen = ledger_view.view(db, staff, nr, None)
    assert (seen["due"], seen["written"], seen["closed"]) == (1, None, date(2026, 11, 30))
    assert not db.query(LedgerPost).count()


def test_a_first_statement_that_does_not_start_at_zero_holds(db, staff, firm):
    read(db, staff, firm, month("20000", one("-15.00", "2026-11-30", "G1")))
    say(db, staff, firm, rows(db, staff, firm)[0], "fee")
    ledger_close.close(db, staff, firm.object_id, date(2026, 11, 30))
    seen = ledger_view.view(db, staff, firm.object_id, None)
    assert "ab der Eröffnung des Kontos" in seen["halt"] and len(seen["differences"]) == 1 and seen["written"] is None


# ── Aufgabe, Export, Rechte, Routen ─────────────────────────────────────────────────────────

def test_the_export_balances(db, staff, november):
    p = ledger_view.export(db, staff, november.object_id, 2026)
    read_ = lambda name: list(csv.DictReader(io.StringIO(dict(p.tables)[name].decode("utf-8-sig")), delimiter=";"))  # noqa: E731
    posts = read_("Buchungen.csv")
    assert sum(D(r["Soll CHF"] or 0) - D(r["Haben CHF"] or 0) for r in posts) == 0
    assert sum(D(r["Ende"].lstrip("'")) for r in read_("Salden.csv")) == 0 and len(read_("Konten.csv")) == len(ac.ACCOUNTS)


def test_only_the_admin_and_hidden_in_the_history(db, staff, november):
    other = new_person(db, "employee")
    with pytest.raises(Forbidden):
        ledger_view.view(db, other, november.object_id, None)
    assert {"ledger_moves", "ledger_closings", "ledger_posts"} <= history.ADMIN_ONLY


def test_the_routes(db, staff, november):
    app.dependency_overrides |= {get_db: lambda: db, get_current_user: lambda: staff}
    try:
        http, base = TestClient(app), f"/api/v1/erp/companies/{november.object_id}/ledger"
        got = http.get(base, params={"month": "2026-11"})
        assert got.status_code == 200 and got.json()["profit"] == "9769.03"
        assert http.get(f"{base}/accounts/101", params={"month": "2026-11"}).json()["closing"] == "30238.53"
        assert http.get(f"{base}/accounts/999").status_code == 404
        assert http.get(base, params={"month": "Mai"}).json()["field"] == "month"
        done = http.post(f"{base}/moves", json={"day": "2026-12-01", "origin": 705, "to": 703, "amount": "5", "reason": "x"})
        assert done.status_code == 200 and len(done.json()["moves"]) == 1
        back = http.post(f"{base}/moves/{done.json()['moves'][0]['id']}/undo", json={"reason": "y"})
        assert back.json()["moves"] == []
        assert http.post(f"{base}/post").status_code == 200            # nichts fällig, nichts zu tun
        assert http.get(f"{base}/export", params={"year": 2027}).headers["content-type"] == "application/zip"
    finally:
        app.dependency_overrides.clear()
