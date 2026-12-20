"""►►► **E5 Runde 2 – Befunde der unabhängigen Prüfung** (20.12.2026). ◄◄◄

Je Befund das Szenario der Prüfung als Test und die Gegenprobe gegen die Bug-Form:

1. Eine Vorauszahlung mit «Gutschrift zur Quittung» wird nicht gegengebucht (``payments.reverse_problem``).
2. Der Halt «Registrierung DE/AT» hält jeden Papier-Weg – auch Stornogebühr und Quittung (``money.assert_place``).
3. DDP hält, sobald Ware nach DE/AT geht – gleich mit welchem Code (``vat_place._halt``).
4. Benutzertext in den Angaben eines Papiers wird maskiert – an EINER Stelle (``a4``), nie doppelt.
5. Kein Ausfuhrnachweis nach dem Storno oder einer ganzen Gutschrift (``place._PROOF_SQL``).
6. Die Obergrenze je Kartenzahlung zieht ihre gebuchten und ausgelösten Erstattungen ab (``payments.card_left``).
7. Eine ausgelöste Erstattung ist festgehalten, bevor der Dienst gefragt wird – auch wenn die Anfrage danach
   zurückrollt (``stripe_pay._note``).
8. Die Quittung nennt die Leistung, nie den Titel des Auftrags (``payments.receipt_for``).
9. Die «Gutschrift zur Quittung» bei 0 %: nur der Pflichtsatz, keine Zeile «MWST 0.0 %».
"""

from __future__ import annotations

import re
import uuid
from decimal import Decimal

import pytest
from sqlalchemy import func, text

from app.core import clock
from app.core.database import SessionLocal
from app.domain import vat_place
from app.domain.errors import Conflict, Invalid
from app.models import Cancellation, Document, MoneyEvent, MoneyLine, Order
from app.schemas.money import CancelIn, CreditIn, FeeIn, ServiceIn
from app.services import a4, credits, documents, invoices, offers, payments, place, stripe_pay
from app.services import money as beleg
from tests import test_karte as karte
from tests.test_e5_runde2 import _prepaid
from tests.test_karte import _completed, _hook, _re, _refunded, _sent_invoice
from tests.test_ort_der_leistung import _exported, _goods, _order, _site

#: Dieselben Fixtures wie bei «Online mit Karte»: Sitzung (mit Haus), Admin, Dienst mit Test-Schlüsseln.
db, staff, ready = karte.db, karte.staff, karte.ready

D = Decimal


def _html(db, doc_id):
    return documents.raw_of(db, db.get(Document, doc_id)).decode()


# ---------------------------------------------------------------------------
# 1 – keine Gegenbuchung nach der Gutschrift zur Quittung
# ---------------------------------------------------------------------------

def test_a_prepayment_with_its_receipt_credit_is_not_reversed(db, staff):
    """Vorauszahlung, Storno, Rückzahlung mit «Gutschrift zur Quittung»: die Zahlung lässt sich nicht mehr
    gegenbuchen – der Satz nennt die Gutschrift, der Knopf fehlt, die Route weist ab. Gegenprobe: vor der
    Rückzahlung ging es (die Regel hängt an der Gutschrift, nicht an der Zahlung)."""
    order, v, paid = _prepaid(db, staff)
    assert payments.reverse_problem(db, paid) is None
    credits.cancel(db, staff, order.object_id, CancelIn(reason="weg"))
    back = payments.refund(db, staff, v, day=clock.today(), amount=D("1037.76"), method="bank")
    assert back.credits_id == paid.id
    nr = f"{db.get(Document, back.document_id).object_id:09d}"
    why = payments.reverse_problem(db, paid)
    assert why is not None and nr in why
    row = next(e for e in payments.events_out(db, v, staff) if e["id"] == paid.id)
    assert row["can_reverse"] is False
    with pytest.raises(Conflict) as e:
        payments.reverse(db, staff, paid.id, reason="falsch erfasst")
    assert nr in e.value.detail
    assert db.query(MoneyEvent).filter(MoneyEvent.reverses_id == paid.id).count() == 0


