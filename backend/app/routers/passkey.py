"""Passkey-Endpunkte (WebAuthn/FIDO2) unter ``/api/v1/auth/passkeys``.

Registrierung + Verwaltung erfordern eine Anmeldung (``get_current_user``); die
eigentliche **Anmeldung** per Passkey ist naturgemäss unauthentifiziert (sie ersetzt
ja die Anmeldung) und liefert einen Firebase Custom Token zurück.
"""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from ..core.auth import get_current_user
from ..core.actor import public
from ..core.database import DB
from ..models import UserProfile
from ..schemas.passkey import (
    PasskeyLoginResult,
    PasskeyLoginVerify,
    PasskeyRegisterVerify,
    PasskeyResponse,
)
from ..services import passkey, visitor
from ..domain.errors import TooMany

router = APIRouter(prefix="/api/v1/auth/passkeys", tags=["passkeys"])

#: Anmelde-Challenges je Absender und Stunde – ein ganzes Büro teilt sich oft eine Adresse.
LOGIN_LIMIT = 30
#: … und insgesamt: eine Challenge ist eine kleine Zeile und verfällt nach 5 Minuten – so hoch, dass viele
#: Versuche eines Einzelnen niemanden aussperren.
LOGIN_TOTAL = 3000


# ── Registrierung (angemeldet) ────────────────────────────────────────────────

@router.post("/register/options")
def register_options(
    request: Request,
    current_user: UserProfile = Depends(get_current_user),
    db: Session = DB,
) -> dict:
    """Registrierungs-Optionen (Challenge) für ``navigator.credentials.create``."""
    return passkey.begin_registration(db, current_user, request)


@router.post("/register/verify", response_model=PasskeyResponse)
def register_verify(
    data: PasskeyRegisterVerify,
    request: Request,
    current_user: UserProfile = Depends(get_current_user),
    db: Session = DB,
):
    """Registrierung abschliessen: Attestation prüfen und Passkey speichern."""
    return passkey.complete_registration(
        db, current_user, request, data.credential, data.device_name
    )


@router.get("", response_model=list[PasskeyResponse])
def list_passkeys(
    current_user: UserProfile = Depends(get_current_user),
    db: Session = DB,
):
    """Die registrierten Passkeys des angemeldeten Nutzers (Verwaltung im Konto)."""
    return passkey.list_passkeys(db, current_user)


@router.delete("/{passkey_id}", status_code=204)
def delete_passkey(
    passkey_id: int,
    current_user: UserProfile = Depends(get_current_user),
    db: Session = DB,
):
    """Einen Passkey entfernen (Soft-Delete)."""
    passkey.delete_passkey(db, current_user, passkey_id)
    return Response(status_code=204)


# ── Anmeldung (passwortlos, unauthentifiziert) ────────────────────────────────

@router.post("/login/options", dependencies=[public("login")])
def login_options(request: Request, db: Session = DB) -> dict:
    """Anmelde-Optionen (Challenge) für ``navigator.credentials.get`` – usernamelos. Jede
    Challenge ist eine Zeile: begrenzt je Absender wie jede öffentliche Tür
    (``services/visitor``)."""
    if not visitor.allow_send("passkey", request, LOGIN_LIMIT, total=LOGIN_TOTAL):
        raise TooMany("Zu viele Anmeldeversuche in kurzer Zeit – bitte "
                                        "später noch einmal.")
    return passkey.begin_authentication(db, request)


@router.post("/login/verify", response_model=PasskeyLoginResult, dependencies=[public("login")])
def login_verify(
    data: PasskeyLoginVerify,
    request: Request,
    db: Session = DB,
):
    """Anmeldung abschliessen: Assertion prüfen → Firebase Custom Token zurückgeben."""
    token = passkey.complete_authentication(db, request, data.credential)
    return PasskeyLoginResult(firebase_token=token)
