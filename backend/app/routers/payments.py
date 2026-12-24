"""**Die eine Tür, durch die der Zahlungsdienst hereinruft.**

Ein Endpunkt, keine Anmeldung, eine Signaturprüfung. ``stripe_pay.handle_webhook`` prüft die
Signatur und bucht eine bezahlte Bezahlseite (``checkout.session.completed``, später bestätigt ``…async_payment_succeeded``) als Zahlung an ihrer
Rechnung – genau einmal (Neubau E3).

Der Router ist öffentlich – die Grenze zwischen «angemeldetes Personal» und «ein Fremder mit
einer Signatur» soll man an der Datei sehen.
"""

from fastapi import APIRouter, Header, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from ..core.actor import public
from ..core.database import DB
from ..services import stripe_pay

router = APIRouter(prefix="/api/v1/payments", tags=["payments"])


@router.post("/webhook", dependencies=[public("webhook")])
async def webhook(
    request: Request,
    stripe_signature: str = Header("", alias="Stripe-Signature"),
    db: Session = DB,
):
    """**Eine Rückmeldung des Zahlungsdienstes.**

    Der **rohe** Rumpf wird geprüft, nicht das geparste JSON: die Signatur gilt für die
    Bytes, und wer sie über ein neu serialisiertes Objekt prüfte, prüfte etwas anderes.

    Die Antwort ist ``200`` mit einem Wort, was geschehen ist – auch bei einem
    Ereignis, das uns nicht betrifft. Ein Fehlercode auf eine Meldung, die wir schlicht
    nicht lesen wollen, brächte den Dienst nur dazu, sie endlos erneut zuzustellen.
    **Eine Ausnahme**: unser Geld, das sich (noch) nicht buchen liess (``stripe_pay.UNBOOKED``) –
    ``500``, damit der Dienst dieselbe Meldung später noch einmal schickt.
    Ungültige Signaturen sind davon ausgenommen (400): das ist kein fremdes Ereignis,
    sondern ein fremder Absender.
    """
    raw = await request.body()
    status = await run_in_threadpool(_book, db, raw, stripe_signature or None)
    return JSONResponse({"status": status}, status_code=500 if status == stripe_pay.UNBOOKED else 200)


def _book(db: Session, raw: bytes, signature: str | None) -> str:
    """Prüfen und buchen – synchron, im Threadpool (nie in der Event-Loop)."""
    status = stripe_pay.handle_webhook(db, raw=raw, signature=signature)
    return status
