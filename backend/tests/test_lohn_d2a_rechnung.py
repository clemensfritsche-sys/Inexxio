"""►►► **Lohn 2a – der Rechenkern ohne Datenbank** (``tests/payroll_cases/d2a_soll.md`` §1, §4). ◄◄◄

Jeder Fall ist eine Zeile aus dem Soll, Rappen genau: F1–F12, Alter A1–A5, Zahltag, der Katalog
der Lohnarten (Wächter mit Gegenprobe) und die Tarifdatei der Quellensteuer am Auszug
``qst_sg_auszug.txt`` (Schnittstellen §2.3, Fälle 1–12).
"""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.core import clock
from app.domain import payroll as pr
from app.domain import payroll_federal as pf
from app.domain import qst_tariff as qt
from app.domain.errors import Invalid

D = Decimal
HERE = Path(__file__).parent / "payroll_cases"

RATES = pr.Rates.model_validate(dict(
    normal_weekly_minutes=2550, admin_cost_pct="1.80", fak_pct="1.60", uvg_bu_pct="0.90",
    uvg_nbu_pct="1.25", allowance_child="215",
    allowance_education="280", ahv_akonto_monthly=False,
    ahv_account_number="100.123", suva_customer_number="1234-56789.0",
    qst=[{"canton": "SG", "period": "quarterly", "deadline_days": 15}]))

#: Die Werte des Bundes 2027 (``domain/payroll_federal``) – fest im Code.
FED = pf.of(2027)

JAN = date(2027, 1, 1)
BORN = date(1997, 3, 3)


def tariff_file(canton="SG", year=2027, rows=(), count=None) -> bytes:
    """Eine Tarifdatei im ESTV-Format – ``rows``: (Code, ab, Schritt, Mindeststeuer, Satz)."""
    lines = [f"00{canton}{' ' * 15}{year - 1}1210".ljust(110)]
    for code, start, step, low, rate in rows:
        kids = f"0{code[1]}"
        lines.append(f"0601{canton}{code:<10}{year}0101{int(D(start) * 100):09d}"
                     f"{int(D(step) * 100):09d} {kids}{int(D(low) * 100):09d}"
                     f"{int(D(rate) * 100):05d}   ")
    lines.append(f"1201{canton}PEL       {year}0101000000100099999900 0000000000000100   ")
    n = len(lines) + 1 if count is None else count
    lines.append(f"99{' ' * 15}{canton}{n:08d}{' ' * 12}")
    return "\r\n".join(lines).encode("ascii")


#: Die Stufen der Fälle F9–F11 (tar26sg, Platzhalter für 2027 – Soll §3).
SG = qt.parse(tariff_file(rows=[("A0N", "1", "50", "5", "0.50"),
                               ("A0N", "5151", "50", "5", "8.87"),
                               ("A0N", "5201", "50", "5", "8.95"),
                               ("A0N", "5301", "50", "5", "9.12"),
                               ("A0N", "5351", "50", "5", "9.20"),
                               ("A0N", "10351", "50", "5", "14.35"),
                               ("A0N", "10401", "50", "5", "14.40")]))


def sec(start, end, wage, minutes=2550, thirteenth=True, waived=False):
    return pr.Section(start, end, D(wage), minutes, thirteenth, waived)


def month(m=JAN, wage="6700.00", minutes=2550, start=None, **kw):
    first = m.replace(day=1)
    sections = kw.pop("sections", None) or [
        sec(start or first, clock.month_end(first), wage, minutes, kw.pop("thirteenth", True),
            kw.pop("waived", False))]
    return pr.MonthIn(month=first, rates=kw.pop("rates", RATES), sections=sections,
                      born=kw.pop("born", BORN), sex=kw.pop("sex", "male"), **kw)


def amounts(slip, part="deductions"):
    return {ln["kind"]: D(ln["amount"]) for ln in slip[part]}


def employer(slip):
    return {k: D(v) for k, v in slip["employer"].items()}


# ═══ F1–F12 ══════════════════════════════════════════════════════════════════════

