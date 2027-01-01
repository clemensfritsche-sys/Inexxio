"""►►► **Jede Bankzeile erklärt** (Buchhaltung 2b, Soll ``docs/konzept/buchhaltung-start.md`` C1–C7). ◄◄◄

Die Kontoauszüge baut ``tests/test_bankauszug`` (gegen das amtliche Schema geprüft)."""

# ruff: noqa: F811
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event as sa_event, text

from app.core import clock
from app.core.auth import get_current_user
from app.core.database import get_db
from app.domain import bank_words as bw
from app.domain import money
from app.domain.errors import Conflict, Forbidden, Invalid
from app.main import app
from app.models import (BankExplanation, BankLine, FxRate, MoneyEvent, Takeover, Voucher, WageSlip)
from app.schemas.expenses import BillIn, BillLineIn
from app.schemas.money import ServiceIn
from app.services import bank, bank_explain, documents, expenses, history, invoices, log, pay_journal, payments, periods, takeover, tasks
from app.services import money as beleg
from tests import invariants
from tests.factories import document, new_firm, new_person
from tests.test_bankauszug import OTHER, account, auszug, db, firm, ntry, read, staff, tx  # noqa: F401
from tests.test_ausgaben import _bill as _company_bill, _paper
from tests.test_bankdatei import _supplier_bill
from tests.test_geld import line, make_order

D = Decimal
pytestmark = pytest.mark.usefixtures("end_of_2026")
NOV = "2026-11"


def month(opening, *entries, closing=None, end="2026-11-30", start="2026-11-01", **more):
    total = closing or str(D(opening) + sum(D(e[0]) for e in entries))
    return auszug(start, end, opening, total, *[ntry(a, d, own=o, txs=t) for a, d, o, t in entries], **more)


def one(amount, day="2026-11-10", own="E1", name=None):
    a = abs(D(amount))
    return amount, day, own, [tx(str(a), own=f"T{own}", name=name, ind="DBIT" if D(amount) < 0 else "CRDT")] if name else ()


def rows(db, staff, firm, currency="CHF", when=NOV):
    return bank_explain.lines(db, staff, firm.object_id, account(db, staff, firm, currency)["id"], when)


def say(db, staff, firm, row, word, **more):
    ask = bank_explain.Ask(word=word, **{"events": [], **more})
    return bank_explain.explain(db, staff, firm.object_id, row["id"], ask)


def accept(db, staff, firm, row):
    """Den Vorschlag bestätigen, wie die Oberfläche es tut."""
    s = row["suggestion"]
    return say(db, staff, firm, row, s["word"], events=s["events"], pays=s["pays"], line=s["line"],
               note=s["note"])


def pocket(db, staff, firm):
    return {p["key"]: p["amount"] for p in bank.view(db, staff, firm.object_id)["pockets"]}


def sold(db, staff, net):
    """Ein Auftrag mit gestellter Rechnung über ``net`` + 8.1 %."""
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line(quantity="1", price=net))
    invoices.release(db, staff, order.object_id, ServiceIn())
    return beleg.voucher_of(db, order)


def by_card(db, voucher, amount, day=date(2026, 11, 5)):
    return payments.record(db, None, voucher, day=day, amount=D(amount), method="online", source=payments.STRIPE,
                           reference=f"pi_{voucher.id}")


def wages(db, staff, firm, payouts, day=date(2026, 11, 25)):
    """Eine Zahlungsdatei der Löhne – das Geldereignis und ``pay.file``, wie der Lohnlauf sie schreibt."""
    slips = []
    for value in payouts:
        person = new_person(db, "employee", first_name="Geheim", last_name=f"Name{value}")
        slip = WageSlip(person_object_id=person.object_id, company_object_id=firm.object_id, month=date(2026, 11, 1), kind="regular",
                        slip={"payout": value, "earnings": [{"kind": "wage", "amount": value}], "deductions": [], "after_net": [],
                              "employer": {"total": "0.00"}}, checksum="t")
        db.add(slip)
        slips.append(slip)
    db.flush()
    doc = document(db, raw=f"pain{payouts}".encode(), name="Zahlungsdatei")
    event = pay_journal.file_event(db, staff, firm.object_id, doc, day)
    log.event(db, "pay.file", firm.object_id, {"month": NOV, "n": 1, "msg_id": f"m{doc.id}", "slips": [s.id for s in slips],
                                               "document": doc.object_id})
    db.flush()
    return event


# ── C1 · Schon von Hand erfasst ─────────────────────────────────────────────────────────────

def test_c1_a_payment_by_hand_is_linked_not_booked_twice(db, staff, firm):
    voucher = sold(db, staff, "10000.00")
    paid = payments.record(db, staff, voucher, day=date(2026, 11, 9), amount=D("10810.00"), method="bank")
    read(db, staff, firm, month("0", one("10810.00")))
    row, = rows(db, staff, firm)
    assert row["open"] and row["suggestion"]["word"] == "payment" and row["suggestion"]["events"] == [paid.id]
    before = db.query(MoneyEvent).count()
    accept(db, staff, firm, row)
    assert db.query(MoneyEvent).count() == before
    row, = rows(db, staff, firm)
    assert not row["open"] and row["explained"]["journal"] == [paid.journal_no]
    assert payments.balance_of(db, voucher).open == 0
    with pytest.raises(Conflict, match="schon erklärt"):
        say(db, staff, firm, row, "capital")
    # Wird die Zahlung gegengebucht, ist auch die Bankzeile wieder offen.
    payments.reverse(db, staff, paid.id, reason="Falscher Auftrag")
    assert rows(db, staff, firm)[0]["open"]


def test_c1_one_line_two_payments_and_a_wrong_sum(db, staff, firm):
    ids = [payments.record(db, staff, sold(db, staff, n), day=date(2026, 11, 9), amount=D(n) * D("1.081"), method="bank").id
           for n in ("100.00", "200.00")]
    read(db, staff, firm, month("0", one("324.30")))
    row, = rows(db, staff, firm)
    with pytest.raises(Invalid, match="ergeben CHF 108.10, die Bankzeile ist CHF 324.30"):
        say(db, staff, firm, row, "payment", events=ids[:1])
    say(db, staff, firm, row, "payment", events=ids)
    assert not rows(db, staff, firm)[0]["open"]


# ── C2 · Die Beispielfirma, alle Zeilen ─────────────────────────────────────────────────────

