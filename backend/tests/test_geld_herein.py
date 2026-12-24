"""►►► **Geld herein vor dem 1.1.2027 (Paket A)** – Anzahlung zurückgenommen, doppelt bezahlt, was vor der ersten
Rechnung fehlt, der Beginn der Steuerpflicht, Stornogebühr mit Guthaben, Karte, Konkurs, «nicht mahnen bis»,
absurde Eingaben. ◄◄◄ Je Punkt der Fall aus der Prüfung und eine Gegenprobe."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.core import clock
from app.core.actor import act
from app.domain import vat_return
from app.domain.errors import Conflict, Invalid
from app.models import MoneyLine
from app.schemas.money import CancelIn, CreditIn, CreditRateIn, FeeIn, PartIn, PauseIn, ReminderIn, ServiceIn
from app.services import credits, invoices, offers, order_next, payments, periods, reminders, sites, tasks, vat_returns
from app.services import money as beleg
from tests import invariants
from tests.factories import house, new_person
from tests.runner import session
from tests.test_geld import line, make_order
from tests.test_offerte_schluss import _accept, content

D = Decimal
#: Der echte Beginn – vor der Vorgabe der Tests (``conftest``) gelesen.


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


def _order(db, staff, price="1000", before="nothing", percent=None, **kw):
    order = make_order(db, staff, content=content(before, percent))
    beleg.add_line(db, order.object_id, line(quantity="1", price=price, **kw))
    return order


def _deposited(db, staff, percent=30):
    order = _order(db, staff, before="deposit", percent=percent)
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    _, doc = invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=percent))
    return order, doc


def _v(db, order):
    return beleg.voucher_of(db, order)


def _nr(doc):
    return f"{doc.object_id:09d}"


def _pay(db, staff, order, amount, day=None, method="bank", **kw):
    return payments.record(db, staff, _v(db, order), day=day or clock.today(), amount=D(amount), method=method, **kw)


def _credit(db, staff, order, doc, gross=None):
    data = CreditIn(invoice=_nr(doc), reason="falscher Betrag", mode="rates" if gross else "whole",
                    rates=[CreditRateIn(code="normal", gross=gross)] if gross else [])
    return credits.release(db, staff, order.object_id, data)


def _gross(db, event):
    return sum((ln.net + ln.tax for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id)), D(0))


def _keys(db, order):
    return {t.key.split(":")[0] + (":" + t.key.split(":")[2] if t.key.count(":") > 1 else "")
            for t in tasks.collect(db) if t.object_id == order.object_id}


def _ok(db, *keys):
    found = {f.check.key: f for f in invariants.run(db, only=set(keys))}
    assert all(f.ok for f in found.values()), {k: f.violations for k, f in found.items()}


# ---------------------------------------------------------------------------
# A1 – eine gutgeschriebene Anzahlung zählt nicht mehr
# ---------------------------------------------------------------------------

def test_a_wholly_credited_deposit_does_not_count(db, staff):
    """Anzahlung 324.30 gestellt und ganz gutgeschrieben: «Anzahlung stellen» ist wieder dran, die Arbeit wartet
    darauf (T2), die neue Anzahlung geht über den vollen Anteil – und die Schlussrechnung zieht nur sie ab."""
    order, wrong = _deposited(db, staff)
    assert "money-next:deposit" not in _keys(db, order)
    _credit(db, staff, order, wrong)
    assert order_next.standing(db, order).stage == "deposit" and "money-next:deposit" in _keys(db, order)
    assert "Anzahlung" in (offers.order_lock(db, order) or "")
    assert invoices.billable(db, _v(db, order)) == D("1081.00")
    event, _ = invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=30))
    assert _gross(db, event) == D("324.30")
    # Unbezahlt – die gutgeschriebene hat nichts beglichen, die neue ist ganz offen.
    assert invoices.work_state(db, _v(db, order))["deposit"].open == D("324.30")
    _pay(db, staff, order, "324.30")
    final, doc = invoices.release(db, staff, order.object_id, ServiceIn())
    assert _gross(db, final) == D("756.70") and payments.balance_of(db, _v(db, order)).open == D("756.70")
    _ok(db, "I16", "I17", "I18", "I22", "I23", "I24")


def test_a_wholly_credited_partial_leaves_the_final_invoice_whole(db, staff):
    order = _order(db, staff)
    _, doc = invoices.part_release(db, staff, order.object_id, "partial", PartIn(amount="500"))
    _credit(db, staff, order, doc)
    final, paper = invoices.release(db, staff, order.object_id, ServiceIn())
    assert _gross(db, final) == D("1081.00") and paper.art == "Rechnung"
    _ok(db, "I22")


def test_a_partial_credit_stays_a_discount_and_says_so(db, staff):
    """Gegenprobe: 100 von 324.30 gutgeschrieben – die Schlussrechnung zieht die Anzahlung weiter ganz ab (756.70),
    und der Abschnitt sagt es vorher."""
    order, doc = _deposited(db, staff)
    shown = beleg.view(db, order.object_id, staff)["invoices"][0]
    assert "zählt die Anzahlungsrechnung" in shown["credit_whole"] and "Nachlass" in shown["credit_part"]
    _credit(db, staff, order, doc, "100")
    _pay(db, staff, order, "224.30")
    final, _ = invoices.release(db, staff, order.object_id, ServiceIn())
    assert _gross(db, final) == D("756.70")
    shown = beleg.view(db, order.object_id, staff)["invoices"]
    # Nach der Schlussrechnung ganz zurücknehmen geht nicht mehr: ihr Betrag fehlte auf beiden Papieren.
    assert "schon abgezogen" in shown[0]["credit_whole_why"] and shown[1]["credit_whole_why"] is None
    with pytest.raises(Invalid) as no:
        _credit(db, staff, order, doc)
    assert no.value.field == "mode"
    # Ein Nachlass bleibt möglich, und die Arbeit steht nicht wieder still.
    _credit(db, staff, order, doc, "100")
    assert offers.order_lock(db, order) is None and order_next.standing(db, order).stage is None
    _ok(db, "I22")


def test_a_written_off_deposit_still_counts(db, staff):
    """Gegenprobe zur falschen Lösung «über den Rest»: ausgebucht ist nicht zurückgenommen."""
    order, _ = _deposited(db, staff)
    payments.write_off(db, staff, _v(db, order), day=clock.today(), reason="Forderungsverlust")
    final, _ = invoices.release(db, staff, order.object_id, ServiceIn())
    assert _gross(db, final) == D("756.70")


# ---------------------------------------------------------------------------
# A2 · A8 – zu viel bezahlt: doppelt, oder nach dem Ausbuchen
# ---------------------------------------------------------------------------

def test_a_double_payment_is_a_task_until_it_is_settled(db, staff):
    """Doppelt bezahlt (2 × 1081.00): die Aufgabe steht da und endet mit «behalten» bzw. mit der Rückzahlung."""
    for end in ("keep", "refund"):
        order = _order(db, staff)
        invoices.release(db, staff, order.object_id, ServiceIn())
        _pay(db, staff, order, "1081.00")
        assert "money-refund" not in _keys(db, order)
        _pay(db, staff, order, "1081.00", sure=True)
        view = beleg.view(db, order.object_id, staff)
        assert "money-refund" in _keys(db, order) and view["may_keep"] and view["may_refund"]
        assert "zu viel bezahlt" in view["refund_note"]
        if end == "keep":
            payments.keep_overpayment(db, staff, _v(db, order), day=clock.today())
        else:
            payments.refund(db, staff, _v(db, order), day=clock.today(), amount=D("1081.00"), method="bank")
        assert "money-refund" not in _keys(db, order)


def test_too_much_on_a_deposit_waits_for_the_final_invoice(db, staff):
    """Gegenprobe: zu viel auf die Anzahlung ist eine Vorauszahlung an die Schlussrechnung – keine Aufgabe."""
    order, _ = _deposited(db, staff)
    _pay(db, staff, order, "500")
    assert "money-refund" not in _keys(db, order)
    invoices.release(db, staff, order.object_id, ServiceIn())
    assert "money-refund" not in _keys(db, order) and payments.balance_of(db, _v(db, order)).open == D("581.00")


def test_a_bankruptcy_dividend_is_ours(db, staff):
    """1081.00 ausgebucht, dann 100.00 aus dem Konkurs: das Geld gehört uns – der Satz sagt es, und mit «behalten»
    ist die Steuer darin (7.49) wieder geschuldet. Gegenprobe: was aus einer Gutschrift kommt, gehört der Partei."""
    order = _order(db, staff)
    invoices.release(db, staff, order.object_id, ServiceIn())
    payments.write_off(db, staff, _v(db, order), day=clock.today(), reason="Uneinbringlich")
    _pay(db, staff, order, "100.00")
    view = beleg.view(db, order.object_id, staff)
    assert view["may_keep"] and view["keepable"] == "100.00" and "gehört uns" in view["refund_note"]
    assert "money-refund" in _keys(db, order)
    kept = payments.keep_overpayment(db, staff, _v(db, order), day=clock.today())
    assert [(ln.net, ln.tax) for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id == kept.id)] \
        == [(D("92.51"), D("7.49"))]
    assert payments.balance_of(db, _v(db, order)).state == "settled" and "money-refund" not in _keys(db, order)


# ---------------------------------------------------------------------------
# A3 – was auf jeder Rechnung stehen muss
# ---------------------------------------------------------------------------

def _company(db, order):
    return sites.require_own(db, order.company_object_id)


@pytest.mark.parametrize("field,word", [("street", "Strasse"), ("zip_code", "PLZ"), ("city", "Ort"),
                                        ("vat_number", "MWST-Nummer")])
def test_no_invoice_without_our_own_details(db, staff, field, word):
    """Fehlt die Anschrift oder die MWST-Nummer, geht keine Rechnung (Schluss, Teil, Stornogebühr) – der Satz nennt
    die Angabe und wo man sie einträgt. Offerte, Zahlung und Gutschrift gehen weiter."""
    done, paid = _order(db, staff), _order(db, staff)
    _, doc = invoices.release(db, staff, done.object_id, ServiceIn())
    order = _order(db, staff)
    setattr(_company(db, order), field, " ")
    db.flush()
    for call in (lambda: invoices.release(db, staff, order.object_id, ServiceIn()),
                 lambda: invoices.part_release(db, staff, order.object_id, "partial", PartIn(percent=50)),
                 lambda: credits.cancel(db, staff, order.object_id, CancelIn(reason="weg", fee=FeeIn(
                     net="100", kind="remuneration", tax_code="normal")))):
        with pytest.raises(Invalid) as e:
            call()
        assert e.value.field == f"company.{field}" and f"«{word}»" in e.value.detail and "Gesellschaft" in e.value.detail
    assert f"«{word}»" in beleg.view(db, order.object_id, staff)["why"]
    offers.release(db, staff, order.object_id, None)
    _pay(db, staff, paid, "100")
    _credit(db, staff, done, doc)


def test_an_invoice_without_tax_needs_no_vat_number(db, staff):
    """Gegenprobe: ohne Steuer (Annullierungsentschädigung) genügt die Anschrift."""
    order = _order(db, staff)
    _company(db, order).vat_number = None
    db.flush()
    assert len(credits.cancel(db, staff, order.object_id, CancelIn(reason="weg", fee=FeeIn(net="100", kind="damages")))) == 1


# ---------------------------------------------------------------------------
# A5 – der Beginn der Steuerpflicht
# ---------------------------------------------------------------------------

@pytest.fixture
def start(monkeypatch):
    """Heute lässt sich stellen – der Beginn ist der echte (``real_vat_start``)."""
    return lambda day: monkeypatch.setattr(clock, "today", lambda: day)


@pytest.mark.real_vat_start
def test_the_start_is_the_first_return():
    assert vat_return.LIABLE_FROM == vat_returns.FIRST == date(2027, 1, 1)


@pytest.mark.real_vat_start
def test_no_invoice_with_tax_before_the_start(db, staff, start):
    start(date(2026, 12, 29))
    order = _order(db, staff)
    for call in (lambda: invoices.release(db, staff, order.object_id, ServiceIn()),
                 lambda: invoices.part_release(db, staff, order.object_id, "partial", PartIn(percent=50)),
                 lambda: credits.cancel(db, staff, order.object_id, CancelIn(reason="weg", fee=FeeIn(
                     net="100", kind="remuneration", tax_code="normal")))):
        with pytest.raises(Invalid) as e:
            call()
        assert "ab dem 01.01.2027" in e.value.detail
    offers.release(db, staff, order.object_id, None)                 # die Offerte fordert nichts
    start(date(2027, 1, 4))
    with pytest.raises(Invalid) as e:                                # die Leistung ganz im Dezember
        invoices.release(db, staff, order.object_id,
                         ServiceIn(service_from=date(2026, 12, 1), service_to=date(2026, 12, 20)))
    assert e.value.field == "service_to" and "ganz vor dem 01.01.2027" in e.value.detail
    invoices.release(db, staff, order.object_id, ServiceIn(service_from=date(2026, 12, 20), service_to=date(2027, 1, 3)))


@pytest.mark.real_vat_start
def test_a_prepayment_before_the_start_is_taxed_in_the_first_quarter(db, staff, start):
    """Das Geld ist da und wird erfasst: der Beleg trägt den 29.12.2026, gebucht wird in den Januar – sonst stünde die
    Steuer (8.10) in keiner Abrechnung. Gegenprobe: ohne Steuer bleibt der Dezember."""
    start(date(2026, 12, 29))
    order = _order(db, staff)
    event = _pay(db, staff, order, "108.10")
    assert (event.doc_date, event.period) == (date(2026, 12, 29), date(2027, 1, 1))
    assert periods.booking_period(db, order.company_object_id, date(2026, 12, 29)) == date(2026, 12, 1)
    start(date(2027, 1, 4))
    got = vat_returns.compute(db, _company(db, order), date(2027, 1, 1)).result
    assert any(i.source == event.id and i.tax == D("8.10") for ln in got.lines.values() for i in ln.items)
    # Zurückbezahlt noch im Dezember: auch die Minderung steht im Januar, zusammen null.
    start(date(2026, 12, 30))
    back = payments.refund(db, staff, _v(db, order), day=clock.today(), amount=D("108.10"), method="bank") \
        if credits.cancel(db, staff, order.object_id, CancelIn(reason="weg")) == [] else None
    assert back.period == date(2027, 1, 1)


# ---------------------------------------------------------------------------
# A6 – die Stornogebühr, wenn schon Geld da ist
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("paid,rest,back", [("1081.00", None, "972.90"), ("50.00", "58.10", None), (None, "108.10", None)])
def test_a_cancellation_fee_uses_the_credit_first(db, staff, paid, rest, back):
    """Gebühr 108.10: ist mehr bezahlt, kein Zahlteil und der Satz, was zurückgeht; ein Teil deckt einen Teil; ohne
    Zahlung (Gegenprobe) der Zahlteil über alles."""
    from app.services import documents
    order = _order(db, staff)
    invoices.release(db, staff, order.object_id, ServiceIn())
    if paid:
        _pay(db, staff, order, paid)
    data = CancelIn(reason="weg", fee=FeeIn(net="100", kind="remuneration", tax_code="normal"))
    shown = credits.cancel_preview(db, staff, order.object_id, data)["papers"][-1]["html"]
    fee = credits.cancel(db, staff, order.object_id, data)[-1]
    for html in (shown, documents.raw_of(db, fee).decode()):
        assert ("Empfangsschein" in html) is (rest is not None)
        assert ("Zahlbar bis" in html) is (rest is not None)
        assert ("Verrechnet mit Ihrer Zahlung" in html) is (paid is not None)
        assert ("überweisen wir Ihnen zurück" in html) is (back is not None)
        assert (back or rest) in html
    b = payments.balance_of(db, _v(db, order))
    assert b.open == (D(rest) if rest else -D(back))


def test_a_fee_after_a_prepayment_without_an_invoice(db, staff):
    """Vorausbezahlt, nie eine Rechnung: die Gebühr zählt gegen das Geld, nicht gegen die Positionen."""
    order = _order(db, staff)
    _pay(db, staff, order, "500")
    data = CancelIn(reason="weg", fee=FeeIn(net="100", kind="damages"))
    html = credits.cancel_preview(db, staff, order.object_id, data)["papers"][-1]["html"]
    assert "Empfangsschein" not in html and "400.00" in html


# ---------------------------------------------------------------------------
# A9 – «Nicht mahnen bis»
# ---------------------------------------------------------------------------

def test_a_paused_invoice_is_not_reminded(db, staff, monkeypatch):
    """Zahlungsvereinbarung bis zu einem Tag: bis und mit ihm keine Mahnung, keine Betreibung, keine Aufgabe – die
    Rechnung bleibt offen und fällig. Am Tag danach ist die Aufgabe wieder da; ohne Tag gilt es sofort nicht mehr."""
    day = {"now": clock.today()}
    monkeypatch.setattr(clock, "today", lambda: day["now"])
    order = _order(db, staff)
    _, doc = invoices.release(db, staff, order.object_id, ServiceIn())
    nr, last = _nr(doc), clock.today() + timedelta(days=60)

    def pause(until=None, reason=None):
        return reminders.pause(db, staff, order.object_id, PauseIn(invoice=nr, until=until, reason=reason))
    for until, reason, field in ((None, None, "until"), (last, " ", "reason"), (clock.today() - timedelta(days=1), "x", "until"),
                                 (clock.today() + timedelta(days=400), "x", "until")):
        with pytest.raises(Invalid) as e:
            pause(until, reason)
        assert e.value.field == field
    day["now"] += timedelta(days=40)
    assert "money-due" in _keys(db, order)
    pause(last, "Ratenzahlung vereinbart")
    row = beleg.view(db, order.object_id, staff)["invoices"][0]
    assert "money-due" not in _keys(db, order) and not row["may_remind"] and row["overdue"]
    assert "Ratenzahlung vereinbart" in row["remind_why"] and row["paused_until"] == last
    with pytest.raises(Conflict) as e:
        reminders.release(db, staff, order.object_id, ReminderIn(invoice=nr))
    assert "nicht gemahnt" in e.value.detail
    pause()                                                              # wieder mahnen
    assert "money-due" in _keys(db, order)
    for _ in range(3):
        reminders.release(db, staff, order.object_id, ReminderIn(invoice=nr))
        day["now"] += timedelta(days=11)
    assert "money-collect" in _keys(db, order)
    pause(clock.today(), "Konkurs eröffnet")
    row = beleg.view(db, order.object_id, staff)["invoices"][0]
    assert "money-collect" not in _keys(db, order) and not row["may_collect"]
    day["now"] += timedelta(days=1)
    assert "money-collect" in _keys(db, order)
    [task] = [t for t in tasks.collect(db) if t.key == f"money-collect:{nr}"]
    assert task.since == tasks.start_of(clock.today())
    _pay(db, staff, order, "1081.00")
    with pytest.raises(Invalid) as e:
        pause(clock.today(), "x")
    assert "beglichen" in e.value.detail


# ---------------------------------------------------------------------------
# A11 – unsinnige Eingaben
# ---------------------------------------------------------------------------

def test_an_absurd_day_is_refused(db, staff):
    """Technik T7: der 1.1.0001 und das Jahr 1900 sind Tippfehler – Zahlung, Rückzahlung und Ausbuchen sagen es am Tag;
    im Vorjahr geht es."""
    order = _order(db, staff)
    invoices.release(db, staff, order.object_id, ServiceIn())
    v = _v(db, order)
    for day in (date(1, 1, 1), date(1900, 5, 1)):
        for go in (lambda: payments.record(db, staff, v, day=day, amount=D("10"), method="bank"),
                   lambda: payments.refund(db, staff, v, day=day, amount=D("10"), method="bank"),
                   lambda: payments.write_off(db, staff, v, day=day, reason="x")):
            with pytest.raises(Invalid) as e:
                go()
            assert e.value.field == "day" and "stimmt das Jahr" in e.value.detail
    payments.record(db, staff, v, day=clock.today() - timedelta(days=300), amount=D("10"), method="bank")


def test_a_huge_line_and_a_null_character_are_a_sentence(db, staff, monkeypatch):
    """Technik T8: Menge × Preis über dem, was eine Rechnung trägt, und ein Nullzeichen im Text – je ein Satz am Feld,
    nie 500."""
    from fastapi.testclient import TestClient
    from app.core.auth import get_current_user, require_employee
    from app.core.database import get_db
    from app.main import app
    order = _order(db, staff)
    monkeypatch.setattr(db, "commit", db.flush)
    over = {get_db: lambda: db, get_current_user: lambda: staff, require_employee: lambda: staff}
    app.dependency_overrides.update(over)
    try:
        http = TestClient(app, raise_server_exceptions=False)
        url = f"/api/v1/erp/orders/{order.object_id}/money"
        lines = f"/api/v1/erp/orders/{order.object_id}/lines"
        good = {"kind": "goods", "text": "Teil", "quantity": "1", "price": "1.00"}
        for body, field in (({**good, "quantity": "1000000", "price": "99999999"}, "price"),
                            ({**good, "text": "Teil\x00"}, "text")):
            r = http.post(lines, json=body)
            assert (r.status_code, r.json().get("field")) == (400, field), r.text
        r = http.post(f"{url}/payments", json={"amount": "10", "method": "bank", "reference": "a\x00b"})
        assert (r.status_code, r.json().get("field")) == (400, "reference"), r.text
        assert http.post(lines, json=good).status_code == 200
    finally:
        for k in over:
            app.dependency_overrides.pop(k, None)