def test_f1_full_time_full_month():
    s = pr.calc(month(bvg=(D("312.40"), D("368.15"))))
    assert D(s["gross"]) == D("6700.00")
    assert amounts(s) == {"ded_ahv": D("355.10"), "ded_alv": D("73.70"), "ded_nbu": D("83.75"),
                          "ded_bvg": D("312.40")}
    assert D(s["total_deductions"]) == D("824.95") and D(s["payout"]) == D("5875.05")
    e = employer(s)
    assert (e["ahv"], e["admin"], e["alv"], e["fak"], e["bu"], e["bvg"]) == (
        D("355.10"), D("12.80"), D("73.70"), D("107.20"), D("60.30"), D("368.15"))
    assert e["total"] == D("977.25")
    assert D(s["cum"]["alv"]) == D("6700.00") and D(s["cum"]["alv_ceiling"]) == D("12350.00")


def test_f2_part_time_80():
    s = pr.calc(month(wage="5360.00", minutes=2040, bvg=(D("240.10"), D("280.00"))))
    assert amounts(s) == {"ded_ahv": D("284.10"), "ded_alv": D("58.95"), "ded_nbu": D("67.00"),
                          "ded_bvg": D("240.10")}
    assert D(s["payout"]) == D("4709.85") and employer(s)["total"] == D("767.30")


def test_f3_entry_on_the_15th_with_child():
    m = month(start=date(2027, 1, 15), bvg=(D("312.40"), D("368.15")),
              allowances=[pr.AllowanceIn("child", "Lea", date(2027, 1, 15), date(2027, 12, 31))])
    s = pr.calc(m)
    assert amounts(s, "earnings") == {"wage": D("3674.20"), "allowance_child": D("114.65")}
    assert D(s["gross"]) == D("3788.85")
    assert amounts(s) == {"ded_ahv": D("194.75"), "ded_alv": D("40.40"), "ded_nbu": D("45.95"),
                          "ded_bvg": D("166.61")}
    assert D(s["total_deductions"]) == D("447.71") and D(s["payout"]) == D("3341.14")
    e = employer(s)
    assert (e["admin"], e["fak"], e["bu"], e["bvg"], e["total"]) == (
        D("7.00"), D("58.80"), D("33.05"), D("196.35"), D("530.35"))
    assert s["sums"]["days"] == 16


def test_f4_child_and_education():
    m = month(bvg=(D("312.40"), D("368.15")), allowances=[
        pr.AllowanceIn("child", "Lea", date(2015, 5, 4), date(2031, 5, 31)),
        pr.AllowanceIn("education", "Noah", date(2025, 2, 1), date(2034, 2, 28))])
    s = pr.calc(m)
    assert D(s["gross"]) == D("7195.00") and D(s["payout"]) == D("6370.05")
    assert employer(s)["total"] == D("977.25")


def test_f5_youth_below_the_ahv_age():
    s = pr.calc(month(wage="2400.00", minutes=1020, born=date(2010, 8, 20)))
    assert amounts(s) == {"ded_ahv": D("0.00"), "ded_alv": D("0.00"), "ded_nbu": D("30.00")}
    assert D(s["payout"]) == D("2370.00")
    assert employer(s)["total"] == D("21.60") and s["ahv_from"] == "2028-01-01"
    assert s["warnings"] == []                  # keine BVG-Warnung unter 18 [A]


def test_f6_retiree_with_allowance_and_waiver():
    s = pr.calc(month(wage="3350.00", minutes=1275, born=date(1961, 3, 15)))
    assert amounts(s) == {"ded_ahv": D("103.35"), "ded_alv": D("0.00"), "ded_nbu": D("41.90")}
    assert D(s["payout"]) == D("3204.75") and employer(s)["total"] == D("168.40")
    assert D(s["cum"]["allowance"]) == D("1400.00") and D(s["cum"]["ahv"]) == D("1950.00")
    w = pr.calc(month(wage="3350.00", minutes=1275, born=date(1961, 3, 15), waived=True))
    assert amounts(w)["ded_ahv"] == D("177.55") and D(w["payout"]) == D("3130.55")
    assert employer(w)["total"] == D("267.70")


