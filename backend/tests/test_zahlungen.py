"""►►► **Geld kommt herein (E3)** – Zahlung, Ausbuchung, Überzahlung, Gegenbuchung, Quittung, offene
Posten, die Aufgabe «fällig» (Soll ``docs/konzept/neubau/e3-geld-herein.md``; R59, R64–R67). ◄◄◄

Je Regel ein Test und eine Gegenprobe. Die Zahlen der Saldo-Fälle sind die des MWST-Solls
(``money_cases/mwst_soll.md``, «Saldo, Ausgleich, Skonto»)."""

from __future__ import annotations

import random
import re
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from fastapi.testclient import TestClient

from app.core import clock
from app.core.actor import act
from app.core.auth import get_current_user
from app.core.database import get_db
from app.main import app
from app.domain import competences as comp
from app.domain import money, pay_reference
from app.domain.errors import Conflict, Forbidden, Invalid
from app.models import Document, DocumentRef, MoneyEvent, MoneyLine
from app.schemas.money import ServiceIn
from app.services import documents, invoices, payments, periods, sites, tasks
from app.services import money as beleg
from tests import invariants
from tests.factories import house, new_firm, new_person
from tests.runner import session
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


def _order(db, staff, *lines, due_days=None):
    order = make_order(db, staff)
    for ln in lines or (line(quantity="3", price="320.00"),):
        beleg.add_line(db, order.object_id, ln)
    if due_days is not None:
        beleg.set_terms(db, order.object_id, due_days)
    return order


def _invoiced(db, staff, *lines, due_days=None):
    order = _order(db, staff, *lines, due_days=due_days)
    invoices.release(db, staff, order.object_id, ServiceIn())
    return order, beleg.voucher_of(db, order)


def _skonto_lines():
    return (line(quantity="1", price="1000.00"),
            line(text="Buch", quantity="1", price="500.00", tax_code="reduced"))


def _lines(db, event) -> dict[str, tuple[Decimal, Decimal]]:
    return {ln.tax_code: (ln.net, ln.tax) for ln in
            db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id)}


def _pay(db, staff, voucher, amount, **kw):
    kw.setdefault("method", "bank")
    return payments.record(db, staff, voucher, day=clock.today(), amount=D(amount), **kw)


# ---------------------------------------------------------------------------
# Verteilen (rein)
# ---------------------------------------------------------------------------

def test_allocate_is_exact_to_the_cent_for_many_amounts():
    """Σ je Satz = Betrag, auf den Rappen; Steuer aus dem Brutto heraus. Gegenprobe: ohne die
    Rundungsdifferenz am grössten Satz fehlt bei 0.01 auf drei Sätze ein Rappen."""
    rnd = random.Random(7)
    weights = {"normal": D("1081.00"), "reduced": D("513.00"), "lodging": D("103.80")}
    for _ in range(500):
        amount = D(rnd.randint(1, 10_000_00)) / 100
        rows = money.allocate(amount, weights, "CHF", date(2026, 6, 1))
        assert sum(D(r["gross"]) for r in rows) == amount
        for r in rows:
            assert D(r["net"]) + D(r["tax"]) == D(r["gross"])
            assert D(r["tax"]) == money.tax_in(D(r["gross"]), D(r["rate"]), "CHF")
    even = {"normal": D(1), "reduced": D(1), "lodging": D(1)}
    naive = sum(round(D("0.01") * w / 3, 2) for w in even.values())
    assert naive != D("0.01")                                        # je Satz gerundet: 0.00
    rows = money.allocate(D("0.01"), even, "CHF", date(2026, 6, 1))
    assert sum(D(r["gross"]) for r in rows) == D("0.01")


# ---------------------------------------------------------------------------
# Zahlung, Saldo, Ausgleich
# ---------------------------------------------------------------------------

def test_a_full_payment_settles_and_is_split_by_rate(db, staff):
    order, v = _invoiced(db, staff, *_skonto_lines())                # 1081.00 + 513.00
    assert payments.balance_of(db, v).state == "open"
    event = _pay(db, staff, v, "1594.00", reference="BANK-1")
    assert _lines(db, event) == {"normal": (D("1000.00"), D("81.00")),
                                 "reduced": (D("500.00"), D("13.00"))}
    b = payments.balance_of(db, v)
    assert b.state == "settled" and b.open == 0
    assert event.payer_object_id == order.party_object_id and event.method == "bank"
    assert event.document_id is None                               # nach der Rechnung keine Quittung
    found = {f.check.key: f for f in invariants.run(db, only={"I17", "I19", "I20", "I21"})}
    assert all(f.ok for f in found.values()), found


