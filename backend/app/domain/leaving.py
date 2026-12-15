"""►►► **Lohn 3 · Der Austrittstag A** (Soll ``tests/payroll_cases/d3_recht.md`` §1–§3). ◄◄◄

Rein: keine Datenbank. Aus der Anstellung, den Absenz-Tagen der Zeiterfassung, den Kindern und der
Kündigung (Personalangabe ``notice``) folgt **Schritt für Schritt** der Austrittstag A – mit Datum
und Artikel je Schritt, damit die Vorschau und das Speichern denselben Satz sagen.

1. Probezeitende P, verlängert um ganztägige Krankheit, Unfall, Dienst (OR 335b Abs. 3).
2. In der Probezeit: A = Zugang + Tage (Standard 7), keine Sperrfrist.
3. Danach: n Monate auf das Monatsende E (OR 335c), Frist vom Endtermin rückwärts (Fenster B–E).
4. Genannter Termin: zu früh → E, später → das Monatsende ab ihm.
5. Nur Firma, ordentlich: Sperrfristen (OR 336c) – Zugang auf einem Sperrtag = nichtig, Sperrtage im
   Fenster verlängern bis F, A = Monatsende von F.
6. Nur Firma: Vaterschaft verlängert um die nicht bezogenen Urlaubstage, als Arbeitstage (OR 335c
   Abs. 3).

Fristlos (A = Zugang), Tod (Todestag), Aufhebung (vereinbart) und befristet (Ende) kennen keine Frist.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Callable, Mapping, Optional

from . import payroll as pr

#: Kündigungen im engen Sinn (Zugang zu beweisen, fristlos möglich).
NOTICES = ("employee", "company")
#: Diese Arten nennen ihren Tag selbst (``requested_exit`` Pflicht).
FIXED = ("mutual", "fixed_end", "death")
#: ►► Wer bzw. was das Arbeitsverhältnis beendet – **jede Art endet über die Kündigung**
#:    (Personalangabe ``notice``), es gibt keinen Austrittsvertrag daneben. ◄◄
BY = NOTICES + FIXED

SICK = ("krank", "unfall")
SERVICE = ("militaer",)
MOTHER = ("mutter",)
FATHER = "vater"
#: Was die Probezeit verlängert (OR 335b Abs. 3), nur ganztägig.
PROBATION_ARTS = ("krank", "unfall", "militaer")
#: Sperrfrist bei Krankheit/Unfall je Dienstjahr (OR 336c Abs. 1 lit. b).
SICK_BUDGET = ((1, 30), (5, 90), (10 ** 6, 180))
SERVICE_LONG, SERVICE_AROUND = 11, 28
MOTHER_DAYS = 112
BRIDGE = 14

HINTS = {
    # Wer kündigt, muss den Zugang beweisen – fehlt das Schreiben (``staff.notice``), ein Satz.
    "proof": "Zugang der Kündigung beweisen – Schreiben ablegen.",
    "immediate_company": (
        "Fristlos nur aus wichtigem Grund, sofort nach Kenntnis (wenige Arbeitstage). Ist sie "
        "ungerechtfertigt, schuldet die Firma den Lohn bis zum ordentlichen Ende und bis zu 6 "
        "Monatslöhne Entschädigung (OR 337c)."),
    "immediate_employee": (
        "Fristlos ohne wichtigen Grund: die Firma kann ¼ Monatslohn Entschädigung und Ersatz "
        "weiteren Schadens verlangen (OR 337d)."),
    "abuse": (
        "Eine Kündigung ist missbräuchlich, wenn sie wegen einer persönlichen Eigenschaft, der "
        "Ausübung eines Rechts, eines Dienstes, einer Gewerkschaftszugehörigkeit oder nach Treu und "
        "Glauben geltend gemachter Ansprüche ausgesprochen wird (OR 336). Auf Verlangen ist sie "
        "schriftlich zu begründen (OR 335 Abs. 2). Die Person kann bis zum Ende der Frist "
        "schriftlich Einsprache erheben und innert 180 Tagen nach dem Austritt klagen; die "
        "Entschädigung beträgt bis 6 Monatslöhne (OR 336a, 336b). Im Zweifel Rechtsberatung."),
    "call_up": "Liegt ein Aufgebot vor? Erst als Absenz erfassen.",
    "relapse": ("Zwei Absenzen Krankheit/Unfall liegen eng beieinander – das ERP zählt jede als neue "
                "Verhinderung mit eigener Sperrfrist (KG SG BO.2016.47, BGE 120 II 124). War es ein "
                "Rückfall derselben Krankheit, läuft nur eine Frist – im Zweifel Rechtsberatung."),
    "mutual": "Die Arbeitslosenversicherung kann Einstelltage verhängen.",
    "fixed_end": ("Läuft die Arbeit nach dem Ende stillschweigend weiter, wird das Arbeitsverhältnis "
                  "unbefristet (OR 334 Abs. 2). Kettenverträge ohne sachlichen Grund gelten als "
                  "unbefristet."),
    "father": ("Verlängert um die nicht bezogenen Tage des Urlaubs des anderen Elternteils – als "
               "Arbeitstage gezählt, ohne weiteren Endtermin (OR 335c Abs. 3; für die Person günstig, "
               "Gegenrechnung 15.12.2026) – die Lehre ist uneinheitlich, im Zweifel Rechtsberatung."),
}


def short(d: date) -> str:
    """Ein Tag im Satz – «31.7.2027» (wie im Soll)."""
    return f"{d.day}.{d.month}.{d.year}"


def month_end(d: date) -> date:
    return d.replace(day=calendar.monthrange(d.year, d.month)[1])


def _add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    return date(d.year + m // 12, m % 12 + 1, 1)


def six_months_before(end: date) -> date:
    """Der Tag 6 Monate vor ``end`` – am Monatsende sauber (31.8. → 28.2., nie in den März)."""
    m = _add_months(end.replace(day=1), -6)
    return m.replace(day=min(end.day, calendar.monthrange(m.year, m.month)[1]))


@dataclass(frozen=True)
class Employment:
    """Die Anstellung, wie der Austrittstag sie braucht – Fristen nach Gesetz (OR 335b/335c); die
    vereinbarte Probezeit gilt nur mit unterschriebenem Arbeitsvertrag (``written``)."""
    service_from: date
    probation_months: Optional[int] = None
    workdays_per_week: int = 5
    written: bool = True

    @property
    def probation(self) -> Optional[int]:
        """Die Probezeit in Monaten, die gilt (``payroll.probation_in_force``)."""
        return pr.probation_in_force(self.probation_months, self.written)[0]


@dataclass(frozen=True)
class Day:
    """Ein Kalendertag mit Absenz: ihre Art, ob sie den ganzen Tag deckt, und die Wurzel ihrer
    Ersatzkette (``root``) – je Wurzel eine eigene Verhinderung."""
    art: str
    full: bool = True
    root: Optional[int] = None


@dataclass(frozen=True)
class Notice:
    by: str
    received: date
    immediate: bool = False
    requested: Optional[date] = None


@dataclass
class Step:
    day: Optional[date]
    text: str
    source: str = ""


@dataclass
class Exit:
    """Das Ergebnis: A (``None``, wenn nichtig), die Schritte, Hinweise, Nichtigkeit."""
    day: Optional[date]
    steps: list[Step] = field(default_factory=list)
    hints: list[str] = field(default_factory=list)
    #: Nichtig (OR 336c Abs. 2): der Satz und der erste Tag, an dem neu gekündigt werden kann.
    void: Optional[str] = None
    earliest: Optional[date] = None
    #: Die Kündigung nennt einen zu frühen Termin – sie gilt auf ``day`` (Umdeutung).
    too_early: Optional[str] = None
    probation: bool = False


@dataclass(frozen=True)
class Inputs:
    employment: Employment
    days: Mapping[date, Day]
    workday: Callable[[date], bool]
    births: tuple[date, ...] = ()
    male: bool = False


# ─── Ketten und Sperrtage ───────────────────────────────────────────────────────────

def chains(inp: Inputs, arts: tuple[str, ...], full_only: bool = False) -> list[tuple[date, date]]:
    """►► **Die Ketten einer Gruppe** (§2.1, Gegenrechnung 15.12.2026): **jede eigene Absenz (eine
    Wurzel) ist eine eigene Verhinderung** mit eigener Sperrfrist (KG SG BO.2016.47, BGE 120 II 124) –
    zwei Absenzen werden nie über arbeitsfreie Tage verbunden. Ohne Wurzel: zusammenhängende
    Kalendertage. Ein Rückfall derselben Krankheit wird nicht erkannt (zu Gunsten der Person). ◄◄"""
    own = sorted(d for d, x in inp.days.items() if x.art in arts and (x.full or not full_only))
    out: list[tuple[date, date]] = []
    roots: dict[int, int] = {}
    for d in own:
        root = inp.days[d].root
        if root is not None and root in roots:
            i = roots[root]
            out[i] = (out[i][0], d)
            continue
        if root is None and out and out[-1][1] == d - timedelta(days=1) \
                and inp.days[out[-1][1]].root is None:
            out[-1] = (out[-1][0], d)
            continue
        out.append((d, d))
        if root is not None:
            roots[root] = len(out) - 1
    return sorted(out)


def close_chains(inp: Inputs) -> list[tuple[date, date]]:
    """Zwei Ketten Krankheit/Unfall höchstens ``BRIDGE`` Tage auseinander – (Ende, Beginn) für die
    Warnung «Rückfall derselben Krankheit?»."""
    c = chains(inp, SICK)
    return [(a[1], b[0]) for a, b in zip(c, c[1:]) if (b[0] - a[1]).days - 1 <= BRIDGE]


def _span(a: date, b: date) -> list[date]:
    return [a + timedelta(days=i) for i in range((b - a).days + 1)]


def _budget(start: date, d: date) -> int:
    year = pr.service_year(start, d)
    return next(days for top, days in SICK_BUDGET if year <= top)


def blocked(inp: Inputs) -> dict[date, str]:
    """►► **Die Sperrtage** (OR 336c Abs. 1, §2.2) – Tag → Grund. ◄◄ Krankheit/Unfall: Tag d einer
    Kette, wenn (d − Beginn + 1) ≤ Budget des Dienstjahrs am Tag d; Dienst: die Tage, über 11 Tage
    dazu 28 davor und danach; Mutterschaft: Niederkunft bis + 112 Tage."""
    out: dict[date, str] = {}
    start = inp.employment.service_from
    for a, b in chains(inp, SICK):
        why = "Krankheit" if inp.days[a].art == "krank" else "Unfall"
        for d in _span(a, b):
            if (d - a).days + 1 <= _budget(start, d):
                out.setdefault(d, why)
    for a, b in chains(inp, SERVICE):
        around = SERVICE_AROUND if (b - a).days + 1 > SERVICE_LONG else 0
        for d in _span(a - timedelta(days=around), b + timedelta(days=around)):
            out.setdefault(d, "Dienst")
    for a, _b in chains(inp, MOTHER):
        for d in _span(a, a + timedelta(days=MOTHER_DAYS)):
            out.setdefault(d, "Mutterschaft")
    return out


def _run(days: dict[date, str], d: date) -> tuple[date, date]:
    """Der zusammenhängende Sperr-Zeitraum um ``d`` (gleicher Grund)."""
    why, a, b = days[d], d, d
    while days.get(a - timedelta(days=1)) == why:
        a -= timedelta(days=1)
    while days.get(b + timedelta(days=1)) == why:
        b += timedelta(days=1)
    return a, b


# ─── Die Schritte ───────────────────────────────────────────────────────────────────

def probation_end(inp: Inputs) -> Optional[date]:
    """►► **Probezeitende P, verlängert** (OR 335b Abs. 3, §1.3 Schritt 1) um die Kalendertage
    ganztägiger Krankheit, Unfall, Dienst in der Probezeit – schrittweise. ◄◄"""
    e = inp.employment
    p0 = pr.probation_end(e.service_from, e.probation)
    if p0 is None:
        return None
    days = {d for a, b in chains(inp, PROBATION_ARTS, full_only=True) for d in _span(a, b)}
    p = p0
    while True:
        n = sum(1 for d in days if e.service_from <= d <= p)
        if p0 + timedelta(days=n) == p:
            return p
        p = p0 + timedelta(days=n)


def _fixed(n: Notice, out: Exit) -> Exit:
    words = {"mutual": ("vereinbarter Tag (Aufhebungsvertrag)", "OR 335, 341"),
             "fixed_end": ("vereinbartes Ende (befristet, ohne Kündigung)", "OR 334"),
             "death": ("Todestag – das Arbeitsverhältnis erlischt", "OR 338")}
    text, src = words[n.by]
    out.day = n.requested
    out.steps.append(Step(n.requested, f"A = {text}: {short(n.requested)}.", src))
    if n.by in HINTS:
        out.hints.append(HINTS[n.by])
    return out


def compute(inp: Inputs, n: Notice) -> Exit:
    """►► **Der Austrittstag A Schritt für Schritt** (§1.3, §3). ◄◄ ``requested`` muss bei
    ``mutual`` · ``fixed_end`` · ``death`` gesetzt sein (geprüft in ``notice_problem``)."""
    out = Exit(None)
    if n.by in FIXED:
        return _fixed(n, out)
    if n.immediate:
        out.day = n.received
        out.steps.append(Step(n.received, f"Fristlos: A = Tag des Zugangs {short(n.received)}.",
                              "OR 337"))
        out.hints.append(HINTS["immediate_" + n.by])
        return out
    e = inp.employment
    _, unwritten = pr.probation_in_force(e.probation_months, e.written)
    ends = [x for x in (pr.probation_end(e.service_from, e.probation_months),
                        pr.probation_end(e.service_from, pr.PROBATION_LEGAL)) if x is not None]
    if unwritten is not None and n.received <= max(ends):
        out.hints.append(unwritten)        # nur, solange es um die Probezeit geht
    p = probation_end(inp)
    p0 = pr.probation_end(e.service_from, e.probation)
    if p is not None:
        more = f" (verlängert um {(p - p0).days} Tage Verhinderung)" if p != p0 else ""
        out.steps.append(Step(p, f"Probezeit bis {short(p)}{more}.", "OR 335b"))
    if p is not None and n.received <= p:
        return _in_probation(inp, n, out)
    return _ordinary(inp, n, out)


def _in_probation(inp: Inputs, n: Notice, out: Exit) -> Exit:
    days = pr.PROBATION_NOTICE_DAYS
    a = n.received + timedelta(days=days)
    out.probation = True
    out.steps.append(Step(a, f"Zugang {short(n.received)} in der Probezeit: + {days} Tage = "
                             f"{short(a)}; Sperrfristen gelten in der Probezeit nicht.",
                          "OR 335b Abs. 1, 336c Abs. 1"))
    if n.requested is not None and n.requested > a:
        a = n.requested
        out.steps.append(Step(a, f"Genannter Termin {short(a)} gilt.", ""))
    elif n.requested is not None and n.requested < a:
        out.too_early = (f"Die Kündigung auf den {short(n.requested)} ist zu früh – sie gilt auf den "
                         f"{short(a)}.")
        out.steps.append(Step(a, out.too_early, "OR 335b"))
    out.day = a
    return out


def _ordinary(inp: Inputs, n: Notice, out: Exit) -> Exit:
    e = inp.employment
    year = pr.service_year(e.service_from, n.received)
    months = pr.legal_notice_months(year)
    end = month_end(_add_months(n.received.replace(day=1), months))
    src = f"{year}. Dienstjahr"
    out.steps.append(Step(end, f"Frist {months} Monat{'e' if months > 1 else ''} ({src}) auf das "
                               f"Monatsende: E = {short(end)}.", "OR 335c Abs. 1"))
    if n.requested is not None and n.requested < end:
        out.too_early = (f"Die Kündigung auf den {short(n.requested)} ist zu früh – sie gilt auf den "
                         f"{short(end)}.")
        out.steps.append(Step(end, out.too_early, "OR 335c"))
    elif n.requested is not None and n.requested > end:
        end = month_end(n.requested)
        out.steps.append(Step(end, f"Genannter Termin {short(n.requested)} – Ende auf "
                                   f"{short(end)}.", ""))
    a = end
    if n.by == "company":
        out.hints.append(HINTS["abuse"])
        a = _bans(inp, n, out, end, months)
        if a is None:
            return out
        a = _father(inp, out, end, a)
    out.day = a
    return out


def _bans(inp: Inputs, n: Notice, out: Exit, end: date, months: int) -> Optional[date]:
    """§2.3/§2.4: nichtig, wenn der Zugang auf einem Sperrtag liegt; sonst die Restfrist."""
    days = blocked(inp)
    out.hints.append(HINTS["call_up"])
    if close_chains(inp):
        out.hints.append(HINTS["relapse"])
    if n.received in days:
        a, b = _run(days, n.received)
        first = n.received
        while first in days:
            first += timedelta(days=1)
        out.void = (f"Die Kündigung vom {short(n.received)} wäre nichtig: Sperrfrist wegen "
                    f"{days[n.received]} vom {short(a)} bis {short(b)} (OR 336c). Frühestens am "
                    f"{short(first)} neu kündigen.")
        out.earliest = first
        out.steps.append(Step(n.received, out.void, "OR 336c Abs. 2"))
        return None
    start = _add_months(end.replace(day=1), -(months - 1))
    length = (end - start).days + 1
    d, count, hit = start, 0, 0
    while True:
        if d in days:
            hit += 1
        else:
            count += 1
            if count == length:
                break
        d += timedelta(days=1)
    if not hit:
        out.steps.append(Step(end, f"Fenster {short(start)}–{short(end)}: keine Sperrtage.",
                              "OR 336c"))
        return end
    a = month_end(d)
    out.steps.append(Step(d, f"Fenster {short(start)}–{short(end)} ({length} Tage): {hit} Sperrtage "
                             f"zählen nicht → Restfrist endet am {short(d)}.", "OR 336c Abs. 2"))
    out.steps.append(Step(a, f"Nächster Endtermin: A = {short(a)}.", "OR 336c Abs. 3"))
    return a


def _father(inp: Inputs, out: Exit, end: date, a: date) -> date:
    """OR 335c Abs. 3: Kind in den 6 Monaten vor E, der andere Elternteil → + nicht bezogene
    Urlaubstage. Der andere Elternteil: wer schon Urlaub des anderen Elternteils (``vater``) seit der
    Geburt bezog – sonst, wer als Mann erfasst ist (eine Mutter bezieht Mutterschaft)."""
    six = six_months_before(end)
    born = [b for b in inp.births if six < b <= end]
    if not born:
        return a
    birth = max(born)
    if not inp.male and not any(x.art == FATHER and d >= birth for d, x in inp.days.items()):
        return a
    taken = sum(1 for d, x in inp.days.items() if x.art == FATHER and d >= birth and inp.workday(d))
    left = max(0, 2 * inp.employment.workdays_per_week - taken)
    if not left:
        return a
    later, n = a, 0
    while n < left:
        later += timedelta(days=1)
        n += inp.workday(later)
    out.steps.append(Step(later, f"Urlaub des anderen Elternteils (Kind geboren {short(birth)}): "
                                 f"{left} Arbeitstage nicht bezogen → A = {short(later)} (ohne "
                                 f"Monatsende).",
                          "OR 335c Abs. 3, 329g"))
    out.hints.append(HINTS["father"])
    return later
