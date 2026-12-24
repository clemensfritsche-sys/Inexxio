"""►►► **Geld herein vor dem 1.1.2027 (Paket A)** – Anzahlung zurückgenommen, doppelt bezahlt, was vor der ersten
Rechnung fehlt, der Beginn der Steuerpflicht, Stornogebühr mit Guthaben, Karte, Konkurs, «nicht mahnen bis»,
absurde Eingaben. ◄◄◄ Je Punkt der Fall aus der Prüfung und eine Gegenprobe."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.core import clock
from app.core.actor import act
from app.domain import money
from app.domain.errors import Conflict, Invalid, Rejected
from app.models import MoneyEvent, MoneyLine
from app.schemas.money import CancelIn, CreditIn, CreditRateIn, FeeIn, PartIn, ServiceIn
from app.services import credits, invoices, offers, order_next, payments, tasks
from app.services import money as beleg
from tests import invariants
from tests.factories import house, new_person
from tests.runner import session
from tests.test_geld import line, make_order
from tests.test_offerte_schluss import _accept, content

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
    assert "schon abgezogen" in shown[0]["credit_whole"] and shown[1]["credit_whole"] is None
    # Nach der Schlussrechnung ganz gutgeschrieben: das Papier bleibt richtig, die Arbeit steht nicht wieder still.
    _credit(db, staff, order, doc)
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
        _pay(db, staff, order, "1081.00")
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
