"""►►► **Lohn – was über das Jahr stimmen muss** (Soll ``d2a_soll.md`` §1.2 [C1], §1.5 [C4], §1.6a [P1], §1.8, §5.2 [L2];
``d2b_soll.md`` §1.3 [C2]). ◄◄◄ Ohne Datenbank, am Ende ein Lauf durch den Dienst."""

from datetime import date
from decimal import Decimal

import pytest

from app.core import clock as uhr
from app.domain import payroll as pr
from app.domain import payroll_time as pt
from app.services import payroll, staff_facts

from tests.test_lohn_d2a import _release, clock, office  # noqa: F401  (Fixtures)
from tests.test_lohn_d2a_rechnung import _qst, amounts, employer, month, sec
from tests.test_lohn_d2b_rechnung import BVG, WAGE, absence, days, time_in
from tests.test_lohn_d3_rechnung import final

D = Decimal


def _year(slips) -> pr.Year:
    y = pr.Year()
    for s in slips:
        y.add(s["sums"])
    return y


def _past(slips, amount):
    """Die schon abgerechneten Monate, ``amount(Monat)`` nach dem Stand von heute."""
    return [pr.BvgMonth(date.fromisoformat(s["month"]), s["sums"]["days"], amount(date.fromisoformat(s["month"])))
            for s in slips]


def _add(slips, mo, amount, **kw):
    """Der Monat ``mo`` nach den Abrechnungen davor – ``amount`` ist die PK-Angabe, wie sie heute steht."""
    m = date(2027, mo, 1)
    slips.append(pr.calc(month(m, bvg=amount(m), bvg_past=_past(slips, amount), year=_year(slips), **kw)))
    return slips[-1]


def _pk(s):
    return [(ln["note"], D(ln["amount"])) for ln in s["deductions"] if ln["kind"] == "ded_bvg"]


# ═══ P1 · Pensionskasse über das Jahr ══════════════════════════════════════════════════════════

def test_p1_a_late_amount_is_caught_up_for_every_month_of_the_year():
    """Bug-Form: der April zog nur 312.40 ab, Januar–März blieben still für immer offen."""
    slips = []
    for mo in (1, 2, 3):
        assert _pk(_add(slips, mo, lambda m: None)) == []
    april = _add(slips, 4, lambda m: BVG)
    assert _pk(april) == [("", D("312.40")), ("Nachtrag Januar–März", D("937.20"))]
    assert employer(april)["bvg"] == D("1472.60")
    assert _pk(_add(slips, 5, lambda m: BVG)) == [("", D("312.40"))]            # nur einmal
    # Ab 1.3. war der Betrag kleiner: die Person bekommt zurück.
    june = _add(slips, 6, lambda m: BVG if m.month < 3 else (D("300.00"), D("350.00")))
    assert _pk(june) == [("", D("300.00")), ("Nachtrag März–Mai", D("-37.20"))]
    assert employer(june)["bvg"] == D("295.55")
    # Invariante: übers Jahr ist abgezogen, was die Angabe je Monat sagt.
    assert sum(a for s in slips for _, a in _pk(s)) == 2 * D("312.40") + 4 * D("300.00")
    assert sum(employer(s)["bvg"] for s in slips) == 2 * D("368.15") + 4 * D("350.00")
    assert sum(_year(slips).bvg_ee.values()) == sum(a for s in slips for _, a in _pk(s))


def test_p1_a_partial_month_is_caught_up_by_its_days():
    slips = [pr.calc(month(date(2027, 1, 1), start=date(2027, 1, 15)))]
    assert _pk(_add(slips, 2, lambda m: BVG))[1] == ("Nachtrag Januar", D("166.61"))


def test_p1_months_with_a_gap_are_named_one_by_one():
    slips = []
    for mo in (1, 2, 3):
        _add(slips, mo, lambda m: BVG)
    s = _add(slips, 4, lambda m: BVG if m.month in (2, 4) else (D("310.00"), D("368.15")))
    assert _pk(s)[1] == ("Nachtrag Januar, März", D("-4.80"))


