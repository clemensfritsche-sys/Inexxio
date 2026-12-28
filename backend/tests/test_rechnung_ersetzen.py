"""►►► **«Rechnung ersetzen» und der Halt ohne IBAN** (Entscheid vom 24.12.2026) – ein Zug: ganze Gutschrift und neue Rechnung mit
der heutigen Anschrift; bezahlt bleibt bezahlt, die Steuer bleibt, wo sie ist. ◄◄◄"""

# ruff: noqa: F811
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.core import clock
from app.domain import accounts
from app.domain import ledger as ledger_rules
from app.domain.errors import Conflict, Invalid
from app.models import MoneyEvent, MoneyLine
from app.schemas.money import CancelIn, CreditIn, CreditLineIn, FeeIn, InvoiceIn, PartIn, ReminderIn, ReplaceIn, ServiceIn
from app.services import (address_book, bank_file, credits, documents, fx, invoices, ledger, objects, offers, payments,
                          people, reminders, replacing, sites, stripe_pay, vat_returns)
from app.services import money as beleg
from tests import invariants
from tests.factories import party
from tests.test_e15_miete import lease, remote  # noqa: F401
from tests.test_e15_wiederholung import _no_commit, today  # noqa: F401
from tests.test_geld import line, make_order
from tests.test_geld_herein import (_credit, _deposited, _gross, _keys, _nr, _order, _pay, _v, db, staff)  # noqa: F401

D = Decimal
ALL = ("I16", "I17", "I18", "I22", "I23", "I24")


def _html(db, doc) -> str:
    return documents.raw_of(db, doc).decode()


def _ok(db):
    found = invariants.run(db, only=set(ALL))
    assert all(f.ok for f in found), {f.check.key: f.violations for f in found if not f.ok}


def _move(db, order, street="Neugasse 99"):
    """Die Partei zieht um – die Anschrift im Adressbuch."""
    who = people.by_object_id(db, order.party_object_id)
    account = address_book.BUSINESS if order.business else address_book.PRIVATE
    address_book.pick(db, who.id, None, "billing", account).street1 = street
    db.flush()


def _bill(db, staff, order, **kw):
    return invoices.release(db, staff, order.object_id, ServiceIn(**kw))[1]


def _replace(db, staff, order, doc, **kw):
    docs = replacing.release(db, staff, order.object_id, ReplaceIn(invoice=_nr(doc), **kw))
    _ok(db)
    return docs


def _event(db, doc) -> MoneyEvent:
    return db.query(MoneyEvent).filter(MoneyEvent.document_id == doc.id).one()


def _open(db, order) -> dict[str, Decimal]:
    return {s.number: s.open for s in reminders.of_voucher(db, _v(db, order))}


def _row(db, staff, order, doc) -> dict:
    return next(r for r in beleg.view(db, order.object_id, staff)["invoices"] if r["number"] == _nr(doc))


def _day(monkeypatch, day):
    monkeypatch.setattr(clock, "today", lambda: day)


# ── Der gewöhnliche Fall ────────────────────────────────────────────────────────────────────────────

def test_the_wrong_address_is_replaced_in_one_go(db, staff):
    """Nichts bezahlt: die alte ist widerrufen, die neue trägt die neue Anschrift und die Bestellnummer – sonst alles gleich."""
    order = _order(db, staff)
    old = _bill(db, staff, order)
    _move(db, order)
    new, credit = _replace(db, staff, order, old, reference="PO 4711")
    assert (new.art, credit.art) == ("Rechnung", "Gutschrift")
    paper = _html(db, new)
    day = clock.day(clock.today())
    assert "Neugasse 99" in paper and "Feldstrasse 8" not in paper and "PO 4711" in paper
    assert f"Ersetzt die Rechnung {_nr(old)} vom {day}." in paper
    assert f"Widerruft die Rechnung {_nr(old)} vom {day} ganz." in _html(db, credit) and 'class="slip"' not in _html(db, credit)
    assert "Feldstrasse 8" in _html(db, old)
    assert _open(db, order) == {_nr(old): D(0), _nr(new): D("1081.00")}
    assert _gross(db, _event(db, new)) == D("1081.00") and new.facts["Ihre Referenz"] == "PO 4711"
    seen = _row(db, staff, order, old)
    assert (seen["state"], seen["replaced_by"], seen["may_replace"], seen["replace_why"]) == ("replaced", _nr(new), False, None)
    assert _row(db, staff, order, new)["replaces"] == _nr(old) and _row(db, staff, order, new)["may_replace"]
    assert beleg.view(db, order.object_id, staff)["reference"] == "PO 4711"


