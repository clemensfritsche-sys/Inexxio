"""►►► **Der Kontoauszug – ganz gelesen, rein, ohne Datenbank** (camt.053, Buchhaltung 2a). ◄◄◄
(Soll ``docs/konzept/buchhaltung-start.md`` «Etappe 2a», Handbuch der SIX zu camt.053, Version 2.3)

``domain/camt`` liest aus einer Bankdatei, was eine Rechnung bezahlt. Hier steht der **Auszug**: welches Konto, von wann
bis wann, Anfangs- und Schlussstand und **jede** gebuchte Zeile – auch Stornos der Bank, Gebühren und Zinsen.

* **Der Auszug muss aufgehen**: Anfangsstand + alle Zeilen = Schlussstand (``balance_problem`` ↔ ``assert_balance``).
* **Eine Buchung mit Einzelheiten** (``TxDtls``) gibt je Einzelheit eine Zeile, ohne eine einzige. Massgebend für den Stand
  ist immer der Betrag der Buchung: ergeben die Einzelheiten etwas anderes, steht der Unterschied als eigene Zeile da; stehen
  sie in einer anderen Währung als das Konto, gibt es nur die eine Zeile der Buchung.
* **Dieselbe Buchung zweimal** (dieselbe Datei nochmals, ein Monat über schon gelesene Tage) erkennt ``Line.entry``: eine
  Prüfsumme über Referenz der Bank, Tag und Betrag (nie im Klartext: sie steht im Log) – gleich, ob die Bank die Einzelheiten mitliefert oder nicht.
* **Geteilte Auszüge** (Handbuch 3.11): jede Seite geht für sich auf, ihr Zwischenstand heisst ``INTM``.
* **Eine Lücke** (``chain``) ist ein Sprung des Standes zwischen zwei Auszügen – Tage ohne Bewegung sind keine.
"""

from __future__ import annotations

import hashlib
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Iterable, Optional, Sequence

from ..core import clock
from . import camt
from . import currency as cur
from . import iban as ib
from .errors import Invalid

#: Die Bankkonten, die wir führen – je Währung, wie sie heissen (Kontenplan 101 · 102).
ACCOUNTS: dict[str, str] = {"CHF": "Bank CHF", "EUR": "Bank EUR"}
#: Anfangs- und Schlussstand (``PRCD`` nennen ältere Dateien den Anfangsstand).
OPENING, CLOSING = ("OPBD", "PRCD"), ("CLBD",)
DIFFERENCE = "Unterschied zu den Einzelheiten der Sammelbuchung"


@dataclass(frozen=True)
class Line:
    """Eine Zeile des Auszugs. ``amount`` mit Vorzeichen (Minus = Belastung) in der Währung des Kontos; ``key`` derselbe
    Schlüssel, mit dem eine Zahlung aus der Bankdatei gebucht ist (``camt.key_of``)."""

    entry: str
    key: str
    booked_on: date
    value_on: date
    amount: Decimal
    reference: Optional[str]
    party: Optional[str]
    text: Optional[str]
    reversal: bool = False


@dataclass(frozen=True)
class Statement:
    """Ein Auszug bzw. eine Seite davon."""

    iban: Optional[str]
    currency: str
    ident: str
    number: Optional[str]
    page: int
    last: bool
    start: date
    end: date
    opening: Decimal
    closing: Decimal
    lines: tuple[Line, ...]

    @property
    def mark(self) -> str:
        """Woran derselbe Auszug wiedererkannt wird."""
        return f"{self.ident}|{self.number or ''}|{self.page}|{self.start}|{self.end}"


@dataclass(frozen=True)
class Balance:
    amount: Decimal
    currency: str
    day: Optional[date]


# ---------------------------------------------------------------------------
# Lesen
# ---------------------------------------------------------------------------

def accounts_in(root: ET.Element) -> list[Optional[str]]:
    """Die Konten der Datei (kompakt) – auch der Anzeige camt.054; ``None``: ohne IBAN."""
    return [ib.compact(camt.text(el, "Acct", "Id", "IBAN")) or None
            for word in ("Ntfctn", "Stmt") for el in camt.every(root, word)]


