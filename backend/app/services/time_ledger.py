"""►►► **Das Konto der Zeiterfassung** – Stundenkonto, Ferien, Hinweise und Aufgaben, Tag für Tag
gerechnet aus dem Buch (``time_book``). ◄◄◄

Keine Spalte trägt eine Summe: das Konto ist eine Ableitung aus Vertrag, Einträgen und Feiertagen
(``ledger``). Eine Vorschau rechnet auf einer Kopie des Buchs (``time_book.trial``), nie auf dem
geteilten (``time_entries.preview`` · ``payout_problem``).
"""

from __future__ import annotations

import calendar
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Optional

from ..core import clock as _clock
from ..core.clock import ZONE
from ..domain import timekeeping as tk
from ..models import TimeContract, TimeEntry
from .time_book import (Block, Book, absence_minutes, absence_on, absences, contract_on, covering,
                        has_proof, in_pattern, is_running, minutes, pair, proof_due, soll)


# ─── Ein Tag und das ganze Konto ────────────────────────────────────────────────────

@dataclass
class Day:
    d: date
    #: Alles in ganzen Minuten, je Tag gerundet (``tk.whole``) – ausser ``accrual``, der Anteil am
    #: Jahresanspruch (gerundet erst in der Summe, ``entitlement`` · ``vacation_until``).
    soll: int = 0               # nach «Entfällt»
    ist: int = 0                # gestempelte Arbeit nach dem Pausenabzug
    #: Die Mindestpause, die nicht gestempelt ist und darum von ``ist`` abgezogen wurde
    #: (``timekeeping.pause_deduction``) – nur an einem vollständigen Tag.
    pause_deducted: int = 0
    credit: int = 0
    vacation_used: int = 0
    accrual: float = 0.0
    absence: Optional[TimeEntry] = None
    blocks: list[Block] = field(default_factory=list)
    open: bool = False
    #: Ein Block dieses Tages läuft noch (heute, oder die Nachtschicht von gestern).
    running: bool = False
    hints: list[str] = field(default_factory=list)

    @property
    def saldo(self) -> int:
        return self.ist + self.credit - self.soll


@dataclass
class Ledger:
    days: dict[date, Day]
    account: int                # Stundenkonto, Stand gestern (+ Buchungen), ganze Minuten
    vacation: int               # Ferienguthaben heute (Minuten)
    closings: dict[date, tuple[int, int]]  # Austrittstag A → (Konto, Ferien) am Ende von A
    tasks: list[tuple[str, date, str]]         # (Art, Tag, Satz)
    #: Je Tag (Konto, Ferien) am Ende des Vortags – vor den Buchungen dieses Tages.
    opening: dict[date, tuple[int, int]] = field(default_factory=dict)
    #: Je Tag das Konto gleich nach seinen Buchungen (vor dem Saldo des Tages).
    booked: dict[date, int] = field(default_factory=dict)
    #: Je Jahr der Übertrag (Ferien am Ende des Vorjahrs) und der Anspruch des Jahres (Minuten) –
    #: nur für Jahre, deren 1.1. (bzw. Eintritt) erreicht ist.
    carry: dict[int, int] = field(default_factory=dict)
    entitled: dict[int, int] = field(default_factory=dict)


def _born(book: Book) -> Optional[date]:
    return book.person.date_of_birth


def _day(book: Book, d: date, blocks: list[Block], now: datetime) -> Day:
    day = Day(d, blocks=blocks)
    base = soll(book, d)
    day.soll = base
    a = absence_on(book, d)
    day.absence = a
    if a is not None:
        m = absence_minutes(book, a, d)
        effect = tk.ART_BY_KEY[a.art].effect if a.art in tk.ART_BY_KEY else "fulfilled"
        if effect == "unpaid":
            day.soll -= m
        else:
            day.credit = m
            if effect == "vacation":
                day.vacation_used = m
    ist = 0.0
    for b in blocks:
        end = b.end.at if b.end else (now if b is blocks[-1] and is_running(b, now) else None)
        if end is not None:
            ist += minutes(b.start.at, end)
        if b.end is None:
            if is_running(b, now):
                day.running = True
            else:
                day.open = True
    gross = tk.whole(ist)
    if not day.open and not day.running:
        day.pause_deducted = tk.pause_deduction(gross, pause_taken(blocks))
    day.ist = gross - day.pause_deducted
    day.accrual = accrual(book, d)
    return day