def test_the_retiree_allowance_counts_only_months_after_the_reference_age(monkeypatch):
    """Befund Review 15.12.2026 (AHVV 6quater, Fall des Prüfers): Frau geb. 31.8.1963, Referenzalter
    31.5.2028. Die Monate davor mindert der Freibetrag nie; eine AHV-Basis ist nie negativ, ein
    späterer Monat holt nach. Bug-Form (alte Formel über das ganze Jahr): Juni −400.00.
    Die Bundeswerte 2028 stehen noch nicht im Code – der Fall rechnet mit denen von 2027."""
    monkeypatch.setitem(pf.YEARS, 2028, pf.YEARS[2027])
    y = pr.Year()
    for i in range(1, 6):
        s = pr.calc(month(m=date(2028, i, 1), wage="6000.00", born=date(1963, 8, 31), sex="female",
                          year=y))
        assert D(s["sums"]["ahv_base"]) == D("6000.00")
        y.add(s["sums"])
    bases = []
    for i, wage in ((6, "1000.00"), (7, "3000.00"), (8, "500.00"), (9, "3000.00")):
        s = pr.calc(month(m=date(2028, i, 1), wage=wage, born=date(1963, 8, 31), sex="female",
                          year=y))
        bases.append(D(s["sums"]["ahv_base"]))
        y.add(s["sums"])
    assert bases == [D("0.00"), D("1200.00"), D("0.00"), D("700.00")]
    assert y.ahv_base == D("31900.00")          # 30'000 + (7'500 − 4 × 1'400)


def _year(slips) -> pr.Year:
    y = pr.Year()
    for s in slips:
        y.add(s["sums"])
    return y


def test_f7_above_the_alv_ceiling_over_the_year():
    slips = []
    for mo in range(1, 13):
        slips.append(pr.calc(month(date(2027, mo, 1), wage="12000.00",
                                   bvg=(D("640.00"), D("760.00")), year=_year(slips))))
    jan, dec = slips[0], slips[-1]
    assert D(jan["payout"]) == D("10442.00") and employer(jan)["total"] == D("1850.90")
    assert all(D(s["payout"]) == D("10442.00") for s in slips[:11])
    assert amounts(dec, "earnings") == {"wage": D("12000.00"), "thirteenth": D("12000.00")}
    assert D(dec["sums"]["alv_base"]) == D("16200.00") and D(dec["sums"]["uvg_base"]) == D("16200.00")
    assert amounts(dec) == {"ded_ahv": D("1272.00"), "ded_alv": D("178.20"),
                            "ded_nbu": D("202.50"), "ded_bvg": D("640.00")}
    assert D(dec["payout"]) == D("21707.30") and employer(dec)["total"] == D("2785.80")
    assert sum(amounts(s)["ded_alv"] for s in slips) == D("1630.20")
    assert D(dec["cum"]["alv"]) == D("148200.00")


def test_f8_thirteenth_in_december_after_entry_in_july():
    slips = []
    for mo in range(7, 13):
        slips.append(pr.calc(month(date(2027, mo, 1), bvg=(D("312.40"), D("368.15")),
                                   year=_year(slips))))
    dec = slips[-1]
    assert amounts(dec, "earnings")["thirteenth"] == D("3350.00")
    assert amounts(dec) == {"ded_ahv": D("532.65"), "ded_alv": D("110.55"),
                            "ded_nbu": D("125.65"), "ded_bvg": D("312.40")}
    assert D(dec["payout"]) == D("8968.75") and employer(dec)["total"] == D("1281.80")


def _qst(code="A0N", other=0):
    return pr.QstIn(SG, code, "SG", other)


def test_f9_withholding_tax_sg_full_month():
    s = pr.calc(month(wage="5200.00", bvg=(D("225.00"), D("260.00")), qst=_qst()))
    assert amounts(s)["ded_qst"] == D("461.25")
    assert s["qst"]["income"] == "5200.00" and s["qst"]["rate"] == "8.87"
    assert D(s["total_deductions"]) == D("1084.05") and D(s["payout"]) == D("4115.95")
    assert employer(s)["total"] == D("732.70")