def _balance(stmt: ET.Element, codes: Sequence[str]) -> Optional[Balance]:
    for code in codes:
        for bal in camt.children(stmt, "Bal"):
            if camt.text(bal, "Tp", "CdOrPrtry", "Cd") != code:
                continue
            found = camt.amount_in(camt.child(bal, "Amt"))
            if found is not None:
                sign = -1 if camt.text(bal, "CdtDbtInd") == "DBIT" else 1
                return Balance(sign * found[0], found[1], camt.date_in(bal, "Dt") or _plain_day(bal))
    return None


def _plain_day(bal: ET.Element) -> Optional[date]:
    """Ältere Dateien schreiben den Tag des Standes ohne ``Dt`` darin."""
    try:
        return date.fromisoformat((camt.text(bal, "Dt") or "")[:10])
    except ValueError:
        return None


def _text_of(entry: ET.Element, tx: Optional[ET.Element]) -> Optional[str]:
    """Was die Bank dazu schreibt: die Mitteilung des Zahlers, sonst ihr eigener Text."""
    return camt.text(tx, "RmtInf", "Ustrd") or camt.text(tx, "AddtlTxInf") or camt.text(entry, "AddtlNtryInf")


def _signed(amount: Decimal, side: Optional[str]) -> Decimal:
    return -amount if side == "DBIT" else amount


def _entry_lines(entry: ET.Element, currency: str, seen: Counter[str], keys: Counter[str]) -> list[Line]:
    """►► **Die Zeilen einer Buchung** – zusammen immer genau ihr Betrag. ◄◄"""
    total, side = camt.amount_in(camt.child(entry, "Amt")), camt.text(entry, "CdtDbtInd")
    booked_on = camt.date_in(entry, "BookgDt", "ValDt")
    if total is None or side not in camt.SIDES or booked_on is None:
        raise Invalid("Eine Buchung im Kontoauszug hat keinen lesbaren Betrag, keine Richtung oder kein Datum.", field="file")
    if total[1] and total[1] != currency:
        raise Invalid(f"Eine Buchung vom {clock.day(booked_on)} ist in {total[1]}, das Konto in {currency}.", field="file")
    whole, back = _signed(total[0], side), camt.is_reversal(entry)
    # Bei einem Storno ist die Gegenpartei die der ursprünglichen Buchung – also der anderen Seite.
    role = side if not back else "DBIT" if side == "CRDT" else "CRDT"
    rows = list(camt.rows_of(entry, role, seen))
    txs: list[Optional[ET.Element]] = [*camt.details(entry)] or [None]
    mark = camt.text(entry, "AcctSvcrRef") or rows[0].key.partition(camt.AGAIN)[0]
    fact = f"{mark}|{booked_on}|{whole}{'|R' if back else ''}"
    keys[fact] += 1
    ident = hashlib.sha256(f"{fact}|{keys[fact]}".encode()).hexdigest()
    end = "-R" if back else ""

    def line(row: camt.Credit | camt.Debit, tx: Optional[ET.Element], amount: Decimal) -> Line:
        party = row.creditor if isinstance(row, camt.Debit) else row.debtor
        return Line(ident, row.key + end, booked_on, row.day, amount, row.reference, party, _text_of(entry, tx), back)

    if len(rows) == 1:
        return [line(rows[0], txs[0], whole)]
    if any(r.currency != currency for r in rows):
        return [Line(ident, rows[0].key + end, booked_on, rows[0].day, whole, None, None, _text_of(entry, None), back)]
    out = [line(r, tx, _signed(r.amount, camt.text(tx, "CdtDbtInd") or side)) for r, tx in zip(rows, txs)]
    rest = whole - sum((x.amount for x in out), Decimal(0))
    if rest:
        out.append(Line(ident, f"{rows[0].key}-D{end}", booked_on, rows[0].day, rest, None, None, DIFFERENCE, back))
    return out