def accrual(book: Book, d: date) -> float:
    """►► **Der Ferienanspruch, der auf den Tag ``d`` fällt** (Minuten) – Wochen × Wochenstunden ÷
    Tage des Jahres, gekürzt durch unbezahlten Urlaub (``_accrues``). ◄◄ Die Hilfsgrösse für
    «anteilig»: die Summe über ein Jahr ist sein Anspruch (``entitlement``), die Summe bis A der
    Anspruch bis zum Austritt (``vacation_until``)."""
    c = contract_on(book, d)
    if c is None:
        return 0.0
    days = 366 if calendar.isleap(d.year) else 365
    return vacation_weeks(book, c, d) * c.weekly_minutes / days * _accrues(book, d, soll(book, d))


def vacation_used(book: Book, d: date) -> int:
    """Die Ferien, die am Tag ``d`` bezogen werden (Minuten) – auch geplant."""
    a = absence_on(book, d)
    if a is None or tk.ART_BY_KEY.get(a.art or "") is None or tk.ART_BY_KEY[a.art].effect != "vacation":
        return 0
    return absence_minutes(book, a, d)


def entitlement(book: Book, year: int) -> int:
    """►► **Der Ferienanspruch eines Jahres** (Minuten) – am 1.1. bzw. am Eintritt ganz auf dem
    Konto: anteilig bis 31.12. bzw. bis zum Austrittstag A (``employment_end``), je Vertragsabschnitt mit
    seinem Pensum; ein neuer Vertrag rechnet den Rest des Jahres neu. ◄◄"""
    d, total = date(year, 1, 1), 0.0
    while d.year == year:
        total += accrual(book, d)
        d += timedelta(days=1)
    return tk.whole(total)


def vacation_until(book: Book, led: "Ledger", day: date) -> int:
    """►► **Ferien am Ende des Tages ``day``, anteilig gerechnet** (Minuten) = Übertrag ins Jahr +
    Anspruch bis ``day`` − bezogen (auch geplant) ± Buchungen bis ``day``. ◄◄ EINE Regel für den
    Schlussstand am Austritt (``payroll_final.closing``) und «Ferien danach» der Vorschau."""
    y = day.year
    carry = led.carry.get(y)
    if carry is None:
        first = min((c.valid_from.year for c in book.contracts), default=y)
        carry = 0 if y <= first else vacation_until(book, led, date(y - 1, 12, 31))
    accrued, used, d = 0.0, 0, date(y, 1, 1)
    while d <= day:
        accrued += accrual(book, d)
        used += vacation_used(book, d)
        d += timedelta(days=1)
    return carry + tk.whole(accrued) - used + sum(r.vacation_minutes or 0 for r in book.live
                       if r.kind == "booking" and date(y, 1, 1) <= r.day <= day)


def vacation_weeks(book: Book, c: TimeContract, d: date) -> float:
    """►► **Die Ferienwochen am Tag** – vertraglich, mindestens gesetzlich (0 = gesetzlich; ohne
    Geburtsdatum das Minimum für Erwachsene). EINE Regel für den Aufbau und die Kürzung. ◄◄"""
    legal = tk.legal_weeks(_born(book), d) if _born(book) else 4
    return max(float(c.vacation_weeks), legal)


def _accrues(book: Book, d: date, base: float) -> float:
    """►► **Welcher Anteil des Tages zum Ferienanspruch zählt** – 1, ausser unbezahlter Urlaub deckt
    ihn: am Arbeitstag um seine Minuten gekürzt, an einem freien Tag mitten in einem ganztägigen
    unbezahlten Urlaub gar nicht. Tageweise, wie es der Arbeitsvertrag abmacht («unbezahlter Urlaub
    kürzt den Ferienanspruch anteilig» – OR 329b Abs. 1 allein erlaubte erst 1/12 je vollen Monat). ◄◄"""
    a = covering(book, d)
    if a is None or tk.ART_BY_KEY.get(a.art or "") is None or tk.ART_BY_KEY[a.art].effect != "unpaid":
        return 1.0
    if not base:
        return 0.0 if a.minutes is None else 1.0
    return max(0.0, 1 - absence_minutes(book, a, d) / base)