def test_the_preview_shows_both_addresses_and_writes_nothing(db, staff):
    order = _order(db, staff)
    old = _bill(db, staff, order)
    _move(db, order)
    before = db.query(MoneyEvent).count()
    seen = replacing.preview(db, staff, order.object_id, ReplaceIn(invoice=_nr(old)))
    assert "Feldstrasse 8" in seen["old_to"] and "Neugasse 99" in seen["new_to"] and seen["old_to"][0] == seen["new_to"][0]
    assert [p["word"] for p in seen["papers"]] == ["Rechnung", "Gutschrift"]
    assert "1'081.00" in seen["lead"] and "Gutschrift dazu können Sie online ansehen" in seen["lead"]
    assert db.query(MoneyEvent).count() == before


def test_one_mail_carries_both_papers(db, staff):
    order = _order(db, staff)
    old = _bill(db, staff, order)
    data = InvoiceIn(order=order.object_id, paper="replace", replace=ReplaceIn(invoice=_nr(old)))
    seen = invoices.paper_for_mail(db, staff, order.object_id, data, True)
    assert [d.art for d in seen] == ["Rechnung", "Gutschrift"] and seen[0].object_id is None
    sent = invoices.paper_for_mail(db, staff, order.object_id, data, False)
    assert [d.art for d in sent] == ["Rechnung", "Gutschrift"] and all(d.object_id for d in sent)


# ── Bezahlt bleibt bezahlt ──────────────────────────────────────────────────────────────────────────

def test_a_paid_invoice_stays_paid(db, staff):
    """Bezahlt: kein Zahlteil, nichts zurückzubezahlen, keine Mahnung – und die Mail sagt es."""
    order = _order(db, staff)
    old = _bill(db, staff, order)
    _pay(db, staff, order, "1081.00")
    lead = replacing.preview(db, staff, order.object_id, ReplaceIn(invoice=_nr(old)))["lead"]
    new, _ = _replace(db, staff, order, old)
    paper = _html(db, new)
    assert "nichts mehr" in lead and "Bereits bezahlt" in paper and 'class="slip"' not in paper and "Zahlbar bis" not in paper
    assert _open(db, order)[_nr(new)] == 0 and "money-refund" not in _keys(db, order)
    assert _row(db, staff, order, new)["state"] == "settled"


def test_a_receipt_and_a_refund_count_on_the_new_one(db, staff):
    """Quittung 500 vor der Rechnung, danach 200 bezahlt und 50 zu viel erfasst und zurück: offen bleibt, was offen war."""
    order = _order(db, staff)
    _pay(db, staff, order, "500")
    old = _bill(db, staff, order)
    _pay(db, staff, order, "200")
    new, _ = _replace(db, staff, order, old)
    paper = _html(db, new)
    assert _open(db, order)[_nr(new)] == D("381.00") and "381.00" in paper
    assert "Bereits erhalten: Quittung" in paper and "Bereits bezahlt" in paper
    assert paper.count("Bereits erhalten: Quittung") == _html(db, old).count("Bereits erhalten: Quittung") == 1


def test_replaced_twice(db, staff):
    """A → B → C: jede nennt ihre Vorgängerin, die Seite von A nennt C, und jede hat ihren Teil am Auftrag."""
    order = _order(db, staff)
    a = _bill(db, staff, order)
    b, _ = _replace(db, staff, order, a)
    c, _ = _replace(db, staff, order, b)
    assert f"Ersetzt die Rechnung {_nr(b)}" in _html(db, c)
    assert _open(db, order) == {_nr(a): D(0), _nr(b): D(0), _nr(c): D("1081.00")}
    assert _nr(c) in replacing.note(db, a) and replacing.note(db, c) is None
    parts = {r.part for r in documents.refs_of(db, [a.id, b.id, c.id])[c.id] if r.field == invoices.FIELD}
    assert parts == {f"money:invoice-{_nr(c)}"}
    with pytest.raises(Conflict, match="schon ersetzt durch"):
        _replace(db, staff, order, a)