def test_c2_the_example_company_every_line_explained(db, staff, firm):
    nr = firm.object_id
    for net in ("10000.00", "3000.00", "4625.35"):
        sold(db, staff, net)
    early = make_order(db, staff)                            # Vorauszahlung mit Quittung, noch ohne Rechnung
    beleg.add_line(db, early.object_id, line(quantity="1", price="2000.00"))
    payments.record(db, staff, beleg.voucher_of(db, early), day=date(2026, 11, 9), amount=D("500.00"), method="bank")
    by_card(db, sold(db, staff, "500.00"), "540.50")
    for i, net in enumerate(("2940.00", "100.00", "185.01", "44.96")):
        _supplier_bill(db, staff, f"Lieferant {i} AG", price=net, number=f"R-{i}")
    wages(db, staff, firm, ["4400.00"])
    entries = [one(a, d, f"E{i}") for i, (a, d) in enumerate((
        ("20000.00", "2026-11-02"), ("-10000.00", "2026-11-03"), ("10810.00", "2026-11-04"), ("3243.00", "2026-11-05"),
        ("5000.00", "2026-11-06"), ("500.00", "2026-11-09"), ("524.53", "2026-11-10"), ("-3178.14", "2026-11-11"),
        ("-108.10", "2026-11-12"), ("-200.00", "2026-11-13"), ("-48.60", "2026-11-16"), ("-4400.00", "2026-11-25"),
        ("-15.00", "2026-11-30")))]
    read(db, staff, firm, month("0", *entries))
    free = {D("20000.00"): "capital", D("-10000.00"): "takeover", D("-15.00"): "fee"}
    for row in reversed(rows(db, staff, firm)):
        if row["amount"] in free:
            assert row["suggestion"] is None, row["amount"]
            say(db, staff, firm, row, free[row["amount"]])
        else:
            assert row["suggestion"], row["amount"]
            accept(db, staff, firm, row)
    seen = account(db, staff, firm)
    assert seen["balance"] == D("22127.69") and seen["months"] == [{"month": NOV, "open": 0}]
    assert bank_explain.open_lines(db, nr) == [] and bank_explain.unseen(db, nr) == []
    assert not [p for p in payments.open_rows(db, nr)] and not expenses.open_bills(db, nr)
    assert "cards" not in pocket(db, staff, firm)
    assert bank_explain.close_problem(db, nr, date(2026, 11, 30)) is None


# ── C3 · Lohnlauf ───────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("batch", [True, False])
def test_c3_three_people_one_line_no_names(db, staff, firm, batch):
    wages(db, staff, firm, ["4400.00", "5100.05", "3900.00"])
    each = [tx(a, own=f"P{i}", name=f"Geheim Name{i}", ind="DBIT") for i, a in enumerate(("4400.00", "5100.05", "3900.00"))]
    entries = ([("-13400.05", "2026-11-25", "B1", each)] if batch else
               [(f"-{a}", "2026-11-25", f"B{i}", [t]) for i, (a, t) in enumerate(zip(("4400.00", "5100.05", "3900.00"), each))])
    read(db, staff, firm, month("20000", *entries, one("-15.00", "2026-11-25", "G1", name="Bank")))
    assert db.query(BankLine).count() == 4
    got = rows(db, staff, firm)
    row = next(r for r in got if r["suggestion"] and r["suggestion"]["word"] == "payroll")
    assert len(got) == 2 and row["amount"] == D("-13400.05") and "Geheim" not in str(got)
    accept(db, staff, firm, row)
    got = rows(db, staff, firm)
    assert len(got) == 2 and "Geheim" not in str(got) and bank_explain.open_lines(db, firm.object_id)[0]["amount"] == D("-15.00")
    assert next(r for r in got if r["explained"])["explained"]["label"] == "Lohnlauf"


def test_c3_a_file_that_does_not_fit_is_no_payroll(db, staff, firm):
    wages(db, staff, firm, ["4400.00"])
    read(db, staff, firm, month("20000", one("-4399.95", "2026-11-25")))
    row, = rows(db, staff, firm)
    assert row["suggestion"] is None
    with pytest.raises(Invalid, match="keine Zahlungsdatei"):
        say(db, staff, firm, row, "payroll")


# ── C4 · Kartenauszahlung ───────────────────────────────────────────────────────────────────

def test_c4_the_payout_clears_the_card_money_and_leaves_the_fee(db, staff, firm):
    voucher = sold(db, staff, "500.00")
    paid = by_card(db, voucher, "540.50")
    assert pocket(db, staff, firm) == {"cards": D("540.50")}
    read(db, staff, firm, month("0", one("524.53")))
    row, = rows(db, staff, firm)
    assert row["suggestion"]["word"] == "payout" and row["suggestion"]["events"] == [paid.id]
    done = accept(db, staff, firm, row)
    event = db.get(MoneyEvent, done.money_event_id)
    assert (event.kind, event.doc_date) == ("bank", date(2026, 11, 10)) and event.voucher_id is None
    assert "Gebühr 15.97" in row["suggestion"]["about"] and rows(db, staff, firm)[0]["explained"]["fee"] == D("15.97")
    assert "cards" not in pocket(db, staff, firm)


def test_c4_fee_is_never_negative_nor_implausible():
    assert bw.fee_problem(D("540.50"), D("524.53"), "CHF") is None
    assert "Es fehlt eine Zahlung" in bw.fee_problem(D("500.00"), D("524.53"), "CHF")
    assert "zu viel gewählt" in bw.fee_problem(D("1081.00"), D("524.53"), "CHF")
    assert bw.payout_guess([(1, D("540.50")), (2, D("100.00"))], D("524.53")) == [1]
    assert bw.payout_guess([(1, D("540.50"))], D("300.00")) is None


def test_a_card_payment_inside_a_payout_is_not_reversed(db, staff, firm):
    paid = payments.record(db, staff, sold(db, staff, "500.00"), day=date(2026, 11, 5), amount=D("540.50"), method="card")
    read(db, staff, firm, month("0", one("524.53")))
    accept(db, staff, firm, rows(db, staff, firm)[0])
    with pytest.raises(Conflict, match="steckt in einer Kartenauszahlung"):
        payments.reverse(db, staff, paid.id, reason="Falsch")


# ── C5 · Abschliessen ───────────────────────────────────────────────────────────────────────

def test_c5_the_books_stay_open_until_every_line_is_explained(db, staff, firm):
    nr, end = firm.object_id, date(2026, 11, 30)
    read(db, staff, firm, month("0", one("20000.00"), one("-15.00", "2026-11-28", "E2")))
    with pytest.raises(Conflict) as e:
        periods.close(db, staff, nr, end)
    assert e.value.field == "until" and "sind 2 Bankzeilen ohne Erklärung" in e.value.detail
    low, high = rows(db, staff, firm)
    say(db, staff, firm, high, "capital")
    with pytest.raises(Conflict, match="ist 1 Bankzeile ohne Erklärung"):
        periods.close(db, staff, nr, end)
    say(db, staff, firm, low, "fee")
    with pytest.raises(Conflict, match="reicht bis 30.11.2026"):
        periods.close(db, staff, nr, date(2026, 12, 31))
    assert periods.close(db, staff, nr, end)


