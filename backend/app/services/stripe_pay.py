"""**Der Zahlungsdienst — online mit Karte bezahlen** (Neubau E3, Soll
``docs/konzept/neubau/e3-geld-herein.md`` «Online mit Karte»; ``docs/stripe-setup.md``).

* ``pay_problem`` ↔ ``assert_pay`` – ob eine Rechnung auf ``/dokument`` online bezahlt werden kann:
  ein Rechnungspapier, Zahlungsdienst bereit, mehr als die Toleranz offen; ``offer`` ist dieselbe Regel
  als Angabe der Seite (``pay``: offen, Währung), ``checkout`` legt die Bezahlung an (Stripe Embedded
  Checkout: das Zahlfeld steht **auf unserer Seite**, über den offenen Betrag in der Währung der Rechnung;
  Metadaten Gesellschaft, Beleg, Rechnung; offen eine halbe Stunde, ein neues Zahlfeld schliesst das frühere), ``returned`` liest nach der Rückkehr ihren Stand beim Dienst und bucht,
  was dort bezahlt ist.
* ``handle_webhook`` – die **Signatur** prüfen; ``checkout.session.completed`` mit ``paid`` bucht
  über ``payments.record`` (Weg ``online``, Referenz = Kennung der Zahlung, ohne Person, Quelle
  ``payments.STRIPE``). **Webhook und Rückkehr buchen über dieselbe Funktion** (``_book``): wer zuerst kommt, bucht,
  der andere findet sie schon (``known``). Erstattungen bucht nur der Webhook; jede andere Meldung wird quittiert.
* Die eine Naht zum Dienst (``_speaking`` – jeder Rohfehler wird ein deutscher Satz, im Probelauf geht
  nichts hinaus), Beträge in der kleinsten Einheit der Währung (``_minor`` ↔ ``_amount_of``), der
  Schlüssel (``_api``).

* **Erstatten** (E5a, Z2; E5 Runde 2, E2): ausgelöst im ERP mit ``card_refund`` (Refund API, Idempotency-Key je
  Dialog, nur das Ereignis ``money.refund_requested``) oder im Dashboard des Dienstes; ``charge.refunded`` (je
  Erstattung der Zahlung) bzw. ``charge.refund.updated`` (eine Erstattung, die erst später gelingt) bucht je
  gelungene Erstattung eine Rückzahlung über ``payments.refund`` (Weg ``online``, Referenz = Kennung der
  Erstattung ``re_…``, Beleg über die gebuchte Zahlung) – genau einmal, das Geld ist dann schon draussen.
* **Zahlungsbestätigung** (E5 Runde 2, E3): eine neu gebuchte Kartenzahlung schreibt genau eine Mail des Hauses
  (``_thank`` über ``payments.confirm`` – dieselbe Mail wie der Knopf «Bestätigung senden»).

## Ohne Schlüssel gibt es das alles nicht

``config.payment_service_ready()`` ist ``False``: kein Knopf auf ``/dokument``, und der Webhook
antwortet mit 404.
"""

import logging
import re
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Iterator, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..core import clock, locks, outside, report
from ..core.config import get_settings, payment_service_ready
from ..domain import currency as cur
from ..domain import money, policy
from ..domain.errors import Conflict, Invalid, NotFound, Rejected
from ..models import Document, MoneyEvent, Voucher
from . import fx, objects, payments, people
from . import money as beleg
from . import log as events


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
#: Der Dienst kennt den Schlüssel des Dialogs schon mit anderen Angaben (Idempotency-Key).
KEY_USED_SERVICE = ("Der Zahlungsdienst kennt diesen Dialog schon mit anderen Angaben – bitte das Formular neu "
                    "öffnen und den Betrag noch einmal eingeben.")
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
    # Derselbe Idempotency-Key mit anderen Angaben (ein zweiter Versuch im selben Dialog mit anderem Betrag).
    "idempotency_error": KEY_USED_SERVICE,
    "idempotency_key_in_use": KEY_USED_SERVICE,
}


def _message(exc: Exception) -> str:
    """**Ein Satz, den ein Mensch versteht** – nie der Wortlaut des Dienstes."""
    code = str(getattr(exc, "code", "") or "")
    if code in STRIPE_REASONS:
        return STRIPE_REASONS[code]
    if type(exc).__name__ == "IdempotencyError":
        return STRIPE_REASONS["idempotency_error"]
    if type(exc).__name__ in ("APIConnectionError", "RateLimitError"):
        return STRIPE_OFFLINE
    return STRIPE_TROUBLE


#: Der Dienst hat nicht (verständlich) geantwortet: was er tat, weiss niemand – der Satz einer Erstattung und sein Code.
UNSURE = "unsure"
UNSURE_REFUND = ("Der Zahlungsdienst hat nicht geantwortet – ob die Erstattung hinausging, ist noch offen. Klicke noch "
                 "einmal auf «Mit Karte erstatten», doppelt erstattet wird dabei nichts.")
#: Fehler, die sicher heissen: der Dienst hat **nichts** getan.
REFUSED = ("InvalidRequestError", "CardError", "AuthenticationError", "PermissionError", "RateLimitError",
           "IdempotencyError")


def _unsure(exc: Exception) -> bool:
    """►► **Hat der Dienst vielleicht doch gehandelt?** – Verbindung verloren, sein Fehler (5xx) oder derselbe
    Schlüssel ist noch in Arbeit. Nur eine klare Abweisung ist keine offene Frage. ◄◄"""
    if str(getattr(exc, "code", "") or "") == "idempotency_key_in_use":
        return True
    return type(exc).__name__ not in REFUSED