def _statement(root: ET.Element, stmt: ET.Element) -> Statement:
    first, last = _balance(stmt, OPENING), _balance(stmt, CLOSING)
    if first is None or last is None:
        raise Invalid("Der Kontoauszug nennt keinen Anfangs- und Schlussstand (OPBD, CLBD) – im E-Banking den Kontoauszug "
                      "camt.053 mit Salden wählen.", field="file")
    currency = camt.text(stmt, "Acct", "Ccy") or last.currency
    seen, back, keys = Counter[str](), Counter[str](), Counter[str]()
    lines = tuple(x for e in camt.children(stmt, "Ntry") if camt.is_booked(e)
                  for x in _entry_lines(e, currency, back if camt.is_reversal(e) else seen, keys) if x.amount)
    span, days = camt.child(stmt, "FrToDt"), [x.booked_on for x in lines]
    end = last.day or _moment(span, "ToDtTm") or max(days, default=None)
    start = _moment(span, "FrDtTm") or min(days, default=None) or end
    if start is None or end is None:
        raise Invalid("Der Kontoauszug nennt keinen Zeitraum.", field="file")
    head = camt.child(root, "BkToCstmrStmt", "GrpHdr", "MsgPgntn")
    own = camt.child(stmt, "StmtPgntn")
    page = camt.text(own, "PgNb") or camt.text(head, "PgNb") or "1"
    final = (camt.text(own, "LastPgInd") or camt.text(head, "LastPgInd") or "true").lower()
    return Statement(iban=ib.compact(camt.text(stmt, "Acct", "Id", "IBAN")) or None, currency=currency,
                     ident=camt.text(stmt, "Id") or "", number=camt.text(stmt, "ElctrncSeqNb"),
                     page=int(page) if page.isdigit() else 1, last=final in ("true", "1"),
                     start=min(start, end), end=end, opening=first.amount, closing=last.amount, lines=lines)


def _moment(span: Optional[ET.Element], name: str) -> Optional[date]:
    try:
        return date.fromisoformat((camt.text(span, name) or "")[:10])
    except ValueError:
        return None


def statements(raw: bytes) -> list[Statement]:
    """►►► **Die Auszüge einer Datei**, der Reihe nach – leer bei einer Anzeige (camt.054): sie nennt keinen Stand. Jeder
    muss aufgehen, sonst ein Satz. ◄◄◄"""
    root = camt.parse(raw)
    out = [_statement(root, s) for s in camt.every(root, "Stmt")]
    for s in out:
        assert_balance(s)
    return sorted(out, key=lambda s: (s.start, s.page, s.end))


def balance_problem(s: Statement) -> Optional[str]:
    """Warum der Auszug nicht aufgeht – oder ``None``."""
    total = s.opening + sum((x.amount for x in s.lines), Decimal(0))
    if total == s.closing:
        return None
    show = lambda v: cur.shown(v, s.currency)  # noqa: E731
    return (f"Der Auszug {clock.day(s.start)} bis {clock.day(s.end)} geht nicht auf: Anfangsstand {show(s.opening)} und "
            f"{len(s.lines)} Zeilen ergeben {show(total)}, die Bank nennt {show(s.closing)} – Differenz {s.currency} "
            f"{show(s.closing - total)}.")


def assert_balance(s: Statement) -> None:
    why = balance_problem(s)
    if why:
        raise Invalid(why, field="file")


# ---------------------------------------------------------------------------
# Auszug an Auszug
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Extent:
    """Was die Kette von einem gelesenen Auszug braucht."""

    start: date
    end: date
    number: Optional[str]
    page: int
    last: bool
    opening: Decimal
    closing: Decimal


@dataclass(frozen=True)
class Chain:
    """Die Auszüge eines Kontos hintereinander: der letzte Stand – und je Lücke ein Satz."""

    first: date
    opening: Decimal
    end: date
    closing: Decimal
    gaps: tuple[str, ...]