def test_c5_the_vat_does_not_wait_for_the_bank(db, staff, firm):
    read(db, staff, firm, month("0", one("20000.00")))
    assert periods.close(db, staff, firm.object_id, date(2026, 11, 30), bank=False)
    # Danach erklärt, steht die Buchung in der nächsten offenen Periode – mit ihrem Tag.
    done = say(db, staff, firm, rows(db, staff, firm)[0], "capital")
    event = db.get(MoneyEvent, done.money_event_id)
    assert (event.doc_date, event.period) == (date(2026, 11, 10), date(2026, 12, 1))


def test_c5_a_gap_or_a_missing_statement_holds(db, staff, firm):
    nr = firm.object_id
    assert bank_explain.close_problem(db, nr, date(2026, 11, 30)) is None        # ohne Bankkonto hält nichts
    read(db, staff, firm, month("0", closing="0", end="2026-11-10"))
    assert "reicht bis 10.11.2026" in bank_explain.close_problem(db, nr, date(2026, 11, 30))
    read(db, staff, firm, month("5", closing="5", start="2026-11-20"))
    assert "Bank CHF:" in bank_explain.close_problem(db, nr, date(2026, 11, 30))


# ── C6 · Zurücknehmen ───────────────────────────────────────────────────────────────────────

def test_c6_a_wrong_word_is_offset_with_a_reason_and_the_original_stays(db, staff, firm):
    read(db, staff, firm, month("0", one("20000.00")))
    first = say(db, staff, firm, rows(db, staff, firm)[0], "owner_loan", note="C. Muster, Darlehen")
    with pytest.raises(Invalid) as e:
        bank_explain.undo(db, staff, firm.object_id, first.id, " ")
    assert e.value.field == "reason"
    bank_explain.undo(db, staff, firm.object_id, first.id, "Es war das Stammkapital")
    back = db.query(MoneyEvent).filter(MoneyEvent.reverses_id == first.money_event_id).one()
    assert back.kind == "offset" and db.get(MoneyEvent, first.money_event_id).kind == "bank"
    row, = rows(db, staff, firm)
    assert row["open"]
    with pytest.raises(Exception, match="nicht \\(mehr\\)"):
        bank_explain.undo(db, staff, firm.object_id, first.id, "noch einmal")
    say(db, staff, firm, row, "capital")
    assert rows(db, staff, firm)[0]["explained"]["word"] == "capital"
    numbers = [n for (n,) in db.query(MoneyEvent.journal_no).filter(MoneyEvent.company_object_id == firm.object_id)]
    assert sorted(numbers) == list(range(min(numbers), max(numbers) + 1))


def test_c6_undoing_a_paid_invoice_opens_it_again_and_it_can_be_paid_again(db, staff, firm):
    voucher = sold(db, staff, "100.00")
    raw = month("0", one("108.10"))
    read(db, staff, firm, raw)
    done = accept(db, staff, firm, rows(db, staff, firm)[0])
    assert done.word == "invoice" and payments.balance_of(db, voucher).open == 0
    bank_explain.undo(db, staff, firm.object_id, done.id, "Falscher Auftrag")
    assert payments.balance_of(db, voucher).open == D("108.10") and rows(db, staff, firm)[0]["open"]
    accept(db, staff, firm, rows(db, staff, firm)[0])
    assert payments.balance_of(db, voucher).open == 0 and not rows(db, staff, firm)[0]["open"]
    assert read(db, staff, firm, raw)["booked"] == 0 and payments.balance_of(db, voucher).open == 0


# ── C7 · Kauf des Betriebs ──────────────────────────────────────────────────────────────────

PARTS = {"assets": D("65000"), "goods": D("15000"), "claims": D(0), "goodwill": D("10000"), "debts": D(0)}


def _buy(db, staff, firm, doc, **parts):
    return takeover.enter(db, staff, firm.object_id, day=date(2026, 11, 1), seller="HS Steiner", price=D("90000"),
                          parts={**PARTS, **parts}, document=doc.object_id)


def test_c7_the_parts_add_up_to_the_price(db, staff, firm):
    doc = document(db, raw=b"Vertrag", name="Kaufvertrag")
    with pytest.raises(Invalid) as e:
        _buy(db, staff, firm, doc, goodwill=D("9999"))
    assert e.value.field == "price" and "ergibt CHF 89'999.00" in e.value.detail and "Differenz 1.00" in e.value.detail
    _buy(db, staff, firm, doc, goodwill=D("12000"), debts=D("2000"))
    assert pocket(db, staff, firm) == {"takeover": D("90000.00")}
    read(db, staff, firm, month("50000", one("-10000.00")))
    say(db, staff, firm, rows(db, staff, firm)[0], "takeover")
    assert pocket(db, staff, firm) == {"takeover": D("80000.00")}
    assert "gehört zu einer Buchung" in documents.frozen_problem(db, doc)
    with pytest.raises(Conflict, match="schon erfasst"):
        _buy(db, staff, firm, doc)


def test_c7_taken_back_and_entered_again_with_the_same_contract(db, staff, firm):
    doc = document(db, raw=b"Vertrag", name="Kaufvertrag")
    _buy(db, staff, firm, doc)
    takeover.undo(db, staff, firm.object_id, "Falsche Aufteilung")
    assert takeover.view(db, firm.object_id) is None
    _buy(db, staff, firm, doc, assets=D("66000"), goods=D("14000"))
    seen = takeover.view(db, firm.object_id)
    assert [p["amount"] for p in seen["parts"]] == [D("66000"), D("14000"), D("10000")] and db.query(Takeover).count() == 2


# ── Kasse, Kreditkarte, privat bezahlt, Übertrag ────────────────────────────────────────────