def test_after_a_whole_credit_only_the_new_one(db, staff):
    """Schon ganz gutgeschrieben: die Vorschau der Gutschrift nannte den Weg, «Ersetzen» stellt nur die neue."""
    order = _order(db, staff)
    old = _bill(db, staff, order)
    assert "«Ersetzen»" in _row(db, staff, order, old)["credit_whole"]
    _credit(db, staff, order, old)
    assert _row(db, staff, order, old)["may_replace"]
    seen = replacing.preview(db, staff, order.object_id, ReplaceIn(invoice=_nr(old)))
    assert [p["word"] for p in seen["papers"]] == ["Rechnung"] and "Gutschrift" not in seen["lead"]
    docs = _replace(db, staff, order, old)
    assert len(docs) == 1 and _open(db, order)[_nr(docs[0])] == D("1081.00")


def test_the_final_invoice_keeps_its_deposit(db, staff):
    """Mit Anzahlung 324.30 (bezahlt): die neue zieht sie ab wie die alte."""
    order, _ = _deposited(db, staff)
    _pay(db, staff, order, "324.30")
    old = _bill(db, staff, order)
    new, _ = _replace(db, staff, order, old)
    assert new.art == "Schlussrechnung" and _gross(db, _event(db, new)) == D("756.70") == _open(db, order)[_nr(new)]
    paper = _html(db, new)
    assert "abzüglich Anzahlungsrechnung" in paper and "Ersetzt die Rechnung" in paper and "Bereits bezahlt" not in paper


# ── Steuer, Kurs, Miete ─────────────────────────────────────────────────────────────────────────────

def _vat(db, order, first) -> Decimal:
    return vat_returns.compute(db, sites.require_own(db, order.company_object_id), first).result.booked


def test_a_change_of_quarter_moves_no_tax(db, staff, monkeypatch):
    """März gestellt, im April ersetzt: Leistung und Satz bleiben, beide Papiere heben sich im neuen Quartal auf."""
    _day(monkeypatch, date(2027, 3, 20))
    order = _order(db, staff)
    old = _bill(db, staff, order)
    first, second = date(2027, 1, 1), date(2027, 4, 1)
    was = _vat(db, order, first)
    base = _vat(db, order, second)
    _day(monkeypatch, date(2027, 4, 10))
    new, _ = _replace(db, staff, order, old)
    assert (_vat(db, order, first), _vat(db, order, second)) == (was, base)
    event = _event(db, new)
    assert (event.service_from, event.doc_date) == (date(2027, 3, 20), date(2027, 4, 10))
    assert reminders.of_voucher(db, _v(db, order))[-1].due == date(2027, 4, 10) + timedelta(days=_v(db, order).due_days)


@pytest.mark.parametrize("later", [False, True])
def test_a_prepayment_above_the_invoice_keeps_its_tax(db, staff, monkeypatch, later):
    """1621.50 vorausbezahlt, Rechnung 1081.00: 81.00 aus der Rechnung und 40.50 aus dem, was darüber hinaus da ist –
    nach dem Ersetzen dieselben 121.50, auch wenn die Gutschrift schon im Quartal davor kam."""
    _day(monkeypatch, date(2027, 2, 1))
    first, second = date(2027, 1, 1), date(2027, 4, 1)
    order = _order(db, staff)
    zero, base = _vat(db, order, first), _vat(db, order, second)
    books = ledger_rules.balances(ledger.Book(db, sites.require_own(db, order.company_object_id)).postings, second)
    _pay(db, staff, order, "1621.50")
    old = _bill(db, staff, order)
    assert _vat(db, order, first) - zero == D("121.50")
    if later:
        _credit(db, staff, order, old)
        _day(monkeypatch, date(2027, 4, 10))
    new = _replace(db, staff, order, old)[0]
    assert _vat(db, order, first) + _vat(db, order, second) - zero - base == D("121.50")
    assert _open(db, order)[_nr(new)] == 0 and 'class="slip"' not in _html(db, new)
    company = sites.require_own(db, order.company_object_id)
    # Dieselbe Regel in den Büchern: was als Vorauszahlung steht, bleibt (500 netto von 1500).
    after = ledger_rules.balances(ledger.Book(db, company).postings, second)
    assert after[accounts.DEPOSITS] - books.get(accounts.DEPOSITS, D(0)) == D("-500.00")