# ---------------------------------------------------------------------------
# 2 – der Halt «Registrierung DE/AT» hält jeden Papier-Weg
# ---------------------------------------------------------------------------

def test_the_register_halt_holds_the_fee_invoice(db, staff):
    """Privatkunde in DE, Arbeit beim Kunden: kein Papier – auch keine Stornogebühr als Vergütung (abgewiesen am
    Feld ``fee.kind``, kein Storno halb gebucht). Gegenprobe: dieselbe Gebühr für eine Firma geht."""
    order = _order(db, staff, firm=False, vat=None, lines=[_site()])
    assert beleg.view(db, order.object_id, staff)["place_halt"] is not None
    fee = FeeIn(net="500.00", kind="remuneration", tax_code="abroad")
    with pytest.raises(Invalid) as e:
        credits.cancel(db, staff, order.object_id, CancelIn(reason="weg", fee=fee))
    assert e.value.field == "fee.kind" and "Registrierung DE" in e.value.detail
    assert db.query(Cancellation).filter(Cancellation.voucher_id == beleg.voucher_of(db, order).id).count() == 0
    firm = _order(db, staff, lines=[_site()])
    docs = credits.cancel(db, staff, firm.object_id, CancelIn(reason="weg", fee=fee))
    assert len(docs) == 1


def test_the_register_halt_holds_the_receipt(db, staff):
    """Privatkunde in DE, Arbeit beim Kunden: eine Vorauszahlung (Quittung) wird abgewiesen am Feld ``amount``,
    nichts gebucht, «Zahlung erfassen» steht nicht da. Gegenprobe: für eine Firma geht sie mit Quittung."""
    order = _order(db, staff, firm=False, vat=None, lines=[_site()])
    v = beleg.voucher_of(db, order)
    assert payments.view(db, v, staff)["may_pay"] is False
    with pytest.raises(Invalid) as e:
        payments.record(db, staff, v, day=clock.today(), amount=D("500.00"), method="bank")
    assert e.value.field == "amount" and "Registrierung DE" in e.value.detail
    assert payments.events_of(db, v) == []
    firm = _order(db, staff, lines=[_site()])
    fv = beleg.voucher_of(db, firm)
    assert payments.view(db, fv, staff)["may_pay"] is True
    assert payments.record(db, staff, fv, day=clock.today(), amount=D("500.00"), method="bank").document_id


# ---------------------------------------------------------------------------
# 3 – DDP hält, sobald Ware nach DE/AT geht
# ---------------------------------------------------------------------------

def test_ddp_with_goods_to_germany_halts_whatever_the_code(db, staff):
    """DDP mit Ware nach DE und Werklieferung (Code ``abroad``): Halt «Registrierung DE» am Feld ``incoterm``.
    Gegenprobe: dasselbe mit DAP hält nicht; DDP ohne Ware (nur Arbeit beim Kunden) hält nicht."""
    order = _order(db, staff, lines=[_goods(), _site()])
    beleg.set_abroad(db, order.object_id, incoterm="DDP", incoterm_place="Konstanz", assembly="install")
    view = beleg.view(db, order.object_id, staff)
    assert {ln["tax_code"] for ln in view["lines"]} == {"abroad"}
    assert view["place_halt"] == vat_place.REGISTER_DDP.format(country="DE")
    assert beleg.place_problem(db, order, beleg.voucher_of(db, order)).field == "incoterm"
    beleg.set_abroad(db, order.object_id, incoterm="DAP", incoterm_place="Konstanz", assembly="install")
    assert beleg.view(db, order.object_id, staff)["place_halt"] is None
    work = _order(db, staff, lines=[_site()])
    beleg.set_abroad(db, work.object_id, incoterm="DDP", incoterm_place="Konstanz", assembly=None)
    assert beleg.view(db, work.object_id, staff)["place_halt"] is None


# ---------------------------------------------------------------------------
# 4 – Benutzertext auf dem Papier maskiert, an einer Stelle
# ---------------------------------------------------------------------------

