"""►►► **Die Bankdatei lesen – camt.054 und camt.053 (ISO 20022), rein, ohne Datenbank.** ◄◄◄
(Neubau E3, Soll ``docs/konzept/neubau/e3-geld-herein.md`` «Bankdatei»)

Gelesen werden **Gutschriften** (``CdtDbtInd`` = ``CRDT``, ``credits``) und – seit E6-3 – **Belastungen**
(``DBIT``, ``debits``: was wir einem Lieferanten im E-Banking bezahlten), je gebucht (Status nicht ``PDNG`` ·
``INFO``) und keine Storno-Buchung (``RvslInd``). Den **ganzen Auszug** – Stände, jede Zeile, auch Stornos – liest
``domain/bank`` mit denselben Schlüsseln. Beide Seiten lesen dieselben Stellen; verschieden ist nur die
Gegenpartei (Gutschrift: ``Dbtr``, der Zahler – Belastung: ``Cdtr``, der Empfänger). Eine Buchung mit mehreren ``TxDtls`` (Sammelgutschrift)
gibt **je ``TxDtls`` eine Zeile**; ohne ``TxDtls`` ist die Buchung selbst die Zeile.

* **Betrag**: ``TxDtls/Amt``, sonst ``TxDtls/AmtDtls/TxAmt/Amt``, sonst (nur eine Zeile in der
  Buchung) ``Ntry/Amt`` – die Währung aus ``Ccy``.
* **Betrag in der Währung der Rechnung** (E5b-1, W9): ``TxDtls/AmtDtls/InstdAmt/Amt`` – überweist ein Kunde
  EUR auf das CHF-Konto, steht dort der Betrag in EUR (``Credit.instructed``), in ``Amt`` die gutgeschriebenen CHF.
* **Datum**: ``ValDt/Dt`` (Valuta), sonst ``BookgDt/Dt`` (Buchung); ``DtTm`` gilt mit seinem Tag.
* **Strukturierte Referenz**: ``RmtInf/Strd/CdtrRefInf/Ref`` (``RF…`` oder QR-Referenz), wie in der Datei.
* **Zahler** (Gutschrift) bzw. **Empfänger** (Belastung): der Name aus ``RltdPties/Dbtr`` bzw. ``RltdPties/Cdtr``
  (``…/Nm`` bis .04, ``…/Pty/Nm`` ab .08).
* ►► **Der Schlüssel einer Buchung** (``key``, wird ``money_events.reference`` und ``bank_lines.key``) – vergeben an EINER
  Stelle (``numbered``), für die Zahlung und die Bankzeile. Er hängt **nur an der Buchung selbst**, nie an der Datei, ihrer
  Reihenfolge oder daran, was sonst darin steht: die Referenz der Bank (``TxDtls/Refs/AcctSvcrRef``, sonst
  ``Ntry/AcctSvcrRef``), «~» und eine Prüfsumme über Richtung, Buchungstag und Betrag. So bleiben zwei Zahlungen mit derselben
  Referenz zwei, und dieselbe gibt in Tagesauszug, Monatsauszug und Anzeige (camt.054) denselben Schlüssel. Ohne jede
  Referenz zählen auch Valuta, Zahlungsreferenz, Name und Konto – nie ``NtryRef``: dort steht bei Sammelgutschriften die
  QR-IBAN (Handbuch der SIX 2.3, 4.1.4) oder die laufende Nummer in DIESER Datei. Zwei Zeilen, die auch darin gleich sind, zählen je Auszug
  («-2»): ein Auszug nennt keine Buchung zweimal, zwei überlappende schon. Der Betrag steht nie im Klartext darin (Log).
  Nennt die Bank dieselbe Referenz später mit anderem Tag oder Betrag, fragt ``services/bank_file`` nach. ◄◄

Gelesen wird **unabhängig vom Namensraum** (auf den lokalen Namen): camt.054.001.04 · .08 und
camt.053 gehen gleich. **Sicher**: höchstens ``MAX_BYTES``, keine Datei mit ``<!DOCTYPE`` oder
``<!ENTITY`` (keine Entitäten, keine Bombe), ``xml.etree.ElementTree``.
"""

from __future__ import annotations

import hashlib
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Iterator, Optional

from ..core import clock
from .errors import Invalid, TooLarge

#: Höchstens so gross ist eine Bankdatei (5 MB).
MAX_BYTES = 5 * 1024 * 1024
#: Die Wurzeln, die wir lesen: Gutschriftsanzeige (camt.054) und Kontoauszug (camt.053).
ROOTS = ("BkToCstmrDbtCdtNtfctn", "BkToCstmrStmt")
#: Was keine gebuchte Bewegung ist.
NOT_BOOKED = ("PDNG", "INFO")
#: Der Satz für alles, was keine Bankdatei ist.
NOT_CAMT = ("Das ist keine Bankdatei im Format camt.054 oder camt.053 (ISO 20022, XML) – im E-Banking "
            "die Gutschriftsanzeige bzw. den Kontoauszug als XML herunterladen.")


