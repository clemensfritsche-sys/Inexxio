"""Lohn 3 · der Austrittstag A auf den Tag genau – rein (Soll ``payroll_cases/d3_recht.md`` §10, R1–R27).

Jeder Fall ist das Soll für ``domain/leaving.compute``. Absenzen decken ihre Kalendertage wie ein
Eintrag der Zeiterfassung (``day`` bis ``until``); Arbeitstage Mo–Fr.
"""

from datetime import date, timedelta

import pytest

from app.domain import leaving as lv

D = date


def _days(*spans):
    out = {}
    for art, a, b, *full in spans:
        d = a
        while d <= b:
            out[d] = lv.Day(art, full[0] if full else True)
            d += timedelta(days=1)
    return out


def _calc(by, received, *, start, probation=0, spans=(), requested=None,
          immediate=False, births=(), male=False, written=True):
    inp = lv.Inputs(lv.Employment(start, probation, written=written), _days(*spans),
                    lambda d: d.weekday() < 5, tuple(births), male)
    return lv.compute(inp, lv.Notice(by, received, immediate, requested))


TAKEN = D(2027, 3, 1)


@pytest.mark.parametrize("case,kw,exit_", [
    ("R1", dict(by="company", received=D(2027, 5, 20), probation=3), D(2027, 5, 27)),
    ("R2", dict(by="company", received=D(2027, 6, 3), probation=3,
                spans=[("krank", D(2027, 5, 10), D(2027, 5, 14))]), D(2027, 6, 10)),
    ("R3", dict(by="company", received=D(2027, 6, 3), probation=3,
                spans=[("krank", D(2027, 5, 10), D(2027, 5, 14)),
                       ("krank", D(2027, 6, 1), D(2027, 6, 4))]), D(2027, 6, 10)),
    ("R4", dict(by="company", received=D(2027, 6, 14), probation=1), D(2027, 7, 31)),
    ("R5", dict(by="company", received=D(2028, 4, 10), probation=1), D(2028, 6, 30)),
])
def test_probation_and_service_years(case, kw, exit_):
    assert _calc(start=TAKEN, **kw).day == exit_, case


def test_without_the_signed_contract_the_probation_is_one_month():
    """OR 335b Abs. 2: 3 Monate gelten nur schriftlich – ohne unterschriebenen Vertrag 1 Monat, mit
    Hinweis. Zugang am 20.5. liegt dann nach der Probezeit: 1. Dienstjahr, 1 Monat auf Monatsende."""
    e = _calc("company", D(2027, 5, 20), start=TAKEN, probation=3, written=False)
    assert e.day == D(2027, 6, 30) and not e.probation
    assert any("OR 335b Abs. 2" in h for h in e.hints)
    early = _calc("company", D(2027, 3, 10), start=TAKEN, probation=3, written=False)
    assert early.day == D(2027, 3, 17) and early.probation        # im ersten Monat: 7 Tage
    late = _calc("company", D(2028, 5, 20), start=TAKEN, probation=3, written=False)
    assert not any("OR 335b Abs. 2" in h for h in late.hints)     # längst vorbei: kein Hinweis


def test_r2_without_the_extension_it_would_be_july():
    """Bug-Form: Probezeit ohne Verlängerung → der Zugang am 3.6. läge danach, A = 31.7."""
    assert _calc("company", D(2027, 6, 3), start=TAKEN, probation=3).day == D(2027, 7, 31)


def test_r3_probation_end_is_extended_step_by_step():
    inp = lv.Inputs(lv.Employment(TAKEN, 3), _days(("krank", D(2027, 5, 10), D(2027, 5, 14)),
                                                  ("krank", D(2027, 6, 1), D(2027, 6, 4))),
                    lambda d: d.weekday() < 5)
    assert lv.probation_end(inp) == D(2027, 6, 9)


def test_a_part_day_does_not_extend_the_probation():
    inp = lv.Inputs(lv.Employment(TAKEN, 3), _days(("krank", D(2027, 5, 10), D(2027, 5, 14), False)),
                    lambda d: d.weekday() < 5)
    assert lv.probation_end(inp) == D(2027, 5, 31)


@pytest.mark.parametrize("case,start,by,received,exit_", [
    ("R6", D(2017, 9, 1), "employee", D(2027, 2, 15), D(2027, 5, 31)),
    ("R7a", D(2018, 9, 1), "company", D(2027, 8, 31), D(2027, 10, 31)),
    ("R7b", D(2018, 9, 1), "company", D(2027, 9, 1), D(2027, 12, 31)),
])
def test_notice_by_service_year_on_the_day_received(case, start, by, received, exit_):
    assert _calc(by, received, start=start).day == exit_, case


