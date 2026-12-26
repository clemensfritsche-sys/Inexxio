"""►►► **Wie ein Teil zum Kunden kommt** – abgeleitet aus Gewicht und Massen, verpackt (Produkte, Stufe 2). ◄◄◄

``PARCEL`` Paket · ``BULKY`` Sperrgut · ``None`` nur abholen. Die Grenzen sind die der Schweizerischen Post (Paket:
post.ch «PostPac Priority», 30 kg und 100 × 60 × 60 cm; Sperrgut: 200 cm und Gurtmass 400 cm, abgerufen 26.12.2026). Rein,
ohne Datenbank.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from math import ceil
from typing import Optional

PARCEL, BULKY = "parcel", "bulky"
WORDS = {PARCEL: "Paket", BULKY: "Sperrgut"}
MAX_KG = Decimal(30)
BOX = (100, 60, 60)
LONGEST, GIRTH = 200, 400

#: Bis zu diesem Wert haftet die Post ohne Zusatz, mit «Signature», mit «Assurance» (CHF).
LIABILITY = ((Decimal(500), None), (Decimal(1500), "Signature"), (Decimal(5000), "Assurance"))


@dataclass(frozen=True)
class Size:
    """Ein Stück verpackt: Kilogramm und die drei Seiten in Zentimetern."""
    kg: Decimal
    sides: tuple[int, int, int]


def kind(size: Size) -> Optional[str]:
    """Paket, Sperrgut – oder ``None``: zu gross oder zu schwer für die Post, also nur abholen."""
    a, b, c = sorted(size.sides, reverse=True)
    if size.kg > MAX_KG:
        return None
    if all(x <= y for x, y in zip((a, b, c), BOX)):
        return PARCEL
    return BULKY if a <= LONGEST and a + 2 * (b + c) <= GIRTH else None


def boxes(size: Size, count: int) -> int:
    """So viele Sendungen braucht ``count`` Stück: Sperrgut je Stück eine; ein Paket fasst, was Gewicht und Raum erlauben."""
    if kind(size) != PARCEL:
        return count
    a, b, c = size.sides
    room = BOX[0] * BOX[1] * BOX[2] // (a * b * c)
    return ceil(count / max(1, min(int(MAX_KG / size.kg), room)))


def liability(value: Decimal) -> Optional[str]:
    """Was beim Versand dazugehört, damit die Post für den Wert haftet – ``None``: nichts."""
    for limit, service in LIABILITY:
        if value <= limit:
            return f"Mit «{service}» versenden, sonst haftet die Post nur bis CHF 500." if service else None
    return "Mehr als CHF 5'000: die Post haftet nicht für den ganzen Wert. Auf zwei Sendungen verteilen oder bringen."