def test_f10_withholding_tax_entry_on_the_15th():
    s = pr.calc(month(date(2027, 3, 1), wage="5200.00", start=date(2027, 3, 15),
                      bvg=(D("225.00"), D("260.00")), qst=_qst()))
    assert amounts(s, "earnings") == {"wage": D("2851.60")}
    assert s["qst"]["income"] == "5346.75" and s["qst"]["rate"] == "9.12"
    assert amounts(s) == {"ded_ahv": D("151.15"), "ded_alv": D("31.35"), "ded_nbu": D("35.65"),
                          "ded_bvg": D("120.00"), "ded_qst": D("260.05")}
    assert D(s["payout"]) == D("2253.40") and employer(s)["total"] == D("397.92")


def test_a2_back_pay_and_correction_carry_the_thirteenth_prior_year_and_bonus_do_not():
    """A2 (Soll d2a §1.1 [A2]): eine Nachzahlung im laufenden Jahr (+600) und eine Korrektur (−120)
    ändern die bezahlten Monatslöhne und damit den 13.; eine Nachzahlung Vorjahr (+900) und ein Bonus
    (+1000) nicht – EINE Quelle, das Merkmal der Lohnart. Bug-Form (gegengeprüft): der 13. las nur
    Grundlöhne, die Nachzahlung fehlte (6'700.00 statt 6'740.00)."""
    slips = []
    hand = {3: [pr.HandIn("back_pay", D("600.00"), "Lohnerhöhung rückwirkend Jan–Feb"),
                pr.HandIn("back_pay_prior", D("900.00"), "Nachzahlung 2026"),
                pr.HandIn("bonus", D("1000.00"), "Gratifikation")],
            7: [pr.HandIn("correction", D("-120.00"), "Juni zu viel")]}
    for mo in range(1, 13):
        slips.append(pr.calc(month(date(2027, mo, 1), hand=hand.get(mo, []), year=_year(slips))))
    assert D(slips[2]["sums"]["base_13"]) == D("7300.00")
    # (12 × 6'700 + 600 − 120) ÷ 12 = 6'740.00
    assert amounts(slips[-1], "earnings")["thirteenth"] == D("6740.00")


def test_a2_without_a_thirteenth_no_line_counts():
    """Ohne 13. im Vertrag trägt auch die Nachzahlung keinen."""
    m = pr.calc(month(date(2027, 12, 1), thirteenth=False,
                      hand=[pr.HandIn("back_pay", D("600.00"), "x")]))
    assert D(m["sums"]["base_13"]) == 0 and "thirteenth" not in amounts(m, "earnings")


def test_f11_withholding_tax_with_the_thirteenth():
    slips = []
    for mo in range(1, 13):
        slips.append(pr.calc(month(date(2027, mo, 1), wage="5200.00",
                                   bvg=(D("225.00"), D("260.00")), qst=_qst(), year=_year(slips))))
    dec = slips[-1]
    assert dec["qst"]["income"] == "10400.00" and dec["qst"]["rate"] == "14.35"
    assert dec["qst"]["aperiodic"] == "5200.00"
    assert amounts(dec)["ded_qst"] == D("1492.40")
    assert D(dec["total_deductions"]) == D("2513.00") and D(dec["payout"]) == D("7887.00")
    assert employer(dec)["total"] == D("1205.45")


def test_f12_no_nbu_below_8_hours():
    s = pr.calc(month(wage="1005.00", minutes=383))
    assert amounts(s) == {"ded_ahv": D("53.25"), "ded_alv": D("11.05")}
    assert D(s["payout"]) == D("940.70") and employer(s)["total"] == D("91.35")
    assert "Unter 8 h je Woche – nicht gegen Nichtberufsunfall versichert." in s["warnings"]
    assert not pr.low_wage(D("1005"), True, 12, FED.low_wage_year)
    assert pr.low_wage(D("150"), True, 12, FED.low_wage_year)        # F17


def test_other_employment_scales_the_rate_income():
    """Mit weiterer Stelle: × Gesamtgrad ÷ eigenes Pensum (höchstens 100)."""
    s = pr.calc(month(wage="2600.00", minutes=1275, qst=_qst(other=50)))
    assert s["qst"]["income"] == "5200.00" and s["qst"]["total_pct"] == "100.0"


def test_negative_payout_halts():
    with pytest.raises(pr.Halt, match="Die Auszahlung wäre negativ."):
        pr.calc(month(hand=[pr.HandIn("advance", D("-7000"), "Vorschuss zurück")]))


