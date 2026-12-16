"""Zeiterfassung – rechnen und schreiben (docs/zeiterfassung-spezifikation.md).

►►► **Gespeichert wird nur, was ein Mensch eingibt; alles andere wird gerechnet.** ◄◄◄
Stundenkonto, Ferienguthaben, Hinweise, offene Tage und fehlende Nachweise sind
Ableitungen aus Vertrag, Einträgen und Feiertagen (``Ledger``). Keine Spalte trägt eine
Summe – es gibt also keine zweite Wahrheit, die veralten könnte.

►►► **Eine Schreibstelle** (``record``, wie ``process._pass``). ◄◄◄ Jeder Stempel, jede
Absenz, jede Buchung und jede Rücknahme geht hier durch: die Person wird gesperrt
(``FOR UPDATE``), die Regel geprüft (``entry_problem`` ↔ ``assert_entry``), dann **ein**
neuer Eintrag geschrieben. Geändert oder gelöscht wird nie – das verbietet zusätzlich ein
Trigger in der Datenbank (``domain/log.append_only_sql``).
"""

from __future__ import annotations

import calendar
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core import clock as _clock
from ..core.clock import ZONE
from ..domain import payroll as pr
from ..domain import timekeeping as tk
from ..models import CompanySettings, Holiday, TimeContract, TimeEntry, UserProfile
from . import people, sites
from ..domain.errors import Conflict, Forbidden, Invalid, NotFound, Rejected
from ..domain import policy


