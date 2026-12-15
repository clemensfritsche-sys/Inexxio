"""Zeiterfassung – was die Karte zeigt: EINE Antwort für Kopf, Konto, Monat und Tag.

Jede Zahl kommt aus ``timekeeping.ledger`` (gerechnet, nie gespeichert); hier wird sie nur
in die Form gebracht, die über die API-Grenze geht.
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from ..domain import timekeeping as tk
from ..models import CompanySettings, TimeEntry, UserProfile
from ..schemas.timekeeping import (
    AbsenceOut, ArtOut, BookingOut, ContractOut, DayOut, HintOut, Mark, OvertimeOut, StampOut,
    TaskOut, TimeVocab, TimeView, VacationYearOut,
)
from . import timekeeping as t
from ..domain import policy
from ..core import clock


def vocab(proof: Optional[dict] = None) -> TimeVocab:
    """Die Wörter – die Nachweis-Regel der Gesellschaft eingesetzt."""
    proof = proof or {}
    return TimeVocab(
        arts=[ArtOut(key=a.key, label=a.label, icon=a.icon, effect=a.effect,
                     effect_label=tk.EFFECTS[a.effect][0], effect_tip=tk.EFFECTS[a.effect][1],
                     proof=a.proof, proof_from=tk.proof_from(a, proof), selectable=a.selectable)
              for a in tk.ARTS],
        hints=[HintOut(key=k, label=v[0], tone=v[1], icon=v[2]) for k, v in tk.HINTS.items()],
        texts=tk.TEXTS, correction_days=tk.CORRECTION_DAYS, week_max=tk.WEEK_MAX,
        booking_arts=dict(tk.BOOKING_ARTS))


def overtime(book: t.Book, led: t.Ledger, today: date) -> list[OvertimeOut]:
    """►► **Überzeit je Jahr** (ArG Art. 12 Abs. 2: höchstens 170 h) – seit 2027, nur mit
    Lohnvertrag und nicht für höhere leitende Tätigkeit; dieselbe Rechnung wie der Lohn
    (``payroll_time.overtime_weeks``). ◄◄"""
    from ..domain import payroll as pr
    from ..domain import payroll_time as pt
    c = t.wage_contract(book, today)
    if c is None or c.arg_group == "executive":
        return []
    years = pt.overtime_weeks(t.week_ist(led, pr.TAKEOVER, today))
    return [OvertimeOut(year=y, minutes=m, max_minutes=pt.OVERTIME_YEAR_MAX * 60)
            for y, m in sorted(years.items())]


def _when(book: t.Book, r: TimeEntry) -> tuple[str, str]:
    by = book.names.get(r.created_by or 0, "?")
    return by, clock.stamp(r.created_at)


def _mark(book: t.Book, r: TimeEntry) -> Optional[Mark]:
    """«geändert» · «nachgetragen» · «durch …» – die Einzelheiten stehen im Hover."""
    by, at = _when(book, r)
    old = book.replaced.get(r.id)
    if old is not None and old.at is not None:
        n, x = 1, old
        while book.replaced.get(x.id) is not None:
            n, x = n + 1, book.replaced[x.id]
        times = f" ({n}×)" if n > 1 else ""
        return Mark(kind="changed", label="geändert",
                    tip=f"Vorher {t.clock(old.at)} · geändert von {by}, {at}{times}")
    if r.source == "manual":
        return Mark(kind="added", label="nachgetragen", tip=f"Nachgetragen von {by}, {at}")
    if r.created_by and r.created_by != book.person.id:
        return Mark(kind="by", label=f"durch {by}", tip=f"Gestempelt von {by}, {at}")
    return None


def _absence(book: t.Book, actor: UserProfile, a: TimeEntry, d: date, today: date) -> AbsenceOut:
    under = None
    for o in t.absences(book):
        if book.root(o) < book.root(a) and o.day <= d <= (o.until or o.day) and \
                (under is None or book.root(o) > book.root(under)):
            under = o
    replaces = None
    if under is not None:
        label = tk.ART_BY_KEY[under.art].label if under.art in tk.ART_BY_KEY else under.art
        replaces = (f"Ersetzt «{label} {under.day:%d.%m.}–{(under.until or under.day):%d.%m.%Y}» "
                    f"an diesem Tag")
    due = t.proof_due(book, a)
    earliest = t.end_from(a, today)
    note = None
    if earliest is not None and tk.closed(a.day, today):
        note = (f"Bis zum {clock.day(earliest)} ist abgeschlossen – das Ende lässt sich frühestens "
                f"auf diesen Tag setzen.")
    return AbsenceOut(
        id=a.id, art=a.art or "", day=a.day, until=a.until or a.day, event_day=a.event_day,
        minutes=a.minutes,
        minutes_on_day=round(t.absence_minutes(book, a, d)), note=a.note,
        proof_url=t.proof_url(book, a), proof_needed=due is not None,
        proof_missing=due is not None and due <= today and not t.has_proof(book, a),
        replaces=replaces, can_void=not tk.closed(a.day, today),
        end_from=earliest, end_note=note)


def _day(book: t.Book, actor: UserProfile, day: t.Day, today: date, now) -> DayOut:
    d = day.d
    missing = {b.start.id for b in day.blocks if b.end is None and not t.is_running(b, now)}
    stamps = sorted((s for b in day.blocks for s in (b.start, b.end) if s is not None),
                    key=lambda s: s.at)
    return DayOut(
        day=d, workday=t.is_workday(book, d), holiday=t.holiday(book, d),
        soll=round(day.soll), ist=round(day.ist), credit=round(day.credit),
        today=d == today, future=d > today,
        locked=tk.closed(d, today) and t.contract_on(book, d) is not None,
        open=day.open, hints=day.hints,
        stamps=[StampOut(id=s.id, kind=s.kind, at=s.at, time=t.clock(s.at), mark=_mark(book, s),
                         missing_out=s.id in missing) for s in stamps],
        absence=_absence(book, actor, day.absence, d, today) if day.absence else None)


def _contracts(db: Session, book: t.Book, led: t.Ledger, today: date) -> list[ContractOut]:
    ids = {c.company_object_id for c in book.contracts if c.company_object_id}
    names = {c.object_id: c.company_name for c in
             db.query(CompanySettings).filter(CompanySettings.object_id.in_(ids)).all()} \
        if ids else {}
    current = None
    for c in book.contracts:
        if c.valid_from <= today:
            current = c
    from . import staff_facts
    papers = staff_facts.contract_papers(db, book.person.object_id,
                                         [c.id for c in book.contracts if t.has_wage(c)])
    born = book.person.date_of_birth
    out = []
    for c in book.contracts:
        paper = papers.get(c.id)
        state = "planned" if c.valid_from > today else ("current" if c is current else "replaced")
        closing = led.closings.get(c.id) if c.weekly_minutes == 0 else None
        out.append(ContractOut(
            id=c.id, valid_from=c.valid_from, weekly_minutes=c.weekly_minutes,
            workdays=tk.days_of(c.workdays), vacation_weeks=c.vacation_weeks,
            company_object_id=c.company_object_id, company_name=names.get(c.company_object_id),
            state=state,
            closing_day=c.valid_from - timedelta(days=1) if c.weekly_minutes == 0 else None,
            closing_account=round(closing[0]) if closing else None,
            closing_vacation=round(closing[1]) if closing else None,
            contract_document=paper.document if paper else None,
            contract_signed=paper.signed if paper else None,
            vacation_legal=tk.legal_weeks_label(born, c.valid_from) if c.weekly_minutes else None,
            **_employment(db, book, c, today, papers)))
    return out


def _employment(db: Session, book: t.Book, c, today: date, papers: Optional[dict] = None) -> dict:
    """Die Lohnseite eines Vertrags samt dem, was aus ihr folgt (Soll D1 §C.2) – die Probezeit, die
    gilt (ohne unterschriebenen Vertrag 1 Monat, ``payroll.probation_in_force``), und die
    Kündigungsfrist nach Gesetz im heutigen Dienstjahr."""
    from ..domain import payroll as pr
    out: dict = {f: getattr(c, f) for f in pr.CONTRACT_COLUMNS}
    out["can_correct"] = t.correction_problem(c, today) is None
    if not t.has_wage(c):
        return out
    n = t.normal_minutes(db, c.company_object_id, c.valid_from)
    if n:
        out.update(pensum=pr.pensum(c.weekly_minutes, n).quantize(Decimal("0.1")),
                   wage_100=pr.wage_100(c.monthly_wage, c.weekly_minutes, n))
    out["hourly_rate"] = pr.hourly_rate(c.monthly_wage, c.weekly_minutes, bool(c.thirteenth))
    first = t.first_of(book, c)
    warnings = t.contract_warnings(c, n)
    if first is not None and first.service_from is not None:
        paper = (papers or {}).get(first.id)
        months, why = pr.probation_in_force(first.probation_months,
                                            paper is not None and paper.signed is not None)
        year = pr.service_year(first.service_from, max(today, c.valid_from))
        out.update(service_start=first.service_from,
                   probation_end=pr.probation_end(first.service_from, months),
                   service_year=year, notice_months=pr.legal_notice_months(year))
        if why is not None and c is first:
            warnings.append(why)
    out["warnings"] = warnings
    return out


def _day_soll(book: t.Book, today: date) -> float:
    """Ein «Tag» der Ferienanzeige: das Tagessoll des aktuellen (sonst letzten) Vertrags."""
    c = t.contract_on(book, today)
    if c is None:
        past = [x for x in book.contracts if x.weekly_minutes > 0 and x.valid_from <= today]
        c = past[-1] if past else next((x for x in book.contracts if x.weekly_minutes > 0), None)
    return t.daily_soll(c) if c is not None else 0.0


def view(db: Session, actor: UserProfile, person: UserProfile, month: Optional[str]) -> TimeView:
    """►►► **Die Zeiterfassung einer Person** – Kopf, Konto, Verträge, ein Monat. ◄◄◄"""
    now = clock.utcnow()
    today = clock.local_day(now)
    first = _month(month, today)
    last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
    book = t.load(db, person)
    led = t.ledger(book, last, now)
    run = t.running(book, now)
    outs = [r for r in book.live if r.kind == "out" and r.day == today]
    # Heute = der Tag des laufenden Blocks (eine Nachtschicht gehört zum Vortag).
    shift = run.day if run is not None else today
    tday = led.days.get(shift)
    since = None
    if run is not None:
        since = t.clock(run.at) if run.day == today else f"gestern {t.clock(run.at)}"
    full_today = (lambda a: a is not None and a.minutes is None)(t.absence_on(book, today))
    ds = _day_soll(book, today)
    month_days = []
    d = first
    while d <= last:
        month_days.append(_day(book, actor, led.days.get(d) or t.Day(d), today, now))
        d += timedelta(days=1)
    opened = [x for x in sorted(led.days) if led.days[x].open and today - timedelta(14) <= x < today]
    return TimeView(
        person_object_id=person.object_id, has_contract=bool(book.contracts), now=now,
        today=today, present_since=since,
        last_out=t.clock(max(r.at for r in outs)) if outs else None,
        # Der Balken: gearbeitet plus Absenz (ein Ferientag ist erfüllt) gegen das Soll.
        today_ist=round(tday.ist + tday.credit) if tday else 0,
        today_soll=round(tday.soll) if tday else 0,
        account=round(led.account), vacation=round(led.vacation),
        vacation_days=round(led.vacation / ds, 1) if ds else None, day_soll=round(ds),
        born=person.date_of_birth is not None,
        # Stempeln geht, wo es einen Vertrag gibt – an einem ganztägigen Absenztag nur noch
        # das «Gehen» einer laufenden Schicht.
        can_stamp=t.may_see(actor, person) and (run is not None or (
            t.contract_on(book, today) is not None and not full_today)),
        is_admin=policy.is_admin(actor),
        contracts=_contracts(db, book, led, today),
        bookings=[BookingOut(id=r.id, day=r.day, art=r.art, note=r.note or "",
                             minutes=r.minutes or 0,
                             vacation_minutes=r.vacation_minutes or 0,
                             by=book.names.get(r.created_by or 0),
                             voidable=t.voidable(book, actor, r, today))
                  for r in sorted((r for r in book.live if r.kind == "booking"),
                                  key=lambda r: (r.day, r.id))],
        month=f"{first:%Y-%m}", days=month_days,
        default_day=opened[-1] if opened else today,
        tasks=[TaskOut(kind=k, day=x, label=label, age=(today - x).days)
               for k, x, label in led.tasks],
        vocab=vocab(t.proof_rules(book, today)), overtime=overtime(book, led, today),
        vacation_year=_vacation_year(book, led, today),
        vacation_legal=tk.legal_weeks_label(person.date_of_birth, today),
        normal_minutes=t.normal_minutes(db, _company_of(book, person, today), today),
        ahv_waiver=_ahv_waiver(db, person, today))


def _vacation_year(book: t.Book, led: t.Ledger, today: date) -> Optional[VacationYearOut]:
    v = t.vacation_year(book, led, today)
    if v is None:
        return None
    return VacationYearOut(year=v.year, carry=round(v.carry), entitled=round(v.entitled),
                           booked=round(v.booked), used=round(v.used), planned=round(v.planned),
                           free=round(v.free))


def _company_of(book: t.Book, person: UserProfile, today: date) -> Optional[int]:
    """Die Gesellschaft des Vertrags heute (sonst des jüngsten, sonst die der Person)."""
    c = t.contract_on(book, today) or (book.contracts[-1] if book.contracts else None)
    return (c.company_object_id if c is not None else None) or person.company_object_id


def _ahv_waiver(db: Session, person: UserProfile, today: date) -> bool:
    """►► **Steht das Feld «Verzicht auf den AHV-Freibetrag» da?** – nur, wenn die Person das
    Referenzalter bis Ende dieses Jahres erreicht oder erreicht hat (``payroll.ahv_waiver_matters``). ◄◄"""
    from ..domain import payroll as pr
    from . import staff_facts
    if person.date_of_birth is None:
        return False
    sex = staff_facts.at(db, person.object_id, "sex", today)
    return pr.ahv_waiver_matters(person.date_of_birth,
                                 (sex.value or {}).get("sex") if sex is not None else None,
                                 date(today.year, 12, 31))


def _month(month: Optional[str], today: date) -> date:
    if month:
        try:
            y, m = (int(x) for x in month.split("-"))
            return date(y, m, 1)
        except ValueError:
            pass
    return today.replace(day=1)
