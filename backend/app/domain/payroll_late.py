"""►►► **Was eine abgeschlossene Abrechnung heute anders rechnete** – rein, nur Beträge. ◄◄◄

Verglichen wird je Lohnart, nie der Text: ein anderer Satz auf dem Papier ist kein anderer Lohn (Soll
``tests/payroll_cases/d3_soll.md`` §1.10). ``drift`` ist der Hinweis im Lauf für einen gewöhnlichen Monat.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Any, Mapping, Optional

from .number import grouped

ZERO = Decimal(0)
#: Die Teile einer Abrechnung mit Zeilen und ihr Vorzeichen in der Auszahlung.
PARTS = (("earnings", 1), ("deductions", -1), ("after_net", 1))
Slip = Mapping[str, Any]


def amounts(slip: Slip) -> dict[tuple[str, str], Decimal]:
    """►► **Die Beträge einer Abrechnung** – (Teil, Lohnart) → Summe, die Firma je Beitrag; ohne Nullen. ◄◄"""
    out: dict[tuple[str, str], Decimal] = defaultdict(lambda: ZERO)
    for part, _ in PARTS:
        for ln in slip.get(part) or ():
            out[part, ln["kind"]] += Decimal(ln["amount"])
    for key, value in (slip.get("employer") or {}).items():
        if key != "total":
            out["employer", key] += Decimal(value)
    return {k: v for k, v in out.items() if v}


def drift(now: Slip, then: Slip) -> Optional[str]:
    """►► **Rechnete eine abgeschlossene Abrechnung heute anders?** – der Satz, ``None``: gleich. ◄◄ Die
    Pensionskasse zählt nicht: sie gleicht sich im nächsten Monat selbst aus (kumuliert im Jahr) – eine Zeile von
    Hand zählte sie doppelt."""
    new, old = amounts(now), amounts(then)
    sign = dict(PARTS)
    person = firm = ZERO
    for part, kind in new.keys() | old.keys():
        if kind in ("ded_bvg", "bvg"):
            continue
        d = new.get((part, kind), ZERO) - old.get((part, kind), ZERO)
        if part == "employer":
            firm += d
        else:
            person += sign[part] * d
    if person:
        more = "mehr" if person > 0 else "weniger"
        return (f"Diese Abrechnung ist abgeschlossen, rechnete heute aber CHF {grouped(abs(person))} {more} aus – "
                f"wenn das stimmt, im nächsten offenen Monat mit einer Zeile von Hand ausgleichen.")
    if firm:
        return (f"Diese Abrechnung ist abgeschlossen; die Beiträge der Firma rechnete das ERP heute um CHF "
                f"{grouped(abs(firm))} anders – die Kasse gleicht es mit der Jahresabrechnung aus.")
    return None
