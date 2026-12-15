"""►►► **Die Tarifdatei der Quellensteuer – ein reiner Leser** (ESTV-Recordformat «Löhne», Soll
``tests/payroll_cases/d2a_schnittstellen.md`` §2). ◄◄◄

Ohne Datenbank. Die amtliche Datei je Kanton und Jahr (``tar27sg.txt``) ist ein Dokument an der
eigenen Gesellschaft (Pflichtfeld ``company.qst_tariff``, Teil ``qst:SG-2027``). ``parse`` liest sie
mit festen Positionen und weist eine kaputte Datei mit Zeilennummer ab; ``Tariff.row`` sucht die
Stufe, ``Tariff.tax`` rechnet die Steuer eines Monats. Gemerkt wird das Ergebnis je Prüfsumme der
Datei (``cached``) – keine Tabelle.

Positionen (1-basiert): 00 Kanton 3–4, Erstellt 20–27 · 06/11/12/13 Art 1–2, Transaktion 3–4,
Kanton 5–6, Code 7–16, gültig ab 17–24, Einkommen ab 25–33 (Rappen), Schritt 34–42 (Rappen),
Kinder 44–45, Mindeststeuer 46–54 (Rappen), Satz 55–59 (Hundertstelprozent) · 99 Kanton 18–19,
Anzahl 20–27 (inkl. 00 und 99).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from .errors import Invalid

#: Das Pflichtfeld, an dem eine Abweisung steht.
FIELD = "company.qst_tariff"
#: Die Recordarten mit 62 Zeichen.
BODY = ("06", "11", "12", "13")
#: Bei diesen Gruppen nennt die zweite Stelle des Codes die Kinder (bei G steht 9 für «gemäss
#: Sondervereinbarung», die Kinderzahl 00 – gemessen an ``tar26sg``).
KIDS_IN_CODE = "ABCH"
CENT = Decimal("0.01")
FIVE = Decimal("0.05")


@dataclass(frozen=True)
class Row:
    """Eine Stufe eines Tarifs (``06``) – Beträge in Franken, Satz in Prozent."""
    code: str
    valid_from: date
    income_from: Decimal
    step: Decimal
    kids: int
    min_tax: Decimal
    rate: Decimal


@dataclass
class Tariff:
    """Eine gelesene Tarifdatei."""
    canton: str
    created: date
    year: int
    #: Code → Stufen, aufsteigend nach «Einkommen ab».
    rows: dict[str, list[Row]] = field(default_factory=dict)
    #: Bezugsprovision in Prozent: ``PEL`` (elektronisch), ``PPA`` (Papier), ``PSP`` (vereinfacht).
    commission: dict[str, Decimal] = field(default_factory=dict)
    #: Höchstbetrag des Ehegatteneinkommens für Tarif C (``13 MED``).
    median: Optional[Decimal] = None

    def row(self, code: str, income: Decimal) -> Row:
        """►► **Die Stufe** – die grösste mit «Einkommen ab» ≤ Einkommen, das Einkommen auf ganze
        Franken abgeschnitten (6'000.40 → 6'000); über der letzten die letzte. ◄◄"""
        rows = self.rows.get(code)
        if not rows:
            raise Invalid(f"Tarif {code} gibt es in {self.canton} nicht.", field="qst_tariff")
        francs = Decimal(int(Decimal(income)))
        found = [r for r in rows if r.income_from <= francs]
        if not found:
            raise Invalid(f"Tarif {code} hat in {self.canton} keinen Satz für {income}.",
                          field="qst_tariff")
        return found[-1]

    def tax(self, code: str, base: Decimal, income: Decimal) -> tuple[Row, Decimal]:
        """►► **Die Quellensteuer eines Monats** = ``round5(QST-Lohn × Satz)``, nie unter der
        Mindeststeuer der Stufe; ohne QST-Lohn keine Steuer. ◄◄"""
        rows = self.rows.get(code)
        if Decimal(base) <= 0:      # ohne QST-Lohn keine Steuer – die Stufe nur zur Anzeige
            low = max(Decimal(income), rows[0].income_from) if rows else Decimal(income)
            return self.row(code, low), Decimal("0.00")
        r = self.row(code, income)
        raw = Decimal(base) * r.rate / 100
        tax = ((raw / FIVE).quantize(Decimal(1), rounding=ROUND_HALF_UP) * FIVE).quantize(CENT)
        return r, max(tax, r.min_tax)

    def commission_pct(self, way: str = "PEL") -> Optional[Decimal]:
        return self.commission.get(way)


def _bad(line: int, why: str) -> Invalid:
    return Invalid(f"Tarifdatei, Zeile {line}: {why}", field=FIELD)


def _day(text: str, line: int) -> date:
    try:
        return date(int(text[:4]), int(text[4:6]), int(text[6:8]))
    except ValueError:
        raise _bad(line, f"«{text}» ist kein Datum (JJJJMMTT).") from None


def _int(text: str, line: int, what: str) -> int:
    if not text.isdigit():
        raise _bad(line, f"{what} «{text}» ist keine Zahl.")
    return int(text)


def _lines(raw: bytes) -> list[str]:
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        raise Invalid("Die Tarifdatei ist kein ASCII-Text (tarJJkt.txt der ESTV).", field=FIELD) from None
    lines = text.replace("\r\n", "\n").split("\n")
    while lines and lines[-1] == "":
        lines.pop()
    if not lines:
        raise Invalid("Die Tarifdatei ist leer.", field=FIELD)
    return lines


def _body(t: Tariff, line: int, s: str) -> None:
    if len(s) != 62:
        raise _bad(line, f"{len(s)} Zeichen – erwartet 62.")
    if s[2:4] != "01":
        raise _bad(line, f"Transaktionsart «{s[2:4]}» – eine Jahresdatei kennt nur 01.")
    if s[4:6] != t.canton:
        raise _bad(line, f"Kanton «{s[4:6]}» – die Datei ist für {t.canton}.")
    code = s[6:16].strip()
    valid = _day(s[16:24], line)
    if (valid.month, valid.day) != (1, 1):
        raise _bad(line, f"gültig ab {valid:%d.%m.%Y} – erwartet der 1.1.")
    if t.year and valid.year != t.year:
        raise _bad(line, f"gültig ab {valid:%d.%m.%Y} – die übrigen Zeilen gelten ab {t.year}.")
    t.year = valid.year
    start = (Decimal(_int(s[24:33], line, "Einkommen ab")) / 100).quantize(CENT)
    step = (Decimal(_int(s[33:42], line, "Tarifschritt")) / 100).quantize(CENT)
    kids = s[43:45].strip()
    low = (Decimal(_int(s[45:54], line, "Mindeststeuer")) / 100).quantize(CENT)
    rate = (Decimal(_int(s[54:59], line, "Satz")) / 100).quantize(CENT)
    kind = s[:2]
    if kind == "12":
        t.commission[code] = rate
    elif kind == "13" and code == "MED":
        t.median = low
    elif kind == "06":
        if len(code) != 3 or not code[1].isdigit() or (code[0] in KIDS_IN_CODE
                                                       and kids != f"0{code[1]}"):
            raise _bad(line, f"Code «{code}» passt nicht zur Anzahl Kinder «{kids}».")
        rows = t.rows.setdefault(code, [])
        if rows and start < rows[-1].income_from + rows[-1].step:
            raise _bad(line, f"Stufe ab {start} von {code} überschneidet die vorige.")
        rows.append(Row(code, valid, start, step, int(kids), low, rate))


def parse(raw: bytes) -> Tariff:
    """►►► **Die Tarifdatei lesen** – oder mit Zeilennummer abweisen (Feld
    ``company.qst_tariff``). ◄◄◄ Geprüft: genau ein ``00`` zuerst und ein ``99`` zuletzt, die Anzahl
    im ``99``, Kanton überall gleich, Transaktion ``01``, gültig ab dem 1.1. eines Jahres, die Kinder
    passen zum Code (A B C H), die Stufen je Code aufsteigend ohne Überschneidung."""
    lines = _lines(raw)
    head, tail = lines[0], lines[-1]
    if not head.startswith("00") or len(head) < 27:
        raise _bad(1, "der Vorlauf (00) fehlt.")
    if not tail.startswith("99") or len(tail) < 27:
        raise _bad(len(lines), "der Endrecord (99) fehlt.")
    t = Tariff(canton=head[2:4], created=_day(head[19:27], 1), year=0)
    if not t.canton.isalpha() or not t.canton.isupper():
        raise _bad(1, f"Kanton «{t.canton}» ist kein Kantonskürzel.")
    if tail[17:19] != t.canton:
        raise _bad(len(lines), f"Kanton «{tail[17:19]}» – die Datei ist für {t.canton}.")
    count = _int(tail[19:27], len(lines), "Anzahl Records")
    if count != len(lines):
        raise _bad(len(lines), f"der Endrecord zählt {count} Records, die Datei hat {len(lines)}.")
    for i, s in enumerate(lines[1:-1], start=2):
        if s[:2] not in BODY:
            raise _bad(i, f"Recordart «{s[:2]}» gibt es nicht (erwartet 06, 11, 12, 13).")
        _body(t, i, s)
    if not t.rows:
        raise Invalid("Die Tarifdatei enthält keinen Tarif (06).", field=FIELD)
    return t


_CACHE: dict[str, Tariff] = {}


def cached(raw: bytes) -> Tariff:
    """``parse`` je Prüfsumme der Datei nur einmal – die Datei ändert sich nie (ein Dokument)."""
    key = hashlib.sha256(raw).hexdigest()
    if key not in _CACHE:
        _CACHE[key] = parse(raw)
    return _CACHE[key]
