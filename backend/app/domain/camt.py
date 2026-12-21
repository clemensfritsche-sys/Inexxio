"""►►► **Die Bankdatei lesen – camt.054 und camt.053 (ISO 20022), rein, ohne Datenbank.** ◄◄◄
(Neubau E3, Soll ``docs/konzept/neubau/e3-geld-herein.md`` «Bankdatei»)

Gelesen werden **Gutschriften** (``CdtDbtInd`` = ``CRDT``, ``credits``) und – seit E6-3 – **Belastungen**
(``DBIT``, ``debits``: was wir einem Lieferanten im E-Banking bezahlten), je gebucht (Status nicht ``PDNG`` ·
``INFO``) und keine Storno-Buchung (``RvslInd``). Beide Seiten lesen dieselben Stellen; verschieden ist nur die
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
  ``Ntry/AcctSvcrRef`` + «-» + Stelle der Zeile in der Buchung (ab 1), sonst ``NtryRef`` + «-» + Stelle;
  fehlt alles, eine Prüfsumme über Stelle der Buchung in der Datei, Datum, Betrag, Referenz, Zahler und
  Stelle der Zeile (``#…``; fest nur für dieselbe Datei – die Banken liefern ``AcctSvcrRef``). Die Stelle
  hängt immer an, auch bei einer einzigen Zeile – so bleibt der Schlüssel gleich, ob die Bank die
  Buchung als Sammel- oder Einzelgutschrift liefert. ◄◄

Gelesen wird **unabhängig vom Namensraum** (auf den lokalen Namen): camt.054.001.04 · .08 und
camt.053 gehen gleich. **Sicher**: höchstens ``MAX_BYTES``, keine Datei mit ``<!DOCTYPE`` oder
``<!ENTITY`` (keine Entitäten, keine Bombe), ``xml.etree.ElementTree``.
"""

from __future__ import annotations

import hashlib
import xml.etree.ElementTree as ET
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


def _local(tag: object) -> str:
    return str(tag).rsplit("}", 1)[-1]


def _child(el: Optional[ET.Element], *path: str) -> Optional[ET.Element]:
    """Das Kind auf dem Pfad ``path`` (lokale Namen) – oder ``None``."""
    for name in path:
        if el is None:
            return None
        el = next((c for c in el if _local(c.tag) == name), None)
    return el


def _children(el: ET.Element, name: str) -> list[ET.Element]:
    return [c for c in el if _local(c.tag) == name]


def _text(el: Optional[ET.Element], *path: str) -> Optional[str]:
    found = _child(el, *path)
    value = " ".join((found.text or "").split()) if found is not None else ""
    return value or None


def _all(el: ET.Element, name: str) -> Iterator[ET.Element]:
    return (e for e in el.iter() if _local(e.tag) == name)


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
    if not any(_local(c.tag) in ROOTS for c in root):
        raise Invalid(NOT_CAMT, field="file")
    return root


def _day(entry: ET.Element) -> Optional[date]:
    for where in ("ValDt", "BookgDt"):
        value = _text(entry, where, "Dt") or (_text(entry, where, "DtTm") or "")[:10] or None
        if value:
            try:
                return date.fromisoformat(value[:10])
            except ValueError:
                continue
    return None


def _amount(el: Optional[ET.Element]) -> Optional[tuple[Decimal, str]]:
    if el is None:
        return None
    try:
        return Decimal((el.text or "").strip()), (el.get("Ccy") or "").upper()
    except InvalidOperation:
        return None


def _party(tx: Optional[ET.Element], role: str) -> Optional[str]:
    """Der Name der Gegenpartei – ``Dbtr`` (wer uns zahlt) bzw. ``Cdtr`` (wem wir zahlen)."""
    found = _child(tx, "RltdPties", role)
    return _text(found, "Nm") or _text(found, "Pty", "Nm")


