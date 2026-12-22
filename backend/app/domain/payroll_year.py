"""►►► **Das Jahr im Lohn** – Lohnausweis und Jahreslisten als reine Ableitung aus den gültigen
Abrechnungen (Soll ``tests/payroll_cases/d3_soll.md`` §3, §4). ◄◄◄

Keine Datenbank, keine Dienste: hinein gehen die eingefrorenen Abrechnungen (``wage_slips.slip``)
und was der Dienst über die Person weiss; heraus kommen Ziffern bzw. Spalten. **Je Zeile entscheidet
der LA-Schlüssel des Katalogs** (``payroll.WAGE_KINDS``) bzw. die Unterziffer an der Zeile (Spesen,
Pauschalen) – eine zweite Zuordnung gibt es nicht.

* ``certificate`` – Formular 11 (Wegleitung 2026): Ziffern 1–15 exakt und auf ganze Franken,
  Ziffer 8 und 11 aus den gerundeten Werten (§3.5), Bemerkungen in der Reihenfolge von §3.4.
* ``ahv_list`` – AHV-Lohnbescheinigung mit FAK, Beiträge als Summe der Abrechnungen (die Rechnung
  der Kasse auf der Jahressumme nur als Hinweis), Abgleich mit dem Akonto (§4.1).
* ``suva_list`` – UVG-, BU- und NBU-Lohnsummen mit Kontrolle (§4.2).
* ``pk_list`` – Jahreslohn des neuen Jahres und Kontrolle der Beiträge (§4.3).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, Optional

from . import payroll as pr
from .payroll_federal import Federal

ZERO = Decimal(0)

#: Die Ziffern des Formulars 11, in seiner Reihenfolge – nur diese gibt es.
DIGITS = ("1", "2.1", "2.2", "2.3", "3", "4", "5", "6", "7", "8", "9", "10.1", "10.2", "11",
          "12", "13.1.1", "13.1.2", "13.2.1", "13.2.2", "13.2.3", "13.3", "14")
#: Die Ziffern, die Ziffer 8 bilden.
GROSS = ("1", "2.1", "2.2", "2.3", "3", "4", "5", "6", "7")
#: Was bei Ziffer 3, 4 und 7 als Art dabeisteht (Rz 27, 28, 31) – je Lohnart ein Wort.
ARTS = {"bonus": "Bonus", "back_pay_prior": "Lohnnachzahlung Vorjahr",
        "death_pay": "Lohnnachgenuss", "accident_allowance": "Unfalltaggeld UVG"}
#: Die Art bei 13.2.3 (Rz 58).
ARTS_13 = {"13.2.3": "Pauschalspesen"}


def franc(x: Decimal) -> int:
    """Kaufmännisch auf ganze Franken («Nur ganze Frankenbeträge»)."""
    return int(Decimal(x).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def money(x: Decimal) -> str:
    """«2'580» bei ganzen Franken, sonst «2'948.25» – für die Sätze der Bemerkungen."""
    from .number import grouped
    x = Decimal(x)
    return grouped(x.quantize(Decimal(1))) if x == x.to_integral_value() else grouped(
        x.quantize(Decimal("0.01")))


def digit_of(line: dict) -> str:
    """►► **Die Ziffer einer Zeile** – die Unterziffer an der Zeile (Spesen, Pauschale), sonst der
    LA-Schlüssel ihrer Lohnart; ``13.1`` ohne Unterziffer ist «übrige» (13.1.2). ◄◄"""
    la = line.get("la") or pr.WAGE_KINDS[line["kind"]].la
    return "13.1.2" if la == "13.1" else la


def _lines(slip: dict) -> Iterable[dict]:
    yield from slip["earnings"]
    yield from slip["deductions"]
    yield from slip["after_net"]


def exact_digits(slips: list[dict]) -> dict[str, Decimal]:
    """►► **Jede Ziffer exakt, auf den Rappen** – die Summe der Zeilen mit dieser Ziffer über alle
    Abrechnungen (Invariante §4.4 Nr. 2). ◄◄ Ohne Ziffer (Vorschuss «-») steht eine Zeile nirgends."""
    out = {d: ZERO for d in DIGITS}
    for s in slips:
        for ln in _lines(s):
            d = digit_of(ln)
            if d in out:
                out[d] += Decimal(ln["amount"])
    return out


@dataclass
class Certificate:
    """Der Lohnausweis eines Jahres – exakt, gerundet (``None`` = leer) und die Bemerkungen."""
    year: int
    start: date
    end: date
    exact: dict[str, Decimal]
    shown: dict[str, Optional[int]]
    arts: dict[str, str]
    remarks: list[str]

    def json(self) -> dict:
        return {"year": self.year, "from": self.start.isoformat(), "to": self.end.isoformat(),
                "exact": {k: str(v) for k, v in self.exact.items()}, "shown": self.shown,
                "arts": self.arts, "remarks": self.remarks, "f": self.exact.get("2.2", ZERO) > 0, "g": False}


@dataclass(frozen=True)
class Rules:
    """Das genehmigte Spesenreglement (Rz 60, 65) – Datum und Kanton der Genehmigung."""
    approved_on: date
    canton: Optional[str]


def _shown(exact: dict[str, Decimal], rules: Optional[Rules]) -> dict[str, Optional[int]]:
    """►► **Ganze Franken je Ziffer** (§3.5); Ziffer 8 = Summe der gerundeten 1–7, Ziffer 11 =
    8 − 9 − 10.1 − 10.2 aus den gerundeten. Mit Reglement bleibt 13.1 leer (Rz 65). ◄◄"""
    out: dict[str, Optional[int]] = {d: (franc(exact[d]) if exact[d] else None) for d in DIGITS}
    if rules is not None:
        out["13.1.1"] = out["13.1.2"] = None
    out["8"] = sum((out[d] or 0) for d in GROSS)
    out["11"] = out["8"] - sum((out[d] or 0) for d in ("9", "10.1", "10.2"))
    return out


def _amount(slips: list[dict], prefix: str) -> Decimal:
    return sum((Decimal(ln["amount"]) for s in slips for ln in s["earnings"]
                if ln["kind"].startswith(prefix)), ZERO)


def remarks(slips: list[dict], *, part_time: bool, rules: Optional[Rules],
            replaces: Optional[date], eo_days: int = 0) -> list[str]:
    """►► **Ziffer 15** – je eine Zeile, in der Reihenfolge von §3.4. ◄◄ Das Unfalltaggeld steht
    mit Betrag in Ziffer 7 (Rz 64) und braucht keine Bemerkung; die EO ging an die Firma, der Lohn
    lief weiter – ihr Betrag ist im Lohn nicht bekannt, also «Ziffer 1 mit Bemerkung» (Rz 64)."""
    out = []
    if replaces is not None:
        out.append(f"Dieser Lohnausweis ersetzt den Lohnausweis vom {replaces.day}.{replaces.month}."
                   f"{replaces.year}.")
    if part_time:
        out.append("Teilzeitbeschäftigung")
    if rules is not None:
        by = f"Kanton {rules.canton}" if rules.canton else "die Steuerverwaltung"
        d = rules.approved_on
        out.append(f"Spesenreglement durch {by} am {d.day}.{d.month}.{d.year} genehmigt.")
    if eo_days:
        out.append(f"Ziffer 1 enthält Erwerbsausfallentschädigungen (EO) für {eo_days} Tage, durch "
                   f"den Arbeitgeber ausbezahlt (Lohn weiterbezahlt).")
    allowances = _amount(slips, "allowance_")
    if allowances:
        out.append(f"In Ziffer 1 enthaltene Familienzulagen: CHF {money(allowances)}.")
    return out


def _arts(slips: list[dict], exact: dict[str, Decimal], rules: Optional[Rules]) -> dict[str, str]:
    out = {d: w for d, w in ARTS_13.items() if exact[d]}
    for d in ("3", "4", "7"):
        words = []
        for s in slips:
            for ln in s["earnings"]:
                w = ARTS.get(ln["kind"], pr.WAGE_KINDS[ln["kind"]].word)
                if digit_of(ln) == d and w not in words:
                    words.append(w)
        if exact[d] and words:
            out[d] = ", ".join(words)
    if rules is None and exact["13.1.2"]:
        words = []
        for s in slips:
            for ln in s["after_net"]:
                if digit_of(ln) == "13.1.2":
                    word = (ln.get("note") or "").split(",")[0].strip() or "Spesen"
                    if word not in words:
                        words.append(word)
        out["13.1.2"] = ", ".join(words)
    return out


def certificate(slips: list[dict], *, year: int, start: date, end: date, part_time: bool = False,
                rules: Optional[Rules] = None, replaces: Optional[date] = None,
                eo_days: int = 0) -> Certificate:
    """►►► **Der Lohnausweis** (Formular 11) aus den gültigen Abrechnungen des Jahres. ◄◄◄
    ``start``/``end`` = Lohnperiode (Feld E: Ein- und Austritt, sonst 1.1./31.12.); F und G leer
    (Entscheid 4); das Kreuz 13.1.1 setzt das System nie (Rz 52)."""
    exact = exact_digits(slips)
    return Certificate(year, start, end, exact, _shown(exact, rules), _arts(slips, exact, rules),
                       remarks(slips, part_time=part_time, rules=rules, replaces=replaces,
                               eo_days=eo_days))


# ─── Die Jahreslisten (§4) ──────────────────────────────────────────────────────────────────

#: Die Summen einer Abrechnung, die die Listen lesen (``slip["sums"]``) – Invariante §4.4 Nr. 1.
SUMS = ("ahv_due", "allowance", "ahv_base", "alv_base", "uvg_due", "uvg_base")


@dataclass
class PersonYear:
    """Eine Person im Jahr bei einer Gesellschaft – was die Listen über sie wissen."""
    number: int
    name: str
    born: Optional[date]
    ahv_nr: str
    canton: str
    slips: list[dict]
    sex: Optional[str] = None
    waived: bool = False
    #: Für die PK-Lohnmeldung: Pensum und Jahreslohn am 1.1. des neuen Jahres, Austritt.
    pensum: Optional[Decimal] = None
    yearly: Optional[Decimal] = None
    left_on: Optional[date] = None
    bvg: bool = False

    def total(self, key: str) -> Decimal:
        return sum((Decimal(s["sums"].get(key, "0")) for s in self.slips), ZERO)

    def span(self) -> tuple[date, date]:
        return (min(date.fromisoformat(s["from"]) for s in self.slips),
                max(date.fromisoformat(s["to"]) for s in self.slips))


def _ded(slips: Iterable[dict], kind: str) -> Decimal:
    return sum((Decimal(ln["amount"]) for s in slips for ln in s["deductions"]
                if ln["kind"] == kind), ZERO)


def _firm(slips: Iterable[dict], key: str) -> Decimal:
    return sum((Decimal(s["employer"].get(key, "0")) for s in slips), ZERO)


def _s(x: Decimal) -> str:
    return str(Decimal(x).quantize(Decimal("0.01")))


def _head(p: PersonYear) -> dict:
    a, b = p.span()
    return {"number": p.number, "name": p.name, "born": p.born.isoformat() if p.born else None,
            "ahv_nr": p.ahv_nr, "canton": p.canton, "from": a.isoformat(), "to": b.isoformat()}


def _allowance_rows(people: list[PersonYear]) -> list[dict]:
    """Der Block «Ausbezahlte Familienzulagen» – je Person, Kind und Art: Monate und Betrag."""
    rows: dict[tuple, dict] = {}
    for p in people:
        for s in p.slips:
            for ln in s["earnings"]:
                if not ln["kind"].startswith("allowance_"):
                    continue
                child = (ln.get("note") or "").split(",")[0].strip()
                key = (p.number, child, ln["kind"])
                row = rows.setdefault(key, {"number": p.number, "name": p.name, "child": child,
                                            "kind": ln["kind"],
                                            "word": pr.WAGE_KINDS[ln["kind"]].word,
                                            "months": 0, "amount": ZERO})
                row["months"] += 1
                row["amount"] += Decimal(ln["amount"])
    return [{**r, "amount": _s(r["amount"])} for r in rows.values()]


#: Der Satz zum Unterschied zwischen der Summe der Abrechnungen und der Rechnung der Kasse.
ROUNDING = ("Gemeldet werden die Lohnsummen; die Beiträge sind die Summe der Monatsabrechnungen. "
            "Die Kasse rechnet die definitiven Beiträge selbst auf der Jahressumme – ein Unterschied "
            "von wenigen Rappen ist Rundung (je Monat auf 5 Rappen).")


def _row(key: str, word: str, slips_: Decimal, kasse: Decimal) -> dict:
    return {"key": key, "word": word, "amount": _s(slips_), "kasse": _s(kasse),
            "difference": _s(kasse - slips_)}


def _contributions(people: list[PersonYear], totals: dict[str, Decimal], rates: pr.Rates,
                   fed: Federal) -> list[dict]:
    """►► **Die Beiträge = die Summe der Abrechnungen** (Person + Firma, Invariante §4.4) – daneben
    nur als Hinweis, was die Kasse auf der Jahressumme rechnet (je ``round5``), und der Unterschied
    (Rundung; Gegenrechnung 15.12.2026). ◄◄"""
    slips = [s for p in people for s in p.slips]
    ahv = pr.round5(totals["ahv_base"] * (fed.ahv_employee_pct + fed.ahv_employer_pct) / 100)
    return [
        _row("ahv", "AHV/IV/EO", _ded(slips, "ded_ahv") + _firm(slips, "ahv"), ahv),
        _row("admin", "Verwaltungskosten", _firm(slips, "admin"),
             pr.round5(ahv * rates.admin_cost_pct / 100)),
        _row("alv", "ALV", _ded(slips, "ded_alv") + _firm(slips, "alv"),
             pr.round5(totals["alv_base"] * (fed.alv_employee_pct + fed.alv_employer_pct) / 100)),
        _row("fak", "FAK", _firm(slips, "fak"), pr.round5(totals["ahv_base"] * rates.fak_pct / 100)),
    ]


def ahv_list(people: list[PersonYear], rates: pr.Rates, fed: Federal,
             akonto: dict[str, Optional[Decimal]]) -> dict:
    """►►► **AHV-Lohnbescheinigung mit FAK** (§4.1) – je Person mit AHV-Basis oder Freibetrag
    eine Zeile; die Summe; die Beiträge als Summe der Abrechnungen (die Rechnung der Kasse als
    Hinweis); die Familienzulagen; der Abgleich mit dem Akonto (``akonto``: Periode → Betrag,
    ``None`` = gemeldet ohne Betrag, zählt 0). ◄◄◄"""
    rows, totals = [], {k: ZERO for k in ("ahv_due", "allowance", "ahv_base", "alv_base")}
    listed = []
    for p in people:
        values = {k: p.total(k) for k in totals}
        if not values["ahv_base"] and not values["allowance"]:
            continue                    # Jugendliche vor dem AHV-Beginn: kein beitragspflichtiger Lohn
        listed.append(p)
        for k, v in values.items():
            totals[k] += v
        rows.append({**_head(p), **{k: _s(v) for k, v in values.items()},
                     "fak_base": _s(values["ahv_base"]), "waived": p.waived})
    contributions = _contributions(listed, totals, rates, fed)
    total = sum((Decimal(c["amount"]) for c in contributions), ZERO)
    kasse = sum((Decimal(c["kasse"]) for c in contributions), ZERO)
    paid = sum((a or ZERO for a in akonto.values()), ZERO)
    return {"rows": rows, "totals": {**{k: _s(v) for k, v in totals.items()},
                                     "fak_base": _s(totals["ahv_base"])},
            "contributions": contributions, "total": _s(total), "kasse": _s(kasse),
            "rounding": ROUNDING, "allowances": _allowance_rows(people),
            "akonto": [{"period": k, "amount": None if v is None else _s(v)}
                       for k, v in akonto.items()],
            "akonto_total": _s(paid), "balance": _s(total - paid),
            "akonto_missing": [k for k, v in akonto.items() if v is None]}


def expected_next(people: list[PersonYear], fed: Federal) -> Decimal:
    """►► **Die erwartete UVG-Lohnsumme des Folgejahres** (Lohndeklaration bis 31.1.) – ein
    Vorschlag: je Person mit Vertrag am 1.1. ihr Jahreslohn (Monatslohn × 13 bzw. × 12), höchstens
    der versicherte Verdienst; der Admin kann ihn bei der Freigabe ändern. ◄◄"""
    return sum((min(p.yearly, fed.uvg_ceiling_year) for p in people if p.yearly), ZERO)


def with_expected(data: dict, value: Decimal) -> dict:
    """Die Suva-Liste mit der erwarteten Lohnsumme, die der Admin eingetragen hat."""
    e = data["expected"]
    return {**data, "expected": {**e, "value": _s(value),
                                 "changed": _s(value) != e["proposal"]}}


def suva_list(people: list[PersonYear], rates: pr.Rates, fed: Federal) -> dict:
    """►►► **Suva-Lohnsummen** (§4.2) – UVG-pflichtig, über dem Höchstbetrag, BU, NBU (nur
    Abrechnungen mit NBU-Abzug), nach Frauen und Männern nur mit eigenem NBU-Satz Frauen; dazu die
    Kontrolle gegen die Summen der Abrechnungen. ◄◄◄"""
    split = rates.uvg_nbu_pct_female is not None
    groups: dict[str, dict[str, Decimal]] = {}
    rows = []
    for p in people:
        g = groups.setdefault(("female" if p.sex == "female" else "male") if split else "all",
                              {"due": ZERO, "base": ZERO, "nbu": ZERO})
        due, base = p.total("uvg_due"), p.total("uvg_base")
        nbu = sum((Decimal(s["sums"].get("uvg_base", "0")) for s in p.slips
                   if any(ln["kind"] == "ded_nbu" for ln in s["deductions"])), ZERO)
        g["due"] += due
        g["base"] += base
        g["nbu"] += nbu
        rows.append({**_head(p), "uvg_due": _s(due), "over": _s(due - base), "bu": _s(base),
                     "nbu": _s(nbu)})
    total = {k: sum((g[k] for g in groups.values()), ZERO) for k in ("due", "base", "nbu")}
    slips = [s for p in people for s in p.slips]
    nbu_final = sum((pr.round5(g["nbu"] * (rates.uvg_nbu_pct_female if k == "female"
                                            else rates.uvg_nbu_pct) / 100)
                     for k, g in groups.items()), ZERO)
    bu_final = pr.round5(total["base"] * rates.uvg_bu_pct / 100)
    return {"rows": rows, "uvg_due": _s(total["due"]), "over": _s(total["due"] - total["base"]),
            "bu": _s(total["base"]), "nbu": _s(total["nbu"]),
            "groups": {k: {"uvg_due": _s(g["due"]), "bu": _s(g["base"]), "nbu": _s(g["nbu"])}
                       for k, g in groups.items()} if split else {},
            "control": [_row("bu", "BU-Prämie", _firm(slips, "bu"), bu_final),
                        _row("nbu", "NBU-Prämie", _ded(slips, "ded_nbu"), nbu_final)],
            "rounding": ROUNDING,
            "expected": {"proposal": _s(expected_next(people, fed)),
                         "value": _s(expected_next(people, fed)), "changed": False}}


def pk_list(people: list[PersonYear], year: int) -> dict:
    """►►► **PK-Lohnmeldung** (§4.3) für das Jahr ``year`` – je Person mit BVG-Angabe der
    massgebende Jahreslohn am 1.1. (Monatslohn × 13 bzw. × 12), ausgetretene mit Datum; zur
    Kontrolle der Beitragsrechnung die Abzüge und die Firma des Vorjahres. Den koordinierten Lohn
    rechnet die PK. ◄◄◄"""
    rows = []
    for p in people:
        if not p.bvg:
            continue
        rows.append({"number": p.number, "name": p.name,
                     "born": p.born.isoformat() if p.born else None, "ahv_nr": p.ahv_nr,
                     "pensum": None if p.pensum is None else f"{p.pensum:.1f}",
                     "yearly": None if p.yearly is None else _s(p.yearly),
                     "left_on": p.left_on.isoformat() if p.left_on else None,
                     "employee": _s(_ded(p.slips, "ded_bvg")), "employer": _s(_firm(p.slips, "bvg"))})
    return {"year": year, "rows": rows,
            "employee": _s(sum((Decimal(r["employee"]) for r in rows), ZERO)),
            "employer": _s(sum((Decimal(r["employer"]) for r in rows), ZERO))}
