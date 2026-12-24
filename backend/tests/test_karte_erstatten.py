"""►►► **E5 Runde 2, Teil E – Karte und Quittung** (Entscheide ``docs/konzept/neubau/e5-runde2-entscheide.md``
E2–E4; ``services/stripe_pay.card_refund`` · ``_thank``, ``services/payments.card_refundable``). ◄◄◄

* **E2 «Mit Karte erstatten»**: das ERP fragt den Dienst (Refund über die Kennung der Zahlung, Teilbetrag,
  Idempotency-Key je Dialog) und schreibt nur das Ereignis ``money.refund_requested`` – **gebucht wird erst durch
  den Webhook**. Die Obergrenze zieht ausgelöste, noch nicht gebuchte Erstattungen ab; derselbe Schlüssel fragt
  den Dienst nie zweimal; ein Fehler des Dienstes ist ein deutscher Satz am Feld ``amount``; im Probelauf geht
  nichts hinaus.
* **E3 Zahlungsbestätigung**: eine neu gebuchte Kartenzahlung schreibt genau eine Mail des Hauses; eine zweite
  Zustellung keine; ohne Postfach keine.
* **E4 «Quittung senden»**: das Papier einer Vorauszahlung geht in einer gewöhnlichen Mail hinaus.

Nie ins Netz: ``stripe.Refund.create`` ist nachgebildet. Je Regel die Gegenprobe."""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest

from app.core import clock, outside
from app.domain.errors import Conflict, Forbidden, Invalid
from app.models import Document, Message, MessageParty, MoneyEvent
from app.schemas.communication import MessageIn
from app.services import communication, payments, stripe_pay
from app.services import money as beleg
from tests.factories import new_person
from tests.test_geld import _channel, line, make_order
from tests import test_karte as karte
from tests.test_karte import _completed, _hook, _re, _refunded, _sent_invoice

#: Dieselben Fixtures wie bei «Online mit Karte»: Sitzung, Admin, Dienst mit Test-Schlüsseln, Client.
db, staff, ready, http = karte.db, karte.staff, karte.ready, karte.http

D = Decimal
KEY = "a1b2c3d4-0000-4000-8000-000000000001"


@pytest.fixture
def refunds(monkeypatch):
    """Der nachgebildete Dienst: jede Erstattung mit Kennung ``re_erp_<n>`` – derselbe Idempotency-Key gibt
    dieselbe zurück, wie beim Dienst."""
    import stripe
    made: list[dict] = []
    by_key: dict[str, dict] = {}

    run = uuid.uuid4().hex[:8]       # je Test eigene Kennungen – wie beim Dienst nie zweimal dieselbe

    def create(**kw):
        made.append(kw)
        key = kw.get("idempotency_key")
        if key not in by_key:
            by_key[key] = {"id": f"re_erp_{run}_{len(by_key) + 1}", "object": "refund", "status": "pending",
                           "amount": kw["amount"], "currency": "chf", "payment_intent": kw["payment_intent"]}
        return by_key[key]
    monkeypatch.setattr(stripe.Refund, "create", staticmethod(create))
    return made


def _overpaid(db, staff):
    """Rechnung 1037.76 mit Karte bezahlt, dann noch einmal 500.00 mit Karte – 500.00 zu viel, alles online."""
    paper, voucher, _ = _sent_invoice(db, staff)
    assert _hook(db, _completed(voucher, paper)) == "booked"
    assert _hook(db, _completed(voucher, paper, amount=50000, pi="pi_test_2")) == "booked"
    second = db.query(MoneyEvent).filter(MoneyEvent.reference == "pi_test_2").one()
    return paper, voucher, second


def _requested(db, voucher):
    """Die ausgelösten Erstattungen dieses Belegs (festgehalten in eigener Sitzung – darum je Beleg gelesen)."""
    return payments.requested_refunds(db, voucher, waiting=False)


# ---------------------------------------------------------------------------
# E2 – Mit Karte erstatten
# ---------------------------------------------------------------------------