def _booked(entry: ET.Element, side: str) -> bool:
    status = _text(entry, "Sts", "Cd") or _text(entry, "Sts")
    return (_text(entry, "CdtDbtInd") == side and status not in NOT_BOOKED
            and (_text(entry, "RvslInd") or "").lower() != "true")


def _key(entry: ET.Element, tx: Optional[ET.Element], index: int, facts: tuple[object, ...]) -> str:
    """Die Referenz der Bank – siehe Modultext (``TxDtls`` · ``Ntry`` + Stelle · ``NtryRef`` + Stelle)."""
    own = _text(tx, "Refs", "AcctSvcrRef")
    if own:
        return own
    for base in (_text(entry, "AcctSvcrRef"), _text(entry, "NtryRef")):
        if base:
            return f"{base}-{index}"
    digest = hashlib.sha256("|".join(str(f) for f in facts).encode()).hexdigest()[:20]
    return f"#{digest}-{index}"


def _rows_of(entry: ET.Element, place: int, side: str) -> Iterator[Credit | Debit]:
    """Je ``TxDtls`` eine Zeile – ``Credit`` (``CRDT``) bzw. ``Debit`` (``DBIT``), dieselben Stellen gelesen."""
    role, word = SIDES[side]
    txs: list[Optional[ET.Element]] = [
        tx for d in _children(entry, "NtryDtls") for tx in _children(d, "TxDtls")] or [None]
    day = _day(entry)
    if day is None:
        raise Invalid(f"Eine {word} der Bankdatei hat kein Datum (ValDt bzw. BookgDt).", field="file")
    for index, tx in enumerate(txs, start=1):
        found = (_amount(_child(tx, "Amt")) or _amount(_child(tx, "AmtDtls", "TxAmt", "Amt"))
                 or (_amount(_child(entry, "Amt")) if len(txs) == 1 else None))
        if found is None:
            raise Invalid(f"Eine {word} vom {clock.day(day)} in der Bankdatei hat keinen lesbaren "
                          f"Betrag.", field="file")
        amount, currency = found
        ref = _text(tx, "RmtInf", "Strd", "CdtrRefInf", "Ref")
        party = _party(tx, role)
        key = _key(entry, tx, index, (place, day, amount, currency, ref, party))
        instructed = _amount(_child(tx, "AmtDtls", "InstdAmt", "Amt"))
        if side == "DBIT":
            yield Debit(key=key, day=day, amount=amount, currency=currency, reference=ref, creditor=party,
                        instructed=instructed)
        else:
            yield Credit(key=key, day=day, amount=amount, currency=currency, reference=ref, debtor=party,
                         instructed=instructed)


def _side(root: ET.Element, side: str) -> list[Credit | Debit]:
    return [row for place, entry in enumerate(_all(root, "Ntry"), start=1) if _booked(entry, side)
            for row in _rows_of(entry, place, side)]


def credits(raw: bytes) -> list[Credit]:
    """►►► **Die Gutschriften einer Bankdatei** – in der Reihenfolge der Datei; Belastungen,
    vorgemerkte und stornierte Buchungen gehören nicht dazu. ◄◄◄"""
    return [r for r in _side(parse(raw), "CRDT") if isinstance(r, Credit)]


def debits(raw: bytes) -> list[Debit]:
    """►►► **Die Belastungen einer Bankdatei** (E6-3, L16) – in der Reihenfolge der Datei; Gutschriften,
    vorgemerkte und stornierte Buchungen gehören nicht dazu. ◄◄◄"""
    return [r for r in _side(parse(raw), "DBIT") if isinstance(r, Debit)]


def both(raw: bytes) -> tuple[list[Credit], list[Debit]]:
    """Gutschriften und Belastungen derselben Datei – einmal gelesen."""
    root = parse(raw)
    return ([r for r in _side(root, "CRDT") if isinstance(r, Credit)],
            [r for r in _side(root, "DBIT") if isinstance(r, Debit)])
