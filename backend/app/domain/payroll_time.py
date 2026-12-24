"""►►► **Lohn 2b – die Zeit im Lohn** (Soll ``tests/payroll_cases/d2b_soll.md``). ◄◄◄

Rein, ohne Datenbank – wie ``domain/payroll``. Die Abrechnung des Monats M liest die Zeit von **M−1**
(§1.0.1): je Kalendertag einer Absenz ihren Grad (``AbsenceDay``), die Auszahlungs-Buchungen
(``PayoutIn``), was die gültigen Abrechnungen davor schon verbraucht haben (Skala) und den
Stand am Monatsende. Zusammengetragen wird das in ``services/payroll_time.time_in`` (EINE Stelle).

Was hier steht:

* **Krankheit** nach der Zürcher Skala (§1.1): Karenz, Budget je Dienstjahr, Verbrauch Tag für Tag.
* **Unfall** (§1.2): Unfalltag voll, zwei Wartetage 80 % (auch in der Karenz, [E]), danach «Lohn
  entfällt» und das Unfalltaggeld (versicherter Verdienst ÷ 365 × 80 %).
* **Unbezahlter Urlaub** (§1.3) – «Lohn entfällt»; **Militär und Vaterschaft** (§1.4) – nichts, der Lohn
  läuft; **Mutterschaft** – ein Halt.
* **Überstunden und Überzeit** (§1.5): Überzeit zuerst (ArG 13), gedeckelt durch das Stundenkonto.
* **Pauschalspesen** (§1.6): laufender Monat, anteilig; Monat ohne Arbeit; ohne Reglement ein Halt.
* **Familienzulage bei Ausfall** (§1.7, FamZV 10): Monat des Beginns + 3 Monate.
* **Der Block «Zeit (Vormonat)»** (§1.9) – keine Beträge darin.
"""

from __future__ import annotations

import calendar
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from ..core import clock
from . import payroll as pr
from . import timekeeping as tk
from .words import SEP

ZERO = Decimal(0)
ONE = Decimal(1)

# ─── Krankheit: die Zürcher Skala (§1.1) ──────────────────────────────────────────────────────

#: Karenz: Anspruch erst, wenn das Arbeitsverhältnis mehr als drei Monate gedauert hat (OR 324a).
KARENZ_MONTHS = 3


def scale_weeks(service_year: int) -> int:
    """►► **Die Zürcher Skala** – Wochen Lohnfortzahlung im Dienstjahr: 1. DJ 3, ab dem 2. DJ
    n + 6 (2. DJ 8, 10. DJ 16). ◄◄"""
    return 3 if service_year <= 1 else service_year + 6


def karenz_end(service_from: date, fixed_end: Optional[date] = None) -> date:
    """►► **Der erste Tag mit Anspruch** (OR 324a Abs. 1): ``service_from`` + 3 Monate (Tag gleicher
    Zahl; gibt es ihn nicht, der 1. des Folgemonats) – dieselbe Regel wie der Jahrestag. ◄◄ Ist die
    Anstellung **für mehr als drei Monate eingegangen** (befristet, ``fixed_end`` – der letzte Tag – ab
    diesem Tag), gibt es keine Karenz: der Anspruch besteht ab dem ersten Tag (A5). Eine Befristung bis
    drei Monate hat die Karenz wie eine unbefristete Anstellung."""
    d, exact = pr._shift(service_from, months=KARENZ_MONTHS)
    first = d if exact else d + timedelta(days=1)
    return service_from if fixed_end is not None and fixed_end >= first else first


@dataclass(frozen=True)
class ServiceYear:
    n: int
    start: date
    end: date

    @property
    def budget(self) -> Decimal:
        return Decimal(scale_weeks(self.n) * 7)


def service_year_of(service_from: date, d: date) -> ServiceYear:
    """Das Dienstjahr am Tag ``d`` mit Beginn und Ende – ein neues Dienstjahr bringt ein neues,
    volles Budget (§1.1)."""
    n = pr.service_year(service_from, d)
    start = pr.anniversary(service_from, n - 1) if n > 1 else service_from
    return ServiceYear(n, start, pr.anniversary(service_from, n) - timedelta(days=1))


# ─── Eingabe (zusammengetragen in services/payroll_time) ──────────────────────────────────────