def test_a_card_refund_asks_the_service_and_books_nothing(db, staff, ready, refunds):
    """Erstatten fragt den Dienst (Kennung der Zahlung, Betrag in Rappen, Idempotency-Key aus dem Dialog) und
    schreibt nur ``money.refund_requested`` – keine Rückzahlung. Die Zahlung zeigt «ausgelöst», die Obergrenze
    sinkt. Erst der Webhook bucht – genau einmal –, dann wartet nichts mehr."""
    _, voucher, second = _overpaid(db, staff)
    assert payments.view(db, voucher, staff)["card_refund_amount"] == "500.00"
    rid = stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("200.00"), key=KEY)
    [call] = refunds
    assert (call["payment_intent"], call["amount"]) == ("pi_test_2", 20000) and KEY in call["idempotency_key"]
    [asked] = _requested(db, voucher)
    assert asked["refund"] == rid and asked["amount"] == "200.00" and asked["payment"] == second.id
    assert db.query(MoneyEvent).filter(MoneyEvent.kind == "refund").count() == 0
    view = payments.view(db, voucher, staff)
    assert view["card_refund_amount"] == "300.00"
    row = next(e for e in view["events"] if e["id"] == second.id)
    assert row["card_pending"] == "200.00" and row["can_card_refund"]
    booked = _refunded(pi="pi_test_2", refunds=[_re(rid, amount=20000, pi="pi_test_2")])
    assert _hook(db, booked) == "booked" and _hook(db, booked) == "known"
    [refund] = db.query(MoneyEvent).filter(MoneyEvent.kind == "refund").all()
    assert (refund.method, refund.reference) == ("online", rid)
    view = payments.view(db, voucher, staff)
    assert view["card_refund_amount"] == "300.00"          # gebucht: zählt jetzt als Rückzahlung, nicht doppelt
    assert next(e for e in view["events"] if e["id"] == second.id)["card_pending"] is None


def test_the_same_dialog_never_refunds_twice(db, staff, ready, refunds):
    """Derselbe Schlüssel (Doppelklick, zweimal gesendet): der Dienst wird nicht noch einmal gefragt, kein zweites
    Ereignis, dieselbe Kennung. Ein zweiter Dialog (neuer Schlüssel) zählt die ausgelösten mit: über den Rest
    hinaus abgewiesen am Feld ``amount``; genau der Rest geht."""
    _, voucher, second = _overpaid(db, staff)
    rid = stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("400.00"), key=KEY)
    assert stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("400.00"), key=KEY) == rid
    assert len(refunds) == 1 and len(_requested(db, voucher)) == 1
    with pytest.raises(Conflict) as e:
        stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("100.05"), key=KEY + "x")
    assert e.value.field == "amount" and "100.00" in e.value.detail and len(refunds) == 1
    stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("100.00"), key=KEY + "y")
    assert len(refunds) == 2 and payments.card_refundable(db, voucher) == 0


def test_the_cap_counts_requested_refunds_counterproof(db, staff, ready, refunds, monkeypatch):
    """Gegenprobe der Obergrenze: zählte sie die ausgelösten Erstattungen nicht (die Bug-Form – nur Gebuchtes),
    ginge derselbe Betrag ein zweites Mal durch. Die Regel weist ab, die Bug-Form nicht."""
    _, voucher, second = _overpaid(db, staff)
    stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("500.00"), key=KEY)
    assert payments.card_refund_problem(db, voucher, second, D("500.00")) is not None
    monkeypatch.setattr(payments, "requested_refunds", lambda *a, **k: [])
    assert payments.card_refund_problem(db, voucher, second, D("500.00")) is None