def test_p1_only_the_share_of_the_firm_changes():
    """Kein Abzug von 0.00 auf dem Papier, aber die Firma trägt den Unterschied."""
    slips = [pr.calc(month(bvg=BVG))]
    s = _add(slips, 2, lambda m: (D("312.40"), D("400.00")))
    assert _pk(s) == [("", D("312.40"))] and employer(s)["bvg"] == D("431.85")


# ═══ C1 · Der 13. verfällt nicht ═══════════════════════════════════════════════════════════════

def test_c1_the_thirteenth_earned_before_the_change_is_paid_in_december():
    """Bug-Form: nur wer im Dezember einen Vertrag mit 13. hat, bekam ihn – 3'350.00 fielen still weg."""
    slips = []
    for mo in range(1, 13):
        slips.append(pr.calc(month(date(2027, mo, 1), thirteenth=mo < 7, year=_year(slips))))
    line = next(x for x in slips[-1]["earnings"] if x["kind"] == "thirteenth")
    assert (line["amount"], line["note"]) == ("3350.00", "40200.00 ÷ 12")


def test_c1_the_thirteenth_paid_at_an_exit_is_not_paid_again_in_december():
    """Austritt 31.3., Wiedereintritt 1.7. Bug-Form: der Dezember zahlte Januar–März ein zweites Mal (5'025.00)."""
    slips = []
    for mo in (1, 2, 3, 7, 8, 9, 10, 11, 12):
        last = final(date(2027, 3, 31), since=date(2027, 1, 1)) if mo == 3 else None
        slips.append(pr.calc(month(date(2027, mo, 1), final=last, year=_year(slips))))
    assert amounts(slips[2], "earnings")["thirteenth"] == D("1675.00")
    assert amounts(slips[-1], "earnings")["thirteenth"] == D("3350.00")


# ═══ C2 · Unbezahlt je Kalendermonat ═══════════════════════════════════════════════════════════

def _unpaid(m, *spans, **kw):
    t = time_in(uhr.prev_month(m), *[absence("unbezahlt", a, b, id=i) for i, (a, b) in enumerate(spans, 1)])
    return [(x.note, x.amount) for x in pt.apply(month(m, **kw), t).earn if x.kind == "no_pay"]


def test_c2_two_entries_in_one_month_never_cost_more_than_the_monthly_wage():
    """Bug-Form: der Deckel galt je Eintrag – zusammen −7'112.30."""
    [(note, amount)] = _unpaid(date(2027, 4, 1), (date(2027, 3, 1), date(2027, 3, 15)),
                               (date(2027, 3, 16), date(2027, 3, 31)))
    assert amount == -WAGE and "01.03.–31.03.2027" in note
    [(note, amount)] = _unpaid(date(2027, 4, 1), (date(2027, 3, 1), date(2027, 3, 5)),
                               (date(2027, 3, 15), date(2027, 3, 19)))
    assert "01.03.–05.03.2027, 15.03.–19.03.2027 | 85:00 h" in note
    assert amount == -pr.round5(D(85) * pr.hourly(WAGE, 2550, False))


def test_c2_one_entry_over_two_months_costs_both_in_the_final_slip():
    """Schlussabrechnung per 30.6., unbezahlt 1.5.–30.6. Bug-Form: EIN Monatslohn für zwei Monate."""
    rows = _unpaid(date(2027, 6, 1), (date(2027, 5, 1), date(2027, 6, 30)))
    assert [a for _, a in rows] == [-WAGE, -WAGE]


def test_c2_in_the_month_of_the_exit_the_cap_is_the_wage_until_the_exit():
    m, a = date(2027, 6, 1), date(2027, 6, 20)
    [(_, amount)] = _unpaid(m, (m, a), sections=[sec(m, a, WAGE)])
    assert amount == D("-4466.65")
    # Die Tage davor ganz im Vormonat rechnen wie bisher.
    assert pt._employed(month(m, sections=[sec(m, a, WAGE)]), date(2027, 5, 1)) == (31, D(0))


