"""►►► **Lohn – was über das Jahr stimmen muss** (Soll ``d2a_soll.md`` §1.2 [C1], §1.5 [C4], §1.6a [P1], §1.8, §5.2 [L2];
``d2b_soll.md`` §1.3 [C2, C3]; ``d3_soll.md`` §1.5a, §1.7, §1.10). ◄◄◄ Ohne Datenbank, am Ende ein Lauf durch den Dienst."""

from datetime import date, datetime
from decimal import Decimal

import pytest

from app.core import clock as uhr
from app.domain import payroll as pr
from app.domain import payroll_time as pt
from app.domain.errors import Conflict
from app.schemas.timekeeping import ContractIn, EntryIn
from app.services import employment, payroll, payroll_final, staff_facts, time_book, time_entries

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


# ═══ C3 · Nie mehr als der verdiente Lohn des Monats ═══════════════════════════════════════════

MARCH = date(2027, 3, 1)


def _lost(*absences, **kw):
    out = pt.apply(month(date(2027, 4, 1)), time_in(MARCH, *absences, **kw))
    return [x.amount for x in out.earn if x.kind == "no_pay"]


def test_c3_unpaid_from_the_entry_costs_what_was_earned():
    """Eintritt 16.3. Bug-Form: der ganze Monatslohn als Deckel – −3'710.75 bei verdienten 3'458.05."""
    entry = date(2027, 3, 16)
    secs = [sec(entry, date(2027, 3, 31), WAGE)]
    assert _lost(absence("unbezahlt", entry, date(2027, 3, 31)), sections=secs) == [D("-3458.05")]
    # Ein bezahlter Tag bleibt: gerechnet nach Stunden, höchstens der verdiente Lohn.
    assert _lost(absence("unbezahlt", date(2027, 3, 17), date(2027, 3, 31)), sections=secs) == [D("-3401.55")]


def test_c3_sick_without_a_claim_and_unpaid_share_one_cap():
    """In der Karenz. Bug-Form: jede Zeile hatte ihren Deckel – zusammen −7'045.80."""
    sick = absence("krank", MARCH, date(2027, 3, 14), id=2)
    lost = _lost(absence("unbezahlt", date(2027, 3, 15), date(2027, 3, 31)), sick, sick=pt.SickIn(MARCH))
    assert lost == [D("-3674.20"), D("-3025.80")] and sum(lost) == -WAGE
    out = pt.apply(month(date(2027, 4, 1)), time_in(
        MARCH, absence("unbezahlt", date(2027, 3, 15), date(2027, 3, 31)), sick, sick=pt.SickIn(MARCH)))
    assert sum(x.base13 for x in out.earn) == -WAGE


def test_c3_two_lines_never_exceed_the_wage_by_their_rounding():
    """Je Zeile gerundet: 13 + 18 Tage wären 6'700.05, wenn beide aufrunden – der Deckel gilt auf den Rappen."""
    for n in range(1, 31):
        split = date(2027, 3, n)
        lost = _lost(absence("krank", MARCH, split), absence("krank", date(2027, 3, n + 1), date(2027, 3, 31), id=2),
                     sick=pt.SickIn(MARCH))
        assert -sum(lost) <= WAGE


def test_a_sum_of_days_on_the_half_rounds_up():
    """Bug-Form: 7 × (0.025 ÷ 7) ergab 0.02499…9 – 5 Rappen zu wenig."""
    parts = sum((D("0.025") / 7 for _ in range(7)), D(0))
    assert parts < D("0.025") and pr.round5(parts) == D("0.05") and pr.round5(D("0.0249")) == D("0.00")


# ═══ e · f · Quellensteuer am Austritt und mit weiterer Stelle ═════════════════════════════════