def test_user_text_in_the_facts_is_escaped_once(db, staff, monkeypatch):
    """Ort der Lieferbedingung auf der Rechnung und Grund der Gutschrift: maskiert, genau einmal (kein
    ``&amp;lt;``). Gegenprobe: ohne Maskieren in der Vorlage stünde das Markup roh da."""
    order = _order(db, staff, lines=[_goods()])
    beleg.set_ownership(db, order.object_id, "party")
    beleg.set_abroad(db, order.object_id, incoterm="DAP", incoterm_place="<b>Konstanz</b>", assembly=None)
    prev = invoices.preview(db, order.object_id, ServiceIn())["html"]
    assert "<b>Konstanz</b>" not in prev and "&lt;b&gt;Konstanz&lt;/b&gt;" in prev
    _, doc = invoices.release(db, staff, order.object_id, ServiceIn())
    nr = f"{doc.object_id:09d}"
    _, paper = credits.release(db, staff, order.object_id,
                               CreditIn(invoice=nr, mode="whole", reason="<i>Mängel</i> & Co"))
    html = _html(db, paper.id)
    assert "<i>Mängel</i>" not in html and "&lt;i&gt;Mängel&lt;/i&gt; &amp; Co" in html
    assert "&amp;lt;" not in html and "&amp;amp;" not in html
    monkeypatch.setattr(a4, "escape", lambda x, quote=True: x)
    assert "<b>Konstanz</b>" in invoices.preview(db, _exported_like(db, staff), ServiceIn())["html"]


def _exported_like(db, staff):
    order = _order(db, staff, lines=[_goods()])
    beleg.set_ownership(db, order.object_id, "party")
    beleg.set_abroad(db, order.object_id, incoterm="DAP", incoterm_place="<b>Konstanz</b>", assembly=None)
    return order.object_id


# ---------------------------------------------------------------------------
# 5 – kein Ausfuhrnachweis nach Storno oder ganzer Gutschrift
# ---------------------------------------------------------------------------

def _proof(db, order):
    return [t for t in place._proof_tasks(db) if t.object_id == order.object_id]


def test_no_export_proof_after_cancel_or_a_whole_credit(db, staff):
    """Storno einer Rechnung mit Ausfuhr: keine Aufgabe mehr. Ganze Gutschrift: keine. Gegenprobe: eine
    Gutschrift über einen Teil lässt sie stehen."""
    order = _exported(db, staff)
    assert _proof(db, order)
    credits.cancel(db, staff, order.object_id, CancelIn(reason="Kunde zieht zurück"))
    assert _proof(db, order) == []

    part = _exported(db, staff)
    v = beleg.voucher_of(db, part)
    nr = f"{db.get(Document, beleg.issued(db, v)[0].document_id).object_id:09d}"
    credits.release(db, staff, part.object_id,
                    CreditIn(invoice=nr, mode="rates", rates=[{"code": "export", "gross": "1000.00"}], reason="Rabatt"))
    assert _proof(db, part)
    credits.release(db, staff, part.object_id, CreditIn(invoice=nr, mode="whole", reason="Mängel"))
    assert _proof(db, part) == []


# ---------------------------------------------------------------------------
# 6 – die Obergrenze je Kartenzahlung
# ---------------------------------------------------------------------------

@pytest.fixture
def refunds(monkeypatch):
    """Der nachgebildete Dienst – je Test eigene Kennungen, derselbe Idempotency-Key gibt dieselbe zurück."""
    import stripe
    made: list[dict] = []
    by_key: dict[str, dict] = {}
    run = uuid.uuid4().hex[:8]

    def create(**kw):
        made.append(kw)
        if kw["idempotency_key"] not in by_key:
            by_key[kw["idempotency_key"]] = {"id": f"re_pr_{run}_{len(by_key) + 1}", "object": "refund",
                                             "status": "pending", "amount": kw["amount"], "currency": "chf"}
        return by_key[kw["idempotency_key"]]
    monkeypatch.setattr(stripe.Refund, "create", staticmethod(create))
    return made


def _key():
    return str(uuid.uuid4())


