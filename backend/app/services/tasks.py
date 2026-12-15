"""►►► **Aufgaben – wer macht was** (Projektakte `docs/konzept/aufgaben.md`). ◄◄◄

Eine **Aufgabe** ist eine Stelle im ERP, an der jemand etwas tun muss – abgeleitet, nie
angelegt, nie abgehakt (``collect``). Sie hat einen festen Schlüssel, einen Ort (Datensatz und
Stelle darin), die Kompetenz, die sie braucht, und ein Datum. **Die Kompetenz folgt dem Ort**
(§3.1): am Prozessschritt die des Schritts, an einer fremden Person «Kommunizieren», an mir nur
ich, an der eigenen Gesellschaft der Admin.

**Eine Liste, kein Zuteilen** (Inhaber 06.12.2026, ``view``): jede Person sieht jede Aufgabe, die
sie darf und kann, das früheste Datum zuerst (das Arztpraxis-Modell, §5). **Wer eine nimmt, hat
sie** (``take``): eine Person hat höchstens eine, eine Aufgabe höchstens eine Person
(``task_focus``, zwei eindeutige Schlüssel); eine erledigte zählt nicht mehr (``_holders``: beim Lesen
ausgeblendet, freigegeben beim nächsten Nehmen).

Gespeichert wird nur ``task_focus`` (wer woran ist) und ``user_profiles.competences`` (wer was
kann); das Log schreibt die Datenbank selbst.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Iterable, Optional

from sqlalchemy import any_, func, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import competences as comp
from ..domain import modules, order_date, policy
from ..domain import voucher as vo
from ..domain.errors import Conflict, Forbidden, Invalid, NotFound
from ..models import (CompanySettings, ObjectRef, Order, OrderUnit, ProcessStep, TaskFocus,
                      TimeContract, UserProfile, Voucher)
from ..schemas.tasks import TaskMark, TasksOut

#: Seit wann eine Zahlung im Blick bleibt, deren Geld ausgeglichen scheint (Papiere,
#: Ausfuhrnachweis, Erstattung nach einer späten Zahlung) – ein Vorfilter, die Regel ist
#: ``voucher_view.lage``.
_RECENT = timedelta(days=120)


@dataclass(frozen=True)
class Task:
    """Eine Aufgabe – mehr gibt es nicht über sie zu wissen (kein Satz: was zu tun ist, sieht
    man an der Stelle)."""
    key: str
    object_id: int
    #: Die Stelle im Datensatz (``data-todo``): ein Abschnitt oder ``step:<id>``.
    part: str
    #: Die nötige Kompetenz – ``None``: keine.
    competence: Optional[str]
    #: Das Datum (§5): seit wann es zu tun ist.
    since: datetime
    #: Nur diese Person (Objektnummer) – die eigene Zeiterfassung, die eigenen Angaben.
    only: Optional[int] = None
    #: Das nötige Recht (``domain/policy``).
    rule: str = "erp"
    #: Hinter einem Schloss (``services/viewers``): nur diese Personen – ``None``: offen.
    viewers: Optional[tuple[int, ...]] = None


def _at(d: date) -> datetime:
    """Ein Tag als Zeitpunkt (Beginn, Europe/Zurich) – für das Datum einer Aufgabe."""
    from . import timekeeping
    return timekeeping.instant(d, 0)


def _dated(order: Order, since: datetime) -> Optional[datetime]:
    """►► **Das Datum einer Aufgabe am Auftrag** (§5, Arztpraxis-Modell): ohne Datum seit wann
    es zu tun ist; «bis» X → X; «ab» X → X, und vorher gibt es sie nicht (``None``). ◄◄"""
    if order.date_on is None:
        return since
    if order.date_kind == order_date.FROM and order.date_on > clock.today():
        return None
    return _at(order.date_on)


def _hash(value: str) -> str:
    return hashlib.sha1(value.encode()).hexdigest()[:12]


# ─── Die Quellen ──────────────────────────────────────────────────────────────────────

def _messages(db: Session) -> list[Task]:
    """Offene Nachrichten (``communication.open_threads``): von aussen → an der fremden Person,
    «Kommunizieren»; intern an eine Mitarbeiterin → nur sie."""
    from . import communication
    out: list[Task] = []
    for t in communication.open_threads(db):
        locked = "" if t.viewers is None else ":" + _hash(",".join(map(str, t.viewers)))
        out.append(Task(key=f"msg:{t.place}:{_hash(t.topic)}{locked}", object_id=t.place,
                        part="kommunikation", since=t.at,
                        competence=None if t.only else comp.KOMMUNIZIEREN, only=t.only,
                        viewers=t.viewers))
    return out


def _held(db: Session) -> list[Task]:
    """Aussortierte Anfragen der Website (``services/spam``), über die noch niemand entschied –
    an der Gesellschaft, die sie bekommen hätte, «Kommunizieren», **je Absender eine**: nichts gerät
    in Vergessenheit, und ein Bot füllt «zu tun» nicht."""
    from . import spam
    # Je Absender EINE Aufgabe (ein Bot schickt hunderte); das Datum ist seine älteste offene.
    return [Task(key=f"held:{g[-1].id}", object_id=g[0].company, part="aussortiert",
                 since=g[-1].at, competence=comp.KOMMUNIZIEREN)
            for g in spam.by_sender(spam.open_held(db))]


def _steps(db: Session) -> list[Task]:
    """**Stücke warten an einem Schritt**, den ein Mensch ausführt – einer je (Auftrag, Schritt).

    Nicht, wenn das Modul von selbst durchlässt (die Zahlung kommt aus ``_payments``), wenn es
    auf eine Rückführung wartet, oder wenn am Verbrauch das Material nicht am Ort liegt
    (Nichtverfügbarkeit ist kein Zustand – es gibt dann keine Aufgabe)."""
    from . import consumption, order_state
    rows = (db.query(OrderUnit.order_id, OrderUnit.current_step_id,
                     func.min(OrderUnit.updated_at))
            .filter(OrderUnit.released_at.is_(None), OrderUnit.current_step_id.isnot(None))
            .group_by(OrderUnit.order_id, OrderUnit.current_step_id).all())
    if not rows:
        return []
    steps = {s.id: s for s in db.query(ProcessStep).filter(
        ProcessStep.id.in_({sid for _, sid, _ in rows})).all()}
    orders = {o.id: o for o in db.query(Order).filter(
        Order.id.in_({oid for oid, _, _ in rows})).all()}
    out: list[Task] = []
    for order_id, step_id, since in rows:
        step, order = steps.get(step_id), orders.get(order_id)
        if step is None or order is None:
            continue
        module = modules.get(step.module_type)
        if module.passes_itself:
            continue
        when = _dated(order, since)
        if when is None or order_state.pending_returns(db, order).get(step.id):
            continue
        if modules.lines_of(step.config):
            products = order_state.units_before(db, order, step)
            if any(n.here < n.required for n in consumption.needs(db, step, products=products)):
                continue
        out.append(Task(key=f"step:{order.object_id}:{step.id}", object_id=order.object_id,
                        part=f"step:{step.id}", since=when,
                        competence=module.competence_of(step.config)))
    return out


_PAYMENT_CANDIDATES = text("""
SELECT v.id FROM vouchers v
  LEFT JOIN (SELECT voucher_id,
                    sum(CASE WHEN kind = 'tip' THEN -amount ELSE amount END) AS paid,
                    max(created_at) AS last
               FROM voucher_entries GROUP BY voucher_id) e ON e.voucher_id = v.id
 WHERE (v.cancelled_on IS NULL AND v.billed_on IS NULL)
    OR (v.cancelled_on IS NULL AND (abs(coalesce(v.amount, 0) - coalesce(e.paid, 0)) > :tol
                                    OR v.updated_at > :recent OR e.last > :recent))
    OR (v.cancelled_on IS NOT NULL AND e.voucher_id IS NOT NULL)""")


def _payments(db: Session) -> list[Task]:
    """**Die Zahlung sagt «wir sind dran»** (``voucher_view.lage`` → ``ours``) – Offerte,
    Rechnung, Papier, Ausfuhrnachweis, Mahnen, Bezahlen, Erstatten: eine Quelle. In SQL
    vorgefiltert auf, was offen sein kann; entschieden hat ``lage``."""
    from . import voucher as vs
    from .voucher_view import lage
    ids = [r for (r,) in db.execute(_PAYMENT_CANDIDATES,
                                    {"recent": clock.utcnow() - _RECENT,
                                     "tol": vo.SETTLED_TOLERANCE}).all()]
    if not ids:
        return []
    rows = db.query(Voucher).filter(Voucher.id.in_(ids)).all()
    orders = {o.id: o for o in db.query(Order).filter(
        Order.id.in_({r.order_id for r in rows})).all()}
    steps = {s.id: s for s in db.query(ProcessStep).filter(
        ProcessStep.id.in_({r.step_id for r in rows})).all()}
    out: list[Task] = []
    with vs.reading(db):
        for row in rows:
            order, step = orders.get(row.order_id), steps.get(row.step_id)
            if order is None or step is None:
                continue
            if not lage(db, row, order=order, step=step).get("ours"):
                continue
            since = _dated(order, _at(row.due_on) if row.stage == "billed" and row.due_on
                           else row.updated_at)
            if since is None:
                continue
            out.append(Task(key=f"pay:{row.id}", object_id=order.object_id,
                            part=f"step:{step.id}", since=since,
                            competence=modules.get(step.module_type).competence_of(step.config)))
    return out


def _loops(db: Session) -> list[Task]:
    """Eine Wiederholung wartet oder geht nicht mehr – am neuesten Auftrag, mit der Kompetenz
    seines ersten Schritts (dort würde der Nachfolger beginnen)."""
    from . import loop, order_state
    out: list[Task] = []
    found = loop.todo_items(db)
    if not found:
        return out
    orders = {o.object_id: o for o in db.query(Order).filter(
        Order.object_id.in_({oid for oid, _, _ in found})).all()}
    for oid, _label, _final in found:
        order = orders.get(oid)
        if order is None:
            continue
        first = next(iter(order_state.steps_of(db, order)), None)
        need = modules.get(first.module_type).competence_of(first.config) if first else None
        out.append(Task(key=f"loop:{oid}", object_id=oid, part="wiederholung",
                        since=order.created_at, competence=need))
    return out


def _proposals(db: Session) -> list[Task]:
    """Offene Vorschläge am Datensatz: aus Mails für jedes Personal («Kommunizieren»), aus dem «+»
    oder aus Claude nur für die Person, die sie vorbereiten liess (privat, ``only``). Datum = der
    älteste offene Vorschlag dort."""
    from . import handgriff
    return [Task(key=f"proposal:{r.object_id}" + (f":{r.only}" if r.only else ""),
                 object_id=r.object_id, part="handgriffe", since=r.since,
                 competence=None if r.only else comp.KOMMUNIZIEREN, only=r.only)
            for r in handgriff.open_where(db)]


def _unfiled(db: Session) -> list[Task]:
    """Ein Dokument ohne Zuordnung (hängt an keinem Datensatz, nicht gelöscht) – Aufgabe nur für
    die Person, die es freigab, an der Referenz des Dokuments. Freigeben ohne Referenz bleibt
    möglich (ein 3D-Modell muss da sein, bevor der Artikel-Entwurf es als Unterlage nimmt), aber
    nichts geht still verloren. Vom System Abgelegtes (ohne ``created_by``) zählt nicht.

    Eine abgelöste Fassung (die alte AGB) hängt am neuen Dokument – eine Referenz wie jede
    andere, dann ist sie keine Aufgabe (T3 Nr. 37)."""
    from ..models import Document, DocumentRef
    hanging = (db.query(DocumentRef.id).filter(DocumentRef.document_id == Document.id,
                                               DocumentRef.is_active.is_(True)).exists())
    rows = (db.query(Document.object_id, UserProfile.object_id, Document.created_at, Document.viewers)
            .join(UserProfile, UserProfile.id == Document.created_by)
            .filter(Document.deleted_at.is_(None), UserProfile.object_id.isnot(None), ~hanging).all())
    return [Task(key=f"unfiled:{oid}", object_id=oid, part="referenz", since=at, competence=None,
                 only=by, viewers=tuple(v) if v is not None else None)
            for oid, by, at, v in rows]


def _onshape(db: Session) -> list[Task]:
    """Die Artikelnummer steht noch nicht am Teil in Onshape (Onshape nahm sie nicht) – Aufgabe
    nur für die Person, die das Teil übernahm, am Artikel («Nochmal»)."""
    from . import onshape
    return [Task(key=f"onshape:{oid}", object_id=oid, part="onshape", since=at, competence=None,
                 only=by) for oid, by, at in onshape.pending(db)]


def _own_people(db: Session, staff: list[UserProfile], now: datetime) -> list[Task]:
    """Was nur die Person selbst kann: ihre Zeiterfassung («Gehen» fehlt, Nachweis) und ihre
    Pflichtangaben. Angaben eines Kunden sind keine Aufgabe – sie fehlen erst dort, wo etwas sie
    braucht (die Zahlung sagt es)."""
    from . import people, timekeeping
    from ..domain import timekeeping as tk
    out: list[Task] = []
    today = clock.local_day(now)
    with_contract = {o for (o,) in db.query(TimeContract.person_object_id).distinct().all()}
    for person in staff:
        oid = person.object_id
        if oid in with_contract:
            for kind, day, _label in timekeeping.tasks(timekeeping.load(db, person), now):
                out.append(Task(key=f"time:{oid}:{kind}:{day.isoformat()}", object_id=oid,
                                part="zeiterfassung", since=_at(day), competence=None, only=oid))
                # Kurz bevor der Tag abschliesst, sieht ihn auch der Admin – er kann ihn bis
                # dahin noch selbst richtigstellen; danach ginge er still verloren.
                if (kind != "proof" and (today - day).days >= tk.ESCALATE_DAYS
                        and not policy.is_admin(person)):
                    out.append(Task(key=f"time-admin:{oid}:{kind}:{day.isoformat()}",
                                    object_id=oid, part="zeiterfassung", since=_at(day),
                                    competence=None, rule="admin"))
        for m in people.missing_fields(person):
            out.append(Task(key=f"field:{oid}:{m['key']}", object_id=oid, part=m["section"],
                            since=person.created_at, competence=None, only=oid))
    return out


def _pay(db: Session, staff: list[UserProfile], now: datetime) -> list[Task]:
    """►► **Lohn (D1)** – an der Person, Abschnitt «lohn». ◄◄ Fehlende Pflichtangaben einer
    Anstellung mit Lohn (die der Person nur sie, ab dem 5. Tag auch der Admin; die des Admins nur
    er), gemeldete Angaben bestätigen (Admin) und der Arbeitsvertrag: erledigt erst, wenn der
    unterschriebene Scan das Papier im Feld ``staff.contract`` abgelöst hat (``documents.replace``)
    – die Unterschrift im ERP allein genügt nicht."""
    from . import staff_facts, timekeeping
    from ..domain import staff_facts as sf
    from ..domain import timekeeping as tk
    out: list[Task] = []
    today = clock.local_day(now)
    for person in staff:
        oid = person.object_id
        book = timekeeping.load(db, person)
        contract = timekeeping.wage_contract(book, today)
        if contract is None:
            continue
        since = contract.created_at
        for m in staff_facts.missing(db, person, day=today):
            if m["key"] == "date_of_birth":
                continue                    # die Stammdaten fragen selbst danach
            if m["by"] == sf.ADMIN:
                out.append(Task(key=f"pay-admin:{oid}:{m['key']}", object_id=oid,
                                part=staff_facts.SECTION, since=since, competence=None,
                                rule="admin"))
                continue
            out.append(Task(key=f"field:{oid}:{m['key']}", object_id=oid,
                            part=staff_facts.SECTION, since=since, competence=None, only=oid))
            if (today - clock.local_day(since)).days >= tk.ESCALATE_DAYS \
                    and not policy.is_admin(person):
                out.append(Task(key=f"pay-admin:{oid}:{m['key']}", object_id=oid,
                                part=staff_facts.SECTION, since=since, competence=None,
                                rule="admin"))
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
    from . import staff_facts, timekeeping
    now = timekeeping.contract_on(book, today)
    wanted = [c for c in book.contracts if timekeeping.has_wage(c)
              and (c is now or c.valid_from > today)]
    papers = staff_facts.contract_papers(db, book.person.object_id, [c.id for c in wanted])
    return [c for c in wanted if c.id not in papers or papers[c.id].signed is None]


def _companies(db: Session) -> list[Task]:
    """An einer eigenen Gesellschaft: fehlende Feiertage und Rechtstexte – nur der Admin."""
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
        for found in holidays.holiday_tasks(db, c, today):
            out.append(Task(key=f"holidays:{c.object_id}:{_hash(found.label)}",
                            object_id=c.object_id, part="feiertage",
                            since=_at(found.day), competence=None,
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
                 since=_at(clock.today()), competence=None, rule="admin")]


def _payroll(db: Session) -> list[Task]:
    """Der Lohnlauf an der Gesellschaft (Plan §10): Lauf, Datei, bezahlt, Quellensteuer,
    AHV-Akonto, QST-Anmeldung – nur der Admin, **ohne Beträge** (``payroll_qst.due``); die
    Anmeldung zeigt auf ihre Zeile im Abschnitt (``payroll_qst.register_part``)."""
    from . import payroll_qst
    return [Task(key=d.key, object_id=d.company, part=d.part, since=_at(d.day),
                 competence=None, rule="pay.admin") for d in payroll_qst.due(db)]


def _pay_time(db: Session, staff: list[UserProfile]) -> list[Task]:
    """Die Zeit im Lohn (2b) an der Person, Abschnitt «lohn» – nur der Admin, ohne Beträge: EO
    anmelden, Unfall der Suva melden, Spesen bestätigen (``payroll_time.due``)."""
    from . import payroll_time, staff_facts
    return [Task(key=d.key, object_id=d.person, part=staff_facts.SECTION, since=d.since,
                 competence=None, rule="pay.admin") for d in payroll_time.due(db, staff)]


def _leaving(db: Session, staff: list[UserProfile]) -> list[Task]:
    """Der Austritt (Lohn 3) an der Person, Abschnitt «lohn» – nur der Admin, ohne Beträge:
    Schlussabrechnung, Abmeldungen, Abredeversicherung, Rückgabe, Zugang, Zeugnis, Lohnnachgenuss,
    Ferienkürzung (``payroll_final.due``)."""
    from . import payroll_final, staff_facts
    return [Task(key=d.key, object_id=d.person, part=staff_facts.SECTION, since=_at(d.day),
                 competence=None, rule="pay.admin") for d in payroll_final.due(db, staff)]


def _staff(db: Session) -> list[UserProfile]:
    return (db.query(UserProfile).filter(UserProfile.role.in_(policy.STAFF_ROLES),
                                         UserProfile.object_id.isnot(None))
            .order_by(UserProfile.object_id).all())


def collect(db: Session, staff: Optional[list[UserProfile]] = None) -> list[Task]:
    """►► **Alles, was zu tun ist** – jede Quelle einmal gefragt, nichts gespeichert; als EIN
    Lesedurchgang (``core/reading``: Zeiterfassung, Personalangaben, Abrechnungen je Person einmal).
    ◄◄"""
    from ..core import reading
    staff = _staff(db) if staff is None else staff
    now = clock.utcnow()
    with reading.once():
        found = (_messages(db) + _held(db) + _steps(db) + _payments(db) + _loops(db)
                 + _proposals(db) + _unfiled(db) + _onshape(db)
                 + _own_people(db, staff, now) + _pay(db, staff, now) + _companies(db)
                 + _ai_cap(db) + _payroll(db) + _pay_time(db, staff) + _leaving(db, staff))
    unique: dict[str, Task] = {}
    for t in found:
        unique.setdefault(t.key, t)
    return list(unique.values())


# ─── Wer darf und kann ─────────────────────────────────────────────────────────────────

def may(person: UserProfile, task: Task) -> bool:
    """►► **Darf und kann diese Person die Aufgabe?** – Recht (Tor) und Kompetenz. ◄◄"""
    if task.viewers is not None and person.object_id not in task.viewers:
        return False
    if task.only is not None:
        return person.object_id == task.only
    if not policy.may(person, task.rule):
        return False
    return task.competence is None or task.competence in (person.competences or [])


def _order(tasks: Iterable[Task]) -> list[Task]:
    """Das Arztpraxis-Modell: das früheste Datum zuerst (gleich alt: nach Schlüssel)."""
    return sorted(tasks, key=lambda t: (t.since, t.key))


# ─── Wer woran ist ─────────────────────────────────────────────────────────────────────

def _holders(db: Session, by_key: dict[str, Task], staff: list[UserProfile], *,
             free: bool = False) -> dict[str, int]:
    """►► **Wer welche Aufgabe hat** – was sich selbst erledigt hat, zählt nicht: die Aufgabe
    gibt es nicht mehr (erledigt), oder die Person darf oder kann sie nicht mehr. Beim Lesen
    (``view``) wird das nur ausgeblendet; freigegeben (geschrieben) wird es nur mit ``free``, in
    ``take`` unter ``locks.TASKS`` (der Aufrufer hält sie). ◄◄"""
    people = {p.object_id: p for p in staff}
    out: dict[str, int] = {}
    for row in db.query(TaskFocus).filter(TaskFocus.task_key.isnot(None)).all():
        task, person = by_key.get(row.task_key), people.get(row.person_object_id)
        if task is None or person is None or not may(person, task):
            if free:
                row.task_key, row.since = None, clock.utcnow()
            continue
        out[row.task_key] = row.person_object_id
    if free:
        db.flush()
    return out


def take(db: Session, actor: UserProfile, key: str) -> None:
    """►►► **Nehmen** – wer eine Aufgabe nimmt, hat sie. ◄◄◄ Eine Person hat höchstens eine:
    eine neue ersetzt die bisherige. Eine Aufgabe hat höchstens eine Person – wer sie schon hat,
    behält sie (409). Unter ``locks.TASKS``; der eindeutige Schlüssel an ``task_focus.task_key``
    macht eine Doppelvergabe auch ohne die Sperre unmöglich."""
    locks.xact(db, locks.TASKS)
    staff = _staff(db)
    by_key = {t.key: t for t in collect(db, staff)}
    holders = _holders(db, by_key, staff, free=True)
    task = by_key.get(key)
    if task is None or (task.viewers is not None and actor.object_id not in task.viewers):
        raise NotFound("Diese Aufgabe gibt es nicht mehr – sie ist erledigt.")
    if not may(actor, task):
        raise Forbidden("Diese Aufgabe können Sie nicht nehmen – es fehlt das Recht oder die "
                        "Kompetenz.")
    holder = holders.get(key)
    taken = Conflict("Diese Aufgabe hat schon jemand anderes genommen.", code="task_taken")
    if holder is not None and holder != actor.object_id:
        raise taken
    point = db.begin_nested()
    try:
        row = db.get(TaskFocus, actor.object_id)
        if row is None:
            row = TaskFocus(person_object_id=actor.object_id)
            db.add(row)
        row.task_key, row.since = key, clock.utcnow()
        db.flush()
    except IntegrityError:          # der eindeutige Schlüssel: jemand war schneller
        point.rollback()
        raise taken from None
    point.commit()


# ─── Was man sieht ─────────────────────────────────────────────────────────────────────

def view(db: Session, actor: UserProfile) -> TasksOut:
    """►►► **Was diese Person sieht** ◄◄◄ – ihre Aufgabe, dazu jede, die sie nehmen kann (frei,
    sie darf und kann), das früheste Datum zuerst; beim Admin jede, mit wem sie hat; bei allen das
    «!» an einer Aufgabe, die niemand im Personal kann. **Liest nur** – keine Sperre, kein
    Schreiben; eine erledigte Zuordnung ist hier nur ausgeblendet (frei gibt sie ``take``)."""
    from . import record_labels
    staff = _staff(db)
    tasks = collect(db, staff)
    holders = _holders(db, {t.key: t for t in tasks}, staff)
    admin = policy.may(actor, "overview")
    shown: list[tuple[Task, bool, bool, bool, Optional[int]]] = []
    for t in _order(tasks):
        holder = holders.get(t.key)
        mine = holder == actor.object_id
        offered = holder is None and may(actor, t)
        orphan = (holder is None and t.only is None and t.viewers is None
                  and not any(may(p, t) for p in staff))
        if mine or offered or orphan or admin:
            shown.append((t, mine, offered, orphan, holder if admin else None))
    names = record_labels.labels(db, {t.object_id for t, *_ in shown}
                                 | {h for *_, h in shown if h is not None})
    out: list[TaskMark] = []
    for t, mine, offered, orphan, holder in shown:
        record = names.get(t.object_id)
        out.append(TaskMark(key=t.key, object_id=t.object_id, part=t.part, since=t.since,
                            type=record.type if record else None,
                            name=record.name if record else None,
                            mine=mine, offered=offered, orphan=orphan, holder=holder,
                            holder_name=names[holder].name if holder in names else None))
    return TasksOut(mine=next((m for m in out if m.mine), None), visible=out)


# ─── Kompetenzen setzen ────────────────────────────────────────────────────────────────

def set_competences(db: Session, person: UserProfile, raw: Optional[list[str]]) -> None:
    """►► **Was eine Person kann – die eine Schreibstelle.** ◄◄ Nur Personal hat Kompetenzen;
    die letzte Person einer Kompetenz kann sie nicht verlieren (``competences.assert_drop``)."""
    wanted = comp.clean_list(raw)
    if wanted and not policy.is_staff(person):
        raise Invalid("Kompetenzen hat nur, wer im ERP arbeitet.", field="competences")
    db.flush()
    for lost in set(person.competences or []) - set(wanted):
        others = (db.query(func.count(UserProfile.id))
                  .filter(UserProfile.id != person.id,
                          UserProfile.role.in_(policy.STAFF_ROLES),
                          any_(UserProfile.competences) == lost).scalar())
        comp.assert_drop(lost, int(others or 0))
    person.competences = wanted
    db.flush()
