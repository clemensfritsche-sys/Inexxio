"""►►► **Die IBAN – EINE Stelle für Form, Prüfziffer und QR-IBAN** (ISO 13616, SIX). ◄◄◄

Fachschicht ohne Datenbank. Gespeichert wird **kompakt** (ohne Leerzeichen, gross), gezeigt in
Vierergruppen (``grouped``). Drei Strengen, eine Regel:

* ``of(value)`` – jede IBAN (eine Erstattung ins Ausland, die IBAN einer Gesellschaft – auch eine
  QR-IBAN für den Einzahlungsschein): Land, Länge, Zeichen, **mod 97 = 1**.
* ``of(value, wage=True)`` – ein **Lohnkonto**: nur Schweiz oder Liechtenstein (21 Zeichen), und
  **keine QR-IBAN** (IID 30000–31999 – sie nimmt nur Zahlungen mit QR-Referenz an).

Zwei Formen: ``problem`` nennt den Grund (oder ``None``), ``of`` weist mit ihm ab (am Feld).
"""

from __future__ import annotations

from typing import Any, Optional

from .errors import Invalid

#: Wo ein Lohnkonto liegen darf – und wie lang eine IBAN dort ist.
WAGE_COUNTRIES = {"CH": 21, "LI": 21}
#: Die Institut-Kennung einer QR-IBAN (Zeichen 5–9).
QR_IID = range(30000, 32000)


def compact(value: Any) -> str:
    """Ohne Leerzeichen, gross – so wird gespeichert."""
    return "".join(str(value or "").split()).upper()


def grouped(value: Optional[str]) -> str:
    """In Vierergruppen – so wird gezeigt («CH93 0076 2011 6238 5295 7»)."""
    text = compact(value)
    return " ".join(text[i:i + 4] for i in range(0, len(text), 4))


def _mod97(text: str) -> int:
    moved = text[4:] + text[:4]
    return int("".join(str(int(c, 36)) for c in moved)) % 97


def is_qr(text: str) -> bool:
    """Eine QR-IBAN (Schweiz/Liechtenstein, IID 30000–31999)?"""
    return text[:2] in WAGE_COUNTRIES and text[4:9].isdigit() and int(text[4:9]) in QR_IID


def problem(value: Any, *, wage: bool = False) -> Optional[str]:
    """►► **Warum das keine (Lohn-)IBAN ist** – oder ``None``. ◄◄"""
    text = compact(value)
    shown = str(value).strip()
    if not text:
        return "Die IBAN fehlt."
    if not (text[:2].isalpha() and text[2:4].isdigit() and text.isalnum()):
        return f"«{shown}» ist keine IBAN – sie beginnt mit dem Land und zwei Prüfziffern, z. B. CH93 …."
    country = text[:2]
    if wage and country not in WAGE_COUNTRIES:
        return (f"«{shown}» ist ein Konto in {country} – der Lohn geht nur auf Konten in der Schweiz "
                f"oder in Liechtenstein.")
    length = WAGE_COUNTRIES.get(country)
    if length is not None and len(text) != length:
        return f"«{shown}» hat {len(text)} Zeichen – eine IBAN in {country} hat {length} Zeichen."
    if length is None and not 15 <= len(text) <= 34:
        return f"«{shown}» hat {len(text)} Zeichen – eine IBAN hat 15 bis 34."
    if _mod97(text) != 1:
        return f"Die Prüfziffer der IBAN «{shown}» stimmt nicht – bitte Zeichen für Zeichen prüfen."
    if wage and is_qr(text):
        return (f"«{shown}» ist eine QR-IBAN – sie nimmt nur Zahlungen mit QR-Referenz an und ist "
                f"kein Lohnkonto.")
    return None


def of(value: Any, *, wage: bool = False, field: str = "iban") -> Optional[str]:
    """Die IBAN kompakt – leer bleibt ``None``; sonst abgewiesen mit dem Satz von ``problem``."""
    if not compact(value):
        return None
    why = problem(value, wage=wage)
    if why is not None:
        raise Invalid(why, field=field)
    return compact(value)
