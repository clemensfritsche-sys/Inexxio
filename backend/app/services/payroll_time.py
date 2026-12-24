"""►►► **Lohn 2b – die Zeit für den Lohn zusammentragen** (Soll ``tests/payroll_cases/d2b_soll.md`` §1.8). ◄◄◄

EINE Stelle liest, was ``domain/payroll_time`` aus der Zeit braucht: die Absenz-Tage von M−1 (aus dem
``Book`` der Zeiterfassung – die jüngste Absenz je Kalendertag, freie Tage zwischen zwei Absenzen
derselben Art mit), die Auszahlungs-Buchungen mit Überzeit und Stundenkonto am Vortag (``ledger``),
was die gültigen Abrechnungen davor schon verbraucht haben (``sums.sick`` · ``flat`` · ``paid_until``). Keine zweite Erfassung: jede Zeit kommt aus der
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
from ..domain import staff_facts as sf
from ..domain import timekeeping as tk
from ..domain import vat_return
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import Document, DocumentRef, Log, PayLine, TimeContract, TimeEntry, UserProfile
from . import leaving, log, pay_slips, staff_facts, time_book, time_ledger
from .reading import clean
from .requirements import SENTENCES

ZERO = Decimal(0)
#: Wie weit eine Absenz-Kette oder eine Brücke über freie Tage zurück gesucht wird.
BRIDGE_DAYS, CHAIN_DAYS = 14, 3 * 366


def _wage(book: time_book.Book, company: int, d: date) -> Optional[TimeContract]:
    c = time_book.contract_on(book, d)
    return c if time_book.wage_at(book, c, company) else None


def grade(c: TimeContract, a: TimeEntry) -> Decimal:
    """►► **Der Grad eines Tages** = Minuten ÷ Tagessoll des Vertrags (``daily_soll``), ganzer Tag
    = 1, höchstens 1 (Soll §1.0.4). ◄◄"""
    soll = time_book.daily_soll(c)
    if a.minutes is None or not soll:
        return Decimal(1)
    return min(Decimal(1), Decimal(a.minutes) / Decimal(soll))


def _free(book: time_book.Book, d: date) -> bool:
    return not time_book.is_workday(book, d) and time_book.covering(book, d) is None


def _neighbour(book: time_book.Book, d: date, step: int) -> Optional[TimeEntry]:
    """Die Absenz am nächsten Tag in Richtung ``step``, der nicht frei und leer ist – ``None``,
    wenn dort gearbeitet wird."""
    x = d + timedelta(days=step)
    for _ in range(BRIDGE_DAYS):
        if not _free(book, x):
            return time_book.covering(book, x)
        x += timedelta(days=step)
    return None


def bridged(book: time_book.Book, d: date, arts: Optional[tuple[str, ...]] = None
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


def absence_days(book: time_book.Book, company: int, prev: date) -> list[pt.AbsenceIn]:
    """►► **Die Absenzen von M−1 mit ihren Kalendertagen** – je Tag die jüngste, die ihn deckt,
    sonst die Brücke; nur Tage mit Lohnvertrag bei der Gesellschaft. ◄◄"""
    by: dict[int, list[pt.AbsenceDay]] = {}
    rows: dict[int, TimeEntry] = {}
    for d in [prev + timedelta(days=i) for i in range(clock.month_end(prev).day)]:
        c = _wage(book, company, d)
        if c is None:
            continue
        a = time_book.covering(book, d) or bridged(book, d)
        if a is None:
            continue
        rows[a.id] = a
        by.setdefault(a.id, []).append(pt.AbsenceDay(
            d, grade(c, a), Decimal(c.monthly_wage), bool(c.thirteenth),
            time_book.absence_minutes(book, a, d), c.weekly_minutes))
    return [pt.AbsenceIn(id=book.root(rows[i]), art=rows[i].art or "", start=rows[i].day,
                         end=rows[i].until or rows[i].day, days=tuple(days))
            for i, days in by.items()]


def _event(book: time_book.Book, company: int, rows, rates: pr.Rates, a: pt.AbsenceIn
           ) -> pt.AbsenceIn:
    """Ein Unfall bekommt, was am Unfalltag galt: Wochenstunden, Lohn, 13., Familienzulagen."""
    entry = next(r for r in time_book.absences(book) if book.root(r) == a.id)
    ev = entry.event_day or entry.day
    c = _wage(book, company, ev) or _wage(book, company, a.days[0].day)
    # Schliesst sie lückenlos an (100 %, danach 50 %), beginnt der Fall mit der ersten Absenz – kein Rückfall.
    return pt.AbsenceIn(a.id, a.art, time_book.case_of(book, entry).day, a.end, a.days, ev, c.weekly_minutes,
                        Decimal(c.monthly_wage), bool(c.thirteenth), allowances_on(rows, rates, ev))


def _with_events(book: time_book.Book, company: int, rows, rates: pr.Rates, month: date
                 ) -> tuple[pt.AbsenceIn, ...]:
    """Die Absenzen eines Monats, ein Unfall mit seinem Unfalltag (``_event``)."""
    return tuple(_event(book, company, rows, rates, a) if a.art == pt.ACCIDENT else a
                 for a in absence_days(book, company, month))


def _ends_in(book: time_book.Book, month: date) -> bool:
    """Endet in diesem Monat eine Anstellung?"""
    return any(month <= e <= clock.month_end(month) for e in book.ends)


def claim_on(rows, key: str, day: date) -> Optional[tuple[str, Optional[str]]]:
    """►► **Der Anspruch auf eine Familienzulage an einem Tag** – (Art, Betrag) aus der bestätigten
    Angabe ``allowance`` des Kindes ``key``; ``None`` ohne Anspruch («keine», beendet, abgelaufen
    laut Verfügung oder **nach dem gesetzlichen Ende aus dem Geburtsdatum**, ``sf.allowance_end``).
    Gelesen wird er je Monat (``month_claim``). ◄◄"""
    v = staff_facts.value_at(rows, "allowance", day, key)
    if v is None or v.get("kind") in (None, "none"):
        return None
    if v.get("until") and date.fromisoformat(v["until"]) < day:
        return None
    child = staff_facts.value_at(rows, "child", day, key) or {}
    if child.get("born"):
        end = sf.allowance_end(v["kind"], date.fromisoformat(str(child["born"])), bool(v.get("disabled")))
        if end is not None and day > end:
            return None
    return v["kind"], v.get("amount")


def month_claim(rows, key: str, month: date) -> Optional[tuple[str, Optional[str]]]:
    """►►► **Der Anspruch je ganzer Monat** (FamZG Art. 3, FamZV Art. 1 – A3, Inhaber 16.12.2026). ◄◄◄
    Die Zulage beginnt mit dem Monat, in dem der Anspruch entsteht (Geburtsmonat), und endet mit dem
    Monat, in dem er erlischt – je Monat der jüngste Anspruch an irgendeinem seiner Tage (die
    Ausbildungszulage löst die Kinderzulage im Monat ab, in dem sie gemeldet beginnt). Anteilig nur
    bei Ein- oder Austritt bzw. ohne Lohn (``payroll._allowances``). EINE Lesart für den Monat
    (``payroll._allowances``) und den Unfalltag (``allowances_on``)."""
    claim = None
    for i in range(clock.month_end(month).day):
        claim = claim_on(rows, key, month + timedelta(days=i)) or claim
    return claim


def allowance_keys(rows) -> list[str]:
    return list(dict.fromkeys(r.key for r in rows if r.kind == "allowance"))


def allowances_on(rows, rates: pr.Rates, d: date) -> Decimal:
    """Die bestätigten Familienzulagen je Monat am Tag ``d`` (versicherter Verdienst, UVV 22) –
    derselbe Anspruch (``month_claim`` des Monats von ``d``) und derselbe Betrag
    (``pr.allowance_amount``) wie im Monat."""
    total = ZERO
    for key in allowance_keys(rows):
        claim = month_claim(rows, key, d.replace(day=1))
        if claim is not None:
            total += pr.allowance_amount(rates, *claim)
    return total


def _sick(book: time_book.Book, before: list, prev: date) -> Optional[pt.SickIn]:
    end = clock.month_end(prev)
    # Der Vertrag am letzten Tag mit Vertrag in M−1 – sonst (Eintritt in M) der nächste.
    c = next((x for x in (time_book.contract_on(book, end - timedelta(days=i))
                          for i in range(end.day)) if x is not None), None) \
        or time_book.wage_contract(book, end)
    first = time_book.first_of(book, c) if c is not None else None
    if first is None:
        return None
    used: dict[date, Decimal] = {}
    for s in before:
        for k, v in (s.slip["sums"].get("sick") or {}).items():
            used[date.fromisoformat(k)] = used.get(date.fromisoformat(k), ZERO) + Decimal(v)
    return pt.SickIn(first.service_from or first.valid_from, used, time_book.fixed_end(book, first))


def payouts(book: time_book.Book, company: int, prev: date) -> list[pt.PayoutIn]:
    """►► **Die Auszahlungen von Stunden in M−1** – mit dem Vertrag am Buchungstag (Soll §1.5). ◄◄"""
    out = []
    for r in sorted((r for r in book.live if r.kind == "booking" and r.art == tk.PAYOUT
                     and prev <= r.day <= clock.month_end(prev)), key=lambda r: (r.day, r.id)):
        c = _wage(book, company, r.day)
        if c is None:
            continue
        out.append(pt.PayoutIn(r.day, Decimal(-(r.minutes or 0)) / 60, Decimal(c.monthly_wage),
                               c.weekly_minutes, bool(c.thirteenth)))
    return out


def chain_start(book: time_book.Book, prev: date) -> Optional[date]:
    """►► **Der Beginn der Absenz-Kette, die den letzten Tag von M−1 deckt** (Soll §1.7, FamZV 10)
    – Krankheit, Unfall, unbezahlt, Militär, Vaterschaft, freie Tage dazwischen mit. ◄◄"""
    def inside(d: date) -> bool:
        a = time_book.covering(book, d)
        return (a is not None and a.art in pt.CHAIN_ARTS) or \
            (a is None and bridged(book, d, pt.CHAIN_ARTS) is not None)
    d = clock.month_end(prev)
    if not inside(d):
        return None
    for _ in range(CHAIN_DAYS):
        if not inside(d - timedelta(days=1)):
            break
        d -= timedelta(days=1)
    return d


def _no_work(book: time_book.Book, led: time_ledger.Ledger, company: int, prev: date) -> bool:
    """«Ganz ohne Arbeit» (Vertrag Ziffer 23): an keinem Tag von M−1 mit Lohnvertrag ein Block."""
    wage_days = [d for d in led.days if d.year == prev.year and d.month == prev.month
                 and _wage(book, company, d) is not None]
    return bool(wage_days) and not any(led.days[d].blocks for d in wage_days)


def _balance(book: time_book.Book, led: time_ledger.Ledger, prev: date) -> pt.Balance:
    end = clock.month_end(prev)
    account, vacation = time_ledger.balance_before(led, end + timedelta(days=1))
    c = time_book.contract_on(book, end)
    return pt.Balance(end, account, vacation, time_book.daily_soll(c) if c is not None else 0)


def time_in(db: Session, book: time_book.Book, rows, company: int, month: date,
            rates: pr.Rates) -> Optional[pt.TimeIn]:
    """►►► **Die Zeit aus M−1 für die Abrechnung von M** – vor 2027 nichts (Entscheid 11); endet die Anstellung in M,
    dazu die Absenzen von M selbst (``current``). ◄◄◄ Endete sie schon in M−1 (Wiedereintritt), hat die
    Schlussabrechnung den Monat bis A gerechnet: seine Absenzen und Auszahlungen zählen nicht noch einmal."""
    from .payroll import sections              # der Lauf liest diese Stelle
    prev = clock.prev_month(month)
    current = _with_events(book, company, rows, rates, month) if _ends_in(book, month) else ()
    if prev < pr.TAKEOVER:
        return pt.TimeIn(month=prev, sick=_sick(book, [], prev), current=current) if _ends_in(book, month) else None
    done = _ends_in(book, prev)
    before = [s for s in pay_slips.slips(db, company=company, person=book.person.object_id) if s.month < month]
    led = time_ledger.ledger(book, clock.month_end(prev) + timedelta(days=1), clock.utcnow())
    last = next((s for s in reversed(before) if s.month == prev and s.kind != pay_slips.LATE), None)
    paid = next((s.slip["sums"].get("paid_until") for s in reversed(before)
                 if s.slip["sums"].get("paid_until")), None)
    return pt.TimeIn(
        month=prev, absences=[] if done else list(_with_events(book, company, rows, rates, prev)),
        sick=_sick(book, before, prev), payouts=[] if done else payouts(book, company, prev),
        sections=sections(book, company, prev), current=current,
        prev_flat=Decimal(last.slip["sums"].get("flat") or 0) if last else ZERO,
        prev_no_work=_no_work(book, led, company, prev),
        paid_before=date.fromisoformat(paid) if paid else prev - timedelta(days=1),
        chain_start=chain_start(book, prev), balance=_balance(book, led, prev),
        special=() if done else tuple(time_ledger.special_work(book, prev, clock.month_end(prev))))


# ─── Spesen (Soll §1.6) ─────────────────────────────────────────────────────────────────────

EXPENSE_FIELD = "pay.expense"
#: Die Art einer Quittung → Unterziffer des Lohnausweises (Wegleitung Rz 52–54).
EXPENSE_KINDS: dict[str, tuple[str, str]] = {"travel": ("Reise", "13.1.1"),
                                             "other": ("Übrige", "13.1.2")}


def expense_documents(db: Session, person: int) -> list:
    """Die Quittungen einer Person im Feld ``pay.expense``."""
    return (db.query(Document).join(DocumentRef, DocumentRef.document_id == Document.id)
            .filter(DocumentRef.object_id == person, DocumentRef.field == EXPENSE_FIELD,
                    DocumentRef.is_active.is_(True), Document.deleted_at.is_(None))
            .order_by(Document.id).all())


def expense_read(facts: Optional[dict]) -> dict:
    """►► **Was von einer Quittung gelesen ist** – Betrag und MWST (Text, zwei Stellen) und Tag, aus den
    Angaben unter den Namen der Felder ``requirements.SENTENCES["pay.expense"]`` und durch denselben
    Leser (``reading.clean``); was fehlt oder sich nicht lesen lässt, ist ``None``. ◄◄"""
    labels = SENTENCES["pay.expense"][2]
    got = clean({k: str(v) for k, v in (facts or {}).items() if k in labels})
    day = None
    if got.get("date"):
        try:
            day = datetime.strptime(got["date"], "%d.%m.%Y").date()
        except ValueError:
            day = None
    return {"amount": got.get("amount"), "vat": got.get("vat"), "day": day}


def confirmed(db: Session, person: int) -> dict[int, int]:
    """Bestätigte Quittungen: Dokument-Id → die geltende Zeile. Eine Quittung gilt genau einmal (Index
    ``uq_pay_lines_expense_document``); war der Betrag falsch, nimmt man die Zeile zurück und bestätigt neu."""
    gone = db.query(PayLine.voids_id).filter(PayLine.person_object_id == person, PayLine.voids_id.isnot(None))
    return {d: i for d, i in _confirmations(db, person).filter(PayLine.id.notin_(gone))}


def _confirmations(db: Session, person: int):
    return db.query(PayLine.document_id, PayLine.id).filter(
        PayLine.person_object_id == person, PayLine.art == "expenses", PayLine.document_id.isnot(None))


def seen(db: Session, person: int) -> set[int]:
    """Quittungen, über die schon einmal entschieden ist – auch die zurückgenommenen sind keine Aufgabe mehr."""
    return {d for d, _ in _confirmations(db, person)}


def la_of_lines(db: Session, person: int) -> dict[int, str]:
    """Zeile → Unterziffer, aus dem Ereignis der Bestätigung (``pay.expense_ok``)."""
    rows = db.query(Log.payload).filter(Log.event == "pay.expense_ok", Log.object_id == person).all()
    return {int(p["line"]): EXPENSE_KINDS.get(p.get("kind"), ("", "13.1"))[1] for (p,) in rows}


def _expense_month(db: Session, person: UserProfile, today: date) -> date:
    """►► **In welche Abrechnung eine bestätigte Quittung kommt** (Soll §1.6, Prüfung K1): der
    früheste Monat ab dem Vormonat, in dem die Person einen Lohnvertrag hat und dessen Abrechnung
    sich noch ändern lässt (Neu-Freigeben nimmt sie mit); gibt es keinen, der nächste. Nach dem Austritt
    kommt sie in die Schlussabrechnung oder in den Nachlauf. ◄◄"""
    book = time_book.load(db, person)
    filed = {m for m, _ in pay_slips.settled(db, person=person.object_id)}
    now = max(today.replace(day=1), pr.TAKEOVER)
    for month in (clock.prev_month(today.replace(day=1)), now):
        if month >= pr.TAKEOVER and month not in filed and _paid_in(book, month):
            return month
    from . import payroll_late                # nach dem Austritt: Schlussabrechnung oder Nachlauf
    found = payroll_late.line_month(db, person)
    return found[0] if found is not None else clock.next_month(now)


def _paid_in(book: time_book.Book, month: date) -> bool:
    """Hat die Person in diesem Monat an irgendeinem Tag einen Lohnvertrag?"""
    return any(time_book.contract_on(book, month + timedelta(days=i)) is not None
               for i in range(clock.month_end(month).day))


@dataclass
class ExpenseIn:
    amount: Decimal
    kind: str
    day: date
    word: str = ""
    vat: Optional[Decimal] = None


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
    why = vat_return.vat_problem(Decimal(data.amount), Decimal(data.vat), data.day) if data.vat else None
    return Invalid(why, field="vat") if why else None


def confirm_expense(db: Session, actor: UserProfile, person: UserProfile, document: int,
                    data: ExpenseIn):
    """►►► **Eine Quittung bestätigen** (nur Admin) – eine Zeile ``expenses`` nach Netto mit dem
    Dokument, in der nächsten Abrechnung; das Ereignis ``pay.expense_ok`` nennt keinen Betrag. ◄◄◄"""
    policy.require(actor, "pay.admin")
    doc = next((d for d in expense_documents(db, person.object_id) if d.object_id == document), None)
    if doc is None:
        raise NotFound(f"Eine Quittung {document} gibt es bei «{person.display_name}» nicht.")
    why = expense_problem(data, clock.today())
    if why is not None:
        raise why
    from . import payroll, payroll_late
    left = payroll_late.exit_of(db, person)        # nach dem Austritt zählt die Gesellschaft, die ihn abrechnet
    company = left.company if left is not None else time_book.company_id(person)
    pay_slips.lock_lines(db, person, company)
    if doc.id in confirmed(db, person.object_id):
        raise Conflict(f"Die Quittung {document} ist schon bestätigt.", code="confirmed")
    month = _expense_month(db, person, clock.today())
    payroll.assert_line(db, person, month)
    word = EXPENSE_KINDS[data.kind][0] if data.kind == "travel" else data.word.strip()
    again = _confirmations(db, person.object_id).filter(PayLine.document_id == doc.id).count() + 1
    row = PayLine(person_object_id=person.object_id, month=month, art="expenses", booking_no=again,
                  amount=Decimal(data.amount), vat=Decimal(data.vat) if data.vat else None, document_id=doc.id, created_by=actor.id,
                  reason=f"{word}, {clock.day(data.day)} (Dokument {document})")
    db.add(row)
    db.flush()
    # E7: die Spesen im Journal der Gesellschaft – ohne Betrag (er steht in der Zeile, geheim im Log).
    from . import pay_journal
    event = pay_journal.expense_event(db, actor, company, person.object_id, doc, data.day, again)
    log.event(db, "pay.expense_ok", person.object_id, {
        "document": document, "line": row.id, "kind": data.kind, "month": f"{month:%Y-%m}",
        "journal_no": event.journal_no})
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


def registered(db: Session, person: int) -> set[str]:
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
    #: Bis wann – nur bei der Quellensteuer; bei EO und Suva ohne Frist.
    due: Optional[date] = None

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
    book = time_book.load(db, person)
    if not book.contracts:
        return []
    done = registered(db, person.object_id)
    out: list[Registration] = []
    for a in time_book.absences(book):
        kind = REGISTRATIONS.get(a.art or "")
        if kind is None or (a.until or a.day) < pr.TAKEOVER:
            continue
        root = book.root(a)
        if time_book.case_of(book, a) is not a:
            continue                        # derselbe Unfall – gemeldet wird er einmal
        if registration_part(kind, root) not in done:
            first = next((r for r in book.rows if r.id == root), a)
            out.append(Registration(kind, root, a.art, a.day, a.until or a.day, first.created_at))
    qst = None if QST_PART in done else _qst_start(db, person, book)
    if qst is not None:
        out.append(Registration("qst", 0, "qst", qst, qst, time_book.instant(qst, 0),
                                due=qst + timedelta(days=QST_REGISTER_DAYS)))
    return out


def _qst_start(db: Session, person: UserProfile, book: time_book.Book) -> Optional[date]:
    """Der erste Tag der Quellensteuer-Pflicht bei einer Gesellschaft der Person, ab der Übernahme."""
    today = clock.today()
    firm = time_book.company_id(person)
    if firm is None or not book.contracts:
        return None
    starts = [d for d in (qst_start(db, person, firm, today),) if d is not None]
    return min(starts) if starts else None


@dataclass
class Due:
    key: str
    person: int
    since: datetime
    due: Optional[date] = None


def due(db: Session, staff: list[UserProfile]) -> list[Due]:
    """►► **Was der Admin zur Zeit im Lohn tun muss** – die offenen Anmeldungen
    (``registrations_open``) und je Quittung «bestätigen». Seit der Erfassung; ohne Beträge. ◄◄"""
    out: list[Due] = []
    for person in staff:
        oid = person.object_id
        if not time_book.load(db, person).contracts:
            continue
        out += [Due(r.key(oid), oid, r.since, r.due) for r in registrations_open(db, person)]
        ok = seen(db, oid)
        for doc in expense_documents(db, oid):
            if doc.id not in ok:
                out.append(Due(f"pay-expense:{oid}:{doc.object_id}", oid, doc.created_at))
    return out


def open_expenses(db: Session, company: int) -> list[tuple[int, Document]]:
    """Die Quittungen der Personen dieser Gesellschaft, die niemand bestätigt hat – (Person, Dokument)."""
    people = db.query(UserProfile).filter(UserProfile.company_object_id == company).order_by(UserProfile.id).all()
    return [(p.object_id, d) for p in people for docs in (expense_documents(db, p.object_id),) if docs
            for ok in (seen(db, p.object_id),) for d in docs if d.id not in ok]


def registration_problem(db: Session, person: UserProfile, part: Optional[str]) -> Optional[str]:
    """Passt der Teil ``staff:eo-<Id>`` · ``staff:suva-<Id>`` zu einer Absenz der Person? Beim
    Austritt (Lohn 3): ``staff:pk-out`` · ``staff:fak-out`` nur mit einem Austritt,
    ``staff:suva-<Id>-out`` nur zu einem Unfall; ``staff:qst-in`` nur, wenn die Person
    quellensteuerpflichtig ist."""
    if part == QST_PART:
        return None if _qst_start(db, person, time_book.load(db, person)) is not None else (
            f"«{person.display_name}» ist nicht quellensteuerpflichtig – nichts anzumelden.")
    if part in OUT_PARTS:
        return None if leaving.exit_day(db, person) is not None else (
            f"«{person.display_name}» hat keinen Austritt – nichts abzumelden.")
    if (part or "").endswith("-out"):
        part = part.removesuffix("-out")
        if not part.startswith("staff:suva-"):
            return f"«{part}-out» ist keine Abmeldung (staff:pk-out, staff:fak-out oder staff:suva-<Id>-out)."
    head, _, rest = (part or "").removeprefix("staff:").partition("-")
    if not (part or "").startswith("staff:") or head not in ("eo", "suva") or not rest.isdigit():
        return f"«{part}» ist kein Teil einer Anmeldung (staff:eo-<Id>, staff:suva-<Id> oder {QST_PART})."
    book = time_book.load(db, person)
    for a in time_book.absences(book):
        if book.root(a) == int(rest) and REGISTRATIONS.get(a.art or "") == head:
            return None
    return f"Eine Absenz {rest} für «{head}» gibt es bei «{person.display_name}» nicht."


# ─── Quellensteuer: Anmeldung beim Kanton (Plan §10, Soll F10) ───────────────────────────────

QST_REGISTER_DAYS = 8


def qst_start(db: Session, person: UserProfile, company: int, today: date) -> Optional[date]:
    """►► **Der erste Tag der Quellensteuer-Pflicht bei der Gesellschaft** – ``None``: bis heute
    keiner. ◄◄ Der Eintritt (erster Lohnvertrag) oder der Tag, ab dem eine Angabe die Person
    pflichtig macht (Bewilligung, Zivilstand …), was später kommt."""
    if time_book.company_id(person) != company:
        return None
    book = time_book.load(db, person)
    begins = [c.valid_from for c in book.contracts]
    if not begins:
        return None
    entry = max(min(begins), pr.TAKEOVER)
    rows = staff_facts.rows_of(db, person.object_id)
    days = sorted({entry} | {r.valid_from for r in rows if entry < r.valid_from <= today})
    return next((d for d in days if d <= today and staff_facts.qst_liable(rows, d)), None)