@contextmanager
def _speaking(what: str, field: Optional[str] = None) -> Iterator[None]:
    """►►► **Die eine Naht zum Dienst** – und alles, was durch sie kommt, spricht Deutsch.

    Sie steht um **jeden** Aufruf, der Geld bewegt (Vorbereiten, Erstatten): eine Stelle,
    die sie vergisst, ist genau die, an der wieder ein englischer Rohtext im Browser
    steht. Eine Abweisung (``Rejected``) reist unangetastet weiter – sie ist bereits unser Satz;
    ``field`` nennt das Feld, an dem der Satz des Dienstes steht (beim Erstatten der Betrag).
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
        raise Conflict(_message(exc), field=field, code=UNSURE if _unsure(exc) else None)

#: Was wir vom Zahlungsdienst hören wollen — und sonst nichts. Jede weitere Meldung wird
#: **quittiert und ignoriert**: ein Ereignis, das niemand liest, ist kein Fehler, und ein
#: 400 darauf brächte den Dienst nur dazu, es endlos erneut zuzustellen.
#:
#: ``checkout.session.completed`` meldet die abgeschlossene Bezahlseite (Stripe Checkout); bezahlt
#: ist sie erst mit ``payment_status`` = ``paid``. Die Kennung der Zahlung (``payment_intent``) wird
#: die Referenz des Geldereignisses – eindeutig je Gesellschaft, darum bucht eine zweite Zustellung
#: nichts doppelt.
#: ``checkout.session.async_payment_succeeded`` kommt bei einer Zahlart, die erst später bestätigt
#: (die Bezahlseite war ``completed`` mit ``unpaid``) – dieselbe Session, jetzt ``paid``: dieselbe
#: Buchung, genau einmal über die Kennung der Zahlung.
COMPLETED = "checkout.session.completed"
SUCCEEDED_LATER = "checkout.session.async_payment_succeeded"
EVENTS = (COMPLETED, SUCCEEDED_LATER)
#: Erstattet (E5a): die Zahlung (``charge``) mit ihren Erstattungen – bzw. eine Erstattung, deren Stand
#: sich ändert (``succeeded`` erst später).
REFUNDED = "charge.refunded"
#: Der Dienst nennt dieselbe Änderung heute ``refund.updated`` bzw. ``refund.failed`` (nur so meldet er ein spätes Scheitern sicher).
REFUND_UPDATED = ("charge.refund.updated", "refund.updated", "refund.failed")
#: Angefochten (Rückbelastung): die Kundschaft holt das Geld über ihre Bank zurück – der Dienst zieht es sofort ab.
DISPUTES = ("charge.dispute.created", "charge.dispute.closed")


#: So lange darf der Dienst je Versuch schweigen (Sekunden), und so oft fragt das SDK noch einmal: zusammen rund
#: eine halbe Minute – ab Werk wären es vier Minuten, und solange kann in dieser Gesellschaft niemand buchen. Wer
#: keine Antwort bekommt, hat keine Abweisung (``UNSURE``).
PATIENCE, AGAIN = 15, 1


def _api():
    """Das SDK mit gesetztem Schlüssel – oder ein klarer Fehler, kein Absturz."""
    if not payment_service_ready():
        raise NotFound("Es ist kein Zahlungsdienst eingerichtet "
                    "(STRIPE_SECRET_KEY / STRIPE_PUBLISHABLE_KEY / STRIPE_WEBHOOK_SECRET fehlen).")
    import stripe
    stripe.api_key = get_settings().stripe_secret_key
    stripe.max_network_retries = AGAIN
    if stripe.default_http_client is None:
        stripe.default_http_client = stripe.RequestsClient(timeout=PATIENCE)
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


# ---------------------------------------------------------------------------
# Online bezahlen – ob, und die Bezahlseite
# ---------------------------------------------------------------------------

def _payable(db: Session, doc: Document) -> tuple[Optional[str], Optional[Voucher], Optional[Any]]:
    """Der Grund, warum nicht – sonst ``None`` mit dem Beleg und seinem Saldo."""
    nr = objects.obj_nr(doc.object_id)
    if not payment_service_ready():
        return "Online bezahlen ist nicht eingerichtet – bitte per Überweisung.", None, None
    voucher = payments.voucher_by_invoice_number(db, nr)
    if voucher is None:
        return f"Das Dokument {nr} ist keine Rechnung – online bezahlt wird nur eine Rechnung.", None, None
    from . import replacing
    instead = replacing.note(db, doc)
    if instead:
        return instead, None, None
    if any(e.document_id == doc.id and e.id in beleg.void(db, voucher) for e in beleg.billed(db, voucher)):
        return f"Die Rechnung {nr} ist ganz gutgeschrieben – es gibt nichts zu bezahlen.", None, None
    problem = money.currency_problem(voucher.currency)
    if problem:
        return problem, None, None
    # E5b-1 (W10): in Fremdwährung nur mit dem Kurs des laufenden Monats – sonst fehlt er beim Buchen.
    problem = fx.rate_problem(db, voucher.currency, clock.today())
    if problem:
        return problem, None, None
    b = payments.balance_of(db, voucher)
    if not b.owed:
        return (f"Die Rechnung {nr} ist beglichen – offen {cur.money(b.open, voucher.currency)}.",
                None, None)
    return None, voucher, b


def pay_problem(db: Session, doc: Document) -> Optional[str]:
    """►► **Warum diese Rechnung nicht online bezahlt werden kann** – oder ``None``: ein
    Rechnungspapier, der Zahlungsdienst bereit, mehr als die Toleranz offen (``money.TOLERANCE``). ◄◄
    Zweite Form: ``assert_pay``; als Angabe der Seite ``offer``."""
    return _payable(db, doc)[0]


def assert_pay(db: Session, doc: Document) -> tuple[Voucher, Any]:
    """Dieselbe Regel als Tor – der Beleg und sein Saldo, sonst 409 ``not_payable`` mit dem Satz."""
    why, voucher, b = _payable(db, doc)
    if why or voucher is None:
        raise Conflict(why or "", code="not_payable")
    return voucher, b


def offer(db: Session, doc: Document) -> Optional[dict[str, str]]:
    """Was die Seite zum Knopf «Mit Karte bezahlen» braucht – ``None``, wenn er nicht dasteht."""
    why, voucher, b = _payable(db, doc)
    if why or voucher is None:
        return None
    return {"open": cur.money(b.open, voucher.currency), "currency": voucher.currency}


#: **Das Zahlfeld steht auf unserer Seite** (Namen ab der API-Fassung 2026-09-30): an einer Rechnung als einzelne Bausteine
#: im Zahlblatt (``elements``), beim Bestellen als Ganzes mit Adresse und Versand (``embedded_page``). Keine gehostete Bezahlseite.
INVOICE_MODE = "elements"
SHOP_MODE = "embedded_page"
#: So lange ist ein Zahlfeld offen: 30 Minuten, das Kürzeste, was der Dienst annimmt – mit einer Minute Luft, weil er ab
#: seiner eigenen Uhr zählt und ein kürzeres abweist.
OPEN_SECONDS = 31 * 60
_SESSION_SQL = text("SELECT payload ->> 'session' FROM log WHERE event = 'money.checkout' AND object_id = :place "
                    "AND payload ->> 'invoice' = :nr AND at > now() - make_interval(secs => :seconds) "
                    "ORDER BY id DESC LIMIT 1")
#: Wie eine Kennung einer Bezahlung aussieht – was sonst in der Adresse steht, fragt den Dienst nicht.
_SESSION_ID = re.compile(r"cs_(test|live)_[A-Za-z0-9]{1,200}")


def checkout(db: Session, doc: Document, *, back: str, lang: str = "de") -> dict[str, str]:
    """►►► **Die Bezahlung anlegen** (Stripe Checkout, Zahlfeld auf unserer Seite) – über den offenen Betrag in der Währung
    der Rechnung, eine Zeile «Rechnung <Nr>», Metadaten Gesellschaft, Beleg, Rechnung (auch an der Zahlung
    selbst). Wer dafür die Seite verlässt (TWINT, Bank), kommt zurück auf ``back`` (die Seite des Links) mit ``bezahlt`` und der Kennung der Bezahlung.
    Gebucht wird erst, was bezahlt ist: durch den Webhook oder die Rückkehr (``_book``). ◄◄◄

    **Das ERP nennt Betrag und Währung**: ``adaptive_pricing`` aus (sonst rechnete Stripe in eine andere
    Währung um, mit seinem Kurs). Gefragt wird nur, was die Zahlung braucht: keine Adresse, kein Telefon,
    keine Gutscheine (alles Vorgaben des Dienstes, hier nicht gesetzt); die E-Mail steht schon da, wenn die
    Rechnung eine hat. Welche Zahlarten (Karte, TWINT, Apple Pay …), entscheidet das Konto beim Dienst.
    Zurück an die Seite: ihr ``client_secret`` und der öffentliche Schlüssel."""
    voucher, b = assert_pay(db, doc)
    stripe = _api()
    nr = objects.obj_nr(doc.object_id)
    meta = {"company": str(voucher.company_object_id), "voucher": str(voucher.id), "invoice": nr}
    extra: dict[str, Any] = {}
    email = _email_of(db, voucher)
    if email:
        extra["customer_email"] = email
    before = _last_session(db, place := payments.place_of(db, voucher), nr)
    with _speaking("Bezahlung mit Karte vorbereiten"):
        session = stripe.checkout.Session.create(
            mode="payment", ui_mode=INVOICE_MODE, client_reference_id=nr, metadata=meta,
            line_items=[{"quantity": 1, "price_data": {
                "currency": voucher.currency.lower(), "unit_amount": _minor(b.open, voucher.currency),
                "product_data": {"name": f"Rechnung {nr}"}}}],
            payment_intent_data={"metadata": meta, "description": f"Rechnung {nr}"},
            adaptive_pricing={"enabled": False}, locale=lang if lang in LOCALES else "de",
            expires_at=int(clock.utcnow().timestamp()) + OPEN_SECONDS,
            return_url=f"{back}&bezahlt={nr}&sitzung={{CHECKOUT_SESSION_ID}}", **extra)
    made = _plain(session)
    secret = str(made.get("client_secret") or "")
    if not secret:
        raise Conflict(STRIPE_TROUBLE)
    if before:
        _close(stripe, before)
    events.event(db, "money.checkout", place, {"invoice": nr, "session": made.get("id")})
    return {"client_secret": secret, "publishable_key": get_settings().stripe_publishable_key}


def _last_session(db: Session, place: int, nr: str) -> Optional[str]:
    """Die Kennung der jüngsten Bezahlung dieser Rechnung – nur solange ihr Zahlfeld noch offen sein kann."""
    return db.execute(_SESSION_SQL, {"place": place, "nr": nr, "seconds": OPEN_SECONDS}).scalar()


def _close(stripe: Any, session_id: str) -> None:
    """Das frühere Zahlfeld derselben Rechnung schliessen: bezahlt wird im neuen. Ist es schon bezahlt oder abgelaufen, weist
    der Dienst das ab – das neue gilt trotzdem."""
    try:
        stripe.checkout.Session.expire(session_id)
    except Exception as exc:  # noqa: BLE001 – ein altes Zahlfeld hält das neue nie auf
        log.info("Zahlungsdienst: früheres Zahlfeld nicht geschlossen – %s", type(exc).__name__)


def close(session_id: str) -> None:
    """Ein Zahlfeld schliessen (``_close``) – für den Bestellzettel (``web_orders``)."""
    _close(_api(), session_id)


# ─── Direkt bestellen (``services/web_orders``) ───────────────────────────────────────────────────────

#: Wohin geliefert wird.
SHIP_TO = ("CH", "LI")


def shop_checkout(note: Any, *, name: str, back: str) -> tuple[str, dict[str, str]]:
    """►► **Das Zahlfeld einer Bestellung** – Teil und Versand als Zeilen. Name, E-Mail, Telefon, Rechnungs- und
    Lieferadresse, Firma und Referenz fragt das Zahlfeld selbst. ◄◄ Zurück: die Kennung der Bezahlung, und was die Seite zum
    Öffnen braucht."""
    from ..domain import tongue
    from ..domain.tongue import say
    from . import legal
    stripe = _api()
    meta = {"web_order": str(note.id), "company": str(note.company_object_id)}

    def row(label: str, amount: Decimal, count: int) -> dict[str, Any]:
        return {"quantity": count, "price_data": {"currency": "chf", "unit_amount": _minor(amount, "CHF"),
                                                  "product_data": {"name": label}}}

    def ask(key: str, label: str, most: int) -> dict[str, Any]:
        return {"key": key, "type": "text", "optional": True, "label": {"type": "custom", "custom": label},
                "text": {"maximum_length": most}}
    with tongue.speaking(note.language):
        rows = [row(name, note.price, note.quantity)] + ([row(say("Versand"), note.shipping, 1)] if note.shipping else [])
        fields = [ask("company", say("Firma"), 200), ask("reference", say("Ihre Referenz"), 60)]
        terms = say("Mit dem Bezahlen bestellen Sie verbindlich. Es gelten unsere [AGB]({url}).", url=legal.page_url(legal.AGB))
    extra = {} if note.pickup else {"shipping_address_collection": {"allowed_countries": list(SHIP_TO)}}
    with _speaking("Bestellung vorbereiten"):
        made = _plain(stripe.checkout.Session.create(
            mode="payment", ui_mode=SHOP_MODE, client_reference_id=f"web-{note.id}", metadata=meta, line_items=rows,
            payment_intent_data={"metadata": meta, "description": name}, billing_address_collection="required",
            phone_number_collection={"enabled": True}, custom_fields=fields, custom_text={"submit": {"message": terms}},
            payment_method_options={"card": {"request_three_d_secure": "any"}},
            adaptive_pricing={"enabled": False}, locale=note.language, redirect_on_completion="always",
            expires_at=int(clock.utcnow().timestamp()) + OPEN_SECONDS, return_url=back, **extra))
    if not made.get("client_secret") or not made.get("id"):
        raise Conflict(STRIPE_TROUBLE)
    return str(made["id"]), {"client_secret": str(made["client_secret"]),
                             "publishable_key": get_settings().stripe_publishable_key}


def shop_session(session_id: str) -> dict[str, Any]:
    """Die Bezahlung einer Bestellung, gelesen beim Dienst."""
    stripe = _api()
    with _speaking("Stand der Bestellung lesen"):
        return _plain(stripe.checkout.Session.retrieve(session_id))


#: Die Sprachen der Seite – Stripe spricht sie alle (``locale``).
LOCALES = ("de", "fr", "en", "it")


def _email_of(db: Session, voucher: Voucher) -> Optional[str]:
    """Die E-Mail der Partei der Rechnung – nur eine, die wie eine aussieht (der Dienst wiese sonst ab)."""
    who = people.by_object_id(db, voucher.party_object_id)
    email = (who.email or "").strip() if who else ""
    return email if people.is_email(email) else None


def returned(db: Session, doc: Document, session_id: str) -> str:
    """►► **Wie steht die Bezahlung nach der Rückkehr?** – gelesen beim Dienst, nie aus Angaben des Browsers; was dort
    bezahlt ist, bucht dieselbe Funktion wie der Webhook (``_book``, genau einmal). ``paid`` (abgeschlossen und bezahlt –
    auch wenn das Buchen scheitert: das Geld ist da, der Fehler geht an uns) · ``pending`` (abgeschlossen, das Geld noch
    unterwegs) · ``open`` (nicht abgeschlossen, auch abgelaufen). Eine Kennung, die nicht zu dieser Rechnung gehört:
    404. ◄◄"""
    nr = objects.obj_nr(doc.object_id)
    if not _SESSION_ID.fullmatch(session_id or ""):
        raise NotFound("Diese Bezahlung gibt es nicht.")
    stripe = _api()
    with _speaking("Stand der Bezahlung lesen"):
        session = _plain(stripe.checkout.Session.retrieve(session_id))
    if str(session.get("client_reference_id") or "") != nr:
        raise NotFound("Diese Bezahlung gehört nicht zu dieser Rechnung.")
    if session.get("status") != "complete":
        return "open"
    if session.get("payment_status") == "paid":
        _book(db, session)
        return "paid"
    return "paid" if session.get("payment_status") == "no_payment_required" else "pending"


# ---------------------------------------------------------------------------
# «Mit Karte erstatten» (E5 Runde 2, E2) – ausgelöst im ERP, gebucht nur durch den Webhook
# ---------------------------------------------------------------------------

#: Ein Schlüssel, der schon einmal scheiterte (oder für einen anderen Betrag gilt) – der Dialog zieht neu.
KEY_USED = ("Dieser Dialog wurde schon einmal gesendet – bitte das Formular neu öffnen und den Betrag noch "
            "einmal eingeben.")


def _note(db: Session, name: str, place: int, payload: dict[str, Any], *, must: bool = False) -> None:
    """►►► **Ein Ereignis der Erstattung sofort festhalten – in eigener Sitzung** (wie ``mailbox._note_sent``). ◄◄◄

    Begründet: ``money.refund_requested`` muss gelten, **bevor** der Dienst gefragt wird, und bleiben, auch wenn
    die Anfrage danach zurückrollt – sonst wäre Geld beim Dienst ausgelöst, das die Obergrenze nicht kennt, und ein
    zweiter Dialog erstattete es noch einmal. Darum speichert diese eine Stelle selbst (``commit``), unter dem
    Handelnden der Anfrage. Im Probelauf nie: zuerst ``outside.now`` (der Aufrufer), und der Riegel in
    ``core/outside`` weist jedes Speichern ab. ``must``: scheitert das Festhalten, geht nichts zum Dienst (ein
    deutscher Satz); sonst (nach dem Dienst) nur eine Meldung – der Webhook holt die Verbindung über den Schlüssel
    in den Metadaten nach (``_linked``)."""
    from ..core.actor import act
    from ..core.database import ACTOR_KEY, SessionLocal
    s = SessionLocal()
    try:
        who = db.info.get(ACTOR_KEY) or {}
        act(s, who.get("kind") or "system", who.get("id"), who.get("source") or "job")
        events.event(s, name, place, payload)
        s.commit()
    except Exception as exc:  # noqa: BLE001 – vor dem Dienst: abweisen; danach: melden
        s.rollback()
        if must:
            log.warning("Erstattung nicht festgehalten – %s: %s", type(exc).__name__, exc)
            raise Conflict(STRIPE_OFFLINE, field="amount") from None
        report.warn(f"Zahlungsdienst: {name} {payload.get('key')} nicht festgehalten – {exc!r}")
    finally:
        s.close()


def card_refund(db: Session, actor: Any, voucher: Voucher, *, payment: int, amount: Decimal,
                key: str) -> Optional[str]:
    """►►► **Eine Kartenzahlung erstatten** – beim Dienst (Refund über ihre Kennung ``payment_intent``, Betrag in
    der kleinsten Einheit, Teilbetrag erlaubt), **gebucht wird nichts**: die Rückzahlung bucht erst der Webhook
    (``charge.refunded`` · ``charge.refund.updated``) – eine Quelle. ◄◄◄

    **Zuerst festgehalten, dann gefragt**: unter der Sperre des Journals geprüft (``payments.assert_card_refund``),
    dann ``money.refund_requested`` (Schlüssel, Zahlung, Betrag) in eigener, sofort gespeicherter Sitzung
    (``_note``) – ab da zählt der Betrag gegen die Obergrenze, gleich was danach geschieht. Dann der Dienst mit
    demselben Schlüssel als Idempotency-Key; nimmt er an: ``money.refund_sent`` mit der Kennung ``re_…``; weist er
    ab: ``money.refund_failed`` (wartet nicht mehr) und ein deutscher Satz am Feld ``amount``; antwortet er nicht,
    wartet sie weiter, und ein neuer Dialog fragt zuerst, was aus ihr wurde (``_settle_unsure``).

    **Nie doppelt**: derselbe Schlüssel noch einmal (Doppelklick) fragt den Dienst nicht, wenn er schon angenommen
    hat (zurück die Kennung von damals); hängt er dazwischen (die Anfrage riss ab), fragt er mit demselben Key noch
    einmal – der Dienst antwortet wie beim ersten Mal. Ein gescheiterter Schlüssel oder einer mit anderem Betrag:
    ``KEY_USED`` am Feld ``key`` (der Browser zieht nach einer Abweisung einen neuen). Im Probelauf geht nichts
    hinaus und nichts wird festgehalten (``outside.now`` zuerst)."""
    policy.require(actor, "money.payment")
    if not re.fullmatch(payments.KEY_PATTERN, key or ""):
        raise Invalid("Der Schlüssel des Dialogs fehlt oder ist ungültig – bitte das Formular neu öffnen.",
                      field="key")
    paid = payments.card_payment(db, voucher, payment)
    locks.xact(db, locks.JOURNAL, voucher.company_object_id)     # Obergrenze und Auslösen in einem Zug
    outside.now("Mit Karte erstatten")
    place = payments.place_of(db, voucher)
    asked = {"voucher": voucher.id, "payment": paid.id, "amount": cur.money(amount, voucher.currency),
             "currency": voucher.currency, "key": key}
    prior = next((r for r in payments.requested_refunds(db, voucher, waiting=False) if r.get("key") == key), None)
    if prior is not None:
        if prior.get("refund"):
            return str(prior["refund"])
        waiting = any(r.get("key") == key for r in payments.requested_refunds(db, voucher))
        if not waiting or str(prior.get("payment")) != str(paid.id) or prior.get("amount") != asked["amount"]:
            raise Conflict(KEY_USED, code="key", field="key")
    else:
        _settle_unsure(db, voucher, paid, place)
        payments.assert_card_refund(db, voucher, paid, amount)
        _note(db, payments.REFUND_REQUESTED, place, asked, must=True)
    return _ask(db, voucher, paid, amount, key, place)


_AGE_SQL = text("SELECT clock_timestamp() - max(at) > interval '2 minutes' FROM log WHERE event = :name "
                "AND payload ->> 'key' = :key AND payload ->> 'voucher' = :voucher")


def _settle_unsure(db: Session, voucher: Voucher, paid: MoneyEvent, place: int) -> None:
    """►►► **Vor einem neuen Dialog: was wurde aus dem, der ohne Antwort blieb?** ◄◄◄ Eine ausgelöste Erstattung dieser
    Zahlung ohne Kennung wird beim Dienst gesucht (ihr Schlüssel steht in den Metadaten): da → ``money.refund_sent``,
    sie zählt weiter gegen die Obergrenze; gescheitert, oder nach zwei Minuten noch unbekannt → sie ging nie hinaus
    (``money.refund_failed``). Jünger: der Mensch wartet kurz, sonst ginge dasselbe Geld zweimal hinaus."""
    open_ = [r for r in payments.requested_refunds(db, voucher)
             if not r["refund"] and str(r.get("payment")) == str(paid.id)]
    if not open_:
        return
    stripe = _api()
    with _speaking("Erstattungen lesen", field="amount"):
        rows = [_plain(r) for r in stripe.Refund.list(payment_intent=paid.reference, limit=100).auto_paging_iter()]
    found = {str((r.get("metadata") or {}).get("key") or ""): r for r in rows}
    for asked in open_:
        key = str(asked["key"])
        hit = found.get(key)
        said = {"voucher": voucher.id, "payment": paid.id, "key": key}
        if hit is not None and hit.get("status") not in FAILED:
            _note(db, payments.REFUND_SENT, place, {**said, "refund": str(hit.get("id") or "")})
        elif hit is not None or db.execute(_AGE_SQL, {"name": payments.REFUND_REQUESTED, "key": key,
                                                      "voucher": str(voucher.id)}).scalar():
            _note(db, payments.REFUND_FAILED, place, {**said, "reason": "ging nie hinaus"})
        else:
            raise Conflict("Die letzte Erstattung ist noch offen – der Zahlungsdienst hat nicht geantwortet. Bitte "
                           "in zwei Minuten noch einmal versuchen.", field="amount", code=UNSURE)


def _ask(db: Session, voucher: Voucher, paid: MoneyEvent, amount: Decimal, key: str, place: int) -> str:
    """Den Dienst fragen (die Erstattung ist schon festgehalten) – angenommen: ``money.refund_sent``; abgewiesen:
    ``money.refund_failed`` und der Satz. **Keine Antwort ist keine Abweisung** (``UNSURE``): sie bleibt ausgelöst und
    zählt gegen die Obergrenze; derselbe Dialog fragt mit demselben Schlüssel noch einmal."""
    stripe = _api()
    try:
        with _speaking("Mit Karte erstatten", field="amount"):
            refund = _plain(stripe.Refund.create(
                payment_intent=paid.reference, amount=_minor(amount, voucher.currency),
                metadata={"company": str(voucher.company_object_id), "voucher": str(voucher.id),
                          "payment": str(paid.id), "key": key},
                idempotency_key=f"inexxio-refund-{key}"))
        rid = str(refund.get("id") or "")
        if not rid or refund.get("status") in FAILED:
            raise Conflict(STRIPE_REASONS.get(str(refund.get("failure_reason") or ""), STRIPE_TROUBLE),
                           field="amount")
    except Rejected as exc:
        if exc.code == UNSURE:
            raise Conflict(UNSURE_REFUND, code=UNSURE, field="amount") from None
        _note(db, payments.REFUND_FAILED, place, {"voucher": voucher.id, "key": key, "reason": exc.detail})
        raise
    _note(db, payments.REFUND_SENT, place, {"voucher": voucher.id, "payment": paid.id, "key": key,
                                            "refund": rid})
    return rid


# ---------------------------------------------------------------------------
# Die Rückmeldung – und das Buchen (``_book``, auch für die Rückkehr)
# ---------------------------------------------------------------------------

#: ►► **Unser Geld, noch nicht gebucht** – der Webhook antwortet mit 500, der Dienst stellt die Meldung später noch
#: einmal zu (Erstattung vor ihrer Zahlung, geschlossene Bücher …). Was uns nicht betrifft, wird quittiert. ◄◄
UNBOOKED = "unbooked"


def _ours(db: Session, *metas: Any) -> bool:
    """Nennt eine der Angaben (Metadaten der Zahlung bzw. der Erstattung) einen Beleg von uns?"""
    for meta in metas:
        if (meta or {}).get("web_order"):
            return True
        nr = str((meta or {}).get("voucher") or "")
        voucher = db.get(Voucher, int(nr)) if nr.isdigit() else None
        if voucher is not None and str(voucher.company_object_id) == str(meta.get("company") or ""):
            return True
    return False


def handle_webhook(db: Session, *, raw: bytes, signature: Optional[str]) -> str:
    """►►► **Eine Rückmeldung entgegennehmen** – signaturgeprüft: ohne gültige Signatur ist es
    keine Meldung des Dienstes, sondern ein Fremder, der Zahlungen erfinden möchte. ◄◄◄

    ``checkout.session.completed`` bzw. ``…async_payment_succeeded`` mit ``paid`` bucht die Zahlung (``booked``; schon gebucht:
    ``known``); unbezahlt ``unpaid``; ``charge.refunded`` · ``REFUND_UPDATED`` buchen die
    Rückzahlung (E5a; noch nicht gelungen ``pending``); eine Anfechtung (``DISPUTES``) meldet sich nur (``reported``); jede andere Meldung ``ignored``."""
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
    obj = (event.get("data") or {}).get("object") or {}
    if kind == REFUNDED:
        return _refunded(db, obj)
    if kind in REFUND_UPDATED:
        return _refund(db, obj, obj.get("payment_intent"))
    if kind in DISPUTES:
        return _disputed(db, obj, closed=kind == DISPUTES[1])
    if kind not in EVENTS:
        return "ignored"
    session = obj
    if session.get("payment_status") != "paid":
        report.info(f"Zahlungsdienst: Bezahlseite {session.get('id')} abgeschlossen, aber nicht "
                    f"bezahlt – nichts gebucht")
        return "unpaid"
    if (session.get("metadata") or {}).get("web_order"):
        from . import web_orders
        return web_orders.paid(db, session)
    return _book(db, session)


def _voucher_of(db: Session, session: dict[str, Any]) -> Optional[Voucher]:
    """Der Beleg aus den Metadaten – nur, wenn Gesellschaft, Beleg, Rechnung und Währung
    zusammenpassen."""
    meta = session.get("metadata") or {}
    try:
        voucher = db.get(Voucher, int(meta.get("voucher") or 0))
    except (TypeError, ValueError):
        return None
    invoice = str(meta.get("invoice") or "")
    found = payments.voucher_by_invoice_number(db, invoice) if invoice else None
    if (voucher is None or found is None or found.id != voucher.id
            or str(voucher.company_object_id) != str(meta.get("company") or "")
            or str(session.get("currency") or "").upper() != voucher.currency):
        return None
    return voucher


def _book(db: Session, session: dict[str, Any]) -> str:
    """Die bezahlte Sitzung als Zahlung buchen – genau einmal (die Referenz ist eindeutig); was nicht
    gebucht werden kann, meldet sich als Fehler (eine bezahlte Rechnung verschwindet nie still)."""
    voucher = _voucher_of(db, session)
    reference = str(session.get("payment_intent") or session.get("id") or "")
    if voucher is None or not reference:
        report.error(f"Zahlungsdienst: bezahlte Sitzung {session.get('id')} passt zu keiner Rechnung "
                     f"– nicht gebucht")
        return "unknown"
    if payments.reference_problem(db, voucher.company_object_id, reference):
        return "known"
    amount = _amount_of(session.get("amount_total"), voucher.currency)
    try:
        with db.begin_nested():
            event = payments.record(db, None, voucher, day=clock.today(), amount=amount, method=money.ONLINE,
                                    reference=reference, source=payments.STRIPE)
    except Conflict as exc:
        if exc.code == "reference":
            return "known"
        report.error(f"Zahlungsdienst: Zahlung {reference} nicht gebucht – {exc.detail}")
        return UNBOOKED
    except Rejected as exc:
        report.error(f"Zahlungsdienst: Zahlung {reference} nicht gebucht – {exc.detail}")
        return UNBOOKED
    _thank(db, event, str((session.get("metadata") or {}).get("invoice") or ""))
    return "booked"


def _thank(db: Session, event: MoneyEvent, invoice: str) -> None:
    """►► **Die Zahlungsbestätigung nach einer Kartenzahlung** (E5 Runde 2, E3) – genau einmal, weil nur eine
    **neu gebuchte** Zahlung sie schreibt (``booked``; eine zweite Zustellung ist ``known``, die Referenz ist
    eindeutig) und sie in derselben Transaktion wie die Buchung entsteht. Dieselbe Mail wie «Bestätigung senden»
    (``payments.confirm`` – EINE Stelle, ohne Papier, ohne MWST, unterschrieben von der Gesellschaft). Ohne
    verbundenes Postfach oder ohne E-Mail der Partei keine Mail (``payments.confirm_problem``); eine Bestätigung,
    die nie hinausgeht, stünde als Lüge im Verlauf. Scheitert sie, bleibt die Buchung (eigener Sicherungspunkt,
    Meldung). ◄◄"""
    if payments.confirm_problem(db, event) is not None:
        return
    paper = db.query(Document).filter(Document.object_id == int(invoice)).first() if invoice.isdigit() else None
    from . import replacing
    if paper is not None:                          # bezahlt über den alten Link: es gilt die neue Rechnung
        paper = replacing.standing(db, paper)
    try:
        with db.begin_nested():
            payments.confirm(db, None, event, invoice=paper)
    except Exception as exc:  # noqa: BLE001 – die Buchung steht, die Mail ist eine Kür
        report.error(f"Zahlungsdienst: Zahlungsbestätigung zur Rechnung {invoice} nicht angelegt – {exc}")


def _refunds_of(charge: dict[str, Any]) -> list[dict[str, Any]]:
    """Die Erstattungen einer Zahlung – aus der Meldung, sonst beim Dienst gelesen (neuere Fassungen der
    Schnittstelle schicken sie nicht mehr mit)."""
    found = (charge.get("refunds") or {}).get("data")
    if found is not None:
        return [_plain(r) for r in found]
    stripe = _api()
    with _speaking("Erstattungen lesen"):
        return [_plain(r) for r in stripe.Refund.list(charge=charge.get("id"), limit=100).auto_paging_iter()]


def _refunded(db: Session, charge: dict[str, Any]) -> str:
    """``charge.refunded``: je gelungene Erstattung eine Rückzahlung – was schon gebucht ist, bleibt."""
    results = [_refund(db, r, charge.get("payment_intent"), charge.get("metadata")) for r in _refunds_of(charge)]
    if UNBOOKED in results:
        return UNBOOKED                       # noch einmal zustellen – was schon gebucht ist, bleibt einmal
    if "booked" in results:
        return "booked"
    return results[0] if results else "ignored"


def _paid_by(db: Session, intent: Any) -> Optional[MoneyEvent]:
    """Die gebuchte Kartenzahlung mit der Kennung ``intent`` – oder ``None``."""
    return (db.query(MoneyEvent).filter(MoneyEvent.reference == str(intent), MoneyEvent.kind == money.PAYMENT,
                                        MoneyEvent.method == money.ONLINE).first()) if intent else None


def _disputed(db: Session, dispute: dict[str, Any], *, closed: bool) -> str:
    """►► **Eine Kartenzahlung ist angefochten** – gebucht wird nichts (ob das Geld weg bleibt, entscheidet die Bank),
    aber ein Mensch muss es sofort wissen: Auftrag, Betrag und bis wann der Dienst Belege annimmt; danach, wie es
    ausging. Verloren heisst: die Zahlung steht im ERP noch, das Geld ist weg. ◄◄"""
    code = str(dispute.get("currency") or "").upper()
    paid = _paid_by(db, dispute.get("payment_intent"))
    voucher = db.get(Voucher, paid.voucher_id) if paid is not None and paid.voucher_id else None
    where = f"Auftrag {objects.obj_nr(payments.place_of(db, voucher))}" if voucher is not None else "unbekannter Auftrag"
    what = f"{where}, {code} {cur.money(_amount_of(dispute.get('amount'), code), code)}"
    if closed:
        end = {"won": "gewonnen, das Geld bleibt bei uns",
               "lost": "verloren, das Geld ist weg – im ERP steht die Zahlung noch"}.get(
                   str(dispute.get("status")), f"beendet ({dispute.get('status')})")
        report.error(f"Zahlungsdienst: Anfechtung {dispute.get('id')} {end} ({what})")
        return "reported"
    due = (dispute.get("evidence_details") or {}).get("due_by")
    until = f"bis {clock.day(datetime.fromtimestamp(int(due), timezone.utc))} " if due else ""
    report.error(f"Zahlungsdienst: Kartenzahlung angefochten ({what}) – {until}im Dashboard antworten, sonst ist das "
                 f"Geld weg (Anfechtung {dispute.get('id')})")
    return "reported"


#: Die Stände einer Erstattung, die heissen: das Geld ging nicht hinaus.
FAILED = ("failed", "canceled")


def _refund(db: Session, refund: dict[str, Any], intent: Any, meta: Any = None) -> str:
    """►► **Eine Erstattung als Rückzahlung buchen** – nur ``succeeded``, Beleg über die gebuchte Zahlung
    mit der Kennung ``intent``, Referenz = Kennung der Erstattung (``known``, wenn schon gebucht); was zu
    keiner Zahlung passt, meldet sich als Fehler – nie still verloren (nennt sie unseren Beleg, ist nur die Zahlung noch
    nicht da: ``unbooked``, der Dienst stellt noch einmal zu); eine gebuchte, die der Dienst
    danach ``failed`` bzw. ``canceled`` meldet, wird aufgehoben (``_came_back``). ◄◄"""
    ref = str(refund.get("id") or "")
    if refund.get("status") in FAILED and ref:
        booked = db.query(MoneyEvent).filter(MoneyEvent.reference == ref, MoneyEvent.kind == money.REFUND,
                                             MoneyEvent.method == money.ONLINE).first()
        if booked is not None:
            # Gebucht war sie, nun meldet der Dienst sie gescheitert – das Geld ist nicht draussen.
            return _came_back(db, booked, ref, str(refund.get("status")))
        return _refund_failed(db, refund) if ref else "pending"
    if refund.get("status") != "succeeded" or not ref:
        return "pending"
    paid = _paid_by(db, intent)
    voucher = db.get(Voucher, paid.voucher_id) if paid is not None and paid.voucher_id else None
    if paid is None and _ours(db, meta, refund.get("metadata")):
        report.warn(f"Zahlungsdienst: Erstattung {ref} kam vor ihrer Zahlung – der Dienst stellt sie noch einmal zu")
        return UNBOOKED
    if voucher is None or str(refund.get("currency") or "").upper() != voucher.currency:
        report.error(f"Zahlungsdienst: Erstattung {ref} passt zu keiner gebuchten Zahlung – nicht gebucht")
        return "unknown"
    _linked(db, refund)
    if payments.reference_problem(db, voucher.company_object_id, ref):
        return "known"
    try:
        with db.begin_nested():
            payments.refund(db, None, voucher, day=clock.today(),
                            amount=_amount_of(refund.get("amount"), voucher.currency), method=money.ONLINE,
                            payee=paid.payer_object_id, reference=ref, source=payments.STRIPE, card=paid.id)
    except Conflict as exc:
        if exc.code == "reference":
            return "known"
        report.error(f"Zahlungsdienst: Erstattung {ref} nicht gebucht – {exc.detail}")
        return UNBOOKED
    except Rejected as exc:
        report.error(f"Zahlungsdienst: Erstattung {ref} nicht gebucht – {exc.detail}")
        return UNBOOKED
    return "booked"


_ASKED_SQL = text("SELECT object_id, payload ->> 'voucher' FROM log WHERE event = :name "
                  "AND payload ->> 'refund' = :ref ORDER BY id LIMIT 1")
_KEYED_SQL = text("SELECT object_id, payload ->> 'voucher' FROM log WHERE event = :name "
                  "AND payload ->> 'key' = :key AND payload ->> 'voucher' = :voucher ORDER BY id LIMIT 1")


def _key_of(refund: dict[str, Any]) -> tuple[str, str]:
    """Schlüssel und Beleg aus den Metadaten einer im ERP ausgelösten Erstattung (leer: im Dashboard)."""
    meta = refund.get("metadata") or {}
    return str(meta.get("key") or ""), str(meta.get("voucher") or "")


def _asked(db: Session, refund: dict[str, Any]) -> Optional[Any]:
    """Die im ERP ausgelöste Erstattung zu dieser Meldung – über ihre Kennung (``money.refund_sent``, ältere:
    ``money.refund_requested``) oder den Schlüssel in den Metadaten; ``None``: im Dashboard ausgelöst."""
    ref = str(refund.get("id") or "")
    for name in (payments.REFUND_SENT, payments.REFUND_REQUESTED):
        row = db.execute(_ASKED_SQL, {"name": name, "ref": ref}).first() if ref else None
        if row is not None:
            return row
    key, voucher = _key_of(refund)
    return db.execute(_KEYED_SQL, {"name": payments.REFUND_REQUESTED, "key": key, "voucher": voucher}
                      ).first() if key else None


def _linked(db: Session, refund: dict[str, Any]) -> None:
    """Riss die Anfrage nach dem Dienst ab, fehlt ``money.refund_sent`` – die Meldung holt es nach (Schlüssel in
    den Metadaten), damit die ausgelöste Erstattung mit ihrer Buchung nicht mehr wartet."""
    ref = str(refund.get("id") or "")
    key, voucher = _key_of(refund)
    if not ref or not key or db.execute(_ASKED_SQL, {"name": payments.REFUND_SENT, "ref": ref}).first():
        return
    asked = db.execute(_KEYED_SQL, {"name": payments.REFUND_REQUESTED, "key": key, "voucher": voucher}).first()
    if asked is not None:
        events.event(db, payments.REFUND_SENT, asked[0], {"voucher": asked[1], "key": key, "refund": ref})


def _came_back(db: Session, booked: MoneyEvent, ref: str, status: str) -> str:
    """►► **Eine gebuchte Erstattung ist nachträglich gescheitert**: Gegenbuchung, Eintrag im Verlauf und Meldung, genau
    einmal. ◄◄ Am Auftrag steht danach wieder die Aufgabe, das Geld zurückzugeben."""
    place = payments.place_of(db, db.get(Voucher, booked.voucher_id))
    if payments.refund_came_back(db, booked, f"Die Erstattung mit Karte ist gescheitert ({ref})."):
        events.event(db, payments.REFUND_FAILED, place, {"voucher": booked.voucher_id, "refund": ref, "status": status,
                                                         "journal_no": booked.journal_no})
        report.error(f"Zahlungsdienst: Erstattung {ref} ist «{status}», die Buchung ist aufgehoben (Auftrag "
                     f"{objects.obj_nr(place)}) – das Geld ist noch bei uns, bitte noch einmal zurückzahlen")
    return "failed"


def _refund_failed(db: Session, refund: dict[str, Any]) -> str:
    """Eine im ERP ausgelöste Erstattung (``money.refund_requested``), die der Dienst ``failed`` bzw.
    ``canceled`` meldet: sie wartet nicht mehr («ausgelöst» verschwindet), das Ereignis ``money.refund_failed``
    sagt es im Verlauf, einmal; das Geld ist nicht draussen, gebucht wird nichts. Eine fremde bleibt ``pending``."""
    ref = str(refund.get("id") or "")
    asked = _asked(db, refund)
    if asked is None:
        return "pending"
    if db.execute(_ASKED_SQL, {"name": payments.REFUND_FAILED, "ref": ref}).first() is None:
        key = (refund.get("metadata") or {}).get("key")
        events.event(db, payments.REFUND_FAILED, asked[0], {"voucher": asked[1], "refund": ref, "key": key,
                                                            "status": refund.get("status")})
        report.warn(f"Zahlungsdienst: ausgelöste Erstattung {ref} ist «{refund.get('status')}» – nichts gebucht "
                    f"(Auftrag {objects.obj_nr(asked[0])})")
    return "failed"


def _plain(obj: Any) -> dict[str, Any]:
    """Ein Objekt des Dienstes als reine Daten – ein ``StripeObject`` ist kein ``dict``."""
    return obj.to_dict() if hasattr(obj, "to_dict") else dict(obj)


def _amount_of(value: Any, code: Any) -> Decimal:
    """Aus der kleinsten Einheit zurück – **in der Genauigkeit dieser Währung**.

    Die Gegenrichtung von ``_minor``, und dieselbe Falle: ein festes ``/ 100`` machte aus
    1000 Yen zehn.
    """
    return Decimal(str(value or 0)).scaleb(-cur.minor_units(code))
