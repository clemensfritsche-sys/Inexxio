"""►►► **Lohn 3 · Was beim Austritt zu tun ist** (Soll ``tests/payroll_cases/d3_soll.md`` §5) – die
Aufgaben des Admins, der Nachlauf und das Papier «Abredeversicherung». ◄◄◄

Über dem Lohnlauf (``services/payroll``) und der Schlussabrechnung (``services/payroll_final``), die
nur rechnet: hier wird gefragt, ob eine Abrechnung freigegeben, in einer Datei oder noch richtig ist.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Callable, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import payroll as pr
from ..domain import policy
from ..domain.errors import Invalid
from ..models import Document, DocumentRef, UserProfile
from . import (address_book, documents, leaving, pay_slips, payroll, payroll_docs, payroll_final,
               payroll_late, payroll_time, people, sites, staff_facts, time_book)


# ─── Aufgaben des Austritts (Soll ``d3_soll.md`` §5) ──────────────────────────────────────

@dataclass
class Due:
    """Eine Aufgabe an der Person, Abschnitt «Lohn» – nur der Admin, ohne Beträge."""
    key: str
    person: int
    #: Der erste Tag, an dem es geht.
    day: date
    #: Bis wann es sein muss – ``None``: keine Frist (``task_order.deadline``).
    due: Optional[date] = None
    #: Der Lohnlauf, in dem es steht (Nachlauf) – das Wort des Monats.
    name: Optional[str] = None


#: Unter 8 h je Woche keine Nichtberufsunfall-Versicherung, also keine Abredeversicherung.
NBU_MINUTES = 8 * 60
REFERENCE_FIELD, UVG_FIELD = "staff.reference", "staff.uvg"


def _paper(db: Session, person: int, field: str, part: str) -> Optional[bool]:
    """Das Papier im Feld: ``None`` keins, ``False`` da, ``True`` von Hand unterschrieben (der
    Scan löste es ab – dieselbe Regel wie beim Arbeitsvertrag)."""
    ids = [d for (d,) in db.query(DocumentRef.document_id).join(
        Document, Document.id == DocumentRef.document_id).filter(
        DocumentRef.object_id == person, DocumentRef.field == field, DocumentRef.part == part,
        DocumentRef.is_active.is_(True), Document.deleted_at.is_(None)).all()]
    if not ids:
        return None
    return any(v is not None for v in documents.hanging_at(db, ids).values())


#: ►► **Wer weiss, ob etwas bei einer Person liegt** (Ort = sie) – angemeldet vom Ort der Stücke
#: (heute keiner, der Neubau meldet sich an); ohne Anmeldung liegt nichts bei ihr. ◄◄
HOLDS: list[Callable[[Session, int], bool]] = []


def _held_by(db: Session, person: int) -> bool:
    """Liegt noch ein Stück bei der Person (Ort = sie)? – die Rückgabe (Werkzeug, Schlüssel …)."""
    return any(fn(db, person) for fn in HOLDS)


def due(db: Session, staff: list[UserProfile], today: Optional[date] = None) -> list[Due]:
    """►►► **Was der Admin beim Austritt tun muss** – Schlussabrechnung, Abmeldungen PK · FAK ·
    Suva, Abredeversicherung, Rückgabe, Zugang beenden, Arbeitszeugnis, Lohnnachgenuss; dazu die
    Ferienkürzung jeder Anstellung und was an der Kündigung nicht mehr stimmt. ◄◄◄ Abgeleitet,
    nichts gespeichert; ohne Beträge."""
    today = today or clock.today()
    out: list[Due] = []
    everyone = {p.object_id: p for p in staff}
    for oid in sorted(pay_slips.noticed(db) | set(everyone)):
        person = everyone.get(oid) or people.by_object_id(db, oid)
        if person is None:
            continue
        book = time_book.load(db, person)
        if not book.contracts:
            continue
        rows = staff_facts.rows_of(db, oid)
        a = leaving.exit_day(db, person, book)
        out += _cut_due(book, oid, a, today)
        out += _notice_due(db, person, book, rows, a)
        if a is None or a.year < pr.TAKEOVER.year:
            continue
        out += _exit_due(db, person, book, rows, a, today)
    return out


def _notice_due(db: Session, person: UserProfile, book: time_book.Book, rows,
                a: Optional[date]) -> list[Due]:
    """►► **Was an der Kündigung nicht mehr stimmt** (Prüfung 15.12.2026): sie ist nichtig geworden
    (eine nachgetragene Sperrfrist – frühestens am Tag ``earliest`` neu kündigen, ``pay-void``). Nach A
    stempelt niemand mehr – die Anstellung endet dort von selbst; arbeitet eine befristet Angestellte
    weiter (OR 334 Abs. 2), nimmt der Admin die Befristung zurück. ◄◄"""
    oid = person.object_id
    out: list[Due] = []
    n = leaving.announced(db, person, book=book, rows=rows)
    if n is not None and n.exit.void:
        out.append(Due(f"pay-void:{oid}", oid, n.exit.earliest or n.notice.received))
    return out


def death_paid(db: Session, person: int) -> bool:
    """Steht der Lohnnachgenuss als Zeile von Hand (``death_pay``, nicht zurückgenommen) da?"""
    return any(x.art == leaving.DEATH_ART and v is None for x, v in pay_slips.lines_with_voids(db, person))


def correction_open(db: Session, person: UserProfile, year: int) -> bool:
    """►► **Ist für diese Person und dieses Jahr ein Nachlauf offen?** ◄◄ Der Lohnausweis des Jahres wartet darauf;
    die Aufgabe «Nachlauf freigeben» an der Person (``pay-late``). Die Regel steht in ``payroll_late.open_in``."""
    return payroll_late.open_in(db, person, year)


def _cut_due(book: time_book.Book, oid: int, a: Optional[date], today: date) -> list[Due]:
    return [Due(f"pay-cut:{oid}:{c.year}", oid, end) for c, end in payroll_final.open_cuts(book, a, today)]


def _exit_due(db: Session, person: UserProfile, book, rows, a: date, today: date,
) -> list[Due]:
    oid = person.object_id
    c = time_book.contract_on(book, a)
    company = time_book.employer(book, a) if c is not None else None
    out: list[Due] = []
    month = a.replace(day=1)
    if company is not None:
        own = next((s for s in reversed(pay_slips.slips(db, company=company, person=oid, month=month))
                    if s.kind != pay_slips.LATE), None)
        late = own is not None and pay_slips.closed(db, own)
        # Eine Schlussabrechnung ohne Auszahlung steht in keiner Datei – sie ist mit der Freigabe erledigt.
        done = late or (own is not None and own.kind == "final" and Decimal(own.slip["payout"]) <= 0)
        if not done or (not late and correction_open(db, person, a.year)):
            pay = payroll_final.Leave(a, "").payday(pay_slips.holidays_of(db, company, a.year))
            out.append(Due(f"pay-final:{oid}:{month:%Y-%m}", oid, pay, due=pay))
        elif late and correction_open(db, person, a.year):
            run = payroll_late.exit_of(db, person).target      # in diesem Lauf steht er
            out.append(Due(f"pay-late:{oid}:{month:%Y-%m}", oid, a, name=payroll_docs.month_word(run)))
    done = payroll_time.registered(db, oid)
    year = [r for r in rows if r.valid_from <= a and r.confirmed_by is not None]
    if any(r.kind == "bvg" and r.value and Decimal(str(r.value.get("employee") or 0)) > 0 for r in year) \
            and "staff:pk-out" not in done:
        out.append(Due(f"pay-pk-out:{oid}", oid, a))
    if any(r.kind == "allowance" and r.value for r in year) and "staff:fak-out" not in done:
        out.append(Due(f"pay-fak-out:{oid}", oid, a))
    for x in time_book.absences(book):
        root = book.root(x)
        if x.art == "unfall" and x.day <= a <= (x.until or x.day) and \
                f"staff:suva-{root}-out" not in done:
            out.append(Due(f"pay-suva-out:{oid}:{root}", oid, a))
    if c is not None and c.weekly_minutes >= NBU_MINUTES and _paper(db, oid, UVG_FIELD, "staff:uvg") is None:
        out.append(Due(f"pay-uvg:{oid}", oid, a))
    if _held_by(db, oid):
        out.append(Due(f"pay-return:{oid}", oid, a))
    # Der Takt beendet ihn selbst (``leaving.end_access``) – offen bleibt es nur beim letzten Admin.
    if today > a and policy.is_staff(person) and not leaving.access_ended(db, person, a):
        out.append(Due(f"pay-access:{oid}", oid, a + timedelta(days=1)))
    n = leaving.announced(db, person, book=book, rows=rows)
    if n is not None and n.notice.by == "death":
        if "staff:death-pay" not in done and not death_paid(db, oid):
            out.append(Due(f"pay-death:{oid}", oid, a))
    elif _paper(db, oid, REFERENCE_FIELD, "staff:reference") is not True:
        out.append(Due(f"pay-reference:{oid}", oid, a))
    return out


def uvg_until(db: Session, person: UserProfile, book: time_book.Book, a: date) -> date:
    """►► **Tag N «Nachdeckung endet»** – aus der Schlussabrechnung (fiel der Lohn vorher unter die
    Hälfte, H4), sonst A + 31 (``pr.nbu_until``, EINE Regel). ◄◄"""
    c = time_book.contract_on(book, a)
    if c is not None:
        pm = payroll.compute(db, person, time_book.employer(book, a), a.replace(day=1))
        n = ((pm.slip or {}).get("sums") or {}).get("nbu_until")
        if n:
            return date.fromisoformat(n)
    return pr.nbu_until(a, None)


def uvg_paper(db: Session, actor: UserProfile, person: UserProfile):
    """►►► **Das Papier «Abredeversicherung» ablegen** – fest, ohne Betrag, im Feld ``staff.uvg`` an
    der Person mit ihrem Schloss (d3_recht §6). ◄◄◄ Nur der Admin; nur mit Austritt und NBU (≥ 8 h
    je Woche am Austritt). Damit ist die Aufgabe «Abredeversicherung» erledigt."""
    policy.require(actor, "pay.admin")
    book = time_book.load(db, person)
    a = leaving.exit_day(db, person, book)
    if a is None:
        raise Invalid(f"«{person.display_name}» hat keinen Austritt – zuerst die Kündigung erfassen.",
                      field="object_id")
    c = time_book.contract_on(book, a)
    if c is None or c.weekly_minutes < NBU_MINUTES:
        raise Invalid(f"«{person.display_name}» arbeitet am Austritt unter 8 Stunden je Woche – ohne "
                      f"Nichtberufsunfall-Versicherung gibt es keine Abredeversicherung.", field="object_id")
    firm = sites.by_object_id(db, time_book.employer(book, a))
    owner = sites.legal_name(firm)
    home = address_book.default(db, person.id, "delivery", address_book.PRIVATE)
    lines = [person.display_name] + ([home.street1, f"{home.zip} {home.city}".strip()] if home else [])
    html = payroll_docs.uvg_html(
        person=[x for x in lines if x], employer=owner,
        sender=[owner or "", f"{firm.zip_code or ''} {firm.city or ''}".strip()], exit_day=a,
        until=uvg_until(db, person, book, a), today=clock.today())
    doc, _ = documents.file(db, raw=html.encode("utf-8"), filename=f"abredeversicherung-{a:%Y-%m-%d}.html",
                            mime="text/html", art="Abredeversicherung", name="Abredeversicherung",
                            source="pay", refs=[], actor=actor, viewers=[person.object_id])
    staff_facts.lock(db, doc, person)
    documents.set_field(db, document_object_id=doc.object_id, object_id=person.object_id,
                        part="staff:uvg", field=UVG_FIELD)
    return doc