@dataclass(frozen=True)
class AbsenceDay:
    """Ein Kalendertag einer Absenz in M−1: Grad (0–1), Monatslohn und 13. des Vertrags am Tag."""
    day: date
    grade: Decimal
    wage: Decimal
    thirteenth: bool
    #: Die Sollminuten der Absenz an diesem Tag (Zeiterfassung: an freien Tagen und Feiertagen 0)
    #: und die Wochenstunden des Vertrags – für den unbezahlten Urlaub (A4).
    minutes: int = 0
    weekly_minutes: int = 0


@dataclass(frozen=True)
class AbsenceIn:
    """►► **Eine Absenz** mit ihren Kalendertagen in M−1 (§1.0.3–4) – nur die Tage, an denen sie
    gilt (die jüngste), dazu die arbeitsfreien Tage zwischen zwei Absenzen derselben Art. ◄◄"""
    id: int
    art: str
    start: date
    end: date
    days: tuple[AbsenceDay, ...]
    #: Unfall: der Unfalltag (``time_entries.event_day``).
    event_day: Optional[date] = None
    #: Unfall: Wochenstunden (Minuten) am Unfalltag – unter 8 h nur Berufsunfall versichert.
    weekly_minutes: int = 0
    #: Unfall: Monatslohn, 13. und Familienzulagen je Monat am Unfalltag (versicherter Verdienst).
    event_wage: Decimal = ZERO
    event_thirteenth: bool = False
    event_allowances: Decimal = ZERO


@dataclass(frozen=True)
class SickIn:
    """Die Skala einer Person: ``service_from`` des Arbeitsverhältnisses und der Verbrauch je
    Dienstjahr aus den gültigen Abrechnungen davor (Beginn des Dienstjahrs → Tage)."""
    service_from: date
    used: dict[date, Decimal] = field(default_factory=dict)
    #: Befristet: der vereinbarte letzte Tag (Kündigung ``fixed_end``) – sonst ``None`` (A5).
    fixed_end: Optional[date] = None


@dataclass(frozen=True)
class PayoutIn:
    """►► **Eine Auszahlungs-Buchung** in M−1 (§1.5) – Stunden und der Vertrag am Buchungstag. ◄◄"""
    day: date
    hours: Decimal
    wage: Decimal
    weekly_minutes: int
    thirteenth: bool


@dataclass(frozen=True)
class Balance:
    """Der Stand am Ende von M−1 (Minuten) – für den Block «Zeit»."""
    day: date
    account: int
    vacation: int
    #: Tagessoll am Monatsende (Minuten) – Ferien in Tagen.
    daily: int


@dataclass
class TimeIn:
    """►►► **Die Zeit aus M−1** für die Abrechnung von M (§1.8) – rein, alles schon gelesen. ◄◄◄"""
    month: date
    absences: list[AbsenceIn] = field(default_factory=list)
    sick: Optional[SickIn] = None
    payouts: list[PayoutIn] = field(default_factory=list)
    #: Die Pauschale in der Abrechnung M−1 (positiv) und ob M−1 ganz ohne Arbeit war.
    prev_flat: Decimal = ZERO
    prev_no_work: bool = False
    #: Der letzte Tag mit mindestens halbem Lohn vor M−1 (aus den Abrechnungen) – NBU-Hinweis.
    paid_before: Optional[date] = None
    #: Der Beginn der Absenz-Kette, die den letzten Tag von M−1 deckt (§1.7) – sonst ``None``.
    chain_start: Optional[date] = None
    balance: Optional[Balance] = None
    #: Die Vertragsabschnitte von M−1 – der verdiente Lohn, über den «Lohn entfällt» nie hinausgeht.
    sections: list = field(default_factory=list)
    #: Die Absenzen von M selbst – nur in der Schlussabrechnung (``payroll_final.time_until`` nimmt sie bis A).
    current: tuple[AbsenceIn, ...] = ()
    #: Arbeit am Sonntag, am Feiertag, in der Nacht: (Hinweis, Tag, Minuten) – ``time_ledger.special_work``.
    special: tuple[tuple[str, date, int], ...] = ()


# ─── Die Arten ───────────────────────────────────────────────────────────────────────────────

