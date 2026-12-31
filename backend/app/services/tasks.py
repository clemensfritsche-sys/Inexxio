"""►►► **Aufgaben – wer macht was** (Projektakte `docs/konzept/aufgaben.md`). ◄◄◄

Eine **Aufgabe** ist eine Stelle im ERP, an der jemand etwas tun muss – abgeleitet, nie
angelegt, nie abgehakt (``collect``). Sie hat einen festen Schlüssel, einen Ort (Datensatz und
Stelle darin), die Kompetenz, die sie braucht, und ein Datum. **Die Kompetenz folgt dem Ort**
(§3.1): am Prozessschritt die des Schritts, an einer fremden Person «Büro», an mir nur
ich, an der eigenen Gesellschaft der Admin.

**Eine Liste, kein Zuteilen** (Inhaber 06.12.2026, ``view``): jede Person sieht jede Aufgabe, die
sie darf und kann, das früheste Datum zuerst (das Arztpraxis-Modell, §5). **Wer eine nimmt, hat
sie** (``take``): eine Person hat höchstens eine, eine Aufgabe höchstens eine Person
(``task_focus``, zwei eindeutige Schlüssel); eine erledigte zählt nicht mehr (``_holders``) und endet mit dem Speichern, das sie erledigte (``settle``).

Gespeichert wird nur ``task_focus`` (wer woran ist) und ``user_profiles.competences`` (wer was
kann); das Log schreibt die Datenbank selbst.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import date, datetime
from typing import Callable, Iterable, Optional

from sqlalchemy import any_, event, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from ..core import clock, locks, report
from ..core.database import SessionLocal
from ..domain import competences as comp
from ..domain import policy, task_order, task_words
from ..domain.errors import Conflict, Forbidden, Invalid, NotFound
from ..models import CompanySettings, ObjectRef, TaskFocus, TimeContract, UserProfile
from ..schemas.tasks import TaskMark, TasksOut


@dataclass(frozen=True)
class Task:
    """Eine Aufgabe – mehr gibt es nicht über sie zu wissen (kein Satz: was zu tun ist, sieht
    man an der Stelle)."""
    key: str
    object_id: int
    #: Die Stelle im Datensatz (``data-todo``): ein Abschnitt oder ``step:<id>``.
    part: str
    #: Die nötige Kompetenz – ``None``: keine; mehrere (ein Schritt, «Wer kann das?»): eine davon genügt.
    competence: Optional[str | tuple[str, ...]]
    #: Das Datum (§5): seit wann es zu tun ist.
    since: datetime
    #: Nur diese Person (Objektnummer) – die eigene Zeiterfassung, die eigenen Angaben.
    only: Optional[int] = None
    #: Das nötige Recht (``domain/policy``).
    rule: str = "erp"
    #: Hinter einem Schloss (``services/viewers``): nur diese Personen – ``None``: offen.
    viewers: Optional[tuple[int, ...]] = None
    #: Eine persönliche Mail: nur diese Personen – auch in der Übersicht des Admins steht sie nicht (U86).
    personal: Optional[tuple[int, ...]] = None
    #: Zuerst diese Personen: sie stehen im «An» – ``None``: wer es darf und kann.
    asked: Optional[tuple[int, ...]] = None
    #: Nie diese Personen (Objektnummern) – die zweite Person ist nie, wer es tat (T3, T8, T9; E11).
    not_for: tuple[int, ...] = ()
    #: Die zweite Person (T3, T8, T9, Nachweis): der Admin kann es auch ohne die Fähigkeit – wie am Schritt selbst.
    second: bool = False
    #: Was der Auftrag über die Zeit sagt (Termin, «Fertig bis») – nur für die Reihenfolge (``domain/task_order``).
    timing: Optional[task_order.Timing] = None
    #: Wie die Sache heisst, wo die Art allein es nicht sagt: der Schritt, die Angabe (``domain/task_words``).
    name: Optional[str] = None

    @property
    def shared(self) -> bool:
        """►► **Mitmachen** (Inhaber 22.12.2026): am Schritt eines Auftrags dürfen mehrere zugleich sein. ◄◄ Jede andere
        Aufgabe hat eine Person (dieselbe Grenze zieht der eindeutige Index an ``task_focus``)."""
        return self.key.startswith("step:")


def start_of(d: date) -> datetime:
    """Ein Tag als Zeitpunkt (Beginn, Europe/Zurich) – für das Datum einer Aufgabe."""
    from . import time_book
    return time_book.instant(d, 0)


def _hash(value: str) -> str:
    return hashlib.sha1(value.encode()).hexdigest()[:12]


# ─── Die Quellen ──────────────────────────────────────────────────────────────────────

#: Eine Quelle: ``(db, staff, now)`` → ihre Aufgaben.
Source = Callable[[Session, list[UserProfile], datetime], list[Task]]

#: ►►► **Jede Quelle meldet sich an** (``source``) – der Kern hier kennt keine. ◄◄◄ Die Quellen
#: der bleibenden Teile stehen unten in dieser Datei; der Neubau meldet seine ebenso an. So kommt
#: und geht ein Teil, ohne dass diese Datei es merkt (Bauplan E0/E1). Reihenfolge = Anmeldung; ein Schlüssel zählt einmal (der erste).
SOURCES: list[Source] = []

#: Welche Arten (``kind_of``) eine Quelle schon lieferte – gemerkt beim Rechnen, damit ``settle`` zuerst nur die
#: Quellen der genommenen Aufgaben fragt. Fehlt eine Art, fragt er alle: nur eine Abkürzung, nie eine Aussage.
KINDS: dict[Source, set[str]] = {}


def kind_of(key: str) -> str:
    """Die Art einer Aufgabe – der Schlüssel bis zum ersten «:»."""
    return key.split(":", 1)[0]


def source(fn: Source) -> Source:
    """Eine Quelle anmelden."""
    SOURCES.append(fn)
    return fn


def _messages(db: Session, staff: list[UserProfile]) -> list[Task]:
    """Offene Nachrichten (``communication.open_threads``): von aussen → an der fremden Person, «Büro» – oder wer von uns
    im «An» steht; ist diese Person heute abwesend, wieder alle. Persönlich → nur diese Personen; intern an eine
    Mitarbeiterin → nur sie."""
    from . import communication
    people = {p.object_id: p for p in staff}
    out: list[Task] = []
    for t in communication.open_threads(db):
        asked = t.asked
        if asked is not None and t.personal is None and all(_away(db, people[i]) for i in asked if i in people):
            asked = None
        # Der Schlüssel folgt der Nachricht, nicht der Abwesenheit – sonst endete eine genommene Aufgabe über Nacht.
        extra = "".join(f":{mark}{_hash(','.join(map(str, who)))}" for mark, who in (
            ("", t.viewers), ("p", t.personal), ("a", t.asked if t.personal is None else None)) if who is not None)
        out.append(Task(key=f"msg:{t.place}:{_hash(t.topic)}{extra}", object_id=t.place,
                        part="kommunikation", since=t.at,
                        competence=None if t.only or asked else comp.COMMUNICATION, only=t.only,
                        viewers=t.viewers, personal=t.personal, asked=asked))
    return out


def _held(db: Session) -> list[Task]:
    """Aussortierte Anfragen der Website (``services/spam``), über die noch niemand entschied –
    an der Gesellschaft, die sie bekommen hätte, «Büro», **je Absender eine**: nichts gerät
    in Vergessenheit, und ein Bot füllt «zu tun» nicht."""
    from . import spam
    # Je Absender EINE Aufgabe (ein Bot schickt hunderte); das Datum ist seine älteste offene.
    return [Task(key=f"held:{g[-1].id}", object_id=g[0].company, part="aussortiert",
                 since=g[-1].at, competence=comp.COMMUNICATION)
            for g in spam.by_sender(spam.open_held(db))]


def _mailboxes(db: Session) -> list[Task]:
    """►► **Ein Postfach, dessen Verbindung abgelaufen ist** – an seiner Gesellschaft, für den Admin; ein persönliches an
    der Person, nur für sie. ◄◄ Bis es neu verbunden ist, kommt keine Mail herein und keine hinaus; danach macht es
    weiter, wo es aufhörte."""
    from ..domain import communication as dc
    from ..models import Mailbox
    out: list[Task] = []
    for mb in db.query(Mailbox).filter(Mailbox.is_active.is_(True), Mailbox.problem.isnot(None)):
        person = dc.person_of(mb.channel)
        oid = person or dc.company_of(mb.channel)
        if oid is not None:
            out.append(Task(key=f"mailbox:{oid}", object_id=oid, part="kommunikation", competence=None, only=person,
                            rule="erp" if person else "mailbox.connect", since=mb.synced_at or mb.created_at))
    return out


def _proposals(db: Session) -> list[Task]:
    """Offene Vorschläge am Datensatz, aus dem «+» oder aus Claude – nur für die Person, die sie
    vorbereiten liess (``only``), und auch für den Admin unsichtbar (``personal``): er sähe die Karte dort nicht. Datum = der älteste offene Vorschlag dort."""
    from . import handgriff
    return [Task(key=f"proposal:{r.object_id}:{r.only}",
                 object_id=r.object_id, part="handgriffe", since=r.since,
                 competence=None, only=r.only, personal=(r.only,))
            for r in handgriff.open_where(db)]


def _unfiled(db: Session) -> list[Task]:
    """Ein Dokument ohne Zuordnung (hängt an keinem Datensatz, nicht gelöscht) – Aufgabe nur für
    die Person, die es freigab, an der Referenz des Dokuments. Freigeben ohne Referenz bleibt
    möglich (ein 3D-Modell muss da sein, bevor der Artikel-Entwurf es als Unterlage nimmt), aber
    nichts geht still verloren. Vom System Abgelegtes (ohne ``created_by``) zählt nicht.

    Eine abgelöste Fassung (die alte AGB) hängt am neuen Dokument – eine Referenz wie jede
    andere, dann ist sie keine Aufgabe (T3 Nr. 37). Und der unterschriebene Scan ist zugeordnet durch das Papier, das er ablöst: steht es in
    einem Pflichtfeld (die Jahresrechnung), bleibt das Feld dort und der Scan trägt selbst keine Referenz (``documents.replace``)."""
    from ..models import Document, DocumentRef
    hanging = (db.query(DocumentRef.id).filter(DocumentRef.document_id == Document.id,
                                               DocumentRef.is_active.is_(True)).exists())
    under, held = aliased(DocumentRef), aliased(DocumentRef)
    replaces = (db.query(under.id).join(held, held.document_id == under.document_id).filter(
        under.object_id == Document.object_id, under.is_active.is_(True), held.is_active.is_(True), held.field.isnot(None)).exists())
    rows = (db.query(Document.object_id, UserProfile.object_id, Document.created_at, Document.viewers)
            .join(UserProfile, UserProfile.id == Document.created_by)
            .filter(Document.deleted_at.is_(None), UserProfile.object_id.isnot(None), ~hanging, ~replaces).all())
    return [Task(key=f"unfiled:{oid}", object_id=oid, part="referenz", since=at, competence=None,
                 only=by, viewers=tuple(v) if v is not None else None)
            for oid, by, at, v in rows]


def _own_people(db: Session, staff: list[UserProfile], now: datetime) -> list[Task]:
    """Was nur die Person selbst kann: ihre Zeiterfassung («Gehen» fehlt, Nachweis) und ihre
    Pflichtangaben. Angaben eines Kunden sind keine Aufgabe – sie fehlen erst dort, wo etwas sie
    braucht (die Zahlung sagt es)."""
    from . import people, time_book, time_ledger
    from ..domain import timekeeping as tk
    out: list[Task] = []
    today = clock.local_day(now)
    with_contract = {o for (o,) in db.query(TimeContract.person_object_id).distinct().all()}
    for person in staff:
        oid = person.object_id
        if oid in with_contract:
            admin = policy.is_admin(person)
            for kind, day, _label in time_ledger.tasks(time_book.load(db, person), now, late=True):
                late = tk.closed(day, today) and kind != "proof"    # nur der Admin kann noch
                if admin or not late:
                    out.append(Task(key=f"time:{oid}:{kind}:{day.isoformat()}", object_id=oid,
                                    part="zeiterfassung", since=start_of(day), competence=None, only=oid))
                # Ab dem 5. Tag sieht ihn auch der Admin – er kann ihn bis zur Lohnabrechnung
                # richtigstellen; sonst ginge er still verloren.
                if kind != "proof" and (today - day).days >= tk.ESCALATE_DAYS and not admin:
                    out.append(Task(key=f"time-admin:{oid}:{kind}:{day.isoformat()}",
                                    object_id=oid, part="zeiterfassung", since=start_of(day),
                                    competence=None, rule="admin"))
        for m in people.missing_fields(person):
            out.append(Task(key=f"field:{oid}:{m['key']}", object_id=oid, part=m["section"],
                            since=person.created_at, competence=None, only=oid, name=m["label"]))
    return out


def _pay(db: Session, staff: list[UserProfile], now: datetime) -> list[Task]:
    """►► **Lohn (D1)** – an der Person, Abschnitt «lohn». ◄◄ Fehlende Pflichtangaben einer
    Anstellung mit Lohn (die der Person nur sie, ab dem 5. Tag auch der Admin; die des Admins nur
    er), gemeldete Angaben bestätigen (Admin) und der Arbeitsvertrag: erledigt erst, wenn der
    unterschriebene Scan das Papier im Feld ``staff.contract`` abgelöst hat (``documents.replace``)
    – die Unterschrift im ERP allein genügt nicht."""
    from . import staff_facts, time_book
    from ..domain import staff_facts as sf
    from ..domain import timekeeping as tk
    out: list[Task] = []
    today = clock.local_day(now)
    for person in staff:
        oid = person.object_id
        book = time_book.load(db, person)
        contract = time_book.wage_contract(book, today)
        if contract is None:
            continue
        since = contract.created_at
        for m in staff_facts.missing(db, person, day=today):
            if m["key"] == "date_of_birth":
                continue                    # die Stammdaten fragen selbst danach
            if m["by"] == sf.ADMIN:
                out.append(Task(key=f"pay-admin:{oid}:{m['key']}", object_id=oid,
                                part=staff_facts.SECTION, since=since, competence=None,
                                rule="admin", name=m["label"]))
                continue
            out.append(Task(key=f"field:{oid}:{m['key']}", object_id=oid,
                            part=staff_facts.SECTION, since=since, competence=None, only=oid, name=m["label"]))
            if (today - clock.local_day(since)).days >= tk.ESCALATE_DAYS \
                    and not policy.is_admin(person):
                out.append(Task(key=f"pay-admin:{oid}:{m['key']}", object_id=oid,
                                part=staff_facts.SECTION, since=since, competence=None,
                                rule="admin", name=m["label"]))
        if staff_facts.pk_open(person, contract, staff_facts.rows_of(db, oid), today, book):
            out.append(Task(key=f"pay-pk-in:{oid}", object_id=oid, part=staff_facts.SECTION, since=since,
                            competence=None, rule="pay.admin"))
        out += [Task(key=f"pay-contract:{c.id}", object_id=oid, part=staff_facts.SECTION,
                     since=c.created_at, competence=None, rule="admin")
                for c in _unsigned(db, book, today)]
    out += [Task(key=f"pay-confirm:{r.id}", object_id=r.person_object_id,
                 part=staff_facts.SECTION, since=r.created_at, competence=None, rule="admin")
            for r in staff_facts.pending(db)]
    return out


def _unsigned(db: Session, book, today: date) -> list:
    """Die Verträge mit Lohn (heute und geplant), deren unterschriebenes Papier noch fehlt –
    dieselbe Regel wie die Anstellung (``staff_facts.contract_papers``)."""
    from . import staff_facts, time_book
    now = time_book.contract_on(book, today)
    wanted = [c for c in book.contracts if c is now or c.valid_from > today]
    papers = staff_facts.contract_papers(db, book.person.object_id, [c.id for c in wanted])
    return [c for c in wanted if c.id not in papers or papers[c.id].signed is None]


def _companies(db: Session) -> list[Task]:
    """An einer eigenen Gesellschaft: fehlende Feiertage, fehlende Rechtstexte und eine neue Fassung der
    Vorlage – nur der Admin."""
    from . import holidays, legal
    out: list[Task] = []
    today = clock.today()
    own = [c for c in db.query(CompanySettings).filter(
        CompanySettings.is_own.is_(True), CompanySettings.is_active.is_(True)).all() if c.object_id]
    born = dict(db.query(ObjectRef.object_id, ObjectRef.created_at).filter(
        ObjectRef.object_id.in_([c.object_id for c in own])).all()) if own else {}
    for c in own:
        for kind in legal.FIELD_OF:
            if legal.document_of(db, c, kind) is None:
                out.append(Task(key=f"legal:{c.object_id}:{kind}", object_id=c.object_id,
                                part="dokumente", since=born.get(c.object_id) or clock.utcnow(),
                                competence=None,
                                rule="admin"))
            newer = legal.outdated(db, c, kind)
            if newer is not None:
                # Eine neue Fassung der Vorlage gilt (z. B. AGB vom 24.12.2026): «Aus Vorlage».
                out.append(Task(key=f"legal:{c.object_id}:{kind}:{newer.isoformat()}", object_id=c.object_id,
                                part="dokumente", since=start_of(newer), competence=None, rule="admin"))
        for found in holidays.holiday_tasks(db, c, today):
            out.append(Task(key=f"holidays:{c.object_id}:{_hash(found.label)}",
                            object_id=c.object_id, part="feiertage",
                            since=start_of(found.day), competence=None,
                            rule="admin"))
    return out


def _ai_cap(db: Session) -> list[Task]:
    """Der Deckel der KI ist nahe (ab 80 % des Tages) – eine Aufgabe für den Admin, am Betreiber,
    wie Feiertage und Rechtstexte."""
    from . import ai, sites
    if not ai.near_cap(db):
        return []
    op = sites.find_operator(db)
    if op is None or not op.object_id:
        return []
    return [Task(key=f"ai-cap:{op.object_id}", object_id=op.object_id, part="ki",
                 since=start_of(clock.today()), competence=None, rule="admin")]


def _payroll(db: Session) -> list[Task]:
    """Der Lohnlauf an der Gesellschaft (Plan §10): Lauf, Datei, bezahlt, Quellensteuer,
    AHV-Akonto, Jahresende – nur der Admin, **ohne Beträge** (``payroll_qst.due``)."""
    from . import payroll_qst
    return [Task(key=d.key, object_id=d.company, part=d.part, since=start_of(d.day),
                 competence=None, rule="pay.admin", timing=task_order.deadline(d.due)) for d in payroll_qst.due(db)]


def _pay_order(db: Session) -> list[Task]:
    """►► **Der Zahlungsauftrag wartet** – nur auf die zweite Person, am Papier selbst, ohne Beträge
    (``pay_journal.waiting``); sie braucht dafür keine Rechte am Lohn. ◄◄"""
    from . import pay_journal
    return [Task(key=f"pay-order:{w.company}:{w.month}", object_id=w.document, part="unterschriften", since=w.since,
                 competence=None, only=w.checker, viewers=w.viewers,
                 timing=task_order.deadline(w.execution)) for w in pay_journal.waiting(db)]


def _pay_time(db: Session, staff: list[UserProfile]) -> list[Task]:
    """Die Zeit im Lohn (2b) an der Person, Abschnitt «lohn» – nur der Admin, ohne Beträge: EO
    anmelden, Unfall der Suva melden, bei der Quellensteuer anmelden, Spesen bestätigen
    (``payroll_time.due``)."""
    from . import payroll_time, staff_facts
    return [Task(key=d.key, object_id=d.person, part=staff_facts.SECTION, since=d.since,
                 competence=None, rule="pay.admin", timing=task_order.deadline(d.due)) for d in payroll_time.due(db, staff)]


def _leaving(db: Session, staff: list[UserProfile]) -> list[Task]:
    """Der Austritt (Lohn 3) an der Person, Abschnitt «lohn» – nur der Admin, ohne Beträge:
    Schlussabrechnung, Abmeldungen, Abredeversicherung, Rückgabe, Zugang, Zeugnis, Lohnnachgenuss,
    Ferienkürzung (``payroll_exit.due``)."""
    from . import payroll_exit, staff_facts
    return [Task(key=d.key, object_id=d.person, part=staff_facts.SECTION, since=start_of(d.day),
                 competence=None, rule="pay.admin", timing=task_order.deadline(d.due), name=d.name)
            for d in payroll_exit.due(db, staff)]


def staff_of(db: Session) -> list[UserProfile]:
    return (db.query(UserProfile).filter(UserProfile.role.in_(policy.STAFF_ROLES),
                                         UserProfile.object_id.isnot(None))
            .order_by(UserProfile.object_id).all())


def collect(db: Session, staff: Optional[list[UserProfile]] = None) -> list[Task]:
    """►► **Alles, was zu tun ist** – jede angemeldete Quelle einmal gefragt (``SOURCES``), nichts
    gespeichert; als EIN Lesedurchgang (``core/reading``: Zeiterfassung, Personalangaben,
    Abrechnungen je Person einmal). ◄◄"""
    from ..core import reading
    staff = staff_of(db) if staff is None else staff
    now = clock.utcnow()
    with reading.once():
        found = []
        for fn in SOURCES:
            got = fn(db, staff, now)
            KINDS.setdefault(fn, set()).update(kind_of(t.key) for t in got)
            found += got
    unique: dict[str, Task] = {}
    for t in found:
        unique.setdefault(t.key, t)
    return list(unique.values())


# Die Quellen der bleibenden Teile – je mit ihrer eigenen Form, hier auf ``Source`` gebracht.
source(lambda db, staff, now: _messages(db, staff))
source(lambda db, staff, now: _held(db))
source(lambda db, staff, now: _mailboxes(db))
source(lambda db, staff, now: _proposals(db))
source(lambda db, staff, now: _unfiled(db))
source(_own_people)
source(_pay)
source(lambda db, staff, now: _companies(db))
source(lambda db, staff, now: _ai_cap(db))
source(lambda db, staff, now: _payroll(db))
source(lambda db, staff, now: _pay_order(db))
source(lambda db, staff, now: _pay_time(db, staff))
source(lambda db, staff, now: _leaving(db, staff))


# ─── Wer darf und kann ─────────────────────────────────────────────────────────────────

def may(person: UserProfile, task: Task) -> bool:
    """►► **Darf und kann diese Person die Aufgabe?** – Recht (Tor) und Kompetenz. ◄◄"""
    if task.viewers is not None and person.object_id not in task.viewers:
        return False
    if any(who is not None and person.object_id not in who for who in (task.personal, task.asked)):
        return False
    if person.object_id in task.not_for:
        return False
    if task.only is not None:
        return person.object_id == task.only
    if not policy.may(person, task.rule):
        return False
    return comp.able(person.competences, task.competence, admin=task.second and policy.is_admin(person))


def place_of(task: Task, me: Optional[int]) -> task_order.Place:
    """Der Platz einer Aufgabe für diese Person, mit dem Satz dazu (``domain/task_order``)."""
    return task_order.place(task.timing, clock.local_day(task.since), me, clock.today(), second=task.second)


def _order(tasks: Iterable[Task], me: Optional[int]) -> list[tuple[Task, task_order.Place]]:
    """►► **Heute nötig zuerst** – die EINE Reihenfolge für Feed und «Jetzt» (gleich: das ältere, dann der Schlüssel). ◄◄"""
    placed = [(t, place_of(t, me)) for t in tasks]
    return sorted(placed, key=lambda x: (x[1].group, x[1].day, x[0].since, x[0].key))


# ─── Wer woran ist ─────────────────────────────────────────────────────────────────────

def _holders(db: Session, by_key: dict[str, Task], staff: list[UserProfile]) -> dict[str, list[int]]:
    """►► **Wer welche Aufgabe hat** (wer zuerst kam, zuerst) – was sich selbst erledigt hat, zählt nicht: die Aufgabe
    gibt es nicht mehr (erledigt), oder die Person darf oder kann sie nicht mehr. An einem Schritt zählt, wer
    mitmacht, auch ohne die Fähigkeit – und bleibt dabei, wenn die Fachperson geht. Hier nur
    ausgeblendet; freigegeben wird es in ``settle``. ◄◄"""
    people = {p.object_id: p for p in staff}
    out: dict[str, list[int]] = {}
    for row in (db.query(TaskFocus).filter(TaskFocus.task_key.isnot(None))
                .order_by(TaskFocus.since, TaskFocus.person_object_id)):
        task, person = by_key.get(row.task_key), people.get(row.person_object_id)
        if task is None or person is None or not (may(person, task) or (task.shared and policy.may(person, task.rule))):
            continue
        out.setdefault(row.task_key, []).append(row.person_object_id)
    return out


def in_charge(db: Session, task: Task, holders: Iterable[int], people: dict[int, UserProfile]) -> list[int]:
    """►► **Wer die Aufgabe trägt** – wer sie hat und kann. ◄◄ An einem Schritt nicht, wer heute abwesend ist (Ferien,
    krank): sonst sähe die Aufgabe niemand mehr. Trägt sie niemand, ist sie frei; wer nur hilft, trägt nicht."""
    able = [h for h in holders if h in people and may(people[h], task)]
    return [h for h in able if not _away(db, people[h])] if task.shared else able


def _away(db: Session, person: UserProfile) -> bool:
    """Heute den ganzen Tag abwesend – aus der Zeiterfassung (``time_book.absence_on``)."""
    from . import time_book
    found = time_book.absence_on(time_book.load(db, person), clock.today())
    return found is not None and found.minutes is None


def stand(db: Session, actor: UserProfile, task: Task, holders: list[int],
          people: dict[int, UserProfile]) -> tuple[bool, bool]:
    """►► **«Nehmen» oder «Mitmachen»** – (frei und ich kann sie, jemand trägt sie und ich darf dazu). ◄◄ Mitmachen darf
    jedes Personal, auch ohne die Fähigkeit (der Lehrling) – allein nehmen nicht."""
    if actor.object_id in holders:
        return False, False
    if not holders:
        return may(actor, task), False
    carried = bool(in_charge(db, task, holders, people))
    return (not carried and may(actor, task),
            carried and task.shared and policy.may(actor, task.rule))


def take(db: Session, actor: UserProfile, key: str) -> None:
    """►►► **Nehmen** – wer eine Aufgabe nimmt, hat sie. ◄◄◄ Eine Person hat höchstens eine: eine neue ersetzt die
    bisherige. Eine Aufgabe hat höchstens eine Person – wer sie schon hat, behält sie (409); nur am Schritt eines
    Auftrags macht man mit (``stand``). Unter ``locks.TASKS``; der eindeutige Schlüssel an ``task_focus.task_key``
    macht eine Doppelvergabe auch ohne die Sperre unmöglich."""
    locks.xact(db, locks.TASKS)
    settle(db)
    staff = staff_of(db)
    by_key = {t.key: t for t in collect(db, staff)}
    task = by_key.get(key)
    if task is None or any(who is not None and actor.object_id not in who for who in (task.viewers, task.personal)):
        raise NotFound("Diese Aufgabe gibt es nicht mehr – sie ist erledigt.")
    _give(db, actor, task, _holders(db, by_key, staff).get(key, []), {p.object_id: p for p in staff})


def along(db: Session, actor: UserProfile, task: Task) -> None:
    """►► **Mitnehmen** – wer «erledigt» tippt und an keiner Aufgabe ist, ist ab jetzt an dieser (Inhaber 22.12.2026). ◄◄
    Nur eingestempelt (sonst gibt es keine Zeit) und nur, wenn die Person sie nehmen oder mitmachen dürfte; sonst
    geschieht nichts – nie eine Abweisung, «erledigt» gilt in jedem Fall."""
    from . import task_time
    row = db.get(TaskFocus, actor.object_id)
    if (row is not None and row.task_key) or not task_time.running(db, actor):
        return
    locks.xact(db, locks.TASKS)
    people = {p.object_id: p for p in staff_of(db)}
    holders = _holders(db, {task.key: task}, list(people.values())).get(task.key, [])
    if any(stand(db, actor, task, holders, people)):
        _give(db, actor, task, holders, people)


def _give(db: Session, actor: UserProfile, task: Task, holders: list[int], people: dict[int, UserProfile]) -> None:
    """Die Zeile schreiben – oder mit einem Satz abweisen."""
    if actor.object_id in holders:
        return
    free, join = stand(db, actor, task, holders, people)
    taken = Conflict("Diese Aufgabe hat schon jemand anderes genommen.", code="task_taken")
    if not (free or join):
        if holders and not task.shared and may(actor, task):
            raise taken
        raise Forbidden("Diesen Schritt können Sie nicht allein nehmen – mitmachen geht, sobald ihn jemand mit der "
                        "Fähigkeit hat." if task.shared and policy.may(actor, task.rule) else
                        "Diese Aufgabe können Sie nicht nehmen – es fehlt das Recht oder die Fähigkeit.")
    point = db.begin_nested()
    try:
        row = db.get(TaskFocus, actor.object_id)
        if row is None:
            row = TaskFocus(person_object_id=actor.object_id)
            db.add(row)
        row.task_key, row.since = task.key, clock.utcnow()
        db.flush()
    except IntegrityError:          # der eindeutige Schlüssel: jemand war schneller
        point.rollback()
        raise taken from None
    point.commit()
    _took(db, actor, task.key, task.object_id)


def _took(db: Session, actor: UserProfile, key: Optional[str], object_id: Optional[int]) -> None:
    """►► **Jedes «Nehmen» und «Loslassen» mit Zeitpunkt** (``task_takes``, R50) – daraus sind die Stunden je
    Aufgabe abgeleitet (``task_time``); die Stempel bleiben unberührt. ◄◄"""
    from ..models import TaskTake
    db.add(TaskTake(person_object_id=actor.object_id, task_key=key, object_id=object_id, at=clock.utcnow()))
    db.flush()


def settle(db: Session) -> None:
    """►►► **Mit der Aufgabe endet ihre Zeit** (E14, Runde A) – wer eine Aufgabe hat, die es nicht mehr gibt, ist an
    keiner mehr. ◄◄◄ Ohne das liefe die gestempelte Zeit auf einem fertigen Auftrag weiter, bis jemand die nächste
    nimmt. Gerufen an EINER Stelle: vor jedem Speichern, das etwas schrieb (``_before_save``) – so zählt es für jede
    Aufgabe (auch die beantwortete Nachricht, die Zahlung aus der Bankdatei), und das Ende ist der Augenblick, in dem
    sie erledigt wurde. Zuerst nur die Quellen der genommenen Aufgaben; alle erst, wenn eine wirklich fehlt."""
    from ..core import reading
    held = db.query(TaskFocus).filter(TaskFocus.task_key.isnot(None)).all()
    if not held:
        return
    staff, now = staff_of(db), clock.utcnow()
    known = [fn for fn in SOURCES if any(kind_of(r.task_key) in KINDS.get(fn, ()) for r in held)]
    with reading.once():
        near = {t.key: t for fn in known for t in fn(db, staff, now)}
    if sum(map(len, _holders(db, near, staff).values())) == len(held):
        return
    locks.xact(db, locks.TASKS)
    live = _holders(db, {t.key: t for t in collect(db, staff)}, staff)
    for row in db.query(TaskFocus).filter(TaskFocus.task_key.isnot(None)).populate_existing().all():
        if row.person_object_id not in live.get(row.task_key, ()):
            _end(db, row)
    db.flush()


def _end(db: Session, row: TaskFocus) -> None:
    """Die genommene Aufgabe ist weg – die Zeit läuft ab jetzt auf keine (eine Zeile in ``task_takes``)."""
    from ..models import TaskTake
    row.task_key, row.since = None, clock.utcnow()
    db.add(TaskTake(person_object_id=row.person_object_id, at=clock.utcnow()))


_WROTE = "tasks_wrote"


@event.listens_for(SessionLocal, "after_flush")
def _note_write(session: Session, _ctx: object) -> None:
    session.info[_WROTE] = True


@event.listens_for(SessionLocal, "before_commit")
def _before_save(session: Session) -> None:
    """Vor dem Speichern einer Transaktion, die etwas schrieb (nie am Sicherungspunkt). Scheitert das Aufräumen, gilt
    die Handlung trotzdem – gemeldet, der nächste Schreibvorgang holt es nach. Zuerst schreibt die Handlung selbst:
    ihr eigener Fehler (eine Nummer doppelt) kommt so unverändert an, nie als «nicht aufgeräumt»."""
    if session.in_nested_transaction() or not (session.info.get(_WROTE) or session.new or session.dirty):
        return
    session.flush()
    try:
        with session.begin_nested():
            settle(session)
    except Exception as exc:        # noqa: BLE001 – Aufräumen hält nie eine Handlung auf
        report.error("Genommene Aufgabe nicht aufgeräumt", error=repr(exc))
    session.info.pop(_WROTE, None)


def let_go(db: Session, actor: UserProfile) -> None:
    """►► **Loslassen** – ich bin an keiner Aufgabe mehr; die Zeit läuft auf nichts. ◄◄ Ohne genommene Aufgabe
    geschieht nichts."""
    locks.xact(db, locks.TASKS)
    row = db.get(TaskFocus, actor.object_id)
    if row is None or row.task_key is None:
        return
    row.task_key, row.since = None, clock.utcnow()
    db.flush()
    _took(db, actor, None, None)


def release(db: Session, key: str) -> None:
    """►► **Diese Aufgabe loslassen, wer sie auch hat** ◄◄ – sie wartet: niemandes Zeit läuft mehr darauf."""
    locks.xact(db, locks.TASKS)
    for row in db.query(TaskFocus).filter(TaskFocus.task_key == key).populate_existing():
        _end(db, row)
    db.flush()


# ─── Was man sieht ─────────────────────────────────────────────────────────────────────

def view(db: Session, actor: UserProfile) -> TasksOut:
    """►►► **Was diese Person sieht** ◄◄◄ – ihre Aufgabe, dazu jede, die sie nehmen kann (frei,
    sie darf und kann), was heute nötig ist zuerst (``_order``); beim Admin jede, mit wem sie hat; bei allen das
    «!» an einer Aufgabe, die niemand im Personal kann. **Liest nur** – keine Sperre, kein
    Schreiben; eine erledigte Zuordnung ist hier nur ausgeblendet (frei gibt sie ``settle``)."""
    from . import record_labels
    staff = staff_of(db)
    tasks = collect(db, staff)
    holders = _holders(db, {t.key: t for t in tasks}, staff)
    people = {p.object_id: p for p in staff}
    admin = policy.may(actor, "overview")
    shown: list[tuple[Task, str, bool, bool, bool, list[int]]] = []
    for t, at in _order(tasks, actor.object_id):
        if t.personal is not None and actor.object_id not in t.personal:
            continue            # eine persönliche Mail steht nirgends sonst – auch nicht in der Übersicht
        has = holders.get(t.key, [])
        mine = actor.object_id in has
        offered, _ = stand(db, actor, t, has, people)
        orphan = (not has and t.only is None and t.viewers is None and t.personal is None
                  and not any(may(p, t) for p in staff))
        if mine or offered or orphan or admin:
            shown.append((t, at.why, mine, offered, orphan, has if admin else []))
    names = record_labels.labels(db, {t.object_id for t, *_ in shown} | {h for *_, has in shown for h in has})
    from . import viewers
    sign = viewers.signs(db, [t for t, *_ in shown])
    out: list[TaskMark] = []
    for t, why, mine, offered, orphan, has in shown:
        record = names.get(t.object_id)
        out.append(TaskMark(key=t.key, object_id=t.object_id, part=t.part, since=t.since, why=why,
                            what=task_words.word(t.key, t.part, t.name), what_many=task_words.many(t.key, t.part),
                            type=record.type if record else None,
                            name=record.name if record else None,
                            mine=mine, offered=offered, orphan=orphan, holders=has, **sign(t),
                            holder_names=[names[h].name or "" for h in has if h in names]))
    return TasksOut(mine=next((m for m in out if m.mine), None), visible=out)


# ─── Kompetenzen setzen ────────────────────────────────────────────────────────────────

def set_competences(db: Session, person: UserProfile, raw: Optional[list[str]]) -> None:
    """►► **Was eine Person kann – die eine Schreibstelle.** ◄◄ Nur Personal hat Kompetenzen;
    die letzte Person einer Kompetenz kann sie nicht verlieren (``competences.assert_drop``)."""
    wanted = comp.clean_list(raw)
    if wanted and not policy.is_staff(person):
        raise Invalid("Fähigkeiten hat nur, wer im ERP arbeitet.", field="competences")
    db.flush()
    for lost in set(person.competences or []) - set(wanted):
        others = (db.query(func.count(UserProfile.id))
                  .filter(UserProfile.id != person.id,
                          UserProfile.role.in_(policy.STAFF_ROLES),
                          any_(UserProfile.competences) == lost).scalar())
        comp.assert_drop(lost, int(others or 0))
    person.competences = wanted
    db.flush()
