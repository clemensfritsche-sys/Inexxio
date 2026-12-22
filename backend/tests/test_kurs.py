"""►►► **Währung und Kurs (E5b-1)** – Bau-Soll ``docs/konzept/neubau/e5b-e6-ausland-ausgaben.md`` §2 (W1–W10),
Invarianten I29 · I33. ◄◄◄

Je Regel ein Test und eine Gegenprobe: ein Wächter, der nie anschlägt, ist von einem kaputten nicht zu
unterscheiden. Die Zahlen sind die des MWST-Solls («Währung und Kurs (E5b)»)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_HALF_EVEN, Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.core import clock
from app.domain import money
from app.domain.errors import Conflict, Forbidden, Invalid
from app.models import FxRate, MoneyEvent, MoneyLine, Order
from app.schemas.money import CreditIn, ServiceIn
from app.services import bank_file, credits, documents, fx, invoices, offers, payments, sites, tasks
from app.services import money as beleg
from tests import invariants
from app.core.actor import act
from tests.factories import house, new_person, party
from tests.runner import session
from tests.test_bankdatei import _camt054, _entry, _qrr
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
    who = new_person(db, "admin", first_name="Clemens", last_name="Fritsche")
    act(db, "person", who.object_id, "test")
    return who
MARCH, APRIL, MAY = date(2027, 3, 10), date(2027, 4, 5), date(2027, 5, 3)


def _today(monkeypatch, day: date) -> None:
    monkeypatch.setattr(clock, "today", lambda: day)


def _rate(db, staff, currency: str, month: date, rate: str):
    return fx.enter(db, staff, currency=currency, month=month, rate=rate)


def _eur_order(db, staff, *lines):
    """Ein CH-Kunde, der in EUR bestellt (der Beleg auf EUR gestellt), Dienstleistung zu 8.1 %."""
    order = make_order(db, staff)
    for ln in lines or (line(quantity="1", price="1000.00"),):
        beleg.add_line(db, order.object_id, ln)
    beleg.set_currency(db, order.object_id, "EUR")
    return order


def _lines(db, event) -> list[MoneyLine]:
    return db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id).order_by(MoneyLine.id).all()


def _ok(db, *keys):
    found = {f.check.key: f for f in invariants.run(db, only=set(keys))}
    for k in keys:
        assert found[k].ok, (k, found[k].violations)


# ---------------------------------------------------------------------------
# Rein: umrechnen, verteilen, die Zeile des Papiers
# ---------------------------------------------------------------------------

def test_to_chf_is_commercial_and_the_bank_amount_is_exact():
    """W5: kaufmännisch auf den Rappen (``kurs_rundung``: 12.35 × 0.93456 = 11.541816 → 11.54; der Gleichstand
    9.345 → 9.35); ein Betrag der Bank geht genau auf. Gegenprobe: ROUND_HALF_EVEN gäbe 9.34."""
    assert money.to_chf(D("12.35"), D("0.93456")) == D("11.54")
    assert money.to_chf(D("10.00"), D("0.9345")) == D("9.35")
    assert (D("10.00") * D("0.9345")).quantize(D("0.01"), rounding=ROUND_HALF_EVEN) == D("9.34")
    assert money.to_chf(D("899.85"), D("0.94")) == D("845.86")                   # kurs_export_eur
    rows = [{"net": "832.42", "tax": "67.43", "rate": "8.10"}]
    rate = money.bank_rate(D("838.12"), D("899.85"))
    assert rate == D("0.931400")
    assert sum(a + b for a, b in money.spread_chf(rows, D("838.12"), rate)) == D("838.12")
    assert money.rate_line("EUR", D("0.94"), money.ESTV, date(2027, 3, 1)) == \
        "Kurs 0.94000 CHF/EUR | ESTV-Monatsmittel 03.2027"
    assert money.rate_line("EUR", rate, money.BANK, date(2027, 3, 12)) == \
        "Kurs der Gutschrift 0.931400 CHF/EUR (Bank, 12.03.2027)"


def test_sale_currency_follows_the_billing_country_only_chf_and_eur():
    """W1/W2 rein: DE → EUR, US → CHF (nur CHF · EUR); USD abgewiesen am Feld."""
    assert money.sale_currency("DE") == "EUR" and money.sale_currency("AT") == "EUR"
    assert money.sale_currency("CH") == "CHF" and money.sale_currency("US") == "CHF"
    assert money.sale_currency(None) == "CHF"
    with pytest.raises(Invalid) as e:
        money.assert_currency("USD")
    assert e.value.field == "currency"


# ---------------------------------------------------------------------------
# Der Kurs eintragen
# ---------------------------------------------------------------------------

def test_rate_entry_rules_and_the_latest_wins(db, staff, monkeypatch):
    """W3: > 0, ≤ 6 Stellen, Monat höchstens der nächste; eine Berichtigung ist eine neue Zeile, die jüngste
    gilt; nur der Admin. Gegenprobe: die ältere Zeile ist noch da (append-only)."""
    _today(monkeypatch, date(2027, 2, 26))
    with pytest.raises(Invalid) as e:
        _rate(db, staff, "EUR", date(2027, 4, 1), "0.94")
    assert e.value.field == "month"
    with pytest.raises(Invalid) as e:
        _rate(db, staff, "EUR", date(2027, 3, 1), "0.9400001")
    assert e.value.field == "rate"
    for bad in ("0", "-1", "abc"):
        with pytest.raises(Invalid):
            _rate(db, staff, "EUR", date(2027, 3, 1), bad)
    with pytest.raises(Invalid) as e:
        _rate(db, staff, "CHF", date(2027, 3, 1), "1")
    assert e.value.field == "currency"
    _rate(db, staff, "EUR", date(2027, 3, 1), "0.49")
    _rate(db, staff, "EUR", date(2027, 3, 1), "0.94")
    assert fx.rate_of(db, "EUR", MARCH).rate == D("0.94")
    assert db.query(FxRate).filter(FxRate.currency == "EUR").count() == 2
    with pytest.raises(Forbidden):
        _rate(db, new_person(db, "employee"), "EUR", date(2027, 3, 1), "0.95")


# ---------------------------------------------------------------------------
# Die Währung des Belegs
# ---------------------------------------------------------------------------

def test_a_new_voucher_takes_the_currency_of_the_billing_country(db, staff):
    """W1: Rechnungsanschrift DE → EUR, CH → CHF, US → CHF – die Währung der Gesellschaft entscheidet nicht."""
    for country, want in (("DE", "EUR"), ("CH", "CHF")):
        order = make_order(db, staff, customer=party(db, f"Kunde {country}", country=country))
        beleg.add_line(db, order.object_id, line())
        assert beleg.voucher_of(db, order).currency == want
        assert beleg.view(db, order.object_id)["currency"] == want


def test_currency_fixed_after_first_paper(db, staff, monkeypatch):
    """W2 (Wächter): änderbar bis zum ersten Papier – nach der Offerte 409 ``issued``. Gegenprobe: ohne die
    Prüfung (``currency_change_problem`` → None) ginge der Wechsel durch."""
    order = make_order(db, staff, content={"billing": "offer"})
    beleg.add_line(db, order.object_id, line())
    beleg.set_currency(db, order.object_id, "EUR")
    beleg.set_currency(db, order.object_id, "CHF")
    assert beleg.view(db, order.object_id)["currency_why"] is None
    offers.release(db, staff, order.object_id, clock.today() + timedelta(days=30))
    with pytest.raises(Conflict) as e:
        beleg.set_currency(db, order.object_id, "EUR")
    assert e.value.code == "issued" and "Papier in CHF" in str(e.value)
    assert beleg.view(db, order.object_id)["currency_why"]
    monkeypatch.setattr(beleg, "currency_change_problem", lambda db, voucher: None)
    beleg.set_currency(db, order.object_id, "EUR")            # Gegenprobe: ohne Prüfung geht es – rot
    assert beleg.voucher_of(db, order).currency == "EUR"


# ---------------------------------------------------------------------------
# Rechnung in Fremdwährung
# ---------------------------------------------------------------------------

def test_no_foreign_paper_without_rate(db, staff, monkeypatch):
    """W3a (Wächter, ``kurs_fehlt``): ohne Kurs des Monats hält die Rechnung mit Satz (409 ``rate``), der Knopf
    sagt ihn, die Aufgabe ``money-rate:EUR:2027-05`` steht beim Admin. Gegenprobe: ohne ``fx.freeze`` scheitert
    das Ereignis an der Datenbank (``ck_money_events_rate``) – rot, nicht still."""
    _today(monkeypatch, MAY)
    order = _eur_order(db, staff)
    why = "Kurs EUR Mai 2027 fehlt – der Admin trägt ihn ein (ESTV-Monatsmittel)."
    assert beleg.view(db, order.object_id)["why"] == why
    with pytest.raises(Conflict) as e:
        invoices.release(db, staff, order.object_id, ServiceIn())
    assert e.value.code == "rate" and str(e.value) == why
    keys = {t.key for t in tasks.collect(db)}
    assert "money-rate:EUR:2027-05" in keys
    monkeypatch.setattr(fx, "freeze", lambda db, currency, day: None)
    monkeypatch.setattr(fx, "rate_problem", lambda db, currency, day: None)
    monkeypatch.setattr(fx, "assert_rate", lambda db, currency, day: None)
    with pytest.raises(IntegrityError, match="ck_money_events_rate"):
        with db.begin_nested():
            invoices.release(db, staff, order.object_id, ServiceIn())


def test_eur_invoice_freezes_rate_and_francs(db, staff, monkeypatch):
    """W4/W5 (``kurs_eur_mit_mwst``): CH-Kunde in EUR, 1000.00 / 81.00 EUR zum Kurs 0.94000 → CHF 940.00 / 76.14;
    das Papier sagt Kurs und «MWST 8.1 % in CHF 76.14». I29 und I33 grün."""
    _today(monkeypatch, MARCH)
    _rate(db, staff, "EUR", date(2027, 3, 1), "0.94")
    order = _eur_order(db, staff)
    event, doc = invoices.release(db, staff, order.object_id, ServiceIn())
    assert (event.currency, event.rate, event.rate_source, event.rate_date) == \
        ("EUR", D("0.940000"), "ESTV-Monatsmittel", date(2027, 3, 1))
    [ln] = _lines(db, event)
    assert (ln.net, ln.tax, ln.net_chf, ln.tax_chf) == (D("1000.00"), D("81.00"), D("940.00"), D("76.14"))
    html = documents.raw_of(db, doc).decode()
    assert "Kurs 0.94000 CHF/EUR | ESTV-Monatsmittel 03.2027" in html
    assert "MWST 8.1 % in CHF 76.14" in html
    _ok(db, "I29", "I33")


def test_chf_stays_as_it_was(db, staff):
    """Alles in CHF rechnet unverändert: kein Kurs, Franken = Beträge, keine Kurszeile."""
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line(quantity="3", price="320.00"))
    event, _ = invoices.release(db, staff, order.object_id, ServiceIn())
    assert event.rate is None and event.rate_source is None and event.rate_date is None
    [ln] = _lines(db, event)
    assert (ln.net_chf, ln.tax_chf) == (ln.net, ln.tax)
    _ok(db, "I29", "I33")


def test_credit_takes_the_rate_of_its_invoice(db, staff, monkeypatch):
    """W4/D5 (Wächter, ``kurs_gutschrift_rechnung``): Rechnung im März (0.94), Gutschrift im April (Kurs April
    0.93) über 500.00 / 40.50 EUR → CHF 470.00 / 38.07 – der Kurs der Rechnung. Gegenprobe: mit dem Monatskurs
    ihres eigenen Tages wird I29 rot."""
    _today(monkeypatch, MARCH)
    _rate(db, staff, "EUR", date(2027, 3, 1), "0.94")
    order = _eur_order(db, staff, line(quantity="1", price="500.00"))
    invoice, doc = invoices.release(db, staff, order.object_id, ServiceIn())
    _today(monkeypatch, APRIL)
    _rate(db, staff, "EUR", date(2027, 4, 1), "0.93")
    nr = beleg.objects.obj_nr(doc.object_id)
    event, _ = credits.release(db, staff, order.object_id, CreditIn(invoice=nr, reason="Kulanz"))
    assert (event.rate, event.rate_date) == (invoice.rate, invoice.rate_date)
    [ln] = _lines(db, event)
    assert (ln.net, ln.tax, ln.net_chf, ln.tax_chf) == (D("500.00"), D("40.50"), D("470.00"), D("38.07"))
    _ok(db, "I29", "I33")
    # Gegenprobe: die Gutschrift nähme den Monatskurs ihres Tages – I29 schlägt an.
    order2 = _eur_order(db, staff, line(quantity="1", price="500.00"))
    _today(monkeypatch, MARCH)
    _, doc2 = invoices.release(db, staff, order2.object_id, ServiceIn())
    _today(monkeypatch, APRIL)
    monkeypatch.setattr(fx, "of_event", lambda e: fx.freeze(db, "EUR", APRIL))
    credits.release(db, staff, order2.object_id,
                    CreditIn(invoice=beleg.objects.obj_nr(doc2.object_id), reason="Kulanz"))
    [i29] = invariants.run(db, only={"I29"})
    assert not i29.ok


def test_partial_credits_cancel_the_invoice_exactly_in_chf(db, staff, monkeypatch):
    """D5 (Wächter, Prüfung E5b-1): zwei Teilgutschriften und der Rest (Storno) heben die Rechnung in CHF genau
    auf – 1000.00 EUR × 0.9345 = CHF 934.50; 333.33 + 333.33 + 333.34 je für sich gerundet gäben 934.51. Die
    Gutschrift, die den Rest eines Codes nimmt, bekommt den Rest in Franken; das Papier sagt dieselben. Gegenprobe:
    je Zeile gerundet (``credits.francs`` = ``fx.chf_lines``) → Σ ≠ 0, I33 rot."""
    from app.schemas.money import CancelIn, CreditRateIn
    _today(monkeypatch, MARCH)
    _rate(db, staff, "EUR", date(2027, 3, 1), "0.9345")

    def storno(order):
        inv, doc = invoices.release(db, staff, order.object_id, ServiceIn())
        nr = beleg.objects.obj_nr(doc.object_id)
        code = _lines(db, inv)[0].tax_code
        for _ in range(2):
            credits.release(db, staff, order.object_id, CreditIn(invoice=nr, reason="Kulanz", mode="rates",
                                                                 rates=[CreditRateIn(code=code, gross="360.33")]))
        last = credits.cancel(db, staff, order.object_id, CancelIn(reason="weg"))[-1]
        events = db.query(MoneyEvent).filter(MoneyEvent.voucher_id == inv.voucher_id).all()
        return sum((ln.net_chf + ln.tax_chf) * (1 if e.kind == "invoice" else -1)
                   for e in events for ln in _lines(db, e)), documents.raw_of(db, last).decode()

    left, html = storno(_eur_order(db, staff, line(quantity="1", price="1000.00")))
    assert left == 0
    assert "MWST 8.1 % in CHF 25.23" in html
    _ok(db, "I29", "I33")
    monkeypatch.setattr(credits, "francs", lambda db, c: fx.chf_lines(fx.of_event(c.invoice.event), c.rows))
    left, _ = storno(_eur_order(db, staff, line(quantity="1", price="1000.00")))
    assert left == D("-0.01")
    [i33] = invariants.run(db, only={"I33"})
    assert not i33.ok and "ganz gutgeschrieben" in " ".join(i33.violations)


def test_deposit_and_final_each_at_their_own_rate(db, staff, monkeypatch):
    """``kurs_anzahlung_schluss`` (TH7): Anzahlung 30 % im Januar (0.95) = CHF 2'850.00 / 230.85, Schluss im März
    (0.94) = CHF 6'580.00 / 532.98; Σ Steuer CHF 763.83 – jede Rechnung zu ihrem Kurs."""
    from app.schemas.money import PartIn
    _today(monkeypatch, date(2027, 1, 12))
    _rate(db, staff, "EUR", date(2027, 1, 1), "0.95")
    order = make_order(db, staff, content={"billing": "deposit"})
    beleg.add_line(db, order.object_id, line(quantity="1", price="10000.00"))
    beleg.set_currency(db, order.object_id, "EUR")
    offers.release(db, staff, order.object_id, clock.today() + timedelta(days=30), deposit_percent=30)
    offers.accept_by_hand(db, staff, order.object_id, _accept())
    dep, _ = invoices.part_release(db, staff, order.object_id, money.DEPOSIT, PartIn(percent=30))
    [d] = _lines(db, dep)
    assert (d.net, d.tax, d.net_chf, d.tax_chf) == (D("3000.00"), D("243.00"), D("2850.00"), D("230.85"))
    payments.record(db, staff, beleg.voucher_of(db, order), day=clock.today(), amount=D("3243.00"),
                    method="bank", chf=D("3080.85"))  # T2: die Schlussrechnung wartet auf die bezahlte Anzahlung
    _today(monkeypatch, MARCH)
    _rate(db, staff, "EUR", date(2027, 3, 1), "0.94")
    fin, _ = invoices.release(db, staff, order.object_id, ServiceIn())
    [f] = _lines(db, fin)
    assert (f.net, f.tax, f.net_chf, f.tax_chf) == (D("7000.00"), D("567.00"), D("6580.00"), D("532.98"))
    assert d.tax_chf + f.tax_chf == D("763.83")
    _ok(db, "I29", "I33")


