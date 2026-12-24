"""►►► **Nachprüfung «Geld kommt herein»** (24.12.2026) – was nach «Rechnung ersetzen» und einer gutgeschriebenen Anzahlung mit
zu viel oder zu früh bezahltem Geld geschieht, und was eine Rechnung über den Empfänger wissen muss. ◄◄◄"""

# ruff: noqa: F811
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.core import clock
from app.domain import accounts, vat_return
from app.domain import ledger as ledger_rules
from app.domain.errors import Invalid
from app.models import Address, Document, Order, ReminderPause
from app.schemas.money import CancelIn, FeeIn, PartIn, PauseIn, ReminderIn, ReplaceIn
from app.services import a4, credits, invoices, ledger, outbox, payments, reminders, replacing, sites, stripe_pay, tasks
from app.services import money as beleg
from tests import invariants
from tests.test_geld_herein import _credit, _deposited, _nr, _order, _pay, _v, db, staff  # noqa: F401
from tests.test_karte import _completed, _hook, _sent_invoice, ready  # noqa: F401
from tests.test_rechnung_ersetzen import _bill, _day, _html, _replace, _row, _vat

D = Decimal
Q = date(2027, 1, 1)


def _view(db, staff, order):
    return beleg.view(db, order.object_id, staff)


def _all_ok(db):
    """Jede Invariante, nicht nur die des Belegs."""
    found = invariants.run(db)
    assert all(f.ok for f in found), {f.check.key: f.violations for f in found if not f.ok}


def _books(db, order):
    company = sites.require_own(db, order.company_object_id)
    return ledger_rules.balances(ledger.Book(db, company).postings, date(2027, 12, 1))


def _refund_task(db, order) -> bool:
    return any(t.key.startswith("money-refund:") and t.object_id == order.object_id for t in tasks.collect(db))


# ── 1 · Zu viel bezahlt nach dem Ersetzen ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("swap", [False, True])
@pytest.mark.parametrize("case,keep", [("twice", "1081.00"), ("ahead", "540.50"), ("dividend", "200.00")])
def test_too_much_money_can_be_kept_as_before(db, staff, monkeypatch, swap, case, keep):
    """Ersetzt oder nicht: derselbe Betrag lässt sich behalten, mit derselben Steuer und denselben Büchern."""
    _day(monkeypatch, date(2027, 2, 1))
    order = _order(db, staff)
    tax, books = _vat(db, order, Q), _books(db, order)
    if case == "ahead":
        _pay(db, staff, order, "1621.50")
    doc = _bill(db, staff, order)
    if swap:
        doc, _ = _replace(db, staff, order, doc)
    if case == "twice":
        _pay(db, staff, order, "1081.00")
        _pay(db, staff, order, "1081.00", sure=True)
    if case == "dividend":
        payments.write_off(db, staff, _v(db, order), day=clock.today(), reason="Konkurs")
        _pay(db, staff, order, "200")
    seen = _view(db, staff, order)
    assert (seen["may_keep"], D(seen["keepable"]), seen["keep_why"]) == (True, D(keep), None)
    assert _refund_task(db, order)
    payments.keep_overpayment(db, staff, _v(db, order), day=clock.today())
    assert _view(db, staff, order)["state"] == "settled" and not _refund_task(db, order)
    due = {"twice": "162.00", "ahead": "121.50", "dividend": "14.99"}[case]
    assert _vat(db, order, Q) - tax == D(due)
    after = _books(db, order)
    assert after.get(accounts.CUSTOMERS, D(0)) == books.get(accounts.CUSTOMERS, D(0))
    assert after.get(accounts.DEPOSITS, D(0)) == books.get(accounts.DEPOSITS, D(0))
    _all_ok(db)


def test_an_unpaid_new_invoice_is_not_partly_paid(db, staff):
    order = _order(db, staff)
    _replace(db, staff, order, _bill(db, staff, order))
    seen = _view(db, staff, order)
    assert (seen["state"], seen["open"], seen["credited"]) == ("open", "1081.00", "0.00")


# ── 2 · Die Quittung vor der Steuerpflicht ──────────────────────────────────────────────────────────

@pytest.mark.real_vat_start
def test_no_tax_on_a_receipt_before_we_are_liable(db, staff, monkeypatch):
    """Geld im Dezember 2026: die Quittung weist keine MWST aus, gebucht ist sie im Januar; ab dem 1.1. steht sie darauf."""
    _day(monkeypatch, date(2026, 12, 28))
    order = _order(db, staff)
    early = _pay(db, staff, order, "500")
    said = _html(db, db.get(Document, early.document_id))
    assert "8.1 %" not in said and "37.47" not in said and "weist keine MWST aus" in said
    assert early.period == vat_return.LIABLE_FROM and early.doc_date == date(2026, 12, 28)
    _day(monkeypatch, date(2027, 1, 5))
    late = _pay(db, staff, order, "100")
    assert "darin MWST" in _html(db, db.get(Document, late.document_id))
    bill = _html(db, _bill(db, staff, order))
    assert "81.00" in bill and "37.47" not in bill and "Bereits erhalten" in bill
    assert _vat(db, order, Q) == D("81.00")