def instant(d: date, minute: int, fold: int = 0) -> datetime:
    """Tag + Minute in Europe/Zurich → Zeitpunkt (UTC); richtig auch an der Zeitumstellung.
    ``fold=1`` ist die zweite Fassung einer Uhrzeit, die es im Herbst zweimal gibt."""
    return datetime.combine(d, time(minute // 60, minute % 60, fold=fold),
                            ZONE).astimezone(timezone.utc)


def exists(d: date, minute: int) -> bool:
    """Gibt es diese Uhrzeit an diesem Tag? Nicht in der Frühlings-Lücke (02:00–03:00)."""
    back = instant(d, minute).astimezone(ZONE)
    return back.date() == d and back.hour * 60 + back.minute == minute


def clock(at: datetime) -> str:
    return at.astimezone(ZONE).strftime("%H:%M")


# ─── Was zu einer Person geladen wird ───────────────────────────────────────────────

@dataclass
class Book:
    person: UserProfile
    contracts: list[TimeContract]
    #: Alle Einträge der Person (auch ersetzte) – die Vorgeschichte einer Zeile.
    rows: list[TimeEntry]
    #: Was heute gilt: nicht ersetzt, keine Rücknahme.
    live: list[TimeEntry]
    replaced: dict[int, TimeEntry]          # neuer Eintrag → der, den er ersetzt hat
    holidays: dict[tuple[int, date], str]   # (Gesellschaft, Tag) → Name
    names: dict[int, str]                   # user_profiles.id → Name
    #: Nachweise: Wurzel der Ersatzkette einer Absenz → Link der Datei (Feld ``time.proof``).
    proofs: dict[int, Optional[str]] = field(default_factory=dict)
    #: Monate, deren Abrechnung der Person in einer Zahlungsdatei steht (Lohn 2b) – eine
    #: Auszahlung, die dort bezahlt wird, nimmt man nicht mehr zurück.
    filed: set[date] = field(default_factory=set)
    #: ►► **Das Ende jeder Anstellung** – der Austrittstag A aus der Kündigung (Personalangabe
    #: ``notice``, ``leaving.ends``), aufsteigend. Nach A gilt kein Vertrag mehr (``contract_on``);
    #: ein Vertrag mit späterem Stichtag ist ein Wiedereintritt. ◄◄
    ends: tuple[date, ...] = ()

    def root(self, r: TimeEntry) -> int:
        """►► **Welche Sache ist dieser Eintrag?** – die Id der ersten Zeile seiner
        Ersatzkette. ◄◄ «Ende ändern» schreibt eine Absenz neu, sie bleibt aber dieselbe: ihr
        Alter (eine später erfasste verdrängt sie an ihren Tagen, nie umgekehrt) und ihr
        Nachweis (die Referenz zeigt auf ``time:<Wurzel>``) hängen an der Wurzel."""
        x = r
        while x.id in self.replaced:
            x = self.replaced[x.id]
        return x.id or 0


def load(db: Session, person: UserProfile) -> Book:
    """Die Zeiterfassung einer Person – im Lesedurchgang (``core/reading``) einmal."""
    from ..core import reading
    return reading.cached(("book", person.object_id), lambda: _load(db, person))


def _load(db: Session, person: UserProfile) -> Book:
    oid = person.object_id
    every = (db.query(TimeContract)
             .filter(TimeContract.person_object_id == oid)
             .order_by(TimeContract.valid_from, TimeContract.id).all())
    # Eine **Berichtigung** tritt an die Stelle des berichtigten Vertrags – er gilt nie mehr.
    corrected = {c.replaces_id for c in every if c.replaces_id}
    valid = [c for c in every if c.id not in corrected]
    # Ein **alter Austrittsvertrag** (0 h, vor dem 15.12.2026 erfasst, append-only) gilt nicht als
    # Vertrag: er sagt nur, dass die Anstellung am Tag davor endete (``_legacy_ends``).
    contracts = [c for c in valid if c.weekly_minutes > 0]
    rows = (db.query(TimeEntry).filter(TimeEntry.person_object_id == oid)
            .order_by(TimeEntry.id).all())
    by_id = {r.id: r for r in rows}
    gone = {r.replaces_id for r in rows if r.replaces_id}
    live = [r for r in rows if r.id not in gone and r.kind != "void"]
    replaced = {r.id: by_id[r.replaces_id] for r in rows if r.replaces_id in by_id}
    # Die Feiertage der Gesellschaft der Person (``company_id`` – die Firma der Person).
    company = company_id(person)
    holidays = {}
    if contracts and company is not None:
        for h in db.query(Holiday).filter(Holiday.company_object_id == company,
                                          Holiday.is_active.is_(True)).all():
            holidays[(h.company_object_id, h.day)] = h.name
    actors = {r.created_by for r in rows if r.created_by}
    names = {u.id: u.display_name for u in
             db.query(UserProfile).filter(UserProfile.id.in_(actors)).all()} if actors else {}
    filed: set[date] = set()
    if any(has_wage(c) for c in contracts):
        from .payroll import filed_months
        filed = filed_months(db, oid)
    book = Book(person, contracts, rows, live, replaced, holidays, names, _proofs(db, oid), filed)
    if filed or contracts:
        from . import leaving
        book.ends = tuple(a.day for a in leaving.ends(db, book))
    book.ends = _legacy_ends(contracts, [c.valid_from for c in valid if c.weekly_minutes == 0],
                             book.ends)
    return book


def _legacy_ends(contracts: list[TimeContract], zeros: list[date],
                 ends: tuple[date, ...]) -> tuple[date, ...]:
    """►► **Alte Austrittsverträge (0 h) als Ende** – der Tag vor ihrem Stichtag ist A der Anstellung
    davor, ausser eine Kündigung beendet sie schon (die Kündigung geht vor, wie vor dem 15.12.2026).
    ◄◄ Ohne Vertrag davor sagt die Zeile nichts."""
    out = set(ends)
    for zero in zeros:
        before = [c.valid_from for c in contracts if c.valid_from < zero]
        if not before:
            continue
        after = [c.valid_from for c in contracts if c.valid_from >= zero]
        until = min(after) if after else date.max
        if not any(before[-1] <= e < until for e in ends):
            out.add(zero - timedelta(days=1))
    return tuple(sorted(out))


PROOF_PART = "time:"


def _proofs(db: Session, oid: int) -> dict[int, Optional[str]]:
    """►►► **Der Nachweis einer Absenz ist ein Dokument im Feld ``time.proof``** ◄◄◄ – an der
    Person, Teil ``time:<Wurzel der Ersatzkette>``. Keine zweite Ablage: «da» heisst, die
    Referenz besteht (``services/fields._proof`` setzt sie)."""
    from ..models import Attachment, Document, DocumentRef
    from . import attachments
    rows = (db.query(DocumentRef.part, Attachment.token)
            .join(Document, Document.id == DocumentRef.document_id)
            .outerjoin(Attachment, Attachment.id == Document.file_id)
            .filter(DocumentRef.object_id == oid, DocumentRef.field == "time.proof",
                    DocumentRef.is_active.is_(True), Document.deleted_at.is_(None)).all())
    out: dict[int, Optional[str]] = {}
    for part, token in rows:
        head, _, rid = (part or "").partition(":")
        if head + ":" == PROOF_PART and rid.isdigit():
            out[int(rid)] = attachments.public_url_of(token) if token else None
    return out


def has_proof(book: Book, a: TimeEntry) -> bool:
    """Ist der Nachweis dieser Absenz da? – die Referenz an ihrer Wurzel."""
    return book.root(a) in book.proofs


def proof_url(book: Book, a: TimeEntry) -> Optional[str]:
    """Der Link der Datei des Nachweises (``None`` = keiner)."""
    return book.proofs.get(book.root(a))


# ─── Vertrag und Soll ───────────────────────────────────────────────────────────────

def contract_on(book: Book, d: date) -> Optional[TimeContract]:
    """Der Vertrag am Tag ``d`` (neuester Stichtag ≤ d); ``None`` vor dem Eintritt und nach dem
    Ende der Anstellung (``employment_end``)."""
    found = None
    for c in book.contracts:
        if c.valid_from <= d:
            found = c
    if found is None:
        return None
    end = employment_end(book, found)
    return None if end is not None and end < d else found


def employment_end(book: Book, c: TimeContract) -> Optional[date]:
    """►►► **Das Ende der Anstellung, zu der ``c`` gehört** – der Austrittstag A aus der Kündigung
    (``Book.ends``), ``None``: sie läuft. EINE Stelle für Soll, Ferien anteilig, Schlussstand,
    Lohnabschnitte, Schlussabrechnung und die Aufgaben der Zeit – sie alle fragen ``contract_on``. ◄◄◄"""
    return next((e for e in book.ends if e >= c.valid_from), None)


def closes(book: Book, c: TimeContract) -> Optional[date]:
    """Endet die Anstellung mit diesem Vertrag? – A, wenn ``c`` am Tag A gilt, sonst ``None``."""
    end = employment_end(book, c)
    return end if end is not None and contract_on(book, end) is c else None


def daily_soll(c: TimeContract) -> float:
    n = len(tk.days_of(c.workdays))
    return c.weekly_minutes / n if n else 0.0


def holiday(book: Book, d: date) -> Optional[str]:
    if contract_on(book, d) is None:
        return None
    return book.holidays.get((company_id(book.person), d))


def in_pattern(book: Book, d: date) -> bool:
    c = contract_on(book, d)
    return bool(c and c.workdays & (1 << d.weekday()))


def is_workday(book: Book, d: date) -> bool:
    return in_pattern(book, d) and holiday(book, d) is None


def soll(book: Book, d: date) -> float:
    return daily_soll(contract_on(book, d)) if is_workday(book, d) else 0.0


# ─── Stempel → Blöcke ───────────────────────────────────────────────────────────────

@dataclass
class Block:
    start: TimeEntry
    end: Optional[TimeEntry]

    @property
    def day(self) -> date:
        return self.start.day


def reaches(start: TimeEntry, at: datetime) -> bool:
    """►►► **Gehört der Zeitpunkt ``at`` noch zu diesem Kommen?** – DIE eine Regel. ◄◄◄

    Ja, solange es **derselbe Tag** ist: ein Kommen von heute läuft, bis «Gehen» kommt – wie
    früh es auch liegt (auch wenn es von Hand zurückgesetzt wurde). Über Mitternacht läuft es
    höchstens ``RUNNING_MAX`` – und nur ein Kommen ab ``SHIFT_FROM`` (Nachtschicht, ArG
    Art. 10); sonst bzw. danach fehlt «Gehen», der Tag ist
    offen, und der nächste Wisch ist wieder «Kommen».

    Gelesen von ``pair`` (Blöcke), ``sequence_problem`` (Prüfung) und ``running`` (Knopf) –
    so können Rechnung, Prüfung und Knopf nie verschieden antworten. Die frühere Fassung
    fragte nur die Uhr (14 h): ein weit zurückgesetztes Kommen galt plötzlich als vergessen,
    der Knopf sprang auf «Kommen», und ein zweites Kommen ohne Gehen war möglich."""
    if _clock.local_day(at) == start.day:
        return True
    begin = start.at.astimezone(ZONE)
    return begin.hour * 60 + begin.minute >= tk.SHIFT_FROM and \
        at - start.at < timedelta(minutes=tk.RUNNING_MAX)


def _ordered(stamps: list[TimeEntry]) -> list[TimeEntry]:
    return sorted(stamps, key=lambda x: (x.at, x.id or 0))


def pair(stamps: list[TimeEntry]) -> list[Block]:
    """Kommen bis zum nächsten Gehen ist ein Block – er gehört zum Tag des Kommens (auch
    über Mitternacht, ``reaches``). Ein Kommen ohne passendes Gehen bleibt offen."""
    blocks: list[Block] = []
    cur: Optional[TimeEntry] = None
    for s in _ordered(stamps):
        if s.kind == "in":
            if cur is not None:
                blocks.append(Block(cur, None))
            cur = s
        elif cur is not None and reaches(cur, s.at):
            blocks.append(Block(cur, s))
            cur = None
    if cur is not None:
        blocks.append(Block(cur, None))
    return blocks


def sequence_problem(stamps: list[TimeEntry]) -> Optional[str]:
    """►►► **Kommen und Gehen wechseln sich ab.** ◄◄◄ Ein Kommen, solange ein anderes noch
    läuft, oder ein Gehen ohne Kommen davor, ist ein Fehler – der Satz nennt die Uhrzeit."""
    cur: Optional[TimeEntry] = None
    for s in _ordered(stamps):
        if s.kind == "in":
            if cur is not None and reaches(cur, s.at):
                return (f"Am {_clock.day(cur.day)} um {clock(cur.at)} ist schon «Kommen» erfasst – "
                        f"dazwischen fehlt «Gehen».")
            cur = s
        else:
            if cur is None or not reaches(cur, s.at):
                return f"Vor «Gehen» am {_clock.day(s.at)} um {clock(s.at)} fehlt «Kommen»."
            if s.at <= cur.at:
                return f"«Gehen» um {clock(s.at)} liegt nicht nach «Kommen» um {clock(cur.at)}."
            cur = None
    return None


def around(stamps: list[TimeEntry], d: date) -> list[TimeEntry]:
    """Die Stempel rund um den Tag ``d`` (Vortag bis Folgetag) – geprüft wird, was eine
    Änderung berühren kann. Ein alter Fehler an einem anderen Tag sperrt nicht jede weitere
    Buchung; er bleibt eine Aufgabe an seinem Tag."""
    near = _ordered([s for s in stamps if abs((s.day - d).days) <= 1])
    # Ein «Gehen» am Vortag ganz vorn gehört zu einem Kommen vor dem Fenster – nicht
    # mitprüfen. Eines am Tag selbst bleibt drin: dort wäre es ein Gehen ohne Kommen.
    while near and near[0].kind == "out" and near[0].day < d:
        near.pop(0)
    return near


def running(book: Book, now: datetime) -> Optional[TimeEntry]:
    """Das Kommen, das gerade läuft – sonst ``None`` (die Person ist nicht da)."""
    blocks = pair([r for r in book.live if r.kind in tk.STAMPS])
    if blocks and blocks[-1].end is None and reaches(blocks[-1].start, now):
        return blocks[-1].start
    return None


def minutes(a: datetime, b: datetime) -> float:
    return (b - a).total_seconds() / 60


# ─── Absenzen ───────────────────────────────────────────────────────────────────────

def absences(book: Book) -> list[TimeEntry]:
    return [r for r in book.live if r.kind == "absence"]


def absence_on(book: Book, d: date) -> Optional[TimeEntry]:
    """Die Absenz, die am Tag gilt: an einem Arbeitstag die **jüngste**, die ihn deckt –
    eine neue Absenz ersetzt an ihren Tagen eine ältere."""
    return covering(book, d) if is_workday(book, d) else None


def covering(book: Book, d: date) -> Optional[TimeEntry]:
    """Die jüngste Absenz, deren Zeitraum den Tag deckt – auch an einem freien Tag."""
    best = None
    for a in absences(book):
        if a.day <= d <= (a.until or a.day) and (best is None or book.root(a) > book.root(best)):
            best = a
    return best


def absence_minutes(book: Book, a: TimeEntry, d: date) -> float:
    s = soll(book, d)
    return s if a.minutes is None else min(a.minutes, s)


def workdays_in(book: Book, a: date, b: date) -> list[date]:
    out, d = [], a
    while d <= b:
        if is_workday(book, d):
            out.append(d)
        d += timedelta(days=1)
    return out


def proof_due(book: Book, a: TimeEntry) -> Optional[date]:
    """Ab welchem Tag diese Absenz einen Nachweis braucht – ``None`` = keinen."""
    art = tk.ART_BY_KEY.get(a.art or "")
    if art is None:
        return None
    n = tk.proof_from(art)
    # Gezählt werden nur die Tage, an denen DIESE Absenz gilt – eine später erfasste andere
    # (Ferien über die Krankheit) nimmt ihr die Tage und damit den Nachweis.
    days = [d for d in workdays_in(book, a.day, a.until or a.day) if absence_on(book, d) is a]
    if not n or len(days) < n:
        return None
    return days[n - 1]


# ─── Ein Tag und das ganze Konto ────────────────────────────────────────────────────

@dataclass
class Day:
    d: date
    soll: float = 0.0           # nach «Entfällt»
    ist: float = 0.0
    credit: float = 0.0
    vacation_used: float = 0.0
    accrual: float = 0.0
    absence: Optional[TimeEntry] = None
    blocks: list[Block] = field(default_factory=list)
    open: bool = False
    #: Ein Block dieses Tages läuft noch (heute, oder die Nachtschicht von gestern).
    running: bool = False
    hints: list[str] = field(default_factory=list)

    @property
    def saldo(self) -> float:
        return self.ist + self.credit - self.soll


@dataclass
class Ledger:
    days: dict[date, Day]
    account: float              # Stundenkonto, Stand gestern (+ Buchungen)
    vacation: float             # Ferienguthaben heute (Minuten)
    closings: dict[date, tuple[float, float]]  # Austrittstag A → (Konto, Ferien) am Ende von A
    tasks: list[tuple[str, date, str]]         # (Art, Tag, Satz)
    #: Je Tag (Konto, Ferien) am Ende des Vortags – vor den Buchungen dieses Tages.
    opening: dict[date, tuple[float, float]] = field(default_factory=dict)
    #: Je Tag das Konto gleich nach seinen Buchungen (vor dem Saldo des Tages).
    booked: dict[date, float] = field(default_factory=dict)
    #: Je Jahr der Übertrag (Ferien am Ende des Vorjahrs) und der Anspruch des Jahres (Minuten) –
    #: nur für Jahre, deren 1.1. (bzw. Eintritt) erreicht ist.
    carry: dict[int, float] = field(default_factory=dict)
    entitled: dict[int, float] = field(default_factory=dict)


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
    for b in blocks:
        end = b.end.at if b.end else (now if b is blocks[-1] and is_running(b, now) else None)
        if end is not None:
            day.ist += minutes(b.start.at, end)
        if b.end is None:
            if is_running(b, now):
                day.running = True
            else:
                day.open = True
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


def vacation_used(book: Book, d: date) -> float:
    """Die Ferien, die am Tag ``d`` bezogen werden (Minuten) – auch geplant."""
    a = absence_on(book, d)
    if a is None or tk.ART_BY_KEY.get(a.art or "") is None or tk.ART_BY_KEY[a.art].effect != "vacation":
        return 0.0
    return absence_minutes(book, a, d)


def entitlement(book: Book, year: int) -> float:
    """►► **Der Ferienanspruch eines Jahres** (Minuten) – am 1.1. bzw. am Eintritt ganz auf dem
    Konto: anteilig bis 31.12. bzw. bis zum Austrittstag A (``employment_end``), je Vertragsabschnitt mit
    seinem Pensum; ein neuer Vertrag rechnet den Rest des Jahres neu. ◄◄"""
    d, total = date(year, 1, 1), 0.0
    while d.year == year:
        total += accrual(book, d)
        d += timedelta(days=1)
    return total


def vacation_until(book: Book, led: "Ledger", day: date) -> float:
    """►► **Ferien am Ende des Tages ``day``, anteilig gerechnet** (Minuten) = Übertrag ins Jahr +
    Anspruch bis ``day`` − bezogen (auch geplant) ± Buchungen bis ``day``. ◄◄ EINE Regel für den
    Schlussstand am Austritt (``payroll_final.closing``) und «Ferien danach» der Vorschau."""
    y = day.year
    carry = led.carry.get(y)
    if carry is None:
        first = min((c.valid_from.year for c in book.contracts), default=y)
        carry = 0.0 if y <= first else vacation_until(book, led, date(y - 1, 12, 31))
    total, d = carry, date(y, 1, 1)
    while d <= day:
        total += accrual(book, d) - vacation_used(book, d)
        d += timedelta(days=1)
    return total + sum(r.vacation_minutes or 0 for r in book.live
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


def is_running(b: Block, now: datetime) -> bool:
    return b.end is None and reaches(b.start, now)


def _hints(book: Book, day: Day, prev_end: Optional[datetime], week: float) -> None:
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
    work = sum(minutes(b.start.at, b.end.at) for b in closed)
    if pause_missing(closed):
        day.hints.append("pause")
    if _u18(book, day.d) and work > tk.DAY_MAX_U18:
        day.hints.append("u18")
    if week <= tk.WEEK_MAX < week + work:
        day.hints.append("week")
    if closed and day.d.weekday() == 6 and not in_pattern(book, day.d):
        day.hints.append("sunday")


def pause_missing(closed: list[Block]) -> bool:
    """Ist die Pause zwischen den abgeschlossenen Blöcken eines Tages kürzer als verlangt?"""
    work = sum(minutes(b.start.at, b.end.at) for b in closed)
    pause = sum(minutes(closed[i - 1].end.at, closed[i].start.at) for i in range(1, len(closed)))
    return bool(closed) and pause < tk.needed_pause(work)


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
    account = vacation = 0.0
    closings: dict[date, tuple[float, float]] = {}
    opening: dict[date, tuple[float, float]] = {}
    booked: dict[date, float] = {}
    carry: dict[int, float] = {}
    entitled: dict[int, float] = {}
    exits = {e + timedelta(days=1): e for e in book.ends}
    prev_end: Optional[datetime] = None
    week = 0.0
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
            week = 0.0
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
        if d < today and not day.open and not day.running:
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

    Ein Tag der letzten 7 Tage (bis gestern), an dem etwas fehlt: «Gehen» fehlt (``open``), ein
    Arbeitstag ganz ohne Eintrag (``empty``: kein Stempel, keine Absenz) oder die Pause fehlt
    (``pause`` – sie lässt sich nachtragen). Dazu ein fälliger Nachweis (jederzeit). Ist der Tag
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
        elif pause_missing([b for b in blocks if b.end is not None]):
            out.append(("pause", d, f"Pause fehlt am {_clock.day(d)}"))
    for a in absences(book):
        due = proof_due(book, a)
        if due is not None and due <= today and not has_proof(book, a):
            art = tk.ART_BY_KEY[a.art]
            out.append(("proof", due, f"{art.proof} fehlt ({art.label} ab {_clock.day(a.day)})"))
    return sorted(out, key=lambda t: t[1])


# ─── Wer darf was ───────────────────────────────────────────────────────────────────

def may_see(actor: UserProfile, person: UserProfile) -> bool:
    """Jede Person sieht nur ihre eigene Zeiterfassung, der Admin alle."""
    return policy.may(actor, "time.see", person.object_id)


# ─── Die eine Schreibstelle ─────────────────────────────────────────────────────────

def _no_contract(d: date) -> Rejected:
    return Invalid(f"Am {_clock.day(d)} besteht kein Vertrag – Eintritt und Austritt pflegt die Administration.")


def _locked(d: date) -> Rejected:
    return Conflict(tk.closed_sentence(d))


def _full_day(book: Book, d: date) -> Optional[Rejected]:
    a = absence_on(book, d)
    if a is not None and a.minutes is None:
        return Invalid(f"Am {_clock.day(d)} ist «{tk.ART_BY_KEY[a.art].label}» als ganzer Tag erfasst – "
                       f"zuerst die Absenz zurücknehmen, ihr Ende ändern oder sie auf Stunden "
                       f"erfassen.")
    return None


def _live_row(book: Book, rid: Optional[int], kinds: tuple[str, ...]) -> Optional[TimeEntry]:
    return next((r for r in book.live if r.id == rid and r.kind in kinds), None)


def stamp_problem(book: Book, kind: str, at: datetime, now: datetime,
                  old: Optional[TimeEntry] = None) -> Optional[Rejected]:
    """Darf dieser Stempel so stehen? Gemeinsam für Wisch, Nachtrag und Korrektur."""
    d, today = _clock.local_day(at), _clock.local_day(now)
    if tk.closed(d, today) or (old is not None and tk.closed(old.day, today)):
        return _locked(old.day if old is not None and old.day < d else d)
    if at > now:
        return Invalid(f"Liegt in der Zukunft – jetzt ist es {clock(now)}.")
    if contract_on(book, d) is None:
        return _no_contract(d)
    # Nur ein KOMMEN kollidiert mit einem ganztägigen Absenztag – eine Nachtschicht, die am
    # Ferientag um 01:00 endet, muss «Gehen» können.
    full = _full_day(book, d) if kind == "in" else None
    if full is not None:
        return full
    stamps = [r for r in book.live if r.kind in tk.STAMPS and r is not old]
    candidate = TimeEntry(kind=kind, at=at, day=d, id=None)
    for day in sorted({d} | ({old.day} if old is not None else set())):
        seq = sequence_problem(around(stamps + [candidate], day))
        if seq:
            return Invalid(seq)
    return None


def _stamp(book: Book, data, now: datetime
           ) -> tuple[Optional[TimeEntry], Optional[Rejected]]:
    """Ein Stempel von Hand – nachgetragen oder korrigiert. Die Uhrzeit wird dem Tag
    zugeordnet, an dem sie Sinn ergibt: ein «Gehen» darf nach Mitternacht (Folgetag) oder,
    korrigiert, wieder davor liegen (Vortag); an der Zeitumstellung zählt die Fassung der
    doppelten Stunde, die passt. Gewählt wird die erste, die die Regel erfüllt."""
    old = None
    if data.replaces_id is not None:
        old = _live_row(book, data.replaces_id, tk.STAMPS)
        if old is None:
            return None, NotFound(f"Den Stempel «{data.replaces_id}» gibt es nicht (mehr).")
        if data.day is not None and data.day != old.day:
            return None, Invalid("Ein Stempel wechselt den Tag nicht – zurücknehmen und am "
                                     "richtigen Tag neu erfassen.")
    kind = old.kind if old is not None else data.kind
    d, minute = data.day or (old.day if old else None), tk.clock_minute(data.time)
    if d is None or minute is None:
        return None, Invalid("Uhrzeit angeben, z. B. 13:40 oder 1340.")
    if not exists(d, minute):
        return None, Invalid(f"{data.time} gibt es am {_clock.day(d)} nicht (Zeitumstellung).")
    candidates: list[datetime] = []
    for off in ((0, 1, -1) if kind == "out" else (0,)):
        x = d + timedelta(days=off)
        if exists(x, minute):
            candidates += [at for at in (instant(x, minute), instant(x, minute, 1))
                           if at not in candidates]
    if old is not None and old.at in candidates:
        return None, None                       # unverändert = keine Änderung
    first: Optional[Rejected] = None
    for at in candidates:
        problem = stamp_problem(book, kind, at, now, old)
        if problem is None:
            return TimeEntry(kind=kind, day=_clock.local_day(at), at=at, source="manual",
                             replaces_id=old.id if old is not None else None), None
        first = first or problem
    return None, first


def event_problem(art: Optional[str], day: Optional[date], event_day: Optional[date]
                  ) -> Optional[Rejected]:
    """►► **Der Unfalltag** (Lohn 2b, Soll d2b §1.2) – Pflicht bei «Unfall», nie nach dem ersten
    Tag der Absenz, bei jeder anderen Art leer. ◄◄ Ein Unfalltag weit vor der Absenz ist erlaubt
    (Rückfall, Spätfolge) – der Lohn hält dann an, er sagt warum."""
    if art != tk.ACCIDENT:
        if event_day is not None:
            return Invalid("Einen Unfalltag gibt es nur bei einer Absenz «Unfall».", field="event_day")
        return None
    if event_day is None:
        return Invalid("Der Unfalltag fehlt – der Tag, an dem der Unfall geschah.", field="event_day")
    if day is not None and event_day > day:
        return Invalid(f"Der Unfalltag liegt nach dem ersten Tag der Absenz ({_clock.day(day)}).",
                       field="event_day")
    return None


def _absence(book: Book, data, now: datetime
             ) -> tuple[Optional[TimeEntry], Optional[Rejected]]:
    art = tk.ART_BY_KEY.get(data.art or "")
    if art is None:
        return None, Invalid(f"«{data.art}» ist keine Absenzart.", field="art")
    if not art.selectable:
        return None, Invalid(f"«{art.label}» wird nicht mehr erfasst – "
                             + " oder ".join(f"«{a.label}»" for a in tk.ARTS
                                            if a.icon == art.icon and a.selectable)
                             + " wählen.", field="art")
    event = event_problem(art.key, data.day, data.event_day)
    if event is not None:
        return None, event
    if data.day is None:
        return None, Invalid("Für eine Absenz fehlt der Tag.")
    d, until, today = data.day, data.until or data.day, _clock.local_day(now)
    if until < d:
        return None, Invalid(f"«Bis» liegt vor dem {_clock.day(d)}.")
    if (until - d).days > 366:
        return None, Invalid("Eine Absenz dauert höchstens ein Jahr – bitte aufteilen.")
    if tk.closed(d, today):
        return None, _locked(d)
    if not is_workday(book, d):
        return None, Invalid(f"Der {_clock.day(d)} ist kein Arbeitstag.")
    if data.minutes is not None and data.minutes <= 0:
        return None, Invalid("Dauer als H:MM, grösser als 0:00.")
    span = _span_problem(book, data.minutes, d, until)
    if span is not None:
        return None, span
    return TimeEntry(kind="absence", day=d, until=until, art=art.key, minutes=data.minutes,
                     event_day=data.event_day, note=(data.note or "").strip() or None,
                     source="manual"), None


def _span_problem(book: Book, per_day: Optional[int], a: date, b: date) -> Optional[Rejected]:
    """Darf eine Absenz die Tage ``a`` bis ``b`` decken? – Vertrag, höchstens ein ganzer Tag, ein
    ganzer Tag nicht über Stempel. Gemeinsam für eine neue Absenz und ein späteres Ende."""
    stamped = {r.day for r in book.live if r.kind in tk.STAMPS}
    x = a
    while x <= b:
        if contract_on(book, x) is None:
            return _no_contract(x)
        if is_workday(book, x):
            if per_day is not None and per_day > soll(book, x):
                return Invalid(f"Mehr als ein ganzer Tag ({tk.hm(soll(book, x))} h) am {_clock.day(x)}.")
            if per_day is None and x in stamped:
                return Invalid(f"Am {_clock.day(x)} gibt es Stempel – «Stunden» wählen.")
        x += timedelta(days=1)
    return None


def end_from(a: TimeEntry, today: date) -> Optional[date]:
    """►►► **Bis wann frühestens lässt sich das Ende einer Absenz ändern?** ◄◄◄ Geprüft wird die
    7-Tage-Regel nur an den Tagen, die sich ändern: das neue Ende darf frühestens der letzte
    abgeschlossene Tag sein (die Tage danach fallen weg), nie vor dem Beginn. ``None`` = die
    Absenz ist ganz abgeschlossen (ihr Ende liegt schon davor) – dann bleibt sie, wie sie ist.
    Gelesen von ``_end`` (Tor) und der Ansicht (``AbsenceOut.end_from``)."""
    if tk.closed(a.until or a.day, today):
        return None
    return max(a.day, today - timedelta(days=tk.CORRECTION_DAYS + 1))


def _label(a: TimeEntry) -> str:
    art = tk.ART_BY_KEY.get(a.art or "")
    return art.label if art else (a.art or "Absenz")


def _end(book: Book, data, now: datetime) -> tuple[Optional[TimeEntry], Optional[Rejected]]:
    """►►► **«Ende ändern»** – eine Absenz bekommt ein neues Ende (kürzer oder länger). ◄◄◄ Ein
    gewöhnlicher Ersatz-Eintrag mit demselben Beginn (``replaces_id``); der unveränderte Teil
    bleibt, die 7-Tage-Regel gilt nur für die Tage, die wegfallen oder dazukommen."""
    old = _live_row(book, data.replaces_id, ("absence",))
    if old is None:
        return None, NotFound(f"Die Absenz «{data.replaces_id}» gibt es nicht (mehr).")
    if (data.day not in (None, old.day) or data.art or data.minutes is not None or data.note
            or data.time or data.vacation_minutes is not None
            or data.event_day not in (None, old.event_day)):
        return None, Invalid("An einer Absenz lässt sich nur das Ende ändern – sonst zurücknehmen "
                                     "und neu erfassen.")
    if data.until is None:
        return None, Invalid("Das neue Ende fehlt.")
    today, until, was = _clock.local_day(now), data.until, old.until or old.day
    if until == was:
        return None, None                       # unverändert = keine Änderung
    if until < old.day:
        return None, Invalid(f"Das Ende liegt vor dem Beginn ({_clock.day(old.day)}).")
    if (until - old.day).days > 366:
        return None, Invalid("Eine Absenz dauert höchstens ein Jahr – bitte aufteilen.")
    earliest = end_from(old, today)
    if earliest is None:
        return None, Conflict(tk.closed_sentence(was, f"«{_label(old)}» bis {_clock.day(was)}"))
    if until < earliest:
        return None, Conflict(tk.closed_sentence(until + timedelta(days=1), "die Absenz an diesem Tag")
                              + f" Frühestes Ende: {_clock.day(earliest)}.")
    if until > was:
        span = _span_problem(book, old.minutes, was + timedelta(days=1), until)
        if span is not None:
            return None, span
    return TimeEntry(kind="absence", day=old.day, until=until, art=old.art, minutes=old.minutes,
                     event_day=old.event_day, note=old.note, source=old.source,
                     replaces_id=old.id), None


def _void_problem(old: TimeEntry, today: date) -> Optional[Rejected]:
    """Eine Rücknahme ändert jeden Tag des Eintrags – also muss jeder offen sein. Eine Absenz,
    die vor den 7 Tagen begann, aber noch offen endet, wird nicht zurückgenommen, sondern
    gekürzt: «Ende ändern» auf den letzten abgeschlossenen Tag."""
    if not tk.closed(old.day, today):
        return None
    earliest = end_from(old, today) if old.kind == "absence" else None
    if earliest is None:
        return _locked(old.day)
    return Conflict(f"«{_label(old)}» begann am {_clock.day(old.day)} – das ist abgeschlossen. "
                    f"Zurückgenommen wird nur der offene Teil: «Ende ändern» auf den "
                    f"{_clock.day(earliest)}.")


def _payout_void_problem(book: Book, actor: UserProfile, old: TimeEntry) -> Optional[Rejected]:
    """►► **Eine Buchung zurücknehmen** – nur eine Auszahlung (sonst bucht man gegen), nur wer
    bucht, und nur, solange die Abrechnung, die sie bezahlt (der Folgemonat), in keiner
    Zahlungsdatei steht (Lohn 2b, W3). ◄◄ Die 7-Tage-Regel prüft ``_void_problem``."""
    if old.kind != "booking":
        return None
    if old.art != tk.PAYOUT:
        return Invalid("Eine Buchung nimmt man nicht zurück – eine Gegenbuchung korrigiert sie; "
                       "zurückgenommen wird nur eine Auszahlung.", field="replaces_id")
    if not policy.may(actor, "time.booking"):
        return Forbidden(policy.RULES["time.booking"].why)
    paid = pr.next_month(old.day.replace(day=1))
    if paid in book.filed:
        return Conflict(f"Die Auszahlung vom {_clock.day(old.day)} steht mit der Abrechnung "
                        f"{_clock.MONTHS[paid.month - 1]} {paid.year} in einer Zahlungsdatei – "
                        f"zurückgenommen wird sie nicht mehr.", code="filed")
    return None


def voidable(book: Book, actor: UserProfile, r: TimeEntry, today: date) -> bool:
    """►► **Lässt sich diese Buchung zurücknehmen?** – Auskunft für den Knopf, dieselbe Regel wie
    das Tor der Rücknahme (``_void_problem`` · ``_payout_void_problem``). ◄◄"""
    return r.kind == "booking" and r.art == tk.PAYOUT and _void_problem(r, today) is None \
        and _payout_void_problem(book, actor, r) is None


def _other(book: Book, actor: UserProfile, data, now: datetime
           ) -> tuple[Optional[TimeEntry], Optional[Rejected]]:
    """Rücknahme, Buchung."""
    today = _clock.local_day(now)
    if data.kind == "void":
        old = _live_row(book, data.replaces_id, tk.STAMPS + ("absence", "booking"))
        if old is None:
            return None, (404, f"Den Eintrag «{data.replaces_id}» gibt es nicht (mehr).")
        void = _payout_void_problem(book, actor, old) or _void_problem(old, today)
        if void is not None:
            return None, void
        if old.kind in tk.STAMPS:
            seq = sequence_problem(around(
                [r for r in book.live if r.kind in tk.STAMPS and r is not old], old.day))
            if seq:
                return None, Invalid(seq)
        return TimeEntry(kind="void", day=old.day, replaces_id=old.id), None
    if not policy.may(actor, "time.booking"):
        return None, Forbidden(policy.RULES["time.booking"].why)
    if data.day is None:
        return None, Invalid("Für eine Buchung fehlt das Datum.")
    if tk.closed(data.day, today):
        return None, _locked(data.day)
    hours, vac = data.minutes or 0, data.vacation_minutes or 0
    if data.art == tk.VACATION_CUT and (hours or vac > 0):
        return None, Invalid("Eine Ferienkürzung senkt nur die Ferien (negativ) – oder 0 mit Grund "
                             "«nicht gekürzt».", field="minutes" if hours else "vacation_minutes")
    if not hours and not vac and data.art != tk.VACATION_CUT:
        return None, Invalid("Stunden oder Ferien angeben.")
    if max(abs(hours), abs(vac)) > 5000 * 60:
        return None, Invalid("So viele Stunden auf einmal sind kein Übertrag – bitte prüfen.")
    if not (data.note or "").strip():
        return None, Invalid("Grund angeben – er steht später an der Buchung.", field="note")
    if data.art not in tk.BOOKING_ARTS:
        return None, Invalid("Die Art der Buchung fehlt: " + ", ".join(
            f"«{v}» ({k})" for k, v in tk.BOOKING_ARTS.items()) + ".", field="art")
    if data.art == tk.PAYOUT:
        payout = payout_problem(book, data.day, hours, vac, now)
        if payout is not None:
            return None, payout
    return TimeEntry(kind="booking", day=data.day, art=data.art, minutes=hours,
                     vacation_minutes=vac, note=data.note.strip()), None


def payout_problem(book: Book, day: date, minutes_: int, vacation: int, now: datetime
                   ) -> Optional[Rejected]:
    """►► **Darf das Stundenkonto ausbezahlt werden?** (Lohn 2b, Soll d2b §1.5) ◄◄ Nur mit
    Lohnvertrag, nur Stunden (Ferien nie in Geld, OR 329d Abs. 2), das Konto sinkt – und **die
    ganze Folge** hält: mit dieser Buchung bleibt das Konto nach jeder Auszahlung ab ihrem Tag
    (Buchungen desselben Tages mit) bei null oder darüber."""
    if vacation:
        return Invalid("Ferien dürfen während des Arbeitsverhältnisses nicht durch Geld abgegolten "
                       "werden (OR 329d).", field="vacation_minutes")
    if minutes_ >= 0:
        return Invalid("Eine Auszahlung senkt das Stundenkonto – Stunden negativ angeben, z. B. "
                       "−10:00.", field="minutes")
    if day > _clock.local_day(now):
        return Invalid("Eine Auszahlung trägt keinen Tag in der Zukunft.", field="day")
    if wage_contract(book, day) is None:
        return Invalid(f"Am {_clock.day(day)} besteht kein Vertrag mit Lohn – ausbezahlt wird nur "
                       f"mit Lohn.", field="day")
    entry = TimeEntry(kind="booking", art=tk.PAYOUT, day=day, minutes=minutes_)
    live = book.live
    book.live = live + [entry]
    try:
        days = sorted({r.day for r in book.live if r.kind == "booking" and r.art == tk.PAYOUT
                       and r.day >= day})
        led = ledger(book, days[-1], now)
    finally:
        book.live = live
    worst = min(days, key=lambda d: led.booked.get(d, 0.0))
    if led.booked.get(worst, 0.0) < 0:
        most = tk.hm(max(0, round(led.booked[worst] - minutes_)))
        if worst == day:
            return Invalid(f"Das Stundenkonto am {_clock.day(day - timedelta(days=1))} beträgt nur "
                           f"{most} h.", field="minutes")
        return Invalid(f"Sonst reicht das Stundenkonto nicht mehr für die Auszahlung vom "
                       f"{_clock.day(worst)} – höchstens {most} h.", field="minutes")
    return None


@dataclass
class VacationYear:
    """►► **Die Ferien eines Jahres** (Minuten) – frei = Übertrag + Anspruch ± Buchungen − bezogen
    − geplant. ◄◄"""
    year: int
    carry: float
    entitled: float
    booked: float
    used: float
    planned: float

    @property
    def free(self) -> float:
        return self.carry + self.entitled + self.booked - self.used - self.planned


def vacation_year(book: Book, led: Ledger, today: date) -> Optional[VacationYear]:
    """Die Ferien des laufenden Jahres – ``None``, solange es keinen Anspruch hat."""
    y = today.year
    if y not in led.entitled:
        return None
    used = planned = 0.0
    d = date(y, 1, 1)
    while d.year == y:
        if d <= today:
            used += vacation_used(book, d)
        else:
            planned += vacation_used(book, d)
        d += timedelta(days=1)
    booked = sum(r.vacation_minutes or 0 for r in book.live
                 if r.kind == "booking" and date(y, 1, 1) <= r.day <= today)
    return VacationYear(y, led.carry.get(y, 0.0), led.entitled[y], booked, used, planned)


def balance_before(led: Ledger, day: date) -> tuple[float, float]:
    """►► **Stundenkonto und Ferien am Ende des Vortags** von ``day`` (Minuten) – aus dem
    gerechneten Konto (``ledger``, ``opening``); vor dem ersten Tag null. ◄◄"""
    return led.opening.get(day, (0.0, 0.0))


def week_ist(led: Ledger, since: date, before: date) -> dict[date, int]:
    """►► **Die gestempelte Arbeit je Woche** (Mo–So, Schlüssel = ihr Sonntag) von ``since`` bis vor
    ``before`` – für die Überzeit nach ArG (geleistete Arbeit, keine Absenz-Gutschrift). ◄◄"""
    out: dict[date, int] = defaultdict(int)
    for d, x in led.days.items():
        if since <= d < before:
            out[d + timedelta(days=6 - d.weekday())] += round(x.ist)
    return dict(out)


def entry_problem(book: Book, actor: UserProfile, data, now: datetime
                  ) -> tuple[Optional[TimeEntry], Optional[Rejected]]:
    """►►► **Darf dieser Eintrag geschrieben werden?** ◄◄◄ Gibt den neuen Eintrag zurück
    oder den Grund (eine Abweisung aus ``domain/errors``, nicht geworfen). ``(None, None)`` = nichts zu tun (unverändert). Die
    zweite Form derselben Regel ist ``assert_entry``."""
    if not may_see(actor, book.person):
        return None, Forbidden(policy.RULES["time.see"].why)
    if data.kind in tk.STAMPS:
        return _stamp(book, data, now)
    if data.kind == "absence":
        if data.replaces_id is not None:
            return _end(book, data, now)
        return _absence(book, data, now)
    return _other(book, actor, data, now)


def assert_entry(book: Book, actor: UserProfile, data, now: datetime) -> Optional[TimeEntry]:
    entry, problem = entry_problem(book, actor, data, now)
    if problem is not None:
        raise problem
    return entry


def _lock(db: Session, person: UserProfile) -> None:
    """Eine Person zur Zeit: zwei Wische oder zwei Korrekturen derselben Person laufen
    nacheinander, nie gegeneinander."""
    db.query(UserProfile.id).filter(UserProfile.id == person.id).with_for_update().one()


def _write(db: Session, actor: UserProfile, person: UserProfile, entry: TimeEntry) -> TimeEntry:
    entry.person_object_id = person.object_id
    entry.created_by = actor.id
    db.add(entry)
    db.flush()
    return entry


def record(db: Session, actor: UserProfile, person: UserProfile, data) -> Optional[TimeEntry]:
    """►►► **Die EINE Schreibstelle der Zeiterfassung.** ◄◄◄ Sperren, prüfen, schreiben –
    committet nicht (der Router schliesst ab)."""
    _lock(db, person)
    book = load(db, person)
    entry = assert_entry(book, actor, data, _clock.utcnow())
    return _write(db, actor, person, entry) if entry is not None else None


def preview(db: Session, actor: UserProfile, person: UserProfile, data) -> dict:
    """►►► **Die Wirkung vor dem Speichern** – dieselbe Prüfung wie ``record``, ohne zu
    schreiben. Für eine Absenz: Arbeitstage, Stunden, was sie ersetzt und die Ferien danach
    (frei am Ende ihres Jahres: Übertrag + Anspruch − bezogen und geplant, mit dieser Absenz)."""
    now = _clock.utcnow()
    book = load(db, person)
    entry, problem = entry_problem(book, actor, data, now)
    out: dict = {"problem": problem.detail if problem else None}
    if entry is None or entry.kind != "absence":
        return out
    until = entry.until or entry.day
    horizon = max([until] + [a.until or a.day for a in absences(book)])
    old = ledger(book, horizon, now)
    entry.id = 1 << 62                          # die jüngste – sie gilt an ihren Tagen
    # «Ende ändern»: die neue Fassung tritt an die Stelle der alten – ohne sie und mit ihrem
    # Alter (``root``), wie nach dem Speichern.
    gone = _live_row(book, entry.replaces_id, ("absence",))
    live = book.live
    book.live = [r for r in live if r is not gone] + [entry]
    if gone is not None:
        book.replaced[entry.id] = gone
    new = ledger(book, horizon, now)
    due = proof_due(book, entry)                 # solange sie gilt – an ihren eigenen Tagen
    # Ferien danach = frei am Ende des Jahres der Absenz (Übertrag + Anspruch − bezogen und
    # geplant, mit dieser Absenz) – unbezahlter Urlaub kürzt den Anspruch.
    after = vacation_until(book, new, date(until.year, 12, 31))
    book.live = live
    book.replaced.pop(entry.id, None)
    days = workdays_in(book, entry.day, until)
    labels: dict[str, int] = defaultdict(int)
    for d in days:
        was = old.days[d].absence
        if was is not None and was is not gone and was.art in tk.ART_BY_KEY:
            labels[tk.ART_BY_KEY[was.art].label] += 1
    art = tk.ART_BY_KEY[entry.art]
    out.update(
        workdays=len(days), minutes=round(sum(absence_minutes(book, entry, d) for d in days)),
        replaces=", ".join(f"{k} an {n} Tag{'en' if n > 1 else ''}" for k, n in labels.items())
        or None,
        vacation_after=round(after),
        proof=art.proof if due is not None else None,
        proof_from=tk.proof_from(art) if due is not None else None)
    return out


def swipe(db: Session, actor: UserProfile, person: UserProfile, direction: str,
          key: str) -> Optional[str]:
    """Ein Wisch – Serverzeit. Derselbe Schlüssel zweimal schreibt nichts (es ist derselbe
    Wisch); eine Richtung, die schon gilt (zweites Gerät, veraltete Seite), schreibt auch nichts
    – dann kommt der Satz zurück, der es sagt. ``None`` = geschrieben (oder derselbe Wisch noch
    einmal)."""
    _lock(db, person)
    # Der Schlüssel gilt je Person: derselbe Schlüssel einer anderen Person ist ein anderer Wisch.
    if db.query(TimeEntry.id).filter(TimeEntry.person_object_id == person.object_id,
                                     TimeEntry.idem_key == key).first() is not None:
        return None
    book = load(db, person)
    policy.require(actor, "time.see", person.object_id)
    now = _clock.utcnow()
    run = running(book, now)
    if run is not None and direction == "in":
        return f"Schon da – «Kommen» um {clock(run.at)} läuft. Jetzt ist «Gehen» dran."
    if run is None and direction == "out":
        return "Schon gegangen – jetzt ist «Kommen» dran."
    problem = stamp_problem(book, direction, now, now)
    if problem is not None:
        raise problem
    _write(db, actor, person, TimeEntry(
        kind=direction, day=_clock.local_day(now), at=now, source="swipe", idem_key=key))
    return None


# ─── Vertrag (Anstellung: Zeit und Lohn, Soll D1 §C) ───────────────────────────────

#: Nur am ersten Vertrag eines Arbeitsverhältnisses (dem mit ``service_from``).
FIRST_FIELDS = ("service_from", "probation_months")


def has_wage(c: Optional[TimeContract]) -> bool:
    """Eine Anstellung – jeder Vertrag trägt den Lohn."""
    return c is not None and c.monthly_wage is not None


def wage_contract(book: Book, d: date) -> Optional[TimeContract]:
    """►► **Die Anstellung mit Lohn** am Tag ``d`` – sonst die nächste, die beginnt. ◄◄
    ``None``: die Person ist (noch) nicht im Lohn."""
    now = contract_on(book, d)
    if has_wage(now):
        return now
    later = next((c for c in book.contracts if c.valid_from > d), None)
    return later if has_wage(later) else None


def first_of(book: Book, c: TimeContract) -> Optional[TimeContract]:
    """Der erste Vertrag mit Lohn des Arbeitsverhältnisses, zu dem ``c`` gehört (er trägt
    ``service_from`` und die Probezeit) – nach einem Ende (``employment_end``) beginnt ein neues."""
    start, prev = None, None
    for x in book.contracts:
        if x.valid_from > c.valid_from:
            break
        if not has_wage(x):
            start = None
        elif start is None or starts_anew(book, prev, x.valid_from):
            start = x
        prev = x
    return start


def starts_anew(book: Book, prev: Optional[TimeContract], d: date) -> bool:
    """Beginnt am Tag ``d`` ein neues Arbeitsverhältnis? – kein Vertrag mit Lohn davor, oder seine
    Anstellung endete vorher (ein Wiedereintritt)."""
    if not has_wage(prev):
        return True
    end = employment_end(book, prev)
    return end is not None and end < d


def company_id(person: Optional[UserProfile]) -> Optional[int]:
    """►►► **Bei welcher Gesellschaft ist die Person angestellt?** – ihre Firma
    (``user_profiles.company_object_id``), EINE Quelle für jede Person (Inhaber 16.12.2026). ◄◄◄
    Der Vertrag trägt keine Gesellschaft: Feiertage, Lohn-Sätze, Lohnlauf, Quellensteuer und
    Jahreslisten lesen die Gesellschaft hier. Wer einen Vertrag hat, zeigt auf eine unserer
    Gesellschaften (``people.employment_problem``). Eine freigegebene Abrechnung hält ihre
    Gesellschaft fest (``wage_slips.company_object_id``); gerechnet wird mit der heutigen."""
    return person.company_object_id if person is not None else None


def wage_at(book: Book, c: Optional[TimeContract], company: Optional[int]) -> bool:
    """Ist ``c`` ein Vertrag mit Lohn bei dieser Gesellschaft? – Lohn am Vertrag, die Gesellschaft
    aus ``company_id``."""
    return has_wage(c) and company is not None and company_id(book.person) == company


def employer(db: Session, book: Book) -> Optional[CompanySettings]:
    """Die Gesellschaft der Anstellung (``company_id``) – ``None`` ohne Vertrag."""
    return sites.by_object_id(db, company_id(book.person)) if book.contracts else None


def normal_minutes(db: Session, company: Optional[int], d: date) -> Optional[int]:
    """``N`` – die Normalarbeitszeit bei 100 % aus den Sätzen der Gesellschaft am Tag."""
    from . import pay_rates
    r = pay_rates.at(db, company, d)
    return r.normal_weekly_minutes if r is not None else None


def _before(book: Book, data) -> Optional[TimeContract]:
    """Der Vertrag, der vor dem neuen gilt (ohne den, den er berichtigt)."""
    prior = [c for c in book.contracts
             if c.valid_from < data.valid_from and c.id != data.replaces_id]
    return prior[-1] if prior else None


def correction_problem(c: TimeContract, today: date) -> Optional[str]:
    """►► **Lässt sich dieser Vertrag noch berichtigen?** – solange sein Stichtag nicht
    abgeschlossen ist (die 7-Tage-Regel gilt für die Tage, die sich ändern). ◄◄ ``None`` = ja; sonst
    der Satz. Zweite Form: ``_correction_problem`` weist ab, ``time_view`` zeigt ``can_correct``."""
    if tk.closed(c.valid_from, today):
        return (f"Der Vertrag ab {_clock.day(c.valid_from)} gilt seit mehr als "
                f"{tk.CORRECTION_DAYS} Tagen – geändert wird er durch einen neuen Vertrag.")
    return None


def _correction_problem(book: Book, data, today: date) -> Optional[Rejected]:
    """Eine Berichtigung: nur der geltende Vertrag, solange ``correction_problem`` es erlaubt."""
    old = next((c for c in book.contracts if c.id == data.replaces_id), None)
    if old is None:
        return Conflict(f"Vertrag «{data.replaces_id}» gibt es nicht (mehr) – er ist schon "
                        f"berichtigt oder gehört einer anderen Person.", code="stale",
                        field="replaces_id")
    why = correction_problem(old, today)
    return Conflict(why, field="replaces_id") if why else None


def _person_problem(actor: UserProfile, book: Book) -> Optional[Rejected]:
    if not policy.may(actor, "time.contract"):
        return Forbidden(policy.RULES["time.contract"].why)
    if not policy.is_staff(book.person):
        return Invalid(f"«{book.person.display_name}» ist kein Personal – zuerst die Rolle "
                       f"Mitarbeiter geben.")
    if book.person.date_of_birth is None:
        return Invalid("Geburtsdatum fehlt in den Stammdaten – es bestimmt Jugendschutz und "
                       "gesetzliche Ferien.")
    return None


def _day_problem(book: Book, data, today: date) -> Optional[Rejected]:
    old = next((c for c in book.contracts if c.id == data.replaces_id), None)
    same = old is not None and old.valid_from == data.valid_from
    if tk.closed(data.valid_from, today) and not same:
        return Conflict(tk.closed_sentence(data.valid_from, "ein Vertrag ab diesem Tag") + (
            " Ein neuer Vertrag gilt frühestens ab "
            f"{_clock.day(today - timedelta(days=tk.CORRECTION_DAYS))}."), field="valid_from")
    if any(c.valid_from == data.valid_from and c.id != data.replaces_id for c in book.contracts):
        return Conflict(f"Für den {_clock.day(data.valid_from)} gibt es schon einen Vertrag.",
                        field="valid_from")
    return None


def _money_problem(db: Session, data, company: int) -> Optional[Rejected]:
    w = data.monthly_wage
    if w is None:
        return Invalid("Der Monatslohn fehlt – jeder Vertrag trägt den Lohn.", field="monthly_wage")
    if w <= 0 or w > pr.WAGE_MAX or not pr.is_multiple_of_5(w):
        return Invalid(f"Monatslohn zwischen 0.05 und {pr.WAGE_MAX:,.2f} CHF, auf 5 Rappen.",
                       field="monthly_wage")
    if not (data.function or "").strip():
        return Invalid("Die Funktion laut Vertrag fehlt.", field="function")
    flat, kind = data.flat_expenses, data.flat_expenses_kind
    if (flat is None) != (kind is None):
        return Invalid("Pauschalspesen: Betrag und Art gehören zusammen.",
                       field="flat_expenses_kind" if kind is None else "flat_expenses")
    if flat is not None:
        if flat < pr.FIVE or flat > 5000 or not pr.is_multiple_of_5(flat):
            return Invalid("Pauschalspesen zwischen 0.05 und 5'000.00 CHF, auf 5 Rappen.",
                           field="flat_expenses")
        from . import pay_rates
        rates = pay_rates.at(db, company, data.valid_from)
        if rates is None or rates.expense_rules_approved_on is None:
            return Invalid("Pauschalspesen nur mit genehmigtem Spesenreglement.",
                           field="flat_expenses")
    return None


def _first_problem(book: Book, data) -> Optional[Rejected]:
    """Service-Beginn und Probezeit nur am ersten Vertrag mit Lohn, dort ``service_from`` Pflicht."""
    first = starts_anew(book, _before(book, data), data.valid_from)
    if not first:
        for f in FIRST_FIELDS:
            if getattr(data, f) is not None:
                return Invalid(f"«{f}» steht nur am ersten Vertrag des Arbeitsverhältnisses.",
                               field=f)
        return None
    if data.service_from is None:
        return Invalid("Ab wann zählen die Dienstjahre? (service_from) – am ersten Vertrag Pflicht.",
                       field="service_from")
    if data.service_from > data.valid_from:
        return Invalid("Die Dienstjahre zählen spätestens ab dem Stichtag des Vertrags.",
                       field="service_from")
    return None


def _wage_problem(db: Session, book: Book, data, company: int) -> Optional[Rejected]:
    return _money_problem(db, data, company) or _first_problem(book, data)


def _time_problem(book: Book, data, weekly: int) -> Optional[Rejected]:
    if weekly > tk.WEEK_MAX:
        return Invalid("Mehr als die gesetzliche Höchstarbeitszeit (45 h pro Woche).",
                       field="weekly_minutes")
    if not tk.mask_of(data.workdays):
        return Invalid("Mindestens einen Arbeitstag wählen.", field="workdays")
    legal = tk.legal_weeks(book.person.date_of_birth, data.valid_from)
    weeks = data.vacation_weeks if data.vacation_weeks is not None else legal
    if weeks < legal:
        return Invalid(f"Weniger Ferien als gesetzlich ({legal} Wochen am Stichtag).",
                       field="vacation_weeks")
    if weeks > 12:
        return Invalid("Mehr als 12 Ferienwochen – bitte prüfen.", field="vacation_weeks")
    return None


def contract_problem(db: Session, actor: UserProfile, book: Book, data
                     ) -> tuple[Optional[TimeContract], Optional[Rejected]]:
    """►► **Darf dieser Vertrag angelegt werden?** ◄◄ Zurück der Vertrag, wie er gespeichert
    würde, oder der Grund (zweite Form: ``add_contract`` weist ab)."""
    today = _clock.today()
    problem = _person_problem(actor, book) or (
        _correction_problem(book, data, today) if data.replaces_id else None) or \
        _day_problem(book, data, today)
    if problem is not None:
        return None, problem
    problem = people.employment_problem(db, book.person, book.person.role,
                                        company_id(book.person), contract=True)
    if problem is not None:
        return None, problem
    company = company_id(book.person)
    weekly = data.weekly_minutes
    problem = _time_problem(book, data, weekly) or _wage_problem(db, book, data, company)
    if problem is not None:
        return None, problem
    c = _built(book, data, weekly)
    problem = _sequence_problem(book, c)
    return (None, problem) if problem is not None else (c, None)


def _link_problem(book: Book, prev: Optional[TimeContract], c: TimeContract) -> Optional[str]:
    """Passt ``c`` hinter ``prev``? – dieselben Regeln wie beim Anlegen, als Satz."""
    if starts_anew(book, prev, c.valid_from):
        return None if c.service_from is not None else (
            "als erster Vertrag mit Lohn fehlt ihm der Beginn der Dienstjahre (service_from)")
    extra = [f for f in FIRST_FIELDS if getattr(c, f) is not None]
    return f"«{extra[0]}» steht nur am ersten Vertrag des Arbeitsverhältnisses" if extra else None


def _sequence_problem(book: Book, new: TimeContract) -> Optional[Rejected]:
    """►► **Die ganze Folge bleibt gültig** – ein neuer oder berichtigter Vertrag ändert, was
    vor den späteren steht (ein Ende der Anstellung dazwischen macht den nächsten Vertrag zum ersten). Geprüft wird jeder Vertrag danach mit seinem neuen Vorgänger. ◄◄"""
    old = next((c for c in book.contracts if c.id == new.replaces_id), None)
    since = min(new.valid_from, old.valid_from) if old is not None else new.valid_from
    chain = sorted([c for c in book.contracts if c is not old] + [new], key=lambda c: c.valid_from)
    for prev, c in zip([None, *chain], chain):
        if c is new or c.valid_from <= since:
            continue
        why = _link_problem(book, prev, c)
        if why is not None:
            return Conflict(f"Danach passt der Vertrag ab {_clock.day(c.valid_from)} nicht mehr: "
                            f"{why}.", field="replaces_id" if old is not None else "valid_from")
    return None


def _built(book: Book, data, weekly: int) -> TimeContract:
    c = TimeContract(person_object_id=book.person.object_id, valid_from=data.valid_from,
                     weekly_minutes=weekly, replaces_id=data.replaces_id)
    c.workdays = tk.mask_of(data.workdays)
    # Leer = **gesetzlich**, gespeichert als 0: das Gesetz folgt dem Alter Tag für Tag
    # (bis zum 20. Geburtstag 5, danach 4 Wochen) – ein eingefrorener Wert täte es nicht.
    c.vacation_weeks = data.vacation_weeks if data.vacation_weeks is not None else 0
    first = starts_anew(book, _before(book, data), data.valid_from)
    c.monthly_wage, c.function = data.monthly_wage, data.function.strip()
    c.thirteenth = data.thirteenth if data.thirteenth is not None else True
    c.ahv_allowance_waived = bool(data.ahv_allowance_waived)
    c.flat_expenses, c.flat_expenses_kind = data.flat_expenses, data.flat_expenses_kind
    if first:
        c.service_from = data.service_from
        c.probation_months = (data.probation_months if data.probation_months is not None
                              else pr.PROBATION_DEFAULT)
    return c


def add_contract(db: Session, actor: UserProfile, person: UserProfile, data) -> TimeContract:
    """Ein neuer Vertrag ab Stichtag – oder die Berichtigung eines eben erfassten
    (``replaces_id``). Sperren, prüfen, schreiben; committet nicht."""
    _lock(db, person)
    book = load(db, person)
    c, problem = contract_problem(db, actor, book, data)
    if problem is not None:
        raise problem
    c.created_by = actor.id
    db.add(c)
    try:
        with db.begin_nested():
            db.flush()
    except IntegrityError:
        raise Conflict("Dieser Vertrag ist schon berichtigt.", code="stale",
                       field="replaces_id") from None
    return c


def contract_warnings(c: TimeContract, normal: Optional[int]) -> list[str]:
    """Was auffällt, aber gilt: ein Lohn bei 100 % ausserhalb des Üblichen."""
    if not has_wage(c) or not normal:
        return []
    full = pr.wage_100(c.monthly_wage, c.weekly_minutes, normal)
    if pr.WAGE_100_LOW <= full <= pr.WAGE_100_HIGH:
        return []
    return [f"Lohn bei 100 % {full:,.2f} CHF – ausserhalb von {pr.WAGE_100_LOW:,.0f} bis "
            f"{pr.WAGE_100_HIGH:,.0f}; bitte prüfen."]