SICK_OCT = ("krank", D(2027, 10, 1), D(2027, 11, 15))


def test_r8_notice_while_sick_is_void():
    e = _calc("company", D(2027, 10, 20), start=TAKEN, probation=1, spans=[SICK_OCT])
    assert e.day is None and e.earliest == D(2027, 10, 31)
    assert e.void == ("Die Kündigung vom 20.10.2027 wäre nichtig: Sperrfrist wegen Krankheit vom "
                      "1.10.2027 bis 30.10.2027 (OR 336c). Frühestens am 31.10.2027 neu kündigen.")


def test_r9_given_again_still_sick():
    e = _calc("company", D(2027, 11, 2), start=TAKEN, probation=1, spans=[SICK_OCT])
    assert e.void is None and e.day == D(2027, 12, 31)


def test_r10_part_day_sick_counts_like_whole():
    e = _calc("company", D(2027, 10, 20), start=TAKEN, probation=1,
              spans=[("krank", D(2027, 10, 1), D(2027, 11, 15), False)])
    assert e.earliest == D(2027, 10, 31)


TAKEOVER5 = D(2022, 5, 1)


@pytest.mark.parametrize("case,spans,exit_,f", [
    ("R11", [("krank", D(2027, 4, 19), D(2027, 4, 28))], D(2027, 5, 31), D(2027, 5, 10)),
    ("R12", [("krank", D(2027, 2, 26), D(2027, 3, 12))], D(2027, 5, 31), D(2027, 5, 12)),
    ("R13", [("krank", D(2027, 4, 19), D(2027, 4, 28)), ("krank", D(2027, 5, 17), D(2027, 5, 21))],
     D(2027, 5, 31), D(2027, 5, 10)),
])
def test_sickness_during_the_notice(case, spans, exit_, f):
    e = _calc("company", D(2027, 2, 25), start=TAKEOVER5, spans=spans)
    assert e.day == exit_, case
    assert any(s.day == f for s in e.steps), (case, [(s.day, s.text) for s in e.steps])


def test_r14_service_year_changes_during_the_sickness():
    e = _calc("company", D(2027, 12, 20), start=TAKEN, probation=1,
              spans=[("krank", D(2028, 1, 15), D(2028, 3, 31))])
    assert e.day == D(2028, 4, 30)
    assert any(s.day == D(2028, 4, 1) for s in e.steps)


def test_r15_the_person_may_resign_while_sick():
    e = _calc("employee", D(2027, 10, 20), start=TAKEN, probation=1, spans=[SICK_OCT])
    assert e.void is None and e.day == D(2027, 11, 30)


SERVICE = ("militaer", D(2027, 9, 6), D(2027, 9, 24))


def test_r16_service_protects_28_days_before_and_after():
    e = _calc("company", D(2027, 8, 16), start=TAKEOVER5, spans=[SERVICE])
    assert e.earliest == D(2027, 10, 23) and "vom 9.8.2027 bis 22.10.2027" in e.void


def test_r17_service_during_the_notice():
    e = _calc("company", D(2027, 7, 30), start=TAKEOVER5, spans=[SERVICE])
    assert e.day == D(2027, 12, 31) and any(s.day == D(2027, 12, 14) for s in e.steps)


def test_r18_short_service_blocks_only_its_days():
    e = _calc("company", D(2027, 7, 30), start=TAKEOVER5,
              spans=[("militaer", D(2027, 9, 13), D(2027, 9, 15))])
    assert e.day == D(2027, 10, 31) and any(s.day == D(2027, 10, 3) for s in e.steps)


@pytest.mark.parametrize("received,void", [(D(2027, 10, 1), True), (D(2027, 10, 5), False)])
def test_r19_maternity(received, void):
    e = _calc("company", received, start=D(2020, 1, 1),
              spans=[("mutter", D(2027, 6, 14), D(2027, 9, 19))])
    assert (e.void is not None) is void
    if void:
        assert e.earliest == D(2027, 10, 5)


def test_r20_paternity_extends_without_end_date():
    e = _calc("company", D(2027, 6, 10), start=TAKEN, probation=1, births=[D(2027, 5, 2)], male=True)
    assert e.day == D(2027, 8, 13) and lv.HINTS["father"] in e.hints
    # Bug-Form: Vaterschaft ohne Kind bzw. bei der Mutter verlängert nicht.
    assert _calc("company", D(2027, 6, 10), start=TAKEN, probation=1, births=[D(2027, 5, 2)]).day \
        == D(2027, 7, 31)


