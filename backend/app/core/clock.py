"""►►► **Die eine Uhr: «jetzt» und «heute» in Europe/Zurich.** ◄◄◄

Gespeichert wird in UTC; was ein Mensch als Tag oder Uhrzeit liest (ein Papier, ein
Zeitstempel, ein Stichtag), gilt in der Zone der Gesellschaft. Der Server läuft in UTC –
``date.today()`` wäre zwischen Mitternacht und 01:00/02:00 der Vortag.
"""

from datetime import date, datetime, timezone
from typing import Optional, Union
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Europe/Zurich")


def utcnow() -> datetime:
    """Jetzt in UTC – so wird gespeichert. Die eine Quelle der Zeit: «jetzt» und «heute»
    fragen sie (ein Test setzt die Uhr hier)."""
    return datetime.now(timezone.utc)


def now() -> datetime:
    """Jetzt, in Europe/Zurich (mit Zone)."""
    return utcnow().astimezone(ZONE)


def today() -> date:
    """Der heutige Tag in Europe/Zurich."""
    return local_day(utcnow())


def local_day(value: datetime) -> date:
    """Der Tag eines Zeitpunkts in Europe/Zurich – gespeichert ist UTC."""
    return value.astimezone(ZONE).date()


def day(value: Optional[Union[date, datetime]]) -> str:
    """►► Ein Tag, wie ein Mensch ihn liest – «24.10.2026» (ein Zeitpunkt in Europe/Zurich);
    nichts → leer. ◄◄"""
    if value is None:
        return ""
    if isinstance(value, datetime):
        value = value.astimezone(ZONE) if value.tzinfo else value
    return value.strftime("%d.%m.%Y")


MONTHS = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September",
          "Oktober", "November", "Dezember")


def written(value: Optional[Union[date, datetime]]) -> str:
    """►► Ein Tag im Satz eines Briefs – «9. Januar 2027» (Inhaber 10.12.2026: «09.01.2027»
    wirkt technisch); nichts → leer. ◄◄"""
    if value is None:
        return ""
    if isinstance(value, datetime):
        value = value.astimezone(ZONE).date() if value.tzinfo else value.date()
    return f"{value.day}.\u00a0{MONTHS[value.month - 1]} {value.year}"   # «9.» bricht nie allein um


def stamp(value: datetime) -> str:
    """Tag und Uhrzeit in Europe/Zurich – «24.10.2026 14:05»."""
    return value.astimezone(ZONE).strftime("%d.%m.%Y %H:%M")