def test_unknown_tariff_code_halts():
    with pytest.raises(pr.Halt, match="Tarif H0N gibt es in SG nicht."):
        pr.calc(month(qst=_qst("H0N")))


def test_deterministic_checksum():
    a, b = pr.calc(month()), pr.calc(month())
    assert pr.checksum(a) == pr.checksum(b)
    assert pr.checksum(a) != pr.checksum(pr.calc(month(wage="6700.05")))


# ═══ Alter, Tage, Zahltag ════════════════════════════════════════════════════════

@pytest.mark.parametrize("born,sex,ahv_from,reference", [
    (date(2010, 8, 20), "male", date(2028, 1, 1), None),                 # A1
    (date(2009, 12, 31), "male", date(2027, 1, 1), None),                # A2
    (date(1961, 3, 15), "male", None, date(2026, 3, 15)),                # A3
    (date(1962, 4, 10), "female", None, date(2026, 10, 10)),             # A4
    (date(1963, 8, 31), "female", None, date(2028, 5, 31)),              # A5
])
def test_ages(born, sex, ahv_from, reference):
    if ahv_from:
        assert pr.ahv_start(born) == ahv_from
    if reference:
        assert pr.reference_day(born, sex) == reference
        assert not pr.retired(reference.replace(day=1), born, sex)
        assert pr.retired(clock.next_month(reference), born, sex)


def test_days_360():
    assert pr.days_360(date(2027, 1, 15), date(2027, 1, 31)) == 16
    assert pr.days_360(date(2027, 2, 1), date(2027, 2, 28)) == 30
    assert pr.days_360(date(2027, 3, 31), date(2027, 3, 31)) == 1
    assert pr.days_360(date(2027, 4, 1), date(2027, 4, 10)) == 10


@pytest.mark.parametrize("m,pay,run", [
    (date(2027, 1, 1), date(2027, 1, 25), date(2027, 1, 22)),
    (date(2027, 4, 1), date(2027, 4, 23), date(2027, 4, 22)),
    (date(2027, 12, 1), date(2027, 12, 24), date(2027, 12, 23)),
])
def test_payday_and_execution(m, pay, run):
    assert pr.payday(m) == pay and pr.execution_day(pay) == run


def test_payday_skips_a_holiday_of_the_company():
    assert pr.payday(date(2027, 1, 1), {date(2027, 1, 25)}) == date(2027, 1, 22)


# ═══ Der Katalog der Lohnarten (Wächter mit Gegenprobe) ═══════════════════════════

def test_every_wage_kind_has_all_bases():
    assert pr.kinds_problem(pr.WAGE_KINDS) is None
    broken = dict(pr.WAGE_KINDS)
    broken["bonus"] = pr.WageKind(**{**pr.WAGE_KINDS["bonus"].__dict__, "uvg": None})
    assert "eine Basis fehlt" in pr.kinds_problem(broken)
    broken = dict(pr.WAGE_KINDS)
    broken["advance"] = pr.WageKind(**{**pr.WAGE_KINDS["advance"].__dict__, "ahv": True})
    assert "nach Netto" in pr.kinds_problem(broken)


# ═══ Die Tarifdatei (Schnittstellen §2.3) ═════════════════════════════════════════

EXCERPT = (HERE / "qst_sg_auszug.txt").read_bytes()


@pytest.mark.parametrize("code,income,start,rate,tax", [
    ("A0N", "6000.00", "5951.00", "10.01", "600.60"),
    ("A0N", "6000.40", "5951.00", "10.01", "600.65"),     # vor Rundung 600.64
    ("A0N", "6001.00", "6001.00", "10.07", "604.30"),
    ("A0Y", "6000.00", "5951.00", "10.94", "656.40"),
    ("B2Y", "6000.00", "5951.00", "0.85", "51.00"),
    ("A0N", "51.00", "51.00", "6.67", "5.00"),            # Mindeststeuer
    ("A0N", "25000.00", "24951.00", "22.08", "5520.00"),
    ("A0N", "25001.00", "25001.00", "22.16", "5540.20"),  # vor Rundung 5540.22
    ("A0N", "200000.00", "125001.00", "26.05", "52100.00"),
])
def test_tariff_excerpt(code, income, start, rate, tax):
    t = qt.parse(EXCERPT)
    row, got = t.tax(code, D(income), D(income))
    assert (row.income_from, row.rate, got) == (D(start), D(rate), D(tax))