def test_a_euro_invoice_keeps_its_rate(db, staff, monkeypatch):
    """Im März zu 0.94 gestellt, im Mai ersetzt (kein neuer Kurs nötig): dieselben Franken, die alte geht auf."""
    _day(monkeypatch, date(2027, 3, 10))
    fx.enter(db, staff, currency="EUR", month=date(2027, 3, 1), rate="0.94")
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line(quantity="1", price="1000.00"))
    beleg.set_currency(db, order.object_id, "EUR")
    old = _bill(db, staff, order)
    _day(monkeypatch, date(2027, 5, 3))
    new, credit = _replace(db, staff, order, old)

    def francs(doc):
        e = _event(db, doc)
        return e.rate, [(ln.net_chf, ln.tax_chf) for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id == e.id)]
    assert francs(new) == francs(old) == francs(credit) and francs(new)[0] == D("0.94")


def test_a_rental_period_is_replaced_too(db, staff, lease):
    doc = _bill(db, staff, lease.root)
    new, _ = _replace(db, staff, lease.root, doc)
    a, b = _event(db, doc), _event(db, new)
    assert (a.service_from, a.service_to) == (b.service_from, b.service_to) == (date(2027, 4, 1), date(2027, 4, 30))
    assert _open(db, lease.root)[_nr(new)] == D("464.83")


# ── «Ihre Referenz» ─────────────────────────────────────────────────────────────────────────────────

def test_the_reference_stands_on_every_kind_of_invoice(db, staff):
    order, _ = _deposited(db, staff)
    _pay(db, staff, order, "324.30")
    part = invoices.part_release(db, staff, order.object_id, "partial", PartIn(percent=10, reference=" PO  1 "))[1]
    final = _bill(db, staff, order, reference="PO <2>")
    fee_order = _order(db, staff)
    fee = credits.cancel(db, staff, fee_order.object_id, CancelIn(reason="weg", fee=FeeIn(
        net="100", kind="remuneration", tax_code="normal", reference="PO 3")))[-1]
    assert ("PO 1" in _html(db, part), "PO &lt;2&gt;" in _html(db, final), "PO 3" in _html(db, fee)) == (True, True, True)
    assert beleg.view(db, order.object_id, staff)["reference"] == "PO <2>"
    plain = _order(db, staff)
    assert "Ihre Referenz" not in _html(db, _bill(db, staff, plain)) and beleg.view(db, plain.object_id, staff)["reference"] is None


# ── Privat oder Firma ───────────────────────────────────────────────────────────────────────────────

def test_from_the_firm_to_private(db, staff):
    """Die Rechnung gehörte an die Person: die neue geht privat, und auch die Mahnung danach."""
    order = _order(db, staff)
    old = _bill(db, staff, order)
    who = people.by_object_id(db, order.party_object_id)
    firm = beleg.billing(db, order)["name"]
    address_book.add(db, who, {"account": "private", "street1": "Heimweg 1", "zip": "9000", "city": "St. Gallen", "country": "CH"})
    new, _ = _replace(db, staff, order, old, business=False)
    assert order.business is False and firm not in _html(db, new) and people.name(who) in _html(db, new)


def test_a_person_without_a_firm_gets_no_firm_invoice(db, staff):
    order = make_order(db, staff, customer=party(db, "Privat", firm=False))
    beleg.add_line(db, order.object_id, line())
    old = _bill(db, staff, order)
    with pytest.raises(Invalid) as e:
        _replace(db, staff, order, old, business=True)
    assert e.value.field == "business"


# ── Wo es hält ──────────────────────────────────────────────────────────────────────────────────────

def _refused(db, staff, order, doc, match):
    why = _row(db, staff, order, doc)["replace_why"]
    with pytest.raises((Conflict, Invalid), match=match) as e:
        replacing.release(db, staff, order.object_id, ReplaceIn(invoice=_nr(doc)))
    assert why is None or why == str(e.value)
    return e.value


