"""►►► **Lohn 2b – die Zeit im Lohn ohne Datenbank** (``tests/payroll_cases/d2b_soll.md`` §1, §2, §4). ◄◄◄

Jeder Fall G1–G17 ist eine Zeile aus dem Soll, Rappen genau; jede Halt-Regel mit Gegenprobe (die
Bug-Form: ohne die Regel liefe die Person still weiter).
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.core import clock
from app.domain import payroll as pr
from app.domain import payroll_time as pt

from tests.test_lohn_d2a_rechnung import RATES, amounts, employer, month, sec

D = Decimal
BVG = (D("312.40"), D("368.15"))
WAGE = D("6700.00")


WEEKLY = 2550                                                    # 42.5 h, Mo–Fr je 8:30 h


def days(a: date, b: date, grade="1", wage=WAGE, thirteenth=True):
    n = (b - a).days + 1
    return tuple(pt.AbsenceDay(d, D(grade), wage, thirteenth,
                               int(WEEKLY // 5 * D(grade)) if d.weekday() < 5 else 0, WEEKLY)
                 for d in (a + timedelta(days=i) for i in range(n)))


def absence(art, a, b, grade="1", id=1, **kw):
    return pt.AbsenceIn(id=id, art=art, start=a, end=b, days=days(a, b, grade), **kw)


def time_in(prev: date, *absences, **kw) -> pt.TimeIn:
    kw.setdefault("sections", [sec(prev, clock.month_end(prev), WAGE)])
    return pt.TimeIn(month=prev, absences=list(absences), **kw)


def slip(m: date, time=None, **kw):
    kw.setdefault("bvg", BVG)
    return pr.calc(month(m, time=time, **kw))


def earned(s):
    return {ln["kind"]: D(ln["amount"]) for ln in s["earnings"]}


def check(s, gross, deductions, payout, firm):
    assert (D(s["gross"]), D(s["total_deductions"]), D(s["payout"]), employer(s)["total"]) == (
        D(gross), D(deductions), D(payout), D(firm))


# ═══ Krankheit (§1.1) ══════════════════════════════════════════════════════════════════════

def test_scale_and_karenz():
    assert [pt.scale_weeks(n) for n in (1, 2, 3, 4, 7, 8, 10, 20)] == [3, 8, 9, 10, 13, 14, 16, 26]
    assert pt.karenz_end(date(2027, 3, 1)) == date(2027, 6, 1)
    assert pt.karenz_end(date(2027, 11, 30)) == date(2028, 3, 1)   # 30.2. gibt es nicht


def test_a5_karenz_end_with_a_fixed_term():
    """Bug-Form: die Karenz galt immer. OR 324a Abs. 1 – «für mehr als drei Monate eingegangen»:
    der vereinbarte letzte Tag liegt am oder nach dem ersten Tag nach drei Monaten."""
    start = date(2027, 3, 1)
    assert pt.karenz_end(start, date(2027, 5, 31)) == date(2027, 6, 1)        # genau 3 Monate
    assert pt.karenz_end(start, date(2027, 6, 1)) == start                    # mehr als 3 Monate
    assert pt.karenz_end(start, None) == date(2027, 6, 1)                     # unbefristet


def test_a5_sick_in_the_first_months_of_a_long_fixed_term_is_paid():
    """Wie G1, aber befristet bis 31.12.2027: die sechs Tage im Mai sind bezahlt, Budget 1. DJ."""
    sick = pt.SickIn(date(2027, 3, 1), fixed_end=date(2027, 12, 31))
    t = time_in(date(2027, 5, 1), absence("krank", date(2027, 5, 26), date(2027, 5, 31)), sick=sick)
    s = slip(date(2027, 6, 1), t)
    assert "no_pay" not in earned(s)
    assert s["sums"]["sick"] == {"2027-03-01": "6"} and s["time"]["sick"]["karenz_until"] is None


def test_g1_sick_in_the_karenz():
    sick = pt.SickIn(date(2027, 3, 1))
    t = time_in(date(2027, 5, 1), absence("krank", date(2027, 5, 26), date(2027, 5, 31)), sick=sick)
    s = slip(date(2027, 6, 1), t)
    assert earned(s)["no_pay"] == D("-1296.75")
    assert amounts(s) == {"ded_ahv": D("286.35"), "ded_alv": D("59.45"), "ded_nbu": D("67.55"),
                          "ded_bvg": D("312.40")}
    check(s, "5403.25", "725.75", "4677.50", "859.35")
    assert D(s["sums"]["base_13"]) == D("5403.25")
    assert "sick" not in s["sums"] or s["sums"]["sick"] == {}
    # Juli: die bezahlten Tage 1.–4.6. ohne Zeile, Block «noch 17 von 21»
    t = time_in(date(2027, 6, 1), absence("krank", date(2027, 6, 1), date(2027, 6, 4)), sick=sick)
    s = slip(date(2027, 7, 1), t)
    assert "no_pay" not in earned(s)
    assert s["time"]["sick"]["left"] == "17.00" and s["time"]["sick"]["budget"] == "21.00"
    assert s["sums"]["sick"] == {"2027-03-01": "4"}


def test_g2_over_the_budget_in_the_first_service_year():
    t = time_in(date(2027, 7, 1), absence("krank", date(2027, 7, 1), date(2027, 7, 31)),
                sick=pt.SickIn(date(2027, 3, 1)))
    s = slip(date(2027, 8, 1), t)
    assert earned(s)["no_pay"] == D("-2161.30")
    assert amounts(s)["ded_ahv"] == D("240.55")
    check(s, "4538.70", "659.65", "3879.05", "780.75")
    assert ("Nichtberufsunfall-Deckung endet am 21.8.2027, wenn die Arbeitsunfähigkeit andauert – "
            "Abredeversicherung anbieten.") in s["warnings"]
    assert s["time"]["sick"]["left"] == "0.00" and s["time"]["sick"]["until"] == "2028-02-29"


def test_g3_sick_days_used_before_count_against_the_budget():
    feb = time_in(date(2027, 2, 1), absence("krank", date(2027, 2, 1), date(2027, 2, 28)),
                  sick=pt.SickIn(date(2023, 6, 1), used={date(2026, 6, 1): D(20)}))
    march = slip(date(2027, 3, 1), feb)
    check(march, "6700.00", "824.95", "5875.05", "977.25")
    assert march["sums"]["sick"] == {"2026-06-01": "28"}
    assert march["time"]["sick"]["left"] == "22.00" and march["time"]["sick"]["year"] == 4
    t = time_in(date(2027, 3, 1), absence("krank", date(2027, 3, 1), date(2027, 3, 31)),
                sick=pt.SickIn(date(2023, 6, 1), used={date(2026, 6, 1): D(48)}))
    s = slip(date(2027, 4, 1), t)
    assert earned(s)["no_pay"] == D("-1945.15")
    assert "Lohnfortzahlung 4. DJ erschöpft" in s["earnings"][1]["note"]
    check(s, "4754.85", "676.15", "4078.70", "800.40")
    assert any("endet am 22.4.2027" in w for w in s["warnings"])


def test_g4_a_new_service_year_brings_a_full_budget():
    t = time_in(date(2027, 4, 1), absence("krank", date(2027, 4, 5), date(2027, 4, 25)),
                sick=pt.SickIn(date(2020, 4, 20), used={date(2026, 4, 20): D(85)}))
    s = slip(date(2027, 5, 1), t)
    assert earned(s)["no_pay"] == D("-2010.00")
    check(s, "4690.00", "671.20", "4018.80", "794.50")
    assert s["time"]["sick"]["year"] == 8 and s["time"]["sick"]["left"] == "92.00"
    assert not any("Nichtberufsunfall" in w for w in s["warnings"])


def test_g5_half_sick_over_the_budget_without_nbu_warning():
    t = time_in(date(2027, 6, 1), absence("krank", date(2027, 6, 1), date(2027, 6, 30), "0.5"),
                sick=pt.SickIn(date(2027, 1, 1), used={date(2027, 1, 1): D(10)}))
    s = slip(date(2027, 7, 1), t)
    assert earned(s)["no_pay"] == D("-893.35")
    check(s, "5806.65", "756.60", "5050.05", "896.00")
    assert not any("Nichtberufsunfall" in w for w in s["warnings"])


# ═══ Unfall (§1.2) ═════════════════════════════════════════════════════════════════════════

CHILD = [pr.AllowanceIn("child", "Lea", date(2027, 1, 1), date(2027, 12, 31))]


def _accident(a, b, ev, minutes=2550):
    return absence("unfall", a, b, event_day=ev, weekly_minutes=minutes, event_wage=WAGE,
                   event_thirteenth=True, event_allowances=D(215))


def _g6(m, prev):
    a = _accident(date(2027, 1, 28), date(2027, 2, 14), date(2027, 1, 28))
    part = pt.AbsenceIn(a.id, a.art, a.start, a.end,
                        tuple(d for d in a.days if d.day.month == prev.month), a.event_day,
                        a.weekly_minutes, a.event_wage, a.event_thirteenth, a.event_allowances)
    return slip(m, time_in(prev, part, sick=pt.SickIn(date(2020, 1, 1))),
                allowances=[pr.AllowanceIn("child", "Lea", m, clock.month_end(m))])


def test_accident_rate():
    assert pt.accident_rate(WAGE, True, D(215), D(148200)) == (D("89680"), D("196.55"))
    assert pt.accident_rate(D(20000), True, D(0), D(148200))[0] == D(148200)


def test_g6a_accident_in_january():
    s = _g6(date(2027, 2, 1), date(2027, 1, 1))
    e = earned(s)
    assert (e["no_pay"], e["accident_allowance"]) == (D("-302.60"), D("196.55"))
    assert D(s["sums"]["ahv_base"]) == D("6397.40")
    check(s, "6808.95", "801.75", "6007.20", "949.70")


def test_g6b_accident_in_february_without_double_pay():
    s = _g6(date(2027, 3, 1), date(2027, 2, 1))
    e = earned(s)
    assert (e["no_pay"], e["accident_allowance"]) == (D("-3350.00"), D("2751.70"))
    check(s, "6316.70", "568.70", "5748.00", "672.70")
    assert D(s["sums"]["base_13"]) == D("3350.00")


def test_g17c_waiting_days_count_from_the_accident_day():
    t = time_in(date(2027, 3, 1), _accident(date(2027, 3, 8), date(2027, 3, 12), date(2027, 3, 6)))
    out = pt.apply(month(date(2027, 4, 1)), t)
    assert out.days[date(2027, 3, 8)].off == D("0.2") and out.days[date(2027, 3, 8)].allowance == 0
    assert out.days[date(2027, 3, 9)].allowance == 1 and date(2027, 3, 7) not in out.days


def test_accident_waiting_days_are_80_percent_even_in_the_karenz():
    t = time_in(date(2027, 3, 1), _accident(date(2027, 3, 2), date(2027, 3, 3), date(2027, 3, 2)),
                sick=pt.SickIn(date(2027, 3, 1)))
    out = pt.apply(month(date(2027, 4, 1)), t)
    assert out.days[date(2027, 3, 3)].off == D("0.2")


# ═══ Unbezahlt, Militär, Vaterschaft (§1.3, §1.4) ══════════════════════════════════════════

def test_g16_unpaid_leave():
    s = slip(date(2027, 5, 1), time_in(date(2027, 4, 1),
                                       absence("unbezahlt", date(2027, 4, 12), date(2027, 4, 18))))
    assert earned(s)["no_pay"] == D("-1546.15")                    # 42:30 h × 6700 × 12 ÷ 2210
    assert amounts(s)["ded_ahv"] == D("273.15")
    check(s, "5153.85", "706.65", "4447.20", "836.70")
    line = next(x for x in s["earnings"] if x["kind"] == "no_pay")
    assert line["note"] == "unbezahlter Urlaub 12.04.–18.04.2027 | 42:30 h × 36.3801"


def _no_pay(a: date, b: date):
    out = pt.apply(month(date(2027, 4, 1)), time_in(date(a.year, a.month, 1), absence("unbezahlt", a, b)))
    return sum((x.amount for x in out.earn if x.kind == "no_pay"), D(0))


def test_a4_unpaid_leave_deducts_the_missing_work_not_calendar_days():
    """Bug-Form: ein Freitag kostete 1/31 Monatslohn (216.15, Kalendertag), ein Wochenende ebenso
    viel wie ein Arbeitstag. Richtig: Sollminuten × Stundensatz ohne 13. – ein Wochenende kostet nichts."""
    assert _no_pay(date(2027, 3, 26), date(2027, 3, 26)) == D("-309.25")       # 8:30 h × 36.3801
    assert _no_pay(date(2027, 3, 27), date(2027, 3, 28)) == 0                   # Sa, So


def test_a4_a_whole_month_unpaid_is_exactly_the_monthly_wage_never_more():
    """März 2027 hat 23 Arbeitstage = 195:30 h × 36.3801 = 7112.30 – mehr als der Monatslohn.
    Ein ganzer Monat ist der Monatslohn; ein fast ganzer Monat nie mehr als er."""
    full = time_in(date(2027, 3, 1), absence("unbezahlt", date(2027, 3, 1), date(2027, 3, 31)))
    with pytest.raises(pr.Halt):                                   # nichts mehr auszuzahlen (§2)
        slip(date(2027, 4, 1), full)
    assert _no_pay(date(2027, 3, 1), date(2027, 3, 31)) == -WAGE
    assert _no_pay(date(2027, 3, 1), date(2027, 3, 30)) == -WAGE                # 22 Tage > Monatslohn
    assert _no_pay(date(2027, 3, 2), date(2027, 3, 31)) == -WAGE


@pytest.mark.parametrize("art", ["militaer", "vater"])
def test_g7_military_and_paternity_pay_full(art):
    sick = pt.SickIn(date(2020, 1, 1))
    s = slip(date(2027, 3, 1), time_in(date(2027, 2, 1),
                                       absence(art, date(2027, 2, 1), date(2027, 2, 19)), sick=sick))
    check(s, "6700.00", "824.95", "5875.05", "977.25")
    assert s["time"]["absences"][0]["eo"] and s["time"]["absences"][0]["days"] == "19.00"
    assert s["time"]["sick"]["left"] == s["time"]["sick"]["budget"]           # G17 h


# ═══ Überstunden und Überzeit (§1.5) ═══════════════════════════════════════════════════════

def payout(hours, day=date(2027, 1, 29)):
    return pt.PayoutIn(day, D(hours), WAGE, 2550, True)


def test_g8_overtime_always_with_the_surcharge():
    """Ausbezahlt wird immer mit 125 % – einen Ausschluss gibt es nicht (Runde 15.12.2026)."""
    s = slip(date(2027, 2, 1), time_in(date(2027, 1, 1), payouts=[payout(10)]))
    assert earned(s)["overtime"] == D("492.65") and "overtime_arg" not in earned(s)
    check(s, "7192.65", "862.60", "6330.05", "1022.00")


def test_g10_overtime_and_overtime_by_law_are_one_wage_kind():
    """Überstunden und Überzeit (ArG) sind EINE Lohnart zu 125 % – eine Trennung änderte keinen
    Franken (Inhaber 15.12.2026). Bug-Form: zwei Zeilen oder ein Satz ohne Zuschlag."""
    s = slip(date(2027, 2, 1), time_in(date(2027, 1, 1), payouts=[payout(20)]))
    lines = [ln for ln in s["earnings"] if ln["kind"].startswith("overtime")]
    assert [ln["kind"] for ln in lines] == ["overtime"]
    assert D(lines[0]["amount"]) == pt.payout_lines(payout(20))[0].amount
    assert pt.payout_lines(payout(20))[0].amount == pr.round5(2 * pt.payout_lines(payout(10))[0].amount)
    assert "overtime_arg" not in pr.WAGE_KINDS and "overtime_arg_hours" not in s["sums"]


def test_the_week_belongs_to_the_year_of_its_sunday():
    assert pt.overtime_weeks({date(2028, 1, 2): 50 * 60}) == {2028: 300}


# ═══ Pauschalspesen und Spesen (§1.6) ══════════════════════════════════════════════════════

APPROVED = RATES.model_copy(update={"expense_rules_approved_on": date(2026, 12, 1),
                                    "expense_rules_document_id": 1})


def flat_month(m, start=None, rates=APPROVED, **kw):
    first = m.replace(day=1)
    sec = pr.Section(start or first, clock.month_end(first), WAGE, 2550, True, flat=D(200),
                     flat_kind="small")
    return pr.calc(month(m, sections=[sec], rates=rates, bvg=BVG, **kw))


def test_g12_flat_expenses_with_rules():
    s = flat_month(date(2027, 1, 1))
    assert s["after_net"] == [{"kind": "flat_expenses", "word": "Pauschalspesen", "note": "",
                               "base": None, "rate": None, "amount": "200.00", "la": "13.2.1"}]
    assert D(s["net"]) == D("5875.05") and D(s["payout"]) == D("6075.05")


def test_g12b_flat_expenses_in_a_partial_month():
    s = flat_month(date(2027, 3, 1), start=date(2027, 3, 15))
    assert amounts(s, "after_net") == {"flat_expenses": D("109.70")}
    assert (D(s["gross"]), D(s["net"]), D(s["payout"]), employer(s)["total"]) == (
        D("3674.20"), D("3226.49"), D("3336.19"), D("530.35"))


def test_g13_flat_expenses_without_rules_halt():
    with pytest.raises(pr.Halt) as e:
        flat_month(date(2027, 3, 1), rates=RATES)
    assert e.value.sentence == ("Pauschalspesen ohne genehmigtes Spesenreglement im März 2027 – "
                                "Genehmigung an den Sätzen eintragen oder einen Vertrag ohne "
                                "Pauschale erfassen.")
    flat_month(date(2027, 3, 1))                                  # Gegenprobe: mit Reglement läuft er


def test_g14_flat_expenses_in_a_month_without_work():
    t = time_in(date(2027, 2, 1), absence("krank", date(2027, 2, 1), date(2027, 2, 28)),
                sick=pt.SickIn(date(2023, 6, 1)), prev_flat=D(200), prev_no_work=True)
    s = flat_month(date(2027, 3, 1), time=t)
    assert [(ln["amount"], ln["note"]) for ln in s["after_net"]] == [
        ("200.00", ""), ("-200.00", "Februar 2027 ohne Arbeit")]
    assert D(s["payout"]) == D("5875.05") and employer(s)["total"] == D("977.25")
    t.prev_flat = D(0)                                            # ohne Pauschale im Februar: nichts
    assert D(flat_month(date(2027, 3, 1), time=t)["payout"]) == D("6075.05")


def test_g15_expenses_after_net():
    hand = [pr.HandIn("expenses", D("86.40"), "Reise, 24.02.2027 (Dokument 100000123)", la="13.1.1")]
    s = slip(date(2027, 3, 1), hand=hand)
    assert s["after_net"][0]["la"] == "13.1.1"
    assert D(s["net"]) == D("5875.05") and D(s["payout"]) == D("5961.45")
    assert employer(s)["total"] == D("977.25")


# ═══ Familienzulage bei Ausfall (§1.7, berichtigt FamZV 10) ════════════════════════════════

def _allowance(m, start, prev_days):
    t = time_in(clock.prev_month(m), absence("unbezahlt", *prev_days), chain_start=start)
    return slip(m, t, allowances=[pr.AllowanceIn("child", "Lea", m, clock.month_end(m))])


@pytest.mark.parametrize("m, paid", [(date(2027, 3, 1), True), (date(2027, 5, 1), True),
                                     (date(2027, 6, 1), False)])
def test_g17d_family_allowance_month_of_start_plus_three(m, paid):
    prev = clock.prev_month(m)
    s = _allowance(m, date(2027, 2, 1), (clock.month_end(prev) - timedelta(days=4), clock.month_end(prev)))
    assert ("allowance_child" in earned(s)) is paid
    if not paid:
        assert ("Familienzulage für Lea: seit Februar 2027 an der Arbeit verhindert – Anspruch endet "
                "nach 3 Monaten (FamZV Art. 10). Bei Wiederaufnahme der Arbeit im Juni 2027: "
                "Nachzahlung von Hand.") in s["warnings"]


@pytest.mark.parametrize("m, paid", [(date(2027, 4, 1), True), (date(2027, 5, 1), False)])
def test_g17d2_counted_from_the_start_of_the_chain_not_from_the_lost_wage(m, paid):
    prev = clock.prev_month(m)
    s = _allowance(m, date(2027, 1, 15), (clock.month_end(prev) - timedelta(days=4), clock.month_end(prev)))
    assert ("allowance_child" in earned(s)) is paid


def test_family_allowance_runs_when_the_last_day_is_paid():
    """Gegenprobe: die Kette deckt den letzten Tag, aber mit Lohn (Militär) – die Zulage läuft."""
    t = time_in(date(2027, 5, 1), absence("militaer", date(2027, 5, 1), date(2027, 5, 31)),
                chain_start=date(2027, 1, 1))
    s = slip(date(2027, 6, 1), t, allowances=[pr.AllowanceIn("child", "Lea", date(2027, 6, 1),
                                                             date(2027, 6, 30))])
    assert "allowance_child" in earned(s)


# ═══ Halt-Fälle (§2) mit Gegenprobe ════════════════════════════════════════════════════════

@pytest.mark.parametrize("art, sentence", [
    ("mutter", "Mutterschaft im Februar 2027 ist im Lohn nicht gebaut.")])
def test_maternity_halts(art, sentence):
    with pytest.raises(pr.Halt) as e:
        slip(date(2027, 3, 1), time_in(date(2027, 2, 1),
                                       absence(art, date(2027, 2, 1), date(2027, 2, 10))))
    assert e.value.sentence == sentence


def test_relapse_halts_and_seven_days_do_not():
    with pytest.raises(pr.Halt) as e:
        slip(date(2027, 2, 1), time_in(date(2027, 1, 1), _accident(date(2027, 1, 20),
                                                                     date(2027, 1, 25),
                                                                     date(2027, 1, 2))))
    assert e.value.sentence == ("Unfall vom 2.1.2027, Absenz ab 20.1.2027: Rückfall oder Spätfolge – "
                                "im Lohn nicht gebaut.")
    slip(date(2027, 2, 1), time_in(date(2027, 1, 1), _accident(date(2027, 1, 20), date(2027, 1, 25),
                                                               date(2027, 1, 13))))


def test_accident_below_8_hours_halts():
    with pytest.raises(pr.Halt) as e:
        slip(date(2027, 2, 1), time_in(date(2027, 1, 1), _accident(
            date(2027, 1, 20), date(2027, 1, 25), date(2027, 1, 20), minutes=420)), minutes=420)
    assert e.value.sentence.startswith("Unfall bei weniger als 8 h je Woche")


def test_negative_payout_still_halts():
    t = time_in(date(2027, 4, 1), absence("unbezahlt", date(2027, 4, 1), date(2027, 4, 30)))
    with pytest.raises(pr.Halt) as e:
        slip(date(2027, 5, 1), t)
    assert e.value.sentence.startswith("Die Auszahlung wäre negativ, es fehlen CHF 312.40. Ausweg: ")


# ═══ Katalog und Zählung (§1.0, §1.10) ════════════════════════════════════════════════════

def test_catalog_after_2b():
    k = pr.WAGE_KINDS
    assert "sick_pay" not in k
    assert k["accident_allowance"].by_hand and k["accident_allowance"].sign == "±"
    assert (k["expenses"].la, k["flat_expenses"].la, k["flat_expenses"].rounded) == ("13.1", "13.2", True)
    assert pr.kinds_problem(k) is None


def test_g17b_weekend_between_two_absences_counts_once_per_day():
    """Die Zählung liest die Tage, die ``gather`` liefert – eine Absenz je Kalendertag."""
    t = time_in(date(2027, 3, 1),
                pt.AbsenceIn(1, "unbezahlt", date(2027, 3, 5), date(2027, 3, 7),
                             days(date(2027, 3, 5), date(2027, 3, 7))),
                pt.AbsenceIn(2, "unbezahlt", date(2027, 3, 8), date(2027, 3, 10),
                             days(date(2027, 3, 8), date(2027, 3, 10))))
    out = pt.apply(month(date(2027, 4, 1)), t)
    assert sum(d.off for d in out.days.values()) == 6


def test_the_time_block_has_no_amounts():
    t = time_in(date(2027, 4, 1), absence("unbezahlt", date(2027, 4, 12), date(2027, 4, 18)),
                balance=pt.Balance(date(2027, 4, 30), 750, 8925, 510))
    b = slip(date(2027, 5, 1), t)["time"]
    assert b["account"] == 750 and b["vacation_days"] == "17.5"
    assert b["absences"] == [{"art": "unbezahlt", "label": b["absences"][0]["label"],
                              "from": "2027-04-12", "to": "2027-04-18", "days": "7.00",
                              "unpaid": "7.00", "eo": False}]
