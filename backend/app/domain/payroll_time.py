"""►►► **Lohn 2b – die Zeit im Lohn** (Soll ``tests/payroll_cases/d2b_soll.md``). ◄◄◄

Rein, ohne Datenbank – wie ``domain/payroll``. Die Abrechnung des Monats M liest die Zeit von **M−1**
(§1.0.1): je Kalendertag einer Absenz ihren Grad (``AbsenceDay``), die Auszahlungs-Buchungen
(``PayoutIn``), was die gültigen Abrechnungen davor schon verbraucht haben (Skala, Überzeit) und den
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

ZERO = Decimal(0)
ONE = Decimal(1)

# ─── Krankheit: die Zürcher Skala (§1.1) ──────────────────────────────────────────────────────

#: Karenz: Anspruch erst, wenn das Arbeitsverhältnis mehr als drei Monate gedauert hat (OR 324a).
KARENZ_MONTHS = 3


def scale_weeks(service_year: int) -> int:
    """►► **Die Zürcher Skala** – Wochen Lohnfortzahlung im Dienstjahr: 1. DJ 3, ab dem 2. DJ
    n + 6 (2. DJ 8, 10. DJ 16). ◄◄"""
    return 3 if service_year <= 1 else service_year + 6


def karenz_end(service_from: date) -> date:
    """Der erste Tag mit Anspruch: ``service_from`` + 3 Monate (Tag gleicher Zahl; gibt es ihn
    nicht, der 1. des Folgemonats) – dieselbe Regel wie der Jahrestag."""
    d, exact = pr._shift(service_from, months=KARENZ_MONTHS)
    return d if exact else d + timedelta(days=1)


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
    """Die Skala einer Person: ``service_from`` des Arbeitsverhältnisses, der Verbrauch je
    Dienstjahr aus den gültigen Abrechnungen davor (Beginn des Dienstjahrs → Tage) und
    ``sick_days_taken`` (``None`` = nicht eingetragen)."""
    service_from: date
    used: dict[date, Decimal] = field(default_factory=dict)
    taken: Optional[Decimal] = None


@dataclass(frozen=True)
class PayoutIn:
    """►► **Eine Auszahlungs-Buchung** in M−1 (§1.5) – Stunden, Vertrag am Buchungstag, die
    zuschlagspflichtige Überzeit bis dahin und das Stundenkonto am Vortag. ◄◄"""
    day: date
    hours: Decimal
    wage: Decimal
    weekly_minutes: int
    thirteenth: bool
    no_surcharge: bool
    overtime_due: Decimal
    account_before: Decimal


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
    #: Schon als Überzeit ausbezahlte Stunden (alle gültigen Abrechnungen davor).
    overtime_arg_paid: Decimal = ZERO
    #: Die Pauschale in der Abrechnung M−1 (positiv) und ob M−1 ganz ohne Arbeit war.
    prev_flat: Decimal = ZERO
    prev_no_work: bool = False
    #: Der letzte Tag mit mindestens halbem Lohn vor M−1 (aus den Abrechnungen) – NBU-Hinweis.
    paid_before: Optional[date] = None
    #: Der Beginn der Absenz-Kette, die den letzten Tag von M−1 deckt (§1.7) – sonst ``None``.
    chain_start: Optional[date] = None
    balance: Optional[Balance] = None


# ─── Die Arten ───────────────────────────────────────────────────────────────────────────────

#: Was eine Absenz im Lohn tut (§1.1–1.4). Nicht genannt (Ferien, bezahlte Absenz): nichts.
SICK, ACCIDENT, UNPAID = "krank", "unfall", "unbezahlt"
#: Die EO-Fälle: Lohn 100 %, die EO an die Firma (Entscheid 19, Inhaber 15.12.2026 Frage 1).
EO_ARTS = ("militaer", "vater")
#: Nicht gebaut – die Person hält an (§2): Mutterschaft und die alte Art ohne Unterscheidung.
HALT_ARTS = {"mutter": "Mutterschaft", "eltern": "Mutter- bzw. Vaterschaft"}
#: Was eine Verhinderung ist (§1.7) – die Kette dieser Arten.
CHAIN_ARTS = (SICK, ACCIDENT, UNPAID) + EO_ARTS
#: Ein Unfall mit dem Unfalltag so lange vor der Absenz ist ein Rückfall (§2).
RELAPSE_DAYS = 7
#: Unfalltaggeld: 80 % des versicherten Verdienstes je Kalendertag (UVG Art. 17).
ACCIDENT_PCT = Decimal("0.80")
#: Wartetage nach dem Unfalltag (UVG Art. 16 Abs. 2): Lohn 80 %, «Lohn entfällt» 20 %.
WAITING_DAYS, WAITING_SHARE = 2, Decimal("0.20")
#: Überzeit: über 45 h je Woche (ArG 9, alle – Inhaber Frage 2); zuschlagspflichtig ab Stunde.
OVERTIME_FREE_HOURS = {"industry": 0, "office": 60}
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
    base13: Decimal = ZERO
    warnings: list[str] = field(default_factory=list)
    halts: list[str] = field(default_factory=list)
    sums: dict = field(default_factory=dict)
    block: Optional[dict] = None
    stop_allowances: Optional[str] = None
    days: dict[date, _Day] = field(default_factory=dict)
    after: list = field(default_factory=list)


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
    takeover = service_year_of(s.service_from, pr.TAKEOVER) if s.service_from < pr.TAKEOVER else None
    if takeover is not None:
        used[takeover.start] = used.get(takeover.start, ZERO) + (s.taken or ZERO)
    days = sorted(((d, a) for a in absences for d in a.days), key=lambda x: x[0].day)
    if takeover is not None and s.taken is None and any(
            takeover.start <= d.day <= takeover.end for d, _ in days):
        out.halts.append("Krankheitstage bei Steiner im laufenden Dienstjahr fehlen – 0 eintragen, "
                         "wenn keine.")
    first = karenz_end(s.service_from)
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
    raw = sum((share * d.wage / calendar.monthrange(d.day.year, d.day.month)[1]
               for d, share, _ in off), ZERO)
    amount = -pr.round5(raw)
    if amount == 0:
        return
    with13 = sum((share * d.wage / calendar.monthrange(d.day.year, d.day.month)[1]
                  for d, share, _ in off if d.thirteenth), ZERO)
    out.base13 += amount if with13 == raw else -pr.round5(with13)
    first, last = off[0][0].day, off[-1][0].day
    shares = sum((share for _, share, _ in off), ZERO)
    mdays = calendar.monthrange(first.year, first.month)[1]
    wage = off[-1][0].wage
    out.earn.append(pr.Line("no_pay", amount, f"{cause} {pr._span(first, last)} · "
                            f"{_days(shares)} Tage × {_chf(wage)} ÷ {mdays}"))
    for d, share, _ in off:
        out.days.setdefault(d.day, _Day()).off += share


def _absences(t: TimeIn, out: _Out, rates) -> None:
    """Je Absenz von M−1 die Zeilen «Lohn entfällt» und «Unfalltaggeld» (§1.1–1.4)."""
    sick = _sick(t, [a for a in t.absences if a.art == SICK], out)
    for a in t.absences:
        if a.art in HALT_ARTS and a.days:
            out.halts.append(f"{HALT_ARTS[a.art]} im {_word(t.month)} ist im Lohn nicht gebaut.")
        elif a.art == SICK:
            off = sick.get(a.id, [])
            causes = {c for _, _, c in off}
            cause = next(iter(causes)) if len(causes) == 1 else "Karenz und Skala"
            _no_pay_line(off, f"Krankheit ({cause})", out)
        elif a.art == UNPAID:
            _no_pay_line([(d, d.grade, "") for d in a.days], "unbezahlter Urlaub", out)
        elif a.art == ACCIDENT and a.days:
            off, grades = _accident(a, out)
            ev = a.event_day or a.start
            _no_pay_line(off, f"Unfall vom {ev:%d.%m.%Y}", out)
            if grades:
                insured, rate = accident_rate(a.event_wage, a.event_thirteenth,
                                              a.event_allowances, rates.uvg_ceiling_year)
                taggeld = [d for d, _, c in off if c == "Taggeld"]
                out.earn.append(pr.Line(
                    "accident_allowance", pr.round5(grades * rate),
                    f"{pr._span(taggeld[0].day, taggeld[-1].day)} · {_days(grades)} "
                    f"Tage × {rate} (80 % von {_chf(insured)} ÷ 365)"))
                for d, share, c in off:
                    if c == "Taggeld":
                        out.days.setdefault(d.day, _Day()).allowance += share


# ─── Überstunden und Überzeit (§1.5) ─────────────────────────────────────────────────────────

def overtime_weeks(weeks: dict[date, int]) -> dict[int, int]:
    """►► **Überzeit je Kalenderjahr** in Minuten: je Woche (Schlüssel = ihr Sonntag)
    ``max(0, Ist − 45 h)``; die Woche gehört zum Jahr ihres Sonntags (ArG 9). ◄◄"""
    out: dict[int, int] = defaultdict(int)
    for sunday, ist in weeks.items():
        out[sunday.year] += max(0, int(ist) - tk.WEEK_MAX)
    return dict(out)


def overtime_due(weeks: dict[date, int], group: Optional[str]) -> Decimal:
    """►► **Zuschlagspflichtige Überzeit** in Stunden (ArG 13): je Jahr über T (industry 0,
    office 60 h), ``executive`` nie. ◄◄"""
    if group not in OVERTIME_FREE_HOURS:
        return ZERO
    free = OVERTIME_FREE_HOURS[group] * 60
    return Decimal(sum(max(0, m - free) for m in overtime_weeks(weeks).values())) / 60


def hourly(wage: Decimal, weekly_minutes: int, thirteenth: bool) -> Decimal:
    """Der Stundensatz ungerundet (§1.5) – ``payroll.hourly_rate`` zeigt ihn auf 4 Stellen."""
    return Decimal(wage) * (13 if thirteenth else 12) / (Decimal(weekly_minutes) / 60 * 52)


def payout_lines(p: PayoutIn, paid: Decimal, label: Optional[str] = None
                 ) -> tuple[list, Decimal]:
    """►► **Eine Auszahlung von Stunden** (§1.5): Überzeit zuerst, ``min(H, ÜZ_offen)`` mit 125 %
    (auch mit Ausschluss), der Rest Überstunden (125 %, mit Ausschluss 100 %). ◄◄ ``paid``: schon
    als Überzeit bezahlte Stunden; zurück die Zeilen und die Überzeit-Stunden dieser Auszahlung.
    EINE Stelle für die Buchung im Monat und den Schlussstand am Austritt (Lohn 3 §1.4)."""
    open_ = max(ZERO, min(p.overtime_due - paid, max(ZERO, p.account_before)))
    arg = min(p.hours, open_)
    rest = p.hours - arg
    rate = hourly(p.wage, p.weekly_minutes, p.thirteenth)
    shown = pr.hourly_rate(p.wage, p.weekly_minutes, p.thirteenth)
    out = []
    for kind, h, factor, extra in (
            ("overtime_arg", arg, SURCHARGE, ""),
            ("overtime", rest, ONE if p.no_surcharge else SURCHARGE,
             " (Zuschlag vertraglich ausgeschlossen)" if p.no_surcharge else "")):
        if h <= 0:
            continue
        head = label or f"{p.day:%d.%m.%Y}"
        out.append(pr.Line(kind, pr.round5(h * rate * factor),
                           f"{head} · {h:.2f} h × {shown} × {factor * 100:.0f} %" + extra))
    return out, arg


def _payouts(t: TimeIn, out: _Out) -> None:
    """Je Auszahlungs-Buchung die Zeilen (``payout_lines``), die Überzeit läuft mit."""
    paid = Decimal(t.overtime_arg_paid)
    total = ZERO
    for p in t.payouts:
        lines, arg = payout_lines(p, paid)
        out.earn += lines
        paid += arg
        total += arg
    out.sums["overtime_arg_hours"] = str(total)


# ─── Pauschalspesen (§1.6) ───────────────────────────────────────────────────────────────────

FLAT_LA = {"small": "13.2.1", "car": "13.2.2", "other": "13.2.3"}


def flat_lines(m, t: Optional[TimeIn], out: _Out) -> list:
    """►► **Pauschalspesen im laufenden Monat** – voll, im Teilmonat ``round5(Betrag × Tage ÷
    Tage des Monats)``; war M−1 ganz ohne Arbeit, die Pauschale von M−1 zurück (höchstens ihr
    Betrag). Ohne genehmigtes Reglement hält die Person an. ◄◄"""
    lines, total = [], ZERO
    month_days = calendar.monthrange(m.month.year, m.month.month)[1]
    full = len(m.sections) == 1 and m.sections[0].start == m.month and \
        m.sections[0].end == pr.month_end(m.month)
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
    last = pr.month_end(t.month)
    if t.chain_start is not None and _without(out.days.get(last)):
        start = t.chain_start.replace(day=1)
        if pr.next_month(t.month) > pr._shift(start, months=3)[0]:
            out.stop_allowances = (
                f"seit {_word(t.chain_start)} an der Arbeit verhindert – Anspruch endet nach 3 Monaten "
                f"(FamZV Art. 10). Bei Wiederaufnahme der Arbeit im {_word(pr.next_month(t.month))}: "
                f"Nachzahlung von Hand.")
    paid = [d for d in _month_days(t.month) if _half(out.days.get(d))]
    last_paid = paid[-1] if paid else t.paid_before
    out.sums["paid_until"] = last_paid.isoformat() if last_paid else None
    if not _half(out.days.get(last)) and last_paid is not None:
        end = last_paid + timedelta(days=31)
        out.warnings.append(f"Nichtberufsunfall-Deckung endet am {end.day}.{end.month}.{end.year}, "
                            f"wenn die Arbeitsunfähigkeit andauert – Abredeversicherung anbieten.")


def _month_days(month: date) -> list[date]:
    return [month + timedelta(days=i) for i in range(pr.month_end(month).day)]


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
        last = pr.month_end(t.month)
        sy = service_year_of(s.service_from, last)
        used = s.used.get(sy.start, ZERO) + Decimal(out.sums.get("sick", {}).get(
            sy.start.isoformat(), "0"))
        if s.service_from < pr.TAKEOVER and sy.start <= pr.TAKEOVER <= sy.end:
            used += s.taken or ZERO
        first = karenz_end(s.service_from)
        sick = {"year": sy.n, "budget": _days(sy.budget), "left": _days(max(ZERO, sy.budget - used)),
                "until": sy.end.isoformat(),
                "karenz_until": (first - timedelta(days=1)).isoformat() if last < first else None}
    return {"month": t.month.isoformat(), "day": (b.day if b else pr.month_end(t.month)).isoformat(),
            "account": b.account if b else None, "vacation": b.vacation if b else None,
            "vacation_days": (f"{Decimal(b.vacation) / b.daily:.1f}" if b and b.daily else None),
            "sick": sick, "absences": rows}


def apply(m, t: Optional[TimeIn]) -> _Out:
    """►►► **Die Zeit im Lohn des Monats M** – Zeilen, Halte, Warnungen, Summen, Block. ◄◄◄"""
    out = _Out()
    if t is None:
        out.after = flat_lines(m, None, out)
        return out
    _absences(t, out, m.rates)
    _payouts(t, out)
    _after_absences(t, out)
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
        days = f" ({_num(block['vacation_days'])} Tage)" if block.get("vacation_days") else ""
        parts.append(f"Ferien {_hm(block['vacation']).lstrip('+')} h{days}")
    s = block.get("sick")
    if s:
        if s.get("karenz_until"):
            k = date.fromisoformat(s["karenz_until"])
            parts.append(f"Lohnfortzahlung Krankheit ab {k + timedelta(days=1):%d.%m.%Y} (Karenz)")
        else:
            parts.append(f"Lohnfortzahlung Krankheit ({s['year']}. Dienstjahr): noch "
                         f"{_num(s['left'])} von {_num(s['budget'])} Tagen")
    out = [" ".join(head + [" · ".join(parts)])]
    for a in block.get("absences", []):
        a0, a1 = date.fromisoformat(a["from"]), date.fromisoformat(a["to"])
        what = ("Lohn läuft, EO an die Firma" if a["eo"] else
                f"davon {_num(a['unpaid'])} ohne Lohn" if Decimal(a["unpaid"]) > 0 else "bezahlt")
        out.append(f"{a['label']} {pr._span(a0, a1)} ({_num(a['days'])} Tage) – {what}")
    return out