#: Was eine Absenz im Lohn tut (§1.1–1.4). Nicht genannt (Ferien, bezahlte Absenz): nichts.
SICK, ACCIDENT, UNPAID = "krank", "unfall", "unbezahlt"
#: Ein freier Tag gegen Überstunden – der Lohn läuft, das Stundenkonto sinkt.
COMPENSATION = "kompensation"
#: Die EO-Fälle: Lohn 100 %, die EO an die Firma (Entscheid 19, Inhaber 15.12.2026 Frage 1).
EO_ARTS = ("militaer", "vater")
#: Nicht gebaut – die Person hält an (§2): Mutterschaft.
HALT_ARTS = {"mutter": "Mutterschaft"}
#: Was eine Verhinderung ist (§1.7) – die Kette dieser Arten.
CHAIN_ARTS = (SICK, ACCIDENT, UNPAID) + EO_ARTS
#: Ein Unfall mit dem Unfalltag so lange vor der Absenz ist ein Rückfall (§2).
RELAPSE_DAYS = 7
#: Unfalltaggeld: 80 % des versicherten Verdienstes je Kalendertag (UVG Art. 17).
ACCIDENT_PCT = Decimal("0.80")
#: Wartetage nach dem Unfalltag (UVG Art. 16 Abs. 2): Lohn 80 %, «Lohn entfällt» 20 %.
WAITING_DAYS, WAITING_SHARE = 2, Decimal("0.20")
#: Überzeit: über 45 h je Woche (ArG 9, alle – Inhaber Frage 2), höchstens 170 h je Jahr (ArG 12).
OVERTIME_YEAR_MAX = 170
SURCHARGE = Decimal("1.25")


def _word(d: date) -> str:
    return f"{clock.MONTHS[d.month - 1]} {d.year}"


def _days(x: Decimal) -> str:
    return f"{x:.2f}"


def _chf(x: Decimal) -> str:
    """Ein Betrag im Zusatz einer Zeile: «6'700.00»."""
    return f"{Decimal(x):,.2f}".replace(",", "'")


# ─── Ein Tag einer Absenz: was entfällt, was das Taggeld zahlt ────────────────────────────────

@dataclass
class _Day:
    """Ein Kalendertag in M−1: Anteil «Lohn entfällt» (0–1, × Grad) und Taggeld-Grad."""
    off: Decimal = ZERO
    allowance: Decimal = ZERO
    cause: str = ""


@dataclass
class _Out:
    earn: list = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    halts: list[str] = field(default_factory=list)
    sums: dict = field(default_factory=dict)
    block: Optional[dict] = None
    stop_allowances: Optional[str] = None
    days: dict[date, _Day] = field(default_factory=dict)
    after: list = field(default_factory=list)
    #: M−1, der verdiente Lohn je Monat und, was davon schon entfällt – je (Betrag, Teil mit 13.).
    prev: Optional[date] = None
    earned: dict[date, tuple[Decimal, Decimal]] = field(default_factory=dict)
    lost: dict[date, tuple[Decimal, Decimal]] = field(default_factory=dict)
    #: Die angestellten Kalendertage je Monat.
    employed: dict[date, int] = field(default_factory=dict)

    def rest(self, month: date) -> tuple[Decimal, Decimal]:
        """Was vom Lohn des Monats noch entfallen kann (Betrag, Teil mit 13.) – nie unter 0."""
        a, b = self.earned.get(month, (ZERO, ZERO)), self.lost.get(month, (ZERO, ZERO))
        return max(ZERO, a[0] - b[0]), max(ZERO, a[1] - b[1])


def earned_wage(sections, month: date) -> tuple[Decimal, Decimal]:
    """►► **Der verdiente Lohn eines Monats** – (Betrag, Teil mit 13.), genau wie ihn die Abrechnung zahlte: ab dem
    Eintritt, bis zum Austritt, über einen Vertragswechsel (``payroll.section_wage``). ◄◄"""
    parts = [(pr.section_wage(s, month), s.thirteenth) for s in sections]
    return sum((x for x, _ in parts), ZERO), sum((x for x, th in parts if th), ZERO)


def accident_rate(wage: Decimal, thirteenth: bool, allowances: Decimal,
                  ceiling: Decimal) -> tuple[Decimal, Decimal]:
    """►► **Der Tagessatz des Unfalltaggelds** (§1.2) – (versicherter Verdienst, Tagessatz):
    Monatslohn × 12 (+ ein Monatslohn mit 13.) + Familienzulagen × 12, höchstens der UVG-Höchstlohn;
    ÷ 365 × 80 %, ``round5``. ◄◄"""
    insured = min(Decimal(wage) * (13 if thirteenth else 12) + Decimal(allowances) * 12,
                  Decimal(ceiling))
    return insured, pr.round5(insured / 365 * ACCIDENT_PCT)