def test_c2_the_thirteenth_sinks_with_the_capped_amount():
    out = pt.apply(month(date(2027, 4, 1)), time_in(date(2027, 3, 1), pt.AbsenceIn(
        1, "unbezahlt", date(2027, 3, 1), date(2027, 3, 31), days(date(2027, 3, 1), date(2027, 3, 30)))))
    [line] = [x for x in out.earn if x.kind == "no_pay"]
    assert line.base13 == line.amount == -WAGE


# ═══ C4 · Ein Monat hat höchstens 30 Tage ══════════════════════════════════════════════════════

def test_c4_a_change_of_contract_on_the_31st_keeps_30_days():
    """Bug-Form: 30 + 1 = 31 Beschäftigungstage, der Höchstlohn stieg um einen Tag."""
    s = pr.calc(month(sections=[sec(date(2027, 1, 1), date(2027, 1, 30), WAGE),
                                sec(date(2027, 1, 31), date(2027, 1, 31), "7000.00")]))
    assert s["sums"]["days"] == 30 and s["cum"]["alv_ceiling"] == "12350.00"


# ═══ L2 · Der Ausweg aus der negativen Auszahlung ══════════════════════════════════════════════

def test_l2_the_way_out_of_the_sentence_works():
    """Der Satz nennt Betrag, Zeile und Vorzeichen – und genau diese Zeile löst den Halt."""
    m = date(2027, 4, 1)
    t = time_in(date(2027, 3, 1), absence("unbezahlt", date(2027, 3, 1), date(2027, 3, 31)))
    with pytest.raises(pr.Halt) as e:
        pr.calc(month(m, time=t, bvg=BVG))
    assert "«Vorschuss / Rückzahlung» mit +312.40" in e.value.sentence
    s = pr.calc(month(m, time=t, bvg=BVG, hand=[pr.HandIn("advance", D("312.40"), "PK April, schuldet die Person")]))
    assert s["payout"] == "0.00"


# ═══ R2 · R3b · Quellensteuer ══════════════════════════════════════════════════════════════════

def test_r2_the_examples_of_the_circular():
    """KS 45 Ziffer 6.6, Beispiele 1 und 2 (periodischer Teil)."""
    assert pr._rate_income(D(3500), D(1000) + D(5000), 16, D(100), 0) == D("12562.50")
    assert pr._rate_income(D(2000), D(0), 15, D(40), 50) == D("9000.00")
    assert pr._rate_income(D(2000), D(500), 15, D(40), 50) == D("9500.00")


@pytest.mark.parametrize("kind", ["overtime", "holiday_pay", "time_debit"])
def test_r2_overtime_and_holidays_are_named_as_aperiodic(kind):
    """Bug-Form: «P» – im Austrittsmonat auf 30 Tage hochgerechnet, der Satz zu hoch."""
    assert pr.WAGE_KINDS[kind].qst == "A"


def test_r3b_the_total_degree_may_exceed_100_percent():
    """FAQ zu KS 45, Ziffer 7.3.2. Bug-Form: bei 100 % gekappt (5'200.00)."""
    s = pr.calc(month(wage="2600.00", minutes=1275, qst=_qst(other=70)))
    assert s["qst"]["income"] == "6240.00" and s["qst"]["total_pct"] == "120.0"


# ═══ Durch den Dienst ══════════════════════════════════════════════════════════════════════════

def test_p1_the_service_reads_the_released_months_and_the_facts_of_today(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _release(db, admin, company)
    clock["t"] = clock["t"].replace(month=2, day=12)
    staff_facts.write(db, admin, anna, kind="bvg", valid_from=date(2027, 1, 1),
                      value={"employee": "312.40", "employer": "368.15", "provisional": False})
    db.flush()
    pm = payroll.compute(db, anna, company.object_id, date(2027, 2, 1))
    assert pm.halts == []
    assert _pk(pm.slip) == [("", D("312.40")), ("Nachtrag Januar", D("312.40"))]
    assert pm.slip["sums"]["bvg_ee"] == {"2027-01": "312.40", "2027-02": "312.40"}