def test_tariff_reads_head_commission_and_median():
    t = qt.parse(EXCERPT)
    assert (t.canton, t.year) == ("SG", 2026)
    assert t.commission == {"PEL": D("1.00"), "PPA": D("1.00"), "PSP": D("10.00")}
    assert t.median == D("5875.00")
    assert t.tax("A0N", D(0), D(0))[1] == D("0.00")      # ohne QST-Lohn keine Mindeststeuer


def test_tariff_without_the_code_halts():
    with pytest.raises(Invalid, match="Tarif H0N gibt es in SG nicht."):
        qt.parse(EXCERPT).row("H0N", D(6000))


def test_a_broken_file_is_rejected_with_its_line():
    with pytest.raises(Invalid, match="Endrecord zählt 31") as e:
        qt.parse(tariff_file(rows=[("A0N", "1", "50", "5", "1")], count=31))
    assert e.value.field == "company.qst_tariff"
    with pytest.raises(Invalid, match="Zeile 2: Kanton «ZH»"):
        bad = tariff_file(rows=[("A0N", "1", "50", "5", "1")]).replace(b"0601SG", b"0601ZH")
        qt.parse(bad)
    with pytest.raises(Invalid, match="überschneidet"):
        qt.parse(tariff_file(rows=[("A0N", "1", "50", "5", "1"), ("A0N", "40", "50", "5", "1")]))
    with pytest.raises(Invalid, match="Transaktionsart"):
        qt.parse(EXCERPT.replace(b"0601SGA0Y", b"0602SGA0Y"))


# ── Befunde Review 15.12.2026 ──────────────────────────────────────────────────────

def _fact_row(i, kind, key, valid_from, value, replaces=None):
    from types import SimpleNamespace
    return SimpleNamespace(id=i, kind=kind, key=key, valid_from=valid_from, value=value,
                           confirmed_by=1, replaces_id=replaces, correction=False)


@pytest.mark.parametrize("change", [{"kind": "child", "document_id": 5}, {}])
def test_the_family_allowance_follows_the_whole_chain_in_the_month(change):
    """Befund Review W1 – Ändern ab 15.3. und Beenden ab 15.3.: der März hat die ganze Zulage (A3:
    der Anspruch endet mit dem Monat, in dem er erlischt). Bug-Form: die Angabe am Monatsende allein
    (Beenden ab 15.3. → keine Zulage für März)."""
    from app.services import payroll as svc
    rows = [_fact_row(1, "child", "k1", date(2015, 5, 4), {"first_name": "Lea", "born": "2015-05-04"}),
            _fact_row(2, "allowance", "k1", date(2027, 1, 1), {"kind": "child"}),
            _fact_row(3, "allowance", "k1", date(2027, 3, 15), change, replaces=2)]
    [a] = svc._allowances(rows, date(2027, 3, 1))
    assert (a.kind, a.name, a.start, a.end) == ("child", "Lea", date(2027, 3, 1), date(2027, 3, 31))
    assert len(svc._allowances(rows, date(2027, 4, 1))) == (1 if change else 0)