@pytest.mark.parametrize("periodic,other,paid13,period,days,own,more,want", [
    ("1000", "500", "416.67", (date(2027, 1, 1), date(2027, 3, 15)), 15, 40, 50, "9500.04"),     # Beispiel 2 (dort 9'500)
    ("3000", "0", "5750", (date(2027, 1, 1), date(2027, 12, 15)), 15, 100, 0, "12000.00"),       # Beispiel 6
    ("3000", "0", "3250", (date(2027, 4, 1), date(2027, 10, 15)), 15, 100, 0, "12000.00"),       # Beispiel 7
])
def test_f_the_thirteenth_at_an_exit_counts_for_a_year(periodic, other, paid13, period, days, own, more, want):
    """KS 45 Ziffer 6.6. Die Beispiele 3–5 zahlen den 13. halb- oder vierteljährlich – das tut unser Vertrag nicht."""
    assert pr._rate_income(D(periodic), D(other), days, D(own), more, thirteenth=D(paid13),
                           period=pr.period_days(*period)) == D(want)


def _steps(*starts):
    from tests.test_lohn_d2a_rechnung import tariff_file
    from app.domain import qst_tariff as qt
    return qt.parse(tariff_file(rows=[("A0N", a, "50", "5", r) for a, r in starts]))


def test_f_an_exit_on_the_rappen():
    """6'000, Austritt 15.6. Bug-Form: der 13. unverändert dazu – 8'750 statt 12'000."""
    q = pr.QstIn(_steps(("5951", "9.90"), ("8701", "12.90"), ("11951", "15.54")), "A0N", "SG")
    slips = []
    for mo in range(1, 7):
        kw = {}
        if mo == 6:
            a = date(2027, 6, 15)
            kw = dict(final=final(a, wage=D(6000), since=date(2027, 1, 1)), sections=[sec(date(2027, 6, 1), a, "6000.00")])
        slips.append(pr.calc(month(date(2027, mo, 1), wage="6000.00", qst=q, year=_year(slips), **kw)))
    assert slips[-1]["qst"]["income"] == "12000.00" and amounts(slips[-1])["ded_qst"] == D("893.55")


def test_f_the_thirteenth_in_december_with_a_second_job():
    """2'600 zu 50 %, anderswo 40 %. Bug-Form: nur der Monatslohn umgerechnet (7'280.00)."""
    q = pr.QstIn(_steps(("4651", "7.90"), ("7251", "11.40"), ("9351", "13.43")), "A0N", "SG", 40)
    slips = []
    for mo in range(1, 13):
        slips.append(pr.calc(month(date(2027, mo, 1), wage="2600.00", minutes=1275, qst=q, year=_year(slips))))
    assert slips[0]["qst"]["income"] == "4680.00" and slips[-1]["qst"]["income"] == "9360.00"


def _exit_10_june(*absences, **kw):
    first, a = date(2027, 6, 1), date(2027, 6, 10)
    q = pr.QstIn(_steps(("1", "1.00")), "A0N", "SG")
    t = time_in(date(2027, 5, 1), *absences, sections=[sec(date(2027, 5, 1), date(2027, 5, 31), "6000.00", 2550, False)], **kw)
    return pr.calc(month(first, sections=[sec(first, a, "6000.00", 2550, False)], qst=q, time=t,
                         final=final(a, wage=D(6000), thirteenth=False)))


def test_e_a_deduction_of_the_month_before_is_not_scaled():
    """Austritt 10.6., unbezahlt 24.–28.5. Bug-Form: alles × 3 – satzbestimmend 1'846.20."""
    may = days(date(2027, 5, 24), date(2027, 5, 28), wage=D(6000), thirteenth=False)
    s = _exit_10_june(pt.AbsenceIn(1, "unbezahlt", date(2027, 5, 24), date(2027, 5, 28), may))
    assert amounts(s, "earnings")["no_pay"] == D("-1384.60") and s["qst"]["income"] == "4615.40"


def test_e_one_line_over_both_months_scales_only_its_own_month():
    """Krank in der Karenz 27.5.–4.6.: eine Zeile, 5 Tage im Mai (−967.75) und 4 im Juni (−800.00 × 3)."""
    a = pt.AbsenceIn(1, "krank", date(2027, 5, 27), date(2027, 6, 4),
                     days(date(2027, 5, 27), date(2027, 6, 4), wage=D(6000), thirteenth=False))
    s = _exit_10_june(a, sick=pt.SickIn(date(2027, 5, 1)))
    assert amounts(s, "earnings")["no_pay"] == D("-1767.75")
    assert D(s["qst"]["income"]) == 6000 - 2400 - D("967.75")


