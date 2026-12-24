"""►►► **Die Zahlungsdatei der Löhne – pain.001.001.09 (SPS 2026)** (Soll
``tests/payroll_cases/d2a_schnittstellen.md`` §1, Bauplan §8.11). ◄◄◄

Ohne Datenbank, deterministisch: dieselben Angaben geben dieselben Bytes (``build``). Ein B-Level
für die Löhne (``SALA``, ``BtchBookg=true``, ``CND`` – vertraulich), Inlandzahlungen (Art D, CHF,
IBAN CH/LI). Was das XSD nicht prüft, prüfen die Regeln hier, je in zwei Formen (Grund ↔ Tor):

* ``text_problem`` – nur Zeichen, die die Bank annimmt (UTF-8, Latin-1 und Extended-A, Ș ș Ț ț €);
  **nie still ersetzt**.
* ``ref_problem`` – Referenzen (``MsgId`` …): ``A–Z a–z 0–9``, Leerzeichen, ``' ( ) + , - . / : ?``,
  höchstens 35, nicht mit Leerzeichen oder ``/`` beginnen, nicht mit ``/`` enden, nie ``//``.
* ``address_problem`` – strukturierte Adresse mit **Ort und Land** (Pflicht seit November 2026,
  vom XSD nicht geprüft), Strasse höchstens 70, Ort höchstens 35, Name höchstens 140.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from xml.sax.saxutils import escape

NAMESPACE = "urn:iso:std:iso:20022:tech:xsd:pain.001.001.09"
#: Die Software in ``InitgPty/CtctDtls`` (IG §3.9).
SOFTWARE = (("NAME", "INEXXIO ERP"), ("PRVD", "INEXXIO"), ("SPSV", "0203"))
NAME_MAX, STREET_MAX, TOWN_MAX, ZIP_MAX, REF_MAX, USTRD_MAX = 140, 70, 35, 16, 35, 140
_REF = re.compile(r"^[A-Za-z0-9 '()+,\-./:?]+$")
_EXTRA = set("ȘșȚț€")


def _allowed(ch: str) -> bool:
    o = ord(ch)
    return 0x20 <= o <= 0x7E or 0xA0 <= o <= 0x17F or ch in _EXTRA


def text_problem(what: str, value: str) -> Optional[str]:
    """Ein Zeichen, das die Bank nicht annimmt (IG §3.1) – der Satz, oder ``None``."""
    bad = next((c for c in value if not _allowed(c)), None)
    if bad is not None:
        return f"{what} «{value}» enthält das Zeichen «{bad}», das die Bank nicht annimmt."
    return None


def ref_problem(value: str) -> Optional[str]:
    """Eine Referenz nach IG §3.2 – der Satz, oder ``None``."""
    if not value or len(value) > REF_MAX:
        return f"Die Referenz «{value}» hat {len(value)} Zeichen – erlaubt sind 1 bis {REF_MAX}."
    if not _REF.match(value):
        return f"Die Referenz «{value}» enthält ein Zeichen, das in Referenzen nicht erlaubt ist."
    if value[0] in " /" or value.endswith("/") or "//" in value:
        return f"Die Referenz «{value}» beginnt oder endet falsch (Leerzeichen, «/», «//»)."
    return None


@dataclass(frozen=True)
class Party:
    """Name, strukturierte Adresse und Konto – Arbeitgeberin oder Person."""
    name: str
    street: Optional[str]
    zip: Optional[str]
    town: Optional[str]
    country: Optional[str]
    iban: str


def address_problem(p: Party, place: str = "in der privaten Anschrift") -> Optional[str]:
    """►► **Name und Adresse, wie die Bank sie verlangt** – Ort und Land Pflicht (IG §3.11), nie
    gekürzt; der Satz, oder ``None``. ◄◄ ``place``: wo die Anschrift steht (Person oder Gesellschaft)."""
    if not (p.town or "").strip():
        return f"Der Ort fehlt {place}."
    if not re.fullmatch(r"[A-Z]{2}", p.country or ""):
        return f"Das Land fehlt {place}."
    for what, value, limit in (("Der Name", p.name, NAME_MAX), ("Die Strasse", p.street, STREET_MAX),
                               ("Der Ort", p.town, TOWN_MAX), ("Die PLZ", p.zip, ZIP_MAX)):
        if value and len(value) > limit:
            return f"{what} «{value}» hat {len(value)} Zeichen – die Bank nimmt höchstens {limit}."
        if value and (why := text_problem(what, value)):
            return why
    return None


@dataclass(frozen=True)
class Payment:
    """Eine Lohnzahlung (C-Level)."""
    end_to_end: str
    creditor: Party
    amount: Decimal


def amount_text(x: Decimal) -> str:
    """Punkt, zwei Nachkommastellen, ohne führende Nullen (IG §3.7)."""
    return f"{Decimal(x):.2f}"


def _el(tag: str, value: str, pad: str) -> str:
    return f"{pad}<{tag}>{escape(value)}</{tag}>\n"


def _address(p: Party, pad: str) -> str:
    inner = "".join(_el(t, v, pad + "  ") for t, v in (
        ("StrtNm", p.street), ("PstCd", p.zip), ("TwnNm", p.town), ("Ctry", p.country)) if v)
    return f"{pad}<PstlAdr>\n{inner}{pad}</PstlAdr>\n"


def _header(msg_id: str, created: datetime, payments: list[Payment], debtor: Party) -> str:
    total = sum((p.amount for p in payments), Decimal(0))
    software = "".join(
        f"          <Othr>\n            <ChanlTp>{k}</ChanlTp>\n            <Id>{escape(v)}</Id>\n"
        f"          </Othr>\n" for k, v in SOFTWARE)
    return (f"    <GrpHdr>\n{_el('MsgId', msg_id, '      ')}"
            f"{_el('CreDtTm', created.isoformat(timespec='seconds'), '      ')}"
            f"{_el('NbOfTxs', str(len(payments)), '      ')}"
            f"{_el('CtrlSum', amount_text(total), '      ')}"
            f"      <InitgPty>\n{_el('Nm', debtor.name, '        ')}"
            f"        <CtctDtls>\n{software}        </CtctDtls>\n      </InitgPty>\n"
            f"    </GrpHdr>\n")


def _transaction(i: int, prefix: str, p: Payment) -> str:
    pad = "        "
    return (f"      <CdtTrfTxInf>\n{pad}<PmtId>\n{_el('InstrId', f'{prefix}-{i}', pad + '  ')}"
            f"{_el('EndToEndId', p.end_to_end, pad + '  ')}{pad}</PmtId>\n"
            f"{pad}<Amt>\n{pad}  <InstdAmt Ccy=\"CHF\">{amount_text(p.amount)}</InstdAmt>\n"
            f"{pad}</Amt>\n{pad}<Cdtr>\n{_el('Nm', p.creditor.name, pad + '  ')}"
            f"{_address(p.creditor, pad + '  ')}{pad}</Cdtr>\n"
            f"{pad}<CdtrAcct>\n{pad}  <Id>\n{_el('IBAN', p.creditor.iban, pad + '    ')}"
            f"{pad}  </Id>\n{pad}</CdtrAcct>\n")


def build(*, msg_id: str, created: datetime, prefix: str, execution: date, debtor: Party,
          payments: list[Payment], remittance: str) -> bytes:
    """►►► **Die Datei** – UTF-8 ohne BOM, ein B-Level. ◄◄◄ ``prefix`` = ``LOHN-<JJJJ>-<MM>``
    (``PmtInfId``, Stamm der ``InstrId``); ``remittance`` = «Lohn Januar 2027». Weist ab
    (``ValueError``), was die Bank abweisen würde – die Regeln oben; der Dienst prüft sie vorher
    je Person (Halt mit Satz)."""
    _check(msg_id, prefix, debtor, payments, remittance)
    pad = "      "
    tx = "".join(_transaction(i, prefix, p) + f"        <RmtInf>\n"
                 f"{_el('Ustrd', remittance, '          ')}        </RmtInf>\n"
                 f"      </CdtTrfTxInf>\n" for i, p in enumerate(payments, start=1))
    body = (f"    <PmtInf>\n{_el('PmtInfId', prefix, pad)}{_el('PmtMtd', 'TRF', pad)}"
            f"{_el('BtchBookg', 'true', pad)}"
            f"{pad}<PmtTpInf>\n{pad}  <CtgyPurp>\n{pad}    <Cd>SALA</Cd>\n{pad}  </CtgyPurp>\n"
            f"{pad}</PmtTpInf>\n{pad}<ReqdExctnDt>\n{_el('Dt', execution.isoformat(), pad + '  ')}"
            f"{pad}</ReqdExctnDt>\n{pad}<Dbtr>\n{_el('Nm', debtor.name, pad + '  ')}"
            f"{_address(debtor, pad + '  ')}{pad}</Dbtr>\n"
            f"{pad}<DbtrAcct>\n{pad}  <Id>\n{_el('IBAN', debtor.iban, pad + '    ')}{pad}  </Id>\n"
            f"{pad}  <Tp>\n{pad}    <Prtry>CND</Prtry>\n{pad}  </Tp>\n{pad}</DbtrAcct>\n"
            f"{pad}<DbtrAgt>\n{pad}  <FinInstnId>\n{pad}    <ClrSysMmbId>\n{pad}      <ClrSysId>\n"
            f"{pad}        <Cd>CHBCC</Cd>\n{pad}      </ClrSysId>\n"
            f"{_el('MmbId', debtor.iban[4:9], pad + '      ')}{pad}    </ClrSysMmbId>\n"
            f"{pad}  </FinInstnId>\n{pad}</DbtrAgt>\n{_el('ChrgBr', 'SLEV', pad)}{tx}    </PmtInf>\n")
    xml = (f'<?xml version="1.0" encoding="UTF-8"?>\n<Document xmlns="{NAMESPACE}">\n'
           f"  <CstmrCdtTrfInitn>\n{_header(msg_id, created, payments, debtor)}{body}"
           f"  </CstmrCdtTrfInitn>\n</Document>\n")
    return xml.encode("utf-8")


def _check(msg_id: str, prefix: str, debtor: Party, payments: list[Payment], remittance: str) -> None:
    if not payments:
        raise ValueError("Ohne Zahlung gibt es keine Datei.")
    refs = [msg_id, prefix, *(f"{prefix}-{i}" for i in range(1, len(payments) + 1)),
            *(p.end_to_end for p in payments)]
    for why in (ref_problem(r) for r in refs):
        if why:
            raise ValueError(why)
    if len(remittance) > USTRD_MAX or (why := text_problem("Die Mitteilung", remittance)):
        raise ValueError(why or f"Die Mitteilung hat mehr als {USTRD_MAX} Zeichen.")
    for p in [debtor, *(x.creditor for x in payments)]:
        if why := address_problem(p):
            raise ValueError(why)
    for p in payments:
        if p.amount <= 0:
            raise ValueError(f"Die Zahlung {p.end_to_end} ist nicht über 0.")
