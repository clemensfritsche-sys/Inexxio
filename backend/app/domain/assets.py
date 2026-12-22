"""►►► **Abschreibung – rein** (Neubau E14, Inhaber 21.12.2026: «korrekt und richtig für die Buchhaltung»). ◄◄◄

Linear vom Anschaffungswert, monatsgenau ab Inbetriebnahme, bis 0.00, **je Stück** (OR 960 Abs. 1, 960a; DBG 62). Der
Satz ist die Hälfte des Normalsatzes auf dem Buchwert aus dem Merkblatt A 1995 der ESTV (so steht es dort für die
Abschreibung vom Anschaffungswert). Wer länger nutzt, wählt einen **tieferen** Satz mit Grund – nie einen höheren.
Dieselbe Zahl gilt für Buchhaltung, Steuer und die Kosten der Firma.

* kumuliert nach m Monaten = min(Wert, gerundet(Wert × Satz × m ÷ 12)); ein Monat ist die Differenz zweier
  kumulierter Werte – so geht die Summe immer auf.
* Der Monat der Inbetriebnahme zählt ganz, der Monat des Abgangs nicht.
* **Anfangsbestand** (1.1.2027): der Buchwert aus der Bilanz ist die Obergrenze, gerechnet wird vom ursprünglichen Wert.

Rein: keine Datenbank. Der Rahmen steht in ``docs/konzept/neubau/e14-termine-kosten.md``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, Optional

from .errors import Invalid
from .words import either

CENT = Decimal("0.01")
#: Ab diesem Netto je selbständig nutzbarem Stück wird aktiviert – eine Hausregel, kein Gesetz.
LIMIT = Decimal(1000)


@dataclass(frozen=True)
class Class:
    """Eine Klasse mit ihrem höchsten Satz in Prozent vom Anschaffungswert."""

    word: str
    rate: Decimal


#: ►► **Die Klassen** – Merkblatt A 1995 der ESTV, Geschäftliche Betriebe, halber Satz. ◄◄
CLASSES: dict[str, Class] = {
    "machine": Class("Maschine, Apparat", Decimal("15")),
    "trailer": Class("Anhänger", Decimal("15")),
    "vehicle": Class("Motorfahrzeug", Decimal("20")),
    "it": Class("Büromaschine, Computer, Software", Decimal("20")),
    "measuring": Class("Mess- und Prüfgerät", Decimal("20")),
    "tool": Class("Werkzeug, Gerät, Gerüst", Decimal("22.5")),
    "furniture": Class("Mobiliar, Einrichtung", Decimal("12.5")),
    "building": Class("Gewerbebau (ohne Land)", Decimal("4")),
}


@dataclass(frozen=True)
class Post:
    """Ein Posten am Stück: die Anschaffung oder eine wertvermehrende Investition."""

    value: Decimal
    rate: Decimal                          # Prozent vom Wert im Jahr
    start: date                            # in Betrieb ab bzw. Stichtag des Anfangsbestands
    opening: Optional[Decimal] = None      # Buchwert am Stichtag (nur Anfangsbestand)


def _cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def month_of(day: date) -> date:
    return day.replace(day=1)


def months(start: date, month: date) -> int:
    """Wie viele Monate bis und mit ``month`` zählen – der Monat des Beginns ganz."""
    return max((month.year - start.year) * 12 + month.month - start.month + 1, 0)


def cumulated(post: Post, month: date, end: Optional[date] = None) -> Decimal:
    """►► **Kumuliert abgeschrieben** bis und mit ``month``; ab dem Monat des Abgangs ``end`` kommt nichts dazu. ◄◄"""
    n = months(post.start, month)
    if end is not None:
        n = min(n, max(months(post.start, end) - 1, 0))
    top = post.value if post.opening is None else post.opening
    return min(top, _cents(post.value * post.rate * n / 1200))


def cost_of(post: Post) -> Decimal:
    """Womit der Posten in unseren Büchern beginnt."""
    return post.value if post.opening is None else post.opening


def due(posts: Iterable[Post], month: date, end: Optional[date] = None) -> Decimal:
    """Kumuliert abgeschrieben über alle Posten eines Stücks."""
    return sum((cumulated(p, month, end) for p in posts), Decimal(0))


def book_value(posts: list[Post], month: date, end: Optional[date] = None) -> Decimal:
    """Der Buchwert Ende ``month`` – ab dem Monat des Abgangs 0."""
    if end is not None and month_of(end) <= month_of(month):
        return Decimal(0)
    return sum((cost_of(p) for p in posts if month_of(p.start) <= month_of(month)), Decimal(0)) - due(posts, month)


def result(posts: list[Post], end: date, proceeds: Decimal) -> Decimal:
    """►► **Gewinn (+) oder Verlust (−) beim Abgang**: Nettoerlös − Buchwert. ◄◄"""
    return proceeds - (sum((cost_of(p) for p in posts), Decimal(0)) - due(posts, end, end))


def post_problem(kind: str, value: Decimal, rate: Decimal, opening: Optional[Decimal],
                 reason: Optional[str]) -> Optional[tuple[str, str]]:
    """►► **Warum ein Posten so nicht geht** – (Feld, Satz) oder ``None``. ◄◄"""
    found = CLASSES.get(kind)
    if found is None:
        return "asset_class", f"Welche Klasse? {either([c.word for c in CLASSES.values()])}."
    if value <= 0:
        return "value", "Der Anschaffungswert ist über 0 – was nichts kostete, wird nicht abgeschrieben."
    if rate <= 0 or rate > found.rate:
        return "rate", f"Höchstens {found.rate.normalize():f} % im Jahr für «{found.word}» (Merkblatt A der ESTV)."
    if rate < found.rate and not reason:
        return "reason", "Ein tieferer Satz braucht einen Grund, etwa die erwartete Nutzungsdauer."
    if opening is not None and not 0 <= opening <= value:
        return "opening", "Der Buchwert am Stichtag liegt zwischen 0 und dem Anschaffungswert."
    return None


def assert_post(kind: str, value: Decimal, rate: Decimal, opening: Optional[Decimal], reason: Optional[str]) -> None:
    why = post_problem(kind, value, rate, opening, reason)
    if why:
        raise Invalid(why[1], field=why[0])