def test_the_pockets_beside_the_bank(db, staff, firm):
    owner = new_person(db, "admin", first_name="Pat")
    bills = [_supplier_bill(db, staff, f"L{i} AG", price="100.00", number=f"N{i}") for i in range(3)]
    day = date(2026, 11, 3)
    vouchers = [db.get(Voucher, b.voucher_id) for b in bills]
    with pytest.raises(Invalid) as e:
        payments.record(db, staff, vouchers[0], day=day, amount=D("108.10"), method="private")
    assert e.value.field == "payer"
    payments.record(db, staff, vouchers[0], day=day, amount=D("108.10"), method="private", payer=owner.object_id)
    payments.record(db, staff, vouchers[1], day=day, amount=D("108.10"), method="card")
    payments.record(db, staff, vouchers[2], day=day, amount=D("108.10"), method="cash")
    seen = {p["key"]: p for p in bank.view(db, staff, firm.object_id)["pockets"]}
    assert {k: p["amount"] for k, p in seen.items()} == {"private": D("108.10"), "credit_card": D("108.10"), "cash": D("-108.10")}
    assert "Minus" in seen["cash"]["warning"]
    read(db, staff, firm, month("1000", one("-200.00", own="A"), one("-108.10", own="B"), one("-108.10", own="C")))
    a, b, c = sorted(rows(db, staff, firm), key=lambda r: r["amount"])
    say(db, staff, firm, a, "cash")
    say(db, staff, firm, b, "credit_card")
    say(db, staff, firm, c, "private_back", note="Pat, Notar")
    assert pocket(db, staff, firm) == {"cash": D("91.90")}


def test_private_is_only_for_supplier_bills(db, staff, firm):
    with pytest.raises(Invalid) as e:
        payments.record(db, staff, sold(db, staff, "100.00"), day=date(2026, 11, 3), amount=D("108.10"), method="private",
                        payer=staff.object_id)
    assert e.value.field == "method" and "Lieferanten" in e.value.detail


def test_a_transfer_takes_both_lines(db, staff, firm):
    bank.add_account(db, staff, firm.object_id, OTHER, "EUR")
    db.add(FxRate(currency="EUR", month=date(2026, 11, 1), rate=D("0.94")))
    db.flush()
    read(db, staff, firm, month("20000", one("-940.00")))
    row, = rows(db, staff, firm)
    with pytest.raises(Invalid, match="Gegenbuchung auf dem anderen Konto fehlt"):
        say(db, staff, firm, row, "transfer")
    eur = auszug("2026-11-01", "2026-11-30", "0", "1000", ntry("1000", "2026-11-10", own="X1", ccy="EUR"), iban=OTHER, ccy="EUR")
    read(db, staff, firm, eur)
    other, = rows(db, staff, firm, "EUR")
    done = say(db, staff, firm, row, "transfer", line=other["id"])
    event = db.get(MoneyEvent, done.money_event_id)
    assert (event.currency, event.rate) == ("EUR", D("0.94")) and bank_explain.open_lines(db, firm.object_id) == []
    bank_explain.undo(db, staff, firm.object_id, done.id, "Doch nicht")
    assert len(bank_explain.open_lines(db, firm.object_id)) == 2


# ── Wörter, Vorschläge, Rechte ──────────────────────────────────────────────────────────────

def test_a_word_fits_its_direction_and_says_who():
    assert bw.word_problem("capital", D("-1"), None)[0] == "word"
    assert bw.word_problem("private_back", D("-1"), " ")[0] == "note"
    assert bw.word_problem("quatsch", D("1"), None)[0] == "word"
    assert bw.word_problem("fee", D("-1"), None) is None
    assert all(bw.choices(D(s)) for s in ("1", "-1"))


def test_the_same_party_is_suggested_like_last_time_and_two_equal_invoices_never(db, staff, firm):
    read(db, staff, firm, month("5000", one("-80.00", own="A", name="SVA St. Gallen"), one("-91.00", "2026-11-20", "B", name="SVA  St. Gallen")))
    late, early = rows(db, staff, firm)
    assert late["suggestion"] is None
    say(db, staff, firm, early, "social")
    assert rows(db, staff, firm)[0]["suggestion"] | {"events": []} == {
        "word": "social", "label": bw.WORDS["social"].word, "about": "wie letztes Mal, damals 80.00", "events": [],
        "pays": [], "line": None, "note": None, "other_name": False}
    for _ in range(2):
        sold(db, staff, "100.00")
    read(db, staff, firm, month("4829", one("108.10", "2026-12-02", "Z"), start="2026-12-01", end="2026-12-05"))
    row, = rows(db, staff, firm, when="2026-12")
    assert row["suggestion"] is None
    assert len(bank_explain.options(db, staff, firm.object_id, row["id"])["invoices"]) == 2


def test_only_the_admin_and_nothing_secret_in_the_log(db, staff, firm):
    read(db, staff, firm, month("0", one("20000.00")))
    row, = rows(db, staff, firm)
    clerk = new_person(db, "employee")
    for call in (lambda: say(db, clerk, firm, row, "capital"), lambda: bank_explain.options(db, clerk, firm.object_id, row["id"]),
                 lambda: rows(db, clerk, firm), lambda: takeover.undo(db, clerk, firm.object_id, "x")):
        with pytest.raises(Forbidden):
            call()
    say(db, staff, firm, row, "contribution", note="Geheimer Satz")
    _buy(db, staff, firm, document(db, raw=b"V", name="Vertrag"))
    logged = " ".join(db.execute(text("SELECT changes::text FROM log WHERE table_name IN ('bank_explanations', 'takeovers')")).scalars())
    assert logged and "Geheimer" not in logged and "90000" not in logged and "Steiner" not in logged
    assert {"bank_explanations", "takeovers"} <= history.ADMIN_ONLY
    with pytest.raises(Exception, match="nie geändert"):
        db.execute(text("UPDATE bank_explanations SET word = 'fee'"))


def test_removing_the_account_takes_its_explanations_along(db, staff, firm):
    raw = month("0", one("20000.00"))
    read(db, staff, firm, raw)
    done = say(db, staff, firm, rows(db, staff, firm)[0], "capital")
    bank.remove_account(db, staff, firm.object_id, account(db, staff, firm)["id"])
    assert db.query(MoneyEvent).filter(MoneyEvent.reverses_id == done.money_event_id).count() == 1
    read(db, staff, firm, raw)
    assert rows(db, staff, firm)[0]["open"]


def test_tasks_missing_statement_and_open_lines(db, staff, firm, monkeypatch):
    nr = firm.object_id
    read(db, staff, firm, month("0", one("20000.00")))

    def mine():
        return [t.key for t in bank_explain._tasks(db) if t.object_id == nr]
    acc = account(db, staff, firm)["id"]
    monkeypatch.setattr(clock, "today", lambda: date(2027, 1, 4))
    assert mine() == [f"bank-lines:{nr}"]
    monkeypatch.setattr(clock, "today", lambda: date(2027, 1, 5))
    assert mine() == [f"bank-statement:{acc}:2026-12", f"bank-lines:{nr}"]
    say(db, staff, firm, rows(db, staff, firm)[0], "capital")
    assert mine() == [f"bank-statement:{acc}:2026-12"]
    assert all(t.rule == "bank" for t in bank_explain._tasks(db)) and tasks.collect(db)


