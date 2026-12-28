"""►►► **Die Wiederholung eines Auftrags – rein** (Neubau E15; R73–R76, Zielbild 6.5 und 6.6). ◄◄◄

Ein Auftrag mit einer Wiederholung ist die **Wurzel** einer Kette: Lieferabo, Wartungsvertrag oder Mietvertrag. Er
selbst deckt den ersten Termin ab (``first``); jeder weitere Termin wird ein eigener Auftrag. Bei der **Miete** (eine
Position mit dem Steuercode «Vermietung») trägt jeder weitere Auftrag nur seinen Zeitraum und seine Rechnung.

* ``slot`` – der k-te Termin, vom ersten aus gerechnet (am 31. begonnen heisst: am letzten Tag des Monats).
* ``usual`` – wie lange es üblicherweise dauert: der zweitlängste der letzten acht Werte, bei ein bis zwei der längste.
  Kein Mittelwert: der wäre in der Hälfte der Fälle zu knapp.
* ``before`` – der n-te Arbeitstag vor einem Tag. Was ein Arbeitstag ist, sagt der Aufrufer.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Callable, Iterator, Optional, Sequence

from ..core import clock
from . import template as tpl

#: ►► **Der Takt** – Schlüssel → Wort, Monate (0 = eine Woche). ◄◄
EVERY: dict[str, tuple[str, int]] = {
    "week": ("wöchentlich", 0), "month": ("monatlich", 1), "quarter": ("vierteljährlich", 3),
    "half": ("halbjährlich", 6), "year": ("jährlich", 12)}
EVERY_WORDS: dict[str, str] = {k: w for k, (w, _) in EVERY.items()}

#: So viele der jüngsten Werte zählen (Läufe, Lieferzeiten).
LAST = 8
#: ►► **Die Reserve in Arbeitstagen** (eine Woche; Entscheid des Inhabers 22.12.2026) – der nächste Auftrag entsteht so
#: viel früher, als er üblicherweise dauert. Die EINE Stelle, an der sie steht. ◄◄
RESERVE = 5
#: ►► **Ohne Erfahrung** entsteht der nächste Auftrag so viele Tage vor dem Termin (Inhaber 28.12.2026) – nie vor dem
#: Termin davor. Die Inventur vom Dezember steht sonst schon im Januar da. ◄◄
EARLY = 30
#: So weit schaut «Ware fehlt» voraus (Tage) – weiter vorn liegt keine Lieferzeit.
AHEAD = 400
#: Ab so vielen Tagen vor dem Ende einer Miete ist die Rückgabe zu vereinbaren.
RETURN_DAYS = 14
#: Ab welcher Mahnstufe das Büro gefragt wird: Lieferabo «Lieferstopp?», Miete «Gerät zurückholen?» (R75).
STOP_AT, FETCH_AT = 2, 3
REASON_MAX = 500


@dataclass(frozen=True)
class Plan:
    """Was von einer Kette gilt: Takt, erster Termin (die Wurzel), Ende (leer = bis auf Widerruf), Miete?"""

    every: str
    first: date
    until: Optional[date] = None
    rent: bool = False


def slot(plan: Plan, k: int) -> date:
    """►► **Der k-te Termin** (0 = die Wurzel) – immer vom ersten aus, damit der 31. nicht zum 28. wird. ◄◄"""
    months = EVERY[plan.every][1]
    if not months:
        return plan.first + timedelta(days=7 * k)
    return clock.add_months(plan.first, months * k)


def slots(plan: Plan, last: date) -> Iterator[date]:
    """Die Termine nach der Wurzel, bis ``last`` und bis zum Ende der Kette."""
    end = min(last, plan.until) if plan.until is not None else last
    k = 1
    while (day := slot(plan, k)) <= end:
        yield day
        k += 1


def following(plan: Plan, day: date) -> date:
    """Der Termin nach ``day`` (einem Termin der Kette) – ohne Rücksicht auf das Ende."""
    k = 1
    while slot(plan, k) <= day:
        k += 1
    return slot(plan, k)


def period(plan: Plan, day: date) -> tuple[date, date]:
    """Der Zeitraum, der an ``day`` beginnt: bis zum Tag vor dem nächsten Termin."""
    return day, following(plan, day) - timedelta(days=1)


def ends(plan: Plan, today: date, count: int = 6) -> list[date]:
    """►► **Wann eine Miete enden kann** – die nächsten Enden eines Zeitraums ab heute. ◄◄"""
    k = 1
    while slot(plan, k) - timedelta(days=1) < today:
        k += 1
    return [slot(plan, k + i) - timedelta(days=1) for i in range(count)]


def usual(values: Sequence[int]) -> Optional[int]:
    """►►► **Wie lange es üblicherweise dauert** – ``values`` der Zeit nach, der jüngste zuletzt. ◄◄◄ Ab drei Werten der
    zweitlängste der letzten acht (ein Ausreisser zählt nicht), sonst der längste; ohne Wert ``None``."""
    last = sorted(values[-LAST:], reverse=True)
    if not last:
        return None
    return last[1] if len(last) >= 3 else last[0]


def before(day: date, n: int, works: Callable[[date], bool], floor: date) -> date:
    """►► **Der n-te Arbeitstag vor ``day``** (``day`` zählt nicht) – nie vor ``floor``. ◄◄"""
    at, left = day, n
    while left > 0 and at > floor:
        at -= timedelta(days=1)
        if works(at):
            left -= 1
    return max(at, floor)


def workdays(first: date, last: date, works: Callable[[date], bool]) -> int:
    """Die Arbeitstage von–bis, beide Tage zählen – mindestens einer (es wurde ja gearbeitet)."""
    days = (first + timedelta(days=i) for i in range((last - first).days + 1))
    return max(1, sum(1 for d in days if works(d)))


# ─── Regeln ─────────────────────────────────────────────────────────────────────────────────────────

def empty(content: dict[str, Any]) -> bool:
    """Eine Vorlage ohne Schritte, Stücke und Rechnung: ihr Auftrag wäre sofort erledigt."""
    return tpl.billing(content) == tpl.NONE and not tpl.steps(content) and tpl.start_pieces(content) == "none"


def start_problem(content: dict[str, Any], *, lines: int, rent: bool, every: str, due_days: int,
                  first: Optional[date], until: Optional[date]) -> Optional[tuple[str, str]]:
    """►► **Warum ein Auftrag sich nicht wiederholen kann** – (Feld, Satz) oder ``None``. ◄◄"""
    how = tpl.billing(content)
    if empty(content):
        return "every", "Die Vorlage hat weder Schritte noch Stücke noch eine Rechnung – es gäbe nichts zu tun."
    if rent and how == tpl.NONE:
        return "every", "Die Vorlage verrechnet nichts – eine Miete braucht eine Vorlage mit Rechnung."
    if how == tpl.DEPOSIT:
        return "every", "Mit Anzahlung wiederholt sich ein Auftrag nicht – eine Vorlage ohne Anzahlung wählen."
    if tpl.start_pieces(content) == "from":
        return "every", "Ein Auftrag, der mit einem Ausbau beginnt, wiederholt sich nicht."
    if not lines and how != tpl.NONE:
        return "every", "Der Auftrag hat keine Position – zuerst sagen, was geliefert oder vermietet wird und was es kostet."
    if first is None:
        return "first_on", "«Miete ab» fehlt." if rent else "Der erste Termin fehlt."
    if rent and due_days <= 0:
        return "every", "Eine Miete läuft auf Rechnung – die Zahlungsfrist ist länger als 0 Tage."
    if until is not None and until < first:
        return "until", "Das Ende liegt vor dem ersten Termin."
    if rent and until is not None:
        why = _period_end(Plan(every, first, None, True), until)
        return ("until", why) if why else None
    return None


def _period_end(plan: Plan, day: date) -> Optional[str]:
    """Eine Miete endet am letzten Tag eines Zeitraums – sonst der Satz mit dem nächsten."""
    end = ends(plan, day, 1)[0]
    return None if day == end else f"Eine Miete endet am Ende eines Zeitraums – das nächste ist der {end:%d.%m.%Y}."


def end_problem(plan: Plan, day: date, today: date) -> Optional[str]:
    """►► **Warum die Kette nicht an diesem Tag endet** (R76) – eine Miete endet nur am Ende eines Zeitraums. ◄◄"""
    if day < today:
        return "Das Ende liegt in der Vergangenheit – frühestens heute."
    if plan.until is not None and day >= plan.until:
        return f"Die Wiederholung endet schon am {plan.until:%d.%m.%Y}."
    return _period_end(plan, day) if plan.rent else None