def test_only_what_is_overpaid_and_only_a_card_payment(db, staff, ready, refunds):
    """Nicht überzahlt: nichts zu erstatten (kein Knopf, Abweisung am Betrag). Ein Geldereignis, das keine
    Kartenzahlung ist: am Feld ``payment``. Ein Betrag über der Zahlung: abgewiesen. Ein Schlüssel, der keiner
    ist: am Feld ``key``. Nichts davon fragt den Dienst."""
    paper, voucher, _ = _sent_invoice(db, staff)
    _hook(db, _completed(voucher, paper))
    first = db.query(MoneyEvent).filter(MoneyEvent.reference == "pi_test_1").one()
    view = payments.view(db, voucher, staff)
    assert not view["may_card_refund"] and not view["events"][-1]["can_card_refund"]
    with pytest.raises(Conflict) as e:
        stripe_pay.card_refund(db, staff, voucher, payment=first.id, amount=D("10.00"), key=KEY)
    assert e.value.field == "amount" and "zu viel bezahlt" in e.value.detail
    bank = payments.record(db, staff, voucher, day=clock.today(), amount=D("2000.00"), method="bank")
    with pytest.raises(Invalid) as e:
        stripe_pay.card_refund(db, staff, voucher, payment=bank.id, amount=D("10.00"), key=KEY)
    assert e.value.field == "payment"
    with pytest.raises(Conflict) as e:
        stripe_pay.card_refund(db, staff, voucher, payment=first.id, amount=D("1037.77"), key=KEY)
    assert e.value.field == "amount"
    with pytest.raises(Invalid) as e:
        stripe_pay.card_refund(db, staff, voucher, payment=first.id, amount=D("10.00"), key="kurz")
    assert e.value.field == "key"
    assert refunds == []
    stripe_pay.card_refund(db, staff, voucher, payment=first.id, amount=D("1037.76"), key=KEY)
    assert len(refunds) == 1


def test_a_refusal_of_the_service_is_a_german_sentence_at_the_amount(db, staff, ready, monkeypatch):
    """Der Dienst weist ab (Rohfehler englisch, mit Code): ein deutscher Satz am Feld ``amount``, kein Ereignis.
    Gegenprobe: ein unbekannter Code bleibt allgemein."""
    import stripe
    _, voucher, second = _overpaid(db, staff)

    def refuse(**_kw):
        raise stripe.InvalidRequestError("Charge ch_1 has a dispute.", "charge", code="charge_disputed")
    monkeypatch.setattr(stripe.Refund, "create", staticmethod(refuse))
    with pytest.raises(Conflict) as e:
        stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("100.00"), key=KEY)
    assert e.value.field == "amount" and e.value.detail == stripe_pay.STRIPE_REASONS["charge_disputed"]
    # Festgehalten war sie vor dem Dienst – abgewiesen wartet sie nicht mehr, die Obergrenze ist wieder frei.
    assert len(_requested(db, voucher)) == 1 and payments.requested_refunds(db, voucher) == []
    assert payments.card_refundable(db, voucher) == D("500.00")
    # Derselbe Schlüssel noch einmal: der Dialog zieht nach einer Abweisung einen neuen – der alte gilt nicht mehr.
    with pytest.raises(Conflict) as e:
        stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("100.00"), key=KEY)
    assert e.value.field == "key"

    def strange(**_kw):
        raise stripe.InvalidRequestError("Something odd.", "x", code="odd_thing")
    monkeypatch.setattr(stripe.Refund, "create", staticmethod(strange))
    with pytest.raises(Conflict) as e:
        stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("100.00"), key=KEY + "z")
    assert e.value.detail == stripe_pay.STRIPE_TROUBLE


def test_in_a_trial_run_nothing_goes_out_and_only_the_right_may(db, staff, ready, refunds):
    """Im Probelauf (KI) fragt das ERP den Dienst nie – es braucht die Hand der Person. Personal ohne «Büro» darf
    nicht erstatten."""
    _, voucher, second = _overpaid(db, staff)
    with outside.probe(), pytest.raises(outside.NeedsHand):
        stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("100.00"), key=KEY)
    clerk = new_person(db, "employee")
    with pytest.raises(Forbidden):
        stripe_pay.card_refund(db, clerk, voucher, payment=second.id, amount=D("100.00"), key=KEY)
    assert refunds == [] and _requested(db, voucher) == []