def test_what_is_booked_but_not_on_the_account(db, staff, firm):
    payments.record(db, staff, sold(db, staff, "100.00"), day=date(2026, 11, 9), amount=D("108.10"), method="bank")
    read(db, staff, firm, month("0", closing="0"))
    seen, = bank.view(db, staff, firm.object_id)["unseen"]
    assert seen["amount"] == D("108.10")


def test_the_routes(db, staff, firm, monkeypatch):
    monkeypatch.setattr(db, "commit", db.flush)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: staff
    try:
        http, base = TestClient(app), f"/api/v1/erp/companies/{firm.object_id}/bank"
        read(db, staff, firm, month("0", one("20000.00")))
        row, = rows(db, staff, firm)
        got = http.get(f"{base}/lines/{row['id']}").json()
        assert {w["key"] for w in got["words"]} >= {"capital", "tax"} and "fee" in {w["key"] for w in got["words"]}
        bad = http.post(f"{base}/lines/{row['id']}", json={"word": "takeover"})
        assert bad.status_code == 400 and bad.json()["field"] == "word"
        assert http.post(f"{base}/lines/{row['id']}", json={"word": "capital"}).status_code == 200
        acc = account(db, staff, firm)["id"]
        shown = http.get(f"{base}/accounts/{acc}/lines", params={"month": NOV}).json()["lines"][0]
        assert shown["explained"]["label"] == "Stammkapital"
        assert http.post(f"{base}/explanations/{shown['explained']['id']}/undo", json={"reason": "x"}).status_code == 200
        doc = document(db, raw=b"V", name="Vertrag")
        body = {"day": "2026-11-01", "seller": "HS", "price": "90'000", "assets": "65000", "goods": "15000", "goodwill": "9999",
                "document": doc.object_id}
        wrong = http.post(f"{base}/takeover", json=body)
        assert wrong.status_code == 400 and wrong.json()["field"] == "price"
        done = http.post(f"{base}/takeover", json={**body, "goodwill": "10000"})
        assert done.status_code == 200 and done.json()["takeover"]["price"] == "90000.00"
        assert http.post(f"{base}/takeover/undo", json={"reason": "x"}).json()["takeover"] is None
    finally:
        app.dependency_overrides.clear()


def test_i40_no_line_and_no_payment_counts_twice(db, staff, firm):
    paid = payments.record(db, staff, sold(db, staff, "100.00"), day=date(2026, 11, 9), amount=D("108.10"), method="bank")
    read(db, staff, firm, month("0", one("108.10")))
    row, = rows(db, staff, firm)
    accept(db, staff, firm, row)
    check = next(c for c in invariants.CHECKS if c.key == "I40")
    assert check.fn(db) == []
    db.add(BankExplanation(company_object_id=firm.object_id, word="payment", line_ids=[row["id"]], event_ids=[paid.id]))
    db.flush()
    assert len(check.fn(db)) == 2


# ── Eine Zahlung für mehrere Rechnungen (Änderungsakte U50) ─────────────────────────────────────────

def _choice(db, staff, firm, row):
    return bank_explain.options(db, staff, firm.object_id, row["id"])["invoices"]


def _pays(found, *vouchers):
    by = {i["voucher"]: i for i in found}
    return [{"voucher": v.id, "bill": by[v.id]["bill"]} for v in vouchers]


def test_one_receipt_pays_several_invoices_in_the_chosen_order(db, staff, firm):
    """200 kommen, offen sind 108.10 und 108.10: die erste ist ganz bezahlt, an der zweiten bleiben 16.20 offen."""
    a, b = sold(db, staff, "100.00"), sold(db, staff, "100.00")
    read(db, staff, firm, month("0", one("200.00")))
    row, = rows(db, staff, firm)
    done = say(db, staff, firm, row, "invoice", pays=_pays(_choice(db, staff, firm, row), b, a))
    assert payments.balance_of(db, b).open == 0 and payments.balance_of(db, a).open == D("16.20")
    assert len(done.event_ids) == 2 and not rows(db, staff, firm)[0]["open"]
    assert [f.violations for f in invariants.run(db, only={"I40", "I41"}) if not f.ok] == []


def test_more_money_than_open_asks_first(db, staff, firm):
    """Bug-Form: 1'000 für eine Rechnung über 108.10 landeten still ganz dort – die vergessene zweite würde gemahnt."""
    a = sold(db, staff, "100.00")
    read(db, staff, firm, month("0", one("1000.00")))
    row, = rows(db, staff, firm)
    pays = _pays(_choice(db, staff, firm, row), a)
    with pytest.raises(Invalid, match="Fehlt eine Rechnung") as e:
        say(db, staff, firm, row, "invoice", pays=pays)
    assert e.value.field == "over" and payments.balance_of(db, a).open == D("108.10")
    say(db, staff, firm, row, "invoice", pays=pays, over=True)
    assert payments.balance_of(db, a).open == D("-891.90")


def test_an_invoice_that_would_get_nothing_is_refused(db, staff, firm):
    a, b = sold(db, staff, "100.00"), sold(db, staff, "100.00")
    read(db, staff, firm, month("0", one("50.00")))
    row, = rows(db, staff, firm)
    with pytest.raises(Invalid, match="nichts mehr übrig") as e:
        say(db, staff, firm, row, "invoice", pays=_pays(_choice(db, staff, firm, row), a, b))
    assert e.value.field == "pays"


def test_one_debit_pays_several_supplier_bills_and_is_suggested(db, staff, firm):
    """Zwei Rechnungen EINES Lieferanten ergeben genau die Belastung → vorgeschlagen; ein Klick bezahlt beide."""
    one_ = db.get(MoneyEvent, _supplier_bill(db, staff, "Verzinkerei Muster", number="R-1").id)
    two = _again(db, staff, one_, "R-2", "100.00")
    read(db, staff, firm, month("5000", one("-535.10")))
    row, = rows(db, staff, firm)
    assert [p["bill"] for p in row["suggestion"]["pays"]] == [one_.id, two.id] and "R-1, R-2" in row["suggestion"]["about"]
    accept(db, staff, firm, row)
    assert all(payments.balance_of(db, db.get(Voucher, e.voucher_id)).open == 0 for e in (one_, two))


