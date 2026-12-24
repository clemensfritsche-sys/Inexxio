"""►►► **Überall abmelden** – jede Anmeldung einer Person endet, sofort. ◄◄◄

Gerufen vom Konto (``routers/auth``) und vom ERP-Datensatz (``routers/access``). Gespeichert wird EIN
Zeitpunkt (``UserProfile.sessions_since``); ``core/auth.assert_login`` weist jede Anmeldung davor ab.
Die Verbindungen mit Claude werden getrennt. **Passkeys bleiben** – mit ihnen meldet man sich wieder
an; einen unbekannten entfernt man daneben (das sagt der Dialog).
"""

from sqlalchemy.orm import Session

from ..core import clock
from ..models import UserProfile
from . import mcp


def end_all(db: Session, person: UserProfile) -> None:
    """Jede Anmeldung und jede Verbindung mit Claude beenden – auch die, mit der man es tut.

    Auf die ganze Sekunde abgerundet, wie ``auth_time`` im Token: wer sich in derselben Sekunde
    neu anmeldet, kommt hinein."""
    person.sessions_since = clock.utcnow().replace(microsecond=0)
    mcp.revoke_all(db, person)
    db.flush()
