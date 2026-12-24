"""►► **Anmelden mit Passkey** (``services/passkey``) – gegen einen kleinen Authenticator in Software. ◄◄

Er unterschreibt wie ein Gerät (ES256, CTAP2-CBOR); geprüft wird mit derselben Bibliothek wie im Betrieb. Nachgebildet
ist nur das Token von Firebase: hier die UID der Person, die hereinkommt."""

import hashlib
import json
import os
import struct
import threading
from datetime import timedelta
from types import SimpleNamespace

import cbor2
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from webauthn.helpers import bytes_to_base64url as b64

from app.core import clock
from app.domain.errors import Invalid, NotFound, Rejected, Unauthorized
from app.models import WebAuthnChallenge
from app.services import passkey
from tests import runner

HERE = "https://inexxio.com"
EVIL = "https://inexxio.com.evil.ch"


def page(origin: str = HERE):
    return SimpleNamespace(headers={"origin": origin})


class Device:
    """Ein Schlüssel auf einem Gerät. ``count=None`` = ein synchronisierter Passkey, der nie zählt."""

    def __init__(self, count=0):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.id = os.urandom(32)
        self.count = count

    def _auth_data(self, rp_id: str, flags: int, extra: bytes = b"") -> bytes:
        if self.count is not None:
            self.count += 1
        return hashlib.sha256(rp_id.encode()).digest() + struct.pack(">BI", flags, self.count or 0) + extra

    def _answer(self, kind: str, options: dict, origin: str, **response) -> dict:
        client = json.dumps({"type": kind, "challenge": options["challenge"], "origin": origin}).encode()
        return {"id": b64(self.id), "rawId": b64(self.id), "type": "public-key",
                "response": {"clientDataJSON": b64(client), **{k: b64(v(client)) for k, v in response.items()}}}

    def create(self, options: dict, origin: str = HERE) -> dict:
        at = self.key.public_key().public_numbers()
        cose = cbor2.dumps({1: 2, 3: -7, -1: 1, -2: at.x.to_bytes(32, "big"), -3: at.y.to_bytes(32, "big")})
        data = self._auth_data(options["rp"]["id"], 0x45, bytes(16) + struct.pack(">H", len(self.id)) + self.id + cose)
        return self._answer("webauthn.create", options, origin,
                            attestationObject=lambda _: cbor2.dumps({"fmt": "none", "attStmt": {}, "authData": data}))

    def sign(self, options: dict, origin: str = HERE) -> dict:
        data = self._auth_data(options["rpId"], 0x05)
        return self._answer("webauthn.get", options, origin, authenticatorData=lambda _: data, signature=lambda client:
                            self.key.sign(data + hashlib.sha256(client).digest(), ec.ECDSA(hashes.SHA256())))


@pytest.fixture(autouse=True)
def _uid_as_token(monkeypatch):
    monkeypatch.setattr(passkey, "mint_firebase_token", lambda user: user.firebase_uid)


def register(db, person, device: Device, name=None):
    options = passkey.begin_registration(db, person, page())
    return passkey.complete_registration(db, person, page(), device.create(options), name)


def login(db, device: Device, origin: str = HERE) -> str:
    return passkey.complete_authentication(db, page(origin), device.sign(passkey.begin_authentication(db, page(origin)), origin))


def test_a_registered_device_lets_exactly_its_person_in(db, make_person):
    lea, tom = make_person("employee"), make_person("employee")
    phone, laptop, toms = Device(), Device(count=None), Device()
    first, second = register(db, lea, phone), register(db, lea, laptop)
    register(db, tom, toms)
    assert (first.device_name, second.device_name) == ("Passkey 1", "Passkey 2")
    assert [login(db, d) for d in (phone, laptop, toms)] == [lea.firebase_uid, lea.firebase_uid, tom.firebase_uid]
    # Dasselbe Gerät legt nicht zweimal an: der Browser bekommt, was die Person schon hat.
    known = {c["id"] for c in passkey.begin_registration(db, lea, page())["excludeCredentials"]}
    assert known == {b64(phone.id), b64(laptop.id)}


