"""►►► **Lohn 3 «Jahresende» – Lohnausweis und Jahreslisten ohne Datenbank**
(``tests/payroll_cases/d3_soll.md`` §3, §4, Fälle H6–H9). ◄◄◄

Jedes Jahr wird Monat für Monat mit dem Rechenkern gerechnet (``payroll.calc``, das Jahr aus den
Monaten davor wie im Lohnlauf); geprüft wird je Ziffer bzw. Spalte genau, dazu die Gegenproben
(die Bug-Form jeder Regel: Rundung der Summe statt Summe der Rundungen, Bonus in Ziffer 1,
Jugendliche in der AHV-Liste, Nachzahlung Vorjahr in Ziffer 3).

**H7** braucht die Schlussabrechnung (Paket A «Austritt», nicht hier gebaut): ihr September steht
mit den Beträgen des Solls als Abrechnung da – der Lohnausweis liest nur, was eingefroren ist.
"""

import copy
from datetime import date
from decimal import Decimal

from app.core import clock
from app.domain import payroll as pr
from app.domain import payroll_time as pt
from app.domain import payroll_year as py

from tests.test_lohn_d2a_rechnung import FED, RATES, month
from tests.test_lohn_d2b_rechnung import _accident, time_in

D = Decimal
BVG = (D("312.40"), D("368.15"))
YEAR = 2027


def chain(make, months=range(1, 13)) -> list[dict]:
    """Ein Jahr Monat für Monat – je Monat ``make(m)`` → Argumente für ``month``; das Jahr bis zum
    Vormonat aus den Abrechnungen davor (wie ``payroll.year_of``)."""
    y, out = pr.Year(), []
    for i in months:
        m = date(YEAR, i, 1)
        s = pr.calc(month(m, year=copy.deepcopy(y), **make(m)))
        y.add(s["sums"])
        out.append(s)
    return out


def base(m):
    return {"bvg": BVG}


def cert(slips, **kw):
    a = min(date.fromisoformat(s["from"]) for s in slips)
    b = max(date.fromisoformat(s["to"]) for s in slips)
    return py.certificate(slips, year=YEAR, start=a, end=b, **kw)


def shown(c, *digits):
    return tuple(c.shown[d] for d in digits)


# ═══ H6 · ganzes Jahr ═══════════════════════════════════════════════════════════════════

def test_h6_whole_year():
    slips = chain(base)
    dec = slips[-1]
    assert (D(dec["gross"]), D(dec["payout"]), D(dec["employer"]["total"])) == (
        D("13400.00"), D("12062.50"), D("1586.30"))
    c = cert(slips)
    assert (c.start, c.end) == (date(2027, 1, 1), date(2027, 12, 31))
    assert c.exact["1"] == D("87100.00") and c.exact["9"] == D("6663.15")
    assert c.exact["10.1"] == D("3748.80")
    assert shown(c, "1", "8", "9", "10.1", "11") == (87100, 87100, 6663, 3749, 76688)
    assert sum(D(s["payout"]) for s in slips) == D("76688.05")
    assert c.remarks == [] and c.json()["f"] is False and c.json()["g"] is False
    assert all(c.shown[d] is None for d in ("2.2", "3", "4", "12", "13.1.1", "13.2.1"))


def test_the_company_car_stands_in_2_2_and_ticks_f():
    """Ziffer 2.2 und Feld F (Wegleitung Rz 9 und 21) – die Gegenzeile zählt in keiner Ziffer."""
    slips = chain(lambda m: {**base(m), "car": D("43000.00")})
    c = cert(slips)
    assert c.exact["2.2"] == D("4644.00") and c.json()["f"] is True
    assert c.exact["1"] == cert(chain(base)).exact["1"]


def test_eight_and_eleven_come_from_the_rounded_digits():
    """Gegenprobe §3.5: 11 aus den gerundeten Ziffern, nicht die gerundete Summe (76'688.05 → 76'688
    zufällig gleich) – mit 9 = …x.50 und 10.1 = …x.50 sieht man den Unterschied."""
    s = {"earnings": [{"kind": "wage", "amount": "1000.00"}],
         "deductions": [{"kind": "ded_ahv", "amount": "10.50"},
                        {"kind": "ded_bvg", "amount": "20.50"}], "after_net": [],
         "from": "2027-01-01", "to": "2027-01-31"}
    c = cert([s])
    assert shown(c, "8", "9", "10.1", "11") == (1000, 11, 21, 968)      # nicht round(969.00) = 969