def _accept():
    from app.schemas.money import AcceptIn
    return AcceptIn(name="Anna Keller", via="mail")


# ---------------------------------------------------------------------------
# Zahlung in Fremdwährung
# ---------------------------------------------------------------------------

def test_bank_payment_takes_the_bank_francs(db, staff, monkeypatch):
    """W6 (``kurs_zahlung_bank``): Rechnung 899.85 EUR, Zahlung 899.85 EUR mit CHF 838.12 → beglichen, Kurs
    0.931400 «Bank», Σ CHF der Zeilen 838.12; ohne CHF abgewiesen am Feld ``chf``; in CHF ist ``chf`` falsch."""
    _today(monkeypatch, MARCH)
    _rate(db, staff, "EUR", date(2027, 3, 1), "0.94")
    order = _eur_order(db, staff, line(quantity="1", price="832.42"))
    invoices.release(db, staff, order.object_id, ServiceIn())
    voucher = beleg.voucher_of(db, order)
    with pytest.raises(Invalid) as e:
        payments.record(db, staff, voucher, day=MARCH, amount=D("899.85"), method="bank")
    assert e.value.field == "chf"
    pay = payments.record(db, staff, voucher, day=MARCH, amount=D("899.85"), method="bank", chf=D("838.12"))
    assert (pay.rate, pay.rate_source) == (D("0.931400"), "Bank")
    assert sum(ln.net_chf + ln.tax_chf for ln in _lines(db, pay)) == D("838.12")
    assert payments.balance_of(db, voucher).state == "settled"
    _ok(db, "I29", "I33")
    chf_order = make_order(db, staff)
    beleg.add_line(db, chf_order.object_id, line())
    invoices.release(db, staff, chf_order.object_id, ServiceIn())
    with pytest.raises(Invalid) as e:
        payments.record(db, staff, beleg.voucher_of(db, chf_order), day=MARCH, amount=D("10.00"),
                        method="bank", chf=D("10.00"))
    assert e.value.field == "chf"