def test_paternity_days_taken_shorten_the_extension():
    e = _calc("company", D(2027, 6, 10), start=TAKEN, probation=1, births=[D(2027, 5, 2)], male=True,
              spans=[("vater", D(2027, 5, 3), D(2027, 5, 7))])
    assert e.day == D(2027, 8, 6)


def test_r21_too_early_is_read_as_the_earliest():
    e = _calc("employee", D(2027, 6, 20), start=D(2025, 3, 1), requested=D(2027, 7, 31))
    assert e.day == D(2027, 8, 31)
    assert e.too_early == "Die Kündigung auf den 31.7.2027 ist zu früh – sie gilt auf den 31.8.2027."


def test_r22_a_later_date_holds():
    assert _calc("employee", D(2027, 6, 20), start=D(2025, 3, 1),
                 requested=D(2027, 12, 31)).day == D(2027, 12, 31)


def test_a_later_day_goes_to_its_month_end_and_the_window_stays_n_months():
    """§1.3 Schritt 5: T nach E, kein Monatsende → das Monatsende ab T; eine Krankheit vor dem
    (verschobenen) Fenster verlängert nicht."""
    e = _calc("company", D(2027, 6, 20), start=D(2025, 3, 1), requested=D(2027, 11, 15),
              spans=[("krank", D(2027, 9, 1), D(2027, 9, 10))])
    assert e.day == D(2027, 11, 30)


def test_r23_fixed_end_ignores_sickness():
    e = _calc("fixed_end", D(2027, 9, 1), start=TAKEN, requested=D(2027, 9, 30),
              spans=[("krank", D(2027, 9, 15), D(2027, 10, 20))])
    assert e.day == D(2027, 9, 30)


@pytest.mark.parametrize("case,start,died", [
    ("R24", D(2015, 6, 1), D(2027, 3, 12)), ("R25", TAKEN, D(2027, 9, 10)),
])
def test_r24_r25_death(case, start, died):
    assert _calc("death", died, start=start, requested=died).day == died, case


def test_r27_immediate_ignores_bans():
    e = _calc("company", D(2027, 6, 14), start=D(2025, 3, 1), immediate=True,
              spans=[("krank", D(2027, 6, 1), D(2027, 6, 30))])
    assert e.day == D(2027, 6, 14) and "OR 337c" in e.hints[0]


def test_r28_mutual_while_sick():
    e = _calc("mutual", D(2027, 8, 10), start=D(2025, 3, 1), requested=D(2027, 8, 31),
              spans=[("krank", D(2027, 8, 20), D(2027, 9, 15))])
    assert e.day == D(2027, 8, 31)


def test_each_absence_is_its_own_cause_never_bridged():
    """Gegenrechnung 15.12.2026: jede eigene Absenz (Wurzel) ist eine neue Verhinderung – Fr und Mo
    sind zwei Ketten, nie über das Wochenende verbunden; eine Absenz über mehrere Tage ist eine."""
    days = {D(2027, 4, 16): lv.Day("krank", root=1), D(2027, 4, 19): lv.Day("krank", root=2),
            D(2027, 4, 20): lv.Day("krank", root=2)}
    inp = lv.Inputs(lv.Employment(TAKEN), days, lambda d: d.weekday() < 5)
    assert lv.chains(inp, lv.SICK) == [(D(2027, 4, 16), D(2027, 4, 16)), (D(2027, 4, 19), D(2027, 4, 20))]
    assert lv.close_chains(inp) == [(D(2027, 4, 16), D(2027, 4, 19))]


def test_a_new_cause_restarts_the_ban_and_makes_the_notice_void():
    """Bug-Form «Ketten verbunden»: im 1. Dienstjahr 30 Tage. Krank 1.–30.4. (Wurzel 1), neu krank ab
    Mo 3.5. (Wurzel 2) → der Zugang am 4.5. liegt in der neuen Sperrfrist – nichtig, mit Warnung."""
    days = {}
    for i in range(30):
        days[D(2027, 4, 1) + timedelta(days=i)] = lv.Day("krank", root=1)
    for i in range(5):
        days[D(2027, 5, 3) + timedelta(days=i)] = lv.Day("krank", root=2)
    inp = lv.Inputs(lv.Employment(D(2027, 1, 4), 1), days, lambda d: d.weekday() < 5)
    e = lv.compute(inp, lv.Notice("company", D(2027, 5, 4)))
    assert e.day is None and e.earliest == D(2027, 5, 8) and lv.HINTS["relapse"] in e.hints
