"""►►► **Die Datei für die ESTV – eCH-0217 Version 2.0.0, effektive Methode** (Buchhaltung 1b). ◄◄◄

Rein und deterministisch: dieselben Angaben geben dieselben Bytes. Man lädt sie im Portal der ESTV («MWST-Abrechnung pro»)
hoch; sie rechnet nach und weist ab, was nicht stimmt (Spezifikation Ziff. 7). Darum:

* Zahlen aus derselben Rechnung wie die Ansicht (``vat_return.Return``), Umsätze netto (``grossOrNet`` 1), nie neu gerechnet.
* Ein Wert von 0 steht nicht da (leere Elemente sind verboten); nur das Total der Entgelte und der Betrag stehen immer.
* **Eine Korrektur ersetzt die erste Abrechnung ganz** (Ziff. 3.1) – sie trägt wieder alle Zahlen, nie eine Differenz.

Das Schema und das amtliche Beispiel liegen in ``tests/ech0217``; jede gebaute Datei der Tests besteht sie.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional
from xml.sax.saxutils import escape

from . import uid
from . import vat_return as vr
from .errors import Conflict

_NS = 'xmlns:eCH-0058="http://www.ech.ch/xmlns/eCH-0058/5" xmlns:eCH-0217="http://www.ech.ch/xmlns/eCH-0217/2"'
#: Hersteller, Produkt, Version – so meldet sich das ERP (``sendingApplication``).
SOFTWARE = (("manufacturer", "INEXXIO"), ("product", "INEXXIO ERP"), ("productVersion", "1"))
NAME_MAX = 255

#: Ziffer → Element, in der Reihenfolge des Schemas.
TURNOVER = (("220", "suppliesToForeignCountries"), ("221", "suppliesAbroad"), ("235", "reductionOfConsideration"))
INPUT_TAX = (("400", "inputTaxMaterialAndServices"), ("405", "inputTaxInvestments"), ("410", "subsequentInputTaxDeduction"),
             ("415", "inputTaxCorrections"), ("420", "inputTaxReductions"))


@dataclass(frozen=True)
class Head:
    """Wer abrechnet, welches Quartal, Erstabrechnung oder Korrektur, und unter welchem Zeichen."""

    uid: str
    name: str
    first: date
    correction: bool
    reference: str
    created: datetime


def number_problem(raw: Optional[str]) -> Optional[str]:
    """►► **Warum die MWST-Nummer der Gesellschaft nicht in die Datei passt** – oder ``None``. ◄◄"""
    if not (raw or "").strip():
        return "Der Gesellschaft fehlt die MWST-Nummer – die ESTV erkennt sie daran."
    if not uid.normalize(raw).startswith("CHE"):
        return f"«{raw}» ist keine Schweizer MWST-Nummer – die Datei gibt es nur für die Schweiz."
    return uid.problem(raw)


def name_problem(name: str) -> Optional[str]:
    """Der Name der Gesellschaft: Pflicht, höchstens 255 Zeichen."""
    if not name.strip():
        return "Der Gesellschaft fehlt der Name."
    return f"Der Name der Gesellschaft ist zu lang – höchstens {NAME_MAX} Zeichen." if len(name) > NAME_MAX else None


def _el(tag: str, value: object, depth: int, ns: str = "eCH-0217") -> str:
    text = escape(str(value), {'"': "&quot;", "'": "&apos;"})
    return f"{'  ' * depth}<{ns}:{tag}>{text}</{ns}:{tag}>"


def _block(tag: str, inner: list[str], depth: int) -> list[str]:
    pad = "  " * depth
    return [f"{pad}<eCH-0217:{tag}>", *inner, f"{pad}</eCH-0217:{tag}>"]


def _amount(value: Decimal) -> str:
    return f"{value:.2f}"


def _general(h: Head) -> list[str]:
    created = h.created.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = [("uid", uid.normalize(h.uid)), ("organisationName", " ".join(h.name.split())), ("generationTime", created),
            ("reportingPeriodFrom", h.first.isoformat()),
            ("reportingPeriodTill", (vr.next_start(h.first) - timedelta(days=1)).isoformat()),
            ("typeOfSubmission", 2 if h.correction else 1), ("formOfReporting", 1), ("businessReferenceId", h.reference)]
    app = [_el(tag, value, 3, "eCH-0058") for tag, value in SOFTWARE]
    return _block("generalInformation", [_el(t, v, 2) for t, v in rows] + _block("sendingApplication", app, 2), 1)


def _per_rate(got: vr.Return, boxes: tuple[str, ...], tag: str) -> list[str]:
    out: list[str] = []
    for b in boxes:
        if got.net(b):
            line = got.lines[b]
            out += _block(tag, [_el("taxRate", _amount(line.rate), 3), _el("turnover", _amount(line.net), 3)], 2)
    return out


def build(got: vr.Return, head: Head) -> bytes:
    """►►► **Die Abrechnung als Datei.** ◄◄◄ Was sie nicht tragen kann, hält mit einem Satz an."""
    why = number_problem(head.uid) or name_problem(head.name)
    if why:
        raise Conflict(why)
    known = {"200", "299", "399", "479", "500", "510", "910", *vr.RATE_BOXES, *vr.ACQUISITION_BOX.values(),
             *(b for b, _ in (*TURNOVER, *INPUT_TAX))}
    if lost := [b for b in got.lines if b not in known]:
        raise Conflict(f"Die Ziffer {lost[0]} hat keinen Platz in der Datei für die ESTV.")
    turnover = [_el("totalConsideration", _amount(got.net("200")), 2)]
    turnover += [_el(tag, _amount(got.net(b)), 2) for b, tag in TURNOVER if got.net(b)]
    method = [_el("grossOrNet", 1, 2), *_per_rate(got, vr.RATE_BOXES, "suppliesPerTaxRate"),
              *_per_rate(got, tuple(vr.ACQUISITION_BOX.values()), "acquisitionTax")]
    method += [_el(tag, _amount(got.tax(b)), 2) for b, tag in INPUT_TAX if got.tax(b)]
    out = ['<?xml version="1.0" encoding="UTF-8"?>', f"<eCH-0217:VATDeclaration {_NS}>", *_general(head),
           *_block("turnoverComputation", turnover, 1), *_block("effectiveReportingMethod", method, 1),
           _el("payableTax", _amount(got.payable), 1)]
    if got.net("910"):
        out += _block("otherFlowsOfFunds", [_el("donations", _amount(got.net("910")), 2)], 1)
    return "\n".join([*out, "</eCH-0217:VATDeclaration>", ""]).encode("utf-8")
