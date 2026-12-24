"""►►► **Der Anmeldelink – im Kleid des Hauses.** ◄◄◄

Wer sich mit seiner E-Mail anmeldet, bekommt einen Link. Firebase könnte ihn selbst schicken –
von einer fremden Adresse, im Kleid von Google. Hier schickt ihn **das Haus**: derselbe Link
(Firebase erzeugt ihn, ``generate_sign_in_with_email_link``), aber in der einen Mail-Vorlage
(``mail_layout.compose``), aus dem Postfach der Gesellschaft zum Land des Besuchers
(``newsletter.sending_channel``).

**Für Personal schickt ihn Firebase** (``by_firebase``): direkt an die Adresse der Person, nicht über
das Postfach der Gesellschaft. Der Server stösst es an, die Antwort bleibt für alle dieselbe.

**Nichts scheitert still, nichts hängt daran**: ist kein Postfach verbunden oder geht die Mail
nicht hinaus, sagt ``send`` ``False`` – dann schickt die Oberfläche den Link wie bisher über
Firebase (``frontend/src/lib/firebase.sendMagicLink``). Angelegt wird nichts: kein Verlauf, keine
Person – die Person entsteht wie immer bei der ersten Anmeldung (``core/auth``).
"""

import re

from firebase_admin import auth as firebase_auth
from sqlalchemy.orm import Session

from ..core import report
from ..core.config import get_settings
from ..domain import policy
from . import auto_mail, mail_layout, people

#: So lange darf Firebase für den Versand brauchen (Sekunden).
TIMEOUT = 20

WORDS = {
    # ►► Kurz und nett, nur was man wissen muss (Inhaber 10.12.2026): keine Stunde, kein «ohne
    # Passwort», kein Hinweis darunter. ◄◄
    "de": {"subject": "Ihr Link zum Anmelden",
           "lead": "Guten Tag\n\nMit diesem Knopf sind Sie gleich angemeldet.",
           "button": "Anmelden"},
    "fr": {"subject": "Votre lien de connexion",
           "lead": "Bonjour\n\nAvec ce bouton, vous êtes connecté en un instant.",
           "button": "Se connecter"},
    "en": {"subject": "Your sign-in link",
           "lead": "Hello\n\nThis button signs you in right away.",
           "button": "Sign in"},
    "it": {"subject": "Il suo link di accesso",
           "lead": "Buongiorno\n\nCon questo pulsante accede subito.",
           "button": "Accedi"},
}


#: ►► **Der Anmelde-Code in einem Text** – ``oobCode=…``, auch in eine andere Adresse eingepackt (``%3D``). Wer ihn
#: hat, meldet sich an; er steht darum in keinem Verlauf (Migration 242 nahm ihn aus dem Bestand). ◄◄
_CODE = re.compile(r"(oobCode(=|%3D|%253D))[A-Za-z0-9_-]+", re.I)


def carries_code(text: str) -> bool:
    """Trägt dieser Text einen Anmelde-Code?"""
    return _CODE.search(text) is not None


def without_code(text: str) -> str:
    """Derselbe Text, an der Stelle des Codes ``[entfernt]``."""
    return _CODE.sub(r"\1[entfernt]", text)


def continue_url(lang: str = "de") -> str:
    """Wohin der Link führt – immer die eigene Seite, nie eine Adresse aus der Anfrage; die Sprache
    steht immer darin (vor dem ``lang``, das Firebase selbst anhängt)."""
    return f"{get_settings().frontend_base_url.rstrip('/')}/login/verify?lang={lang}"


def make_link(email: str, lang: str = "de") -> str:
    """Der Anmeldelink, wie ihn Firebase selbst verschicken würde."""
    from ..core.auth import _init_firebase
    _init_firebase()
    settings = firebase_auth.ActionCodeSettings(url=continue_url(lang), handle_code_in_app=True)
    return firebase_auth.generate_sign_in_with_email_link(email, settings)


def for_staff(db: Session, email: str) -> bool:
    """Gehört die Adresse zum Personal – oder ist sie die des ersten Admins?"""
    from ..core.auth import is_initial_admin
    return is_initial_admin(email) or policy.is_staff(people.by_email(db, email))


def by_firebase(email: str, lang: str = "de") -> bool:
    """►► **Firebase verschickt den Link selbst** – derselbe Aufruf wie ``make_link``, nur kommt der Link
    nicht zurück, sondern geht an die Adresse. ◄◄ ``False``: nicht hinausgegangen, dann macht dasselbe
    der Browser (``frontend/src/lib/firebase.sendMagicLink``)."""
    import firebase_admin
    from google.auth.transport.requests import AuthorizedSession
    from ..core.auth import _init_firebase
    try:
        _init_firebase()
        app = firebase_admin.get_app()
        with AuthorizedSession(app.credential.get_credential()) as http:
            http.post(f"https://identitytoolkit.googleapis.com/v1/projects/{app.project_id}/accounts:sendOobCode",
                      json={"requestType": "EMAIL_SIGNIN", "email": email, "continueUrl": continue_url(lang),
                            "canHandleCodeInApp": True},
                      headers={"X-Firebase-Locale": lang}, timeout=TIMEOUT).raise_for_status()
        return True
    except Exception as exc:  # nicht erreichbar oder abgewiesen – der Browser versucht es
        report.warn(f"LOGIN link not sent by Firebase: {type(exc).__name__}")
        return False


def compose(db: Session, channel: str, link: str, lang: str = "de") -> mail_layout.Mail:
    """Die Mail: Überschrift, ein Satz, ein Knopf – unterschrieben von der Gesellschaft."""
    from . import outbox
    w = WORDS[lang]
    action = mail_layout.Action(title="", text="", label=w["button"], url=link)
    return mail_layout.compose(w["subject"], w["lead"], outbox.firm(db, channel), None,
                               extra=mail_layout.Extra(action=action), lang=lang)


def send(db: Session, email: str, country: str | None = None, lang: str = "de") -> bool:
    """►► Den Anmeldelink im Kleid des Hauses schicken. ``False`` = nicht hinausgegangen
    (kein Postfach, zu viele an diese Adresse – ``auto_mail`` –, Firebase oder Gmail nicht erreichbar) – die
    Oberfläche nimmt dann den Weg über Firebase. ◄◄ Personal bekommt ihn von Firebase (``by_firebase``); gefragt
    wird erst nach dem Postfach und der Zählung, damit die Antwort für alle dieselbe ist."""
    from . import mailbox
    from .newsletter import sending_channel
    channel = sending_channel(db, country)
    if channel is None or not auto_mail.allow(db, "login", email):
        return False
    if for_staff(db, email):
        return by_firebase(email, lang)
    try:
        link = make_link(email, lang)
    except Exception as exc:  # Firebase nicht erreichbar oder Adresse abgewiesen
        report.warn(f"LOGIN link not generated: {type(exc).__name__}")
        return False
    return mailbox.send_direct(db, channel, email, WORDS[lang]["subject"], compose(db, channel, link, lang))
