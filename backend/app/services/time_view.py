"""Zeiterfassung – was die Karte zeigt: EINE Antwort für Kopf, Konto, Monat und Tag.

Jede Zahl kommt aus ``time_ledger.ledger`` (gerechnet, nie gespeichert); hier wird sie nur
in die Form gebracht, die über die API-Grenze geht.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from ..domain import timekeeping as tk
from ..models import TimeEntry, UserProfile
from ..schemas.timekeeping import (
    AbsenceOut, ArtOut, BookingOut, ContractOut, DayOut, EmployerOut, HintOut, Mark, OvertimeOut,
    StampOut,
    TaskOut, TimeVocab, TimeView, VacationYearOut, WorkOut,
)
from . import employment, task_time, time_book, time_entries, time_ledger
from ..domain import policy
from ..core import clock


def vocab() -> TimeVocab:
    """Die Wörter der Zeiterfassung."""
    return TimeVocab(
        arts=[ArtOut(key=a.key, label=a.label, icon=a.icon, effect=a.effect,
                     effect_label=tk.EFFECTS[a.effect][0], effect_tip=tk.EFFECTS[a.effect][1],
                     proof=a.proof, proof_from=tk.proof_from(a))
              for a in tk.ARTS],
        hints=[HintOut(key=k, label=v[0], tone=v[1], icon=v[2]) for k, v in tk.HINTS.items()],
        texts=tk.TEXTS, correction_days=tk.CORRECTION_DAYS, week_max=tk.WEEK_MAX,
        booking_arts=dict(tk.BOOKING_ARTS))


def overtime(book: time_book.Book, led: time_ledger.Ledger, today: date) -> list[OvertimeOut]:
    """►► **Überzeit je Jahr** (ArG Art. 12 Abs. 2: höchstens 170 h) – seit 2027, nur mit
    Lohnvertrag, für jede Person (über 45 h je Woche, ``payroll_time.overtime_weeks``). ◄◄"""
    from ..domain import payroll as pr
    from ..domain import payroll_time as pt
    c = time_book.wage_contract(book, today)
    if c is None:
        return []
    years = pt.overtime_weeks(time_ledger.week_ist(led, pr.TAKEOVER, today))
    return [OvertimeOut(year=y, minutes=m, max_minutes=pt.OVERTIME_YEAR_MAX * 60)
            for y, m in sorted(years.items())]


def _when(book: time_book.Book, r: TimeEntry) -> tuple[str, str]:
    by = book.names.get(r.created_by or 0, "?")
    return by, clock.stamp(r.created_at)


def _mark(book: time_book.Book, r: TimeEntry) -> Optional[Mark]:
    """«geändert» · «nachgetragen» · «durch …» – die Einzelheiten stehen im Hover."""
    by, at = _when(book, r)
    old = book.replaced.get(r.id)
    if old is not None and old.at is not None:
        n, x = 1, old
        while book.replaced.get(x.id) is not None:
            n, x = n + 1, book.replaced[x.id]
        times = f" ({n}×)" if n > 1 else ""
        return Mark(kind="changed", label="geändert",
                    tip=f"Vorher {time_book.clock(old.at)}, geändert von {by}, {at}{times}")
    if r.source == "manual":
        return Mark(kind="added", label="nachgetragen", tip=f"Nachgetragen von {by}, {at}")
    if r.created_by and r.created_by != book.person.id:
        return Mark(kind="by", label=f"durch {by}", tip=f"Gestempelt von {by}, {at}")
    return None


def _absence(book: time_book.Book, actor: UserProfile, a: TimeEntry, d: date, today: date) -> AbsenceOut:
    under = None
    for o in time_book.absences(book):
        if book.root(o) < book.root(a) and o.day <= d <= (o.until or o.day) and \
                (under is None or book.root(o) > book.root(under)):
            under = o
    replaces = None
    if under is not None:
        label = tk.ART_BY_KEY[under.art].label if under.art in tk.ART_BY_KEY else under.art
        replaces = (f"Ersetzt «{label} {under.day:%d.%m.}–{(under.until or under.day):%d.%m.%Y}» "
                    f"an diesem Tag")
    due = time_book.proof_due(book, a)
    earliest = time_entries.end_from(book, a)
    note = None
    if earliest is not None and time_entries.absence_closed(book, a.day):
        note = (f"Bis zum {clock.day(earliest)} ist abgeschlossen – das Ende lässt sich frühestens "
                f"auf diesen Tag setzen.")
    return AbsenceOut(
        id=a.id, art=a.art or "", day=a.day, until=a.until or a.day, event_day=a.event_day,
        minutes=a.minutes,
        minutes_on_day=time_book.absence_minutes(book, a, d), note=a.note,
        proof_url=time_book.proof_url(book, a), proof_needed=due is not None,
        proof_missing=due is not None and due <= today and not time_book.has_proof(book, a),
        replaces=replaces, can_void=not time_entries.absence_closed(book, a.day),
        end_from=earliest, end_note=note)


def _day(book: time_book.Book, actor: UserProfile, day: time_ledger.Day, today: date, now,
         work: list[WorkOut]) -> DayOut:
    d = day.d
    missing = {b.start.id for b in day.blocks if b.end is None and not time_book.is_running(b, now)}
    stamps = sorted((s for b in day.blocks for s in (b.start, b.end) if s is not None),
                    key=lambda s: s.at)
    hired = time_book.contract_on(book, d) is not None
    stamps_locked = hired and time_book.stamp_closed(book, actor, d, today)
    absences_locked = hired and time_entries.absence_closed(book, d)
    return DayOut(
        day=d, workday=time_book.is_workday(book, d), holiday=time_book.holiday(book, d),
        soll=day.soll, ist=day.ist, pause_deducted=day.pause_deducted, credit=day.credit,
        today=d == today, future=d > today,
        locked=stamps_locked and absences_locked, stamps_locked=stamps_locked,
        absences_locked=absences_locked,
        open=day.open, hints=day.hints,
        stamps=[StampOut(id=s.id, kind=s.kind, at=s.at, time=time_book.clock(s.at), mark=_mark(book, s),
                         missing_out=s.id in missing) for s in stamps],
        absence=_absence(book, actor, day.absence, d, today) if day.absence else None,
        work=work, may_assign=bool(work) and actor.object_id == book.person.object_id
        and not time_book.stamp_closed(book, actor, d, today))


def _contracts(db: Session, book: time_book.Book, led: time_ledger.Ledger, today: date) -> list[ContractOut]:
    current = None
    for c in book.contracts:
        if c.valid_from <= today:
            current = c
    from . import staff_facts
    papers = staff_facts.contract_papers(db, book.person.object_id,
                                         [c.id for c in book.contracts])
    born = book.person.date_of_birth
    out = []
    for c in book.contracts:
        paper = papers.get(c.id)
        end = time_book.closes(book, c)
        state = "planned" if c.valid_from > today else (
            "ended" if end is not None and end < today and c is current else
            "current" if c is current else "replaced")
        closing = led.closings.get(end) if end is not None else None
        out.append(ContractOut(
            id=c.id, valid_from=c.valid_from, weekly_minutes=c.weekly_minutes,
            workdays=tk.days_of(c.workdays), vacation_weeks=c.vacation_weeks,
            state=state,
            closing_day=end,
            closing_account=closing[0] if closing else None,
            closing_vacation=closing[1] if closing else None,
            contract_document=paper.document if paper else None,
            contract_signed=paper.signed if paper else None,
            vacation_legal=tk.legal_weeks_label(born, c.valid_from),
            **_employment(db, book, c, today, papers)))
    return out


def _employment(db: Session, book: time_book.Book, c, today: date, papers: Optional[dict] = None) -> dict:
    """Die Lohnseite eines Vertrags samt dem, was aus ihr folgt (Soll D1 §C.2) – die Probezeit, die
    gilt (ohne unterschriebenen Vertrag 1 Monat, ``payroll.probation_in_force``), und die
    Kündigungsfrist nach Gesetz im heutigen Dienstjahr."""
    from ..domain import payroll as pr
    out: dict = {f: getattr(c, f) for f in pr.CONTRACT_COLUMNS}
    out["can_correct"] = employment.correction_problem(book, c) is None
    n = employment.normal_minutes(db, time_book.company_id(book.person), c.valid_from)
    if n:
        out.update(pensum=pr.pensum(c.weekly_minutes, n).quantize(Decimal("0.1")),
                   wage_100=pr.wage_100(c.monthly_wage, c.weekly_minutes, n))
    out["hourly_rate"] = pr.hourly_rate(c.monthly_wage, c.weekly_minutes, bool(c.thirteenth))
    first = time_book.first_of(book, c)
    warnings = employment.contract_warnings(c, n)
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
    # Jeder Vertrag mit dieser Abrede braucht sein eigenes unterschriebenes Papier (Schriftform).
    own = (papers or {}).get(c.id)
    if c.overtime_included and (own is None or own.signed is None):
        warnings.append("Überstunden sind erst mit dem unterschriebenen Vertrag abgegolten (OR 321c Abs. 3).")
    out["warnings"] = warnings
    return out


def _day_soll(book: time_book.Book, today: date) -> int:
    """Ein «Tag» der Ferienanzeige: das Tagessoll des aktuellen (sonst letzten) Vertrags."""
    c = time_book.contract_on(book, today)
    if c is None:
        past = [x for x in book.contracts if x.valid_from <= today]
        c = past[-1] if past else (book.contracts[0] if book.contracts else None)
    return time_book.daily_soll(c) if c is not None else 0


def view(db: Session, actor: UserProfile, person: UserProfile, month: Optional[str]) -> TimeView:
    """►►► **Die Zeiterfassung einer Person** – Kopf, Konto, Verträge, ein Monat. ◄◄◄"""
    now = clock.utcnow()
    today = clock.local_day(now)
    first = _month(month, today)
    last = clock.month_end(first)
    book = time_book.load(db, person)
    led = time_ledger.ledger(book, last, now)
    run = time_book.running(book, now)
    outs = [r for r in book.live if r.kind == "out" and r.day == today]
    # Heute = der Tag des laufenden Blocks (eine Nachtschicht gehört zum Vortag).
    shift = run.day if run is not None else today
    tday = led.days.get(shift)
    since = None
    if run is not None:
        since = time_book.clock(run.at) if run.day == today else f"gestern {time_book.clock(run.at)}"
    full_today = (lambda a: a is not None and a.minutes is None)(time_book.absence_on(book, today))
    ds = _day_soll(book, today)
    work = task_time.by_day(db, person, first, last, now)
    month_days = []
    d = first
    while d <= last:
        month_days.append(_day(book, actor, led.days.get(d) or time_ledger.Day(d), today, now, work.get(d, [])))
        d += timedelta(days=1)
    tasks = time_ledger.tasks(book, now, late=policy.may(actor, "time.late"))
    lacking = [x for k, x, _ in tasks if k != "proof"]
    return TimeView(
        person_object_id=person.object_id, has_contract=bool(book.contracts), now=now,
        today=today, present_since=since,
        last_out=time_book.clock(max(r.at for r in outs)) if outs else None,
        # Der Balken: gearbeitet plus Absenz (ein Ferientag ist erfüllt) gegen das Soll.
        today_ist=tday.ist + tday.credit if tday else 0,
        today_soll=tday.soll if tday else 0,
        account=led.account, vacation=led.vacation,
        vacation_days=round(led.vacation / ds, 1) if ds else None, day_soll=ds,
        born=person.date_of_birth is not None,
        # Stempeln geht, wo es einen Vertrag gibt – an einem ganztägigen Absenztag nur noch
        # das «Gehen» einer laufenden Schicht.
        can_stamp=time_book.may_see(actor, person) and (run is not None or (
            time_book.contract_on(book, today) is not None and not full_today)),
        is_admin=policy.is_admin(actor),
        contracts=_contracts(db, book, led, today),
        bookings=[BookingOut(id=r.id, day=r.day, art=r.art, note=r.note or "",
                             minutes=r.minutes or 0,
                             vacation_minutes=r.vacation_minutes or 0,
                             by=book.names.get(r.created_by or 0),
                             voidable=time_entries.voidable(book, actor, r, today))
                  for r in sorted((r for r in book.live if r.kind == "booking"),
                                  key=lambda r: (r.day, r.id))],
        month=f"{first:%Y-%m}", days=month_days,
        default_day=lacking[-1] if lacking else today,
        tasks=[TaskOut(kind=k, day=x, label=label, age=(today - x).days)
               for k, x, label in tasks],
        vocab=vocab(), overtime=overtime(book, led, today),
        vacation_year=_vacation_year(book, led, today),
        vacation_legal=tk.legal_weeks_label(person.date_of_birth, today),
        normal_minutes=employment.normal_minutes(db, time_book.company_id(person), today),
        employers=_employers(db, book),
        ahv_waiver=_ahv_waiver(db, person, today))


def _vacation_year(book: time_book.Book, led: time_ledger.Ledger, today: date) -> Optional[VacationYearOut]:
    v = time_ledger.vacation_year(book, led, today)
    if v is None:
        return None
    return VacationYearOut(year=v.year, carry=v.carry, entitled=v.entitled, booked=v.booked,
                           used=v.used, planned=v.planned, free=v.free)


def _employers(db: Session, book: time_book.Book) -> list[EmployerOut]:
    """Die Firma der Person (mit Vertrag) und jede Gesellschaft ihrer Abrechnungen."""
    from ..models import CompanySettings, WageSlip
    ids = list(dict.fromkeys(
        ([time_book.company_id(book.person)] if book.contracts and time_book.company_id(book.person) else [])
        + sorted(c for (c,) in db.query(WageSlip.company_object_id).filter(
            WageSlip.person_object_id == book.person.object_id).distinct().all())))
    names = {c.object_id: c.company_name or "" for c in
             db.query(CompanySettings).filter(CompanySettings.object_id.in_(ids)).all()} if ids else {}
    return [EmployerOut(object_id=i, name=names.get(i, "")) for i in ids]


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
