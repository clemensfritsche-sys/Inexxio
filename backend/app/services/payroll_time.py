"""►►► **Lohn 2b – die Zeit für den Lohn zusammentragen** (Soll ``tests/payroll_cases/d2b_soll.md`` §1.8). ◄◄◄

EINE Stelle liest, was ``domain/payroll_time`` aus der Zeit braucht: die Absenz-Tage von M−1 (aus dem
``Book`` der Zeiterfassung – die jüngste Absenz je Kalendertag, freie Tage zwischen zwei Absenzen
derselben Art mit), die Auszahlungs-Buchungen mit Überzeit und Stundenkonto am Vortag (``ledger``),
was die gültigen Abrechnungen davor schon verbraucht haben (``sums.sick`` · ``flat`` · ``paid_until``) und ``sick_days_taken``. Keine zweite Erfassung: jede Zeit kommt aus der
Zeiterfassung, jeder Franken aus ``pay_lines``.

Dazu die zwei Handlungen, die 2b braucht: **Spesen bestätigen** (``confirm_expense`` – eine Zeile
``expenses`` mit dem Dokument, Ereignis ``pay.expense_ok`` ohne Betrag) und die **Aufgaben** des
Admins (``due``: EO anmelden, Unfall der Suva melden, Spesen bestätigen).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import payroll as pr
from ..domain import payroll_time as pt
from ..domain import policy
from ..domain import timekeeping as tk
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import TimeContract, TimeEntry, UserProfile
from . import timekeeping

ZERO = Decimal(0)
#: Wie weit eine Absenz-Kette oder eine Brücke über freie Tage zurück gesucht wird.
BRIDGE_DAYS, CHAIN_DAYS = 14, 3 * 366


def _wage(book: timekeeping.Book, company: int, d: date) -> Optional[TimeContract]:
    c = timekeeping.contract_on(book, d)
    return c if c is not None and timekeeping.has_wage(c) and c.company_object_id == company else None


def grade(c: TimeContract, a: TimeEntry) -> Decimal:
    """►► **Der Grad eines Tages** = Minuten ÷ Tagessoll des Vertrags (``daily_soll``), ganzer Tag
    = 1, höchstens 1 (Soll §1.0.4). ◄◄"""
    soll = timekeeping.daily_soll(c)
    if a.minutes is None or not soll:
        return Decimal(1)
    return min(Decimal(1), Decimal(a.minutes) / Decimal(str(soll)))


def _free(book: timekeeping.Book, d: date) -> bool:
    return not timekeeping.is_workday(book, d) and timekeeping.covering(book, d) is None


def _neighbour(book: timekeeping.Book, d: date, step: int) -> Optional[TimeEntry]:
    """Die Absenz am nächsten Tag in Richtung ``step``, der nicht frei und leer ist – ``None``,
    wenn dort gearbeitet wird."""
    x = d + timedelta(days=step)
    for _ in range(BRIDGE_DAYS):
        if not _free(book, x):
            return timekeeping.covering(book, x)
        x += timedelta(days=step)
    return None


def bridged(book: timekeeping.Book, d: date, arts: Optional[tuple[str, ...]] = None
            ) -> Optional[TimeEntry]:
    """►► **Ein freier Tag zwischen zwei Absenzen** (Soll §1.0.3) – die frühere, wenn beide
    derselben Art sind (``arts=None``) bzw. beide zu ``arts`` gehören (die Kette, §1.7). ◄◄"""
    if not _free(book, d):
        return None
    a, b = _neighbour(book, d, -1), _neighbour(book, d, 1)
    if a is None or b is None:
        return None
    if arts is None:
        return a if a.art == b.art else None
    return a if a.art in arts and b.art in arts else None


def absence_days(book: timekeeping.Book, company: int, prev: date) -> list[pt.AbsenceIn]:
    """►► **Die Absenzen von M−1 mit ihren Kalendertagen** – je Tag die jüngste, die ihn deckt,
    sonst die Brücke; nur Tage mit Lohnvertrag bei der Gesellschaft. ◄◄"""
    by: dict[int, list[pt.AbsenceDay]] = {}
    rows: dict[int, TimeEntry] = {}
    for d in [prev + timedelta(days=i) for i in range(pr.month_end(prev).day)]:
        c = _wage(book, company, d)
        if c is None:
            continue
        a = timekeeping.covering(book, d) or bridged(book, d)
        if a is None:
            continue
        rows[a.id] = a
        by.setdefault(a.id, []).append(pt.AbsenceDay(d, grade(c, a), Decimal(c.monthly_wage),
                                                     bool(c.thirteenth)))
    return [pt.AbsenceIn(id=book.root(rows[i]), art=rows[i].art or "", start=rows[i].day,
                         end=rows[i].until or rows[i].day, days=tuple(days))
            for i, days in by.items()]


def _event(book: timekeeping.Book, company: int, rows, rates: pr.Rates, a: pt.AbsenceIn
           ) -> pt.AbsenceIn:
    """Ein Unfall bekommt, was am Unfalltag galt: Wochenstunden, Lohn, 13., Familienzulagen."""
    entry = next(r for r in timekeeping.absences(book) if book.root(r) == a.id)
    ev = entry.event_day or entry.day
    c = _wage(book, company, ev) or _wage(book, company, a.days[0].day)
    return pt.AbsenceIn(a.id, a.art, a.start, a.end, a.days, ev, c.weekly_minutes,
                        Decimal(c.monthly_wage), bool(c.thirteenth), allowances_on(rows, rates, ev))


def allowances_on(rows, rates: pr.Rates, d: date) -> Decimal:
    """Die bestätigten Familienzulagen je Monat am Tag ``d`` (versicherter Verdienst, UVV 22) –
    derselbe Anspruch (``payroll.claim_on``) und derselbe Betrag (``pr.allowance_amount``) wie im
    Monat."""
    from .payroll import allowance_keys, claim_on
    total = ZERO
    for key in allowance_keys(rows):
        claim = claim_on(rows, key, d)
        if claim is not None:
            total += pr.allowance_amount(rates, *claim)
    return total


def _sick(book: timekeeping.Book, rows, before: list, prev: date) -> Optional[pt.SickIn]:
    from .payroll import _fact
    end = pr.month_end(prev)
    # Der Lohnvertrag am letzten Tag mit Lohn in M−1 – sonst (Eintritt in M) der nächste.
    c = next((x for x in (timekeeping.contract_on(book, end - timedelta(days=i))
                          for i in range(end.day)) if timekeeping.has_wage(x)), None) \
        or timekeeping.wage_contract(book, end)
    first = timekeeping.first_of(book, c) if c is not None else None
    if first is None:
        return None
    used: dict[date, Decimal] = {}
    for s in before:
        for k, v in (s.slip["sums"].get("sick") or {}).items():
            used[date.fromisoformat(k)] = used.get(date.fromisoformat(k), ZERO) + Decimal(v)
    taken = _fact(rows, "sick_days_taken", pr.TAKEOVER)
    return pt.SickIn(first.service_from or first.valid_from, used,
                     Decimal(taken["days"]) if taken else None)


def payouts(book: timekeeping.Book, company: int, prev: date) -> list[pt.PayoutIn]:
    """►► **Die Auszahlungen von Stunden in M−1** – mit dem Vertrag am Buchungstag (Soll §1.5). ◄◄"""
    out = []
    for r in sorted((r for r in book.live if r.kind == "booking" and r.art == tk.PAYOUT
                     and prev <= r.day <= pr.month_end(prev)), key=lambda r: (r.day, r.id)):
        c = _wage(book, company, r.day)
        if c is None:
            continue
        out.append(pt.PayoutIn(r.day, Decimal(-(r.minutes or 0)) / 60, Decimal(c.monthly_wage),
                               c.weekly_minutes, bool(c.thirteenth)))
    return out


def chain_start(book: timekeeping.Book, prev: date) -> Optional[date]:
    """►► **Der Beginn der Absenz-Kette, die den letzten Tag von M−1 deckt** (Soll §1.7, FamZV 10)
    – Krankheit, Unfall, unbezahlt, Militär, Vaterschaft, freie Tage dazwischen mit. ◄◄"""
    def inside(d: date) -> bool:
        a = timekeeping.covering(book, d)
        return (a is not None and a.art in pt.CHAIN_ARTS) or \
            (a is None and bridged(book, d, pt.CHAIN_ARTS) is not None)
    d = pr.month_end(prev)
    if not inside(d):
        return None
    for _ in range(CHAIN_DAYS):
        if not inside(d - timedelta(days=1)):
            break
        d -= timedelta(days=1)
    return d


def _no_work(book: timekeeping.Book, led: timekeeping.Ledger, company: int, prev: date) -> bool:
    """«Ganz ohne Arbeit» (Vertrag Ziffer 23): an keinem Tag von M−1 mit Lohnvertrag ein Block."""
    wage_days = [d for d in led.days if d.year == prev.year and d.month == prev.month
                 and _wage(book, company, d) is not None]
    return bool(wage_days) and not any(led.days[d].blocks for d in wage_days)


def _balance(book: timekeeping.Book, led: timekeeping.Ledger, prev: date) -> pt.Balance:
    end = pr.month_end(prev)
    account, vacation = timekeeping.balance_before(led, end + timedelta(days=1))
    c = timekeeping.contract_on(book, end)
    return pt.Balance(end, round(account), round(vacation),
                      round(timekeeping.daily_soll(c)) if c is not None else 0)


def time_in(db: Session, book: timekeeping.Book, rows, company: int, month: date,
            rates: pr.Rates) -> Optional[pt.TimeIn]:
    """►►► **Die Zeit aus M−1 für die Abrechnung von M** – ``None`` vor 2027 (Entscheid 11). ◄◄◄"""
    from .payroll import slips
    prev = pr.prev_month(month)
    if prev < pr.TAKEOVER:
        return None
    before = [s for s in slips(db, company=company, person=book.person.object_id) if s.month < month]
    led = timekeeping.ledger(book, pr.month_end(prev) + timedelta(days=1), clock.utcnow())
    absences = [(_event(book, company, rows, rates, a) if a.art == pt.ACCIDENT else a)
                for a in absence_days(book, company, prev)]
    last = next((s for s in reversed(before) if s.month == prev), None)
    paid = next((s.slip["sums"].get("paid_until") for s in reversed(before)
                 if s.slip["sums"].get("paid_until")), None)
    return pt.TimeIn(
        month=prev, absences=absences, sick=_sick(book, rows, before, prev),
        payouts=payouts(book, company, prev),
        prev_flat=Decimal(last.slip["sums"].get("flat") or 0) if last else ZERO,
        prev_no_work=_no_work(book, led, company, prev),
        paid_before=date.fromisoformat(paid) if paid else prev - timedelta(days=1),
        chain_start=chain_start(book, prev), balance=_balance(book, led, prev))


# ─── Spesen (Soll §1.6) ─────────────────────────────────────────────────────────────────────

EXPENSE_FIELD = "pay.expense"
#: Die Art einer Quittung → Unterziffer des Lohnausweises (Wegleitung Rz 52–54).
EXPENSE_KINDS: dict[str, tuple[str, str]] = {"travel": ("Reise", "13.1.1"),
                                             "other": ("Übrige", "13.1.2")}


def expense_documents(db: Session, person: int) -> list:
    """Die Quittungen einer Person im Feld ``pay.expense``."""
    from ..models import Document, DocumentRef
    return (db.query(Document).join(DocumentRef, DocumentRef.document_id == Document.id)
            .filter(DocumentRef.object_id == person, DocumentRef.field == EXPENSE_FIELD,
                    DocumentRef.is_active.is_(True), Document.deleted_at.is_(None))
            .order_by(Document.id).all())


def expense_read(facts: Optional[dict]) -> dict:
    """►► **Was von einer Quittung gelesen ist** – Betrag (Text, zwei Stellen) und Tag, aus den
    Angaben unter den Namen der Felder ``requirements.SENTENCES["pay.expense"]`` und durch denselben
    Leser (``reading.clean``); was fehlt oder sich nicht lesen lässt, ist ``None``. ◄◄"""
    from .reading import clean
    from .requirements import SENTENCES
    labels = SENTENCES["pay.expense"][2]
    got = clean({k: str(v) for k, v in (facts or {}).items() if k in labels})
    day = None
    if got.get("date"):
        try:
            day = datetime.strptime(got["date"], "%d.%m.%Y").date()
        except ValueError:
            day = None
    return {"amount": got.get("amount"), "day": day}


def confirmed(db: Session, person: int) -> dict[int, int]:
    """Bestätigte Quittungen: Dokument-Id → Zeile. Eine Quittung wird genau einmal bestätigt
    (Index ``uq_pay_lines_expense_document``); eine falsche Zeile nimmt man zurück und korrigiert
    mit einer Zeile von Hand – die Quittung bleibt bestätigt."""
    from ..models import PayLine
    return {d: i for d, i in db.query(PayLine.document_id, PayLine.id).filter(
        PayLine.person_object_id == person, PayLine.art == "expenses",
        PayLine.document_id.isnot(None)).all()}


def la_of_lines(db: Session, person: int) -> dict[int, str]:
    """Zeile → Unterziffer, aus dem Ereignis der Bestätigung (``pay.expense_ok``)."""
    from ..models import Log
    rows = db.query(Log.payload).filter(Log.event == "pay.expense_ok", Log.object_id == person).all()
    return {int(p["line"]): EXPENSE_KINDS.get(p.get("kind"), ("", "13.1"))[1] for (p,) in rows}


def _expense_month(db: Session, person: UserProfile, today: date) -> date:
    """►► **In welche Abrechnung eine bestätigte Quittung kommt** (Soll §1.6, Prüfung K1): der
    früheste Monat ab dem Vormonat, in dem die Person einen Lohnvertrag hat und dessen Abrechnung
    in keiner Zahlungsdatei steht (Neu-Freigeben nimmt sie mit); gibt es keinen, der nächste. ◄◄"""
    from .payroll import filed_months
    book = timekeeping.load(db, person)
    filed = filed_months(db, person.object_id)
    now = max(today.replace(day=1), pr.TAKEOVER)
    for month in (pr.prev_month(today.replace(day=1)), now):
        if month >= pr.TAKEOVER and month not in filed and _paid_in(book, month):
            return month
    return pr.next_month(now)


def _paid_in(book: timekeeping.Book, month: date) -> bool:
    """Hat die Person in diesem Monat an irgendeinem Tag einen Lohnvertrag?"""
    return any(timekeeping.has_wage(timekeeping.contract_on(book, month + timedelta(days=i)))
               for i in range(pr.month_end(month).day))


@dataclass
class ExpenseIn:
    amount: Decimal
    kind: str
    day: date
    word: str = ""


def expense_problem(data: ExpenseIn, today: date) -> Optional[Invalid]:
    """►► **Ist die Quittung so bestätigbar?** – Betrag über 0 in CHF, Art, Datum nicht in der
    Zukunft; «übrige» mit Wort. ◄◄ Zweite Form: ``confirm_expense`` weist damit ab."""
    if data.amount is None or Decimal(data.amount) <= 0:
        return Invalid("Der Betrag in CHF fehlt (über 0).", field="amount")
    if data.kind not in EXPENSE_KINDS:
        return Invalid("Die Art fehlt: travel (Reise, Verpflegung, Übernachtung) oder other.",
                       field="kind")
    if data.kind == "other" and not (data.word or "").strip():
        return Invalid("Bei übrigen Spesen fehlt das Wort, wofür.", field="word")
    if data.day is None or data.day > today:
        return Invalid("Das Datum der Quittung fehlt oder liegt in der Zukunft.", field="day")
    return None


def confirm_expense(db: Session, actor: UserProfile, person: UserProfile, document: int,
                    data: ExpenseIn):
    """►►► **Eine Quittung bestätigen** (nur Admin) – eine Zeile ``expenses`` nach Netto mit dem
    Dokument, in der nächsten Abrechnung; das Ereignis ``pay.expense_ok`` nennt keinen Betrag. ◄◄◄"""
    from ..models import PayLine
    from . import log
    from .payroll import _lock_person, _not_filed
    policy.require(actor, "pay.admin")
    doc = next((d for d in expense_documents(db, person.object_id) if d.object_id == document), None)
    if doc is None:
        raise NotFound(f"Eine Quittung {document} gibt es bei «{person.display_name}» nicht.")
    why = expense_problem(data, clock.today())
    if why is not None:
        raise why
    _lock_person(db, person)
    if doc.id in confirmed(db, person.object_id):
        raise Conflict(f"Die Quittung {document} ist schon bestätigt.", code="confirmed")
    month = _expense_month(db, person, clock.today())
    _not_filed(db, person, month)
    word = EXPENSE_KINDS[data.kind][0] if data.kind == "travel" else data.word.strip()
    row = PayLine(person_object_id=person.object_id, month=month, art="expenses",
                  amount=Decimal(data.amount), document_id=doc.id, created_by=actor.id,
                  reason=f"{word}, {clock.day(data.day)} (Dokument {document})")
    db.add(row)
    db.flush()
    log.event(db, "pay.expense_ok", person.object_id, {
        "document": document, "line": row.id, "kind": data.kind, "month": f"{month:%Y-%m}"})
    return row


# ─── Aufgaben des Admins (Soll §1.2, §1.4, §1.6) ───────────────────────────────────────────

REGISTRATION_FIELD = "staff.registration"
#: Absenzart → (Teil-Vorsatz, was zu tun ist).
REGISTRATIONS = {"militaer": "eo", "vater": "eo", "unfall": "suva"}


#: Die Anmeldung bei der Quellensteuer (Plan §10, Soll F10) – binnen 8 Tagen ab Beginn der Pflicht.
QST_PART = "staff:qst-in"

#: Die Abmeldungen beim Austritt (Lohn 3, Soll ``d3_soll.md`` §5).
#: ``staff:death-pay``: der Beleg des Lohnnachgenusses (OR 338, bezahlt von Hand) bzw. die Notiz,
#: dass niemand Anspruch hat.
OUT_PARTS = ("staff:pk-out", "staff:fak-out", "staff:death-pay")


def registration_part(kind: str, root: int) -> str:
    return f"staff:{kind}-{root}"


def _registered(db: Session, person: int) -> set[str]:
    from ..models import Document, DocumentRef
    return {p for (p,) in db.query(DocumentRef.part).join(
        Document, Document.id == DocumentRef.document_id).filter(
        DocumentRef.object_id == person, DocumentRef.field == REGISTRATION_FIELD,
        DocumentRef.is_active.is_(True), Document.deleted_at.is_(None)).all()}


@dataclass
class Registration:
    """Eine offene Anmeldung (EO, Suva, Quellensteuer) – bei EO und Suva die Absenz mit Art und
    Spanne, wie sie jetzt gilt; bei der Quellensteuer der Beginn der Pflicht."""
    kind: str
    root: int
    art: str
    day: date
    until: date
    since: datetime

    def key(self, person: int) -> str:
        return f"pay-{self.kind}:{person}" + (f":{self.root}" if self.root else "")

    @property
    def part(self) -> str:
        return QST_PART if self.kind == "qst" else registration_part(self.kind, self.root)


def registrations_open(db: Session, person: UserProfile) -> list[Registration]:
    """►► **Welche Anmeldungen bei der Person offen sind** – je Absenz Militär/Vaterschaft «EO
    anmelden», je Unfall «der Suva melden», mit Beginn der Quellensteuer-Pflicht «bei der
    Quellensteuer anmelden» (fällig nach 8 Tagen), bis ein Dokument im Feld ``staff.registration``
    mit ihrem Teil liegt. EINE Lesart für die Aufgabe und die Ansicht des Lohns. ◄◄"""
    book = timekeeping.load(db, person)
    if not any(timekeeping.has_wage(c) for c in book.contracts):
        return []
    done = _registered(db, person.object_id)
    out: list[Registration] = []
    for a in timekeeping.absences(book):
        kind = REGISTRATIONS.get(a.art or "")
        if kind is None or (a.until or a.day) < pr.TAKEOVER:
            continue
        root = book.root(a)
        if registration_part(kind, root) not in done:
            first = next((r for r in book.rows if r.id == root), a)
            out.append(Registration(kind, root, a.art, a.day, a.until or a.day, first.created_at))
    qst = None if QST_PART in done else _qst_start(db, person, book)
    if qst is not None:
        from .payroll import QST_REGISTER_DAYS
        due = timekeeping.instant(qst + timedelta(days=QST_REGISTER_DAYS), 0)
        out.append(Registration("qst", 0, "qst", qst, qst, due))
    return out


def _qst_start(db: Session, person: UserProfile, book: timekeeping.Book) -> Optional[date]:
    """Der erste Tag der Quellensteuer-Pflicht bei einer Gesellschaft der Person, ab der Übernahme."""
    from .payroll import qst_start
    today = clock.today()
    firms = dict.fromkeys(c.company_object_id for c in book.contracts if timekeeping.has_wage(c))
    starts = [d for d in (qst_start(db, person, f, today) for f in firms if f) if d is not None]
    return min(starts) if starts else None


@dataclass
class Due:
    key: str
    person: int
    since: datetime


def due(db: Session, staff: list[UserProfile]) -> list[Due]:
    """►► **Was der Admin zur Zeit im Lohn tun muss** – die offenen Anmeldungen
    (``registrations_open``) und je Quittung «bestätigen». Seit der Erfassung; ohne Beträge. ◄◄"""
    out: list[Due] = []
    for person in staff:
        oid = person.object_id
        if not any(timekeeping.has_wage(c) for c in timekeeping.load(db, person).contracts):
            continue
        out += [Due(r.key(oid), oid, r.since) for r in registrations_open(db, person)]
        ok = confirmed(db, oid)
        for doc in expense_documents(db, oid):
            if doc.id not in ok:
                out.append(Due(f"pay-expense:{oid}:{doc.object_id}", oid, doc.created_at))
    return out


def registration_problem(db: Session, person: UserProfile, part: Optional[str]) -> Optional[str]:
    """Passt der Teil ``staff:eo-<Id>`` · ``staff:suva-<Id>`` zu einer Absenz der Person? Beim
    Austritt (Lohn 3): ``staff:pk-out`` · ``staff:fak-out`` nur mit einem Austritt,
    ``staff:suva-<Id>-out`` nur zu einem Unfall; ``staff:qst-in`` nur, wenn die Person
    quellensteuerpflichtig ist."""
    if part == QST_PART:
        return None if _qst_start(db, person, timekeeping.load(db, person)) is not None else (
            f"«{person.display_name}» ist nicht quellensteuerpflichtig – nichts anzumelden.")
    if part in OUT_PARTS:
        from . import leaving
        return None if leaving.exit_day(db, person) is not None else (
            f"«{person.display_name}» hat keinen Austritt – nichts abzumelden.")
    if (part or "").endswith("-out"):
        part = part.removesuffix("-out")
        if not part.startswith("staff:suva-"):
            return f"«{part}-out» ist keine Abmeldung (staff:pk-out · staff:fak-out · staff:suva-<Id>-out)."
    head, _, rest = (part or "").removeprefix("staff:").partition("-")
    if not (part or "").startswith("staff:") or head not in ("eo", "suva") or not rest.isdigit():
        return f"«{part}» ist kein Teil einer Anmeldung (staff:eo-<Id> · staff:suva-<Id> · {QST_PART})."
    book = timekeeping.load(db, person)
    for a in timekeeping.absences(book):
        if book.root(a) == int(rest) and REGISTRATIONS.get(a.art or "") == head:
            return None
    return f"Eine Absenz {rest} für «{head}» gibt es bei «{person.display_name}» nicht."
