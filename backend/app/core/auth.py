"""Anmeldung: das Firebase-ID-Token prüfen, die Person dazu finden oder anlegen.

►►► **Eine unbestätigte Adresse bekommt nichts** ◄◄◄: angelegt, übernommen (eine Person mit
dieser E-Mail), auf eine neue E-Mail umgestellt und zum Admin befördert wird nur mit
``email_verified`` im Token. Magic Link und Google bestätigen die Adresse; eine Anmeldung mit
Passkey trägt die Angaben des bestehenden Firebase-Kontos und findet die Person über die UID.

**Eine Anmeldung läuft ab** (``assert_login``): nach ``policy.login_days`` Tagen und mit «Überall
abmelden» (``sessions_since``). Gezählt ab ``auth_time`` – dem Augenblick der Anmeldung, den ein
erneuertes Token behält.
"""

from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from typing import Optional

import firebase_admin
from firebase_admin import auth as firebase_auth, credentials
from fastapi import Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from .actor import act
from .config import get_settings
from .database import DB
from ..models import UserProfile
from ..services import people
from ..domain import policy
from ..domain.errors import Forbidden, Unauthorized
from . import clock, report

settings = get_settings()
security = HTTPBearer(auto_error=False)

#: Die Person, für die gerade ein **Handgriff** läuft (``services/handgriff``) – gesetzt nur dort,
#: nie aus einer Anfrage von aussen. Die Route sieht sie wie nach einer Anmeldung und prüft ihre
#: Rechte wie immer.
ACTING: ContextVar[Optional[UserProfile]] = ContextVar("acting_person", default=None)
_firebase_initialized = False

#: Der Satz für jede Abweisung einer unbestätigten Adresse.
UNVERIFIED = ("Die E-Mail-Adresse «{email}» ist nicht bestätigt – bitte über den "
              "Anmeldelink per E-Mail anmelden.")

#: Der Code einer Anmeldung, die nicht mehr gilt – die Oberfläche meldet ab und führt zur Anmeldung.
LOGIN_AGAIN = "login_again"


def _init_firebase() -> None:
    global _firebase_initialized
    if _firebase_initialized:
        return
    try:
        if settings.firebase_service_account_path:
            cred = credentials.Certificate(settings.firebase_service_account_path)
            firebase_admin.initialize_app(cred)
        elif settings.firebase_project_id:
            firebase_admin.initialize_app(options={"projectId": settings.firebase_project_id})
        else:
            firebase_admin.initialize_app()
        _firebase_initialized = True
    except ValueError:
        _firebase_initialized = True


def _verified(decoded: dict) -> bool:
    return decoded.get("email_verified") is True


def is_initial_admin(email: str) -> bool:
    """Ist das die Adresse des ersten Admins (``initial_admin_email``)?"""
    return bool(settings.initial_admin_email
                and people.normalize_email(email) == people.normalize_email(settings.initial_admin_email))


def _founds(db: Session, email: str) -> bool:
    """►► **Von selbst Admin wird nur ``initial_admin_email`` – und nur, solange es gar keinen Admin gibt.** ◄◄
    Danach vergibt jede Rolle ein Admin im ERP, auch die dieser Adresse."""
    return is_initial_admin(email) and not people.has_admin(db)


def _create_user(db: Session, uid: str, email: str, decoded: dict) -> UserProfile:
    """Eine neue Person zur bestätigten Adresse (``people.ensure``). ``user`` = darf nicht ins
    ERP; Admin wird nur der erste (``_founds``)."""
    role = policy.ADMIN_ROLE if _founds(db, email) else policy.USER_ROLE
    name = (decoded.get("name") or "").strip().split(maxsplit=1)
    user = people.ensure(db, email, uid=uid, role=role,
                         first=name[0] if name else None,
                         last=name[1] if len(name) > 1 else None,
                         photo_url=decoded.get("picture"))
    db.flush()
    db.refresh(user)
    return user


def _verify_firebase_token(token: str) -> dict:
    """Das ID-Token prüfen und seine Angaben zurückgeben – wirft bei einem ungültigen."""
    _init_firebase()
    return firebase_auth.verify_id_token(token)


def _resolve_user(db: Session, uid: str, email: str, decoded: dict) -> UserProfile:
    """Die Person zu dieser Anmeldung: über die UID, sonst über die **bestätigte** E-Mail
    (eine intern angelegte Person, ein Firebase-Reset), sonst neu – ebenfalls nur bestätigt."""
    user = db.query(UserProfile).filter(UserProfile.firebase_uid == uid).first()
    if user is None:
        if not email or not _verified(decoded):
            raise Forbidden(UNVERIFIED.format(email=email or "ohne Adresse"))
        user = people.by_email(db, email)
        if user is not None:
            user.firebase_uid = uid
            db.flush()
    if user is None:
        return _create_user(db, uid, email, decoded)
    return user


def _login_time(decoded: dict) -> Optional[datetime]:
    at = decoded.get("auth_time")
    return datetime.fromtimestamp(int(at), timezone.utc) if isinstance(at, (int, float)) else None