def test_a_prepayment_with_tax_takes_the_official_rate(db, staff, monkeypatch):
    """►► ``kurs_vorauszahlung_steuer`` (MWSTV 45): 1'081.00 EUR vor der Rechnung, Bank CHF 1'006.41 (0.931) – die Steuer
    entsteht mit dem Geld, also zum Kurs der ESTV: CHF 940.00 / 76.14, auch auf der Quittung; der Betrag der Bank steht
    im Ereignis. Die Rückzahlungen im April (0.93) nehmen den Kurs der Quittung, die letzte den Rest in Franken. Ohne den
    Betrag der Bank weiter abgewiesen am Feld ``chf``. Gegenprobe: die Bug-Form (Kurs der Bank) → I29 rot. ◄◄"""
    from sqlalchemy import text

    from app.models import Document
    _today(monkeypatch, MARCH)
    _rate(db, staff, "EUR", date(2027, 3, 1), "0.94")
    voucher = beleg.voucher_of(db, _eur_order(db, staff))
    with pytest.raises(Invalid) as e:
        payments.record(db, staff, voucher, day=MARCH, amount=D("1081.00"), method="bank")
    assert e.value.field == "chf"
    pay = payments.record(db, staff, voucher, day=MARCH, amount=D("1081.00"), method="bank", chf=D("1006.41"))
    assert (pay.rate, pay.rate_source, pay.rate_date) == (D("0.940000"), "ESTV-Monatsmittel", date(2027, 3, 1))
    assert [(ln.net_chf, ln.tax_chf) for ln in _lines(db, pay)] == [(D("940.00"), D("76.14"))]
    paper = documents.raw_of(db, db.get(Document, pay.document_id)).decode()
    assert "MWST 8.1 % in CHF 76.14" in paper and "ESTV-Monatsmittel 03.2027" in paper
    said = "SELECT payload->>'chf' FROM log WHERE event = :e AND payload->>'journal_no' = :n ORDER BY id DESC LIMIT 1"
    assert db.execute(text(said), {"e": "money.payment", "n": str(pay.journal_no)}).scalar() == "1006.41"
    _today(monkeypatch, APRIL)
    _rate(db, staff, "EUR", date(2027, 4, 1), "0.93")
    from app.schemas.money import CancelIn
    credits.cancel(db, staff, db.get(Order, voucher.order_id).object_id, CancelIn(reason="Kunde zieht zurück"))
    a = payments.refund(db, staff, voucher, day=APRIL, amount=D("317.00"), method="bank", chf=D("295.00"))
    b = payments.refund(db, staff, voucher, day=APRIL, amount=D("764.00"), method="bank", chf=D("710.00"))
    assert {r.rate for r in (a, b)} == {D("0.940000")} and {r.rate_date for r in (a, b)} == {date(2027, 3, 1)}
    assert [(ln.net_chf, ln.tax_chf) for r in (a, b) for ln in _lines(db, r)] == [
        (D("275.66"), D("22.33")), (D("664.34"), D("53.81"))]
    assert db.execute(text(said), {"e": "money.refund", "n": str(b.journal_no)}).scalar() == "710.00"
    assert payments.balance_of(db, voucher).state == "settled"
    _ok(db, "I24", "I29", "I31", "I32", "I33")
    monkeypatch.setattr(money, "official_rate", lambda rows, prepaid: False)                      # Bug-Form
    other = beleg.voucher_of(db, _eur_order(db, staff))
    payments.record(db, staff, other, day=APRIL, amount=D("1081.00"), method="bank", chf=D("1006.41"))
    [i29] = invariants.run(db, only={"I29"})
    assert not i29.ok and "statt ESTV" in " ".join(i29.violations)


