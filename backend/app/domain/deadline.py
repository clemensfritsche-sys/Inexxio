"""►►► **Fristen – rein** (Neubau E14; Zielbild Fassung 9 R54–R56, 6.7). ◄◄◄

Eine Frist ist «gültig bis» an einem Dokument. Am **Stück** zählt je Dokumentart nur das Dokument, das am längsten gilt –
das neue Zeugnis löst das alte von selbst ab. An **Person und Firma** zählt jedes für sich (zwei Policen sind zwei
Fristen), bis ein Mensch sagt, was es ablöst. ``lead`` Tage vorher wird sie eine Aufgabe «Starten» (am Papier
oder je Artikel einstellbar, Inhaber 21. und 31.12.2026). Das Prüfintervall füllt «gültig bis» nur vor (``propose``): das frühere von Datum +
Monate und Datum + Zählerintervall ÷ Stunden je Tag aus den letzten zwei Zählerständen (R55).

Rein: keine Datenbank.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_FLOOR, Decimal
from typing import Collection, Iterable, Optional

from ..core import clock

#: Vorlauf ohne Angabe am Papier und am Artikel (Tage).
LEAD_DEFAULT = 30
#: Weiter als so viele Jahre schlägt das Prüfintervall nichts vor.
YEARS_MAX = 20


@dataclass(frozen=True)
class Paper:
    """Ein Dokument mit «gültig bis» an einem Ding."""

    document: int       # Objektnummer
    thing: int          # Objektnummer
    art: str
    until: date


def current(papers: Iterable[Paper], by_itself: Collection[int] = (),
            replaced: Collection[tuple[int, int]] = ()) -> list[Paper]:
    """►► **Welche Fristen zählen** ◄◄ – jedes Dokument, das nicht abgelöst ist (``replaced``: Dokument, Ding). An den
    Dingen in ``by_itself`` (die Stücke) davon nur je Art das, das am längsten gilt (bei Gleichstand das jüngste)."""
    best: dict[tuple[int, str | int], Paper] = {}
    for p in papers:
        if (p.document, p.thing) in replaced:
            continue
        key = (p.thing, p.art) if p.thing in by_itself else (p.thing, p.document)
        have = best.get(key)
        if have is None or (p.until, p.document) > (have.until, have.document):
            best[key] = p
    return sorted(best.values(), key=lambda p: (p.until, p.document))


def replacements(old: Paper, counting: Iterable[Paper], endless: Iterable[Paper] = ()) -> list[Paper]:
    """►► **Was diese Frist ablösen kann** ◄◄ – Papiere am selben Ding, die selbst noch zählen und länger gelten; eines
    ohne Datum (``endless``, ``until`` = ``date.max``) nur bei gleicher Art. Gleiche Art zuoberst, dann das längste.
    Länger und selbst noch zählend: ein Kreis kann nicht entstehen."""
    found = [p for p in counting if p.thing == old.thing and p.until > old.until]
    found += [p for p in endless if p.thing == old.thing and p.art == old.art]
    return sorted(found, key=lambda p: (p.art != old.art, -p.until.toordinal(), -p.document))


def due_from(until: date, lead: Optional[int]) -> date:
    """Ab welchem Tag die Frist eine Aufgabe ist."""
    return until - timedelta(days=LEAD_DEFAULT if lead is None else lead)


@dataclass(frozen=True)
class Reading:
    """Ein Zählerstand an einem Tag (Betriebsstunden, Kilometer)."""

    day: date
    value: Decimal


def per_day(readings: Iterable[Reading]) -> Optional[Decimal]:
    """Wie viel je Tag – aus den letzten zwei Ständen an verschiedenen Tagen; ``None``: nicht bestimmbar (nur einer,
    oder der Zähler lief nicht vorwärts)."""
    rows = {r.day: r for r in readings}             # je Tag der jüngste (Reihenfolge der Eingabe)
    last = sorted(rows.values(), key=lambda r: r.day)[-2:]
    if len(last) < 2 or last[1].value <= last[0].value:
        return None
    return (last[1].value - last[0].value) / (last[1].day - last[0].day).days


@dataclass(frozen=True)
class Proposal:
    """Der Vorschlag für «gültig bis» – und woraus er kommt (``months`` · ``meter``)."""

    until: date
    by: str
    #: Der Zählerstand, bei dem es so weit ist (nur, wenn es einen Stand gibt).
    at_meter: Optional[Decimal] = None


def propose(base: date, months: Optional[int], meter: Optional[int], readings: list[Reading]) -> Optional[Proposal]:
    """►►► **«Gültig bis» vorschlagen** (R55) – das frühere von beiden; ohne Intervall ``None``. ◄◄◄ Nie weiter als
    ``YEARS_MAX`` Jahre; abgerundet auf den Tag."""
    last = max(readings, key=lambda r: r.day) if readings else None
    at = last.value + meter if last is not None and meter else None
    found: list[Proposal] = []
    if months:
        found.append(Proposal(clock.add_months(base, months), "months", at))
    rate = per_day(readings)
    if meter and rate:
        days = int((Decimal(meter) / rate).to_integral_value(ROUND_FLOOR))
        if days <= YEARS_MAX * 366:
            found.append(Proposal(base + timedelta(days=days), "meter", at))
    return min(found, key=lambda p: p.until) if found else None
