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
from . import leaving, people, timekeeping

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


def leave_in(db: Session, person: UserProfile, book: timekeeping.Book, rows, company: int,
             month: date) -> Optional[Leave]:
    """►► **Liegt der Austritt der Person in diesem Monat?** ◄◄ A aus ``leaving.exit_day`` (die
    Kündigung; ohne sie der Austrittsvertrag); die Art aus der Kündigung, sonst aus dem Vertrag."""
    a = leaving.exit_day(db, person, book, rows)
    if a is None or (a.year, a.month) != (month.year, month.month):
        return None
    c = timekeeping.contract_on(book, a)
    if not timekeeping.has_wage(c) or c.company_object_id != company:
        return None
    n = leaving.announced(db, person, book=book, rows=rows)
    if n is not None:
        return Leave(a, n.notice.by, n.notice.immediate, bool(n.value.get("deduct_ok")))
    after = next((x for x in book.contracts if x.valid_from == a + timedelta(days=1)), None)
    return Leave(a, (after.exit_kind if after else None) or "employee")


def clip(secs: list[pr.Section], day: date) -> list[pr.Section]:
    """Die Vertragsabschnitte bis und mit A."""
    return [dataclasses.replace(s, end=min(s.end, day)) for s in secs if s.start <= day]


def closing(book: timekeeping.Book, day: date, now: Optional[datetime] = None) -> tuple[int, int]:
    """►► **Der Schlussstand am Ende von A** – (Stundenkonto, Ferien) in Minuten. ◄◄ Ferien
    ausdrücklich **Übertrag + Anspruch anteilig bis A − bezogen** (``timekeeping.vacation_until``) –
    nie der Stand des Kontos, der den ganzen Jahresanspruch trägt. Das Stundenkonto: ist A vorbei,
    der Stand am Anfang von A + 1; sonst die Vorschau – der Stand von heute und die Buchungen bis A
    (gearbeitet wird nach Plan). Ändert sich danach etwas, ist es ein Nachlauf (``Korrektur nötig``)."""
    now = now or clock.utcnow()
    today = clock.local_day(now)
    after = day + timedelta(days=1)
    led = timekeeping.ledger(book, after, now)
    vac = timekeeping.vacation_until(book, led, day)
    if after <= today:
        return round(led.opening[after][0]), round(vac)
    acc = led.opening[today][0] + sum(r.minutes or 0 for r in book.live
                                      if r.kind == "booking" and today <= r.day <= day)
    return round(acc), round(vac)


def final_in(book: timekeeping.Book, leave: Leave) -> pr.FinalIn:
    """►► **Was die Schlussabrechnung weiss** – Schlussstand, Vertrag am Tag A und die
    zuschlagspflichtige Überzeit bis A (sie wird zuerst ausbezahlt; alles mit 125 %). ◄◄"""
    c = timekeeping.contract_on(book, leave.day)
    first = timekeeping.first_of(book, c) or c
    start = first.service_from or first.valid_from
    acc, vac = closing(book, leave.day)
    led = timekeeping.ledger(book, leave.day + timedelta(days=1), clock.utcnow())
    due = pt.overtime_due(timekeeping.week_ist(led, pr.TAKEOVER, leave.day + timedelta(days=1)),
                          c.arg_group)
    return pr.FinalIn(leave.day, leave.by, vac, acc, Decimal(c.monthly_wage), c.weekly_minutes,
                      bool(c.thirteenth), due, max(start, date(leave.day.year, 1, 1)),
                      leave.immediate, leave.deduct)


def time_until(book: timekeeping.Book, company: int, month: date, day: date,
               t: Optional[pt.TimeIn]) -> Optional[pt.TimeIn]:
    """►► **Die Zeit von M−1 und von M bis A** – je Absenz EINE (dieselbe Wurzel über beide
    Monate, sonst zählte das Budget doppelt), die Auszahlungen von M bis A dazu. ◄◄"""
    from . import payroll_time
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
    led = timekeeping.ledger(book, day + timedelta(days=1), clock.utcnow())
    pays = [p for p in payroll_time.payouts(book, led, company, month) if p.day <= day]
    return dataclasses.replace(t, absences=list(merged.values()), payouts=t.payouts + pays)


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