def test_a_failed_requested_refund_stops_waiting_once(db, staff, ready, refunds):
    """Meldet der Dienst eine ausgelöste Erstattung als gescheitert: nichts gebucht, sie wartet nicht mehr
    (die Obergrenze ist wieder frei), ``money.refund_failed`` einmal – auch bei zweiter Zustellung."""
    from sqlalchemy import text
    _, voucher, second = _overpaid(db, staff)
    rid = stripe_pay.card_refund(db, staff, voucher, payment=second.id, amount=D("500.00"), key=KEY)
    assert payments.card_refundable(db, voucher) == 0
    failed = {"id": "evt_f", "object": "event", "type": "charge.refund.updated",
              "data": {"object": _re(rid, amount=50000, status="failed", pi="pi_test_2")}}
    assert _hook(db, failed) == "failed" and _hook(db, failed) == "failed"
    assert db.query(MoneyEvent).filter(MoneyEvent.kind == "refund").count() == 0
    assert payments.card_refundable(db, voucher) == D("500.00")
    assert db.execute(text("SELECT count(*) FROM log WHERE event = 'money.refund_failed' "
                           "AND payload ->> 'voucher' = :v"), {"v": str(voucher.id)}).scalar() == 1


def test_the_route_refunds_and_answers_the_whole_section(db, staff, ready, refunds, http):
    """Über die Route: die Antwort ist der Abschnitt mit «ausgelöst» an der Zahlung; ein Schlüssel, der keiner
    ist, steht als 422 am Feld ``key``."""
    from app.core.auth import get_current_user
    from app.main import app
    _, voucher, second = _overpaid(db, staff)
    nr = payments.place_of(db, voucher)
    app.dependency_overrides[get_current_user] = lambda: staff
    try:
        url = f"/api/v1/erp/orders/{nr}/money/card-refunds"
        r = http.post(url, json={"payment": second.id, "amount": "120.00", "key": "nope"})
        assert r.status_code == 422 and r.json()["field"] == "key"
        r = http.post(url, json={"payment": second.id, "amount": "120.00", "key": KEY})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["card_refund_amount"] == "380.00"
        assert next(e for e in body["events"] if e["id"] == second.id)["card_pending"] == "120.00"
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_a_lost_answer_is_not_a_refusal(db, staff, ready, monkeypatch):
    """Technik T1: die Verbindung reisst **nach** dem Auslösen ab. Die Erstattung bleibt ausgelöst (Obergrenze 0),
    derselbe Dialog fragt mit demselben Schlüssel noch einmal; ein neuer sieht zuerst beim Dienst nach und erstattet
    nichts doppelt. Kennt der Dienst sie nach zwei Minuten nicht, war sie nie draussen."""
    import stripe
    from sqlalchemy import text
    _, voucher, second = _overpaid(db, staff)
    at_service: list[dict] = []

    class _List:
        def auto_paging_iter(self):
            return iter(at_service)

    def lost(**kw):
        at_service.append({"id": f"re_lost_{uuid.uuid4().hex[:8]}", "status": "pending", "metadata": kw["metadata"]})
        raise stripe.APIConnectionError("timeout")
    monkeypatch.setattr(stripe.Refund, "create", staticmethod(lost))
    monkeypatch.setattr(stripe.Refund, "list", staticmethod(lambda **kw: _List()))
    pay = dict(payment=second.id, amount=D("500.00"))
    with pytest.raises(Conflict) as e:
        stripe_pay.card_refund(db, staff, voucher, key=KEY, **pay)
    assert (e.value.code, e.value.field) == ("unsure", "amount") and "noch offen" in e.value.detail
    assert payments.card_refundable(db, voucher) == 0
    with pytest.raises(Conflict) as e:                                    # neuer Dialog: beim Dienst gefunden
        stripe_pay.card_refund(db, staff, voucher, key=KEY + "b", **pay)
    assert e.value.code == "refund" and len(at_service) == 1
    [asked] = payments.requested_refunds(db, voucher)
    assert asked["refund"] == at_service[0]["id"]

    # Ging sie nie hinaus: zuerst warten, nach zwei Minuten ist sie gescheitert und eine neue geht.
    _, voucher, second = _overpaid_again(db, staff)
    pay["payment"], at_service[:] = second.id, []

    def down(**_kw):
        raise stripe.APIConnectionError("no route")
    monkeypatch.setattr(stripe.Refund, "create", staticmethod(down))
    with pytest.raises(Conflict):
        stripe_pay.card_refund(db, staff, voucher, key=KEY + "c", **pay)
    with pytest.raises(Conflict) as e:
        stripe_pay.card_refund(db, staff, voucher, key=KEY + "d", **pay)
    assert "zwei Minuten" in e.value.detail
    monkeypatch.setattr(stripe_pay, "_AGE_SQL", text("SELECT true WHERE :name <> '' AND :key <> '' AND :voucher <> ''"))
    monkeypatch.setattr(stripe.Refund, "create", staticmethod(
        lambda **kw: {"id": f"re_ok_{uuid.uuid4().hex[:8]}", "status": "pending"}))
    assert stripe_pay.card_refund(db, staff, voucher, key=KEY + "e", **pay).startswith("re_ok")
    assert payments.card_refundable(db, voucher) == 0