def test_an_old_receipt_at_the_bank_rate_keeps_it(db, staff, monkeypatch):
    """Eine Quittung von vorher trägt den Kurs der Bank – sie bleibt, und ihre Gutschrift nimmt genau ihn."""
    _today(monkeypatch, MARCH)
    _rate(db, staff, "EUR", date(2027, 3, 1), "0.94")
    voucher = beleg.voucher_of(db, _eur_order(db, staff))
    real = money.official_rate
    monkeypatch.setattr(money, "official_rate", lambda rows, prepaid: False)
    pay = payments.record(db, staff, voucher, day=MARCH, amount=D("1181.00"), method="bank", chf=D("1100.00"))
    monkeypatch.setattr(money, "official_rate", real)
    back = payments.refund(db, staff, voucher, day=MARCH, amount=D("100.00"), method="bank", chf=D("94.50"))
    assert (back.rate, back.rate_source) == (pay.rate, "Bank")
    assert [(ln.net_chf, ln.tax_chf) for ln in _lines(db, back)] == [
        (money.to_chf(ln.net, pay.rate), money.to_chf(ln.tax, pay.rate)) for ln in _lines(db, back)]
    _ok(db, "I33")


def test_the_bank_francs_must_fit_the_month_rate(db, staff, monkeypatch):
    """►► Befund aus der Prüfung von E5b-1: der Franken-Betrag einer Zahlung in Fremdwährung wird plausibilisiert –
    weicht der Kurs daraus mehr als 10 % vom Monatskurs ab (ein Tippfehler × 10: CHF 8'381.20 statt 838.12), wird
    abgewiesen am Feld ``chf`` mit dem Satz, der den Monatskurs und den ungefähren Betrag nennt; 10 % genau geht
    (``money.bank_rate_problem`` ↔ ``payments.assert_chf``). Ohne Monatskurs keine Prüfung. Bar mit Franken heisst
    die Quelle «Kasse», nicht «Bank». Gegenprobe: ohne die Prüfung würde der Kurs 9.314 still gebucht. ◄◄"""
    _today(monkeypatch, MARCH)
    _rate(db, staff, "EUR", date(2027, 3, 1), "0.94")
    order = _eur_order(db, staff, line(quantity="1", price="832.42"))
    invoices.release(db, staff, order.object_id, ServiceIn())
    voucher = beleg.voucher_of(db, order)
    with pytest.raises(Invalid) as e:
        payments.record(db, staff, voucher, day=MARCH, amount=D("899.85"), method="bank", chf=D("8381.20"))
    assert e.value.field == "chf"
    assert str(e.value) == ("CHF 8'381.20 für EUR 899.85 ergäbe einen Kurs von 9.313997 – der Monatskurs ist "
                            "0.94000 (etwa CHF 845.86). Mehr als 10 % daneben: den Betrag auf dem Beleg prüfen.")
    assert money.bank_rate_problem(D("100.00"), D("103.40"), D("0.94"), "EUR") is None        # genau +10 %
    assert money.bank_rate_problem(D("100.00"), D("103.41"), D("0.94"), "EUR") is not None
    assert money.bank_rate_problem(D("100.00"), D("1000.00"), None, "EUR") is None              # ohne Monatskurs
    cash = payments.record(db, staff, voucher, day=MARCH, amount=D("100.00"), method="cash", chf=D("93.00"))
    assert cash.rate_source == money.CASH_RATE == "Kasse"
    _ok(db, "I29", "I33")
    monkeypatch.setattr(money, "bank_rate_problem", lambda *a: None)                         # Bug-Form
    wrong = payments.record(db, staff, voucher, day=MARCH, amount=D("10.00"), method="bank", chf=D("93.14"))
    assert wrong.rate == D("9.314000")