def _two_cards(db, staff):
    """Rechnung 1037.76, mit Karte bezahlt, dann noch 100.00 mit Karte; die Rechnung ganz gutgeschrieben – alles
    zurückzuzahlen (1137.76), davon 100.00 aus der zweiten Zahlung."""
    paper, voucher, _ = _sent_invoice(db, staff)
    assert _hook(db, _completed(voucher, paper)) == "booked"
    assert _hook(db, _completed(voucher, paper, amount=10000, pi="pi_test_2")) == "booked"
    credits.cancel(db, staff, payments.place_of(db, voucher), CancelIn(reason="weg"))
    second = db.query(MoneyEvent).filter(MoneyEvent.reference == "pi_test_2").one()
    return voucher, second


def test_the_cap_of_a_card_payment_counts_its_booked_refunds(db, staff, ready, refunds):
    """Von der zweiten Zahlung (100.00) sind 60.00 im Dashboard erstattet und gebucht: höchstens 40.00 – Auskunft
    an der Zahlung (``card_refund_left``) und Tor. Gegenprobe: zählte die Obergrenze nur die ausgelösten (die
    Bug-Form), gingen 100.00 durch."""
    voucher, second = _two_cards(db, staff)
    assert _hook(db, _refunded(pi="pi_test_2", refunds=[_re(f"re_dash_{uuid.uuid4().hex[:8]}", amount=6000,
                                                             pi="pi_test_2")])) == "booked"
    assert payments.card_refunded(db, voucher) == {second.id: D("60.00")}
    row = next(e for e in payments.view(db, voucher, staff)["events"] if e["id"] == second.id)
    assert row["card_refund_left"] == "40.00" and row["can_card_refund"]
    assert payments.card_refund_problem(db, voucher, second, D("40.01")) is not None
    assert payments.card_refund_problem(db, voucher, second, D("40.00")) is None
    stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("30.00"), key=_key())
    row = next(e for e in payments.view(db, voucher, staff)["events"] if e["id"] == second.id)
    assert row["card_refund_left"] == "10.00"
    with pytest.raises(Conflict) as e:
        stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("10.01"), key=_key())
    assert e.value.field == "amount" and "10.00" in e.value.detail


def test_the_cap_of_a_card_payment_counterproof(db, staff, ready, refunds, monkeypatch):
    voucher, second = _two_cards(db, staff)
    _hook(db, _refunded(pi="pi_test_2", refunds=[_re(f"re_dash_{uuid.uuid4().hex[:8]}", amount=6000,
                                                      pi="pi_test_2")]))
    assert payments.card_refund_problem(db, voucher, second, D("100.00")) is not None
    monkeypatch.setattr(payments, "card_refunded", lambda *a, **k: {})
    assert payments.card_refund_problem(db, voucher, second, D("100.00")) is None


# ---------------------------------------------------------------------------
# 7 – festgehalten vor dem Dienst
# ---------------------------------------------------------------------------

def _committed(voucher, key):
    """Was eine FREMDE Sitzung sieht – nur Gespeichertes."""
    s = SessionLocal()
    try:
        return s.execute(text("SELECT event FROM log WHERE payload ->> 'key' = :k AND payload ->> 'voucher' = :v "
                              "ORDER BY id"), {"k": key, "v": str(voucher.id)}).scalars().all()
    finally:
        s.close()


def test_a_requested_refund_counts_even_when_the_request_rolls_back(db, staff, ready, refunds):
    """Ausgelöst, dann rollt die Anfrage zurück (Fenster vor dem Speichern): ``money.refund_requested`` und
    ``…_sent`` sind gespeichert (eine fremde Sitzung sieht sie) und zählen gegen die Obergrenze – ein zweiter
    Dialog erstattet dasselbe Geld nicht noch einmal."""
    voucher, second = _two_cards(db, staff)
    key = _key()
    with pytest.raises(RuntimeError):
        with db.begin_nested():
            stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("100.00"), key=key)
            raise RuntimeError("die Anfrage scheitert nach dem Dienst")
    assert _committed(voucher, key) == [payments.REFUND_REQUESTED, payments.REFUND_SENT]
    assert payments.card_refund_problem(db, voucher, second, D("100.00")) is not None
    with pytest.raises(Conflict):
        stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("100.00"), key=_key())
    assert len(refunds) == 1