def _overpaid_again(db, staff):
    """Noch ein Beleg mit 500.00 zu viel – eigene Kennungen."""
    paper, voucher, _ = _sent_invoice(db, staff)
    pis = [f"pi_{uuid.uuid4().hex[:8]}" for _ in range(2)]
    _hook(db, _completed(voucher, paper, pi=pis[0]))
    _hook(db, _completed(voucher, paper, amount=50000, pi=pis[1]))
    return paper, voucher, db.query(MoneyEvent).filter(MoneyEvent.reference == pis[1]).one()


def test_the_webhook_asks_again_only_for_our_unbooked_money(db, staff, ready, http, monkeypatch):
    """Technik T6: eine Erstattung vor ihrer Zahlung und eine Zahlung, die sich nicht buchen liess, antworten 500 –
    der Dienst stellt noch einmal zu, dann ist beides genau einmal gebucht. Fremdes bleibt 200."""
    paper, voucher, _ = _sent_invoice(db, staff)

    def post(payload):
        raw, sig = karte._signed(payload)
        r = http.post("/api/v1/payments/webhook", content=raw, headers={"Stripe-Signature": sig})
        return r.status_code, r.json()["status"]
    back = _refunded(refunds=[_re()])
    assert post(back) == (200, "unknown")                                 # nennt keinen Beleg von uns
    back["data"]["object"]["metadata"] = {"company": str(voucher.company_object_id), "voucher": str(voucher.id)}
    assert post(back) == (500, "unbooked")
    with monkeypatch.context() as broken:
        broken.setattr(payments, "record", lambda *a, **k: (_ for _ in ()).throw(Invalid("Bücher zu.")))
        assert post(_completed(voucher, paper)) == (500, "unbooked")
    assert post(_completed(voucher, paper)) == (200, "booked")
    assert post(back) == (200, "booked") and post(back) == (200, "known")
    assert payments.balance_of(db, voucher).refunded == D("1037.76")


# ---------------------------------------------------------------------------
# E3 – die Zahlungsbestätigung nach einer Kartenzahlung
# ---------------------------------------------------------------------------

def _thanks(db, paper):
    return db.query(Message).filter(Message.subject == f"Zahlung erhalten – Rechnung {paper.object_id:09d}").all()


