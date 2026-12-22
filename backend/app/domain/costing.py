"""►►► **Was ein Auftrag kostet – rein** (Neubau E14; Zielbild 6.9, Inhaber 21.12.2026: «echt, Leerlauf bei der
Firma»). ◄◄◄

Der **Arbeitssatz** ist gemessen, nicht gesetzt: die Lohnkosten der letzten zwölf Monate ÷ die gestempelten Stunden
derselben Monate, ein Satz je Gesellschaft. Miete, Büro und die Zeit ohne Auftrag stehen bei der Firma, nie im
Auftrag. Was keinen Preis hat, wird **genannt**, nie als 0 gerechnet.

Rein: keine Datenbank.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Iterable, Optional

CENT = Decimal("0.01")
#: Über so viele Monate wird der Satz gemessen.
WINDOW = 12
#: Lohnarten, die die Firma nichts kosten: durchgereicht (Familienzulage, Unfalltaggeld) oder kein Geld (Auto).
NOT_OURS = ("allowance_child", "allowance_education", "allowance_difference", "allowance_back_pay",
            "accident_allowance", "benefit_car")
#: Was neben dem Lohn dazukommt.
EXTRA = ("expenses", "flat_expenses")


def cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _sum(rows: Iterable[dict[str, Any]], kinds: tuple[str, ...]) -> Decimal:
    return sum((Decimal(r["amount"]) for r in rows if r["kind"] in kinds), Decimal(0))


def wage_cost(slip: dict[str, Any], thirteenth: bool = True) -> Decimal:
    """►►► **Was eine Abrechnung die Firma kostet**: Lohn ohne Durchgereichtes + Beiträge der Firma + Spesen. ◄◄◄
    Mit ``thirteenth`` trägt jeder Monat sein Zwölftel des 13. samt Beiträgen (für den Satz) – sonst zählt, was
    bezahlt wurde (für das Ergebnis eines Jahres)."""
    earn = slip["earnings"]
    gross = Decimal(slip["gross"]) - _sum(earn, NOT_OURS)
    employer = slip["employer"]
    fixed, social = Decimal(employer["bvg"]), Decimal(employer["total"]) - Decimal(employer["bvg"])
    if thirteenth:
        paid = gross
        gross = gross - _sum(earn, ("thirteenth",)) + Decimal(slip["sums"].get("base_13") or 0) / 12
        social = social * gross / paid if paid > 0 else social
    return cents(gross + social + fixed + _sum(slip.get("after_net") or [], EXTRA))


@dataclass(frozen=True)
class Rate:
    """Der Arbeitssatz: CHF je Stunde, aus wie vielen Monaten, was dahinter steht."""

    value: Optional[Decimal]
    months: int
    cost: Decimal
    minutes: int
    until: Optional[date] = None

    @property
    def provisional(self) -> bool:
        return self.months < WINDOW


def rate_of(costs: dict[date, Decimal], minutes: dict[date, int]) -> Rate:
    """►► **Der Satz** aus den Kosten je Monat und den gestempelten Minuten derselben Monate – ohne beides ``None``. ◄◄"""
    used = sorted(m for m in costs if minutes.get(m, 0) > 0)[-WINDOW:]
    cost, total = sum((costs[m] for m in used), Decimal(0)), sum(minutes[m] for m in used)
    value = cents(cost * 60 / total) if total else None
    return Rate(value, len(used), cost, total, used[-1] if used else None)


def window(until: date) -> tuple[date, date]:
    """Die zwölf ganzen Monate vor dem Monat von ``until``: (erster, letzter) – je der Monatserste."""
    n = until.year * 12 + until.month - 1
    first, last = divmod(n - WINDOW, 12), divmod(n - 1, 12)
    return date(first[0], first[1] + 1, 1), date(last[0], last[1] + 1, 1)


@dataclass
class Cost:
    """Ein Auftrag: Preis und Kosten in Franken, die Lücken mit Namen."""

    price: Decimal = Decimal(0)
    material: Decimal = Decimal(0)
    outside: Decimal = Decimal(0)
    labour: Decimal = Decimal(0)
    minutes: int = 0
    #: Je Lücke die Zeile, der sie fehlt (``price`` · ``material`` · ``labour``), und was fehlt.
    gaps: list[tuple[str, str]] = field(default_factory=list)

    @property
    def total(self) -> Decimal:
        return self.material + self.outside + self.labour

    @property
    def left(self) -> Decimal:
        return self.price - self.total

    @property
    def per_hour(self) -> Optional[Decimal]:
        """Was je Stunde bleibt, bevor die Arbeit bezahlt ist – so vergleicht man Aufträge."""
        return cents((self.left + self.labour) * 60 / self.minutes) if self.minutes else None

    def plus(self, other: "Cost") -> "Cost":
        """Zusammen mit einem Auftrag, der dazugehört (R46)."""
        return Cost(self.price + other.price, self.material + other.material, self.outside + other.outside,
                    self.labour + other.labour, self.minutes + other.minutes,
                    self.gaps + [g for g in other.gaps if g not in self.gaps])
