"""►►► **Geht auf, was von einer Lieferantenrechnung gelesen ist?** – rein gerechnet, ohne Datenbank. ◄◄◄

Die KI liest ab, der Code rechnet nach: je Satz Netto × Satz = MWST (Toleranz wie ``money.bill_rows``), alles
zusammen = Gesamtbetrag. Die häufige Verwechslung: das Nettototal («Total exkl. MWST») steht im Feld des
steuerfreien Betrags – so würden aus 432.40 still 832.40, oder die Vorsteuer fiele weg.

* Geht es auf: übernommen, wie gelesen.
* Sonst werden die möglichen Lesarten durchgerechnet (``_readings``). **Nur wenn genau eine aufgeht**, gilt sie.
* Sonst bleiben Netto und MWST leer, mit dem Satz «Bitte prüfen: …» – nie still falsch.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Iterator, Optional

from . import currency as cur
from . import money

#: Die Sätze, die auf der Rechnung eines Lieferanten gedruckt sein können, und der steuerfreie Teil.
TAXED = ("normal", "reduced", "lodging")
CODES = TAXED + (money.NONE,)
#: Das Nettototal und das Total der MWST – nur zum Nachrechnen, nie eine Position.
NET_TOTAL, TAX_TOTAL = "net", "vat"
#: Der Anfang jedes Hinweises an einem Feld.
CHECK = "Bitte prüfen: "

Amounts = dict[str, Decimal]


@dataclass
class Settled:
    """Was in die Maske darf, und je Feld der Maske der Satz, was zu prüfen ist."""

    values: dict[str, str]
    doubts: dict[str, str] = field(default_factory=dict)


@dataclass
class _Read:
    nets: Amounts
    taxes: Amounts
    net: Optional[Decimal]
    vat: Optional[Decimal]
    amount: Optional[Decimal]
    currency: str
    day: date


def _fits(nets: Amounts, taxes: Amounts, r: _Read) -> bool:
    """►► **Geht diese Lesart auf?** Jede gedruckte MWST hat ihr Netto und passt dazu (auch ihr
    Total – sonst ginge Vorsteuer verloren), die Summe ist der Gesamtbetrag (fehlt er, zählt nur die MWST). ◄◄"""
    if not nets or any(c not in nets for c in taxes):
        return False
    total = held = Decimal(0)
    for code, net in nets.items():
        due = money.tax_on(net, money.purchase_rate(code, r.day), r.currency)
        tax = taxes.get(code, due)
        if abs(tax - due) > money.PRINTED_TOLERANCE:
            return False
        total, held = total + net + tax, held + tax
    if r.vat and abs(held - r.vat) > money.PRINTED_TOLERANCE:
        return False
    return r.amount is None or abs(total - r.amount) <= money.PRINTED_TOLERANCE


def _readings(r: _Read) -> Iterator[Amounts]:
    """►► **Die möglichen Lesarten der Netto-Beträge**: der steuerfreie Betrag ist das Nettototal (weg damit, oder
    er gehört zu einem Satz) · das Nettototal gehört zum einzigen Satz ohne Netto · das Netto eines Satzes ist der
    Gesamtbetrag ohne die gedruckte MWST. ◄◄"""
    free = r.nets.get(money.NONE)
    rest = {c: n for c, n in r.nets.items() if c != money.NONE}
    if free is not None and rest:
        yield rest
    if not (r.nets or r.taxes or r.vat) and r.net is not None and r.amount is not None:
        yield {money.NONE: r.net}                        # Netto = Total, keine Steuer gedruckt: ohne MWST
    for code in TAXED:
        if code not in rest:
            for net in (free, r.net):
                if net is not None:
                    yield {**rest, code: net}
        if code in r.taxes and r.amount is not None:
            for read in (rest, r.nets):
                others = {c: n for c, n in read.items() if c != code}
                yield {**others, code: r.amount - sum(r.taxes.values()) - sum(others.values())}


def _found(r: _Read) -> Optional[Amounts]:
    """Die eine Lesart, die aufgeht – oder ``None`` (keine oder mehrere). Zwei, die sich nur um Rappen unterscheiden
    (gerundetes Total), sind dieselbe: es gilt die gedruckte, sie kommt zuerst."""
    fitting = [n for n in _readings(r) if _fits(n, r.taxes, r)]
    if _fits(r.nets, r.taxes, r):
        if r.amount is not None:
            return r.nets
        fitting.append(r.nets)
    return fitting[0] if fitting and all(_same(n, fitting[0]) for n in fitting) else None


def _same(a: Amounts, b: Amounts) -> bool:
    return a.keys() == b.keys() and all(abs(a[c] - b[c]) <= 2 * money.PRINTED_TOLERANCE for c in a)


def settle(read: dict[str, str], today: date, billed: Optional[date] = None) -> Settled:
    """►►► **Das Gelesene nachgerechnet** – ``read`` in der Form der Maske (``reading.clean``); zurück ohne die
    beiden Totale, mit den Zweifeln je Feld (``lines`` · ``currency``). ◄◄◄"""
    values = {k: v for k, v in read.items() if k not in (NET_TOTAL, TAX_TOTAL)}
    code = read.get("currency") or money.HOME_CURRENCY
    r = _Read(nets=_amounts(read, "net"), taxes=_amounts(read, "tax"), net=_number(read.get(NET_TOTAL)),
              vat=_number(read.get(TAX_TOTAL)), amount=_number(read.get("amount")), currency=code, day=billed or today)
    for k in [k for k in values if k.startswith(("net_", "tax_"))]:
        del values[k]
    if not (r.nets or r.taxes or r.net or r.vat or r.amount):
        return Settled(values)
    doubts = {}
    if not read.get("currency"):
        doubts["currency"] = f"{CHECK}die Währung habe ich nicht gefunden – angenommen ist {code}."
    try:
        nets = _found(r)
    except ValueError:                                   # vor dem ersten Stichtag kennt das ERP keinen Satz
        nets = None
    if nets is None:
        doubts["lines"] = _why(r)
        return Settled(values, doubts)
    values.update({f"net_{c}": f"{n:.2f}" for c, n in nets.items()})
    taxed = [c for c in nets if c != money.NONE]
    printed = r.taxes or ({taxed[0]: r.vat} if r.vat and len(taxed) == 1 else {})
    values.update({f"tax_{c}": f"{t:.2f}" for c, t in printed.items()})
    if r.amount is None:
        doubts["lines"] = f"{CHECK}den Gesamtbetrag habe ich nicht gefunden – nachgerechnet ist nur die MWST."
    return Settled(values, doubts)


def _number(value: Optional[str]) -> Optional[Decimal]:
    return Decimal(value) if value else None


def _amounts(read: dict[str, str], side: str) -> Amounts:
    """Die Beträge je Satz – eine gelesene 0.00 heisst «gibt es nicht»."""
    found = {c: _number(read.get(f"{side}_{c}")) for c in CODES}
    return {c: n for c, n in found.items() if n}


def _why(r: _Read) -> str:
    """Der Satz, was nicht aufgeht – mit dem, was gelesen ist."""
    net, tax = r.net or sum(r.nets.values(), Decimal(0)), r.vat or sum(r.taxes.values(), Decimal(0))
    said = [f"{word} {cur.shown(value, r.currency)}" for word, value in
            (("netto", net), ("MWST", tax), ("Total", r.amount)) if value]
    if len(said) == 1:
        return f"{CHECK}gelesen ist nur {said[0]}."
    return f"{CHECK}die gelesenen Beträge gehen nicht auf ({', '.join(said)})."