def test_writeoff_and_reverse_keep_their_francs(db, staff, monkeypatch):
    """Ausbuchung zum Monatskurs, die Gegenbuchung hebt in CHF genau auf (dieselben Franken, umgekehrt)."""
    _today(monkeypatch, MARCH)
    _rate(db, staff, "EUR", date(2027, 3, 1), "0.94")
    order = _eur_order(db, staff, line(quantity="1", price="832.42"))
    invoices.release(db, staff, order.object_id, ServiceIn())
    voucher = beleg.voucher_of(db, order)
    pay = payments.record(db, staff, voucher, day=MARCH, amount=D("800.00"), method="bank", chf=D("745.00"))
    off = payments.reverse(db, staff, pay.id, reason="falsch erfasst")
    assert off.rate == pay.rate and off.rate_source == "Bank"
    assert sum(ln.net_chf + ln.tax_chf for ln in _lines(db, off)) == D("-745.00")
    payments.record(db, staff, voucher, day=MARCH, amount=D("890.00"), method="cash")
    w = payments.write_off(db, staff, voucher, day=MARCH, reason="Skonto")
    assert w.rate_source == "ESTV-Monatsmittel"
    _ok(db, "I29", "I33")


def test_rounding_guard_i33_turns_red_with_bankers_rounding(db, staff, monkeypatch):
    """I33 Gegenprobe: rundet ``to_chf`` wie die Bank (ROUND_HALF_EVEN), wird der Gleichstand 10.00 × 0.9345 =
    9.345 zu 9.34 – I33 schlägt an (kaufmännisch 9.35). Der Fall ``kurs_rundung`` (11.541816) ist kein
    Gleichstand und unterscheidet die zwei Rundungen nicht."""
    _today(monkeypatch, MARCH)
    _rate(db, staff, "EUR", date(2027, 3, 1), "0.9345")
    order = _eur_order(db, staff, line(quantity="1", price="10.00"))
    monkeypatch.setattr(money, "to_chf", lambda amount, rate: (
        D(amount) if rate is None else (D(amount) * D(rate)).quantize(D("0.01"), rounding=ROUND_HALF_EVEN)))
    invoices.release(db, staff, order.object_id, ServiceIn())
    [i33] = invariants.run(db, only={"I33"})
    assert not i33.ok and "9.34" in " ".join(i33.violations)


