"""►►► **Online mit Karte (E3)** – die Bezahlseite auf ``/dokument`` und die Buchung durch den Webhook
(Soll ``docs/konzept/neubau/e3-geld-herein.md`` «Online mit Karte»; ``services/stripe_pay``). ◄◄◄

Nie ins Netz: die Bezahlseite ist ersetzt (``stripe.checkout.Session.create``), der Webhook trägt eine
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
from app.models import Document, MailLink, MoneyEvent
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
    who = new_person(db, "admin", first_name="Clemens", last_name="Fritsche")
    act(db, "person", who.object_id, "test")
    return who


@pytest.fixture
def ready(monkeypatch):
    """Ein Zahlungsdienst mit Test-Schlüsseln – und eine Bezahlseite, die nie ins Netz geht."""
    s = get_settings()
    monkeypatch.setattr(s, "stripe_secret_key", "sk_test_x")
    monkeypatch.setattr(s, "stripe_publishable_key", "pk_test_x")
    monkeypatch.setattr(s, "stripe_webhook_secret", SECRET)
    made: list[dict] = []

    def create(**kw):
        made.append(kw)
        return {"id": "cs_test_1", "url": "https://checkout.stripe.com/c/pay/cs_test_1"}
    import stripe
    monkeypatch.setattr(stripe.checkout.Session, "create", staticmethod(create))
    return made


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


def test_pay_opens_a_checkout_over_the_open_amount(db, staff, ready, http):
    """Die Bezahlseite: CHF, offener Betrag in Rappen, eine Zeile «Rechnung <Nr>», Metadaten, zurück
    auf die Seite des Links; nichts gebucht. Gegenprobe: bezahlt → 409 mit Satz, kein Aufruf."""
    paper, voucher, token = _sent_invoice(db, staff)
    nr = f"{paper.object_id:09d}"
    r = http.post(f"/api/v1/public/document/{token}/{paper.object_id}/pay")
    assert r.status_code == 200, r.text
    assert r.json() == {"url": "https://checkout.stripe.com/c/pay/cs_test_1"}
    [kw] = ready
    item = kw["line_items"][0]["price_data"]
    assert (kw["mode"], item["currency"], item["unit_amount"]) == ("payment", "chf", 103776)
    assert item["product_data"]["name"] == f"Rechnung {nr}"
    assert kw["metadata"] == {"company": str(voucher.company_object_id), "voucher": str(voucher.id),
                              "invoice": nr}
    assert f"/dokument?t={token}" in kw["success_url"] and kw["cancel_url"].endswith(f"t={token}")
    assert payments.balance_of(db, voucher).state == "open"
    payments.record(db, staff, voucher, day=clock.today(), amount=D("1037.76"), method="bank")
    r = http.post(f"/api/v1/public/document/{token}/{paper.object_id}/pay")
    assert r.status_code == 409 and r.json()["code"] == "not_payable" and "beglichen" in r.json()["detail"]
    assert len(ready) == 1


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