def _sick(t: TimeIn, absences: list[AbsenceIn], out: _Out) -> dict[int, list]:
    """►► **Die Zürcher Skala Tag für Tag** (§1.1) – je Absenz die Tage, die entfallen (Tag,
    Anteil × Grad, Ursache). ◄◄ Verbraucht wird ``min(Grad, Rest)`` in der Reihenfolge der Tage; die
    Karenz verbraucht nichts. Der Verbrauch dieses Monats geht in ``sums.sick``."""
    s = t.sick
    off: dict[int, list] = defaultdict(list)
    if s is None or not absences:
        return off
    used = dict(s.used)
    days = sorted(((d, a) for a in absences for d in a.days), key=lambda x: x[0].day)
    first = karenz_end(s.service_from, s.fixed_end)
    now: dict[date, Decimal] = defaultdict(lambda: ZERO)
    for d, a in days:
        if d.day < first:
            off[a.id].append((d, d.grade, "Karenz, OR 324a"))
            continue
        sy = service_year_of(s.service_from, d.day)
        rest = max(ZERO, sy.budget - used.get(sy.start, ZERO) - now[sy.start])
        cover = min(d.grade, rest)
        now[sy.start] += cover
        if d.grade > cover:
            off[a.id].append((d, d.grade - cover, f"Lohnfortzahlung {sy.n}. DJ erschöpft"))
    out.sums["sick"] = {k.isoformat(): str(v) for k, v in now.items() if v}
    return off


def _accident(a: AbsenceIn, out: _Out) -> tuple[list, Decimal]:
    """►► **Ein Unfall** (§1.2) – die Tage, die entfallen, und der Taggeld-Grad; Rückfall und
    unter 8 h halten an. ◄◄ Die Wartetage zählen ab dem Unfalltag, auch über den Monatswechsel."""
    ev = a.event_day or a.start
    if ev < a.start - timedelta(days=RELAPSE_DAYS):
        out.halts.append(f"Unfall vom {ev.day}.{ev.month}.{ev.year}, Absenz ab "
                         f"{a.start.day}.{a.start.month}.{a.start.year}: Rückfall oder Spätfolge – "
                         f"im Lohn nicht gebaut.")
    if a.weekly_minutes < pr.NBU_MINUTES:
        out.halts.append("Unfall bei weniger als 8 h je Woche: nur ein Berufsunfall ist versichert – "
                         "im Lohn nicht gebaut.")
    off, grades = [], ZERO
    for d in a.days:
        after = (d.day - ev).days
        if after <= 0:
            continue
        if after <= WAITING_DAYS:
            off.append((d, d.grade * WAITING_SHARE, "Wartetag"))
        else:
            off.append((d, d.grade, "Taggeld"))
            grades += d.grade
    return off, grades


def _no_pay_line(off: list, cause: str, out: _Out) -> None:
    """Eine Zeile «Lohn entfällt» je Absenz (§1.0.5): Σ Anteil × Monatslohn ÷ Kalendertage,
    ``round5`` einmal; der Teil mit 13. mindert die Basis des 13. (§1.0.7)."""
    if not off:
        return
    raw: dict[date, list[Decimal]] = defaultdict(lambda: [ZERO, ZERO])
    for d, share, _ in off:
        part = share * d.wage / calendar.monthrange(d.day.year, d.day.month)[1]
        raw[d.day.replace(day=1)][0] += part
        raw[d.day.replace(day=1)][1] += part if d.thirteenth else ZERO
    first, last = off[0][0].day, off[-1][0].day
    shares = sum((share for _, share, _ in off), ZERO)
    mdays = calendar.monthrange(first.year, first.month)[1]
    _append_no_pay(raw, f"{cause} {pr._span(first, last)}{SEP}{_days(shares)} Tage × "
                   f"{_chf(off[-1][0].wage)} ÷ {mdays}", off, out)


def _split(values: list[Decimal]) -> list[Decimal]:
    """Die Summe einmal ``round5``; je Monat sein Teil, der letzte trägt den Rest."""
    head = [pr.round5(x) for x in values[:-1]]
    return [*head, pr.round5(sum(values, ZERO)) - sum(head, ZERO)]