def _again(db, staff, event, number, price):
    """Eine zweite Rechnung desselben Lieferanten an einem anderen Auftrag."""
    order = make_order(db, staff)
    paper = _paper(db, order.object_id, name=number)
    return expenses.book(db, staff, order.object_id, BillIn(
        document=paper.object_id, party=db.get(Voucher, event.voucher_id).party_object_id, number=number, day=event.doc_date,
        lines=[BillLineIn(kind="cost", text="Verzinken", price=price, tax_code="normal")]), at_order=True)


def test_one_of_several_payments_is_undone_only_with_the_explanation(db, staff, firm):
    a, b = sold(db, staff, "100.00"), sold(db, staff, "100.00")
    raw = month("0", one("216.20"))
    read(db, staff, firm, raw)
    row, = rows(db, staff, firm)
    done = say(db, staff, firm, row, "invoice", pays=_pays(_choice(db, staff, firm, row), a, b))
    with pytest.raises(Conflict, match="eine von 2 aus derselben Bankzeile"):
        payments.reverse(db, staff, done.event_ids[1], reason="falsch")
    bank_explain.undo(db, staff, firm.object_id, done.id, "Anders verteilen")
    assert payments.balance_of(db, a).open == payments.balance_of(db, b).open == D("108.10")
    assert rows(db, staff, firm)[0]["open"]
    say(db, staff, firm, rows(db, staff, firm)[0], "invoice", pays=_pays(_choice(db, staff, firm, row), b, a))
    assert payments.balance_of(db, a).open == payments.balance_of(db, b).open == 0


def test_removing_the_account_opens_what_one_line_paid_together(db, staff, firm):
    a, b = sold(db, staff, "100.00"), sold(db, staff, "100.00")
    raw = month("0", one("216.20"))
    read(db, staff, firm, raw)
    row, = rows(db, staff, firm)
    say(db, staff, firm, row, "invoice", pays=_pays(_choice(db, staff, firm, row), a, b))
    bank.remove_account(db, staff, firm.object_id, account(db, staff, firm)["id"])
    assert payments.balance_of(db, a).open == payments.balance_of(db, b).open == D("108.10")
    read(db, staff, firm, raw)
    assert rows(db, staff, firm)[0]["open"]


def test_the_split_loses_no_rappen():
    """Rein: der Reihe nach gefüllt, Σ Teile = Betrag; Franken einer Fremdwährung verteilt ohne Rest."""
    assert bw.fill(D("200"), [D("108.10"), D("108.10")], ["1", "2"], "CHF", over=False) == ([D("108.10"), D("91.90")], None)
    assert bw.fill(D("300"), [D("108.10"), D("108.10")], ["1", "2"], "CHF", over=False)[1][0] == "over"
    assert bw.fill(D("300"), [D("108.10"), D("108.10")], ["1", "2"], "CHF", over=True)[0] == [D("108.10"), D("191.90")]
    assert bw.fill(D("108.12"), [D("108.10")], ["1"], "CHF", over=False) == ([D("108.12")], None), "Rappen halten nicht an"
    parts = money.spread(D("100.00"), [D("1"), D("1"), D("1")])
    assert parts == [D("33.34"), D("33.33"), D("33.33")] and sum(parts) == 100


def _forwarder(db, staff):
    """Der Spediteur: Fracht 108.10 und Einfuhrsteuer 82.42 am selben Beleg."""
    from app.schemas.expenses import ImportIn
    fee = _supplier_bill(db, staff, "Spedition Muster", price="100.00", number="R-1")
    voucher = db.get(Voucher, fee.voucher_id)
    place = payments.place_of(db, voucher)
    paper = _paper(db, place, art=expenses.IMPORT_ART, name="Verfügung")
    duty = expenses.book_import(db, staff, place, ImportIn(document=paper.object_id, party=voucher.party_object_id,
                                                          number="22DE1", day=clock.today(), tax="82.42"), at_order=True)
    return voucher, fee, duty


def test_freight_and_import_tax_in_one_debit(db, staff, firm):
    """Bug-Form (Prüfung U50): vorgeschlagen, aber «Bestätigen» wies die Einfuhr immer ab."""
    voucher, fee, duty = _forwarder(db, staff)
    read(db, staff, firm, month("5000", one("-190.52")))
    row, = rows(db, staff, firm)
    assert [p["bill"] for p in row["suggestion"]["pays"]] == [fee.id, duty.id]
    accept(db, staff, firm, row)
    assert payments.balance_of(db, voucher).open == 0 and {b["open"] for b in expenses.bills_of(db, voucher)} == {"0.00"}
    assert [f.violations for f in invariants.run(db, only={"I38", "I40", "I41"}) if not f.ok] == []


def test_a_part_of_a_bank_line_is_never_taken_for_by_hand(db, staff, firm):
    """Nur die erste Zahlung einer Zeile trägt die Referenz – die übrigen hiessen in der Bankdatei «von Hand erfasst»."""
    from app.services import bank_file
    a, b = sold(db, staff, "100.00"), sold(db, staff, "100.00")
    read(db, staff, firm, month("0", one("216.20")))
    row, = rows(db, staff, firm)
    done = say(db, staff, firm, row, "invoice", pays=_pays(_choice(db, staff, firm, row), a, b))
    second = db.get(MoneyEvent, done.event_ids[1])
    line_ = type("Row", (), {"day": second.doc_date, "key": "x"})()
    assert second.reference is None and "von Hand" not in bank_file._ByHand(db, [], []).why(line_, b, D("108.10"))
    here = type("Row", (), {"key": db.get(BankLine, row["id"]).key})()            # die Zeile steht in dieser Datei: es sind zwei
    assert bank_file._ByHand(db, [], [here]).why(line_, b, D("108.10")) is None
    hand = sold(db, staff, "100.00")
    payments.record(db, staff, hand, day=second.doc_date, amount=D("108.10"), method="bank")
    assert "von Hand" in bank_file._ByHand(db, [], []).why(line_, hand, D("108.10"))


# ── Zurückgekommen (B4) ─────────────────────────────────────────────────────────────────────

def _green(db):
    assert [f.violations for f in invariants.run(db, only={"I38", "I39", "I40", "I41", "I42"}) if not f.ok] == []


def _open(db, voucher_id):
    return payments.balance_of(db, db.get(Voucher, voucher_id)).open


def _bill_100(db, staff, name, number="R-1"):
    return _supplier_bill(db, staff, name, price="100.00", number=number)