def _hints(book: Book, day: Day, prev_end: Optional[datetime], week: int) -> None:
    """Die Ampel eines Tages – sie warnt nur."""
    closed = [b for b in day.blocks if b.end is not None]
    if closed and prev_end is not None:
        limit = tk.REST_U18 if _u18(book, day.d) else tk.REST
        if minutes(prev_end, closed[0].start.at) < limit:
            day.hints.append("rest")
    for b in closed:
        s, e = b.start.at.astimezone(ZONE), b.end.at.astimezone(ZONE)
        sm, em = s.hour * 60 + s.minute, e.hour * 60 + e.minute
        if sm < tk.NIGHT_TO or em > tk.NIGHT_FROM or e.date() > s.date():
            day.hints.append("night")
            break
    work = day.ist
    if _u18(book, day.d) and work > tk.DAY_MAX_U18:
        day.hints.append("u18")
    if week <= tk.WEEK_MAX < week + work:
        day.hints.append("week")
    if closed and day.d.weekday() == 6 and not in_pattern(book, day.d):
        day.hints.append("sunday")


def pause_taken(blocks: list[Block]) -> int:
    """Die gestempelte Pause eines Tages (Minuten): die Lücken zwischen seinen abgeschlossenen
    Blöcken."""
    closed = [b for b in blocks if b.end is not None]
    return tk.whole(sum(minutes(closed[i - 1].end.at, closed[i].start.at)
                        for i in range(1, len(closed))))


def _u18(book: Book, d: date) -> bool:
    return bool(_born(book)) and tk.age(_born(book), d) < 18


def ledger(book: Book, until: date, now: Optional[datetime] = None) -> Ledger:
    """►►► **Das Konto – vom Eintritt bis ``until``, Tag für Tag gerechnet.** ◄◄◄

    Stundenkonto = Summe der Tagessaldi bis **gestern** (ein offener Tag zählt erst, wenn er
    vollständig ist) plus die Buchungen. Ferien = **der Jahresanspruch**, ganz am 1.1. bzw. am
    Eintritt (``entitlement``, anteilig bis 31.12. bzw. bis zum Austritt), plus Übertrag, minus Bezug
    bis heute, plus Buchungen. Ein Austritt hält den Schlussstand am Vortag fest – sobald der
    Austrittstag erreicht ist."""
    now = now or _clock.utcnow()
    today = _clock.local_day(now)
    blocks_by_day: dict[date, list[Block]] = defaultdict(list)
    for b in pair([r for r in book.live if r.kind in tk.STAMPS]):
        blocks_by_day[b.day].append(b)
    bookings: dict[date, list[TimeEntry]] = defaultdict(list)
    for r in book.live:
        if r.kind == "booking":
            bookings[r.day].append(r)
    starts = [c.valid_from for c in book.contracts] + list(blocks_by_day) + \
        [a.day for a in absences(book)] + list(bookings)
    first = min(starts) if starts else today
    days: dict[date, Day] = {}
    account = vacation = 0
    closings: dict[date, tuple[int, int]] = {}
    opening: dict[date, tuple[int, int]] = {}
    booked: dict[date, int] = {}
    carry: dict[int, int] = {}
    entitled: dict[int, int] = {}
    exits = {e + timedelta(days=1): e for e in book.ends}
    prev_end: Optional[datetime] = None
    week = 0
    d = first
    while d <= max(until, today):
        if d in exits and d <= today:
            # Der Schlussstand steht erst, wenn der Austritt erreicht ist – vorher wäre er der
            # Stand von gestern unter falschem Datum.
            closings[exits[d]] = (account, vacation)
        opening[d] = (account, vacation)
        if d <= today and (d == first or (d.month, d.day) == (1, 1)):
            carry[d.year] = vacation
            entitled[d.year] = entitlement(book, d.year)
            vacation += entitled[d.year]
        if d <= today:
            # Eine Buchung wirkt ab ihrem Tag – im Schlussstand eines späteren Austritts
            # ist sie also enthalten.
            for r in bookings.get(d, []):
                account += r.minutes or 0
                vacation += r.vacation_minutes or 0
        booked[d] = account
        if d.weekday() == 0:
            week = 0
        day = _day(book, d, blocks_by_day.get(d, []), now)
        if d < today:
            _hints(book, day, prev_end, week)
        elif day.blocks and prev_end is not None:
            _hints(book, day, prev_end, week)
            day.hints = [h for h in day.hints if h == "rest"]
        closed = [b for b in day.blocks if b.end is not None]
        if closed:
            prev_end = closed[-1].end.at
        week += day.ist
        # ►► **Ohne Vertrag zählt nichts** (vor dem Eintritt, nach dem Austritt): die Zeit steht am Tag, das Konto
        # bleibt – sonst ginge sie als Plus bis in die Schlussabrechnung. ◄◄
        counts = contract_on(book, d) is not None
        if not counts and (day.ist or day.credit):
            day.hints.append("contract")
        if d < today and not day.open and not day.running and counts:
            account += day.saldo
        if d <= today:
            vacation -= day.vacation_used
        if day.open:
            day.hints.insert(0, "open")
        days[d] = day
        d += timedelta(days=1)
    return Ledger(days, account, vacation, closings, tasks(book, now), opening, booked, carry,
                  entitled)