@dataclass(frozen=True)
class Credit:
    """Eine Gutschrift der Bankdatei – eine Zeile."""

    key: str
    day: date
    amount: Decimal
    currency: str
    reference: Optional[str]
    debtor: Optional[str]
    #: Der Betrag, den der Zahler in Auftrag gab, mit seiner Währung (``InstdAmt``) – ``None``: nicht in der Datei.
    instructed: Optional[tuple[Decimal, str]] = None


@dataclass(frozen=True)
class Debit:
    """Eine Belastung der Bankdatei – eine Zeile (E6-3): wir haben bezahlt. ``reference`` ist die Zahlungsreferenz,
    die wir der Bank mitgaben (die der Lieferantenrechnung), ``creditor`` der Empfänger; ``instructed`` der Betrag
    in der Währung des Auftrags (``InstdAmt``), wenn wir in Fremdwährung vom CHF-Konto zahlten."""

    key: str
    day: date
    amount: Decimal
    currency: str
    reference: Optional[str]
    creditor: Optional[str]
    instructed: Optional[tuple[Decimal, str]] = None


#: Je Richtung der Buchung: die Gegenpartei in ``RltdPties`` und das Wort für einen Satz.
SIDES = {"CRDT": ("Dbtr", "Gutschrift"), "DBIT": ("Cdtr", "Belastung")}


def local(tag: object) -> str:
    return str(tag).rsplit("}", 1)[-1]


def child(el: Optional[ET.Element], *path: str) -> Optional[ET.Element]:
    """Das Kind auf dem Pfad ``path`` (lokale Namen) – oder ``None``."""
    for name in path:
        if el is None:
            return None
        el = next((c for c in el if local(c.tag) == name), None)
    return el


def children(el: ET.Element, name: str) -> list[ET.Element]:
    return [c for c in el if local(c.tag) == name]


def text(el: Optional[ET.Element], *path: str) -> Optional[str]:
    found = child(el, *path)
    value = " ".join((found.text or "").split()) if found is not None else ""
    return value or None


def every(el: ET.Element, name: str) -> Iterator[ET.Element]:
    return (e for e in el.iter() if local(e.tag) == name)


def parse(raw: bytes) -> ET.Element:
    """►► Die Datei als Baum – oder ein Satz am Feld ``file``: zu gross, DOCTYPE/ENTITY, kein XML,
    kein camt. ◄◄"""
    if len(raw) > MAX_BYTES:
        raise TooLarge(f"Die Bankdatei ist {len(raw) / 1024 / 1024:.1f} MB gross – höchstens "
                       f"{MAX_BYTES // 1024 // 1024} MB.", field="file")
    lowered = raw.lower()
    if b"<!doctype" in lowered or b"<!entity" in lowered:
        raise Invalid("Die Bankdatei enthält eine DOCTYPE- oder ENTITY-Angabe – das tut keine Bankdatei, "
                      "sie wird nicht gelesen.", field="file")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        raise Invalid(NOT_CAMT, field="file") from None
    if not any(local(c.tag) in ROOTS for c in root):
        raise Invalid(NOT_CAMT, field="file")
    return root


def date_in(el: Optional[ET.Element], *places: str) -> Optional[date]:
    """Der erste lesbare Tag an ``places`` (``Dt``, sonst der Tag von ``DtTm``)."""
    for where in places:
        value = text(el, where, "Dt") or (text(el, where, "DtTm") or "")[:10] or None
        if value:
            try:
                return date.fromisoformat(value[:10])
            except ValueError:
                continue
    return None


def amount_in(el: Optional[ET.Element]) -> Optional[tuple[Decimal, str]]:
    """Betrag und Währung – ``None``, wenn dort keine endliche Zahl steht."""
    if el is None:
        return None
    try:
        amount = Decimal((el.text or "").strip())
    except InvalidOperation:
        return None
    return (amount, (el.get("Ccy") or "").upper()) if amount.is_finite() else None


def party_of(tx: Optional[ET.Element], role: str) -> Optional[str]:
    """Der Name der Gegenpartei – ``Dbtr`` (wer uns zahlt) bzw. ``Cdtr`` (wem wir zahlen)."""
    found = child(tx, "RltdPties", role)
    return text(found, "Nm") or text(found, "Pty", "Nm")


def is_booked(entry: ET.Element) -> bool:
    return (text(entry, "Sts", "Cd") or text(entry, "Sts")) not in NOT_BOOKED


def is_reversal(entry: ET.Element) -> bool:
    return (text(entry, "RvslInd") or "").lower() in ("true", "1")


#: Trennt im Schlüssel die Referenz der Bank von der Prüfsumme.
MARK = "~"
_NUMBER = re.compile("(" + MARK + r"[0-9a-f]{12,20})-\d+$")
_CHECKSUM = re.compile(MARK + r"[0-9a-f]{12,20}(-[0-9A-Z]+)*$")