def _append_no_pay(raw, note: str, off: list, out: _Out) -> None:
    """►►► **Die Zeile «Lohn entfällt» – EINE Stelle für jede Ursache.** ◄◄◄ ``raw``: Kalendermonat → (Betrag, Teil
    mit 13.). Alle Zeilen eines Kalendermonats zusammen nie mehr als sein verdienter Lohn (``_Out.rest``) [C3]."""
    months = sorted(raw)
    amounts, with13 = _split([raw[m][0] for m in months]), _split([raw[m][1] for m in months])
    total = total13 = earlier = ZERO
    for m, x, y in zip(months, amounts, with13):
        rest, rest13 = out.rest(m)
        x, y = min(x, rest), min(y, rest13)
        old = out.lost.get(m, (ZERO, ZERO))
        out.lost[m] = (old[0] + x, old[1] + y)
        total, total13 = total + x, total13 + y
        earlier += x if m == out.prev else ZERO
    if total == 0:
        return
    out.earn.append(pr.Line("no_pay", -total, note, base13=-total13, earlier=-earlier))
    for d, share, _ in off:
        out.days.setdefault(d.day, _Day()).off += share


def _unpaid(absences: list[AbsenceIn], out: _Out) -> None:
    """►► **Unbezahlter Urlaub je Kalendermonat** – EINE Zeile für alle Einträge des Monats (zwei Einträge im März zögen
    sonst mehr ab, einer über zwei Monate in der Schlussabrechnung zu wenig). ◄◄"""
    by_month: dict[date, list[AbsenceDay]] = defaultdict(list)
    for d in sorted((d for a in absences for d in a.days), key=lambda d: d.day):
        by_month[d.day.replace(day=1)].append(d)
    for first, days in by_month.items():
        _unpaid_line(first, days, out)


def _spans(days: list[AbsenceDay]) -> str:
    """«01.03.–05.03.2027, 15.03.–19.03.2027» – zusammenhängende Tage als eine Spanne."""
    runs: list[list[date]] = []
    for d in days:
        if runs and (d.day - runs[-1][1]).days == 1:
            runs[-1][1] = d.day
        else:
            runs.append([d.day, d.day])
    return ", ".join(pr._span(a, b) for a, b in runs)


def _unpaid_line(first: date, days: list[AbsenceDay], out: _Out) -> None:
    """►►► **Unbezahlter Urlaub nach Sollminuten** (A4, Inhaber 16.12.2026) in einem Kalendermonat. ◄◄◄ Abgezogen
    wird, was an Arbeit ausfällt: die Sollminuten der Absenzen je Tag (aus der Zeiterfassung, an Feiertagen und
    freien Tagen 0) × Stundensatz **ohne 13.** (Monatslohn × 12 ÷ (Wochenstunden × 52), ungerundet) –
    der 13. sinkt von selbst, weil «Lohn entfällt» ihn trägt; mit × 13 fiele sein Anteil doppelt weg.
    Ist kein angestellter Tag des Monats bezahlt (auch zusammen mit Krankheit ohne Anspruch), entfällt genau der
    Rest des verdienten Lohns; sonst höchstens er (``_append_no_pay``)."""
    off, last = [(d, d.grade, "") for d in days], days[-1]
    gone = sum((d.grade for d in days), ZERO) + sum(
        (x.off for d, x in out.days.items() if d.replace(day=1) == first), ZERO)
    head = f"unbezahlter Urlaub {_spans(days)}{SEP}"
    if gone == out.employed.get(first):
        note = (f"{head}{_days(sum((d.grade for d in days), ZERO))} Tage × {_chf(last.wage)} ÷ "
                f"{calendar.monthrange(first.year, first.month)[1]}")
        _append_no_pay({first: out.rest(first)}, note, off, out)
        return
    per = [Decimal(d.minutes) / 60 * pr.hourly(d.wage, d.weekly_minutes, False) for d in days]
    full, with13 = sum(per, ZERO), sum((p for p, d in zip(per, days) if d.thirteenth), ZERO)
    raw = min(full, out.rest(first)[0])
    note = (f"{head}{_hm(sum(d.minutes for d in days)).lstrip('+')} h × "
            f"{pr.hourly_rate(last.wage, last.weekly_minutes, False)}")
    _append_no_pay({first: (raw, with13 * raw / full if full else ZERO)}, note, off, out)


def _accident_lines(m, a: AbsenceIn, out: _Out) -> None:
    """Ein Unfall: «Lohn entfällt» und das Taggeld – je eine Zeile (§1.2)."""
    off, grades = _accident(a, out)
    _no_pay_line(off, f"Unfall vom {a.event_day or a.start:%d.%m.%Y}", out)
    if not grades:
        return
    insured, rate = accident_rate(a.event_wage, a.event_thirteenth, a.event_allowances, m.fed.uvg_ceiling_year)
    paid = [(d.day, share) for d, share, c in off if c == "Taggeld"]
    amount, before = pr.round5(grades * rate), sum((s for d, s in paid if d < m.month), ZERO)
    out.earn.append(pr.Line(
        "accident_allowance", amount, f"{pr._span(paid[0][0], paid[-1][0])}{SEP}{_days(grades)} Tage × {rate} "
        f"(80 % von {_chf(insured)} ÷ 365)", earlier=amount if before == grades else pr.round5(before * rate)))
    for d, share in paid:
        out.days.setdefault(d, _Day()).allowance += share