def assert_login(user: UserProfile, decoded: dict) -> None:
    """►►► **Gilt diese Anmeldung noch?** ◄◄◄ Nicht mehr nach «Überall abmelden» und nicht mehr nach
    ``policy.login_days`` Kalendertagen; ohne Zeitpunkt der Anmeldung nie. 401 mit ``LOGIN_AGAIN``:
    ein erneuertes Token hilft nicht, nur eine neue Anmeldung."""
    at = _login_time(decoded)
    if at is not None and user.sessions_since is not None and at < user.sessions_since:
        raise Unauthorized("Sie wurden überall abgemeldet. Bitte neu anmelden.", code=LOGIN_AGAIN)
    if at is None or clock.local_day(at) + timedelta(days=policy.login_days(user)) <= clock.today():
        raise Unauthorized("Bitte neu anmelden.", code=LOGIN_AGAIN)


def _sync_user_profile(db: Session, user: UserProfile, email: str, decoded: dict) -> None:
    """Rolle, E-Mail, Bild, Anmeldeweg und letzte Anmeldung wie im Token – geschrieben nur bei
    einer Änderung. Befördert und umgestellt wird nur mit bestätigter Adresse."""
    from ..services import portrait
    changed = False
    verified = _verified(decoded)
    if not policy.is_admin(user) and verified and _founds(db, email):
        user.role = policy.ADMIN_ROLE
        changed = True
    # Die Anmelde-E-Mail ändert das Konto über einen Bestätigungslink an die NEUE Adresse
    # (``verifyBeforeUpdateEmail``); hier landet sie mit dem Token – dieselbe Regel wie vor
    # dem Link (``people.email_problem``).
    email = people.normalize_email(email)
    if (verified and email and user.email != email
            and people.email_problem(db, user, email) is None):
        user.email = email
        changed = True
    new_photo = decoded.get("picture")
    if new_photo and user.photo_url != new_photo and not portrait.follows_mailbox(db, user):
        user.photo_url = new_photo
        changed = True
    # Die jüngste Anmeldung zählt, nur vorwärts: zwei Browser mit je eigener Anmeldung
    # schreiben sonst bei jeder Anfrage hin und her – jede eine Zeile im Log (Befund N1).
    # google.com | emailLink | custom (= Passkey, ein Custom Token von uns)
    provider = (decoded.get("firebase") or {}).get("sign_in_provider")
    login = _login_time(decoded)
    if login is not None and (user.last_login_at is None or login > user.last_login_at):
        user.last_login_at = login
        if provider:
            user.last_sign_in_provider = provider
        changed = True
    elif login is None and provider and user.last_sign_in_provider is None:
        user.last_sign_in_provider = provider
        changed = True
    if changed:
        db.flush()


def get_current_user(
    request: Request,
    credentials_: HTTPAuthorizationCredentials = Depends(security),
    db: Session = DB,
) -> UserProfile:
    """Die angemeldete Person. Nur ein ungültiges Token oder eine abgelaufene Anmeldung ist 401 – ein
    Fehler beim Anlegen oder Abgleichen bleibt ein Serverfehler."""
    acting = ACTING.get()
    if acting is not None:
        act(db, "person", acting.object_id, "handgriff")
        return acting
    if not credentials_:
        raise Unauthorized("Nicht angemeldet.")
    return person_of(db, credentials_.credentials)


get_current_user.log_actor = True       # der Wächter: diese Abhängigkeit setzt den Handelnden


def person_of(db: Session, token: str) -> UserProfile:
    """Die Person zu einem Token – für jede Anfrage, und für die Leitung beim Diktieren (``services/dictation``: ein
    WebSocket trägt keinen Kopf mit Token)."""
    try:
        decoded = _verify_firebase_token(token)
    except Exception as e:
        report.warn(f"token verification failed: {e}")   # nie in die Antwort
        raise Unauthorized("Die Anmeldung ist abgelaufen oder ungültig – bitte neu anmelden.")

    uid = decoded["uid"]
    email = decoded.get("email", "")
    # Wer handelt (``core/actor``): beim Finden/Anlegen das System, beim Abgleich aus dem
    # Token die Person selbst, danach die Person in der Oberfläche.
    act(db, "system", None, "login")
    user = _resolve_user(db, uid, email, decoded)
    assert_login(user, decoded)
    act(db, "person", user.object_id, "login")
    _sync_user_profile(db, user, email, decoded)
    act(db, "person", user.object_id, "ui")
    return user


def maybe_user(
    request: Request,
    credentials_: HTTPAuthorizationCredentials = Depends(security),
    db: Session = DB,
) -> Optional[UserProfile]:
    """►► **Wer angemeldet ist – oder niemand.** Für die eine öffentliche Seite, die angemeldet
    mehr zeigt (der Link einer Mail, ``routers/public_documents``): ein fehlendes, abgelaufenes
    oder unbestätigtes Token ist kein Fehler, nur «niemand» – dann handelt, wer von aussen kommt. ◄◄"""
    if not credentials_ or ACTING.get() is not None:
        return None
    try:
        return get_current_user(request, credentials_, db)
    except (Unauthorized, Forbidden):
        act(db, "external", None, "link")
        return None


def _door(action: str):
    """Eine Tür einer Route – die Regel steht in ``policy.RULES``, nicht hier."""
    def checker(user: UserProfile = Depends(get_current_user)) -> UserProfile:
        policy.require(user, action)
        return user
    return checker


require_admin = _door("admin")
require_employee = _door("erp")
