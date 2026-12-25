"""**«Meinst du diesen hier?» — die eine Suchbedingung.**

Jedes Referenzfeld im Haus stellt dieselbe Frage: der Mensch tippt, und es kann eine
**Objektnummer** sein («00787») oder ein **Name** («Regal», «Schraube»). Er weiss beim
Tippen nicht, wonach er sucht – er sucht einfach.

Darum steht die Bedingung hier und nicht je Endpunkt: wer «100000743» tippt, findet den
Datensatz an jeder Stelle, an der man sucht (Testnotiz #738).

**Eine Nummer mit Abständen ist dieselbe Nummer** (U56): «100 000 216», «100'000'216» und ein Teil davon
finden wie «100000216» (``plain``) – die Oberfläche zeigt sie in Dreiergruppen (``lib/ident.ts``).

**Was gesucht werden darf, entscheidet weiterhin der Aufrufer.** Dieses Modul liefert die
Bedingung, nicht die Erlaubnis.
"""

import re
from typing import Any

from sqlalchemy import String, func, or_

#: Was zwischen den Ziffern stehen darf: jede Art Leerzeichen und Apostroph, ein Punkt vor drei Ziffern.
_GAPS = re.compile(r"[\s'’‘ʼ]|\.(?=\d{3}(?!\d))")
#: Eine Nummer oder ein Teil davon; mit ihrer Fassung nur ganz («100000202-2», R4) – «10-2» ist keine.
_NUMBER = re.compile(r"(\d{9})-\d*|(\d+)", re.ASCII)
#: Mit Abständen erst ab sechs Ziffern: «10 000» meint 10 000 kg, nicht jede Nummer mit «10000» darin.
_GAPPED = 6


def plain(query: Any) -> str:
    """►► **Die Eingabe als Nummer ohne Abstände** ◄◄ – was keine Nummer ist, bleibt, wie es ist (Spiegel von
    ``lib/ident.plainNr``)."""
    text = str(query or "").strip()
    bare = _GAPS.sub("", text)
    if not _NUMBER.fullmatch(bare) or (bare != text and len(bare) < _GAPPED):
        return text
    return bare


def holds(col: Any, text: str):
    """SQL-Bedingung «``col`` enthält ``text``» – ohne Gross-/Kleinschreibung; «%» und «_» sind gewöhnliche Zeichen."""
    return func.lower(func.coalesce(col, "")).contains(text.lower(), autoescape=True)


def matches(query: str, object_id_col: Any, *name_cols: Any):
    """SQL-Bedingung «Objektnummer-Teilstring **oder** Name enthält ``query``».

    Ohne Eingabe eine wahre Bedingung – dann filtert der Aufrufer nicht, statt eine
    leere Liste zu liefern; «nichts getippt» heisst «alles», nicht «nichts».

    Die Nummer wird als **Text** verglichen: gesucht wird nach einem *Teil* («00787»),
    nicht nach einem Wert. Ein Gleichheitsvergleich träfe nur die volle neunstellige
    Zahl – und die tippt niemand ab. Mit einer Fassung («100000202-2») zählt die Nummer davor.
    """
    q = (query or "").strip()
    if not q:
        return True
    number = _NUMBER.fullmatch(plain(q))
    tests = [holds(func.cast(object_id_col, String), (number[1] or number[2]) if number else q)]
    tests += [holds(c, q) for c in name_cols]
    return or_(*tests)