def test_e_the_accident_allowance_is_split_the_same_way():
    a = pt.AbsenceIn(1, "unfall", date(2027, 5, 28), date(2027, 6, 2),
                     days(date(2027, 5, 28), date(2027, 6, 2), wage=D(6000), thirteenth=False),
                     date(2027, 5, 28), 2550, D(6000))
    s = _exit_10_june(a)
    # 29./30.5. Wartetage, 31.5. und 1./2.6. Taggeld 72'000 ÷ 365 × 80 % = 157.80.
    got = amounts(s, "earnings")
    assert (got["no_pay"], got["accident_allowance"]) == (D("-670.95"), D("473.40"))
    may_off, may_paid = D("270.95"), D("157.80")          # 1.4 × 6'000 ÷ 31
    assert D(s["qst"]["income"]) == (2000 - 400 + D("315.60")) * 3 - may_off + may_paid


# ═══ a · d · g · Die Zeit im Austrittsmonat und der Wiedereintritt, durch den Dienst ═══════════

def _entry(db, admin, anna, **kw):
    time_entries.record(db, admin, anna, EntryIn(**kw))
    db.flush()


def _leave(db, admin, anna, day, until):
    staff_facts.write(db, admin, anna, kind="notice", valid_from=day,
                      value={"by": "fixed_end", "requested_exit": until.isoformat()})
    db.flush()


def _at(clock, *d):  # noqa: F811
    clock["t"] = datetime(2027, *d, 9, tzinfo=uhr.ZONE)


def _earned(pm):
    assert not pm.halts, pm.halts
    return amounts(pm.slip, "earnings")


def test_a_an_exit_in_january_reads_january(db, office, clock):  # noqa: F811
    """Bug-Form: vor der Übernahme gab es keine Zeit, also auch keine von Januar selbst – nichts entfiel."""
    company, admin, anna = office
    _at(clock, 1, 20)
    _leave(db, admin, anna, date(2027, 1, 20), date(2027, 1, 31))
    _entry(db, admin, anna, kind="absence", art="unbezahlt", day=date(2027, 1, 11), until=date(2027, 1, 15))
    _entry(db, admin, anna, kind="booking", art="transfer", day=date(2027, 1, 18), minutes=60000, note="x")
    _entry(db, admin, anna, kind="booking", art="payout", day=date(2027, 1, 20), minutes=-600, note="x")
    got = _earned(payroll.compute(db, anna, company.object_id, date(2027, 1, 1)))
    assert got["no_pay"] == D("-1546.15")
    pm = payroll.compute(db, anna, company.object_id, date(2027, 1, 1))
    assert [ln["amount"] for ln in pm.slip["earnings"] if ln["kind"] == "overtime"][0] == "492.65"
    assert pm.slip["time"]["absences"][0]["from"] == "2027-01-11" and pt.time_lines(pm.slip["time"])