def test_a_returned_payment_opens_the_bill_again(db, staff, firm):
    """IBAN falsch: die Bank schreibt die Zahlung zurück. Beide Zeilen gehören zusammen, die Rechnung ist wieder offen."""
    bill = _bill_100(db, staff, "Hydro AG")
    read(db, staff, firm, month("1000", one("-108.10", own="A", name="HYDRO AG ZUERICH"),
                                one("108.10", "2026-11-14", "B", name="Hydro AG")))
    back, first = rows(db, staff, firm)
    accept(db, staff, firm, first)
    assert not _open(db, bill.voucher_id)
    back = rows(db, staff, firm)[0]
    assert back["suggestion"]["word"] == bw.RETURNED and back["suggestion"]["line"] == first["id"]
    assert "wieder offen" in back["suggestion"]["about"]
    accept(db, staff, firm, back)
    assert all(not r["open"] and r["explained"]["word"] == bw.RETURNED for r in rows(db, staff, firm))
    assert _open(db, bill.voucher_id) == D("108.10")
    _green(db)


def test_a_returned_payment_of_the_bank_file_or_by_hand(db, staff, firm):
    """Auch was die Referenz der Bankdatei oder ein Mensch gebucht hat, wird gegengebucht – jede genau einmal."""
    a, b = (_bill_100(db, staff, f"L{i} AG", f"N{i}") for i in range(2))
    read(db, staff, firm, month("1000", one("-108.10", own="A"), one("-108.10", "2026-11-11", "B"),
                                one("108.10", "2026-11-14", "C"), one("108.10", "2026-11-15", "D")))
    lines = {x.key: x for x in db.query(BankLine)}
    key = next(k for k in lines if k.startswith("A"))
    payments.record(db, staff, db.get(Voucher, a.voucher_id), day=date(2026, 11, 10), amount=D("108.10"), method="bank", reference=key)
    hand = payments.record(db, staff, db.get(Voucher, b.voucher_id), day=date(2026, 11, 11), amount=D("108.10"), method="bank")
    got = {r["id"]: r for r in rows(db, staff, firm)}
    ids = {k[0]: x.id for k, x in lines.items()}
    assert not got[ids["A"]]["open"]
    say(db, staff, firm, got[ids["B"]], "payment", events=[hand.id])
    say(db, staff, firm, got[ids["C"]], bw.RETURNED, line=ids["A"])
    say(db, staff, firm, got[ids["D"]], bw.RETURNED, line=ids["B"])
    assert [_open(db, x.voucher_id) for x in (a, b)] == [D("108.10")] * 2
    booked = db.query(MoneyEvent.id).filter(MoneyEvent.kind == money.PAYMENT)
    assert booked.count() == db.query(MoneyEvent).filter(MoneyEvent.reverses_id.in_(booked)).count() == 2
    _green(db)


def test_a_returned_payment_is_offered_only_where_it_fits(db, staff, firm):
    """Derselbe Betrag in der Gegenrichtung, davor, auf demselben Konto – sonst gibt es sie nicht zur Wahl."""
    read(db, staff, firm, month("1000", one("-50.00", own="A", name="X AG"), one("50.00", "2026-11-05", "B", name="X AG"),
                                one("49.00", "2026-11-20", "C", name="X AG"), one("50.00", "2026-11-21", "D", name="Kunde AG")))
    by = {r["amount"] if r["day"].day != 21 else "D": r for r in rows(db, staff, firm)}
    early, less, other = by[D("50.00")], by[D("49.00")], by["D"]
    for r in (early, less):
        assert bank_explain.options(db, staff, firm.object_id, r["id"])["returns"] == [] and r["suggestion"] is None
        with pytest.raises(Invalid) as e:
            say(db, staff, firm, r, bw.RETURNED, line=by[D("-50.00")]["id"])
        assert e.value.field == "line"
    assert other["suggestion"] is None, "ein anderer Name: zur Wahl, aber kein Vorschlag"
    assert len(bank_explain.options(db, staff, firm.object_id, other["id"])["returns"]) == 1


def test_the_reversal_of_the_bank_is_a_return(db, staff, firm):
    """``RvslInd``: der Vorschlag kommt auch ohne Namen; zurückgenommen sind beide Zeilen wieder offen."""
    raw = auszug("2026-11-01", "2026-11-30", "1000", "1000", ntry("-108.10", "2026-11-10", own="A"),
                 ntry("108.10", "2026-11-12", own="A", back=True))
    read(db, staff, firm, raw)
    back, first = rows(db, staff, firm)
    assert back["suggestion"]["word"] == bw.RETURNED and first["suggestion"] is None
    accept(db, staff, firm, back)
    row = rows(db, staff, firm)[0]
    bank_explain.undo(db, staff, firm.object_id, row["explained"]["id"], "Falsch gewählt")
    assert all(r["open"] for r in rows(db, staff, firm))
    _green(db)


def test_a_return_after_the_month_is_closed_keeps_the_books(db, staff, firm):
    bill = _bill_100(db, staff, "Hydro AG")
    read(db, staff, firm, month("1000", one("-108.10", own="A", name="Hydro AG")))
    accept(db, staff, firm, rows(db, staff, firm)[0])
    periods.close(db, staff, firm.object_id, date(2026, 11, 30))
    read(db, staff, firm, month("891.90", one("108.10", "2026-12-02", "B", name="Hydro AG"), start="2026-12-01", end="2026-12-05"))
    accept(db, staff, firm, rows(db, staff, firm, when="2026-12")[0])
    assert _open(db, bill.voucher_id) == D("108.10")
    _green(db)


# ── Kartenauszahlung mit Erstattung (B8) ────────────────────────────────────────────────────

@pytest.mark.parametrize("cards, paid, ok", [
    (("5000", "-5000", "200"), "121.40", True), (("1000", "-1000", "150"), "132.15", True), (("1000", "-1000"), "-15.30", True),
    (("1000", "-1000", "150"), "20.00", False), (("540.50",), "300.00", False), (("540.50",), "600.00", False)])
def test_the_fee_is_measured_at_what_the_customers_paid(cards, paid, ok):
    values = [D(c) for c in cards]
    why = bw.fee_problem(sum(values), D(paid), "CHF", came=sum(v for v in values if v > 0))
    assert (why is None) is ok, why


def test_a_payout_with_a_refund_in_it(db, staff, firm):
    big, small = sold(db, staff, "1000.00"), sold(db, staff, "150.00")
    taken, other = by_card(db, big, "1081.00"), by_card(db, small, "162.15")
    back = payments.refund(
        db, None, big, day=date(2026, 11, 6), amount=D("1081.00"), method="online", source=payments.STRIPE, reference="re_1")
    read(db, staff, firm, month("0", one("142.75", "2026-11-12", "A")))
    row, = rows(db, staff, firm)
    say(db, staff, firm, row, "payout", events=[taken.id, other.id, back.id])
    assert not rows(db, staff, firm)[0]["open"]
    _green(db)


