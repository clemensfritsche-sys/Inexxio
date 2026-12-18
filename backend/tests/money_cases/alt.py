"""**Die Anbindung des MWST-Soll an den ALTEN Beleg-Kern** (``domain/voucher``, ``services/voucher``).

EINE Funktion ``rechne(fall) -> dict`` – sie bekommt einen Fall aus ``mwst_soll.json`` und gibt
genau die Schlüssel seines ``soll`` zurück. Ab E2 ersetzt eine gleichnamige Funktion gegen den
neuen Kern (``domain/money``) diese Datei; Tabelle und Test bleiben.

Was der alte Kern nicht kann, sagt ``NichtGebaut`` (der Test markiert den Fall als erwarteten
Fehler, bis der neue Kern ihn rechnet).

Bewusst schlank: nur reine Funktionen, keine Datenbank. Wo der alte Kern eine Regel im Dienst
trägt, steht sie hier mit Verweis (``voucher_billing._our_sum``: Positionen über null;
``voucher_billing.settle``: Vorzeichen der Ausgleichszeile; ``voucher.storno_split``/
``credited``: Gutschrift = Rechnung minus schon Gemindertes je Satz); die Mahnung fährt die
echte ``voucher.next_reminder`` mit einem Beleg ohne Datenbank.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from typing import Any
from unittest import mock

from app.core import clock
from app.domain import currency as cur
from app.domain import voucher as vo


class NichtGebaut(Exception):
    """Der alte Kern kennt diese Rechnung nicht – Soll für den Neubau."""


# ─── Übersetzung Tabelle ↔ alter Kern ────────────────────────────────────────

def _lines(positionen: list[dict], satz: str | None = None) -> list[dict[str, Any]]:
    out = []
    for p in positionen:
        line = {"price": p["preis"], "quantity": p["menge"], "vat": p.get("satz") or satz}
        if "teilbetrag" in p:
            line["part"] = p["teilbetrag"]
        out.append(line)
    return out


def _rows(rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    return [{"satz": r["vat"], "prozent": r["rate"], "netto": r["net"], "steuer": r["tax"],
             "pflichtsatz": r.get("note")} for r in rows]


def _summe(rows: list[dict[str, str]], code: str) -> dict[str, str]:
    t = vo.totals(rows, code)
    return {"netto": t["net"], "steuer": t["tax"], "brutto": t["gross"]}


def _money(value: Decimal, code: str) -> str:
    return cur.money(value, code)


def _gross(positionen: list[dict], code: str) -> Decimal:
    """Unsere Rechnung: Positionen mit Betrag (``voucher_billing._our_sum``)."""
    lines = [ln for ln in _lines(positionen) if vo.line_net(ln, code) != 0]
    return vo.gross_of(lines, code)


def _entries(geld: list) -> list[tuple[str, Decimal]]:
    return [(kind, Decimal(value)) for kind, value in geld]


# ─── Die Arten ───────────────────────────────────────────────────────────────

def _rechnung(e: dict) -> dict:
    code = e["waehrung"]
    out: dict[str, Any] = {}
    satz = None
    if "ort" in e:
        o = e["ort"]
        choices = vo.vat_choices(service=o["dienstleistung"], delivery_country=o["lieferland"],
                                 seat_country=o["sitzland"], business=o["firma"])
        out["saetze_waehlbar"] = list(choices)
        satz = choices[0] if len(choices) == 1 else None
    lines = [ln for ln in _lines(e["positionen"], satz) if vo.line_net(ln, code) != 0]
    rows = vo.vat_split(lines, code)
    gross = vo.gross_of(lines, code)
    out["aufteilung"] = _rows(rows)
    out["summe"] = _summe(rows, code)
    out["papier"] = vo.document_word(vo.INVOICE_DOC, amount=gross)
    return out


def _lieferantenrechnung(e: dict) -> dict:
    code = e["waehrung"]
    return {"saetze_waehlbar": list(vo.purchase_vat_choices(e["lieferland"])),
            "aufteilung": _rows(vo.split_at(Decimal(e["brutto"]), e["satz"], code))}


def _state(total: Decimal, money: vo.Balance, *, cancelled: bool = False,
           overdue: bool = False) -> str:
    return vo.invoice_state(total, money.open, overdue=overdue, cancelled=cancelled)["state"]


def _saldo(e: dict) -> dict:
    code = e["waehrung"]
    gross = _gross(e["positionen"], code)
    entries = _entries(e["geld"])
    money = vo.balance(gross, gross, entries)
    kind = vo.settle_kind(money.open)
    after = money
    if kind is not None:
        # ``voucher_billing.settle``: Ausbuchung über den Rest, Überzahlung mit umgekehrtem Vorzeichen.
        rest = money.open
        after = vo.balance(gross, gross, entries + [(kind, rest if kind == vo.WRITEOFF else -rest)])
    try:
        vo.assert_reason(None)
        needs_reason = False
    except ValueError:
        needs_reason = kind == vo.WRITEOFF
    return {"rechnung": _money(gross, code), "offen": _money(money.open, code),
            "zustand": _state(gross, money), "ausgleich": kind, "grund_pflicht": needs_reason,
            "nach_ausgleich": {"offen": _money(after.open, code), "zustand": _state(gross, after)}}


def _gutschrift(e: dict) -> dict:
    code = e["waehrung"]
    lines = _lines(e["positionen"])
    invoice = vo.vat_split(lines, code)
    gross = vo.gross_of(lines, code)
    taken = [r for g in e["fruehere_gutschriften"] for r in vo.vat_split(_lines(g), code)]
    split = vo.less(invoice, taken, code)                    # voucher.storno_split
    credited = Decimal(vo.totals(split, code)["gross"])      # voucher.credited
    entries = _entries(e["geld"])
    money = vo.balance(gross, gross, entries, credited=credited)
    after = money
    if money.overpaid:                                       # Erstatten: Zahlung zurück
        after = vo.balance(gross, gross, entries + [(vo.PAYMENT, money.open)], credited=credited)
    return {"rechnung": _money(gross, code), "aufteilung": _rows(split),
            "gutgeschrieben": _money(credited, code), "offen": _money(money.open, code),
            "zustand": _state(gross, money, cancelled=True),
            "nach_erstattung": {"offen": _money(after.open, code),
                                "zustand": _state(gross, after, cancelled=True)}}


def _mahnung(e: dict) -> dict:
    from app.services import voucher as vs
    code = e["waehrung"]
    gross = _gross(e["positionen"], code)
    money = vo.balance(gross, gross, _entries(e["geld"]))
    today = clock.today()
    row = SimpleNamespace(direction=e["richtung"], corrects_id=None, stage=vo.BILLED,
                          due_on=today - timedelta(days=e["faellig_vor_tagen"]))
    sent = [SimpleNamespace(created_at=datetime.combine(today - timedelta(days=n), time(12),
                                                        tzinfo=timezone.utc))
            for n in sorted(e["gemahnt_vor_tagen"], reverse=True)]
    with mock.patch.object(vs, "balance_of", lambda db, r: money), \
         mock.patch.object(vs, "reminders", lambda db, r: sent):
        overdue = vs.overdue(None, row)
        found = vs.next_reminder(None, row)
    nxt = None
    if found is not None:
        level, day = found
        nxt = {"stufe": level, "wort": vo.remind_word(level), "ab_in_tagen": (day - today).days}
    return {"zustand": _state(gross, money, overdue=overdue), "naechste": nxt,
            "betrag_im_satz": _money(money.open, code)}


def _entgeltsminderung(e: dict) -> dict:
    raise NichtGebaut("Der alte Kern bucht eine Ausbuchung (Skonto) als EINEN Betrag; die Steuer "
                      "je Satz rechnet er nicht («die Steuer rechnet erst die Buchhaltung», "
                      "voucher_billing.settle) – M14, kommt mit E2.")


_ARTEN = {"rechnung": _rechnung, "lieferantenrechnung": _lieferantenrechnung, "saldo": _saldo,
          "gutschrift": _gutschrift, "mahnung": _mahnung, "entgeltsminderung": _entgeltsminderung}


def rechne(fall: dict) -> dict:
    """Ein Fall der Tabelle → das Ergebnis des alten Kerns, in der Form von ``fall["soll"]``."""
    return _ARTEN[fall["art"]](fall["eingabe"])