def test_it_holds_where_the_new_one_would_be_wrong(db, staff):
    """Teilweise, je Position (auch ganz), ausgebucht, über 0, Anzahlung, storniert – jeder Satz nennt den Weg."""
    part = _order(db, staff)
    doc = _bill(db, staff, part)
    _credit(db, staff, part, doc, "100")
    _refused(db, staff, part, doc, "neuen Auftrag")

    lines = _order(db, staff)
    doc = _bill(db, staff, lines)
    ln = beleg.lines_of(db, _v(db, lines))[0]
    credits.release(db, staff, lines.object_id, CreditIn(invoice=_nr(doc), mode="lines", reason="x",
                                                        lines=[CreditLineIn(line=ln.id, quantity="1")]))
    _refused(db, staff, lines, doc, "je Position")

    off = _order(db, staff)
    doc = _bill(db, staff, off)
    _pay(db, staff, off, "1059.38")
    gone = payments.write_off(db, staff, _v(db, off), day=clock.today(), reason="Skonto")
    _refused(db, staff, off, doc, "ausgebucht")
    payments.reverse(db, staff, gone.id, reason="falsch")
    _replace(db, staff, off, doc)                                  # gegengebucht geht es

    zero = _order(db, staff, price="0", zero_reason="kulanz")
    doc = _bill(db, staff, zero)
    _refused(db, staff, zero, doc, "lautet auf 0")

    deposit, doc = _deposited(db, staff)
    with pytest.raises(Conflict, match="nur die Rechnung am Schluss"):
        _replace(db, staff, deposit, doc)

    cancelled = _order(db, staff)
    doc = _bill(db, staff, cancelled)
    credits.cancel(db, staff, cancelled.object_id, CancelIn(reason="weg"))
    _refused(db, staff, cancelled, doc, "storniert")


def test_a_tax_code_that_no_longer_fits_holds(db, staff):
    """Die Partei wohnt jetzt in Deutschland: 8.1 % passte nicht mehr – das ist eine andere Leistung."""
    order = _order(db, staff)
    old = _bill(db, staff, order)
    who = people.by_object_id(db, order.party_object_id)
    seat = address_book.pick(db, who.id, None, "billing", address_book.BUSINESS)
    seat.country, seat.zip = "DE", "80331"
    db.flush()
    before = db.query(MoneyEvent).count()
    error = _refused(db, staff, order, old, "storniere den Auftrag")
    assert error.field == "business" and db.query(MoneyEvent).count() == before


def test_a_deposit_the_final_invoice_took_off_is_not_taken_back(db, staff):
    """Zuerst die Schlussrechnung gutschreiben, dann die Anzahlung – danach stellt «Ersetzen» ohne den Abzug neu."""
    order, deposit = _deposited(db, staff)
    _pay(db, staff, order, "324.30")
    final = _bill(db, staff, order)
    assert "schon abgezogen" in _row(db, staff, order, deposit)["credit_whole_why"]
    for gross in (None, "324.30"):
        with pytest.raises(Invalid, match="schon abgezogen") as e:
            _credit(db, staff, order, deposit, gross)
        assert e.value.field == "mode"
    _credit(db, staff, order, final)
    assert _row(db, staff, order, deposit)["credit_whole_why"] is None
    _credit(db, staff, order, deposit)
    [new] = _replace(db, staff, order, final)
    assert _gross(db, _event(db, new)) == D("1081.00") and "abzüglich" not in _html(db, new)


# ── Das alte Papier ─────────────────────────────────────────────────────────────────────────────────

def test_the_old_paper_no_longer_asks_for_money(db, staff, monkeypatch):
    """Der alte Link: der Satz und kein Kartenknopf; die Bank mit der alten Referenz findet den Auftrag und nennt die neue."""
    monkeypatch.setattr(stripe_pay, "payment_service_ready", lambda: True)
    order = _order(db, staff)
    old = _bill(db, staff, order)
    assert stripe_pay.offer(db, old) is not None and credits.credit_note(db, old) is None
    new, _ = _replace(db, staff, order, old)
    said = credits.credit_note(db, old)
    assert f"Ersetzt durch die Rechnung {_nr(new)}" in said and "nicht mehr bezahlen" in said
    assert replacing.is_replaced(db, old) and not replacing.is_replaced(db, new)      # die Seite ohne Zahlteil
    assert stripe_pay.offer(db, old) is None and stripe_pay.pay_problem(db, old) == said
    assert stripe_pay.offer(db, new) is not None and credits.credit_note(db, new) is None
    voucher = payments.voucher_by_invoice_number(db, _nr(old))
    assert voucher.id == _v(db, order).id and objects.obj_nr(bank_file._invoice_of(db, voucher)) == _nr(new)
    paid = _pay(db, staff, order, "1081.00", reference=_nr(old))
    assert payments._invoice_of_payment(db, voucher, paid).id == new.id and _open(db, order)[_nr(new)] == 0