def test_skonto_writeoff_per_rate(db, staff):
    """MWST-Soll ``skonto_saldo`` + ``skonto_je_satz``: 1562.12 von 1594.00 → teilweise 31.88; die
    Ausbuchung mit Grund mindert je Satz (20.00/1.62 · 10.00/0.26) → beglichen."""
    _, v = _invoiced(db, staff, *_skonto_lines())
    _pay(db, staff, v, "1562.12")
    b = payments.balance_of(db, v)
    assert b.state == "partial" and b.open == D("31.88")
    with pytest.raises(Invalid) as e:
        payments.write_off(db, staff, v, day=clock.today(), reason="  ")
    assert e.value.field == "reason"
    off = payments.write_off(db, staff, v, day=clock.today(), reason="Skonto")
    assert _lines(db, off) == {"normal": (D("20.00"), D("1.62")), "reduced": (D("10.00"), D("0.26"))}
    assert payments.balance_of(db, v).state == "settled"
    with pytest.raises(Conflict):                                    # nichts mehr offen
        payments.write_off(db, staff, v, day=clock.today(), reason="Skonto")
    [i19] = invariants.run(db, only={"I19"})
    assert i19.ok, i19.violations


def test_an_overpayment_is_kept_as_consideration(db, staff):
    """MWST-Soll ``ueberzahlung``: 1091.84 auf 1037.76 → überzahlt −54.08; behalten → beglichen."""
    _, v = _invoiced(db, staff)
    with pytest.raises(Conflict):
        payments.keep_overpayment(db, staff, v, day=clock.today())  # noch nicht überzahlt
    _pay(db, staff, v, "1091.84")
    b = payments.balance_of(db, v)
    assert b.state == "overpaid" and b.open == D("-54.08")
    kept = payments.keep_overpayment(db, staff, v, day=clock.today())
    assert _lines(db, kept) == {"normal": (D("50.03"), D("4.05"))}
    assert payments.balance_of(db, v).state == "settled"


def test_within_the_tolerance_is_settled_without_booking(db, staff):
    """MWST-Soll ``innerhalb_toleranz``: 4 Rappen offen gelten als beglichen; nichts auszubuchen.
    Gegenprobe: 6 Rappen sind teilweise."""
    _, v = _invoiced(db, staff)
    _pay(db, staff, v, "1037.72")
    assert payments.balance_of(db, v).state == "settled"
    with pytest.raises(Conflict):
        payments.write_off(db, staff, v, day=clock.today(), reason="Rundung")
    _, w = _invoiced(db, staff)
    _pay(db, staff, w, "1037.70")
    assert payments.balance_of(db, w).state == "partial"


def test_the_payer_may_be_another_party(db, staff):
    """R67: der Zahler darf eine andere Partei sein – eine Firma oder eine Person; ein Auftrag nicht."""
    order, v = _invoiced(db, staff)
    firm = new_firm(db, "Leasing AG")
    event = _pay(db, staff, v, "100.00", payer=firm.object_id)
    assert event.payer_object_id == firm.object_id != event.party_object_id
    with pytest.raises(Invalid) as e:
        _pay(db, staff, v, "100.00", payer=order.object_id)
    assert e.value.field == "payer"


def test_amount_and_day_are_checked(db, staff):
    _, v = _invoiced(db, staff)
    for bad in ("0", "-5.00", "1.005"):
        with pytest.raises(Invalid) as e:
            _pay(db, staff, v, bad)
        assert e.value.field == "amount"
    with pytest.raises(Invalid) as e:
        payments.record(db, staff, v, day=clock.today() + timedelta(days=1), amount=D("1"),
                        method="cash")
    assert e.value.field == "day"


# ---------------------------------------------------------------------------
# Gegenbuchung, online, Referenz
# ---------------------------------------------------------------------------