# ═══ H7 · Ein- und Austritt im selben Jahr ════════════════════════════════════════════════

def _september_h7() -> dict:
    """Die Schlussabrechnung September (Soll H7) – gerechnet von Paket A, hier ihre Beträge."""
    return {"month": "2027-09-01", "from": "2027-09-01", "to": "2027-09-10",
            "earnings": [{"kind": "wage", "amount": "2233.35"},
                         {"kind": "holiday_pay", "amount": "502.50"},
                         {"kind": "thirteenth", "amount": "3283.95"}],
            "deductions": [{"kind": "ded_ahv", "amount": "319.05"},
                           {"kind": "ded_alv", "amount": "66.20"},
                           {"kind": "ded_nbu", "amount": "75.25"},
                           {"kind": "ded_bvg", "amount": "104.13"}],
            "after_net": [], "gross": "6019.80", "payout": "5455.17",
            "sums": {"ahv_due": "6019.80", "ahv_base": "6019.80", "alv_base": "6019.80",
                     "uvg_due": "6019.80", "uvg_base": "6019.80", "allowance": "0.00", "days": 10},
            "employer": {"ahv": "319.05", "admin": "11.50", "alv": "66.20", "fak": "96.30",
                         "bu": "54.20", "bvg": "122.72", "total": "669.97"}}


def test_h7_entry_and_exit_in_the_same_year():
    def make(m):
        if m.month == 3:
            return {"bvg": BVG, "start": date(2027, 3, 15)}
        return {"bvg": BVG}
    slips = chain(make, range(3, 9))
    march = slips[0]
    assert D(march["gross"]) == D("3674.20") and D(march["payout"]) == D("3226.49")
    slips.append(_september_h7())
    c = cert(slips)
    assert (c.start, c.end) == (date(2027, 3, 15), date(2027, 9, 10))
    assert c.exact["1"] == D("43194.00") and c.exact["9"] == D("3304.35")
    assert c.exact["10.1"] == D("1832.74")
    assert shown(c, "1", "8", "9", "10.1", "11") == (43194, 43194, 3304, 1833, 38057)
    assert c.remarks == []


# ═══ H8 · Pauschale, Kinderzulage, Unfalltaggeld ═══════════════════════════════════════════

APPROVED = RATES.model_copy(update={"expense_rules_approved_on": date(2026, 11, 20),
                                    "expense_rules_document_id": 1})
RULES = py.Rules(date(2026, 11, 20), "TG")


def _h8(m):
    sec = pr.Section(m, clock.month_end(m), D("6700.00"), 2550, True, flat=D(200), flat_kind="small")
    kw = {"bvg": BVG, "rates": APPROVED, "sections": [sec],
          "allowances": [pr.AllowanceIn("child", "Lea", m, clock.month_end(m))]}
    if m.month in (2, 3):                            # Unfall wie 2b G6: 28.1.–14.2.2027
        prev = clock.prev_month(m)
        a = _accident(date(2027, 1, 28), date(2027, 2, 14), date(2027, 1, 28))
        part = pt.AbsenceIn(a.id, a.art, a.start, a.end,
                            tuple(d for d in a.days if d.day.month == prev.month), a.event_day,
                            a.weekly_minutes, a.event_wage, a.event_thirteenth, a.event_allowances)
        kw["time"] = time_in(prev, part, sick=pt.SickIn(date(2020, 1, 1)))
    return kw