# ── Vorschläge: anderer Name, anderer Betrag (B9) ───────────────────────────────────────────

@pytest.mark.parametrize("a, b, same", [
    ("HYDRO AG ZUERICH", "Hydro AG", True), ("Müller GmbH", "MUELLER GMBH", True), ("Hans Müller", "Muller Hans", True),
    ("Hans Meier", "Hans Müller", False), ("Swisscom (Schweiz) AG", "Hydro AG", False), ("AG", "GmbH", False), ("", "Hydro AG", False)])
def test_the_name_of_the_bank_and_ours(a, b, same):
    assert bw.same_name(a, b) is same and bw.same_name(b, a) is same


def test_another_name_is_suggested_last_and_says_so(db, staff, firm):
    _bill_100(db, staff, "Hydro AG")
    read(db, staff, firm, month("1000", one("-108.10", own="A", name="Swisscom AG"), one("-108.10", "2026-11-12", "B", name="HYDRO AG")))
    right, wrong = (r["suggestion"] for r in rows(db, staff, firm))
    assert (right["word"], right["other_name"]) == ("invoice", False)
    assert (wrong["word"], wrong["other_name"]) == ("invoice", True)


def test_of_two_equal_bills_the_name_decides(db, staff, firm):
    _bill_100(db, staff, "Hydro AG")
    b = _bill_100(db, staff, "Zimmer AG", "N2")
    read(db, staff, firm, month("1000", one("-108.10", own="A", name="ZIMMER AG")))
    assert [p["voucher"] for p in rows(db, staff, firm)[0]["suggestion"]["pays"]] == [b.voucher_id]


def test_like_last_time_takes_the_amount_that_fits(db, staff, firm):
    """Von derselben Bank kommen Gebühr und Rate: die Gebühr schlägt nicht die Rate vor, die Rate nicht die Gebühr."""
    read(db, staff, firm, month("9000", one("-15.00", own="A", name="Bank AG"), one("-2000.00", "2026-11-11", "B", name="Bank AG"),
                                one("-15.00", "2026-11-20", "C", name="Bank AG"), one("-300.00", "2026-11-21", "D", name="Bank AG")))
    by = {r["day"].day: r for r in rows(db, staff, firm)}
    say(db, staff, firm, by[10], "fee")
    say(db, staff, firm, by[11], "loan", note="Rate")
    by = {r["day"].day: r["suggestion"] for r in rows(db, staff, firm)}
    assert (by[20]["word"], by[20]["about"]) == ("fee", "wie letztes Mal")
    assert (by[21]["word"], by[21]["about"]) == ("loan", "wie letztes Mal, damals 2'000.00")


# ── Tempo (B6) ──────────────────────────────────────────────────────────────────────────────

def test_the_page_of_expenses_does_not_read_every_explanation(db, staff, firm):
    """►► Wächter: je weitere Zahlung nur wenige Abfragen, und nie die Erklärungen aller anderen Zeilen. ◄◄ (War: je Zahlung alle –
    nach einem Jahr zehn Sekunden.)"""
    def cost():
        db.flush()
        db.expire_all()
        got = {"n": 0, "rows": 0}

        def seen(conn, cursor, statement, *_):
            got["n"] += 1
            if "bank_explanations" in statement and cursor.description:
                got["rows"] += cursor.rowcount
        sa_event.listen(db.get_bind(), "after_cursor_execute", seen)
        try:
            expenses.company_view(db, firm.object_id, staff)
        finally:
            sa_event.remove(db.get_bind(), "after_cursor_execute", seen)
        return got

    paid: list = []

    def pay(k, same=False):
        for _ in range(k):
            n = len(paid)
            party = paid[-1].party_object_id if same else new_firm(db, f"P{n} AG", country="Schweiz").object_id
            bill = expenses.book(db, staff, firm.object_id, _company_bill(
                _paper(db, firm.object_id), party, number=f"P{n}", day=date(2026, 11, 2), cost_kind="rent"), at_order=False)
            paid.append(payments.record(db, staff, db.get(Voucher, bill.voucher_id), day=date(2026, 11, 3), amount=D("50.00"),
                                        method="bank", sure=same))

    read(db, staff, firm, month("9000", *[one("-1.00", own=f"F{i}") for i in range(12)], one("-50.00", own="Z")))
    for r in rows(db, staff, firm):
        if r["amount"] == D("-1.00"):
            say(db, staff, firm, r, "fee")
    pay(1)
    pay(1)
    few = cost()
    pay(4, same=True)
    pay(4)
    say(db, staff, firm, _row_of(db, staff, firm, "-50.00"), "payment", events=[paid[0].id])
    many = cost()
    assert many["rows"] <= 2, "die Erklärungen anderer Zeilen gehören nicht geladen"
    assert many["n"] <= few["n"] + 1, "je Rechnung oder Lieferant keine eigene Abfrage"


def _row_of(db, staff, firm, amount):
    return next(r for r in rows(db, staff, firm) if r["amount"] == D(amount))


# ── Der Kurs der Karte (B13) ────────────────────────────────────────────────────────────────

def test_a_small_minus_of_the_card_is_the_rate_not_a_missing_bill(db, staff, firm):
    for m in (11, 12):
        db.add(FxRate(currency="EUR", month=date(2026, m, 1), rate=D("0.94")))
    db.flush()
    bill = _supplier_bill(db, staff, "Werkzeug GmbH", price="100.00", currency="EUR", tax_code="none")
    payments.record(db, staff, db.get(Voucher, bill.voucher_id), day=date(2026, 11, 3), amount=D("100.00"), method="card")
    read(db, staff, firm, month("1000", one("-95.70", own="A")))
    say(db, staff, firm, rows(db, staff, firm)[0], "credit_card")
    p = next(p for p in bank.view(db, staff, firm.object_id)["pockets"] if p["key"] == "credit_card")
    assert p["amount"] == D("-1.70") and "Kurs" in p["warning"] and "Lieferantenrechnung" not in p["warning"]
    read(db, staff, firm, month("904.30", one("-200.00", "2026-12-02", "B"), start="2026-12-01", end="2026-12-05"))
    say(db, staff, firm, rows(db, staff, firm, when="2026-12")[0], "credit_card")
    p = next(p for p in bank.view(db, staff, firm.object_id)["pockets"] if p["key"] == "credit_card")
    assert "Lieferantenrechnung" in p["warning"]