def test_a_requested_refund_in_the_request_session_would_vanish_counterproof(db, staff, ready, refunds,
                                                                             monkeypatch):
    """Gegenprobe: schriebe ``_note`` in die Sitzung der Anfrage (die Bug-Form), verschwände die Erstattung mit
    dem Zurückrollen – und derselbe Betrag ginge ein zweites Mal zum Dienst."""
    from app.services import log as events
    monkeypatch.setattr(stripe_pay, "_note", lambda d, name, where, payload, must=False:
                        events.event(d, name, where, payload))
    voucher, second = _two_cards(db, staff)
    with pytest.raises(RuntimeError):
        with db.begin_nested():
            stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("100.00"), key=_key())
            raise RuntimeError("die Anfrage scheitert nach dem Dienst")
    assert payments.card_refund_problem(db, voucher, second, D("100.00")) is None


def test_a_refusal_is_noted_and_the_key_is_spent(db, staff, ready, monkeypatch):
    """Der Dienst weist ab: ``money.refund_failed`` gespeichert, nichts wartet, der Schlüssel ist verbraucht
    (``key``); derselbe Key mit anderem Betrag beim Dienst (``idempotency_error``) ist ein eigener deutscher
    Satz."""
    import stripe
    voucher, second = _two_cards(db, staff)
    key = _key()

    def clash(**_kw):
        raise stripe.IdempotencyError("Keys for idempotent requests can only be used with the same parameters")
    monkeypatch.setattr(stripe.Refund, "create", staticmethod(clash))
    with pytest.raises(Conflict) as e:
        stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("50.00"), key=key)
    assert e.value.detail == stripe_pay.KEY_USED_SERVICE and e.value.field == "amount"
    assert _committed(voucher, key) == [payments.REFUND_REQUESTED, payments.REFUND_FAILED]
    assert payments.requested_refunds(db, voucher) == []
    with pytest.raises(Conflict) as e:
        stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("40.00"), key=key)
    assert e.value.field == "key"


def test_the_webhook_links_a_refund_whose_sent_note_is_missing(db, staff, ready, refunds, monkeypatch):
    """Ging ``money.refund_sent`` verloren (Speichern nach dem Dienst scheiterte), holt der Webhook die Verbindung
    über den Schlüssel in den Metadaten nach: gebucht, und die ausgelöste wartet nicht mehr (nie doppelt gezählt).
    Gegenprobe: ohne Schlüssel in den Metadaten bliebe sie wartend."""
    voucher, second = _two_cards(db, staff)
    real = stripe_pay._note
    monkeypatch.setattr(stripe_pay, "_note", lambda d, name, *a, **k: None if name == payments.REFUND_SENT
                        else real(d, name, *a, **k))
    key = _key()
    rid = stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("20.00"), key=key)
    assert [r["refund"] for r in payments.requested_refunds(db, voucher)] == [None]
    refund = {**_re(rid, amount=2000, pi="pi_test_2"), "metadata": {"voucher": str(voucher.id), "key": key}}
    assert _hook(db, _refunded(pi="pi_test_2", refunds=[refund])) == "booked"
    assert payments.requested_refunds(db, voucher) == []
    assert payments.card_refundable(db, voucher) == D("1117.76")


# ---------------------------------------------------------------------------
# 8 – die Quittung nennt die Leistung, nie den Titel des Auftrags
# ---------------------------------------------------------------------------

def test_the_receipt_names_the_lines_not_the_title(db, staff):
    """Zwei Positionen, Offerte: «Für: <erste> und 1 weitere Position gemäss Offerte <Nr> vom <Datum>»; der
    Titel des Auftrags (intern, B3) steht auf keinem Papier. Gegenprobe: drei Positionen → «2 weitere
    Positionen»."""
    order = _order(db, staff, "CH", "9450", lines=[_goods(), _site()])
    order.title = "Interner Titel XY"
    db.flush()
    beleg.set_ownership(db, order.object_id, "party")
    offer, offer_doc = offers.release(db, staff, order.object_id, None)
    v = beleg.voucher_of(db, order)
    for_line, nr = payments.receipt_for(db, v)
    assert for_line == f"Schwenkkran und 1 weitere Position gemäss Offerte {nr} vom {clock.day(offer.created_at)}"
    paid = payments.record(db, staff, v, day=clock.today(), amount=D("100.00"), method="bank")
    assert "Interner Titel XY" not in _html(db, paid.document_id)
    assert "Interner Titel XY" not in _html(db, offer_doc.id)
    three = _order(db, staff, "CH", "9450", lines=[_goods(), _site(), _site()])
    assert payments.receipt_for(db, beleg.voucher_of(db, three))[0] == "Schwenkkran und 2 weitere Positionen"