def _pages(extents: Iterable[Extent]) -> tuple[list[Extent], list[str]]:
    """Die Seiten eines geteilten Auszugs zusammen (gleiche Auszugsnummer) – und welche fehlt."""
    groups: dict[object, list[Extent]] = {}
    for n, x in enumerate(extents):
        split = x.page > 1 or not x.last
        groups.setdefault((x.number or x.start, x.end.year) if split else n, []).append(x)
    whole, gaps = [], []
    for parts in groups.values():
        parts.sort(key=lambda x: x.page)
        a, z = parts[0], parts[-1]
        there = {p.page for p in parts}
        wanted = set(range(1, z.page + (1 if z.last else 2)))
        whole.append(Extent(min(p.start for p in parts), max(p.end for p in parts), a.number, 1, True, a.opening, z.closing))
        for page in sorted(wanted - there):
            gaps.append(f"Vom Auszug {clock.day(a.start)} bis {clock.day(z.end)} fehlt die Seite {page}.")
    return whole, gaps


def chain(extents: Iterable[Extent], currency: str) -> Optional[Chain]:
    """►►► **Kette der Auszüge** – ein Auszug, dessen Anfangsstand nicht der Schlussstand des vorigen ist, hat eine Lücke
    davor. Auszüge, die sich überlappen (Monat über Tagen), sind keine. ◄◄◄"""
    whole, gaps = _pages(extents)
    if not whole:
        return None
    whole.sort(key=lambda x: (x.start, x.end))
    first = last = whole[0]
    for x in whole[1:]:
        if x.start > last.end:
            if x.opening != last.closing:
                gaps.append(_gap(last, x, currency))
            last = x
        elif x.end > last.end or (x.start == x.end == last.end and x.opening == last.closing):
            last = x
    return Chain(first.start, first.opening, last.end, last.closing, tuple(gaps))


def _gap(a: Extent, b: Extent, currency: str) -> str:
    since, until = a.end + timedelta(days=1), b.start - timedelta(days=1)
    jump = f"der Stand springt um {currency} {cur.shown(b.opening - a.closing, currency)}"
    if since > until:
        return f"Zwischen {clock.day(a.end)} und {clock.day(b.start)} fehlt ein Auszug: {jump}."
    if since == until:
        return f"Der Auszug vom {clock.day(since)} fehlt: {jump}."
    return f"Der Auszug vom {clock.day(since)} bis {clock.day(until)} fehlt: {jump}."


def sum_problem(c: Chain, total: Decimal, currency: str) -> Optional[str]:
    """►► **Die Zeilen aller Auszüge ergeben den Schlussstand** – sonst fehlt etwas oder steht doppelt. ◄◄ Mit einer Lücke
    kann es nicht aufgehen; dann sagt es die Lücke."""
    rest = c.closing - c.opening - total
    if not rest or c.gaps:
        return None
    return (f"Dieser Auszug passt nicht zu den früheren: seit {clock.day(c.first)} ergeben die Zeilen {currency} "
            f"{cur.shown(c.opening + total, currency)}, die Bank nennt {cur.shown(c.closing, currency)} – Differenz "
            f"{cur.shown(rest, currency)}. Den Auszug für den ganzen Monat herunterladen und einlesen.")


def assert_sum(c: Chain, total: Decimal, currency: str) -> None:
    why = sum_problem(c, total, currency)
    if why:
        raise Invalid(why, field="file")


def account_problem(iban: Optional[str], currency: Optional[str], known: dict[str, Optional[str]]) -> Optional[str]:
    """Warum ein Auszug nicht zu dieser Gesellschaft gehört – oder ``None``. ``known``: IBAN → Währung des Kontos (``None``:
    noch nicht festgelegt); ``currency`` ``None``: eine Anzeige (camt.054), sie nennt keine."""
    if not iban:
        return "Die Bankdatei nennt keine IBAN – welches Konto es ist, lässt sich nicht prüfen."
    if iban not in known:
        return (f"Das Konto {ib.grouped(iban)} gehört nicht zu dieser Gesellschaft. Ist es ihres, fügt der Admin es unter "
                f"«Bank» hinzu.")
    if currency is None:
        return None
    if currency not in ACCOUNTS:
        return f"Das Konto ist in {currency or 'keiner Währung'} – geführt werden Konten in {' und '.join(ACCOUNTS)}."
    if known[iban] not in (None, currency):
        return f"Das Konto {ib.grouped(iban)} führen wir in {known[iban]}, der Auszug ist in {currency}."
    return None