def key_of(entry: ET.Element, tx: Optional[ET.Element], row: Credit | Debit, account: Optional[str]) -> str:
    """Der Schlüssel einer Zeile, noch ohne «die wievielte gleiche» (``numbered``) – siehe Modultext."""
    own = text(tx, "Refs", "AcctSvcrRef") or text(entry, "AcctSvcrRef")
    facts: list[object] = [text(entry, "CdtDbtInd"), date_in(entry, "BookgDt", "ValDt"), f"{row.amount:.2f}", row.currency]
    if own is None:
        facts += [row.day, row.reference, party_name(row), account]
    digest = hashlib.sha256("|".join(str(f) for f in facts).encode()).hexdigest()
    return f"{own}{MARK}{digest[:12]}" if own else f"{MARK}{digest[:20]}"


def shown_key(key: Optional[str]) -> Optional[str]:
    """Der Schlüssel, wie ihn ein Mensch liest: die Referenz der Bank ohne Prüfsumme – ohne Referenz nichts. Eine von Hand
    getippte Referenz bleibt, wie sie ist."""
    return _CHECKSUM.sub("", key) or None if key else None


def unnumbered(key: str) -> str:
    """Der Schlüssel ohne «die wievielte gleiche» – was die Buchung selbst sagt, in jeder Reihenfolge."""
    return _NUMBER.sub(r"\1", key)


def party_name(row: Credit | Debit) -> Optional[str]:
    return row.creditor if isinstance(row, Debit) else row.debtor


def numbered(part: ET.Element) -> list[tuple[ET.Element, list[Credit | Debit]]]:
    """►►► **Die Buchungen eines Auszugs (bzw. einer Anzeige) mit ihren Zeilen und deren Schlüsseln** ◄◄◄ – die einzige Stelle, die einen
    Schlüssel vergibt. Gleiche Zeilen werden nach Zahlungsreferenz und Name gezählt, nicht nach ihrer Reihenfolge in der Datei."""
    booked = [e for e in children(part, "Ntry") if is_booked(e) and text(e, "CdtDbtInd") in SIDES]
    out = [(e, list(rows_of(e, text(part, "Acct", "Id", "IBAN")))) for e in booked]
    same: dict[tuple[str, bool], list[tuple[int, int]]] = {}
    for i, (entry, rows) in enumerate(out):
        for k, row in enumerate(rows):
            same.setdefault((row.key, is_reversal(entry)), []).append((i, k))
    for places in same.values():
        places.sort(key=lambda at: str((out[at[0]][1][at[1]].reference, party_name(out[at[0]][1][at[1]]), text(out[at[0]][0], "Amt"))))
        for n, (i, k) in enumerate(places[1:], start=2):
            out[i][1][k] = replace(out[i][1][k], key=f"{out[i][1][k].key}-{n}")
    return out


def details(entry: ET.Element) -> list[ET.Element]:
    """Die Einzelheiten einer Buchung (``TxDtls``) – leer, wenn die Bank keine liefert."""
    return [tx for d in children(entry, "NtryDtls") for tx in children(d, "TxDtls")]


def rows_of(entry: ET.Element, account: Optional[str]) -> Iterator[Credit | Debit]:
    """Je ``TxDtls`` eine Zeile – ``Credit`` (``CRDT``) bzw. ``Debit`` (``DBIT``), dieselben Stellen gelesen. Bei einem Storno ist die
    Gegenpartei die der ursprünglichen Buchung – also der anderen Seite."""
    side = text(entry, "CdtDbtInd") or ""
    if is_reversal(entry):
        side = "DBIT" if side == "CRDT" else "CRDT"
    role, word = SIDES[side]
    txs: list[Optional[ET.Element]] = [*details(entry)] or [None]
    day = date_in(entry, "ValDt", "BookgDt")
    if day is None:
        raise Invalid(f"Eine {word} der Bankdatei hat kein Datum (ValDt bzw. BookgDt).", field="file")
    for tx in txs:
        found = (amount_in(child(tx, "Amt")) or amount_in(child(tx, "AmtDtls", "TxAmt", "Amt"))
                 or (amount_in(child(entry, "Amt")) if len(txs) == 1 else None))
        if found is None:
            raise Invalid(f"Eine {word} vom {clock.day(day)} in der Bankdatei hat keinen lesbaren "
                          f"Betrag.", field="file")
        amount, currency = found
        ref, party = text(tx, "RmtInf", "Strd", "CdtrRefInf", "Ref"), party_of(tx, role)
        instructed = amount_in(child(tx, "AmtDtls", "InstdAmt", "Amt"))
        row: Credit | Debit = (Debit if side == "DBIT" else Credit)("", day, amount, currency, ref, party, instructed)
        yield replace(row, key=key_of(entry, tx, row, account))


def both(raw: bytes) -> tuple[list[Credit], list[Debit]]:
    """Gutschriften und Belastungen derselben Datei – jede Buchung einmal, auch wenn zwei Auszüge der Datei sie nennen."""
    root = parse(raw)
    found = {row.key: row for word in ("Ntfctn", "Stmt") for part in every(root, word)
             for entry, rows in numbered(part) if not is_reversal(entry) for row in rows}
    return ([r for r in found.values() if isinstance(r, Credit)], [r for r in found.values() if isinstance(r, Debit)])
