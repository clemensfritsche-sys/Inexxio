"""►►► **Der Code auf dem Schild** (Produkte, Stufe 3; H1). ◄◄◄

Neben der Nummer des Stücks stehen sechs zufällige Zeichen: ``https://id.inexxio.com/100000825/K7M2Q9``. Die Nummern laufen
fortlaufend, ohne den Code blätterte jeder durch alle Geräte. Er ist gespeichert, nie gerechnet, und ändert sich nie: ein
Schild hält zwanzig Jahre. Ohne Vokale und ohne 0, O, 1, I und L: kein Wort, nichts zu verwechseln.
"""

from __future__ import annotations

import re
import secrets
from typing import Any, Optional

ALPHABET = "23456789BCDFGHJKMNPQRSTVWXYZ"
LENGTH = 6
_CODE = re.compile(f"[{ALPHABET}]{{{LENGTH}}}")


def new_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(LENGTH))


def clean(raw: Any) -> Optional[str]:
    """Der Code aus einer Eingabe – klein geschrieben oder mit Abstand gilt auch; ``None``: es ist keiner."""
    said = re.sub(r"[\s-]", "", str(raw or "")).upper()
    return said if _CODE.fullmatch(said) else None


def same(a: str, b: str) -> bool:
    return secrets.compare_digest(a, b)