# ---------------------------------------------------------------------------
# Aufgabe
# ---------------------------------------------------------------------------

def test_rate_task_never_disappears_silently(db, staff, monkeypatch):
    """§2.4 (Wächter): ein offener Beleg in EUR ohne Kurs – die Aufgabe ``money-rate:EUR:<Monat>`` steht am
    Betreiber für den Admin, auch nach 60 Tagen noch; erst der Kurs nimmt sie weg. Ab dem 25. kommt der nächste
    Monat dazu. Gegenprobe: ein Altersfilter von 30 Tagen liesse sie verschwinden – sie steht aber noch da."""
    _today(monkeypatch, MARCH)
    _eur_order(db, staff)
    operator = sites.find_operator(db).object_id
    first = {t.key: t for t in tasks.collect(db)}
    assert first["money-rate:EUR:2027-03"].object_id == operator
    assert first["money-rate:EUR:2027-03"].rule == "admin"
    _today(monkeypatch, MARCH + timedelta(days=60))
    later = {t.key for t in tasks.collect(db)}
    assert "money-rate:EUR:2027-03" in later
    assert {"money-rate:EUR:2027-04", "money-rate:EUR:2027-05"} <= later
    _rate(db, staff, "EUR", date(2027, 3, 1), "0.94")
    assert "money-rate:EUR:2027-03" not in {t.key for t in tasks.collect(db)}
    _today(monkeypatch, date(2027, 5, 25))
    assert "money-rate:EUR:2027-06" in {t.key for t in tasks.collect(db)}