def _absences(m, t: TimeIn, out: _Out) -> None:
    """Je Absenz von M−1 (am Austritt auch von M bis A) die Zeilen «Lohn entfällt» und «Unfalltaggeld»
    (§1.1–1.4). Der unbezahlte Urlaub steht zuoberst, gerechnet wird er zuletzt: er nimmt höchstens den Rest."""
    out.prev = t.month
    for first, sections in ((t.month, t.sections), (m.month, m.sections)):
        out.earned[first] = earned_wage(sections, first)
        out.employed[first] = sum((s.end - s.start).days + 1 for s in sections)
    sick = _sick(t, [a for a in t.absences if a.art == SICK], out)
    for a in t.absences:
        if a.art in HALT_ARTS and a.days:
            out.halts.append(f"{HALT_ARTS[a.art]} im {_word(t.month)} ist im Lohn nicht gebaut.")
        elif a.art == SICK:
            off = sick.get(a.id, [])
            causes = {c for _, _, c in off}
            cause = next(iter(causes)) if len(causes) == 1 else "Karenz und Skala"
            _no_pay_line(off, f"Krankheit ({cause})", out)
        elif a.art == ACCIDENT and a.days:
            _accident_lines(m, a, out)
    others, out.earn = out.earn, []
    _unpaid([a for a in t.absences if a.art == UNPAID], out)
    out.earn += others


# ─── Überstunden und Überzeit (§1.5) ─────────────────────────────────────────────────────────

def overtime_weeks(weeks: dict[date, int]) -> dict[int, int]:
    """►► **Überzeit je Kalenderjahr** in Minuten: je Woche (Schlüssel = ihr Sonntag)
    ``max(0, Ist − 45 h)``; die Woche gehört zum Jahr ihres Sonntags (ArG 9). ◄◄"""
    out: dict[int, int] = defaultdict(int)
    for sunday, ist in weeks.items():
        out[sunday.year] += max(0, int(ist) - tk.WEEK_MAX)
    return dict(out)


def payout_lines(p: PayoutIn, label: Optional[str] = None) -> list:
    """►► **Eine Auszahlung von Stunden** (§1.5) – **immer mit 125 %** (OR 321c Abs. 3, ArG 13; ein
    Ausschluss wird nie vereinbart, Inhaber 15.12.2026), EINE Lohnart «Überstunden und Überzeit»:
    Überzeit und Überstunden kosten gleich viel, eine Trennung ändert keinen Franken
    (Inhaber 15.12.2026). ◄◄ EINE Stelle für die Buchung im Monat und den Schlussstand am Austritt
    (Lohn 3 §1.4) – ausgeglichen wird sonst 1:1 in Freizeit."""
    if p.hours <= 0:
        return []
    rate = pr.hourly(p.wage, p.weekly_minutes, p.thirteenth)
    shown = pr.hourly_rate(p.wage, p.weekly_minutes, p.thirteenth)
    head = label or f"{p.day:%d.%m.%Y}"
    return [pr.Line("overtime", pr.round5(p.hours * rate * SURCHARGE),
                    f"{head}{SEP}{p.hours:.2f} h × {shown} × {SURCHARGE * 100:.0f} %")]


def _payouts(t: TimeIn, out: _Out) -> None:
    """Je Auszahlungs-Buchung ihre Zeile (``payout_lines``)."""
    for p in t.payouts:
        out.earn += payout_lines(p)


# ─── Pauschalspesen (§1.6) ───────────────────────────────────────────────────────────────────

FLAT_LA = {"small": "13.2.1", "car": "13.2.2", "other": "13.2.3"}


