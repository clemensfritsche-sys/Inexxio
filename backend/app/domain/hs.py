"""Die Zolltarifnummer (HS) – **eine** Form: «8306.29» (6 Ziffern) bzw. «8306.2900» (8, Schweizer
Tarif). Eingegeben mit oder ohne Punkt, gespeichert und gedruckt mit (T3 Nr. 30)."""
from __future__ import annotations

from typing import Optional

#: Was die Eingabe verlangt – steht am Feld und im Satz der Abweisung.
RULE = "6 bis 8 Ziffern, mit oder ohne Punkt, z. B. 8306.29"


def _digits(raw: str) -> str:
    return "".join(c for c in raw if c not in " .")


def problem(raw: Optional[str]) -> Optional[str]:
    """Warum diese Eingabe keine Zolltarifnummer ist – ``None``, wenn sie eine ist (oder leer)."""
    d = _digits((raw or "").strip())
    if d and not (d.isdigit() and 6 <= len(d) <= 8):
        return f"Zolltarifnummer «{raw.strip()}» – {RULE}."
    return None


def tidy(raw: Optional[str]) -> Optional[str]:
    """Die eine Form («8306.29»); leer → ``None``. Was keine ist, kommt unverändert zurück –
    abgewiesen wird mit :func:`problem`, gezeigt wird ein alter Wert, wie er steht."""
    text = (raw or "").strip()
    d = _digits(text)
    if not d:
        return None
    if not (d.isdigit() and 6 <= len(d) <= 8):
        return text
    return f"{d[:4]}.{d[4:]}"
