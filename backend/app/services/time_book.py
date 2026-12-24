"""►►► **Das Buch der Zeiterfassung – laden und lesen** (docs/zeiterfassung-spezifikation.md). ◄◄◄

Die untere Schicht von Zeit und Lohn: was zu einer Person gespeichert ist (Verträge, Einträge,
Feiertage, Nachweise) wird EINMAL je Lesedurchgang geladen (``load`` → ``Book``), dazu die zwei
Fragen, die jede Rechnung braucht: **Wo endet die Anstellung?** (``ends`` – der Austrittstag A aus der
Kündigung, ``domain/leaving.compute``) und **Welche Monate stehen schon in einer Zahlungsdatei?**
(``pay_slips.settled`` – bis dahin sind Absenzen und Verträge offen, ``Book.paid``). Darauf die Leser: Vertrag am Tag (``contract_on``), Soll, Stempel →
Blöcke, Absenzen, Nachweise. Das Konto rechnet ``time_ledger``, geschrieben wird in
``time_entries`` (Einträge) und ``employment`` (Verträge).

►►► **Gespeichert wird nur, was ein Mensch eingibt; alles andere wird gerechnet.** ◄◄◄
Diese Schicht importiert nichts vom Lohn (nur ``pay_slips``, das die Abrechnungen liest).
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock as _clock
from ..core import reading
from ..core.clock import ZONE
from ..domain import leaving as lv
from ..domain import policy
from ..domain import staff_facts as sf
from ..domain import timekeeping as tk
from ..models import Attachment, Document, DocumentRef, Holiday, TimeContract, TimeEntry, UserProfile
from . import attachments, pay_slips, staff_facts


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
    #: Was heute gilt: nicht ersetzt, keine Rücknahme. Ein Tupel – wer etwas anderes rechnen will, nimmt ``trial``.
    live: tuple[TimeEntry, ...]
    replaced: dict[int, TimeEntry]          # neuer Eintrag → der, den er ersetzt hat
    holidays: dict[tuple[int, date], str]   # (Gesellschaft, Tag) → Name
    names: dict[int, str]                   # user_profiles.id → Name
    #: Nachweise: Wurzel der Ersatzkette einer Absenz → Link der Datei (Feld ``time.proof``).
    proofs: dict[int, Optional[str]] = field(default_factory=dict)
    #: Monate, deren Abrechnung der Person in einer Zahlungsdatei steht (Lohn 2b) – eine
    #: Auszahlung, die dort bezahlt wird, nimmt man nicht mehr zurück.
    filed: set[date] = field(default_factory=set)
    #: ►► **Bis wann der Lohn bezahlt ist** (``timekeeping.paid_until``) – die Zeit (Absenzen) und
    #: der Lohn (Verträge). Davor ändert niemand mehr eine Absenz bzw. einen Vertrag. ◄◄
    paid: Optional[date] = None
    wage_paid: Optional[date] = None
    #: ►► **Das Ende jeder Anstellung** – der Austrittstag A aus der Kündigung (Personalangabe
    #: ``notice``, ``ends`` unten), aufsteigend. Nach A gilt kein Vertrag mehr (``contract_on``);
    #: ein Vertrag mit späterem Stichtag ist ein Wiedereintritt. ◄◄
    ends: tuple[date, ...] = ()
    #: Die Enden aus ``ends``, die eine **Befristung** setzt (Kündigung ``fixed_end``) – für die
    #: Karenz (OR 324a Abs. 1: «für mehr als drei Monate eingegangen»).
    fixed: tuple[date, ...] = ()
    #: Welche Gesellschaft einen Monat abrechnete (``wage_slips``) – bei ihr bleibt er (``employer``).
    firms: dict[date, int] = field(default_factory=dict)
    #: Gemerkt von ``absences``: (die Einträge, aus denen gelesen wurde, ihre Absenzen). ``init=False``: eine Kopie
    #: (``trial``, ``dataclasses.replace``) beginnt ohne.
    _absences: Optional[tuple[tuple[TimeEntry, ...], tuple[TimeEntry, ...]]] = field(
        default=None, init=False, repr=False, compare=False)

    def root(self, r: TimeEntry) -> int:
        """►► **Welche Sache ist dieser Eintrag?** – die Id der ersten Zeile seiner
        Ersatzkette. ◄◄ «Ende ändern» schreibt eine Absenz neu, sie bleibt aber dieselbe: ihr
        Alter (eine später erfasste verdrängt sie an ihren Tagen, nie umgekehrt) und ihr
        Nachweis (die Referenz zeigt auf ``time:<Wurzel>``) hängen an der Wurzel."""
        key = PENDING if r.id is None else r.id
        while key in self.replaced:
            key = self.replaced[key].id
        return key or 0


#: Die Id eines Eintrags vor dem Speichern (``trial``): er ist der jüngste – er gilt an seinen Tagen.
PENDING = 1 << 62


def trial(book: Book, entry: TimeEntry, gone: Optional[TimeEntry] = None) -> Book:
    """►► **Das Buch, wie es nach dem Speichern von ``entry`` wäre** – eine Kopie mit eigenen Listen;
    das geteilte Buch des Lesedurchgangs (``load``) bleibt unberührt. ◄◄ ``gone``: die Fassung, an
    deren Stelle ``entry`` tritt («Ende ändern») – ohne sie und mit ihrem Alter (``root``)."""
    replaced = dict(book.replaced)
    if gone is not None:
        replaced[PENDING] = gone
    return dataclasses.replace(book, live=(*(r for r in book.live if r is not gone), entry),
                               replaced=replaced)


def load(db: Session, person: UserProfile) -> Book:
    """Die Zeiterfassung einer Person – im Lesedurchgang (``core/reading``) einmal."""
    return reading.cached(("book", person.object_id), lambda: _load(db, person))


def _load(db: Session, person: UserProfile) -> Book:
    book = bare(db, person)
    if not book.contracts:
        return book
    oid = person.object_id
    done = pay_slips.settled(db, person=oid)
    return dataclasses.replace(book, filed=pay_slips.filed_months(db, oid), paid=tk.paid_until(done),
                               wage_paid=tk.paid_until(done, wage=True))


def bare(db: Session, person: UserProfile) -> Book:
    """►► **Das Buch, ohne nach dem bezahlten Lohn zu fragen** (``filed`` · ``paid``) ◄◄ – Verträge, Zeit und das Ende
    jeder Anstellung. ``pay_slips`` liest es, um zu wissen, welcher Monat keinen Vertrag mehr hat."""
    return reading.cached(("bare", person.object_id), lambda: _bare(db, person))


def ended(db: Session, person: UserProfile, month: date) -> bool:
    """►► **Endete die Anstellung vor diesem Monat?** ◄◄ Ein Austritt davor und an keinem Tag des Monats ein Vertrag."""
    book = bare(db, person)
    return any(e < month for e in book.ends) and all(
        contract_on(book, month + timedelta(days=i)) is None for i in range(_clock.month_end(month).day))


def _bare(db: Session, person: UserProfile) -> Book:
    oid = person.object_id
    every = (db.query(TimeContract)
             .filter(TimeContract.person_object_id == oid)
             .order_by(TimeContract.valid_from, TimeContract.id).all())
    # Eine **Berichtigung** tritt an die Stelle des berichtigten Vertrags – er gilt nie mehr.
    corrected = {c.replaces_id for c in every if c.replaces_id}
    contracts = [c for c in every if c.id not in corrected]
    rows = (db.query(TimeEntry).filter(TimeEntry.person_object_id == oid)
            .order_by(TimeEntry.id).all())
    by_id = {r.id: r for r in rows}
    gone = {r.replaces_id for r in rows if r.replaces_id}
    live = tuple(r for r in rows if r.id not in gone and r.kind != "void")
    replaced = {r.id: by_id[r.replaces_id] for r in rows if r.replaces_id in by_id}
    # Die Feiertage der Gesellschaft der Person – und jeder, die einen Monat von ihr abrechnete (``employer``).
    firms = pay_slips.firms_of(db, oid) if contracts else {}
    companies = {c for c in (company_id(person), *firms.values()) if c is not None}
    holidays = {}
    if contracts and companies:
        for h in db.query(Holiday).filter(Holiday.company_object_id.in_(companies),
                                          Holiday.is_active.is_(True)).all():
            holidays[(h.company_object_id, h.day)] = h.name
    actors = {r.created_by for r in rows if r.created_by}
    names = {u.id: u.display_name for u in
             db.query(UserProfile).filter(UserProfile.id.in_(actors)).all()} if actors else {}
    book = Book(person, contracts, rows, live, replaced, holidays, names, _proofs(db, oid), firms=firms)
    if contracts:
        announced = ends(db, book)
        book.ends = tuple(a.day for a in announced)
        book.fixed = tuple(a.day for a in announced if a.notice.by == "fixed_end")
        gone = lapsed(contracts, book.ends)
        book.contracts = [c for c in contracts if c not in gone]
    return book


def lapsed(contracts: list[TimeContract], ends) -> list[TimeContract]:
    """►►► **Welche Verträge fallen mit der Kündigung weg?** ◄◄◄ – eine schon eingetragene Änderung (Lohn, Pensum) mit
    Stichtag nach dem Austritt. Sie gehört zum beendeten Arbeitsverhältnis: ohne diese Regel liefe der Lohn dort weiter,
    als wäre es ein Wiedereintritt. Den erkennt man an ``service_from`` (am ersten Vertrag Pflicht, sonst verboten).
    Abgeleitet: fällt die Kündigung weg, gilt der Vertrag wieder."""
    out: list[TimeContract] = []
    prev: Optional[TimeContract] = None
    for c in sorted(contracts, key=lambda c: c.valid_from):
        end = next((e for e in sorted(ends) if e >= prev.valid_from), None) if prev is not None else None
        if end is not None and end < c.valid_from and c.service_from is None:
            out.append(c)
        else:
            prev = c
    return out


PROOF_PART = "time:"


def _proofs(db: Session, oid: int) -> dict[int, Optional[str]]:
    """►►► **Der Nachweis einer Absenz ist ein Dokument im Feld ``time.proof``** ◄◄◄ – an der
    Person, Teil ``time:<Wurzel der Ersatzkette>``. Keine zweite Ablage: «da» heisst, die
    Referenz besteht (``services/fields._proof`` setzt sie). Der Teil ist privat, die Adresse darum befristet."""
    rows = (db.query(DocumentRef.part, Attachment.id, Attachment.token, Document.viewers, Document.object_id)
            .join(Document, Document.id == DocumentRef.document_id)
            .outerjoin(Attachment, Attachment.id == Document.file_id)
            .filter(DocumentRef.object_id == oid, DocumentRef.field == "time.proof",
                    DocumentRef.is_active.is_(True), Document.deleted_at.is_(None)).all())
    out: dict[int, Optional[str]] = {}
    for part, file_id, token, viewers, nr in rows:
        head, _, rid = (part or "").partition(":")
        if head + ":" == PROOF_PART and rid.isdigit():
            out[int(rid)] = attachments.numbered(attachments.sealed_url(file_id, token, viewers), nr) if token else None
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


def fixed_end(book: Book, c: TimeContract) -> Optional[date]:
    """Das vereinbarte Ende, wenn die Anstellung von ``c`` befristet ist (``Book.fixed``), sonst ``None``."""
    end = employment_end(book, c)
    return end if end is not None and end in book.fixed else None


def closes(book: Book, c: TimeContract) -> Optional[date]:
    """Endet die Anstellung mit diesem Vertrag? – A, wenn ``c`` am Tag A gilt, sonst ``None``."""
    end = employment_end(book, c)
    return end if end is not None and contract_on(book, end) is c else None


def daily_soll(c: TimeContract) -> int:
    """Das Soll eines Arbeitstags (ganze Minuten) = Wochenminuten ÷ Arbeitstage, je Tag gerundet."""
    n = len(tk.days_of(c.workdays))
    return tk.whole(c.weekly_minutes / n) if n else 0


def holiday(book: Book, d: date) -> Optional[str]:
    if contract_on(book, d) is None:
        return None
    return book.holidays.get((employer(book, d), d))


def in_pattern(book: Book, d: date) -> bool:
    c = contract_on(book, d)
    return bool(c and c.workdays & (1 << d.weekday()))


def is_workday(book: Book, d: date) -> bool:
    return in_pattern(book, d) and holiday(book, d) is None


def soll(book: Book, d: date) -> int:
    return daily_soll(contract_on(book, d)) if is_workday(book, d) else 0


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

def absences(book: Book) -> tuple[TimeEntry, ...]:
    """►► **Die geltenden Absenzen – je Buch einmal herausgesucht.** ◄◄ Jeder Tag des Kontos fragt danach; jedes Mal
    alle Einträge durchzugehen, kostete bei doppelt so vielen Jahren das Vierfache. Gemerkt am Buch und nur, solange
    es dieselben Einträge sind (``is``): ``trial`` rechnet immer mit seinen eigenen."""
    kept = book._absences
    if kept is None or kept[0] is not book.live:
        kept = book._absences = (book.live, tuple(r for r in book.live if r.kind == "absence"))
    return kept[1]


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


def absence_minutes(book: Book, a: TimeEntry, d: date) -> int:
    s = soll(book, d)
    return s if a.minutes is None else min(a.minutes, s)


def workdays_in(book: Book, a: date, b: date) -> list[date]:
    out, d = [], a
    while d <= b:
        if is_workday(book, d):
            out.append(d)
        d += timedelta(days=1)
    return out


def case_of(book: Book, a: TimeEntry) -> TimeEntry:
    """►►► **Derselbe Unfall?** ◄◄◄ Eine Absenz «Unfall» mit demselben Unfalltag, die lückenlos an eine
    frühere anschliesst (nur freie Tage dazwischen – 100 %, danach 50 %), ist derselbe Fall: eine
    Suva-Meldung, eine Sperrfrist, kein Rückfall. Zurück die erste Absenz des Falls; liegt Arbeit
    dazwischen, ist es ein neuer (Rückfall). Jede andere Art ist immer ihr eigener Fall."""
    if a.art != tk.ACCIDENT or a.event_day is None:
        return a
    first = a
    before = sorted((x for x in absences(book) if x is not a and x.art == a.art and x.event_day == a.event_day
                     and (x.day, book.root(x)) < (a.day, book.root(a))),
                    key=lambda x: (x.day, book.root(x)), reverse=True)
    for x in before:
        if not workdays_in(book, (x.until or x.day) + timedelta(days=1), first.day - timedelta(days=1)):
            first = x
    return first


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


def is_running(b: Block, now: datetime) -> bool:
    return b.end is None and reaches(b.start, now)


# ─── Wer darf was ───────────────────────────────────────────────────────────────────

def stamp_closed(book: Book, actor: UserProfile, d: date, today: date) -> bool:
    """►►► **Sind die Stempel dieses Tages für ``actor`` abgeschlossen?** ◄◄◄ Die Person trägt 7 Tage lang
    selbst nach; danach nur noch der Admin, bis die Abrechnung, die den Tag rechnet, sich nicht mehr
    ändert (``Book.paid``, wie eine Absenz). EINE Regel für Tor (``time_entries`` · ``task_time.assign``) und
    Ansicht (``time_view``)."""
    return tk.closed(d, today) and (not policy.may(actor, "time.late") or tk.paid(d, book.paid))


def may_see(actor: UserProfile, person: UserProfile) -> bool:
    """Jede Person sieht nur ihre eigene Zeiterfassung, der Admin alle."""
    return policy.may(actor, "time.see", person.object_id)


def wage_contract(book: Book, d: date) -> Optional[TimeContract]:
    """►► **Die Anstellung** am Tag ``d`` – sonst die nächste, die beginnt (jeder Vertrag trägt den
    Lohn). ◄◄ ``None``: die Person ist (noch) nicht im Lohn."""
    return contract_on(book, d) or next((c for c in book.contracts if c.valid_from > d), None)


def first_of(book: Book, c: TimeContract) -> Optional[TimeContract]:
    """Der erste Vertrag des Arbeitsverhältnisses, zu dem ``c`` gehört (er trägt ``service_from``
    und die Probezeit) – nach einem Ende (``employment_end``) beginnt ein neues."""
    start, prev = None, None
    for x in book.contracts:
        if x.valid_from > c.valid_from:
            break
        if start is None or starts_anew(book, prev, x.valid_from):
            start = x
        prev = x
    return start


def starts_anew(book: Book, prev: Optional[TimeContract], d: date) -> bool:
    """Beginnt am Tag ``d`` ein neues Arbeitsverhältnis? – kein Vertrag davor, oder seine
    Anstellung endete vorher (ein Wiedereintritt)."""
    if prev is None:
        return True
    end = employment_end(book, prev)
    return end is not None and end < d


def company_id(person: Optional[UserProfile]) -> Optional[int]:
    """►►► **Bei welcher Gesellschaft ist die Person angestellt?** – ihre Firma
    (``user_profiles.company_object_id``), EINE Quelle für jede Person (Inhaber 16.12.2026). ◄◄◄
    Der Vertrag trägt keine Gesellschaft: Feiertage, Lohn-Sätze, Lohnlauf, Quellensteuer und
    Jahreslisten lesen die Gesellschaft hier. Wer einen Vertrag hat, zeigt auf eine unserer
    Gesellschaften (``people.employment_problem``). Eine freigegebene Abrechnung hält ihre
    Gesellschaft fest (``wage_slips.company_object_id``): ihr Monat bleibt dort (``employer``), alles
    Übrige rechnet die heutige."""
    return person.company_object_id if person is not None else None


def employer(book: Book, d: date) -> Optional[int]:
    """►► **Bei welcher Gesellschaft zählt der Monat des Tages ``d``?** ◄◄ Bei der, die ihn abrechnete – auch wenn die
    Person inzwischen bei einer anderen ist; sonst bei der von heute (``company_id``)."""
    return book.firms.get(d.replace(day=1)) or company_id(book.person)


def wage_at(book: Book, c: Optional[TimeContract], company: Optional[int], d: Optional[date] = None) -> bool:
    """Gilt der Vertrag ``c`` am Tag ``d`` bei dieser Gesellschaft (``employer``)? ◄◄ Ohne Tag: bei der von heute oder
    einer, die schon einen Monat abrechnete – die Zeit eines Monats rechnet der Monat danach ab, auch nach einem Wechsel."""
    if c is None or company is None:
        return False
    return employer(book, d) == company if d is not None else company in (company_id(book.person), *book.firms.values())


# ─── Das Ende der Anstellung (die Kündigung, Lohn 3) ───────────────────────────────────────

#: Absenzarten, die den Austrittstag berühren (Probezeit, Sperrfristen, Vaterschaft).
END_ARTS = lv.SICK + lv.SERVICE + lv.MOTHER + (lv.FATHER,)


def inputs(db: Session, book: Book, rows, day: date) -> Optional[lv.Inputs]:
    """►► **Was der Austrittstag braucht** – Anstellung (am Tag ``day`` bzw. die letzte davor) samt
    der Frage, ob ihr Arbeitsvertrag unterschrieben ist (``staff_facts.contract_papers`` – sonst gilt
    1 Monat Probezeit), die Absenz-Tage je Wurzel, Arbeitstage, Kinder, Geschlecht. ``None``: keine
    Anstellung. Die Arbeitstage liest A ohne das Ende, das sie erst rechnet (``ends``). ◄◄"""
    wages = [c for c in book.contracts if c.valid_from <= day]
    if not wages:
        return None
    c = wages[-1]
    first = first_of(book, c) or c
    paper = staff_facts.contract_papers(db, book.person.object_id, [first.id]).get(first.id)
    emp = lv.Employment(first.service_from or first.valid_from, first.probation_months,
                        bin(c.workdays).count("1") or 5,
                        written=paper is not None and paper.signed is not None)
    days: dict[date, lv.Day] = {}
    for a in absences(book):
        if a.art not in END_ARTS:
            continue
        d = a.day
        case = book.root(case_of(book, a))
        while d <= (a.until or a.day):
            if covering(book, d) is a:
                days[d] = lv.Day(a.art, a.minutes is None, case)
            d += timedelta(days=1)
    births = tuple(date.fromisoformat(r.value["born"]) for r in rows
                   if r.kind == "child" and r.value and r.value.get("born")
                   and r.confirmed_by is not None)
    sex = staff_facts.at(None, 0, "sex", day, rows=rows)
    open_ = dataclasses.replace(book, ends=tuple(e for e in book.ends if e < c.valid_from))
    return lv.Inputs(emp, days, lambda d: is_workday(open_, d), births,
                     bool(sex and sex.value and sex.value.get("sex") == "male"))


def notice_of(value: dict, received: date) -> lv.Notice:
    req = value.get("requested_exit")
    return lv.Notice(value["by"], received, bool(value.get("immediate")),
                     date.fromisoformat(req) if isinstance(req, str) else req)


@dataclass
class Announced:
    """Die geltende Kündigung einer Person und ihr Austrittstag."""
    fact: Any
    notice: lv.Notice
    exit: lv.Exit
    value: dict

    @property
    def day(self) -> Optional[date]:
        return self.exit.day


def ends(db: Session, book: Book, rows=None, today: Optional[date] = None) -> list[Announced]:
    """►►► **Das Ende jeder Anstellung** – je Arbeitsverhältnis die geltende Kündigung mit ihrem A,
    aufsteigend (``Book.ends``). ◄◄◄ Die Kündigungen nach Stichtag (``sf.alive``): eine spätere mit
    Stichtag bis A ersetzt die vorige (dasselbe Arbeitsverhältnis), eine nach A gehört zum nächsten
    (Wiedereintritt); «Beenden» vor A nimmt sie zurück; eine nichtige gibt kein Ende."""
    rows = staff_facts.rows_of(db, book.person.object_id) if rows is None else rows
    today = today or _clock.today()
    chain = [r for r in sf.alive([r for r in rows if r.kind == "notice" and r.key == ""])
             if r.valid_from <= today]
    out: list[Announced] = []
    pending: Optional[Announced] = None
    for r in chain:
        if pending is not None and r.valid_from > pending.day:
            out.append(pending)
        pending = None
        if not r.value:
            continue
        over = tuple(a.day for a in out)
        off = lapsed(book.contracts, over)
        part = dataclasses.replace(book, ends=over, contracts=[c for c in book.contracts if c not in off])
        inp = inputs(db, part, rows, r.valid_from)
        if inp is None:
            continue
        n = notice_of(r.value, r.valid_from)
        e = lv.compute(inp, n)
        if e.day is not None:
            pending = Announced(r, n, e, r.value)
    return out + ([pending] if pending is not None else [])