def test_h8_flat_expenses_child_allowance_and_accident():
    slips = chain(_h8)
    feb, mar, dec = slips[1], slips[2], slips[11]
    assert (D(feb["gross"]), D(feb["payout"])) == (D("6808.95"), D("6207.20"))
    assert (D(mar["gross"]), D(mar["payout"])) == (D("6316.70"), D("5948.00"))
    assert (D(dec["gross"]), D(dec["total_deductions"]), D(dec["payout"])) == (
        D("13310.60"), D("1314.20"), D("12196.40"))
    c = cert(slips, rules=RULES)
    # [A] Gegenrechnung 15.12.2026: das Unfalltaggeld steht in Ziffer 7 (Rz 33, 64), nicht in 1.
    assert c.exact["1"] == D("85723.00") and c.exact["7"] == D("2948.25")
    assert c.exact["9"] == D("6360.40")
    assert shown(c, "1", "7", "8", "9", "10.1", "11", "13.2.1") == (
        85723, 2948, 88671, 6360, 3749, 78562, 2400)
    assert c.arts["7"] == "Unfalltaggeld UVG"
    assert c.shown["13.1.1"] is None and c.shown["13.1.2"] is None
    assert c.remarks == [
        "Spesenreglement durch Kanton TG am 20.11.2026 genehmigt.",
        "In Ziffer 1 enthaltene Familienzulagen: CHF 2'580."]
    assert sum(D(s["payout"]) for s in slips) == D("80962.05")
    assert sum(D(s["sums"]["ahv_base"]) for s in slips) == D("83143.00")


def test_remarks_in_their_order_and_the_rectification_first():
    slips = chain(_h8, range(1, 3))
    c = cert(slips, rules=RULES, part_time=True, replaces=date(2027, 3, 11))
    assert c.remarks[:3] == ["Dieser Lohnausweis ersetzt den Lohnausweis vom 11.3.2027.",
                             "Teilzeitbeschäftigung",
                             "Spesenreglement durch Kanton TG am 20.11.2026 genehmigt."]


def test_effective_expenses_stand_only_without_approved_rules():
    hand = [pr.HandIn("expenses", D("86.40"), "Reise, 24.02.2027 (Dokument 1)", la="13.1.1"),
            pr.HandIn("expenses", D("49.00"), "Fachbuch, 2.3.2027 (Dokument 2)", la="13.1.2")]
    s = pr.calc(month(date(2027, 3, 1), bvg=BVG, hand=hand))
    c = cert([s])
    assert shown(c, "13.1.1", "13.1.2") == (86, 49) and c.arts["13.1.2"] == "Fachbuch"
    c = cert([s], rules=RULES)                       # Gegenprobe Rz 65: mit Reglement leer
    assert shown(c, "13.1.1", "13.1.2") == (None, None) and "13.1.2" not in c.arts
    assert shown(c, "1", "11") == (6700, 5875)        # Spesen sind nie Lohn


def test_bonus_is_three_back_pay_prior_is_four_advance_is_nowhere():
    hand = [pr.HandIn("bonus", D("1000.00"), "Jahresbonus"),
            pr.HandIn("back_pay_prior", D("300.00"), "Lohn Dezember 2026"),
            pr.HandIn("advance", D("-200.00"), "Rückzahlung Vorschuss")]
    c = cert([pr.calc(month(date(2027, 3, 1), bvg=BVG, hand=hand))])
    assert shown(c, "1", "3", "4", "8") == (6700, 1000, 300, 8000)
    assert c.arts == {"3": "Bonus", "4": "Lohnnachzahlung Vorjahr"}
    assert pr.WAGE_KINDS["back_pay_prior"].la == "4"                  # Befund B3 (Rz 28)


def test_the_death_pay_is_digit_four_and_free_of_contributions():
    """Lohnnachgenuss (OR 338 Abs. 2): Ziffer 4 (Rz 28 «inkl. Lohnnachgenuss»), keine Beiträge."""
    hand = [pr.HandIn("death_pay", D("6700.00"), "Lohnnachgenuss 1 Monat")]
    s = pr.calc(month(date(2027, 3, 1), bvg=BVG, hand=hand))
    c = cert([s])
    assert shown(c, "1", "4", "8") == (6700, 6700, 13400) and c.arts["4"] == "Lohnnachgenuss"
    plain = pr.calc(month(date(2027, 3, 1), bvg=BVG))
    assert s["sums"]["ahv_base"] == plain["sums"]["ahv_base"]      # keine Lohnbeiträge
    assert s["sums"]["uvg_base"] == plain["sums"]["uvg_base"]