def test_a_an_ordinary_january_reads_no_time(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _at(clock, 1, 20)
    _entry(db, admin, anna, kind="absence", art="unbezahlt", day=date(2027, 1, 11), until=date(2027, 1, 15))
    pm = payroll.compute(db, anna, company.object_id, date(2027, 1, 1))
    assert "no_pay" not in _earned(pm) and pm.slip["time"] is None


def _until_february(db, admin, company, clock):  # noqa: F811
    _release(db, admin, company)
    _at(clock, 2, 12)
    _release(db, admin, company, date(2027, 2, 1))


def test_d_an_accident_in_the_month_of_the_exit(db, office, clock):  # noqa: F811
    """Bug-Form: ohne den Unfalltag galten 0 Wochenstunden – Halt «weniger als 8 h je Woche»."""
    company, admin, anna = office
    _until_february(db, admin, company, clock)
    _at(clock, 3, 8)
    _entry(db, admin, anna, kind="absence", art="unfall", day=date(2027, 3, 5), until=date(2027, 3, 25),
           event_day=date(2027, 3, 5))
    _leave(db, admin, anna, date(2027, 3, 8), date(2027, 3, 25))
    got = _earned(payroll.compute(db, anna, company.object_id, date(2027, 3, 1)))
    # 2 Wartetage × 20 % + 18 Tage; 6'700 × 13 ÷ 365 × 80 % = 190.90 je Tag.
    assert (got["no_pay"], got["accident_allowance"]) == (D("-3976.75"), D("3436.20"))


def test_d_an_accident_over_the_month_change_and_the_exit(db, office, clock):  # noqa: F811
    """Unfall 25.2., Austritt 25.3.: Wartetage 26./27.2., Taggeld 28.2.–25.3. = 26 Tage, jeder genau einmal."""
    company, admin, anna = office
    _until_february(db, admin, company, clock)
    _at(clock, 3, 1)
    _entry(db, admin, anna, kind="absence", art="unfall", day=date(2027, 2, 25), until=date(2027, 3, 25),
           event_day=date(2027, 2, 25))
    _leave(db, admin, anna, date(2027, 3, 1), date(2027, 3, 25))
    got = _earned(payroll.compute(db, anna, company.object_id, date(2027, 3, 1)))
    assert (got["no_pay"], got["accident_allowance"]) == (D("-5738.25"), D("4963.40"))


def _again(day):
    return ContractIn(valid_from=day, weekly_minutes=2550, workdays=[0, 1, 2, 3, 4], monthly_wage=WAGE,
                      function="Schlosser", service_from=day)


def test_g_a_reentry_starts_with_the_next_month_and_never_pays_the_old_one_twice(db, office, clock):  # noqa: F811
    """Austritt 10.2. Bug-Form: ein Vertrag ab 22.2. ging durch, 22.–28.2. zahlte niemand; und der März zog die
    unbezahlten Tage und zahlte die Stunden vom Februar ein zweites Mal."""
    company, admin, anna = office
    _release(db, admin, company)
    _at(clock, 2, 8)
    _entry(db, admin, anna, kind="absence", art="unbezahlt", day=date(2027, 2, 1), until=date(2027, 2, 3))
    _leave(db, admin, anna, date(2027, 2, 8), date(2027, 2, 10))
    with pytest.raises(Conflict) as e:
        employment.add_contract(db, admin, anna, _again(date(2027, 2, 22)))
    assert e.value.field == "valid_from" and "frühestens ab dem 01.03.2027" in e.value.detail
    employment.add_contract(db, admin, anna, _again(date(2027, 3, 1)))
    db.flush()
    _at(clock, 2, 11)
    assert _earned(payroll.compute(db, anna, company.object_id, date(2027, 2, 1)))["no_pay"] == D("-927.70")
    _release(db, admin, company, date(2027, 2, 1))
    _at(clock, 3, 10)
    assert _earned(payroll.compute(db, anna, company.object_id, date(2027, 3, 1))) == {"wage": WAGE}


def test_f_the_thirteenth_runs_from_the_first_paid_day_not_from_the_service_years(db, office, clock):  # noqa: F811
    """Wiedereintritt 1.3. mit angerechneten Dienstjahren, Austritt 31.3.: der 13. gilt für März (30 Tage). Bug-Form:
    ab ``service_from`` – die Steuer rechnete ihn auf 90 statt 30 Tage um."""
    company, admin, anna = office
    _release(db, admin, company)
    _at(clock, 2, 8)
    _leave(db, admin, anna, date(2027, 2, 8), date(2027, 2, 10))
    c = _again(date(2027, 3, 1)).model_copy(update={"service_from": date(2027, 1, 1)})
    employment.add_contract(db, admin, anna, c)
    _at(clock, 3, 10)
    _leave(db, admin, anna, date(2027, 3, 10), date(2027, 3, 31))
    book = time_book.load(db, anna)
    leave = payroll_final.leave_in(db, anna, book, None, company.object_id, date(2027, 3, 1))
    assert payroll_final.final_in(book, leave).since == date(2027, 3, 1)