def test_an_answer_counts_once_in_time_and_for_its_purpose(db, make_person):
    lea, tom, device = make_person("employee"), make_person("employee"), Device(count=None)
    register(db, lea, device)
    answer = device.sign(passkey.begin_authentication(db, page()))
    assert passkey.complete_authentication(db, page(), answer) == lea.firebase_uid
    with pytest.raises(Invalid):                                      # noch einmal dieselbe Antwort
        passkey.complete_authentication(db, page(), answer)

    late = device.sign(passkey.begin_authentication(db, page()))
    db.query(WebAuthnChallenge).update({"expires_at": clock.utcnow() - timedelta(seconds=1)})
    with pytest.raises(Invalid):
        passkey.complete_authentication(db, page(), late)

    for_register = passkey.begin_registration(db, lea, page())        # nicht zum Anmelden ausgestellt
    with pytest.raises(Invalid):
        passkey.complete_authentication(db, page(), device.sign({**for_register, "rpId": "inexxio.com"}))
    with pytest.raises(Invalid):                                      # und nicht für eine andere Person
        passkey.complete_registration(db, tom, page(), Device().create(for_register), None)
    assert passkey.list_passkeys(db, tom) == []


def test_two_requests_at_once_cannot_use_the_same_answer(db):
    """Bug-Form: beide lasen die Challenge, bevor einer sie löschte – beide kamen herein. Jetzt wartet der zweite."""
    answer = Device().sign(passkey.begin_authentication(db, page()))
    db.commit()
    other, second = runner.session(), []

    def again():
        try:
            second.append(passkey._consume_challenge(other, answer, "authenticate"))
        except Invalid as e:
            second.append(e)

    try:
        passkey._consume_challenge(db, answer, "authenticate")
        t = threading.Thread(target=again)
        t.start()
        t.join(0.3)
        assert t.is_alive() and not second, "Der zweite wartet nicht."
        db.commit()
        t.join(5)
        assert isinstance(second[0], Invalid)
    finally:
        other.close()


def test_only_our_pages_count(db, make_person):
    """Eine fremde Seite, die unsere Anfrage weiterreicht, kommt weder beim Einrichten noch beim Anmelden durch."""
    lea, device = make_person("employee"), Device()
    register(db, lea, device)
    with pytest.raises(Invalid):
        passkey.begin_authentication(db, page(EVIL))
    with pytest.raises(Unauthorized):
        passkey.complete_authentication(db, page(), device.sign(passkey.begin_authentication(db, page()), EVIL))
    with pytest.raises(Invalid):
        passkey.complete_registration(db, lea, page(), Device().create(passkey.begin_registration(db, lea, page()), EVIL), None)
    # Eine Unterschrift für eine andere Domain gilt hier nicht, auch wenn beide uns gehören.
    options = {**passkey.begin_authentication(db, page()), "rpId": "inexxio-dev.web.app"}
    with pytest.raises(Unauthorized):
        passkey.complete_authentication(db, page(), device.sign(options, HERE))
    assert login(db, device) == lea.firebase_uid


def test_a_removed_unknown_or_forged_key_stays_outside(db, make_person):
    lea, tom, device = make_person("employee"), make_person("employee"), Device()
    row = register(db, lea, device)
    forged = Device()
    forged.id, forged.count = device.id, 50                          # kennt die Nummer, nicht den Schlüssel
    with pytest.raises(Unauthorized):
        login(db, forged)
    with pytest.raises(NotFound):
        login(db, Device())
    with pytest.raises(Rejected):                                     # derselbe Schlüssel bei einer zweiten Person
        register(db, tom, device)
    with pytest.raises(NotFound):                                     # fremde Schlüssel entfernt niemand
        passkey.delete_passkey(db, tom, row.id)
    assert login(db, device) == lea.firebase_uid
    passkey.delete_passkey(db, lea, row.id)
    with pytest.raises(NotFound):
        login(db, device)


def test_a_counter_that_goes_back_is_a_copy(db, make_person):
    lea, device = make_person("employee"), Device()
    row = register(db, lea, device)
    login(db, device)
    login(db, device)
    assert row.sign_count == device.count == 3
    device.count = 1                                                  # die Kopie steht noch bei einem früheren Stand
    with pytest.raises(Unauthorized):
        login(db, device)
    assert row.sign_count == 3