def test_eo_days_are_a_remark_on_digit_one():
    """Rz 64: EO an die Firma, Lohn läuft weiter – Betrag unbekannt, also Ziffer 1 mit Bemerkung."""
    c = cert([pr.calc(month(date(2027, 3, 1), bvg=BVG))], eo_days=5)
    assert c.remarks == ["Ziffer 1 enthält Erwerbsausfallentschädigungen (EO) für 5 Tage, durch den "
                         "Arbeitgeber ausbezahlt (Lohn weiterbezahlt)."]
    assert "-" not in py.exact_digits([]) and pr.WAGE_KINDS["advance"].la == "-"


def test_the_digits_before_rounding_equal_the_sums_of_the_slips():
    """Invariante §4.4 Nr. 2: Ziffer 1 = Σ LA-1-Zeilen, 9 = Σ der drei Abzüge, 10.1 = Σ BVG."""
    slips = chain(_h8)
    c = cert(slips, rules=RULES)
    la1 = sum(D(ln["amount"]) for s in slips for ln in s["earnings"]
              if pr.WAGE_KINDS[ln["kind"]].la == "1")
    nine = sum(D(ln["amount"]) for s in slips for ln in s["deductions"]
               if ln["kind"] in ("ded_ahv", "ded_alv", "ded_nbu"))
    bvg = sum(D(ln["amount"]) for s in slips for ln in s["deductions"] if ln["kind"] == "ded_bvg")
    assert (c.exact["1"], c.exact["9"], c.exact["10.1"]) == (la1, nine, bvg)


# ═══ H9 · AHV-Lohnbescheinigung, Suva, Akonto, PK ══════════════════════════════════════════

def _p1():
    return py.PersonYear(1, "Muster, Peter", date(1997, 3, 3), "756.0000.0000.01", "TG",
                         chain(base), bvg=True, pensum=D(100), yearly=D("87100.00"))


def _p2():
    return py.PersonYear(2, "Rentner, Rolf", date(1961, 3, 15), "756.0000.0000.02", "TG", chain(
        lambda m: {"wage": "3350.00", "minutes": 1275, "thirteenth": False,
                   "born": date(1961, 3, 15), "sex": "male"}))


def _p3():
    return py.PersonYear(3, "Jung, Jan", date(2010, 8, 20), "756.0000.0000.03", "TG", chain(
        lambda m: {"wage": "2400.00", "minutes": 1020, "born": date(2010, 8, 20)}))


def test_h9_ahv_wage_certificate_with_fak_and_akonto():
    people = [_p1(), _p2(), _p3()]
    akonto = {f"2027-Q{q}": D("4500.00") for q in (1, 2, 3, 4)}
    out = py.ahv_list(people, RATES, FED, akonto)
    rows = {r["number"]: r for r in out["rows"]}
    assert set(rows) == {1, 2}                                  # P3 hat keinen AHV-pflichtigen Lohn
    assert (rows[1]["ahv_due"], rows[1]["allowance"], rows[1]["ahv_base"], rows[1]["alv_base"],
            rows[1]["fak_base"]) == ("87100.00", "0.00", "87100.00", "87100.00", "87100.00")
    assert (rows[2]["ahv_due"], rows[2]["allowance"], rows[2]["ahv_base"], rows[2]["alv_base"],
            rows[2]["fak_base"]) == ("40200.00", "16800.00", "23400.00", "0.00", "23400.00")
    assert (rows[1]["from"], rows[1]["to"]) == ("2027-01-01", "2027-12-31")
    assert out["totals"] == {"ahv_due": "127300.00", "allowance": "16800.00",
                             "ahv_base": "110500.00", "alv_base": "87100.00", "fak_base": "110500.00"}
    # Gegenrechnung 15.12.2026: gemeldet wird die Summe der Abrechnungen, die Kasse nur als Hinweis.
    c = {x["key"]: (x["amount"], x["kasse"], x["difference"]) for x in out["contributions"]}
    assert c == {"ahv": ("11713.00", "11713.00", "0.00"), "admin": ("210.75", "210.85", "0.10"),
                 "alv": ("1916.20", "1916.20", "0.00"), "fak": ("1768.00", "1768.00", "0.00")}
    assert (out["total"], out["kasse"]) == ("15607.95", "15608.05")
    assert (out["akonto_total"], out["balance"], out["akonto_missing"]) == ("18000.00", "-2392.05", [])
    assert "Rundung" in out["rounding"]