def tasks(book: Book, now: Optional[datetime] = None) -> list[tuple[str, date, str]]:
    """►►► **Was die Person selbst noch richtigstellen kann** – EINE Regel. ◄◄◄

    Ein Tag der letzten 7 Tage (bis gestern), an dem etwas fehlt: «Gehen» fehlt (``open``) oder
    ein Arbeitstag ganz ohne Eintrag (``empty``: kein Stempel, keine Absenz). Eine zu kurze Pause
    fehlt nicht – die Mindestpause wird abgezogen (``_day``). Dazu ein fälliger Nachweis (jederzeit). Ist der Tag
    abgeschlossen, ist es keine Aufgabe mehr – niemand könnte sie erledigen (der Kalender zeigt
    ihn weiter orange). Gesetzliche Grenzen (Ruhezeit, Nacht, 45 h, Sonntag) sind Tatsachen,
    keine vergessenen Einträge: nur Hinweise. Gerechnet ohne das ganze Konto."""
    now = now or _clock.utcnow()
    today = _clock.local_day(now)
    by_day: dict[date, list[Block]] = defaultdict(list)
    for b in pair([r for r in book.live if r.kind in tk.STAMPS]):
        by_day[b.day].append(b)
    out: list[tuple[str, date, str]] = []
    for back in range(1, tk.CORRECTION_DAYS + 1):
        d = today - timedelta(days=back)
        blocks = by_day.get(d, [])
        if any(b.end is None and not is_running(b, now) for b in blocks):
            out.append(("open", d, f"«Gehen» fehlt am {_clock.day(d)}"))
        elif not blocks and soll(book, d) > 0 and absence_on(book, d) is None:
            out.append(("empty", d, f"Zeit fehlt am {_clock.day(d)}"))
    for a in absences(book):
        due = proof_due(book, a)
        if due is not None and due <= today and not has_proof(book, a):
            art = tk.ART_BY_KEY[a.art]
            out.append(("proof", due, f"{art.proof} fehlt ({art.label} ab {_clock.day(a.day)})"))
    return sorted(out, key=lambda t: t[1])


@dataclass
class VacationYear:
    """►► **Die Ferien eines Jahres** (Minuten) – frei = Übertrag + Anspruch ± Buchungen − bezogen
    − geplant. ◄◄"""
    year: int
    carry: int
    entitled: int
    booked: int
    used: int
    planned: int

    @property
    def free(self) -> int:
        return self.carry + self.entitled + self.booked - self.used - self.planned


def vacation_year(book: Book, led: Ledger, today: date) -> Optional[VacationYear]:
    """Die Ferien des laufenden Jahres – ``None``, solange es keinen Anspruch hat."""
    y = today.year
    if y not in led.entitled:
        return None
    used = planned = 0
    d = date(y, 1, 1)
    while d.year == y:
        if d <= today:
            used += vacation_used(book, d)
        else:
            planned += vacation_used(book, d)
        d += timedelta(days=1)
    booked = sum(r.vacation_minutes or 0 for r in book.live
                 if r.kind == "booking" and date(y, 1, 1) <= r.day <= today)
    return VacationYear(y, led.carry.get(y, 0), led.entitled[y], booked, used, planned)


def balance_before(led: Ledger, day: date) -> tuple[int, int]:
    """►► **Stundenkonto und Ferien am Ende des Vortags** von ``day`` (Minuten) – aus dem
    gerechneten Konto (``ledger``, ``opening``); vor dem ersten Tag null. ◄◄"""
    return led.opening.get(day, (0, 0))


def week_ist(led: Ledger, since: date, before: date) -> dict[date, int]:
    """►► **Die gestempelte Arbeit je Woche** (Mo–So, Schlüssel = ihr Sonntag) von ``since`` bis vor
    ``before`` – für die Überzeit nach ArG (geleistete Arbeit, keine Absenz-Gutschrift). ◄◄"""
    out: dict[date, int] = defaultdict(int)
    for d, x in led.days.items():
        if since <= d < before:
            out[d + timedelta(days=6 - d.weekday())] += x.ist
    return dict(out)
