"""►►► **Automatische Mails an Fremde – höchstens so viele je Adresse.** ◄◄◄

Zwei Mails schickt das Haus an eine Adresse, die irgendjemand eintippt: den Anmeldelink und die Bestätigung des
Formulars. Gezählt wird je Zieladresse **in der Datenbank** (``auto_mails``, nur eine Prüfsumme der Adresse) – über alle
Instanzen und Neustarts. Darüber geht diese eine Mail nicht hinaus, sonst nichts: der Anmeldelink kommt dann über
Firebase, die Anfrage ist gespeichert. Was ein Mensch sendet (Offerte, Rechnung, Rundschreiben), zählt nie.
"""

from __future__ import annotations

import zlib
from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..core import clock, locks, signed
from ..models import AutoMail

_HOUR, _DAY = timedelta(hours=1), timedelta(days=1)
#: Je Art: so viele je Zeitraum.
LIMITS: dict[str, tuple[tuple[timedelta, int], ...]] = {
    "login": ((_HOUR, 3), (_DAY, 10)),
    "inquiry": ((_DAY, 1),),
}


def allow(db: Session, kind: str, email: str) -> bool:
    """►► Darf noch eine solche Mail an diese Adresse? – und zählt sie. ◄◄"""
    who = signed.fingerprint(f"{kind}:{email.strip().lower()}")
    locks.xact(db, locks.AUTO_MAIL, zlib.crc32(who.encode()))       # zwei Anfragen zugleich zählen nacheinander
    now = clock.utcnow()
    for span, limit in LIMITS[kind]:
        sent = db.execute(select(func.count()).select_from(AutoMail).where(
            AutoMail.recipient == who, AutoMail.kind == kind, AutoMail.created_at > now - span)).scalar_one()
        if sent >= limit:
            return False
    db.add(AutoMail(kind=kind, recipient=who, created_at=now))
    db.flush()
    return True


def prune(db: Session) -> int:
    """Im Takt: Zeilen, die für keine Grenze mehr zählen."""
    return db.execute(delete(AutoMail).where(AutoMail.created_at < clock.utcnow() - _DAY)).rowcount or 0