def test_a3_the_family_allowance_is_a_whole_month_with_its_end_from_the_birth_date():
    """A3 (FamZG Art. 3, FamZV Art. 1): Kinderzulage ab dem Geburtsmonat ganz, bis Ende des Monats des
    16. Geburtstags – ohne «Bis» von Hand; die Ausbildungszulage nur, wenn sie gemeldet ist. Bug-Form
    (gegengeprüft): Geburt am 20.3. gab 12/30 der Zulage, und ohne «Bis» lief sie über den 16. hinaus."""
    from app.services import payroll as svc
    rows = [_fact_row(1, "child", "k1", date(2027, 3, 20), {"first_name": "Mia", "born": "2027-03-20"}),
            _fact_row(2, "allowance", "k1", date(2027, 3, 20), {"kind": "child"}),
            _fact_row(3, "child", "k2", date(2011, 6, 10), {"first_name": "Tim", "born": "2011-06-10"}),
            _fact_row(4, "allowance", "k2", date(2027, 1, 1), {"kind": "child"})]
    march = svc._allowances(rows, date(2027, 3, 1))
    assert [(a.name, a.start, a.end) for a in march] == [("Mia", date(2027, 3, 1), date(2027, 3, 31)),
                                                          ("Tim", date(2027, 3, 1), date(2027, 3, 31))]
    slip = pr.calc(month(date(2027, 3, 1), allowances=march))
    assert [D(ln["amount"]) for ln in slip["earnings"] if ln["kind"] == "allowance_child"] == [
        D("215.00"), D("215.00")]                                             # nicht 12/30
    assert [a.name for a in svc._allowances(rows, date(2027, 6, 1))] == ["Mia", "Tim"]  # Monat des 16.
    assert [a.name for a in svc._allowances(rows, date(2027, 7, 1))] == ["Mia"]          # danach nichts
    rows.append(_fact_row(5, "allowance", "k2", date(2027, 7, 1), {"kind": "education"}, replaces=4))
    assert [(a.name, a.kind) for a in svc._allowances(rows, date(2027, 7, 1))] == [
        ("Mia", "child"), ("Tim", "education")]


def test_a3_a_partial_month_only_at_entry():
    """Anteilig nur, wenn die Anstellung den Monat nicht deckt (Eintritt 16.3.)."""
    a = pr.AllowanceIn("child", "Lea", date(2027, 3, 1), date(2027, 3, 31))
    slip = pr.calc(month(date(2027, 3, 1), start=date(2027, 3, 16), allowances=[a]))
    assert amounts(slip, "earnings")["allowance_child"] == D("107.50")       # 215 × 15/30


def test_withholding_liability_is_any_day_of_the_month():
    """Befund Review W4, Soll §1.8: C ab 10.3. – der März hat noch Quellensteuer, der April nicht.
    Bug-Form: nur der Monatsletzte zählte."""
    from app.services import payroll as svc
    rows = [_fact_row(1, "nationality", "", date(2026, 12, 20), {"countries": ["DE"]}),
            _fact_row(2, "permit", "", date(2026, 12, 20), {"kind": "B"}),
            _fact_row(3, "permit", "", date(2027, 3, 10), {"kind": "C"}, replaces=2)]
    march = svc.liable_days(rows, date(2027, 3, 1))
    assert march and march[0] == date(2027, 3, 1) and march[-1] == date(2027, 3, 9)
    assert svc.liable_days(rows, date(2027, 4, 1)) == []


def test_no_commission_below_ten_francs():
    """Schnittstellen §2.4: eine Bezugsprovision unter CHF 10 gibt es nicht."""
    from app.services import payroll_docs as d
    def row(tax):
        return d.QstRow(1, date(1990, 1, 1), "X", "100 / 100", "St. Gallen", "", date(2027, 1, 1),
                        date(2027, 1, 31), Decimal(0), Decimal(0), Decimal(0), "A0N", 0, "1", Decimal(tax))
    assert d.qst_totals([row("300.00")], Decimal("2")) == (Decimal("300.00"), 0, Decimal("300.00"))
    assert d.qst_totals([row("600.00")], Decimal("2"))[1] == Decimal("12.00")


# ═══ Geschäftsauto (Buchhaltung 1a) ═════════════════════════════════════════════════════

@pytest.mark.parametrize("price, benefit", [("43000.00", "387.00"), ("10000.00", "150.00"), ("16666.67", "150.00"),
                                            ("16700.00", "150.30")])
def test_the_private_use_of_the_car_is_wage_but_never_money(price, benefit):
    """0.9 % des Kaufpreises ohne MWST, mindestens 150: im Bruttolohn und in den Beiträgen, nach dem Netto wieder ab."""
    plain, s = pr.calc(month()), pr.calc(month(car=Decimal(price)))
    got = {ln["kind"]: ln["amount"] for ln in s["earnings"] + s["after_net"]}
    assert (got["benefit_car"], got["benefit_back"]) == (benefit, f"-{benefit}")
    more = Decimal(s["total_deductions"]) - Decimal(plain["total_deductions"])
    assert more > 0 and Decimal(plain["payout"]) - Decimal(s["payout"]) == more
