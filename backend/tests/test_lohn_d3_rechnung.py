"""►►► **Lohn 3 – die Schlussabrechnung ohne Datenbank** (``tests/payroll_cases/d3_soll.md`` §1, §8). ◄◄◄

H1–H5 und d2a F15 auf den Rappen, H12g ohne Rappen; jede Regel mit Gegenprobe (die Bug-Form).
"""

from datetime import date
from decimal import Decimal

import pytest

from app.domain import payroll as pr
from app.domain import payroll_time as pt
from app.domain import qst_tariff as qt

from tests.test_lohn_d2a_rechnung import amounts, employer, month, sec, tariff_file
from tests.test_lohn_d2b_rechnung import BVG, absence, check, earned, time_in

D = Decimal
WAGE = D("6700.00")


def year_until(m: date, wage=WAGE, **kw) -> pr.Year:
    """Das Jahr bis zum Vormonat – aus gewöhnlichen Abrechnungen gerechnet (wie der Dienst)."""
    y = pr.Year()
    for n in range(1, m.month):
        y.add(pr.calc(month(date(m.year, n, 1), wage=wage, bvg=kw.get("bvg", BVG), year=y,
                            **{k: v for k, v in kw.items() if k != "bvg"}))["sums"])
    return y


def final(exit_day: date, by="mutual", vacation=0, account=0, wage=WAGE, minutes=2550, **kw):
    return pr.FinalIn(exit_day, by, vacation, account, wage, minutes, kw.pop("thirteenth", True),
                      **kw)


def schluss(exit_day: date, by="mutual", vacation=0, account=0, time=None, deduct=False, **kw):
    first = exit_day.replace(day=1)
    wage = kw.pop("wage", WAGE)
    sections = [sec(first, exit_day, wage)]
    f = final(exit_day, by, vacation, account, wage=wage, deduct=deduct,
              immediate=kw.pop("immediate", False))
    bvg = kw.pop("bvg", BVG)
    return pr.calc(month(first, sections=sections, bvg=bvg, final=f, time=time,
                         year=kw.pop("year", None) or year_until(first, wage=wage, bvg=bvg), **kw))


def test_h1_exit_on_the_tenth():
    s = schluss(date(2027, 3, 10))
    assert earned(s) == {"wage": D("2161.30"), "thirteenth": D("1296.80")}
    assert amounts(s) == {"ded_ahv": D("183.30"), "ded_alv": D("38.05"), "ded_nbu": D("43.25"),
                          "ded_bvg": D("104.13")}
    check(s, "3458.10", "368.73", "3089.37", "437.12")
    assert employer(s)["bvg"] == D("122.72")
    assert s["earnings"][1]["note"] == "anteilig Jan–März · 15561.30 ÷ 12"


def test_h1_bug_form_without_the_final_no_thirteenth_in_march():
    first = date(2027, 3, 1)
    s = pr.calc(month(first, sections=[sec(first, date(2027, 3, 10), WAGE)], bvg=BVG,
                      year=year_until(first)))
    assert "thirteenth" not in earned(s)


def test_h2_holiday_pay_and_overtime():
    s = schluss(date(2027, 4, 30), "employee", vacation=34 * 60, account=10 * 60)
    assert earned(s) == {"wage": D("6700.00"), "holiday_pay": D("1340.00"), "overtime": D("492.65"),
                         "thirteenth": D("2233.35")}
    check(s, "10766.00", "1136.05", "9629.95", "1346.90")
    assert [ln["kind"] for ln in s["earnings"]] == ["wage", "holiday_pay", "overtime", "thirteenth"]


def test_d2a_f15_exit_end_of_march():
    s = schluss(date(2027, 3, 31), "employee", vacation=int(D("42.5") * 60))
    assert D(s["payout"]) == D("8968.75") and employer(s)["total"] == D("1281.80")


def test_h3a_negative_balances_deducted_when_the_person_resigns():
    """Gegenrechnung 15.12.2026, Befund 6: gerechnet erst mit der Bestätigung des Admins."""
    s = schluss(date(2027, 5, 31), "employee", vacation=-17 * 60, account=-5 * 60, deduct=True)
    assert earned(s) == {"wage": D("6700.00"), "holiday_pay": D("-670.00"),
                         "time_debit": D("-197.05"), "thirteenth": D("2791.65")}
    check(s, "8624.60", "972.15", "7652.45", "1152.15")
    assert s["earnings"][1]["word"] == "Ferien zu viel bezogen"
    assert pr.SEIZABLE in s["warnings"]


@pytest.mark.parametrize("by,immediate", [("employee", False), ("company", True)])
def test_h3a_without_confirmation_only_a_proposal(by, immediate):
    """Bug-Form «zieht ohne Bestätigung ab»: ohne sie rechnet es wie H3b und schlägt nur vor."""
    s = schluss(date(2027, 5, 31), by, vacation=-17 * 60, account=-5 * 60, immediate=immediate)
    assert earned(s) == {"wage": D("6700.00"), "thirteenth": D("2791.65")}
    check(s, "9491.65", "1038.50", "8453.15", "1230.95")
    assert pr.PROPOSE.format(what="Ferien 17:00 h zu viel bezogen", amount="670.00") in s["warnings"]
    assert pr.PROPOSE.format(what="Stundenkonto −5:00 h", amount="197.05") in s["warnings"]
    assert pr.SEIZABLE not in s["warnings"]


