"""**Die Anbindung des MWST-Soll an den Neubau** (``domain/money``, Bauplan E2).

EINE Funktion ``rechne(fall) -> dict`` – wie ``alt.py``, aber Rechnung und Entgeltsminderung
rechnet jetzt der neue Kern: Steuercode mit Satz am Leistungsdatum (heute), Rundung je Satz auf
der Summe (``money.tax_on``), wählbare Codes nach Anschrift (``money.choices``), das Wort des
Papiers (``money.paper_word``). Was E2 noch nicht baut (Lieferantenrechnung E6, Saldo,
Gutschrift und Mahnung E3), fährt weiter die Bibliothek (``alt.py``) – dieselbe Tabelle, bis die
Etappe ihren Teil hierher holt.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.core import clock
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
    code = e["waehrung"]
    rows = money.split(_nets(e["positionen"], None, code), code, clock.today())
    cut = money.reduction(rows, Decimal(e["prozent"]), code)
    return {"aufteilung": _rows(cut), "summe": _summe(cut, code)}


def rechne(fall: dict) -> dict:
    """Ein Fall der Tabelle → das Ergebnis, in der Form von ``fall["soll"]``."""
    neu = {"rechnung": _rechnung, "entgeltsminderung": _entgeltsminderung}
    if fall["art"] in neu:
        return neu[fall["art"]](fall["eingabe"])
    return alt.rechne(fall)
