"""**Die Anbindung des MWST-Soll an den Neubau** (``domain/money``, Bauplan E2).

EINE Funktion ``rechne(fall) -> dict`` – wie ``alt.py``, aber Rechnung und Entgeltsminderung
rechnet jetzt der neue Kern: Steuercode mit Satz am Leistungsdatum (heute), Rundung je Satz auf
der Summe (``money.tax_on``), wählbare Codes nach Anschrift (``money.choices``), das Wort des
Papiers (``money.paper_word``); seit E3 auch Saldo und Ausgleich (``money.balance``) und Skonto je
Satz als verteilte Ausbuchung (``money.allocate``). Was noch nicht gebaut ist (Lieferantenrechnung E6,
Gutschrift und Mahnung E5), fährt weiter die Bibliothek (``alt.py``) – dieselbe Tabelle, bis die
Etappe ihren Teil hierher holt.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.core import clock
from app.domain import currency as cur
from app.domain import money
from tests.money_cases import alt
from tests.money_cases.alt import NichtGebaut  # noqa: F401 – der Test fängt sie hier

__all__ = ["NichtGebaut", "rechne"]


def _nets(positionen: list[dict], satz: str | None, code: str) -> list[tuple[str, Decimal]]:
    out = []
    for p in positionen:
        net = (Decimal(p["teilbetrag"]) if "teilbetrag" in p
               else money.line_net(Decimal(p["menge"]), Decimal(p["preis"]), code))
        out.append((p.get("satz") or satz, net))
    return out


def _rows(rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    return [{"satz": r["code"], "prozent": r["rate"], "netto": r["net"], "steuer": r["tax"],
             "pflichtsatz": r.get("note")} for r in rows]


def _summe(rows: list[dict[str, str]], code: str) -> dict[str, str]:
    t = money.totals(rows, code)
    return {"netto": t["net"], "steuer": t["tax"], "brutto": t["gross"]}


def _rechnung(e: dict) -> dict:
    code = e["waehrung"]
    out: dict[str, Any] = {}
    satz = None
    if "ort" in e:
        o = e["ort"]
        found = money.choices(service=o["dienstleistung"], delivery_country=o["lieferland"],
                              seat_country=o["sitzland"], business=o["firma"])
        out["saetze_waehlbar"] = list(found)
        satz = found[0] if len(found) == 1 else None
    nets = _nets(e["positionen"], satz, code)
    rows = money.split(nets, code, clock.today())
    out["aufteilung"] = _rows(rows)
    out["summe"] = _summe(rows, code)
    out["papier"] = money.paper_word(Decimal(money.totals(rows, code)["gross"]),
                                     [c for c, _ in nets])
    return out


def _entgeltsminderung(e: dict) -> dict:
    """Skonto je Satz (M14) wie E3 es bucht: die Ausbuchung (brutto) über ``money.allocate`` nach den
    Brutto-Beträgen je Satz verteilt, die Steuer aus dem Brutto heraus."""
    code = e["waehrung"]
    rows = money.split(_nets(e["positionen"], None, code), code, clock.today())
    gross = Decimal(money.totals(rows, code)["gross"])
    cut = cur.round_to(gross * Decimal(e["prozent"]) / Decimal(100), code)
    weights = {r["code"]: Decimal(r["net"]) + Decimal(r["tax"]) for r in rows}
    parts = money.allocate(cut, weights, code, clock.today())
    return {"aufteilung": _rows(parts), "summe": _summe(parts, code)}


#: Die Tabelle nennt die behaltene Überzahlung mit dem Wort des alten Kerns («tip»).
_AUSGLEICH = {money.WRITEOFF: "writeoff", money.OVERPAYMENT: "tip"}


def _saldo(e: dict) -> dict:
    """Saldo, Zustand und Ausgleich über ``money.balance`` (E3): die Rechnung als Ereignis, das Geld
    als Zahlungen, der Ausgleich als Ausbuchung bzw. behaltene Überzahlung über den Rest."""
    code = e["waehrung"]
    rows = money.split(_nets(e["positionen"], None, code), code, clock.today())
    gross = Decimal(money.totals(rows, code)["gross"])
    entries = [money.Entry(money.INVOICE, gross)] + [money.Entry(k, Decimal(v)) for k, v in e["geld"]]
    now = money.balance(entries)
    kind = money.settle_kind(now)
    after = now
    if kind is not None:
        after = money.balance(entries + [money.Entry(kind, abs(now.open))])
    return {"rechnung": cur.money(gross, code), "offen": cur.money(now.open, code),
            "zustand": now.state, "ausgleich": _AUSGLEICH.get(kind) if kind else None,
            "grund_pflicht": kind is not None and money.reason_problem(kind, None) is not None,
            "nach_ausgleich": {"offen": cur.money(after.open, code), "zustand": after.state}}


def rechne(fall: dict) -> dict:
    """Ein Fall der Tabelle → das Ergebnis, in der Form von ``fall["soll"]``."""
    neu = {"rechnung": _rechnung, "entgeltsminderung": _entgeltsminderung, "saldo": _saldo}
    if fall["art"] in neu:
        return neu[fall["art"]](fall["eingabe"])
    return alt.rechne(fall)
