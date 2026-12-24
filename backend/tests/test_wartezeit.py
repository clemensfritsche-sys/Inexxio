"""►►► **Ein Dienst, der schweigt, hält das ERP nicht auf.** ◄◄◄ Ein Server nimmt an und antwortet nie: der Speicher
gibt nach rund 10 Sekunden auf (die Datei bleibt in der Datenbank), Stripe nach rund einer halben Minute mit «vielleicht
doch» (``UNSURE``), nie als Abweisung. Bug-Form: 121 und 242 Sekunden, solange hielt die Handlung die Sperre der
Gesellschaft. Gemessen wird mit kleineren Zahlen, damit der Test kurz bleibt; die echten prüft der letzte Test."""

import socket
import threading
import time

import pytest

from app.domain.errors import Conflict, Unavailable
from app.models import Attachment
from app.services import attachments, stripe_pay


@pytest.fixture
def silent():
    """Ein Server, der jede Verbindung annimmt und nie antwortet."""
    server = socket.create_server(("127.0.0.1", 0))
    held, stop = [], threading.Event()

    def accept():
        while not stop.is_set():
            try:
                held.append(server.accept()[0])
            except OSError:
                return
    threading.Thread(target=accept, daemon=True).start()
    yield f"http://127.0.0.1:{server.getsockname()[1]}"
    stop.set()
    server.close()
    for one in held:
        one.close()


@pytest.fixture
def bucket(silent, monkeypatch):
    from google.auth.credentials import AnonymousCredentials
    from google.cloud import storage
    client = storage.Client(project="p", credentials=AnonymousCredentials(), client_options={"api_endpoint": silent})
    monkeypatch.setattr(attachments, "bucket", lambda: client.bucket("b"))
    monkeypatch.setattr(attachments, "_PATIENCE", 1)


def test_a_silent_store_keeps_the_file_in_the_row(db, bucket):
    begun = time.monotonic()
    att = attachments.store_raw(db, b"abc", "a.txt", "text/plain")
    assert att.data == b"abc" and time.monotonic() - begun < 5


def test_reading_from_a_silent_store_says_so(bucket):
    begun = time.monotonic()
    with pytest.raises(Unavailable):
        attachments.bytes_of(Attachment(token="t", mime="text/plain", data=None))
    assert time.monotonic() - begun < 5


def test_a_silent_payment_service_is_an_open_question(silent, monkeypatch):
    import stripe
    monkeypatch.setattr(stripe_pay, "payment_service_ready", lambda: True)
    monkeypatch.setattr(stripe_pay, "PATIENCE", 1)
    for name, value in (("default_http_client", None), ("api_base", silent), ("api_key", "sk_test_x"),
                        ("max_network_retries", stripe.max_network_retries)):
        monkeypatch.setattr(stripe, name, value)
    api, begun = stripe_pay._api(), time.monotonic()
    api.api_key = "sk_test_x"
    with pytest.raises(Conflict) as said, stripe_pay._speaking("Erstattungen lesen"):
        api.Refund.list(limit=1)
    assert said.value.code == stripe_pay.UNSURE and time.monotonic() - begun < 8


def test_the_real_limits_stay_below_the_minute_of_the_hosting():
    """Firebase Hosting bricht nach 60 Sekunden ab – vorher muss die Antwort da sein."""
    assert attachments._PATIENCE <= 15
    assert stripe_pay.PATIENCE * (stripe_pay.AGAIN + 1) <= 40