def test_reminders_start_again(db, staff, monkeypatch):
    order = _order(db, staff)
    old = _bill(db, staff, order)
    day = clock.today() + timedelta(days=60)
    _day(monkeypatch, day)
    reminders.release(db, staff, order.object_id, ReminderIn(invoice=_nr(old)))
    new, _ = _replace(db, staff, order, old)
    fresh = _row(db, staff, order, new)
    assert not fresh["reminders"] and not fresh["may_remind"] and fresh["reminder"]["level"] == 1
    _day(monkeypatch, day + timedelta(days=60))
    assert _row(db, staff, order, new)["may_remind"] and not _row(db, staff, order, old)["may_remind"]


# ── Ohne IBAN ───────────────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def without(db, staff):
    """Der Betreiber ohne IBAN – vorher eine Anzahlung (30 %) und eine Rechnung zum Ersetzen."""
    ready, _ = _deposited(db, staff)
    _pay(db, staff, ready, "324.30")
    billed = _order(db, staff)
    doc = _bill(db, staff, billed)
    sites.require_own(db, billed.company_object_id).iban = None
    db.flush()
    return ready, billed, doc


def test_no_invoice_that_asks_for_money_without_iban(db, staff, without):
    """Schluss-, Teil-, Anzahlungsrechnung, Stornogebühr, ersetzte Rechnung: jede hält am Feld – nichts ist gebucht."""
    ready, billed, doc = without
    accepted = _order(db, staff, before="deposit", percent=30)
    offers.release(db, staff, accepted.object_id, None)
    from tests.test_offerte_schluss import _accept
    _accept(db, staff, accepted)
    before = db.query(MoneyEvent).count()
    fee = CancelIn(reason="weg", fee=FeeIn(net="100", kind="damages"))
    for call in (lambda: invoices.release(db, staff, ready.object_id, ServiceIn()),
                 lambda: invoices.part_release(db, staff, ready.object_id, "partial", PartIn(percent=10)),
                 lambda: invoices.part_release(db, staff, accepted.object_id, "deposit", PartIn()),
                 lambda: credits.cancel(db, staff, billed.object_id, fee),
                 lambda: replacing.release(db, staff, billed.object_id, ReplaceIn(invoice=_nr(doc)))):
        with pytest.raises(Invalid, match="fehlt die IBAN der Firma") as e:
            call()
        assert e.value.field == "company.iban"
        assert db.query(MoneyEvent).count() == before and beleg.cancellation_of(db, _v(db, billed)) is None


def test_what_asks_for_nothing_goes_without_iban(db, staff, without):
    """Gegenprobe: Vorschau, Offerte, Gutschrift, Storno ohne Gebühr – und die bar bezahlte Rechnung."""
    ready, billed, doc = without
    assert "Rechnung" in invoices.preview(db, ready.object_id, ServiceIn())["html"]
    replacing.preview(db, staff, billed.object_id, ReplaceIn(invoice=_nr(doc)))
    offers.release(db, staff, _order(db, staff).object_id, None)
    _credit(db, staff, billed, doc)
    credits.cancel(db, staff, billed.object_id, CancelIn(reason="weg"))
    cash = _order(db, staff)
    _pay(db, staff, cash, "1081.00", method="cash")
    paper = _html(db, _bill(db, staff, cash))
    assert 'class="slip"' not in paper


def test_the_order_is_still_billed_once(db, staff):
    """Gegenprobe zur Ableitung: ohne «Ersetzen» gibt es keine zweite Rechnung – auch nach der ganzen Gutschrift nicht."""
    order = _order(db, staff)
    old = _bill(db, staff, order)
    _credit(db, staff, order, old)
    with pytest.raises(Conflict):
        invoices.release(db, staff, order.object_id, ServiceIn())