# ── 3 · Wer die Rechnung bekommt ────────────────────────────────────────────────────────────────────

def _no_city(db, order):
    row = db.query(Address).join(Order, Order.party_object_id == Order.party_object_id).filter(Order.id == order.id)
    who = beleg.people.by_object_id(db, order.party_object_id)
    for a in row.filter(Address.user_id == who.id):
        a.city = a.zip = None
    db.flush()


def test_no_invoice_without_the_place_of_its_recipient(db, staff):
    """MWSTG 26: Name und Ort. Der Satz steht schon am Abschnitt; ohne Strasse geht sie."""
    order = _order(db, staff)
    order.business = False                                # privat ist keine Anschrift erfasst
    db.flush()
    seen = _view(db, staff, order)
    assert not seen["may_issue"] and "Anschrift" in seen["why"] and "privat" in seen["why"]
    with pytest.raises(Invalid) as no:
        _bill(db, staff, order)
    assert no.value.field == "party"
    with pytest.raises(Invalid) as no:
        invoices.part_release(db, staff, order.object_id, "partial", PartIn(amount="500"))
    assert no.value.field == "party"
    with pytest.raises(Invalid) as no:
        credits.cancel(db, staff, order.object_id, CancelIn(reason="x", fee=FeeIn(net="100", kind="damages")))
    assert no.value.field == "party"
    credits.cancel(db, staff, order.object_id, CancelIn(reason="x"))        # ohne Gebühr entsteht keine Rechnung

    other = _order(db, staff)
    beleg.address_book.pick(db, beleg.people.by_object_id(db, other.party_object_id).id, None, "billing", "business").street1 = ""
    db.flush()
    assert _bill(db, staff, other).art == "Rechnung"


def test_replacing_to_private_needs_the_private_address(db, staff):
    order = _order(db, staff)
    old = _bill(db, staff, order)
    with pytest.raises(Invalid) as no:
        replacing.preview(db, staff, order.object_id, ReplaceIn(invoice=_nr(old), business=False))
    assert no.value.field == "business" and "Anschrift" in str(no.value)


# ── 4 bis 7 · Was mit der ersetzten Rechnung zusammenhängt ──────────────────────────────────────────

def test_the_credit_goes_to_whom_the_old_invoice_went(db, staff):
    order = _order(db, staff)
    who = beleg.people.by_object_id(db, order.party_object_id)
    beleg.address_book.add(db, who, {"account": "private", "street1": "Heimweg 1", "zip": "9000", "city": "St. Gallen", "country": "CH"})
    old = _bill(db, staff, order)
    firm = a4.addressee_of(_html(db, old))[0]
    new, credit = _replace(db, staff, order, old, business=False)
    assert a4.addressee_of(_html(db, credit))[0] == firm
    assert a4.addressee_of(_html(db, new))[0] == who.display_name


def test_a_card_payment_on_the_old_invoice_thanks_for_the_new_one(db, staff, ready, monkeypatch):
    paper, voucher, _ = _sent_invoice(db, staff)
    order = db.get(Order, voucher.order_id)
    monkeypatch.setattr(payments, "confirm_problem", lambda *a, **k: None)
    said = []
    monkeypatch.setattr(outbox, "deliver", lambda db, **k: said.append(k))
    new, _ = _replace(db, staff, order, paper)
    assert _hook(db, _completed(voucher, paper)) != stripe_pay.UNBOOKED
    (mail,) = said
    assert _nr(new) in mail["subject"] and _nr(new) in mail["lead"] and _nr(paper) not in mail["lead"]
    assert [d.id for d in mail["documents"]] == [new.id]


def test_the_agreed_pause_moves_to_the_new_invoice(db, staff, monkeypatch):
    today = clock.today()
    order = _order(db, staff)
    old = _bill(db, staff, order)
    until = today + timedelta(days=100)
    reminders.pause(db, staff, order.object_id, PauseIn(invoice=_nr(old), until=until, reason="Raten"))
    new, _ = _replace(db, staff, order, old)
    _day(monkeypatch, today + timedelta(days=60))
    row = _row(db, staff, order, new)
    assert (row["paused_until"], row["pause_reason"], row["may_remind"]) == (until, "Raten", False)
    _day(monkeypatch, until + timedelta(days=1))                 # vorbei: die nächste erbt nichts mehr
    third, _ = _replace(db, staff, order, new)
    assert _row(db, staff, order, third)["paused_until"] is None
    event = beleg.issued(db, _v(db, order))[-1]
    assert db.query(ReminderPause).filter(ReminderPause.money_event_id == event.id).count() == 0