def cut_days(book: timekeeping.Book, year: int, until: date) -> list[tuple[date, Decimal]]:
    """Je Kalendertag des Jahres bis ``until`` der Grad einer Absenz, die kürzt."""
    from . import payroll_time
    out: list[tuple[date, Decimal]] = []
    spans = [(a.day, a.until or a.day) for a in timekeeping.absences(book) if a.art in CUT_ARTS]
    if not any(a <= until and b >= date(year, 1, 1) for a, b in spans):
        return out                  # keine Absenz, die kürzt – nicht 365 Tage einzeln fragen
    d = max(date(year, 1, 1), min(a for a, _b in spans))
    while d <= until:
        a = timekeeping.covering(book, d) or payroll_time.bridged(book, d, CUT_ARTS)
        c = timekeeping.contract_on(book, d)
        if a is not None and a.art in CUT_ARTS and c is not None and c.weekly_minutes:
            out.append((d, payroll_time.grade(c, a)))
        d += timedelta(days=1)
    return out


def cut(book: timekeeping.Book, year: int, until: date) -> Optional[Cut]:
    """►► **Die Ferienkürzung des Jahres bis ``until``** (Soll §2) – ``None`` ohne Anstellung. ◄◄
    Tage = Σ Grad; n = ⌊Tage ÷ 30⌋; Kürzung = ⌊(n − 1) ÷ 12 × Wochen × Wochenminuten⌋ (der Vertrag
    am Tag ``until``). Offen, solange sie grösser ist als die gebuchten ``vacation_cut`` des Jahres
    und seit der Stufe keine Buchung (auch 0, «nicht gekürzt») entschied."""
    c = timekeeping.contract_on(book, until)
    if c is None or not c.weekly_minutes:
        return None
    total, months, since = Decimal(0), 0, None
    for d, g in cut_days(book, year, until):
        total += g
        if int(total // 30) > months:
            months = int(total // 30)
            if months >= 2:
                since = d
    minutes = pr.vacation_cut(months, timekeeping.vacation_weeks(book, c, until), c.weekly_minutes)
    rows = [r for r in book.live if r.kind == "booking" and r.art == tk.VACATION_CUT
            and r.day.year == year]
    booked = -sum(r.vacation_minutes or 0 for r in rows)
    decided = since is not None and any(r.day >= since for r in rows)
    return Cut(year, total, months, minutes, booked, since, decided)


# ─── Aufgaben des Austritts (Soll ``d3_soll.md`` §5) ──────────────────────────────────────

@dataclass
class Due:
    """Eine Aufgabe an der Person, Abschnitt «Lohn» – nur der Admin, ohne Beträge."""
    key: str
    person: int
    day: date


#: Unter 8 h je Woche keine Nichtberufsunfall-Versicherung, also keine Abredeversicherung.
NBU_MINUTES = 8 * 60
REFERENCE_FIELD, UVG_FIELD = "staff.reference", "staff.uvg"


def _paper(db: Session, person: int, field: str, part: str) -> Optional[bool]:
    """Das Papier im Feld: ``None`` keins, ``False`` da, ``True`` von Hand unterschrieben (der
    Scan löste es ab – dieselbe Regel wie beim Arbeitsvertrag)."""
    from ..models import Document, DocumentRef
    from . import documents
    ids = [d for (d,) in db.query(DocumentRef.document_id).join(
        Document, Document.id == DocumentRef.document_id).filter(
        DocumentRef.object_id == person, DocumentRef.field == field, DocumentRef.part == part,
        DocumentRef.is_active.is_(True), Document.deleted_at.is_(None)).all()]
    if not ids:
        return None
    return any(v is not None for v in documents.hanging_at(db, ids).values())


def _held_by(db: Session, person: int) -> bool:
    """Liegt noch ein Stück bei der Person (Ort = sie)? – die Rückgabe (Werkzeug, Schlüssel …)."""
    from . import places
    return places.holds_any(db, person)


def due(db: Session, staff: list[UserProfile], today: Optional[date] = None) -> list[Due]:
    """►►► **Was der Admin beim Austritt tun muss** – Schlussabrechnung, Abmeldungen PK · FAK ·
    Suva, Abredeversicherung, Rückgabe, Zugang beenden, Arbeitszeugnis, Lohnnachgenuss; dazu die
    Ferienkürzung jeder Anstellung und was an der Kündigung nicht mehr stimmt. ◄◄◄ Abgeleitet,
    nichts gespeichert; ohne Beträge."""
    from . import payroll, payroll_time, staff_facts
    today = today or clock.today()
    out: list[Due] = []
    everyone = {p.object_id: p for p in staff}
    for oid in sorted(_with_exit(db) | set(everyone)):
        person = everyone.get(oid) or people.by_object_id(db, oid)
        if person is None:
            continue
        book = timekeeping.load(db, person)
        if not any(timekeeping.has_wage(c) for c in book.contracts):
            continue
        rows = staff_facts.rows_of(db, oid)
        a = leaving.exit_day(db, person, book, rows)
        out += _cut_due(book, oid, a, today)
        out += _notice_due(db, person, book, rows, a)
        if a is None or a.year < pr.TAKEOVER.year:
            continue
        out += _exit_due(db, person, book, rows, a, today, payroll, payroll_time)
    return out


def _notice_due(db: Session, person: UserProfile, book: timekeeping.Book, rows,
                a: Optional[date]) -> list[Due]:
    """►► **Was an der Kündigung nicht mehr stimmt** (Prüfung 15.12.2026): sie ist nichtig geworden
    (eine nachgetragene Sperrfrist – frühestens am Tag ``earliest`` neu kündigen, ``pay-void``) · der
    Austrittsvertrag passt nicht mehr zu A (``pay-exit-contract``, an seinem Stichtag) · befristet,
    aber die Person stempelt nach A (OR 334 Abs. 2: das Verhältnis gilt als unbefristet,
    ``pay-fixed-over``). ◄◄"""
    oid = person.object_id
    out: list[Due] = []
    n = leaving.announced(db, person, book=book, rows=rows)
    if n is not None and n.exit.void:
        out.append(Due(f"pay-void:{oid}", oid, n.exit.earliest or n.notice.received))
    wrong = leaving.contract_mismatch(db, person, book, rows)
    if wrong is not None:
        out.append(Due(f"pay-exit-contract:{oid}", oid, wrong))
    if n is not None and n.notice.by == "fixed_end" and a is not None:
        over = [r.day for r in book.live if r.kind == "in" and r.day > a]
        if over:
            out.append(Due(f"pay-fixed-over:{oid}", oid, min(over)))
    return out


#: Die Lohnart des Lohnnachgenusses (OR 338 Abs. 2, Lohnausweis Ziffer 4) – die Aufgabe nennt sie.
DEATH_ART = "death_pay"


def death_paid(db: Session, person: int) -> bool:
    """Steht der Lohnnachgenuss als Zeile von Hand (``death_pay``, nicht zurückgenommen) da?"""
    from . import payroll
    return any(x.art == DEATH_ART and v is None for x, v in payroll.lines_with_voids(db, person))


def correction_open(db: Session, person: UserProfile, year: int) -> bool:
    """►► **Ist für diese Person und dieses Jahr ein Nachlauf offen?** ◄◄ Eine Schlussabrechnung des
    Jahres steht in einer Zahlungsdatei, rechnet heute aber anders (eine Zeile von Hand, eine
    Buchung, eine Absenz kam danach) – oder hält heute an. Der Lohnausweis des Jahres wartet darauf;
    die Aufgabe «Nachlauf» an der Person (``pay-late``). Den Nachlauf als Differenz rechnet das ERP
    noch nicht (Soll §5) – heute heisst offen: von Hand richtigstellen."""
    from . import payroll
    for s in payroll.slips(db, person=person.object_id, year=year):
        if s.kind != "final" or s.id not in payroll.filed_slips(db, s.company_object_id, s.month):
            continue
        if payroll.compute(db, person, s.company_object_id, s.month).checksum != s.checksum:
            return True
    return False


def _with_exit(db: Session) -> set[int]:
    """Wer eine Kündigung hat – auch wer nach dem Austritt nicht mehr Personal ist."""
    from ..models import StaffFact
    return {o for (o,) in db.query(StaffFact.person_object_id).filter(
        StaffFact.kind == "notice").distinct().all()}


def open_cuts(book: timekeeping.Book, a: Optional[date], today: date) -> list[tuple[Cut, date]]:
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


def _cut_due(book: timekeeping.Book, oid: int, a: Optional[date], today: date) -> list[Due]:
    return [Due(f"pay-cut:{oid}:{c.year}", oid, end) for c, end in open_cuts(book, a, today)]


def _exit_due(db: Session, person: UserProfile, book, rows, a: date, today: date,
              payroll, payroll_time) -> list[Due]:
    from ..domain import policy
    oid = person.object_id
    c = timekeeping.contract_on(book, a)
    company = c.company_object_id if c is not None else None
    out: list[Due] = []
    month = a.replace(day=1)
    if company is not None:
        valid = payroll.slips(db, company=company, person=oid, month=month)
        filed = payroll.filed_slips(db, company, month)
        if not valid or valid[-1].kind != "final" or valid[-1].id not in filed:
            pay = Leave(a, "").payday(payroll.holidays_of(db, company, a.year))
            out.append(Due(f"pay-final:{oid}:{month:%Y-%m}", oid, pay))
        elif correction_open(db, person, a.year):
            out.append(Due(f"pay-late:{oid}:{month:%Y-%m}", oid, a))
    done = payroll_time._registered(db, oid)
    year = [r for r in rows if r.valid_from <= a and r.confirmed_by is not None]
    if any(r.kind == "bvg" and r.value and float(r.value.get("employee") or 0) > 0 for r in year) \
            and "staff:pk-out" not in done:
        out.append(Due(f"pay-pk-out:{oid}", oid, a))
    if any(r.kind == "allowance" and r.value and r.value.get("kind") not in (None, "none")
           for r in year) and "staff:fak-out" not in done:
        out.append(Due(f"pay-fak-out:{oid}", oid, a))
    for x in timekeeping.absences(book):
        root = book.root(x)
        if x.art == "unfall" and x.day <= a <= (x.until or x.day) and \
                f"staff:suva-{root}-out" not in done:
            out.append(Due(f"pay-suva-out:{oid}:{root}", oid, a))
    if c is not None and c.weekly_minutes >= NBU_MINUTES and _paper(db, oid, UVG_FIELD, "staff:uvg") is None:
        out.append(Due(f"pay-uvg:{oid}", oid, a))
    if _held_by(db, oid):
        out.append(Due(f"pay-return:{oid}", oid, a))
    if today > a and policy.is_staff(person):
        out.append(Due(f"pay-access:{oid}", oid, a + timedelta(days=1)))
    n = leaving.announced(db, person, book=book, rows=rows)
    if n is not None and n.notice.by == "death":
        if "staff:death-pay" not in done and not death_paid(db, oid):
            out.append(Due(f"pay-death:{oid}", oid, a))
    elif _paper(db, oid, REFERENCE_FIELD, "staff:reference") is not True:
        out.append(Due(f"pay-reference:{oid}", oid, a))
    return out


def uvg_until(db: Session, person: UserProfile, book: timekeeping.Book, a: date) -> date:
    """►► **Tag N «Nachdeckung endet»** – aus der Schlussabrechnung (fiel der Lohn vorher unter die
    Hälfte, H4), sonst A + 31 (``pr.nbu_until``, EINE Regel). ◄◄"""
    from . import payroll
    c = timekeeping.contract_on(book, a)
    if c is not None:
        pm = payroll.compute(db, person, c.company_object_id, a.replace(day=1))
        n = ((pm.slip or {}).get("sums") or {}).get("nbu_until")
        if n:
            return date.fromisoformat(n)
    return pr.nbu_until(a, None)


def uvg_paper(db: Session, actor: UserProfile, person: UserProfile):
    """►►► **Das Papier «Abredeversicherung» ablegen** – fest, ohne Betrag, im Feld ``staff.uvg`` an
    der Person mit ihrem Schloss (d3_recht §6). ◄◄◄ Nur der Admin; nur mit Austritt und NBU (≥ 8 h
    je Woche am Austritt). Damit ist die Aufgabe «Abredeversicherung» erledigt."""
    from ..domain import policy
    from ..domain.errors import Invalid
    from . import address_book, documents, payroll_docs, sites, staff_facts
    policy.require(actor, "pay.admin")
    book = timekeeping.load(db, person)
    a = leaving.exit_day(db, person, book)
    if a is None:
        raise Invalid(f"«{person.display_name}» hat keinen Austritt – zuerst die Kündigung erfassen.",
                      field="object_id")
    c = timekeeping.contract_on(book, a)
    if c is None or c.weekly_minutes < NBU_MINUTES:
        raise Invalid(f"«{person.display_name}» arbeitet am Austritt unter 8 Stunden je Woche – ohne "
                      f"Nichtberufsunfall-Versicherung gibt es keine Abredeversicherung.", field="object_id")
    firm = sites.by_object_id(db, c.company_object_id)
    owner = sites.legal_name(firm)
    home = address_book.default(db, person.id, "delivery", address_book.PRIVATE)
    lines = [person.display_name] + ([home.street1, f"{home.zip} {home.city}".strip()] if home else [])
    html = payroll_docs.uvg_html(
        person=[x for x in lines if x], employer=owner,
        sender=f"{owner} · {firm.zip_code or ''} {firm.city or ''}".strip(), exit_day=a,
        until=uvg_until(db, person, book, a), today=clock.today())
    doc, _ = documents.file(db, raw=html.encode("utf-8"), filename=f"abredeversicherung-{a:%Y-%m-%d}.html",
                            mime="text/html", art="Abredeversicherung", name="Abredeversicherung",
                            source="pay", refs=[], actor=actor, viewers=[person.object_id])
    staff_facts.lock(db, doc, person)
    documents.set_field(db, document_object_id=doc.object_id, object_id=person.object_id,
                        part="staff:uvg", field=UVG_FIELD)
    return doc