def test_a_card_payment_is_confirmed_exactly_once(db, staff, ready):
    """Neu gebucht → eine Mail an die Partei (Betrag, Rechnung, Auftrag, Datum ausgeschrieben, Knopf zur
    Rechnung), unterschrieben von der Gesellschaft; die zweite Zustellung (``known``) schreibt keine."""
    paper, voucher, _ = _sent_invoice(db, staff)
    assert _hook(db, _completed(voucher, paper)) == "booked"
    [mail] = _thanks(db, paper)
    to = db.query(MessageParty.object_id).filter(MessageParty.message_id == mail.id,
                                                 MessageParty.role == "to").scalar()
    assert to == voucher.party_object_id and mail.created_by is None
    assert "CHF 1'037.76" in mail.body and clock.written(clock.today()) in mail.body
    assert f"{paper.object_id:09d}" in mail.body and "Rechnung ansehen" in (mail.html or "")
    assert _hook(db, _completed(voucher, paper)) == "known"
    assert len(_thanks(db, paper)) == 1


def test_no_confirmation_without_a_mailbox_or_for_a_bank_payment(db, staff, ready):
    """Gegenprobe: ohne verbundenes Postfach keine Bestätigung (sie ginge nie hinaus) – die Zahlung ist trotzdem
    gebucht; eine Zahlung von Hand schreibt keine."""
    from app.models import Mailbox
    paper, voucher, _ = _sent_invoice(db, staff)
    payments.record(db, staff, voucher, day=clock.today(), amount=D("10.00"), method="bank")
    assert _thanks(db, paper) == []
    for box in db.query(Mailbox).all():
        box.is_active = False
    db.flush()
    assert _hook(db, _completed(voucher, paper)) == "booked"
    assert _thanks(db, paper) == []


# ---------------------------------------------------------------------------
# E4 – Quittung senden
# ---------------------------------------------------------------------------

def test_the_receipt_goes_out_in_an_ordinary_mail(db, staff):
    """Die Quittung einer Vorauszahlung ist ein gewöhnliches Dokument: eine Mail an die Partei trägt sie
    («Betrifft», Link); so öffnet «Quittung senden» die Eingabe."""
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line())
    voucher = beleg.voucher_of(db, order)
    paid = payments.record(db, staff, voucher, day=clock.today(), amount=D("100.00"), method="bank")
    receipt = db.get(Document, paid.document_id)
    assert receipt is not None and receipt.art == payments.RECEIPT_ART
    msg = communication.create(db, MessageIn(
        channel=_channel(db, staff), to=[order.party_object_id], subject="Quittung",
        body="Anbei die Quittung.", documents=[receipt.object_id]), staff)
    about = {p.object_id for p in db.query(MessageParty).filter(MessageParty.message_id == msg.id,
                                                               MessageParty.role == "about")}
    assert receipt.object_id in about


# ---------------------------------------------------------------------------
# R1 Punkt 8 – «Bestätigung senden» an jeder Zahlung und Rückzahlung (Inhaber 20.12.2026)
# ---------------------------------------------------------------------------

def _confirms(db, about: str) -> list[Message]:
    return db.query(Message).filter(Message.subject.like(f"% – {about}")).order_by(Message.id).all()


