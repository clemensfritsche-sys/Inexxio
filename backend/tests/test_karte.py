"""►►► **Online mit Karte (E3)** – die Bezahlseite auf ``/dokument`` und die Buchung durch den Webhook
(Soll ``docs/konzept/neubau/e3-geld-herein.md`` «Online mit Karte»; ``services/stripe_pay``). ◄◄◄

Nie ins Netz: die Bezahlung ist ersetzt (``stripe.checkout.Session.create`` · ``retrieve``), der Webhook trägt eine
echte Signatur mit einem Test-Geheimnis. Je Regel ein Test und eine Gegenprobe."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core import clock
from app.core.actor import act
from app.core.auth import maybe_user
from app.core.config import get_settings
from app.core.database import get_db
from app.domain.errors import Conflict, Invalid
from app.main import app
from app.models import Document, MailLink, MoneyEvent, UserProfile
from app.schemas.communication import MessageIn
from app.services import communication, payments, stripe_pay
from app.services import money as beleg
from tests.factories import document, house, new_person
from tests.runner import session
from tests.test_geld import _channel, line, make_order

D = Decimal
SECRET = "whsec_test_karte"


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
    who = new_person(db, "admin", first_name="Rita", last_name="Beispiel")
    act(db, "person", who.object_id, "test")
    return who


@pytest.fixture
def ready(monkeypatch):
    """Ein Zahlungsdienst mit Test-Schlüsseln – und eine Bezahlseite, die nie ins Netz geht."""
    s = get_settings()
    monkeypatch.setattr(s, "stripe_secret_key", "sk_test_x")
    monkeypatch.setattr(s, "stripe_publishable_key", "pk_test_x")
    monkeypatch.setattr(s, "stripe_webhook_secret", SECRET)
    made = _Made()
    sessions = made.sessions

    def create(**kw):
        made.append(kw)
        sessions["cs_test_1"] = {"id": "cs_test_1", "client_reference_id": kw["client_reference_id"],
                                 "status": "open", "payment_status": "unpaid"}
        return {"id": "cs_test_1", "client_secret": "cs_test_1_secret_x"}

    def expire(sid, **_kw):
        made.closed.append(sid)
        if sessions[sid]["status"] != "open":
            raise stripe.error.InvalidRequestError("not open", "id")
        sessions[sid]["status"] = "expired"

    def retrieve(sid, **_kw):
        made.append({"retrieve": sid})
        return sessions[sid]
    import stripe
    monkeypatch.setattr(stripe.checkout.Session, "create", staticmethod(create))
    monkeypatch.setattr(stripe.checkout.Session, "retrieve", staticmethod(retrieve))
    monkeypatch.setattr(stripe.checkout.Session, "expire", staticmethod(expire))
    return made


class _Made(list):
    """Die Aufrufe beim nachgebildeten Dienst – dazu seine Bezahlungen (``sessions``)."""

    def __init__(self):
        super().__init__()
        self.sessions: dict[str, dict] = {}
        self.closed: list[str] = []


@pytest.fixture
def http(db, monkeypatch):
    monkeypatch.setattr(db, "commit", db.flush)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[maybe_user] = lambda: None
    yield TestClient(app)
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(maybe_user, None)


def _sent_invoice(db, staff):
    """Eine Rechnung, per Mail gestellt – ihr Papier, ihr Beleg und der Link der Mail."""
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line(quantity="3", price="320.00"))   # 1037.76
    msg = communication.create(db, MessageIn(
        channel=_channel(db, staff), to=[order.party_object_id], subject="Rechnung",
        body="Anbei die Rechnung.", invoice={"order": order.object_id}), staff)
    voucher = beleg.voucher_of(db, order)
    [event] = beleg.issued(db, voucher)
    paper = db.get(Document, event.document_id)
    token = db.query(MailLink).filter(MailLink.message_id == msg.id).one().token
    return paper, voucher, token


def _signed(payload: dict) -> tuple[bytes, str]:
    raw = json.dumps(payload).encode()
    t = int(time.time())
    sig = hmac.new(SECRET.encode(), f"{t}.".encode() + raw, hashlib.sha256).hexdigest()
    return raw, f"t={t},v1={sig}"


def _completed(voucher, paper, *, paid="paid", amount=103776, pi="pi_test_1", **meta) -> dict:
    data = {"company": str(voucher.company_object_id), "voucher": str(voucher.id),
            "invoice": f"{paper.object_id:09d}", **meta}
    return {"id": "evt_1", "object": "event", "type": "checkout.session.completed",
            "data": {"object": {"id": "cs_test_1", "object": "checkout.session",
                                "payment_status": paid, "amount_total": amount, "currency": "chf",
                                "payment_intent": pi, "metadata": data}}}


def _hook(db, payload: dict) -> str:
    raw, sig = _signed(payload)
    return stripe_pay.handle_webhook(db, raw=raw, signature=sig)


# ---------------------------------------------------------------------------
# Der Knopf und die Bezahlseite
# ---------------------------------------------------------------------------

def test_the_page_offers_pay_for_an_open_invoice_only(db, staff, ready, http):
    """``pay`` steht an einer offenen Rechnung (offen, CHF); Gegenproben: ohne Zahlungsdienst,
    bezahlt, und an einem Dokument, das keine Rechnung ist, steht es nicht."""
    paper, voucher, token = _sent_invoice(db, staff)
    page = http.get(f"/api/v1/public/document/{token}").json()
    [doc] = [d for d in page["documents"] if d["object_id"] == paper.object_id]
    assert doc["pay"] == {"open": "1037.76", "currency": "CHF"}
    other = document(db, raw=b"kein Rechnungspapier", name="Plan")
    assert stripe_pay.offer(db, other) is None
    assert "keine Rechnung" in stripe_pay.pay_problem(db, other)
    get_settings().stripe_secret_key = ""
    assert stripe_pay.offer(db, paper) is None and "nicht eingerichtet" in stripe_pay.pay_problem(db, paper)
    get_settings().stripe_secret_key = "sk_test_x"
    payments.record(db, staff, voucher, day=clock.today(), amount=D("1037.76"), method="bank")
    page = http.get(f"/api/v1/public/document/{token}").json()
    [doc] = [d for d in page["documents"] if d["object_id"] == paper.object_id]
    assert doc["pay"] is None


def test_pay_opens_an_embedded_checkout_over_the_open_amount(db, staff, ready, http):
    """Das Zahlfeld auf unserer Seite (``embedded_page``): CHF, offener Betrag in Rappen, eine Zeile
    «Rechnung <Nr>», Metadaten, keine Umrechnung durch den Dienst, Sprache der Seite, E-Mail der Partei,
    zurück auf die Seite des Links mit der Kennung; nichts gebucht. Gegenprobe: bezahlt → 409 mit Satz,
    kein Aufruf."""
    paper, voucher, token = _sent_invoice(db, staff)
    nr = f"{paper.object_id:09d}"
    r = http.post(f"/api/v1/public/document/{token}/{paper.object_id}/pay", json={"lang": "fr"})
    assert r.status_code == 200, r.text
    assert r.json() == {"client_secret": "cs_test_1_secret_x", "publishable_key": "pk_test_x"}
    [kw] = ready
    item = kw["line_items"][0]["price_data"]
    assert (kw["mode"], kw["ui_mode"], item["currency"], item["unit_amount"]) == (
        "payment", "embedded_page", "chf", 103776)
    assert item["product_data"]["name"] == f"Rechnung {nr}"
    assert kw["metadata"] == {"company": str(voucher.company_object_id), "voucher": str(voucher.id),
                              "invoice": nr}
    assert kw["adaptive_pricing"] == {"enabled": False} and kw["locale"] == "fr"
    assert "success_url" not in kw and "cancel_url" not in kw
    assert kw["return_url"].endswith(f"/dokument?t={token}&lang=fr&bezahlt={nr}&sitzung={{CHECKOUT_SESSION_ID}}")
    party = db.query(UserProfile).filter(UserProfile.object_id == voucher.party_object_id).one()
    assert kw["customer_email"] == party.email
    for asked in ("billing_address_collection", "phone_number_collection", "allow_promotion_codes",
                  "payment_method_types"):
        assert asked not in kw
    assert payments.balance_of(db, voucher).state == "open"
    payments.record(db, staff, voucher, day=clock.today(), amount=D("1037.76"), method="bank")
    r = http.post(f"/api/v1/public/document/{token}/{paper.object_id}/pay")
    assert r.status_code == 409 and r.json()["code"] == "not_payable" and "beglichen" in r.json()["detail"]
    assert len(ready) == 1


def test_the_field_is_open_for_half_an_hour_and_only_once(db, staff, ready, http, monkeypatch):
    """Das Zahlfeld läuft nach 30 Minuten ab (eine Minute Luft: der Dienst weist weniger als 30 ab); ein neues schliesst das
    frühere derselben Rechnung, nie das einer anderen. Ist das frühere schon bezahlt, kommt das neue trotzdem."""
    paper, voucher, token = _sent_invoice(db, staff)
    url = f"/api/v1/public/document/{token}/{paper.object_id}/pay"
    now = int(clock.utcnow().timestamp())
    assert http.post(url).status_code == 200
    assert 30 * 60 < ready[0]["expires_at"] - now <= 32 * 60 and ready.closed == []
    assert http.post(url).status_code == 200
    assert ready.closed == ["cs_test_1"]
    ready.sessions["cs_test_1"]["status"] = "complete"
    assert http.post(url).json()["client_secret"] and len(ready.closed) == 2
    other, _voucher, elsewhere = _sent_invoice(db, staff)
    assert http.post(f"/api/v1/public/document/{elsewhere}/{other.object_id}/pay").status_code == 200
    assert len(ready.closed) == 2


def test_without_language_it_speaks_german(db, staff, ready, http):
    """Ohne Sprache (oder eine unbekannte) spricht das Zahlfeld Deutsch, und die Rückkehr trägt kein ``lang``."""
    paper, _voucher, token = _sent_invoice(db, staff)
    assert http.post(f"/api/v1/public/document/{token}/{paper.object_id}/pay").status_code == 200
    [kw] = ready
    assert kw["locale"] == "de" and "&lang=" not in kw["return_url"]
    r = http.post(f"/api/v1/public/document/{token}/{paper.object_id}/pay", json={"lang": "es"})
    assert r.status_code == 422 and len(ready) == 1


def test_the_return_reads_the_state_and_books_nothing(db, staff, ready, http):
    """Nach der Rückkehr: der Stand beim Dienst – offen, abgeschlossen und bezahlt, abgeschlossen und
    unterwegs; **nichts gebucht** (das tut nur der Webhook). Gegenproben: eine fremde Kennung → 404, eine
    Kennung einer anderen Rechnung → 404, beide ohne Buchung."""
    paper, voucher, token = _sent_invoice(db, staff)
    http.post(f"/api/v1/public/document/{token}/{paper.object_id}/pay")
    sessions = ready.sessions
    url = f"/api/v1/public/document/{token}/{paper.object_id}/pay/cs_test_1"
    before = db.query(MoneyEvent).count()
    assert http.get(url).json() == {"state": "open"}
    sessions["cs_test_1"].update(status="complete", payment_status="paid")
    assert http.get(url).json() == {"state": "paid"}
    sessions["cs_test_1"].update(payment_status="unpaid")
    assert http.get(url).json() == {"state": "pending"}
    assert db.query(MoneyEvent).count() == before
    assert payments.balance_of(db, voucher).state == "open"
    asked = len(ready)
    r = http.get(f"/api/v1/public/document/{token}/{paper.object_id}/pay/pi_evil")
    assert r.status_code == 404 and len(ready) == asked
    sessions["cs_test_2"] = {"id": "cs_test_2", "client_reference_id": "999999999", "status": "complete",
                             "payment_status": "paid"}
    r = http.get(f"/api/v1/public/document/{token}/{paper.object_id}/pay/cs_test_2")
    assert r.status_code == 404
    assert db.query(MoneyEvent).count() == before


def test_pay_is_refused_without_service_and_for_a_foreign_document(db, staff, ready, http):
    """Ohne Zahlungsdienst kein Bezahlen; ein Dokument, das der Link nicht nennt: 404."""
    paper, _voucher, token = _sent_invoice(db, staff)
    get_settings().stripe_publishable_key = ""
    with pytest.raises(Conflict) as e:
        stripe_pay.checkout(db, paper, back="https://x/dokument?t=1")
    assert "nicht eingerichtet" in e.value.detail
    other = document(db, raw=b"fremd", name="Fremd")
    r = http.post(f"/api/v1/public/document/{token}/{other.object_id}/pay")
    assert r.status_code == 404
    assert ready == []


# ---------------------------------------------------------------------------
# Der Webhook bucht – genau einmal
# ---------------------------------------------------------------------------

def test_a_paid_session_is_booked_once(db, staff, ready):
    """Bezahlt → eine Zahlung ``online`` ohne Person, Referenz = Kennung der Zahlung, heute; dieselbe
    Meldung noch einmal bucht nichts."""
    paper, voucher, _ = _sent_invoice(db, staff)
    assert _hook(db, _completed(voucher, paper)) == "booked"
    ev = db.query(MoneyEvent).filter(MoneyEvent.reference == "pi_test_1").one()
    assert (ev.kind, ev.method, ev.created_by, ev.doc_date) == ("payment", "online", None, clock.today())
    assert payments.balance_of(db, voucher).state == "settled"
    assert _hook(db, _completed(voucher, paper)) == "known"
    assert db.query(MoneyEvent).filter(MoneyEvent.reference == "pi_test_1").count() == 1


def test_unpaid_foreign_and_mismatched_sessions_book_nothing(db, staff, ready):
    """Unbezahlt, ein anderes Ereignis, Metadaten, die nicht zusammenpassen: nichts gebucht."""
    paper, voucher, _ = _sent_invoice(db, staff)
    before = db.query(MoneyEvent).count()
    assert _hook(db, _completed(voucher, paper, paid="unpaid")) == "unpaid"
    assert _hook(db, {"id": "evt_2", "type": "payment_intent.succeeded", "data": {"object": {}}}) == "ignored"
    assert _hook(db, _completed(voucher, paper, company="1")) == "unknown"
    assert _hook(db, _completed(voucher, paper, invoice="999999999")) == "unknown"
    assert db.query(MoneyEvent).count() == before


def test_the_signature_is_checked(db, staff, ready, http):
    """Eine falsche Signatur → 400, nichts gebucht; die richtige über die Route → 200 «booked»."""
    paper, voucher, _ = _sent_invoice(db, staff)
    raw, sig = _signed(_completed(voucher, paper))
    with pytest.raises(Invalid):
        stripe_pay.handle_webhook(db, raw=raw, signature=sig.replace("v1=", "v1=0"))
    r = http.post("/api/v1/payments/webhook", content=raw.replace(b"103776", b"999999"),
                  headers={"Stripe-Signature": sig})
    assert r.status_code == 400
    r = http.post("/api/v1/payments/webhook", content=raw, headers={"Stripe-Signature": sig})
    assert r.status_code == 200 and r.json() == {"status": "booked"}
    r = http.post("/api/v1/payments/webhook", content=raw, headers={"Stripe-Signature": sig})
    assert r.json() == {"status": "known"}


def test_a_payment_confirmed_later_is_booked_once(db, staff, ready):
    """Eine Zahlart, die erst später bestätigt: zuerst ``completed`` unbezahlt (nichts gebucht), dann
    ``async_payment_succeeded`` bezahlt → gebucht, eine zweite Zustellung bucht nichts."""
    paper, voucher, _ = _sent_invoice(db, staff)
    assert _hook(db, _completed(voucher, paper, paid="unpaid")) == "unpaid"
    later = _completed(voucher, paper)
    later["type"] = "checkout.session.async_payment_succeeded"
    assert _hook(db, later) == "booked"
    assert _hook(db, later) == "known"
    assert db.query(MoneyEvent).filter(MoneyEvent.reference == "pi_test_1").count() == 1


# ---------------------------------------------------------------------------
# E5a: erstattet im Zahlungsdienst – das ERP bucht die Rückzahlung selbst (Z2)
# ---------------------------------------------------------------------------

def _refunded(*, pi="pi_test_1", refunds=None, embedded=True) -> dict:
    charge = {"id": "ch_test_1", "object": "charge", "payment_intent": pi, "currency": "chf",
              "amount_refunded": sum(r["amount"] for r in refunds or [])}
    if embedded:
        charge["refunds"] = {"object": "list", "data": refunds or []}
    return {"id": "evt_r1", "object": "event", "type": "charge.refunded", "data": {"object": charge}}


def _re(rid="re_test_1", amount=103776, status="succeeded", pi="pi_test_1") -> dict:
    return {"id": rid, "object": "refund", "amount": amount, "currency": "chf", "status": status,
            "payment_intent": pi, "charge": "ch_test_1"}


def test_a_card_refund_is_booked_once_by_the_webhook(db, staff, ready):
    """Z2: ``charge.refunded`` bucht je gelungene Erstattung eine Rückzahlung (Weg ``online``, Referenz =
    Kennung der Erstattung, Empfänger der Zahler) – zweimal zugestellt: eine. Eine Erstattung, die noch
    nicht gelungen ist, bucht nichts; gelingt sie später (``charge.refund.updated``), genau einmal.
    Gegenprobe: eine Erstattung zu einer unbekannten Zahlung bucht nichts und meldet sich."""
    paper, voucher, _ = _sent_invoice(db, staff)
    assert _hook(db, _completed(voucher, paper)) == "booked"
    assert payments.balance_of(db, voucher).state == "settled"
    event = _refunded(refunds=[_re(amount=50000), _re("re_test_2", amount=10000, status="pending")])
    assert _hook(db, event) == "booked"
    assert _hook(db, event) == "known"
    [refund] = db.query(MoneyEvent).filter(MoneyEvent.kind == "refund").all()
    assert refund.method == "online" and refund.reference == "re_test_1"
    assert refund.payer_object_id == voucher.party_object_id
    b = payments.balance_of(db, voucher)
    assert b.open == D("500.00") and b.refunded == D("500.00")
    later = {"id": "evt_r2", "object": "event", "type": "charge.refund.updated",
             "data": {"object": _re("re_test_2", amount=10000)}}
    assert _hook(db, later) == "booked"
    assert _hook(db, later) == "known"
    assert db.query(MoneyEvent).filter(MoneyEvent.kind == "refund").count() == 2
    assert _hook(db, _refunded(pi="pi_unknown", refunds=[_re("re_x", pi="pi_unknown")])) == "unknown"
    assert db.query(MoneyEvent).filter(MoneyEvent.reference == "re_x").count() == 0


def test_a_card_refund_reads_the_refunds_when_the_event_lacks_them(db, staff, ready, monkeypatch):
    """Neuere Fassungen der Schnittstelle schicken die Erstattungen nicht mit – sie werden beim Dienst
    gelesen (nachgebildet). Gegenprobe: ohne Erstattung wird nichts gebucht."""
    import stripe

    paper, voucher, _ = _sent_invoice(db, staff)
    _hook(db, _completed(voucher, paper))

    class _List:
        def __init__(self, data):
            self.data = data

        def auto_paging_iter(self):
            return iter(self.data)
    found: list[dict] = []
    monkeypatch.setattr(stripe.Refund, "list", staticmethod(lambda **kw: _List(found)))
    assert _hook(db, _refunded(embedded=False)) == "ignored"
    found.append(_re())
    assert _hook(db, _refunded(embedded=False)) == "booked"
    assert payments.balance_of(db, voucher).open == D("1037.76")


def test_a_card_payment_is_never_refunded_by_hand(db, staff, ready):
    """Von Hand gibt es ``online`` nie – auch nicht bei der Rückzahlung. Solange die Überzahlung nicht grösser
    ist als, was online kam und nicht erstattet ist, erstattet der Zahlungsdienst (Z2, Befund der Prüfung): kein
    «Rückzahlung erfassen», nur der Satz; sonst ginge dasselbe Geld zweimal hinaus. Gegenprobe: was darüber
    hinaus zu viel kam, geht von Hand – genau das."""
    paper, voucher, _ = _sent_invoice(db, staff)
    _hook(db, _completed(voucher, paper, amount=10000))                       # 100.00 online
    payments.record(db, staff, voucher, day=clock.today(), amount=D("1037.76"), method="bank")
    with pytest.raises(Invalid) as e:
        payments.refund(db, staff, voucher, day=clock.today(), amount=D("100.00"), method="online")
    assert e.value.field == "method"
    view = payments.view(db, voucher, staff)
    assert not view["may_refund"] and view["refund_amount"] is None
    assert view["refund_note"].endswith(f"100.00 kam online mit Karte – {payments.ONLINE_REFUND}")
    with pytest.raises(Conflict) as e:
        payments.refund(db, staff, voucher, day=clock.today(), amount=D("100.00"), method="bank")
    assert e.value.code == "refund" and payments.ONLINE_REFUND in e.value.detail
    payments.record(db, staff, voucher, day=clock.today(), amount=D("50.00"), method="bank")
    view = payments.view(db, voucher, staff)
    assert view["may_refund"] and view["refund_amount"] == "50.00" and view["refund_note"]
    with pytest.raises(Conflict):
        payments.refund(db, staff, voucher, day=clock.today(), amount=D("50.05"), method="bank")
    payments.refund(db, staff, voucher, day=clock.today(), amount=D("50.00"), method="bank")
    assert not payments.view(db, voucher, staff)["may_refund"]


def test_a_failed_card_refund_that_was_booked_is_undone_once(db, staff, ready, monkeypatch):
    """►► Meldet der Dienst eine schon gebuchte Erstattung danach ``failed``, ist das Geld nicht draussen: eine
    Gegenbuchung, genau einmal, gleich unter welchem Namen das Ereignis kommt; der Rest ist wieder erstattbar und die Meldung
    geht einmal hinaus. ◄◄ Bug-Form: gebucht blieb «zurückbezahlt», das Geld war da, niemand sah es. Gegenprobe: eine nie
    gebuchte, die scheitert, bleibt still (``pending``)."""
    from app.core import report
    said: list[str] = []
    monkeypatch.setattr(report, "error", lambda message, **facts: said.append(message))
    paper, voucher, _ = _sent_invoice(db, staff)
    _hook(db, _completed(voucher, paper))
    before = payments.balance_of(db, voucher), payments.online_left(db, voucher)
    assert _hook(db, _refunded(refunds=[_re(amount=50000)])) == "booked"
    assert payments.online_left(db, voucher) == before[1] - D("500.00")
    for n, kind in enumerate(("refund.failed", "refund.updated", "charge.refund.updated")):
        failed = {"id": f"evt_r3{n}", "object": "event", "type": kind, "data": {"object": _re(amount=50000, status="failed")}}
        assert _hook(db, failed) == "failed"
    assert (payments.balance_of(db, voucher), payments.online_left(db, voucher)) == before
    assert db.query(MoneyEvent).filter(MoneyEvent.kind == "offset").count() == 1
    assert len(said) == 1 and "re_test_1" in said[0] and "failed" in said[0]
    assert payments.card_refunded(db, voucher) == {}
    never = {"id": "evt_r4", "object": "event", "type": "refund.updated",
             "data": {"object": _re("re_never", amount=100, status="canceled")}}
    assert _hook(db, never) == "pending" and len(said) == 1


def test_a_disputed_card_payment_reports_itself_and_books_nothing(db, staff, ready, monkeypatch):
    """►► Eine Anfechtung geht als Fehlermeldung hinaus (Auftrag, Betrag, Frist) und bucht nichts. ◄◄ Bug-Form: sie
    war «ignored», das Geld weg und niemand wusste es. Gegenprobe: eine fremde Zahlung meldet sich auch, ohne Auftrag."""
    from app.services import objects
    said: list[str] = []
    monkeypatch.setattr(stripe_pay.report, "error", lambda msg, **_: said.append(msg))
    paper, voucher, _ = _sent_invoice(db, staff)
    _hook(db, _completed(voucher, paper))
    before = db.query(MoneyEvent).count()

    def event(kind, pi="pi_test_1", **more):
        return {"id": "evt_d", "object": "event", "type": f"charge.dispute.{kind}", "data": {"object": {
            "id": "dp_1", "object": "dispute", "amount": 103776, "currency": "chf", "payment_intent": pi, **more}}}

    assert _hook(db, event("created", evidence_details={"due_by": 1799150400})) == "reported"   # 5.1.2027
    assert objects.obj_nr(payments.place_of(db, voucher)) in said[-1]
    assert "1037.76" in said[-1].replace("'", "").replace("’", "") and "2027" in said[-1]
    assert _hook(db, event("closed", status="lost")) == "reported" and "verloren" in said[-1]
    assert _hook(db, event("closed", status="won")) == "reported" and "gewonnen" in said[-1]
    assert _hook(db, event("created", pi="pi_fremd")) == "reported" and "unbekannter Auftrag" in said[-1]
    assert db.query(MoneyEvent).count() == before