def flat_lines(m, t: Optional[TimeIn], out: _Out) -> list:
    """►► **Pauschalspesen im laufenden Monat** – voll, im Teilmonat ``round5(Betrag × Tage ÷
    Tage des Monats)``; war M−1 ganz ohne Arbeit, die Pauschale von M−1 zurück (höchstens ihr
    Betrag). Ohne genehmigtes Reglement hält die Person an. ◄◄"""
    lines, total = [], ZERO
    month_days = calendar.monthrange(m.month.year, m.month.month)[1]
    full = len(m.sections) == 1 and m.sections[0].start == m.month and \
        m.sections[0].end == clock.month_end(m.month)
    for s in m.sections:
        if not s.flat:
            continue
        if m.rates.expense_rules_approved_on is None:
            out.halts.append(f"Pauschalspesen ohne genehmigtes Spesenreglement im {_word(m.month)} – "
                             f"Genehmigung an den Sätzen eintragen oder einen Vertrag ohne Pauschale "
                             f"erfassen.")
            return []
        amount = Decimal(s.flat) if full else pr.round5(
            Decimal(s.flat) * ((s.end - s.start).days + 1) / month_days)
        lines.append(pr.Line("flat_expenses", amount, "" if full else pr._span(s.start, s.end),
                             la=FLAT_LA.get(s.flat_kind or "", "13.2")))
        total += amount
    if t is not None and t.prev_no_work and t.prev_flat > 0:
        kind = next((s.flat_kind for s in m.sections if s.flat_kind), None)
        lines.append(pr.Line("flat_expenses", -Decimal(t.prev_flat), f"{_word(t.month)} ohne Arbeit",
                             la=FLAT_LA.get(kind or "", "13.2")))
    out.sums["flat"] = str(total)
    return lines


# ─── Familienzulage, NBU, Block «Zeit» ──────────────────────────────────────────────────────

def _without(day: Optional[_Day]) -> bool:
    """Ohne Lohnanspruch an diesem Tag (§1.7): «Lohn entfällt» ganz (Taggeld zählt nicht als Lohn)."""
    return day is not None and day.off >= ONE


def _half(day: Optional[_Day]) -> bool:
    """Mindestens halber Lohn (§1.1 NBU): das Unfalltaggeld zählt als Lohn."""
    return day is None or day.allowance > 0 or day.off <= Decimal("0.5")


def _after_absences(t: TimeIn, out: _Out) -> None:
    """Familienzulage bei Ausfall (§1.7) und NBU-Hinweis (§1.1)."""
    last = clock.month_end(t.month)
    if t.chain_start is not None and _without(out.days.get(last)):
        start = t.chain_start.replace(day=1)
        if clock.next_month(t.month) > pr._shift(start, months=3)[0]:
            out.stop_allowances = (
                f"seit {_word(t.chain_start)} an der Arbeit verhindert – Anspruch endet nach 3 Monaten "
                f"(FamZV Art. 10). Bei Wiederaufnahme der Arbeit im {_word(clock.next_month(t.month))}: "
                f"Nachzahlung von Hand.")
    paid = [d for d in _month_days(t.month) if _half(out.days.get(d))]
    last_paid = paid[-1] if paid else t.paid_before
    out.sums["paid_until"] = last_paid.isoformat() if last_paid else None
    if not _half(out.days.get(last)) and last_paid is not None:
        end = last_paid + timedelta(days=31)
        out.warnings.append(f"Nichtberufsunfall-Deckung endet am {end.day}.{end.month}.{end.year}, "
                            f"wenn die Arbeitsunfähigkeit andauert – Abredeversicherung anbieten.")


#: Arbeit, die einen Zuschlag verlangen kann: Hinweis → (Wort, Zuschlag).
SPECIAL = {"sunday": ("Sonntag", "50 %"), "holiday": ("Feiertag", "50 %"), "night": ("Nacht", "25 %")}


def _special(t: TimeIn, out: _Out) -> None:
    """►► **Sonntag, Feiertag, Nacht** (ArG Art. 19 Abs. 3, 17b Abs. 1) – ein Satz, kein Betrag. ◄◄ Ob der
    Zuschlag geschuldet ist, sagt nicht die Uhr (nur vorübergehende Arbeit; ein Feiertag nur, wenn der
    Kanton ihn dem Sonntag gleichstellt) – darum erfasst ihn ein Mensch als Zeile von Hand."""
    if not t.special:
        return
    rows = [f"{SPECIAL[k][0]} {d.day}.{d.month}. {tk.hm(m)} h ({SPECIAL[k][1]})" for k, d, m in t.special]
    out.warnings.append(f"Arbeit mit möglichem Zuschlag: {', '.join(rows)} – wenn geschuldet, als Zeile von Hand "
                        f"erfassen (ArG Art. 17b und 19; ein Feiertag zählt, wenn der Kanton ihn dem Sonntag "
                        f"gleichstellt).")


def _month_days(month: date) -> list[date]:
    return [month + timedelta(days=i) for i in range(clock.month_end(month).day)]