def test_a_payment_is_confirmed_once_then_only_again(db, staff):
    """Eine Zahlung von Hand → «Bestätigung senden»: genau eine Mail des Hauses, Betreff «Zahlung erhalten –
    Rechnung <Nr>», kein Papier, keine Steuer, kein Wort «Quittung». Ein zweites Mal 409 ``confirmed``; mit
    «Neu senden» (``again``) geht es. Die Zeile sagt ``confirmed_at`` (dann heisst der Knopf «Neu senden») und ``can_confirm``."""
    paper, voucher, _ = _sent_invoice(db, staff)
    event = payments.record(db, staff, voucher, day=clock.today(), amount=D("1037.76"), method="bank")
    row = {e["id"]: e for e in payments.events_out(db, voucher, staff)}[event.id]
    assert row["can_confirm"] and row["confirmed_at"] is None
    payments.confirm(db, staff, event)
    nr = f"{paper.object_id:09d}"
    [mail] = _confirms(db, f"Rechnung {nr}")
    assert mail.subject == f"Zahlung erhalten – Rechnung {nr}"
    assert "CHF 1'037.76" in mail.body and nr in mail.body
    for word in ("MWST", "Quittung", "8.1"):
        assert word not in mail.body and word not in (mail.html or "")
    row = {e["id"]: e for e in payments.events_out(db, voucher, staff)}[event.id]
    assert row["confirmed_at"] is not None and row["can_confirm"]       # der Knopf heisst nun «Neu senden»
    with pytest.raises(Conflict) as e:
        payments.confirm(db, staff, event)
    assert e.value.code == "confirmed"
    payments.confirm(db, staff, event, again=True)
    assert len(_confirms(db, f"Rechnung {nr}")) == 2


def test_a_refund_is_confirmed_and_a_reversed_payment_is_not(db, staff):
    """Eine Rückzahlung bekommt ihre Bestätigung («Rückzahlung – Auftrag <Nr>»); eine Gegenbuchung und die
    gegengebuchte Zahlung nicht (Gegenprobe)."""
    paper, voucher, _ = _sent_invoice(db, staff)
    payments.record(db, staff, voucher, day=clock.today(), amount=D("1037.76"), method="bank")
    extra = payments.record(db, staff, voucher, day=clock.today(), amount=D("100.00"), method="bank")
    back = payments.refund(db, staff, voucher, day=clock.today(), amount=D("100.00"), method="bank")
    assert payments.confirm_problem(db, back) is None
    payments.confirm(db, staff, back)
    order = payments.place_of(db, voucher)
    [mail] = _confirms(db, f"Auftrag {order:09d}")
    assert mail.subject.startswith("Rückzahlung") and "CHF 100.00" in mail.body and "MWST" not in mail.body
    wrong = payments.record(db, staff, voucher, day=clock.today(), amount=D("5.00"), method="bank")
    gone = payments.reverse(db, staff, wrong.id, reason="Falsch erfasst")
    assert payments.confirm_problem(db, gone) and payments.confirm_problem(db, wrong)
    assert payments.confirm_problem(db, extra) is None


def test_no_confirmation_without_a_mailbox(db, staff):
    """Ohne verbundenes Postfach gibt es keinen Weg hinaus – der Knopf sagt es, das Tor weist ab."""
    from app.models import Mailbox
    paper, voucher, _ = _sent_invoice(db, staff)
    event = payments.record(db, staff, voucher, day=clock.today(), amount=D("1037.76"), method="bank")
    for box in db.query(Mailbox):
        box.is_active = False
    db.flush()
    assert "Postfach" in payments.confirm_problem(db, event)
    with pytest.raises(Conflict):
        payments.confirm(db, staff, event)


def test_the_confirm_route(db, staff, http):
    """``POST …/money/events/{id}/confirm`` antwortet mit dem Abschnitt «Geld»; das zweite Mal 409."""
    from app.core.auth import get_current_user
    from app.main import app
    paper, voucher, _ = _sent_invoice(db, staff)
    event = payments.record(db, staff, voucher, day=clock.today(), amount=D("1037.76"), method="bank")
    app.dependency_overrides[get_current_user] = lambda: staff
    r = http.post(f"/api/v1/erp/money/events/{event.id}/confirm", json={})
    assert r.status_code == 200, r.text
    row = [e for e in r.json()["events"] if e["id"] == event.id][0]
    assert row["confirmed_at"] and row["can_confirm"]
    r = http.post(f"/api/v1/erp/money/events/{event.id}/confirm", json={})
    assert r.status_code == 409 and r.json()["code"] == "confirmed"
    assert http.post(f"/api/v1/erp/money/events/{event.id}/confirm", json={"again": True}).status_code == 200
    app.dependency_overrides.pop(get_current_user, None)
