"""►►► **Was eine abgeschlossene Abrechnung heute anders rechnete** – rein, nur Beträge. ◄◄◄

Verglichen wird je Lohnart, nie der Text: ein anderer Satz auf dem Papier ist kein anderer Lohn (Soll
``tests/payroll_cases/d3_soll.md`` §1.10). ``drift`` ist der Hinweis im Lauf für einen gewöhnlichen Monat.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any, Collection, Mapping, Optional, Sequence

from . import payroll as pr
from .number import grouped

ZERO = Decimal(0)
#: Die Teile einer Abrechnung mit Zeilen und ihr Vorzeichen in der Auszahlung.
PARTS = (("earnings", 1), ("deductions", -1), ("after_net", 1))
Slip = Mapping[str, Any]


def amounts(slip: Slip) -> dict[tuple[str, str], Decimal]:
    """►► **Die Beträge einer Abrechnung** – (Teil, Lohnart) → Summe, die Firma je Beitrag; ohne Nullen. ◄◄"""
    out: dict[tuple[str, str], Decimal] = defaultdict(lambda: ZERO)
    for part, _ in PARTS:
        for ln in slip.get(part) or ():
            out[part, ln["kind"]] += Decimal(ln["amount"])
    for key, value in (slip.get("employer") or {}).items():
        if key != "total":
            out["employer", key] += Decimal(value)
    return {k: v for k, v in out.items() if v}


def drift(now: Slip, then: Slip) -> Optional[str]:
    """►► **Rechnete eine abgeschlossene Abrechnung heute anders?** – der Satz, ``None``: gleich. ◄◄ Die
    Pensionskasse zählt nicht: sie gleicht sich im nächsten Monat selbst aus (kumuliert im Jahr) – eine Zeile von
    Hand zählte sie doppelt."""
    new, old = amounts(now), amounts(then)
    sign = dict(PARTS)
    person = firm = ZERO
    for part, kind in new.keys() | old.keys():
        if kind in ("ded_bvg", "bvg"):
            continue
        d = new.get((part, kind), ZERO) - old.get((part, kind), ZERO)
        if part == "employer":
            firm += d
        else:
            person += sign[part] * d
    if person:
        more = "mehr" if person > 0 else "weniger"
        return (f"Diese Abrechnung ist abgeschlossen, rechnete heute aber CHF {grouped(abs(person))} {more} aus – "
                f"wenn das stimmt, im nächsten offenen Monat mit einer Zeile von Hand ausgleichen.")
    if firm:
        return (f"Diese Abrechnung ist abgeschlossen; die Beiträge der Firma rechnete das ERP heute um CHF "
                f"{grouped(abs(firm))} anders – die Kasse gleicht es mit der Jahresabrechnung aus.")
    return None


# ─── Der Nachlauf nach dem Austritt (Soll d3 §1.10) ─────────────────────────────────────────

#: Angaben in ``sums``, die ein Tag sind – nie abgezogen, es gilt der heutige Stand.
DAYS = ("paid_until", "nbu_until")


def _cents(x: Decimal) -> str:
    return str(x.quantize(Decimal("0.01")))


def _minus(new: Any, old: Any) -> Any:
    """Ein Wert der Jahressummen: neu − schon abgerechnet; je Schlüssel, wo es eine Tabelle ist."""
    if isinstance(new, Mapping) or isinstance(old, Mapping):
        new, old = new or {}, old or {}
        out = {k: Decimal(new.get(k) or 0) - Decimal(old.get(k) or 0) for k in [*new, *(k for k in old if k not in new)]}
        return {k: str(v) for k, v in out.items() if v}
    if isinstance(new, int) or isinstance(old, int):
        return int(new or 0) - int(old or 0)
    return str(Decimal(new or 0) - Decimal(old or 0))


def _sums(now: Slip, base: Sequence[Slip]) -> dict[str, Any]:
    out = dict(pr.sums_of(now))
    for b in base:
        old = pr.sums_of(b)
        for k in out.keys() | old.keys():
            if k not in DAYS:
                out[k] = _minus(out.get(k), old.get(k))
    return out


def _child(ln: Mapping[str, Any]) -> str:
    """Das Kind einer Familienzulage (der Anfang der Notiz, wie die Jahresliste es liest) – sonst leer."""
    return (ln.get("note") or "").split(",")[0].strip() if ln["kind"].startswith("allowance_") else ""


def _joined(new: list[dict], old: list[dict]) -> dict:
    """Eine Lohnart, die sich änderte: EINE Zeile mit dem Unterschied."""
    amount = sum((Decimal(x["amount"]) for x in new), ZERO) - sum((Decimal(x["amount"]) for x in old), ZERO)
    rates = {x.get("rate") for x in new + old}
    bases = [x.get("base") for x in new + old]
    base = (sum((Decimal(x["base"]) for x in new), ZERO) - sum((Decimal(x["base"]) for x in old), ZERO)
            if len(rates) == 1 and all(b is not None for b in bases) else None)
    first = (new or old)[-1]
    out = {"kind": first["kind"], "word": first["word"], "note": ", ".join(x for x in (_child(first), "Unterschied zur bisherigen Abrechnung") if x),
           "base": None if base is None else _cents(base), "rate": first.get("rate") if base is not None else None,
           "amount": _cents(amount)}
    return {**out, "la": first["la"]} if first.get("la") is not None else out


def _lines(now: Slip, base: Sequence[Slip], part: str) -> list[dict]:
    """►► **Die Zeilen des Unterschieds** – was unverändert schon abgerechnet ist, fällt weg; eine neue Zeile bleibt, wie
    sie ist; was sich änderte, wird je Lohnart (Ziffer des Lohnausweises, Kind) eine Zeile. ◄◄ Ein Abzug mit anderer Basis
    bleibt auch mit Betrag 0 (die Jahresliste zählt seine Basis)."""
    def key(ln: dict) -> tuple:
        return ln["kind"], ln.get("la") or "", _child(ln)
    new, old = list(now.get(part) or ()), [ln for b in base for ln in b.get(part) or ()]
    for ln in list(new):
        twin = next((x for x in old if key(x) == key(ln) and x["amount"] == ln["amount"]
                     and (x.get("note"), x.get("base")) == (ln.get("note"), ln.get("base"))), None)
        if twin is not None:
            new.remove(ln)
            old.remove(twin)
    out = []
    for k in dict.fromkeys(key(ln) for ln in new + old):
        mine, theirs = [x for x in new if key(x) == k], [x for x in old if key(x) == k]
        if not theirs:
            out += [x for x in mine if Decimal(x["amount"]) or Decimal(x.get("base") or 0)]
            continue
        ln = _joined(mine, theirs)
        if Decimal(ln["amount"]) or Decimal(ln["base"] or 0):
            out.append(ln)
    return out


def digest(slip: Slip) -> str:
    """►► **Genau dieser Unterschied** – die Prüfsumme seiner Beträge, damit «von Hand geregelt» nur ihn meint. ◄◄"""
    found = sorted([part, kind, _cents(v)] for (part, kind), v in amounts(slip).items())
    return hashlib.sha256(json.dumps([slip["from"], *found]).encode()).hexdigest()


def difference(now: Slip, base: Sequence[Slip], *, month: date, exit_day: date, ids: Sequence[int],
               used: Collection[int] = ()) -> dict[str, Any]:
    """►►► **Der Nachlauf** – die Schlussabrechnung, wie sie heute wäre, minus alles, was für den Austritt schon
    abgerechnet ist: Zeile für Zeile, Beiträge der Firma und Jahressummen. ◄◄◄ Keine zweite Rechnung, darum gilt auf den
    Rappen: bisherige Abrechnungen + Nachlauf = heutige Schlussabrechnung. ``from`` · ``to`` bleiben die des
    Austrittsmonats (zu ihm zählt er), ``cum`` ist der Stand nach ihm. ``used``: die Zeilen von Hand, die schon in
    ``base`` stehen – ``lines`` nennt nur die neuen."""
    def left(key: str) -> str:
        return _cents(Decimal(now[key]) - sum((Decimal(b[key]) for b in base), ZERO))
    firm = {k: _cents(Decimal(now["employer"].get(k) or 0) - sum((Decimal(b["employer"].get(k) or 0) for b in base), ZERO))
            for k in dict.fromkeys(k for s in (now, *base) for k in s["employer"])}
    return {"month": month.isoformat(), "from": now["from"], "to": now["to"],
            **{part: _lines(now, base, part) for part, _ in PARTS},
            **{k: left(k) for k in ("gross", "total_deductions", "net", "payout")},
            "employer": firm, "sums": _sums(now, base), "cum": now["cum"], "qst": None,
            "ahv_from": now.get("ahv_from"), "warnings": [], "time": None,
            "lines": [i for i in now.get("lines") or () if i not in used],
            "late": {"exit_day": exit_day.isoformat(), "base": list(ids),
                     "undone": [b["month"] for b in base if not b.get("late") and b["month"] > exit_day.isoformat()]}}


def undone(slips: Sequence[Slip]) -> set[str]:
    """►► **Monate nach dem Austritt, die schon bezahlt waren** ◄◄ und die ein Nachlauf zurücknahm (``late.undone``) – ihre
    Abrechnungen sind kein Lohn und kein Wiedereintritt."""
    return {m for s in slips if s.get("late") for m in s["late"].get("undone") or ()}


def out_of_reach(slip: Slip, *, qst: bool, death: bool) -> bool:
    """Ein Unterschied, den das ERP nie auszahlt – nach einem Todesfall, oder wenn er die Quellensteuer berührt: sie hängt
    am Bruttolohn. Spesen und die Pensionskasse ändern sie nicht."""
    return death or (qst and any(part == "earnings" or kind == "ded_qst" for part, kind in amounts(slip)))


def halts(slip: Slip, *, qst: bool, death: bool) -> list[str]:
    """►► **Was ein Nachlauf nicht rechnen kann** (Soll §6) – die Sätze, mit dem Ausweg. ◄◄"""
    if death:
        return ["Nach einem Todesfall zahlt das ERP keinen Nachlauf – den Unterschied mit den Hinterbliebenen von Hand "
                "regeln."]
    if out_of_reach(slip, qst=qst, death=death):
        return ["Der Nachlauf ändert den Lohn einer Person mit Quellensteuer – das rechnet das ERP nicht. Den Unterschied "
                "mit dem Steueramt klären; Spesen allein gehen."]
    payout = Decimal(slip["payout"])
    if payout < 0:
        return [f"Der Nachlauf ergibt eine Rückforderung von CHF {grouped(-payout)}. Eine Zeile «Vorschuss / "
                f"Rückzahlung» über +{grouped(-payout)} erfassen: dann ist die Auszahlung 0, und die Person schuldet der "
                f"Firma diesen Betrag."]
    return []


def span(slips: Sequence[Slip]) -> tuple[date, date]:
    """►► **Von wann bis wann eine Person Lohn hatte.** ◄◄ Ein Nachlauf kennt den Austritt: steht der Austrittsmonat
    schon als ganzer Monat da (der Austritt kam erst danach), endet der Lohn am Austrittstag – nicht am Monatsende, und
    nicht mit einem späteren Monat, den der Nachlauf zurücknahm. Nur ein Wiedereintritt geht weiter."""
    exits = [date.fromisoformat(s["late"]["exit_day"]) for s in slips if s.get("late")]
    a = min(date.fromisoformat(s["from"]) for s in slips)
    b = max(date.fromisoformat(s["to"]) for s in slips)
    gone = undone(slips)
    starts = [date.fromisoformat(s["from"]) for s in slips if not s.get("late") and s["month"] not in gone]
    if exits and not any(d > max(exits) for d in starts):
        b = min(b, max(exits))
    return a, b