def _block(t: TimeIn, out: _Out) -> dict:
    """►► **Der Block «Zeit (Vormonat)»** (§1.9) – Stand am Monatsende, Skala, je Absenz eine
    Zeile; keine Beträge. ◄◄"""
    b = t.balance
    rows = []
    for a in t.absences:
        if not a.days:
            continue
        art = tk.ART_BY_KEY.get(a.art)
        off = sum((out.days[d.day].off for d in a.days if d.day in out.days), ZERO)
        grades = sum((d.grade for d in a.days), ZERO)
        rows.append({"art": a.art, "label": art.label if art else a.art,
                     "from": a.days[0].day.isoformat(), "to": a.days[-1].day.isoformat(),
                     "days": _days(grades), "unpaid": _days(min(off, grades)),
                     "eo": a.art in EO_ARTS})
    sick = None
    if t.sick is not None:
        s = t.sick
        last = clock.month_end(t.month)
        sy = service_year_of(s.service_from, last)
        used = s.used.get(sy.start, ZERO) + Decimal(out.sums.get("sick", {}).get(
            sy.start.isoformat(), "0"))
        first = karenz_end(s.service_from, s.fixed_end)
        sick = {"year": sy.n, "budget": _days(sy.budget), "left": _days(max(ZERO, sy.budget - used)),
                "until": sy.end.isoformat(),
                "karenz_until": (first - timedelta(days=1)).isoformat() if last < first else None}
    return {"month": t.month.isoformat(), "day": (b.day if b else clock.month_end(t.month)).isoformat(),
            "account": b.account if b else None, "vacation": b.vacation if b else None,
            "vacation_days": (f"{Decimal(b.vacation) / b.daily:.1f}" if b and b.daily else None),
            "sick": sick, "absences": rows}


def apply(m, t: Optional[TimeIn]) -> _Out:
    """►►► **Die Zeit im Lohn des Monats M** – Zeilen, Halte, Warnungen, Summen, Block. ◄◄◄"""
    out = _Out()
    if t is None:
        out.after = flat_lines(m, None, out)
        return out
    _absences(m, t, out)
    _payouts(t, out)
    _after_absences(t, out)
    _special(t, out)
    out.after = flat_lines(m, t, out)
    out.block = _block(t, out)
    return out


def _num(x: str) -> str:
    """«113.50» → «113.5», «17.00» → «17»."""
    return f"{Decimal(x).normalize():f}"


def _hm(minutes: int) -> str:
    sign = "+" if minutes > 0 else ("−" if minutes < 0 else "")
    m = abs(int(minutes))
    return f"{sign}{m // 60}:{m % 60:02d}"


def time_lines(block: Optional[dict]) -> list[str]:
    """►► **Der Block «Zeit (Vormonat)» als Sätze** für das Papier (§1.9) – keine Beträge. ◄◄"""
    if not block:
        return []
    day = date.fromisoformat(block["day"])
    head = [f"Stand {day.day}.{day.month}.{day.year}:"]
    parts = []
    if block.get("account") is not None:
        parts.append(f"Stundenkonto {_hm(block['account'])} h")
    if block.get("vacation") is not None:
        hours = f"{_hm(block['vacation']).lstrip('+')} h"
        parts.append(f"Ferien {_num(block['vacation_days'])} Tage ({hours})"
                     if block.get("vacation_days") else f"Ferien {hours}")
    s = block.get("sick")
    if s:
        if s.get("karenz_until"):
            k = date.fromisoformat(s["karenz_until"])
            parts.append(f"Lohnfortzahlung Krankheit ab {k + timedelta(days=1):%d.%m.%Y} (Karenz)")
        else:
            parts.append(f"Lohnfortzahlung Krankheit ({s['year']}. Dienstjahr): noch "
                         f"{_num(s['left'])} von {_num(s['budget'])} Tagen")
    out = [" ".join(head + [SEP.join(parts)])]
    for a in block.get("absences", []):
        a0, a1 = date.fromisoformat(a["from"]), date.fromisoformat(a["to"])
        what = ("Lohn läuft, EO an die Firma" if a["eo"] else
                f"davon {_num(a['unpaid'])} ohne Lohn" if Decimal(a["unpaid"]) > 0 else
                "vom Stundenkonto" if a["art"] == COMPENSATION else "bezahlt")
        out.append(f"{a['label']} {pr._span(a0, a1)} ({_num(a['days'])} Tage) – {what}")
    return out
