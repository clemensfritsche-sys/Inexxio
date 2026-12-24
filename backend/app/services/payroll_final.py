"""►►► **Lohn 3 · Die Schlussabrechnung** (Soll ``tests/payroll_cases/d3_soll.md`` §1, §2, §6). ◄◄◄

Die Abrechnung des Monats, in dem der Austrittstag A liegt (``kind = final``): Abschnitte bis A, die
Zeit von M−1 **und** von M bis A, der Schlussstand von Ferien und Stundenkonto am Ende von A, der
13. anteilig. A kommt aus der Kündigung (``services/leaving``), der Zahltag ist A (OR 339, der
Werktag davor), freigegeben wird ab dem Zahltag. Gerechnet wird allein in ``domain/payroll.calc``.
Dazu die Ferienkürzung (OR 329b) als Vorschlag – der Admin entscheidet mit einer Buchung.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import payroll as pr
from ..domain import payroll_time as pt
from ..domain import timekeeping as tk
from ..models import UserProfile
from . import payroll_time, time_book, time_ledger

#: Was die Ferien kürzt (OR 329b Abs. 2, 3) – nie Mutterschaft, Vaterschaft, Betreuung, bezahlt.
CUT_ARTS = ("krank", "unfall", "militaer")


@dataclass
class Leave:
    """Der Austritt einer Person in einem Monat – was die Schlussabrechnung braucht."""
    day: date
    by: str
    immediate: bool = False
    deduct: bool = False

    def payday(self, holidays: set[date]) -> date:
        """►► **Zahltag = A** (OR 339); Samstag, Sonntag, Feiertag → der Werktag davor. ◄◄"""
        d = self.day
        while d.weekday() >= 5 or d in holidays:
            d -= timedelta(days=1)
        return d


def leave_in(db: Session, person: UserProfile, book: time_book.Book, rows, company: int,
             month: date) -> Optional[Leave]:
    """►► **Endet in diesem Monat eine Anstellung der Person?** ◄◄ A und die Art aus der Kündigung
    (``time_book.ends`` – auch die einer früheren Anstellung vor einem Wiedereintritt)."""
    n = next((x for x in time_book.ends(db, book, rows)
              if (x.day.year, x.day.month) == (month.year, month.month)), None)
    if n is None:
        return None
    c = time_book.contract_on(book, n.day)
    if not time_book.wage_at(book, c, company, n.day):
        return None
    return Leave(n.day, n.notice.by, n.notice.immediate, bool(n.value.get("deduct_ok")))


def clip(secs: list[pr.Section], day: date) -> list[pr.Section]:
    """Die Vertragsabschnitte bis und mit A."""
    return [dataclasses.replace(s, end=min(s.end, day)) for s in secs if s.start <= day]


def closing(book: time_book.Book, day: date, now: Optional[datetime] = None) -> tuple[int, int]:
    """►► **Der Schlussstand am Ende von A** – (Stundenkonto, Ferien) in Minuten. ◄◄ Ferien
    ausdrücklich **Übertrag + Anspruch anteilig bis A − bezogen** (``time_ledger.vacation_until``) –
    nie der Stand des Kontos, der den ganzen Jahresanspruch trägt. Das Stundenkonto: ist A vorbei,
    der Stand am Anfang von A + 1; sonst die Vorschau – der Stand von heute, die Buchungen bis A und
    die geplante Kompensation bis A (sonst gearbeitet nach Plan). Ändert sich danach etwas, ist es ein Nachlauf (``services/payroll_late``)."""
    now = now or clock.utcnow()
    today = clock.local_day(now)
    after = day + timedelta(days=1)
    led = time_ledger.ledger(book, after, now)
    vac = time_ledger.vacation_until(book, led, day)
    if after <= today:
        return led.opening[after][0], vac
    acc = led.opening[today][0] + sum(r.minutes or 0 for r in book.live
                                      if r.kind == "booking" and today <= r.day <= day)
    return acc - time_ledger.planned_comp(book, today, day), vac


def final_in(book: time_book.Book, leave: Leave) -> pr.FinalIn:
    """►► **Was die Schlussabrechnung weiss** – Schlussstand und Vertrag am Tag A (ein Plus im
    Stundenkonto wird mit 125 % ausbezahlt). ◄◄"""
    c = time_book.contract_on(book, leave.day)
    first = time_book.first_of(book, c) or c
    start = first.service_from or first.valid_from
    acc, vac = closing(book, leave.day)
    return pr.FinalIn(leave.day, leave.by, vac, acc, Decimal(c.monthly_wage), c.weekly_minutes,
                      bool(c.thirteenth), max(start, date(leave.day.year, 1, 1)),
                      leave.immediate, leave.deduct)


def time_until(book: time_book.Book, company: int, month: date, day: date,
               t: Optional[pt.TimeIn]) -> Optional[pt.TimeIn]:
    """►► **Die Zeit von M−1 und von M bis A** – je Absenz EINE (dieselbe Wurzel über beide
    Monate, sonst zählte das Budget doppelt), die Auszahlungen von M bis A dazu. ◄◄"""
    if t is None:
        return None
    now = [dataclasses.replace(a, days=tuple(x for x in a.days if x.day <= day))
           for a in payroll_time.absence_days(book, company, month)]
    merged = {a.id: a for a in t.absences}
    for a in now:
        if not a.days:
            continue
        old = merged.get(a.id)
        merged[a.id] = a if old is None else dataclasses.replace(old, days=old.days + a.days,
                                                                 end=a.end)
    pays = [p for p in payroll_time.payouts(book, company, month) if p.day <= day]
    return dataclasses.replace(t, absences=list(merged.values()), payouts=t.payouts + pays,
                               special=t.special + tuple(time_ledger.special_work(book, month, day)))


# ─── Ferienkürzung (OR 329b, Soll §2) ──────────────────────────────────────────────────────

@dataclass
class Cut:
    """Die Ferienkürzung eines Jahres – Tage, volle Monate, Vorschlag, schon gebucht, seit wann."""
    year: int
    days: Decimal
    months: int
    minutes: int
    booked: int
    since: Optional[date]
    decided: bool

    @property
    def open(self) -> bool:
        return self.minutes > self.booked and not self.decided

    @property
    def rest(self) -> int:
        return self.minutes - self.booked

    def sentence(self) -> str:
        return (f"Ferienkürzung {self.year} nicht entschieden (Vorschlag {pr.hm(self.rest)}) – "
                f"vor der Schlussabrechnung buchen oder mit 0 abschliessen.")


def cut_days(book: time_book.Book, year: int, until: date) -> list[tuple[date, Decimal]]:
    """Je Kalendertag des Jahres bis ``until`` der Grad einer Absenz, die kürzt."""
    out: list[tuple[date, Decimal]] = []
    spans = [(a.day, a.until or a.day) for a in time_book.absences(book) if a.art in CUT_ARTS]
    if not any(a <= until and b >= date(year, 1, 1) for a, b in spans):
        return out                  # keine Absenz, die kürzt – nicht 365 Tage einzeln fragen
    d = max(date(year, 1, 1), min(a for a, _b in spans))
    while d <= until:
        a = time_book.covering(book, d) or payroll_time.bridged(book, d, CUT_ARTS)
        c = time_book.contract_on(book, d)
        if a is not None and a.art in CUT_ARTS and c is not None and c.weekly_minutes:
            out.append((d, payroll_time.grade(c, a)))
        d += timedelta(days=1)
    return out


def cut(book: time_book.Book, year: int, until: date) -> Optional[Cut]:
    """►► **Die Ferienkürzung des Jahres bis ``until``** (Soll §2) – ``None`` ohne Anstellung. ◄◄
    Tage = Σ Grad; n = ⌊Tage ÷ 30⌋; Kürzung = ⌊(n − 1) ÷ 12 × Wochen × Wochenminuten⌋ (der Vertrag
    am Tag ``until``). Offen, solange sie grösser ist als die gebuchten ``vacation_cut`` des Jahres
    und seit der Stufe keine Buchung (auch 0, «nicht gekürzt») entschied."""
    c = time_book.contract_on(book, until)
    if c is None or not c.weekly_minutes:
        return None
    total, months, since = Decimal(0), 0, None
    for d, g in cut_days(book, year, until):
        total += g
        if int(total // 30) > months:
            months = int(total // 30)
            if months >= 2:
                since = d
    minutes = pr.vacation_cut(months, time_ledger.vacation_weeks(book, c, until), c.weekly_minutes)
    rows = [r for r in book.live if r.kind == "booking" and r.art == tk.VACATION_CUT
            and r.day.year == year]
    booked = -sum(r.vacation_minutes or 0 for r in rows)
    decided = since is not None and any(r.day >= since for r in rows)
    return Cut(year, total, months, minutes, booked, since, decided)


def open_cuts(book: time_book.Book, a: Optional[date], today: date) -> list[tuple[Cut, date]]:
    """►► **Die offenen Ferienkürzungen** – (Kürzung, bis wann zu buchen) des Jahres und des Vorjahrs,
    solange dessen letzter Tag (31.12. bzw. A) noch zu buchen ist (7-Tage-Regel): am 1.1.
    verschwindet sie nicht still. EINE Lesart für Aufgabe und Ansicht. ◄◄"""
    out: list[tuple[Cut, date]] = []
    for year in (today.year - 1, today.year):
        if a is not None and a.year < year:
            continue
        end = a if a is not None and a.year == year else date(year, 12, 31)
        if year < today.year and tk.closed(end, today):
            continue
        c = cut(book, year, min(today, end))
        if c is not None and c.open:
            out.append((c, end))
    return out
