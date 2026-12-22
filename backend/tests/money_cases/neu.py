"""**Die Anbindung des MWST-Soll an den Neubau** (``domain/money``, Bauplan E2).

EINE Funktion ``rechne(fall) -> dict`` – wie ``alt.py``, aber Rechnung und Entgeltsminderung
rechnet jetzt der neue Kern: Steuercode mit Satz am Leistungsdatum (heute), Rundung je Satz auf
der Summe (``money.tax_on``), wählbare Codes nach Anschrift (``money.choices``), das Wort des
Papiers (``money.paper_word``); seit E3 auch Saldo und Ausgleich (``money.balance``) und Skonto je
Satz als verteilte Ausbuchung (``money.allocate``); seit E5a Gutschrift (Rest je Satz ``money.credit_left``,
je Position ``money.line_credit``, je Satz ``money.credit_rows``), Storno mit Gebühr und Rückzahlung und die
Mahnstufen (``money.next_reminder``); seit E6-1 die Lieferantenrechnung wie gedruckt (``money.bill_rows``,
Art ``lieferant``). Die älteren Fälle ``lieferantenrechnung_*`` fährt weiter die Bibliothek (``alt.py``).
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

from app.core import clock
from app.domain import currency as cur
from app.domain import money, vat_place
from app.domain.errors import Invalid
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
        kind = vat_place.SERVICE if o["dienstleistung"] else vat_place.GOODS
        found = money.choices(kind, None, vat_place.Place(delivery_country=o["lieferland"],
                                                          seat_country=o["sitzland"], business=o["firma"],
                                                          uid="DE123456789" if o["firma"] else None),
                              [(kind, None)])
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


def _split(positionen: list[dict], code: str) -> list[dict[str, str]]:
    return money.split(_nets(positionen, None, code), code, clock.today())


def _gross(rows: list[dict[str, str]], code: str) -> Decimal:
    return Decimal(money.totals(rows, code)["gross"])


def _after_refund(entries: list[money.Entry], code: str) -> dict:
    """Was zu viel bezahlt ist, geht zurück (Z1, ``money.refund_problem``) – Saldo danach."""
    now = money.balance(entries)
    if now.overpaid and money.refund_problem(now, -now.open, code) is None:
        now = money.balance(entries + [money.Entry(money.REFUND, -now.open)])
    return {"offen": cur.money(now.open, code), "zustand": now.state}


def _gutschrift(e: dict) -> dict:
    """Storno nach der Rechnung (G2, G3): frühere Gutschriften (netto je Satz, durch dasselbe Tor
    ``credit_rows``), dann die ganze Rechnung über den Rest je Satz (``credit_whole``); die früheren
    gehören zum Beleg. Was zu viel bezahlt ist, geht als Rückzahlung zurück."""
    code = e["waehrung"]
    invoice = _split(e["positionen"], code)
    gross = _gross(invoice, code)
    taken: list[list[dict[str, str]]] = []
    for g in e["fruehere_gutschriften"]:
        amounts: dict[str, Decimal] = {}
        for satz, net in _nets(g, None, code):
            amounts[satz] = amounts.get(satz, Decimal(0)) + net
        try:
            taken.append(money.credit_rows(money.credit_left(invoice, taken, code), amounts,
                                           gross=False, currency=code))
        except Invalid as no:
            return {"rechnung": cur.money(gross, code), "abgewiesen": str(no)}
    split = money.credit_whole(money.credit_left(invoice, taken, code))
    credited = _gross(split, code)
    entries = ([money.Entry(money.INVOICE, gross)]
               + [money.Entry(money.CREDIT, _gross(t, code)) for t in taken + [split]]
               + [money.Entry(k, Decimal(v)) for k, v in e["geld"]])
    now = money.balance(entries)
    return {"rechnung": cur.money(gross, code), "aufteilung": _rows(split),
            "gutgeschrieben": cur.money(credited, code), "offen": cur.money(now.open, code),
            "zustand": now.state, "nach_erstattung": _after_refund(entries, code)}


def _lines_left(positionen: list[dict], rows: list[dict[str, str]], code: str) -> list[money.LineLeft]:
    rates = {r["code"]: Decimal(r["rate"]) for r in rows}
    return [money.LineLeft(id=n, pos=n, text=p.get("text", f"Position {n}"), unit=p.get("einheit", "Stk"),
                           price=Decimal(p["preis"]), code=p["satz"], rate=rates[p["satz"]],
                           quantity=Decimal(p["menge"]), net=net)
            for n, (p, (_, net)) in enumerate(zip(positionen, _nets(positionen, None, code)), start=1)]


def _gutschrift_position(e: dict) -> dict:
    """Gutschriften je Position (G2, G3) nacheinander: Menge oder Betrag netto, höchstens der Rest der
    Position; je Satz durch ``credit_rows`` (erreicht das Netto den Rest, ist die Steuer genau der Rest)."""
    code = e["waehrung"]
    invoice = _split(e["positionen"], code)
    gross = _gross(invoice, code)
    lines = {left.pos: left for left in _lines_left(e["positionen"], invoice, code)}
    taken: list[list[dict[str, str]]] = []
    out: list[dict[str, Any]] = []
    for g in e["gutschriften"]:
        try:
            amounts: dict[str, Decimal] = {}
            used = []
            for c in g:
                left = lines[c["position"]]
                qty = Decimal(str(c["menge"])) if "menge" in c else None
                net = money.line_credit(left, qty, Decimal(c["netto"]) if "netto" in c else None, code)
                amounts[left.code] = amounts.get(left.code, Decimal(0)) + net
                used.append((left, qty, net))
            rows = money.credit_rows(money.credit_left(invoice, taken, code), amounts,
                                     gross=False, currency=code, field="lines")
        except Invalid as no:
            out.append({"abgewiesen": str(no)})
            continue
        for left, qty, net in used:
            lines[left.pos] = money.LineLeft(**{**left.__dict__, "net": left.net - net,
                                                "quantity": left.quantity - (qty or 0)})
        taken.append(rows)
        out.append({"aufteilung": _rows(rows), "gutgeschrieben": cur.money(_gross(rows, code), code)})
    now = money.balance([money.Entry(money.INVOICE, gross)]
                        + [money.Entry(money.CREDIT, _gross(t, code)) for t in taken])
    return {"rechnung": cur.money(gross, code), "gutschriften": out,
            "offen": cur.money(now.open, code), "zustand": now.state}


def _storno(e: dict) -> dict:
    """Storno nach einer bezahlten Anzahlung (S1–S3): die Anzahlungsrechnung ganz gutgeschrieben, die
    Stornogebühr eine eigene Rechnung; zu viel Bezahltes geht als Rückzahlung zurück."""
    code = e["waehrung"]
    pct = Decimal(e["anzahlung_prozent"]) / Decimal(100)
    deposit = money.split([(s, cur.round_to(n * pct, code)) for s, n in _nets(e["positionen"], None, code)],
                          code, clock.today())
    credit = money.credit_whole(money.credit_left(deposit, [], code))
    fee = _split(e["gebuehr"], code)
    entries = [money.Entry(money.DEPOSIT, _gross(deposit, code))]
    entries += [money.Entry(k, Decimal(v)) for k, v in e["geld"]]
    entries += [money.Entry(money.CREDIT, _gross(credit, code)), money.Entry(money.FEE, _gross(fee, code))]
    now = money.balance(entries)
    return {"anzahlung": cur.money(_gross(deposit, code), code), "gutschrift": _rows(credit),
            "gebuehr": _rows(fee), "gebuehr_brutto": cur.money(_gross(fee, code), code),
            "offen": cur.money(now.open, code), "zustand": now.state,
            "nach_rueckzahlung": _after_refund(entries, code)}


def _mahnung(e: dict) -> dict:
    """Die Mahnstufen (M1, M2, M6): je Mahnung die Frist ``pay_until`` (ihr Tag + 10), die nächste Stufe
    ab dem Tag danach – nur an einer fälligen Rechnung, die wir stellen (``richtung`` «in»)."""
    code = e["waehrung"]
    gross = _gross(_split(e["positionen"], code), code)
    now = money.balance([money.Entry(money.INVOICE, gross)]
                        + [money.Entry(k, Decimal(v)) for k, v in e["geld"]])
    today = clock.today()
    due = today - timedelta(days=e["faellig_vor_tagen"])
    late = money.overdue(now, due, today)
    sent = [money.pay_until(today - timedelta(days=n)) for n in sorted(e["gemahnt_vor_tagen"], reverse=True)]
    found = money.next_reminder(due, sent) if late and e["richtung"] == "in" else None
    nxt = None if found is None else {"stufe": found.level, "wort": found.word,
                                      "ab_in_tagen": (found.since - today).days}
    return {"zustand": "overdue" if late else now.state, "naechste": nxt,
            "betrag_im_satz": cur.money(now.open, code)}


def _ort(e: dict) -> dict:
    """►► **Die Entscheidungstabelle des Orts der Leistung** (G, ``vat_place.decide``): je Position der
    Vorschlag und die wählbaren Codes, der Halt (Feld, ob eine Registrierung DE/AT nötig wäre) und die
    Vermerke auf dem Papier. ◄◄"""
    place = vat_place.Place(delivery_country=e["lieferland"], delivery_zip=e.get("lieferplz"),
                            seat_country=e.get("sitzland", e["lieferland"]), seat_zip=e.get("sitzplz"),
                            business=e["firma"], uid=e.get("uid"), incoterm=e.get("incoterm"),
                            assembly=e.get("montage"))
    rows = [(p["art"], p.get("ort")) for p in e["positionen"]]
    found = [vat_place.decide(k, w, place, rows) for k, w in rows]
    halt = vat_place.order_halt(place, rows)
    return {"codes": [list(d.codes) for d in found],
            "halt": halt.field if halt is not None else None,
            "registrierung": bool(halt is not None and halt.register),
            "vermerke": vat_place.notes((d.codes[0] for d in found), place)}


def _zoll(e: dict) -> dict:
    """►► **Zoll, Proforma, Ausfuhrnachweis** (E5b-2, A2–A5) – rein über ``vat_place.decide`` (der Code),
    ``money.customs_halt`` und ``vat_place.incoterm_problem`` (der Halt mit Feld und Satz), ``money.paper_word``,
    ``money.proforma_rows`` (die Geldzeilen – die Proforma mit ``export`` 0.00/0.00) und ``money.customs_total``
    («Wert für Zollzwecke»). Die Aufgabe am Auftrag prüft ``test_ort_der_leistung.py``; hier, ob eine Geldzeile
    ``export`` entsteht (``ausfuhrnachweis``). ◄◄"""
    from types import SimpleNamespace
    code = "CHF"
    place = vat_place.Place(delivery_country=e["lieferland"], seat_country=e["lieferland"], business=True,
                            incoterm=e.get("incoterm"), incoterm_place=e.get("incoterm_ort"))
    lines = []
    for i, p in enumerate(e["positionen"], start=1):
        tax = vat_place.decide("goods", None, place, [("goods", None)]).codes[0]
        lines.append(SimpleNamespace(pos=i, text=p.get("text", "Ware"), kind="goods", tax_code=tax,
                                     quantity=Decimal(p["menge"]), price=Decimal(p["preis"]),
                                     hs_code=p.get("zolltarif"), origin=p.get("ursprung"),
                                     customs_value=Decimal(p["zollwert"]) if p.get("zollwert") else None))
    codes = [ln.tax_code for ln in lines]
    halt = money.customs_halt(lines) or vat_place.incoterm_problem(place, codes)
    if halt:
        return {"codes": codes, "halt": halt[0], "satz": halt[1]}
    split = money.split([(ln.tax_code, money.line_net(ln.quantity, ln.price, code)) for ln in lines], code,
                        clock.today())
    gross = Decimal(money.totals(split, code)["gross"])
    rows = money.proforma_rows(split, codes, code)
    word = money.paper_word(gross, codes)
    return {"codes": codes, "halt": None, "papier": word,
            "geldzeilen": [[r["code"], r["net"], r["tax"]] for r in rows],
            "wert_zoll": f"{money.customs_total(lines, code):.2f}" if word == "Proforma-Rechnung" else None,
            "zahlteil": gross > 0, "ausfuhrnachweis": any(r["code"] == vat_place.EXPORT for r in rows)}


# ---------------------------------------------------------------------------
# Währung und Kurs (E5b-1) – rein über ``domain/money`` (to_chf, spread_chf, bank_rate) und die Sätze aus
# ``services/fx`` (Kurszeile, Halt), ohne Datenbank; die Wege am Auftrag prüft ``tests/test_kurs.py``.
# ---------------------------------------------------------------------------

def _fx(kurs: str, quelle: str = "ESTV-Monatsmittel", tag: str = "2027-03-01") -> Any:
    from datetime import date

    from app.services import fx
    return fx.Fx(Decimal(kurs), quelle, date.fromisoformat(tag))


def _kurs_zeilen(rows: list[dict[str, str]], chf: list[tuple[Decimal, Decimal]], code: str) -> list[dict]:
    return [{"satz": r["code"], "netto": r["net"], "steuer": r["tax"], "netto_chf": cur.money(n, "CHF"),
             "steuer_chf": cur.money(t, "CHF"), "pflichtsatz": r.get("note")} for r, (n, t) in zip(rows, chf)]


def _kurs_rechnung(e: dict) -> dict:
    from app.services import fx
    code = e["waehrung"]
    satz = None
    if "ort" in e:
        o = e["ort"]
        place = vat_place.Place(delivery_country=o["lieferland"], seat_country=o["sitzland"], business=o["firma"],
                                uid="DE123456789" if o["firma"] else None)
        [satz] = money.choices(vat_place.GOODS, None, place, [(vat_place.GOODS, None)])
    rows = money.split(_nets(e["positionen"], satz, code), code, clock.today())
    rate = _fx(e["kurs"])
    chf = rate.lines(rows)
    return {"zeilen": _kurs_zeilen(rows, chf, code), "papier": fx.paper_notes(code, rate, rows, chf)}


def _kurs_betrag(e: dict) -> dict:
    return {"chf": cur.money(money.to_chf(Decimal(e["betrag"]), Decimal(e["kurs"])), "CHF")}


def _kurs_gutschrift(e: dict) -> dict:
    """Die Gutschrift nimmt den Kurs ihrer Rechnung (W4) – der Monatskurs der Gutschrift zählt nicht."""
    code = e["waehrung"]
    rows = money.split(_nets(e["positionen"], None, code), code, clock.today())
    return {"zeilen": _kurs_zeilen(rows, _fx(e["kurs_rechnung"]).lines(rows), code)}


def _kurs_zahlung(e: dict) -> dict:
    code = e["waehrung"]
    rows = money.split(_nets(e["positionen"], None, code), code, clock.today())
    gross = _gross(rows, code)
    paid, chf = Decimal(e["zahlung"]), Decimal(e["zahlung_chf"])
    parts = money.allocate(paid, {r["code"]: Decimal(r["net"]) + Decimal(r["tax"]) for r in rows}, code,
                           clock.today())
    rate = money.bank_rate(chf, paid)
    spread = money.spread_chf(parts, chf, rate)
    now = money.balance([money.Entry(money.INVOICE, gross), money.Entry(money.PAYMENT, paid)])
    return {"rechnung": cur.money(gross, code), "offen": cur.money(now.open, code), "zustand": now.state,
            "kurs": f"{rate:.6f}",
            "quelle": money.BANK, "chf_summe": cur.money(sum((n + t for n, t in spread), Decimal(0)), "CHF")}


def _kurs_fehlt(e: dict) -> dict:
    from datetime import date

    from app.services import fx
    day = date.fromisoformat(e["datum"])
    return {"halt": fx.missing_words(e["waehrung"], day), "aufgabe": f"money-rate:{e['waehrung']}:{day:%Y-%m}"}


def _kurs_anzahlung_schluss(e: dict) -> dict:
    """Anzahlung zum Kurs ihres Monats, die Schlussrechnung (der Rest je Satz) zu ihrem – jede für sich."""
    code = e["waehrung"]
    whole = money.split(_nets(e["positionen"], None, code), code, clock.today())
    gross = _gross(whole, code)
    dep = money.allocate_part(cur.round_to(gross * Decimal(e["anzahlung_prozent"]) / 100, code), whole, {}, code)
    left = {r["code"]: r for r in dep}
    final = [dict(r, net=cur.money(Decimal(r["net"]) - Decimal(left[r["code"]]["net"]), code),
                  tax=cur.money(Decimal(r["tax"]) - Decimal(left[r["code"]]["tax"]), code)) for r in whole]
    dep_chf, fin_chf = _fx(e["kurs_anzahlung"]).lines(dep), _fx(e["kurs_schluss"]).lines(final)
    return {"anzahlung": _kurs_zeilen(dep, dep_chf, code), "schluss": _kurs_zeilen(final, fin_chf, code),
            "steuer_chf_summe": cur.money(sum((t for _, t in dep_chf + fin_chf), Decimal(0)), "CHF")}


def _kurs_vorauszahlung(e: dict) -> dict:
    """Vor der Rechnung: mit Steuer der Kurs der ESTV, ohne der Betrag der Bank (``money.official_rate``); jede
    Rückzahlung zum Kurs der Quittung, die letzte nimmt den Rest auch in Franken (``money.rest_chf``)."""
    from app.services import fx
    code, day = e["waehrung"], clock.today()
    whole = {r["code"]: Decimal(r["net"]) + Decimal(r["tax"])
             for r in money.split(_nets(e["positionen"], None, code), code, day)}
    rows = money.allocate(Decimal(e["zahlung"]), whole, code, day)
    rate = _fx(e["kurs"]) if money.official_rate(rows, prepaid=True) else fx.given(
        Decimal(e["zahlung"]), Decimal(e["zahlung_chf"]), money.BANK, day)
    chf = rate.lines(rows)
    left = {r["code"]: (Decimal(r["net"]), Decimal(r["tax"]), *pair) for r, pair in zip(rows, chf)}
    back = []
    for amount in e["zurueck"]:
        part = money.allocate(Decimal(amount), {c: v[0] + v[1] for c, v in left.items()}, code, day)
        francs = money.rest_chf(part, rate.lines(part), left)
        for r, pair in zip(part, francs):
            left[r["code"]] = tuple(a - b for a, b in zip(left[r["code"]], (Decimal(r["net"]), Decimal(r["tax"]), *pair)))
        back.append(francs)
    shown = lambda pairs: [[cur.money(n, "CHF"), cur.money(t, "CHF")] for n, t in pairs]      # noqa: E731
    return {"kurs": f"{rate.rate:.6f}", "quelle": rate.source, "quittung": shown(chf),
            "zurueck": [shown(p) for p in back]}


def _kurs_karte(e: dict) -> dict:
    """Online mit Karte: zum Monatskurs (ESTV) des Zahltags; ohne ihn bietet die Seite die Karte nicht an."""
    from datetime import date

    from app.services import fx
    amount = Decimal(e["zahlung"])
    if e.get("kurs") is None:
        return {"karte": fx.missing_words(e["waehrung"], date.fromisoformat(e["datum"]))}
    rate = Decimal(e["kurs"])
    return {"kurs": money.rate_shown(rate), "quelle": money.ESTV,
            "chf": cur.money(money.to_chf(amount, rate), "CHF")}


_KURS = {"rechnung": _kurs_rechnung, "betrag": _kurs_betrag, "gutschrift": _kurs_gutschrift,
         "zahlung": _kurs_zahlung, "fehlt": _kurs_fehlt, "anzahlung_schluss": _kurs_anzahlung_schluss,
         "vorauszahlung": _kurs_vorauszahlung,
         "karte": _kurs_karte}


def _kurs(e: dict) -> dict:
    return _KURS[e["vorgang"]](e)


# ---------------------------------------------------------------------------
# Die Lieferantenrechnung (E6-1) – rein über ``domain/money`` (bill_rows wie gedruckt, purchase_choices nach
# dem Sitz, to_chf · bank_rate, allocate für Skonto); Ort, Journal und Dublette prüft ``tests/test_ausgaben.py``.
# ---------------------------------------------------------------------------

def _lieferant(e: dict) -> dict:
    from datetime import date
    code = e.get("waehrung", "CHF")
    day = date(2027, 3, 10)
    lines = [{"kind": p.get("art", "cost"), "text": "x", "unit": money.DEFAULT_UNIT, "quantity": Decimal(p["menge"]),
              "price": Decimal(p["preis"]), "tax_code": p["satz"]} for p in e["positionen"]]
    taxes = [{"code": c, "tax": Decimal(t)} for c, t in e.get("steuer", {}).items()]
    try:
        for i, ln in enumerate(lines):
            money.assert_bill_line(ln, at_order=e.get("am_auftrag", True), supplier_country=e.get("land", "CH"),
                                   at=f"lines.{i}.")
        rows, hints = money.bill_rows(lines, taxes, code, day)
        gross = sum((Decimal(r["gross"]) for r in rows), Decimal(0))
        money.assert_reason(money.SUPPLIER_INVOICE, e.get("grund"), minus=gross < 0)
    except Invalid as err:
        return {"halt": err.field}
    out: dict[str, Any] = {"halt": None, "zeilen": [[r["code"], r["net"], r["tax"]] for r in rows],
                           "hinweise": hints, "offen": cur.money(gross, code)}
    if "waehlbar" in e:
        out["waehlbar"] = {k: list(money.purchase_choices(e["land"], k)) for k in e["waehlbar"]}
    if "kurs" in e:
        out["chf"] = [[cur.money(n, "CHF"), cur.money(t, "CHF")]
                      for n, t in money.chf_rows(rows, Decimal(e["kurs"]))]
    taken = [(r, n) for r, (n, _) in zip(rows, money.chf_rows(rows, Decimal(e["kurs"]) if "kurs" in e else None))
             if r["code"] == money.ACQUISITION]
    if taken:
        out["bezugsteuer"] = cur.money(money.acquisition_tax(taken[0][1], Decimal(taken[0][0]["rate"])), "CHF")
    if "zahlung_chf" in e:
        rate = money.bank_rate(Decimal(e["zahlung_chf"]), Decimal(e["zahlung"]))
        paid = money.allocate(Decimal(e["zahlung"]), {r["code"]: Decimal(r["gross"]) for r in rows}, code, day,
                              {r["code"]: Decimal(r["rate"]) for r in rows})
        out["zahlung"] = {"kurs": f"{rate:.6f}", "chf": cur.money(sum(
            (n + t for n, t in money.spread_chf(paid, Decimal(e["zahlung_chf"]), rate)), Decimal(0)), "CHF")}
    if "bezahlt" in e:
        cut = gross - Decimal(e["bezahlt"])
        out["ausbuchung"] = [[r["code"], r["net"], r["tax"]] for r in money.allocate(
            cut, {r["code"]: Decimal(r["gross"]) for r in rows}, code, day,
            {r["code"]: Decimal(r["rate"]) for r in rows})]
    return out


def _einfuhr(e: dict) -> dict:
    """E6-2, L12: die Einfuhr (eine Zeile ``import``) und die Rechnung des Spediteurs am selben Beleg."""
    from datetime import date
    day = date(2027, 3, 10)
    try:
        imp = money.import_rows(Decimal(e["einfuhrsteuer"]) if e.get("einfuhrsteuer") else None, day)
    except Invalid as err:
        return {"halt": err.field}
    spediteur = _lieferant({**e, "land": "CH"})
    if spediteur["halt"]:
        return spediteur
    events = [money.Entry(money.SUPPLIER_INVOICE, Decimal(spediteur["offen"]))]
    if e.get("gegengebucht"):                               # die falsche Einfuhr und ihre Gegenbuchung
        falsch = Decimal(money.import_rows(Decimal(e["gegengebucht"]), day)[0]["gross"])
        assert money.IMPORT in money.REVERSIBLE
        events += [money.Entry(money.IMPORT, falsch), money.Entry(money.OFFSET, -falsch, money.IMPORT)]
    offen = money.balance([*events, money.Entry(money.IMPORT, Decimal(imp[0]["gross"]))]).open
    vorsteuer = sum((Decimal(t) for _, _, t in spediteur["zeilen"]), Decimal(0)) + Decimal(imp[0]["tax"])
    return {"halt": None, "einfuhr": [[r["code"], r["net"], r["tax"]] for r in imp],
            "offen": cur.money(offen, "CHF"), "vorsteuer": cur.money(vorsteuer, "CHF")}


def _einstand(e: dict) -> dict:
    """E6-2, L14: der Einstand je Ware in Franken – Netto × Kurs plus Anteil Bezugskosten nach Wert."""
    goods = [money.to_chf(money.line_net(Decimal(w.get("menge", "1")), Decimal(w["preis"]), w.get("waehrung", "CHF")),
                          Decimal(w["kurs"]) if "kurs" in w else None) for w in e["waren"]]
    costs = sum((money.to_chf(Decimal(c), None) for c in e.get("bezugskosten", [])), Decimal(0))
    values = money.landed(goods, costs)
    return {"einstand": [cur.money(v, "CHF") for v in values], "summe": cur.money(sum(values, Decimal(0)), "CHF"),
            "hinweis": money.LANDED_WITHOUT_GOODS if costs and not goods else None}


def rechne(fall: dict) -> dict:
    """Ein Fall der Tabelle → das Ergebnis, in der Form von ``fall["soll"]``."""
    neu = {"rechnung": _rechnung, "entgeltsminderung": _entgeltsminderung, "saldo": _saldo,
           "gutschrift": _gutschrift, "gutschrift_position": _gutschrift_position, "storno": _storno,
           "mahnung": _mahnung, "ort_der_leistung": _ort, "kurs": _kurs, "zoll": _zoll,
           "lieferant": _lieferant, "einfuhr": _einfuhr, "einstand": _einstand}
    if fall["art"] in neu:
        return neu[fall["art"]](fall["eingabe"])
    return alt.rechne(fall)