# ---------------------------------------------------------------------------
# Bankdatei, Karte, offene Posten
# ---------------------------------------------------------------------------

def test_bank_file_pays_an_eur_invoice_with_instructed_amount(db, staff, monkeypatch):
    """W9: die Gutschrift auf dem CHF-Konto nennt in ``InstdAmt`` die EUR – gebucht mit ihnen und den CHF aus
    ``Amt`` (Quelle «Bank»); ohne ``InstdAmt`` ohne Zuordnung mit Satz."""
    _rate(db, staff, "EUR", clock.today().replace(day=1), "0.94")
    order = _eur_order(db, staff, line(quantity="1", price="832.42"))
    invoices.release(db, staff, order.object_id, ServiceIn())
    voucher = beleg.voucher_of(db, order)
    nr = bank_file._invoice_of(db, voucher)
    company = sites.find_operator(db).object_id
    with_instd = (f"<TxDtls><Refs><AcctSvcrRef>K1</AcctSvcrRef></Refs><Amt Ccy=\"CHF\">838.12</Amt>"
                  f"<AmtDtls><InstdAmt><Amt Ccy=\"EUR\">899.85</Amt></InstdAmt></AmtDtls>"
                  f"<CdtDbtInd>CRDT</CdtDbtInd><RmtInf><Strd><CdtrRefInf><Ref>{_qrr(nr)}</Ref></CdtrRefInf>"
                  f"</Strd></RmtInf></TxDtls>")
    without = (f"<TxDtls><Refs><AcctSvcrRef>K2</AcctSvcrRef></Refs><Amt Ccy=\"CHF\">838.12</Amt>"
               f"<CdtDbtInd>CRDT</CdtDbtInd><RmtInf><Strd><CdtrRefInf><Ref>{_qrr(nr)}</Ref></CdtrRefInf>"
               f"</Strd></RmtInf></TxDtls>")
    out = bank_file.preview(db, staff, company, _camt054(_entry("838.12", [without], ref="E2")))
    assert out["rows"][0]["state"] == "unmatched" and "InstdAmt" in out["rows"][0]["reason"]
    raw = _camt054(_entry("838.12", [with_instd], ref="E1"))
    out = bank_file.preview(db, staff, company, raw)
    assert out["rows"][0]["state"] == "matched" and out["rows"][0]["instructed"] == "899.85 EUR"
    bank_file.book(db, staff, company, raw, "camt.xml")
    pay = db.query(MoneyEvent).filter(MoneyEvent.voucher_id == voucher.id,
                                      MoneyEvent.kind == "payment").one()
    assert (pay.rate, pay.rate_source) == (D("0.931400"), "Bank")
    assert payments.balance_of(db, voucher).state == "settled"
    _ok(db, "I29", "I33")