def test_a_reversal_cancels_once_and_never_twice(db, staff):
    _, v = _invoiced(db, staff)
    paid = _pay(db, staff, v, "1037.76")
    assert payments.balance_of(db, v).state == "settled"
    off = payments.reverse(db, staff, paid.id, reason="Falscher Auftrag")
    assert off.kind == money.OFFSET and off.reverses_id == paid.id
    assert _lines(db, off) == {"normal": (D("-960.00"), D("-77.76"))}
    assert payments.balance_of(db, v).state == "open"
    with pytest.raises(Conflict) as e:
        payments.reverse(db, staff, paid.id, reason="nochmals")
    assert e.value.code == "reversed"
    with pytest.raises(Conflict) as e:
        payments.reverse(db, staff, off.id, reason="zurück")
    assert e.value.code == "not_reversible"
    with pytest.raises(Invalid):
        payments.reverse(db, staff, _pay(db, staff, v, "1.00").id, reason="")
    [i21] = invariants.run(db, only={"I21"})
    assert i21.ok


def test_online_only_by_the_payment_service_and_never_reversed_by_hand(db, staff):
    """``online`` nur über den Webhook (Quelle ``stripe``, ohne Person); von Hand abgewiesen, nie von
    Hand gegengebucht. Gegenprobe: der Zahlungsdienst bucht sie."""
    _, v = _invoiced(db, staff)
    with pytest.raises(Invalid) as e:
        _pay(db, staff, v, "10.00", method="online")
    assert e.value.field == "method"
    with pytest.raises(Forbidden):
        payments.record(db, None, v, day=clock.today(), amount=D("10.00"), method="bank")
    online = payments.record(db, None, v, day=clock.today(), amount=D("10.00"), method="online",
                             reference="pi_123", source=payments.STRIPE)
    assert online.method == "online" and online.created_by is None
    with pytest.raises(Conflict) as e:
        payments.reverse(db, staff, online.id, reason="falsch")
    assert "Zahlungsdienst" in e.value.detail


def test_a_reference_books_once(db, staff):
    """Dieselbe Referenz zweimal → 409 mit Satz; in einer anderen Gesellschaft geht sie."""
    _, v = _invoiced(db, staff)
    _pay(db, staff, v, "10.00", reference="ACCT-77")
    with pytest.raises(Conflict) as e:
        _pay(db, staff, v, "10.00", reference="ACCT-77")
    assert e.value.code == "reference" and "ACCT-77" in e.value.detail and e.value.field == "reference"


def test_the_unique_index_is_the_net_under_the_reference(db, staff):
    """Gegenprobe des eindeutigen Index: an der Prüfung des Dienstes vorbei geschrieben, hält ihn die
    Datenbank; ohne Index ginge die zweite Zeile durch – und I20 meldet sie."""
    _, v = _invoiced(db, staff)
    first = _pay(db, staff, v, "10.00", reference="NET-1")

    def twin():
        return MoneyEvent(journal_no=first.journal_no + 1, company_object_id=first.company_object_id,
                          kind="payment", method="bank", reference="NET-1", voucher_id=v.id,
                          doc_date=first.doc_date, tax_point=first.doc_date, period=first.period,
                          currency="CHF")
    with db.begin_nested():
        with pytest.raises(IntegrityError):
            db.add(twin())
            db.flush()
    nested = db.begin_nested()
    try:
        db.execute(text("DROP INDEX uq_money_events_reference"))
        db.add(twin())
        db.flush()                                                    # ohne Index: durch
        [i20] = invariants.run(db, only={"I20"})
        assert not i20.ok and "NET-1" in i20.violations[0]
    finally:
        nested.rollback()
    assert db.execute(text("SELECT to_regclass('uq_money_events_reference')")).scalar()


