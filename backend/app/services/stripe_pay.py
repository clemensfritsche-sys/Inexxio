"""**Der Zahlungsdienst — der Kern als Bibliothek** (Bauplan E1).

Was bleibt, ist, was nicht am alten Beleg hing: die eine Naht zum Dienst (``_speaking`` – jeder
Rohfehler wird ein deutscher Satz), Beträge in der kleinsten Einheit der Währung (``_minor`` ↔
``_amount_of``), der Schlüssel (``_api``) und die **Signaturprüfung des Webhooks**
(``handle_webhook``). Zahlung vorbereiten, erstatten und buchen hingen am alten Beleg und
kommen mit dem Geldvorgang des Neubaus (E2) wieder: bis dahin quittiert der Webhook jede
Meldung, bucht nichts und meldet es (``core/report``).

## Ohne Schlüssel gibt es das alles nicht

``config.payment_service_ready()`` ist ``False``, und der Webhook antwortet mit 404.
"""

import logging
from contextlib import contextmanager
from decimal import Decimal
from typing import Any, Iterator, Optional

from sqlalchemy.orm import Session

from ..core import outside
from ..core.config import get_settings, payment_service_ready
from ..domain import currency as cur
from ..core import report
from ..domain.errors import Conflict, Invalid, NotFound, Rejected


log = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════════════
# ►► EIN ROHFEHLER DES DIENSTES ERREICHT NIE DEN BILDSCHIRM
# ═══════════════════════════════════════════════════════════════════════════════
#
# Der technische Text geht ins Log, an die Tür ein deutscher Satz – zugeordnet über den
# ``code`` des Fehlers (stabil), nicht über den Wortlaut. Was wir nicht kennen, bleibt
# allgemein: eine geratene Ursache schickt jemanden in die falsche Richtung.
STRIPE_TROUBLE = ("Der Zahlungsdienst hat die Anfrage abgelehnt. Die technischen Angaben "
                  "stehen im Protokoll.")
STRIPE_OFFLINE = ("Der Zahlungsdienst ist gerade nicht erreichbar. Bitte in einem Moment "
                  "erneut versuchen.")
#: Was wir auf Deutsch sagen können – der Rest bleibt bewusst allgemein.
STRIPE_REASONS: dict[str, str] = {
    "charge_already_refunded": ("Diese Zahlung ist bereits vollständig zurückerstattet."),
    "charge_already_captured": ("Diese Zahlung ist bereits abgeschlossen und lässt sich "
                                "nicht mehr ändern."),
    "charge_disputed": ("Zu dieser Zahlung läuft eine Rückbuchung des Karteninhabers – "
                        "solange lässt sie sich nicht erstatten."),
    "amount_too_large": "Der Betrag ist grösser als das, was gezahlt wurde.",
    "amount_too_small": "Der Betrag ist kleiner als der kleinste, den der Dienst annimmt.",
    "balance_insufficient": ("Das Guthaben beim Zahlungsdienst reicht für diese Erstattung "
                            "nicht aus."),
    "resource_missing": ("Der Zahlungsdienst kennt diesen Vorgang nicht (mehr)."),
    "card_declined": "Die Karte wurde abgelehnt.",
    "expired_card": "Die Karte ist abgelaufen.",
    "rate_limit": STRIPE_OFFLINE,
}


def _message(exc: Exception) -> str:
    """**Ein Satz, den ein Mensch versteht** – nie der Wortlaut des Dienstes."""
    code = str(getattr(exc, "code", "") or "")
    if code in STRIPE_REASONS:
        return STRIPE_REASONS[code]
    if type(exc).__name__ in ("APIConnectionError", "RateLimitError"):
        return STRIPE_OFFLINE
    return STRIPE_TROUBLE


@contextmanager
def _speaking(what: str) -> Iterator[None]:
    """►►► **Die eine Naht zum Dienst** – und alles, was durch sie kommt, spricht Deutsch.

    Sie steht um **jeden** Aufruf, der Geld bewegt (Vorbereiten, Erstatten): eine Stelle,
    die sie vergisst, ist genau die, an der wieder ein englischer Rohtext im Browser
    steht. Eine Abweisung (``Rejected``) reist unangetastet weiter – sie ist bereits unser Satz.
    Im Probelauf geht nichts zum Dienst (``core/outside.now``).
    """
    outside.now(what)
    try:
        yield
    except Rejected:
        raise
    except Exception as exc:  # noqa: BLE001 – die Tür gibt nichts Technisches weiter
        log.warning("Zahlungsdienst: %s fehlgeschlagen – %s: %s",
                    what, type(exc).__name__, exc)
        raise Conflict(_message(exc))