def test_bank_file_row_with_wrong_francs_stays_unmatched(db, staff, monkeypatch):
    """►► Befund der Prüfung von E5b-2: passt der Betrag in CHF einer Gutschrift nicht zum Betrag in EUR (mehr als
    10 % neben dem Monatskurs, ``payments.chf_problem``), steht diese Zeile «ohne Zuordnung» mit dem Satz – und
    die übrigen Zeilen derselben Datei buchen. Gegenprobe (der Stand vor dem Befund): Vorschau «zugeordnet»,
    «Übernehmen» scheitert als Ganzes an der einen Zeile. ◄◄"""
    _rate(db, staff, "EUR", clock.today().replace(day=1), "0.94")
    a, b = (_eur_order(db, staff, line(quantity="1", price="832.42")) for _ in range(2))
    for o in (a, b):
        invoices.release(db, staff, o.object_id, ServiceIn())
    va, vb = beleg.voucher_of(db, a), beleg.voucher_of(db, b)
    company = sites.find_operator(db).object_id

    def tx(voucher, key, chf):
        return (f"<TxDtls><Refs><AcctSvcrRef>{key}</AcctSvcrRef></Refs><Amt Ccy=\"CHF\">{chf}</Amt>"
                f"<AmtDtls><InstdAmt><Amt Ccy=\"EUR\">899.85</Amt></InstdAmt></AmtDtls><CdtDbtInd>CRDT</CdtDbtInd>"
                f"<RmtInf><Strd><CdtrRefInf><Ref>{_qrr(bank_file._invoice_of(db, voucher))}</Ref></CdtrRefInf>"
                f"</Strd></RmtInf></TxDtls>")
    raw = _camt054(_entry("9219.32", [tx(va, "K1", "8381.20"), tx(vb, "K2", "838.12")], ref="E9"))
    rows = bank_file.preview(db, staff, company, raw)["rows"]
    assert [r["state"] for r in rows] == ["unmatched", "matched"]
    assert rows[0]["reason"].startswith("CHF 8'381.20 für EUR 899.85 ergäbe einen Kurs von 9.313997")
    out = bank_file.book(db, staff, company, raw, "camt.xml")
    assert out["booked"] == 1
    assert payments.balance_of(db, va).state != "settled" and payments.balance_of(db, vb).state == "settled"
    _ok(db, "I29", "I33")
    monkeypatch.setattr(payments, "chf_problem", lambda *a, **k: None)          # Bug-Form: die Datei prüft nicht
    assert bank_file.preview(db, staff, company, raw)["rows"][0]["state"] == "matched"


def test_online_card_needs_the_rate_of_this_month(db, staff, monkeypatch):
    """W10 (``kurs_karte_online``): ohne Kurs des laufenden Monats kein «Mit Karte bezahlen» (der Satz); mit ihm
    bucht online zum Monatskurs; fehlt er beim Webhook doch (Monatswechsel), der jüngste frühere mit Meldung."""
    from app.services import stripe_pay
    monkeypatch.setattr(stripe_pay, "payment_service_ready", lambda: True)
    _today(monkeypatch, MARCH)
    _rate(db, staff, "EUR", date(2027, 3, 1), "0.94")
    order = _eur_order(db, staff, line(quantity="1", price="462.53"))
    _, doc = invoices.release(db, staff, order.object_id, ServiceIn())
    assert stripe_pay.pay_problem(db, doc) is None
    _today(monkeypatch, APRIL)
    assert stripe_pay.pay_problem(db, doc) == "Kurs EUR April 2027 fehlt – der Admin trägt ihn ein " \
                                               "(ESTV-Monatsmittel)."
    voucher = beleg.voucher_of(db, order)
    pay = payments.record(db, None, voucher, day=APRIL, amount=D("500.00"), method="online",
                          source=payments.STRIPE)
    assert (pay.rate, pay.rate_source, pay.rate_date) == (D("0.940000"), "ESTV-Monatsmittel", date(2027, 3, 1))
    _ok(db, "I29", "I33")


def test_open_items_carry_their_currency_and_sum_per_currency(db, staff, monkeypatch):
    """W8: die Währung je Posten, Summen je Währung – nie gemischt."""
    _rate(db, staff, "EUR", clock.today().replace(day=1), "0.94")
    eur = _eur_order(db, staff, line(quantity="1", price="100.00"))
    invoices.release(db, staff, eur.object_id, ServiceIn())
    chf = make_order(db, staff)
    beleg.add_line(db, chf.object_id, line(quantity="1", price="100.00"))
    invoices.release(db, staff, chf.object_id, ServiceIn())
    out = payments.open_items(db, sites.find_operator(db).object_id)
    mine = [i for i in out["items"] if i["order"] in (eur.object_id, chf.object_id)]
    assert {(i["order"], i["currency"], i["open"]) for i in mine} == {
        (eur.object_id, "EUR", "108.10"), (chf.object_id, "CHF", "108.10")}
    sums = {s["currency"]: s for s in out["sums"]}
    assert set(sums) >= {"CHF", "EUR"} and sums["EUR"]["count"] >= 1


def test_rates_view_shows_twelve_months(db, staff):
    """Der Teil «Kurse»: je Währung zwölf Monate und der nächste, der geltende Kurs und wie oft berichtigt."""
    month = clock.today().replace(day=1)
    _rate(db, staff, "EUR", month, "0.95")
    _rate(db, staff, "EUR", month, "0.94")
    view = fx.view(db)
    [eur] = [c for c in view["currencies"] if c["currency"] == "EUR"]
    assert len(eur["months"]) == 13
    [now] = [m for m in eur["months"] if m["month"] == month]
    assert now["rate"] == "0.94000" and now["corrected"] == 1