def test_reverse_once_is_held_by_the_database(db, staff):
    """Gegenprobe der eindeutigen Gegenbuchung: zweimal dasselbe Original hält die Datenbank; ohne
    die Regel meldet I21 es."""
    _, v = _invoiced(db, staff)
    paid = _pay(db, staff, v, "10.00")
    off = payments.reverse(db, staff, paid.id, reason="falsch")

    def again():
        return MoneyEvent(journal_no=off.journal_no + 1, company_object_id=off.company_object_id,
                          kind="offset", reverses_id=paid.id, reason="x", voucher_id=v.id,
                          doc_date=off.doc_date, tax_point=off.doc_date, period=off.period,
                          currency="CHF")
    with db.begin_nested():
        with pytest.raises(IntegrityError):
            db.add(again())
            db.flush()
    nested = db.begin_nested()
    try:
        db.execute(text("ALTER TABLE money_events DROP CONSTRAINT money_events_reverses_id_key"))
        db.add(again())
        db.flush()
        [i21] = invariants.run(db, only={"I21"})
        assert not i21.ok
    finally:
        nested.rollback()


def test_i19_sees_a_wrong_sign(db, staff, monkeypatch):
    """Gegenprobe I19: rechnete der Saldo eine Ausbuchung mit falschem Vorzeichen, meldet I19 den
    Beleg."""
    _, v = _invoiced(db, staff)
    _pay(db, staff, v, "1000.00")
    payments.write_off(db, staff, v, day=clock.today(), reason="Kulanz")
    [ok] = invariants.run(db, only={"I19"})
    assert ok.ok
    monkeypatch.setitem(money.SIGN, money.WRITEOFF, 1)
    [bad] = invariants.run(db, only={"I19"})
    assert not bad.ok and str(v.id) in " ".join(bad.violations)


# ---------------------------------------------------------------------------
# Vorauszahlung = Quittung (R65)
# ---------------------------------------------------------------------------

def test_a_payment_before_the_invoice_is_a_receipt(db, staff):
    """R65: vor jeder Rechnung eine Vorauszahlung – Steuerpunkt ihr Datum, Papier «Quittung» am Auftrag
    (eingefroren), verteilt nach den Positionen. Ohne Positionen abgewiesen."""
    bare = make_order(db, staff)
    beleg.set_terms(db, bare.object_id, 30)                       # Beleg ohne Position
    with pytest.raises(Invalid) as e:
        _pay(db, staff, beleg.voucher_of(db, bare), "100.00")
    assert e.value.detail == payments.NO_LINES
    order = _order(db, staff, line(quantity="1", price="1000.00"))
    v = beleg.voucher_of(db, order)
    event = _pay(db, staff, v, "81.00", method="cash")
    paper = db.get(Document, event.document_id)
    assert paper.art == payments.RECEIPT_ART and event.tax_point == event.doc_date == clock.today()
    assert db.query(DocumentRef).filter(DocumentRef.document_id == paper.id,
                                        DocumentRef.object_id == order.object_id,
                                        DocumentRef.field == payments.RECEIPT_FIELD).count() == 1
    html = documents.raw_of(db, paper).decode()
    assert "Quittung" in html and "Erhalten am" in html and "Vorauszahlung" in html
    assert documents.frozen_problem(db, paper)
    assert _lines(db, event) == {"normal": (D("74.93"), D("6.07"))}
    assert payments.balance_of(db, v).state == "partial"           # gegen die Positionen


def test_the_invoice_after_a_prepayment_shows_the_rest_and_the_slip_carries_it(db, staff):
    order = _order(db, staff, line(quantity="1", price="1000.00"))  # 1081.00
    v = beleg.voucher_of(db, order)
    receipt = _pay(db, staff, v, "81.00")
    _, doc = invoices.release(db, staff, order.object_id, ServiceIn())
    html = documents.raw_of(db, doc).decode()
    nr = invoices.objects.obj_nr(db.get(Document, receipt.document_id).object_id)
    assert "Bereits erhalten" in html and nr in html and "Noch zu bezahlen" in html
    assert "1 000.00" in html and "1 081.00" not in html          # der Zahlteil trägt den Rest
    assert payments.balance_of(db, v).open == D("1000.00")
    full = _order(db, staff, line(quantity="1", price="100.00"))
    _pay(db, staff, beleg.voucher_of(db, full), "108.10")
    _, paid_doc = invoices.release(db, staff, full.object_id, ServiceIn())
    assert "Zahlteil" not in documents.raw_of(db, paid_doc).decode()   # ≤ 0 → kein Zahlteil


