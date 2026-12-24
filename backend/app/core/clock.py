"""►►► **Die eine Uhr: «jetzt» und «heute» in Europe/Zurich.** ◄◄◄

Gespeichert wird in UTC; was ein Mensch als Tag oder Uhrzeit liest (ein Papier, ein
Zeitstempel, ein Stichtag), gilt in der Zone der Gesellschaft. Der Server läuft in UTC –
``date.today()`` wäre zwischen Mitternacht und 01:00/02:00 der Vortag.
"""

from calendar import monthrange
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


def month_of(day: date) -> date:
    """►► **Der Monat eines Tages – sein Erster.** ◄◄ So steht ein Monat überall (Buchungsperiode, Kurs, Lohnmonat)."""
    return day.replace(day=1)


def month_end(day: date) -> date:
    """Der letzte Tag des Monats von ``day``."""
    return day.replace(day=monthrange(day.year, day.month)[1])


def add_months(day: date, months: int) -> date:
    """Derselbe Tag ganze Monate später (minus: früher) – am Monatsende der letzte Tag, den es gibt
    (31.1. + 1 → 28./29.2.)."""
    y, m = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(y, m + 1, min(day.day, monthrange(y, m + 1)[1]))


def next_month(day: date) -> date:
    """Der Erste des Monats nach dem von ``day``."""
    return add_months(month_of(day), 1)


def prev_month(day: date) -> date:
    """Der Erste des Monats vor dem von ``day``."""
    return add_months(month_of(day), -1)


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


#: Die Monate in den Sprachen, in denen wir nach aussen schreiben (``domain/tongue``), wie sie im Satz stehen.
MONTHS_IN = {
    "fr": ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"),
    "en": ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"),
    "it": ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre",
           "dicembre"),
}


def written(value: Optional[Union[date, datetime]], lang: str = "de") -> str:
    """►► Ein Tag im Satz eines Briefs – «9. Januar 2027» (Inhaber 10.12.2026: «09.01.2027»
    wirkt technisch), in der Sprache ``lang`` («1er janvier 2027», «9 January 2027»); nichts → leer. ◄◄"""
    if value is None:
        return ""
    if isinstance(value, datetime):
        value = value.astimezone(ZONE).date() if value.tzinfo else value.date()
    if lang in MONTHS_IN:
        first = {"fr": "1er", "it": "1°"}.get(lang, "1")
        return f"{first if value.day == 1 else value.day}\u00a0{MONTHS_IN[lang][value.month - 1]} {value.year}"
    return f"{value.day}.\u00a0{MONTHS[value.month - 1]} {value.year}"   # «9.» bricht nie allein um


def stamp(value: datetime) -> str:
    """Tag und Uhrzeit in Europe/Zurich – «24.10.2026 14:05»."""
    return value.astimezone(ZONE).strftime("%d.%m.%Y %H:%M")
