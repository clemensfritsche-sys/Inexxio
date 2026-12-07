"""►►► **Eine Zahl aus einer Eingabe – EINE Stelle** (Betrag, Gewicht, gelesene Werte). ◄◄◄
Dazu ein **Tag aus einer Eingabe** (``date_of``) – dieselbe Stelle für Beleg, Auftrag und
Wiederholung.

Wie Menschen in der Schweiz Zahlen schreiben: «1'234.50», «1’234.50», «1 234,50», «1.234,50»,
«1,234.50». Tausender-Zeichen (Apostroph in jeder Form, Leerzeichen) fallen weg; stehen Punkt
UND Komma da, ist das **letzte** der Dezimaltrenner; steht nur eines da, ist es der
Dezimaltrenner – ausser es kommt mehrfach vor («1.234.567»), dann trennt es Tausender.
Gerechnet wird über ``Decimal``, nie ``float``.
"""

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

#: Was Tausender trennt: Apostroph in allen Formen und jede Art Leerzeichen.
_GROUPING = re.compile(r"['’‘ʼ\s   ]")


def decimal(value: Any) -> Optional[Decimal]:
    """Die Zahl – ``None``, wenn nichts dasteht; ``ValueError`` mit Satz, wenn es keine ist."""
    if value is None:
        return None
    if isinstance(value, (int, Decimal)):
        return Decimal(value)
    raw = _GROUPING.sub("", str(value))
    if not raw:
        return None
    if "," in raw and "." in raw:
        decimal_mark = "," if raw.rfind(",") > raw.rfind(".") else "."
        raw = raw.replace("." if decimal_mark == "," else ",", "")
    for mark in (",", "."):
        if raw.count(mark) > 1:
            raw = raw.replace(mark, "")
    raw = raw.replace(",", ".")
    try:
        found = Decimal(raw)
    except InvalidOperation:
        raise ValueError(f"«{value}» ist keine Zahl.")
    if not found.is_finite():
        raise ValueError(f"«{value}» ist keine Zahl.")
    return found


def lenient(text: Any) -> Optional[Decimal]:
    """Eine Zahl aus freiem Text («CHF 1'234.50 inkl. MWST») – ``None``, wenn keine darin steht."""
    found = re.search(r"-?\d[\d'’‘ʼ\s   .,]*", str(text or ""))
    if found is None:
        return None
    try:
        return decimal(found.group(0).strip(" .,"))
    except ValueError:
        return None


def grouped(value: Decimal) -> str:
    """►► **Eine Zahl, wie ein Mensch sie liest** – Tausender mit «'» (ASCII), Minus als «−»,
    die Nachkommastellen, wie ``value`` sie trägt. Die eine Schreibweise für Beträge
    (``currency.shown``) und Mengen (``content.show``). ◄◄"""
    whole, _, frac = f"{value:f}".partition(".")
    sign = "−" if whole.startswith("-") else ""
    whole = whole.lstrip("-")
    groups = []
    while len(whole) > 3:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    groups.insert(0, whole)
    return sign + "'".join(groups) + (f".{frac}" if frac else "")


def date_of(value: Any) -> Optional[date]:
    """►► **Ein Tag aus einer Eingabe** (``JJJJ-MM-TT``, auch mit Uhrzeit dahinter) – ``None``,
    wenn nichts dasteht; ``ValueError`` mit Satz, wenn es keiner ist. ◄◄ Die Abweisung mit
    ihrem Feld setzt der Aufrufer (``voucher_input.day_of``)."""
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        raise ValueError(f"«{value}» ist kein Datum.") from None