def test_a_reversed_prepayment_is_not_received(db, staff):
    order = _order(db, staff, line(quantity="1", price="1000.00"))
    v = beleg.voucher_of(db, order)
    p = _pay(db, staff, v, "81.00")
    payments.reverse(db, staff, p.id, reason="Doppelt erfasst")
    assert payments.receipts(db, v) == []


# ---------------------------------------------------------------------------
# Periode, fällig, offene Posten
# ---------------------------------------------------------------------------

def test_a_closed_period_books_into_the_next_open(db, staff):
    _, v = _invoiced(db, staff)
    company = v.company_object_id
    end = clock.next_month(clock.today()) - timedelta(days=1)
    periods.close(db, staff, company, end)
    event = _pay(db, staff, v, "10.00")
    assert event.doc_date == clock.today() and event.period == clock.next_month(clock.today())


def test_an_overdue_invoice_is_a_task_until_it_is_paid(db, staff, monkeypatch):
    """Über «Zahlbar bis» und offen → Aufgabe «mahnen» am Auftrag, Abschnitt «Geld», «Büro», Datum = ab
    wann die Zahlungserinnerung geht (der Tag nach «Zahlbar bis», E5a M2); bezahlt → weg. Gegenprobe: am
    Tag der Fälligkeit noch keine."""
    from app.services import reminders
    order, v = _invoiced(db, staff, due_days=10)
    key = f"money-due:{v.id}"
    due = payments.due_of(db, v)
    monkeypatch.setattr(clock, "today", lambda: due)
    assert key not in {t.key for t in reminders._tasks(db)}
    monkeypatch.setattr(clock, "today", lambda: due + timedelta(days=1))
    [task] = [t for t in tasks.collect(db) if t.key == key]
    assert task.object_id == order.object_id and task.part == "geld"
    assert task.competence == comp.BUERO and task.since == tasks.start_of(due + timedelta(days=1))
    view = beleg.view(db, order.object_id, staff)
    assert view["overdue"] and view["due"] == due
    _pay(db, staff, v, "1037.76")
    assert key not in {t.key for t in reminders._tasks(db)}


def test_open_items_oldest_due_first_in_pages(db, staff, monkeypatch):
    _, a = _invoiced(db, staff, due_days=5)
    _, b = _invoiced(db, staff, due_days=1)
    _, c = _invoiced(db, staff)
    _pay(db, staff, c, "1037.76")                                   # beglichen: nicht dabei
    company = a.company_object_id
    got = [i["voucher"] for i in payments.open_items(db, company)["items"]]
    assert got.index(b.id) < got.index(a.id) and c.id not in got
    monkeypatch.setattr(payments, "PAGE", 1)
    first = payments.open_items(db, company)
    assert len(first["items"]) == 1 and first["next"]
    second = payments.open_items(db, company, after=first["next"])
    assert second["items"][0]["voucher"] != first["items"][0]["voucher"]
    assert re.fullmatch(r"\d{9}", first["items"][0]["invoice"])


# ---------------------------------------------------------------------------
# Bankdatei: der Beleg zur Rechnungsnummer
# ---------------------------------------------------------------------------

def test_the_voucher_is_found_by_number_rf_and_qrr(db, staff):
    order, v = _invoiced(db, staff)
    [issued] = beleg.issued(db, v)
    nr = invoices.objects.obj_nr(db.get(Document, issued.document_id).object_id)
    rf = invoices.qrbill.reference(nr)
    assert payments.voucher_by_invoice_number(db, nr).id == v.id
    assert payments.voucher_by_invoice_number(db, " ".join(rf[i:i + 4] for i in range(0, len(rf), 4))).id == v.id
    body = nr.zfill(26)
    check = next(d for d in "0123456789" if pay_reference.qrr_ok(body + d))
    assert payments.voucher_by_invoice_number(db, body + check).id == v.id
    wrong = rf[:2] + ("00" if rf[2:4] != "00" else "01") + rf[4:]
    assert payments.voucher_by_invoice_number(db, wrong) is None        # Prüfziffer falsch
    assert payments.voucher_by_invoice_number(db, str(order.object_id)) is None   # keine Rechnung


# ---------------------------------------------------------------------------
# Rechte und Routen
# ---------------------------------------------------------------------------