#: Was wir vom Zahlungsdienst hören wollen — und sonst nichts. Jede weitere Meldung wird
#: **quittiert und ignoriert**: ein Ereignis, das niemand liest, ist kein Fehler, und ein
#: 400 darauf brächte den Dienst nur dazu, es endlos erneut zuzustellen.
#:
#: ``payment_intent.succeeded`` ist die Meldung der **eigenen** Kasse. Sie trägt
#: ``amount_received`` und die ``pi_…``-Id, und genau die nennt später auch eine
#: Erstattung: darum findet ``voucher.of_reference`` den Vorgang ohne eine zweite Spalte.
#:
#: ``refund.updated`` meldet den späteren Ausgang einer Erstattung: eine, die «ausstehend»
#: gebucht war und dann scheitert, wird gegengebucht (``_note_refund``).
PAID = "payment_intent.succeeded"
REFUNDED = "charge.refunded"
REFUND_UPDATED = "refund.updated"
EVENTS = (PAID, REFUNDED, REFUND_UPDATED)


def _api():
    """Das SDK mit gesetztem Schlüssel – oder ein klarer Fehler, kein Absturz."""
    if not payment_service_ready():
        raise NotFound("Es ist kein Zahlungsdienst eingerichtet "
                    "(STRIPE_SECRET_KEY / STRIPE_PUBLISHABLE_KEY fehlen).")
    import stripe
    stripe.api_key = get_settings().stripe_secret_key
    return stripe


def _minor(amount: Decimal, code: str) -> int:
    """Der Betrag in der **kleinsten Einheit** – und die hängt an der Währung.

    ►►► ``× 100`` ist die Falle, die man nie bemerkt. ◄◄◄ Sie stimmt für CHF, EUR und
    USD, also für alles, was man beim Bauen ausprobiert – und ist bei **JPY** um den
    Faktor hundert falsch: 1000 Yen würden als 100 000 Yen belastet. Der Faktor kommt
    darum aus ``domain/currency`` (ISO 4217), nicht aus einer Konstante.

    Gerechnet auf dem ``Decimal``, nie über ``float``.
    """
    return int((amount.scaleb(cur.minor_units(code))).quantize(Decimal("1")))


def handle_webhook(db: Session, *, raw: bytes, signature: Optional[str]) -> str:
    """**Eine Rückmeldung entgegennehmen — und genau eine Zeile schreiben.**

    Signaturgeprüft: ohne gültige Signatur ist es keine Meldung des Dienstes, sondern ein
    Fremder, der Zahlungen erfinden möchte.

    Gebucht wird heute nichts: der Geldvorgang, an den eine Zahlung ginge, entsteht neu (E2).
    """
    stripe = _api()
    secret = get_settings().stripe_webhook_secret
    if not secret:
        raise NotFound("Es ist kein Webhook-Geheimnis hinterlegt (STRIPE_WEBHOOK_SECRET).")
    try:
        # **Ab hier reine Daten** (``to_dict``): ein ``StripeObject`` ist seit dem SDK 15
        # kein ``dict`` mehr – ``.get`` gäbe es nicht. Die Meldung ist eine Nachricht, kein
        # Objekt, mit dem wir weiterarbeiten; so liest der Rest sie wie jedes JSON.
        event = stripe.Webhook.construct_event(raw, signature or "", secret).to_dict()
    except Exception:
        # Bewusst ohne Details: was genau nicht stimmte, geht den Absender nichts an.
        raise Invalid("Ungültige Signatur.")

    kind = str(event.get("type") or "")
    if kind not in EVENTS:
        return "ignored"
    # **Es gibt (noch) keinen Geldvorgang, an den sie ginge** (Bauplan E1: der alte Beleg ist
    # weg, der neue kommt mit E2). Quittiert, nicht gebucht – und gemeldet, denn eine Zahlung,
    # die niemand bucht, darf nie still verschwinden.
    report.warn(f"Zahlungsdienst: «{kind}» ohne Geldvorgang – nicht gebucht")
    return "unknown"


def _plain(obj: Any) -> dict[str, Any]:
    """Ein Objekt des Dienstes als reine Daten – ein ``StripeObject`` ist kein ``dict``."""
    return obj.to_dict() if hasattr(obj, "to_dict") else dict(obj)


def _amount_of(value: Any, code: Any) -> Decimal:
    """Aus der kleinsten Einheit zurück – **in der Genauigkeit dieser Währung**.

    Die Gegenrichtung von ``_minor``, und dieselbe Falle: ein festes ``/ 100`` machte aus
    1000 Yen zehn.
    """
    return Decimal(str(value or 0)).scaleb(-cur.minor_units(code))
