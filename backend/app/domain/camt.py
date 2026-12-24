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
* ►► **Die Referenz der Bank** (``key``, wird ``money_events.reference``) – sie macht dieselbe
  Gutschrift beim zweiten Einlesen wiedererkennbar und muss darum je Gutschrift fest sein:
  ``TxDtls/Refs/AcctSvcrRef`` (die Bank kennzeichnet die einzelne Gutschrift), sonst
  ``Ntry/AcctSvcrRef`` + «-» + Stelle der Zeile in der Buchung (ab 1); fehlt beides, eine Prüfsumme über Seite, Datum,
  Betrag, Referenz, Zahler, ``NtryRef`` und die wievielte gleiche Zeile es in der Datei ist (``#…``). Die Stelle
  hängt immer an, auch bei einer einzigen Zeile – so bleibt der Schlüssel gleich, ob die Bank die
  Buchung als Sammel- oder Einzelgutschrift liefert. Nennt die Bank dieselbe Referenz an mehreren Zeilen
  einer Richtung, tragen sie ab der zweiten «~2» (``_once``) – sonst ginge die zweite als «schon gebucht» verloren. ``NtryRef`` allein ist **kein** Schlüssel: dort steht bei
  Sammelgutschriften die QR-IBAN (Handbuch der SIX 2.3, 4.1.4) – jeden Tag dieselbe. ◄◄

Gelesen wird **unabhängig vom Namensraum** (auf den lokalen Namen): camt.054.001.04 · .08 und
camt.053 gehen gleich. **Sicher**: höchstens ``MAX_BYTES``, keine Datei mit ``<!DOCTYPE`` oder
``<!ENTITY`` (keine Entitäten, keine Bombe), ``xml.etree.ElementTree``.
"""

from __future__ import annotations

import hashlib
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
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
    if el is None:
        return None
    try:
        return Decimal((el.text or "").strip()), (el.get("Ccy") or "").upper()
    except InvalidOperation:
        return None


def party_of(tx: Optional[ET.Element], role: str) -> Optional[str]:
    """Der Name der Gegenpartei – ``Dbtr`` (wer uns zahlt) bzw. ``Cdtr`` (wem wir zahlen)."""
    found = child(tx, "RltdPties", role)
    return text(found, "Nm") or text(found, "Pty", "Nm")


def is_booked(entry: ET.Element) -> bool:
    return (text(entry, "Sts", "Cd") or text(entry, "Sts")) not in NOT_BOOKED


def is_reversal(entry: ET.Element) -> bool:
    return (text(entry, "RvslInd") or "").lower() in ("true", "1")


def key_of(entry: ET.Element, tx: Optional[ET.Element], index: int, facts: tuple[object, ...],
           seen: Counter[str]) -> str:
    """Die Referenz der Bank – siehe Modultext. ``seen`` zählt gleiche Schlüssel und gleiche Zeilen ohne Referenz in dieser Datei."""
    own = text(tx, "Refs", "AcctSvcrRef")
    base = text(entry, "AcctSvcrRef")
    if own or base:
        return _once(own or f"{base}-{index}", facts, seen)
    parts = (*facts, text(entry, "NtryRef"))
    digest = hashlib.sha256("|".join(str(f) for f in parts).encode()).hexdigest()[:20]
    seen[digest] += 1
    return f"#{digest}-{seen[digest]}"


#: Trennt den Schlüssel von «zum wievielten Mal in dieser Datei».
AGAIN = "~"


def _once(key: str, facts: tuple[object, ...], seen: Counter[str]) -> str:
    """Trägt eine zweite Zeile derselben Richtung in der Datei dieselbe Referenz (zwei Zahlungen einer Buchung, eine Zahlung und ihre
    Gebühr), hängt «~2» an. Die erste behält ihren Schlüssel: was früher gebucht wurde, bleibt wiedererkannt."""
    seen[f"{facts[0]}|{key}"] += 1
    n = seen[f"{facts[0]}|{key}"]
    return key if n == 1 else f"{key}{AGAIN}{n}"


def details(entry: ET.Element) -> list[ET.Element]:
    """Die Einzelheiten einer Buchung (``TxDtls``) – leer, wenn die Bank keine liefert."""
    return [tx for d in children(entry, "NtryDtls") for tx in children(d, "TxDtls")]


def rows_of(entry: ET.Element, side: str, seen: Counter[str]) -> Iterator[Credit | Debit]:
    """Je ``TxDtls`` eine Zeile – ``Credit`` (``CRDT``) bzw. ``Debit`` (``DBIT``), dieselben Stellen gelesen."""
    role, word = SIDES[side]
    txs: list[Optional[ET.Element]] = [*details(entry)] or [None]
    day = date_in(entry, "ValDt", "BookgDt")
    if day is None:
        raise Invalid(f"Eine {word} der Bankdatei hat kein Datum (ValDt bzw. BookgDt).", field="file")
    for index, tx in enumerate(txs, start=1):
        found = (amount_in(child(tx, "Amt")) or amount_in(child(tx, "AmtDtls", "TxAmt", "Amt"))
                 or (amount_in(child(entry, "Amt")) if len(txs) == 1 else None))
        if found is None:
            raise Invalid(f"Eine {word} vom {clock.day(day)} in der Bankdatei hat keinen lesbaren "
                          f"Betrag.", field="file")
        amount, currency = found
        ref = text(tx, "RmtInf", "Strd", "CdtrRefInf", "Ref")
        party = party_of(tx, role)
        key = key_of(entry, tx, index, (side, day, amount, currency, ref, party), seen)
        instructed = amount_in(child(tx, "AmtDtls", "InstdAmt", "Amt"))
        if side == "DBIT":
            yield Debit(key=key, day=day, amount=amount, currency=currency, reference=ref, creditor=party,
                        instructed=instructed)
        else:
            yield Credit(key=key, day=day, amount=amount, currency=currency, reference=ref, debtor=party,
                         instructed=instructed)


def _side(root: ET.Element, side: str) -> list[Credit | Debit]:
    seen: Counter[str] = Counter()
    return [row for entry in every(root, "Ntry")
            if text(entry, "CdtDbtInd") == side and is_booked(entry) and not is_reversal(entry)
            for row in rows_of(entry, side, seen)]


def both(raw: bytes) -> tuple[list[Credit], list[Debit]]:
    """Gutschriften und Belastungen derselben Datei – einmal gelesen."""
    root = parse(raw)
    return ([r for r in _side(root, "CRDT") if isinstance(r, Credit)],
            [r for r in _side(root, "DBIT") if isinstance(r, Debit)])