def test_a_reminder_of_a_replaced_invoice_asks_for_nothing(db, staff, monkeypatch):
    order = _order(db, staff)
    old = _bill(db, staff, order)
    _day(monkeypatch, clock.today() + timedelta(days=60))
    note = reminders.release(db, staff, order.object_id, ReminderIn(invoice=_nr(old)))[1]
    assert not replacing.is_replaced(db, note) and credits.credit_note(db, note) is None
    new, _ = _replace(db, staff, order, old)
    assert replacing.is_replaced(db, note)
    assert f"Ersetzt durch die Rechnung {_nr(new)}" in credits.credit_note(db, note)
    assert stripe_pay.offer(db, note) is None


# ── 8 · Eine gutgeschriebene Anzahlung, dann das ganze Geld ─────────────────────────────────────────

def test_money_after_a_credited_deposit_is_a_prepayment(db, staff, monkeypatch):
    """Die unbezahlte Anzahlung ist ganz gutgeschrieben: es gilt keine Rechnung. Was dann kommt, ist eine Vorauszahlung mit
    Quittung und ihrer Steuer (81.00) im selben Quartal, kein Zuviel."""
    _day(monkeypatch, date(2027, 2, 1))
    order, deposit = _deposited(db, staff)
    _credit(db, staff, order, deposit)
    tax = _vat(db, order, Q)
    seen = _view(db, staff, order)
    assert (seen["open"], seen["state"], seen["may_pay"]) == ("0.00", None, True) and seen["events"]
    monkeypatch.setattr(stripe_pay, "payment_service_ready", lambda: True)
    assert stripe_pay.offer(db, deposit) is None                   # die alte Anzahlung lässt sich nicht bezahlen
    paid = _pay(db, staff, order, "1081")
    assert paid.document_id is not None and _vat(db, order, Q) - tax == D("81.00")
    assert not _refund_task(db, order) and _view(db, staff, order)["state"] == "settled"
    invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=30))
    assert not _refund_task(db, order) and invoices.work_state(db, _v(db, order))["deposited"]
    assert _vat(db, order, Q) - tax == D("81.00")
    _bill(db, staff, order)
    assert _vat(db, order, Q) - tax == D("81.00") and payments.balance_of(db, _v(db, order)).open == 0
    _all_ok(db)


def test_a_paid_deposit_that_is_credited_stays_to_refund(db, staff):
    """Gegenprobe: war sie bezahlt, gehört das Geld der Partei – die Aufgabe und die Rückzahlung bleiben."""
    order, deposit = _deposited(db, staff)
    _pay(db, staff, order, "324.30")
    _credit(db, staff, order, deposit)
    seen = _view(db, staff, order)
    assert seen["open"] == "-324.30" and seen["may_refund"] and not seen["may_keep"] and _refund_task(db, order)


def test_a_late_payment_after_the_cancellation_is_still_booked(db, staff):
    """Gegenprobe: storniert – das Geld kommt trotzdem herein und ist zurückzuzahlen, nie eine Quittung."""
    order, deposit = _deposited(db, staff)
    credits.cancel(db, staff, order.object_id, CancelIn(reason="x"))
    late = _pay(db, staff, order, "324.30")
    assert late.document_id is None and _refund_task(db, order)


# ── 10 · Der Halt steht schon beim Öffnen ───────────────────────────────────────────────────────────

def test_the_missing_iban_is_said_before_the_mail_is_written(db, staff):
    order = _order(db, staff)
    assert _view(db, staff, order)["iban_why"] is None
    old = _bill(db, staff, order)
    firm = sites.require_own(db, order.company_object_id)
    firm.iban = None
    db.flush()
    other = _order(db, staff)
    assert "IBAN" in _view(db, staff, other)["iban_why"]
    _pay(db, staff, other, "1081")
    assert _view(db, staff, other)["iban_why"] is None
    data = ReplaceIn(invoice=_nr(old))
    assert "IBAN" in replacing.preview(db, staff, order.object_id, data)["halt"]
    _pay(db, staff, order, "1081")
    assert replacing.preview(db, staff, order.object_id, data)["halt"] is None      # nichts mehr zu fordern




def test_many_overpaid_orders_cost_no_more_reads(db, staff, monkeypatch):
    """Bug-Form: vier Abfragen je überzahltem Beleg – in einer Datenbank mit vielen liefen die Aufgaben davon."""
    from sqlalchemy import event

    from app.core import reading
    _day(monkeypatch, date(2027, 2, 1))

    def cost() -> int:
        db.flush()
        seen = [0]

        def count(*_a, **_k):
            seen[0] += 1
        event.listen(db.get_bind(), "before_cursor_execute", count)
        try:
            with reading.once():
                payments._refund_tasks(db)
        finally:
            event.remove(db.get_bind(), "before_cursor_execute", count)
        return seen[0]

    def overpaid() -> None:
        order = _order(db, staff)
        _bill(db, staff, order)
        _pay(db, staff, order, "1500")

    overpaid()
    one = cost()
    for _ in range(3):
        overpaid()
    assert cost() == one