def test_an_akonto_without_amount_counts_zero_and_is_named():
    out = py.ahv_list([_p1()], RATES, FED, {"2027-Q1": None, "2027-Q2": D("4500.00")})
    assert out["akonto_total"] == "4500.00" and out["akonto_missing"] == ["2027-Q1"]


def test_h9_suva_wage_sums():
    out = py.suva_list([_p1(), _p2(), _p3()], RATES, FED)
    assert (out["uvg_due"], out["over"], out["bu"], out["nbu"]) == (
        "158500.00", "0.00", "158500.00", "158500.00")
    c = {x["key"]: (x["amount"], x["kasse"], x["difference"]) for x in out["control"]}
    assert c == {"bu": ("1426.50", "1426.50", "0.00"), "nbu": ("1981.55", "1981.25", "-0.30")}
    assert out["groups"] == {}
    # Lohndeklaration: erwartete Lohnsumme des Folgejahres – nur wer am 1.1. einen Vertrag hat.
    assert out["expected"] == {"proposal": "87100.00", "value": "87100.00", "changed": False}
    assert py.with_expected(out, D("90000"))["expected"] == {
        "proposal": "87100.00", "value": "90000.00", "changed": True}


def test_the_expected_sum_is_capped_at_the_insured_earnings():
    p = _p1()
    p.yearly = D("200000.00")
    assert py.expected_next([p, _p2()], FED) == FED.uvg_ceiling_year


def test_nbu_counts_only_slips_with_nbu_and_splits_by_sex_with_a_female_rate():
    small = py.PersonYear(4, "Klein, Kurt", None, "", "TG", chain(
        lambda m: {"wage": "1000.00", "minutes": 420}, range(1, 2)))       # unter 8 h: kein NBU
    out = py.suva_list([small], RATES, FED)
    assert (out["bu"], out["nbu"]) == ("1000.00", "0.00")
    rates = RATES.model_copy(update={"uvg_nbu_pct_female": D("1.40")})
    p1 = _p1()
    p1.sex = "female"
    out = py.suva_list([p1, _p2()], rates, FED)
    assert out["groups"]["female"]["nbu"] == "87100.00" and out["groups"]["male"]["nbu"] == "40200.00"


def test_h9_pk_wage_report():
    out = py.pk_list([_p1(), _p2(), _p3()], 2028)
    assert [r["number"] for r in out["rows"]] == [1]
    [r] = out["rows"]
    assert (r["yearly"], r["pensum"], r["employee"], r["employer"]) == (
        "87100.00", "100.0", "3748.80", "4417.80")


def test_the_lists_equal_the_slips_to_the_cent():
    """Invariante §4.4 Nr. 1 und 4: je Person und Spalte die Summe der Abrechnungen; die Beiträge
    nur um die Rundung daneben."""
    people = [_p1(), _p2(), _p3()]
    ahv = {r["number"]: r for r in py.ahv_list(people, RATES, FED, {})["rows"]}
    suva = {r["number"]: r for r in py.suva_list(people, RATES, FED)["rows"]}
    for p in people:
        for key in ("ahv_due", "allowance", "ahv_base", "alv_base", "uvg_due", "uvg_base"):
            total = sum(D(s["sums"][key]) for s in p.slips)
            row = ahv.get(p.number) if key in ("ahv_due", "allowance", "ahv_base", "alv_base") else None
            if row is not None:
                assert D(row[key]) == total, (p.name, key)
        assert D(suva[p.number]["uvg_due"]) == sum(D(s["sums"]["uvg_due"]) for s in p.slips)
    n = sum(len(p.slips) for p in people)
    for c in py.ahv_list(people, RATES, FED, {})["contributions"]:
        assert abs(D(c["difference"])) <= D("0.05") * n