# ---------------------------------------------------------------------------
# 9 – Gutschrift zur Quittung bei 0 %
# ---------------------------------------------------------------------------

def test_a_receipt_credit_at_zero_percent_has_only_its_note(db, staff):
    """Vorauszahlung auf eine Ausfuhr, Storno, Rückzahlung: die «Gutschrift zur Quittung» trägt keine Zeile
    «MWST … 0.0 %», nur den Pflichtsatz der Ausfuhr. Gegenprobe: im Inland steht die Steuer da."""
    order = _order(db, staff, lines=[_goods()])
    beleg.set_ownership(db, order.object_id, "party")
    v = beleg.voucher_of(db, order)
    payments.record(db, staff, v, day=clock.today(), amount=D("500.00"), method="bank")
    credits.cancel(db, staff, order.object_id, CancelIn(reason="weg"))
    back = payments.refund(db, staff, v, day=clock.today(), amount=D("500.00"), method="bank")
    html = _html(db, back.document_id)
    assert not re.search(r"MWST [^<]* %", html) and " 0.0 %" not in html and "Steuerfreie Ausfuhr" in html
    home, hv, _ = _prepaid(db, staff)
    credits.cancel(db, staff, home.object_id, CancelIn(reason="weg"))
    back = payments.refund(db, staff, hv, day=clock.today(), amount=D("1037.76"), method="bank")
    assert re.search(r"MWST [^<]*8\.1 %", _html(db, back.document_id))
    assert db.query(func.count(MoneyLine.id)).filter(MoneyLine.money_event_id == back.id).scalar() == 1


# ---------------------------------------------------------------------------
# 10b – Gutschrift und Rückzahlung stehen mit Minus da
# ---------------------------------------------------------------------------

def _credited(db, staff):
    """Eine Rechnung, ganz gutgeschrieben – ihr Beleg."""
    paper, voucher, _ = _sent_invoice(db, staff)
    order = db.get(Order, voucher.order_id)
    credits.release(db, staff, order.object_id,
                    CreditIn(invoice=f"{paper.object_id:09d}", mode="whole", reason="Mängel"))
    return voucher


def test_credit_and_refund_carry_the_minus(db, staff):
    """Gutschrift und Rückzahlung tragen ``minus``, Rechnung und Zahlung nicht; ``gross`` bleibt, wie die
    Zeilen ihn sagen (nie umgedeutet). Gegenprobe unten: ohne ``money.MINUS`` stünde nichts mit Minus da."""
    rows = {r["kind"]: r for r in payments.events_out(db, _credited(db, staff), staff)}
    assert rows["credit"]["minus"] and rows["invoice"]["minus"] is False
    assert not rows["credit"]["gross"].startswith("-")
    order, v, paid = _prepaid(db, staff)
    credits.cancel(db, staff, order.object_id, CancelIn(reason="weg"))
    payments.refund(db, staff, v, day=clock.today(), amount=D("1037.76"), method="bank")
    rows = {r["kind"]: r for r in payments.events_out(db, v, staff)}
    assert rows["refund"]["minus"] and rows["payment"]["minus"] is False
    assert not rows["refund"]["gross"].startswith("-")


def test_without_the_minus_list_nothing_shows_minus_counterproof(db, staff, monkeypatch):
    voucher = _credited(db, staff)
    from app.domain import money as dm
    monkeypatch.setattr(dm, "MINUS", ())
    assert not any(r["minus"] for r in payments.events_out(db, voucher, staff))