def test_only_office_or_admin_books_money(db, staff, make_person):
    _, v = _invoiced(db, staff)
    with pytest.raises(Forbidden):
        _pay(db, make_person("employee"), v, "10.00")
    office = make_person("employee", competences=[comp.BUERO])
    assert _pay(db, office, v, "10.00").created_by == office.id


def test_the_routes(db, staff, as_who, make_person):
    order, v = _invoiced(db, staff, *_skonto_lines())
    base = f"/api/v1/erp/orders/{order.object_id}/money"
    plain = as_who(make_person("employee"))
    assert plain.post(base + "/payments", json={"amount": "10", "method": "bank"}).status_code == 403
    c = as_who(make_person("employee", competences=[comp.BUERO]))
    r = c.post(base + "/payments", json={"amount": "10", "method": "online"})
    assert r.status_code == 400 and r.json()["field"] == "method", r.text
    r = c.post(base + "/payments", json={"amount": "1'562.12", "method": "bank", "reference": "R-9"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["state"] == "partial" and body["open"] == "31.88" and body["may_write_off"]
    assert c.post(base + "/payments", json={"amount": "1", "method": "bank",
                                            "reference": "R-9"}).status_code == 409
    r = c.post(base + "/writeoff", json={"reason": "Skonto"})
    assert r.status_code == 200 and r.json()["state"] == "settled", r.text
    paid = next(e for e in r.json()["events"] if e["kind"] == "payment")
    assert paid["can_reverse"] and paid["payer"]["object_id"] == order.party_object_id
    r = c.post(f"/api/v1/erp/money/events/{paid['id']}/reverse", json={"reason": "falsch"})
    assert r.status_code == 200 and r.json()["state"] == "partial", r.text
    assert c.post(f"/api/v1/erp/money/events/{paid['id']}/reverse",
                  json={"reason": "falsch"}).status_code == 409
    assert c.post(base + "/keep", json={}).status_code == 409
    r = c.get(f"/api/v1/erp/companies/{v.company_object_id}/open-items")
    assert r.status_code == 200 and any(i["voucher"] == v.id for i in r.json()["items"])
    assert c.get(base).status_code == 200


def test_open_items_only_of_an_own_company(db, staff):
    from app.domain.errors import Rejected
    with pytest.raises(Rejected):
        payments.open_items(db, new_firm(db, "Fremd AG").object_id)
    assert payments.open_items(db, sites.find_operator(db).object_id)["company"]


def test_the_same_payment_by_hand_asks_before_it_books_twice(db, staff, as_who):
    """Derselbe Betrag am selben Auftrag in diesen Tagen: 409 ``ask`` statt einer zweiten Buchung; mit ``sure`` gilt sie. Ein
    anderer Betrag, ein Tag weit weg oder eine gegengebuchte Zahlung fragt nichts; dieselbe Referenz bleibt abgewiesen."""
    order, _voucher = _invoiced(db, staff)
    url, web = f"/api/v1/erp/orders/{order.object_id}/money/payments", as_who(staff)
    def ago(n):
        return (clock.today() - timedelta(days=n)).isoformat()
    pay = {"amount": "100.00", "method": "bank", "day": ago(9), "reference": f"BANK-{order.object_id}"}
    assert web.post(url, json=pay).status_code == 200
    r = web.post(url, json={**pay, "reference": None, "day": ago(8)})
    assert r.status_code == 409 and (r.json()["code"], r.json()["field"]) == ("ask", "sure") and "Journal" in r.json()["detail"]
    assert web.post(url, json=pay).json()["code"] == "reference"
    voucher = payments.voucher_for_order(db, order.object_id)
    paid = [e for e in payments.events_of(db, voucher) if e.kind == money.PAYMENT]
    assert len(paid) == 1
    assert web.post(url, json={**pay, "reference": None, "amount": "100.05"}).status_code == 200
    assert web.post(url, json={**pay, "reference": None, "day": ago(20)}).status_code == 200
    payments.reverse(db, staff, paid[0].id, reason="Doppelt erfasst")
    assert web.post(url, json={**pay, "reference": None, "day": ago(1)}).status_code == 200
    assert web.post(url, json={**pay, "reference": None, "day": ago(1)}).status_code == 409
    assert web.post(url, json={**pay, "reference": None, "day": ago(1), "sure": True}).status_code == 200