def test_h3a_a_confirmation_does_not_open_the_deduction_for_the_company():
    s = schluss(date(2027, 5, 31), "company", vacation=-17 * 60, account=-5 * 60, deduct=True)
    assert "holiday_pay" not in earned(s) and "time_debit" not in earned(s)


@pytest.mark.parametrize("by,word", [("company", "Beendigung durch die Firma"),
                                     ("fixed_end", "Befristung")])
def test_h3b_h12g_no_deduction_otherwise(by, word):
    s = schluss(date(2027, 5, 31), by, vacation=-17 * 60, account=-5 * 60)
    assert earned(s) == {"wage": D("6700.00"), "thirteenth": D("2791.65")}
    check(s, "9491.65", "1038.50", "8453.15", "1230.95")
    assert f"Ferien 17:00 h zu viel bezogen – kein Abzug ({word})." in s["warnings"]
    assert f"Stundenkonto −5:00 h – kein Abzug ({word})." in s["warnings"]
    assert pr.SEIZABLE not in s["warnings"]


def test_h4_exit_while_sick_with_the_cut_booked():
    start = date(2026, 1, 1)
    sick = pt.SickIn(start, taken=D(0))
    # Die Zeit von M−1 und von M bis A – eine Absenz über beide Monate (der Dienst fügt sie zusammen).
    t = time_in(date(2027, 5, 1), absence("krank", date(2027, 5, 1), date(2027, 6, 30)), sick=sick)
    # Januar–Mai Grundabrechnung (Mai liest April: nichts).
    s = schluss(date(2027, 6, 30), "employee", vacation=468, time=t)
    assert earned(s) == {"wage": D("6700.00"), "no_pay": D("-1116.65"), "holiday_pay": D("307.40"),
                         "thirteenth": D("3256.95")}
    check(s, "9147.70", "1012.20", "8135.50", "1199.75")
    assert s["time"]["sick"]["left"] == "0.00"
    # Gegenrechnung 15.12.2026, Befund 9: ab 26.6. unter dem halben Lohn → NBU bis 26.7.
    assert pr.HALF_LOST.format(lost="26.06.2027", until="26.07.2027") in s["warnings"]
    assert s["sums"]["nbu_until"] == "2027-07-26"


def test_nbu_until_is_a_plus_31_while_the_wage_runs():
    """Bug-Form: ohne Absenz kein Satz, N = A + 31."""
    s = schluss(date(2027, 3, 10))
    assert "nbu_until" not in s["sums"] and not any("Lohnanspruch" in w for w in s["warnings"])
    assert pr.nbu_until(date(2027, 3, 10), None) == date(2027, 4, 10)


def test_h5_qst_person_leaving():
    tariff = qt.parse(tariff_file(rows=[("A0N", "5151", "50", "5", "8.87"),
                                        ("A0N", "7001", "50", "5", "11.23"),
                                        ("A0N", "7151", "50", "5", "11.39")]))
    q = pr.QstIn(tariff, "A0N", "SG")
    bvg = (D("225.00"), D("260.00"))
    wage = D("5200.00")
    year = pr.Year()
    for n in (1, 2, 3):
        year.add(pr.calc(month(date(2027, n, 1), wage=wage, bvg=bvg, year=year, qst=q))["sums"])
    # Gegenrechnung 15.12.2026: Aufhebung (gegenseitiges Einvernehmen); Ferienentschädigung ist
    # periodisch (KS 45 FAQ 2026), nur der 13. aperiodisch → satzbestimmend 7'178.875.
    s = schluss(date(2027, 4, 20), "mutual", vacation=510, wage=wage, bvg=bvg, year=year, qst=q)
    assert earned(s) == {"wage": D("3466.65"), "holiday_pay": D("260.00"), "thirteenth": D("1588.90")}
    assert amounts(s)["ded_qst"] == D("605.45") and s["qst"]["income"] == "7178.88"
    assert s["qst"]["aperiodic"] == "1588.90"
    check(s, "5315.55", "1162.05", "4153.50", "656.53")


def test_a_positive_account_pays_overtime_arg_first():
    first = date(2027, 4, 1)
    f = final(date(2027, 4, 30), "company", 0, 10 * 60, overtime_due=D(4))
    s = pr.calc(month(first, bvg=BVG, final=f, year=year_until(first)))
    assert earned(s)["overtime_arg"] == pr.round5(4 * pt.hourly(WAGE, 2550, True) * D("1.25"))
    assert s["sums"]["overtime_arg_hours"] == "4"


def test_the_exit_pays_the_account_with_125_percent_without_any_overtime_arg():
    """Befund 15.12.2026: die Schlussabrechnung kannte die Überzeit nicht und zahlte 100 % –
    ausbezahlt wird immer mit 125 % (OR 321c Abs. 3), mit oder ohne Überzeit nach ArG."""
    s = schluss(date(2027, 4, 30), "company", account=8 * 60)
    line = next(ln for ln in s["earnings"] if ln["kind"] == "overtime")
    assert D(line["amount"]) == pr.round5(8 * pt.hourly(WAGE, 2550, True) * D("1.25"))
    assert "125 %" in line["note"]
