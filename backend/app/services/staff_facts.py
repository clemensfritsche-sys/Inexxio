"""►►► **Personalangaben – lesen, melden, bestätigen** (Lohn-Bauplan §6.2, Soll D1 §A). ◄◄◄

* **Eine Lesefunktion** ``at(db, person, kind, day, key)``: die bestätigte Angabe, die am Tag
  gilt (die Regel über die Kette: ``domain/staff_facts.pick``).
* **Eine Schreibstelle** ``write``: Person gesperrt, Wert geprüft (``domain/staff_facts.clean``),
  **eine** neue Zeile, die die jüngste ihrer Kette ersetzt (``replaces_id`` eindeutig – wer eine
  ältere ersetzen will, bekommt 409). Der Admin schreibt bestätigt; die Person meldet (gilt erst
  mit der Bestätigung, Entscheid 14). **Bestätigen** = der Admin schreibt die Meldung neu
  (``confirm``, gleich oder berichtigt).
* Was fehlt (``missing``) – für «zu tun» über den Weg der eigenen Pflichtangaben.

Sehen dürfen es die Person und der Admin (``policy`` «pay.see»); die KI liest es so, wie die
Person, für die sie arbeitet (Entscheid 17) – ``ai_tools.reader`` sieht nichts davon.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import payroll as pr
from ..domain import policy
from ..domain import staff_facts as sf
from ..domain.errors import Conflict, Forbidden, Invalid, NotFound
from ..models import StaffFact, UserProfile
from . import address_book, people

#: Der Abschnitt am Personendatensatz (``data-todo``).
SECTION = "lohn"


def rows_of(db: Session, person_object_id: int) -> list[StaffFact]:
    from ..core import reading
    return reading.cached(("staff_facts", person_object_id), lambda: (
        db.query(StaffFact).filter(StaffFact.person_object_id == person_object_id)
        .order_by(StaffFact.id).all()))


def _chain(rows: list[StaffFact], kind: str, key: str = "") -> list[StaffFact]:
    return [r for r in rows if r.kind == kind and r.key == key]


def at(db: Session, person_object_id: int, kind: str, day: date, key: str = "", *,
       rows: Optional[list[StaffFact]] = None, confirmed: bool = True) -> Optional[StaffFact]:
    """►►► **Die EINE Lesefunktion** – die bestätigte Angabe dieser Art am Tag ``day``. ◄◄◄
    ``rows``: schon geladen (spart die Abfrage); ``confirmed=False``: auch Gemeldetes."""
    rows = rows_of(db, person_object_id) if rows is None else rows
    return sf.pick(_chain(rows, kind, key), day, confirmed=confirmed)


def value_at(rows: list[StaffFact], kind: str, day: date, key: str = "") -> Optional[dict]:
    """Der Wert der bestätigten Angabe am Tag ``day`` aus schon geladenen Zeilen – ``None`` ohne."""
    found = at(None, 0, kind, day, key, rows=rows)
    return found.value if found is not None else None


def _keys(rows: list[StaffFact], kind: str, day: date, confirmed: bool) -> dict[str, dict]:
    out = {}
    for key in dict.fromkeys(r.key for r in rows if r.kind == kind):
        found = sf.pick(_chain(rows, kind, key), day, confirmed=confirmed)
        if found is not None:
            out[key] = found.value
    return out


def context(db: Session, person: UserProfile, rows: list[StaffFact]) -> sf.Context:
    """Was eine neue Angabe von der Person wissen muss – **Gemeldetes zählt mit** (eine Person, die
    ihre Ehe meldet, kann gleich den Ehegatten melden)."""
    return sf.Context(
        today=clock.today(), born=person.date_of_birth,
        known=lambda kind, key, day: (lambda r: r.value if r is not None else None)(
            sf.pick(_chain(rows, kind, key), day, confirmed=False)),
        keys=lambda kind: _keys(rows, kind, clock.today(), False),
        residence_canton=residence(db, person)[0])


# ─── Wer darf ────────────────────────────────────────────────────────────────────────

def may_see(actor: Optional[UserProfile], person: UserProfile) -> bool:
    """Die Personalangaben sieht nur die Person selbst und der Admin."""
    return policy.may(actor, "pay.see", person.object_id)


def require_see(actor: Optional[UserProfile], person: UserProfile) -> None:
    if not may_see(actor, person):
        raise Forbidden(policy.RULES["pay.see"].why)


def report_problem(db: Session, person: UserProfile, kind: str) -> Optional[str]:
    """►► **Darf die Person diese Angabe selbst melden?** ◄◄ Nur wer bei uns angestellt ist oder war
    (Personal, oder ein Vertrag der Zeiterfassung) – ein Kunde meldet nichts; nach dem Austritt nur
    noch das Lohnkonto. ``None`` = ja; zweite Form: ``write`` weist damit ab (403)."""
    from . import leaving, time_book
    if not policy.is_staff(person) and not time_book.load(db, person).contracts:
        return "Personalangaben meldet nur, wer bei uns angestellt ist oder war."
    if kind != "iban" and leaving.has_left(db, person):
        return ("Nach dem Austritt meldet die Person nur noch ihr Lohnkonto – alles andere trägt der "
                "Admin ein.")
    return None


# ─── Schreiben ───────────────────────────────────────────────────────────────────────

@dataclass
class Written:
    row: StaffFact
    warnings: list[str]


def _next_key(rows: list[StaffFact], kind: str) -> str:
    used = [int(r.key) for r in rows if r.kind == kind and r.key.isdigit()]
    return str(max(used, default=0) + 1)


def write(db: Session, actor: UserProfile, person: UserProfile, *, kind: str, value: Any,
          valid_from: Optional[date] = None, key: str = "",
          replaces_id: Optional[int] = None, correction: bool = False) -> Written:
    """►►► **Die EINE Schreibstelle der Personalangaben.** ◄◄◄ Sperren, prüfen, eine Zeile.
    ``correction``: die jüngste galt nie so (``domain/staff_facts.pick``), ohne Stichtag an ihrem;
    ``value=None``: gibt es (ab dem Stichtag, berichtigt: überhaupt) nicht. Committet nicht."""
    require_see(actor, person)
    k = sf.CATALOG.get(kind)
    if k is not None and k.by == sf.ADMIN:
        policy.require(actor, "pay.admin")
    locks.person(db, person.id)
    rows = rows_of(db, person.object_id)
    if k is not None and k.keyed and not key and kind == "child":
        key = _next_key(rows, kind)
    last = sf.head(_chain(rows, kind, key or ""))
    if (value is None or correction) and last is None:
        raise Invalid(f"«{k.label if k else kind}» gibt es noch nicht – berichtigt oder beendet "
                      f"wird nur eine Angabe, die schon da ist.",
                      field="correction" if correction else "value")
    if correction and valid_from is None:
        valid_from = last.valid_from
    value, day, warnings = sf.clean(kind, value, valid_from=valid_from, key=key or "",
                                    ctx=context(db, person, rows))
    from . import leaving
    if kind == "notice" and value:     # leer (``{}``) = zurückgenommen – nichts zu prüfen
        leaving.assert_notice(db, person, value, day, rows)
    if not policy.may(actor, "pay.admin"):
        why = report_problem(db, person, kind)
        if why is not None:
            raise Forbidden(why, field="kind")
    doc = _document_of(db, actor, person, kind, value)
    if replaces_id is not None and (last is None or last.id != replaces_id):
        raise Conflict(f"«{k.label}» wurde inzwischen geändert – bitte neu laden.",
                       code="stale", field="replaces_id")
    row = StaffFact(person_object_id=person.object_id, kind=kind, key=key or "", valid_from=day,
                    value=value, replaces_id=last.id if last else None, created_by=actor.id,
                    correction=correction,
                    confirmed_by=actor.id if policy.may(actor, "pay.admin") else None)
    point = db.begin_nested()
    try:
        db.add(row)
        db.flush()
    except IntegrityError:          # zwei gleichzeitig: die Kette verzweigt sich nie
        point.rollback()
        raise Conflict(f"«{k.label}» wurde gleichzeitig geändert – bitte neu laden.",
                       code="stale") from None
    point.commit()
    _file_document(db, actor, person, kind, key or "", doc)
    return Written(row, warnings)


#: Wo das Dokument einer Angabe steht (Pflichtfeld am Personendatensatz).
def document_part(kind: str, key: str) -> str:
    return f"staff:{kind}" + (f"-{key}" if key else "")


def document_problem(db: Session, doc: Any, person: UserProfile) -> Optional[str]:
    """►► **Darf dieses Dokument zu den Personalangaben?** – nur eines, das noch an nichts anderem
    hängt als an dieser Person (sonst würde ein fremdes Dokument still privat). ◄◄ Zweite Form:
    ``fields`` (``staff.*``) und ``write`` weisen damit ab."""
    from . import documents
    other = [r for r in documents.refs_of(db, [doc.id])[doc.id]
             if r.is_active and r.object_id != person.object_id]
    if other:
        return (f"Das Dokument {doc.object_id} hängt schon an «{other[0].object_id}» – zu den "
                f"Personalangaben gehört nur ein eigenes (neu ablegen).")
    return None


def lock(db: Session, doc: Any, person: UserProfile) -> None:
    """►► **Das Schloss eines Dokuments der Anstellung** – die Person (und wer es anlegte; der
    Admin sieht ohnehin alles). ◄◄ So erbt der unterschriebene Scan es (``documents.replace``),
    der Name heisst «vertraulich», und eine Mail mit ihm erbt es auch."""
    from . import viewers
    doc.viewers = viewers.clean(db, list(doc.viewers or []) + [person.object_id],
                                viewers.creator_of(db, doc.created_by))


def _document_of(db: Session, actor: UserProfile, person: UserProfile, kind: str,
                 value: dict) -> Optional[Any]:
    """Das Dokument, das eine Angabe nennt (Ausweis, Verfügung) – geprüft, bevor etwas entsteht."""
    number = value.get("document_id")
    if kind not in sf.DOCUMENT_FIELDS or not number:
        return None
    from . import documents
    doc = documents.readable(db, number, actor)
    why = document_problem(db, doc, person)
    if why is not None:
        raise Invalid(why, field="value.document_id")
    return doc


def _file_document(db: Session, actor: UserProfile, person: UserProfile, kind: str, key: str,
                   doc: Optional[Any]) -> None:
    """Nennt die Angabe ihr Dokument, steht es im Pflichtfeld – mit Schloss (``fields._staff``)."""
    if doc is None:
        return
    from . import fields
    fields.apply(db, actor=actor, doc=doc, object_id=person.object_id,
                 part=document_part(kind, key), field=sf.DOCUMENT_FIELDS[kind])


def confirm(db: Session, actor: UserProfile, person: UserProfile, fact_id: int) -> Written:
    """►► **Bestätigen** – der Admin schreibt die Meldung neu, wie sie ist. ◄◄ Nur die jüngste
    Zeile ihrer Kette, und nur, solange sie gemeldet ist."""
    policy.require(actor, "pay.admin")
    row = db.get(StaffFact, fact_id)
    if row is None or row.person_object_id != person.object_id:
        raise NotFound(f"Die Angabe «{fact_id}» gibt es bei «{person.display_name}» nicht.")
    if row.confirmed_by is not None:
        raise Conflict("Diese Angabe ist schon bestätigt.", code="confirmed")
    return write(db, actor, person, kind=row.kind, value=row.value or None,
                 valid_from=row.valid_from, key=row.key, replaces_id=row.id,
                 correction=row.correction)


# ─── Was fehlt ───────────────────────────────────────────────────────────────────────

def known(rows: list[StaffFact], kind: str, day: date) -> Optional[dict]:
    """Was die Person angegeben hat (gemeldet oder bestätigt) – für «was fehlt noch»."""
    found = sf.pick(_chain(rows, kind), day, confirmed=False)
    return found.value if found is not None else None


def qst_liable(rows: list[StaffFact], day: date, *, confirmed: bool = True) -> Optional[bool]:
    """Quellensteuer-pflichtig am Tag – ``None``, solange die Staatsangehörigkeit fehlt."""
    def get(kind: str) -> Optional[dict]:
        found = sf.pick(_chain(rows, kind), day, confirmed=confirmed)
        return found.value if found is not None else None
    nationality = get("nationality")
    if nationality is None:
        return None
    return pr.qst_liable(nationality=nationality, permit=get("permit"),
                         civil_status=get("civil_status"), spouse=get("spouse"))


def bvg_rows(book, rows: list[StaffFact], day: date) -> list[StaffFact]:
    """►► **Die Angaben zur Pensionskasse der Anstellung am Tag ``day``** ◄◄ – eine von vor dem letzten Austritt gilt nach
    einem Wiedereintritt nicht mehr: die Kasse meldet neu an und nennt einen neuen Betrag."""
    left = max((e for e in book.ends if e < day), default=None)
    return [r for r in rows if r.kind == "bvg" and (left is None or r.valid_from > left)]


def pk_open(person: UserProfile, contract, rows: list[StaffFact], today: date, book) -> bool:
    """►► **Bei der Pensionskasse anmelden und Betrag eintragen?** – der Jahreslohn liegt über der Eintrittsschwelle
    (BVG Art. 2, 7), die Person ist im Alter der Beitragspflicht, und es gibt für diese Anstellung noch keine bestätigte
    Angabe. ◄◄ Auch 0 ist eine Angabe: die Kasse nahm die Person nicht auf."""
    from ..domain import payroll_federal
    day = max(today, contract.valid_from)
    fed = payroll_federal.YEARS.get(day.year)
    if fed is None or any(r.value and r.confirmed_by is not None for r in bvg_rows(book, rows, day)):
        return False
    yearly = Decimal(contract.monthly_wage) * (13 if contract.thirteenth else 12)
    if person.date_of_birth is None or yearly < fed.bvg_entry_threshold_year:
        return False
    month = day.replace(day=1)
    sex = (value_at(rows, "sex", day) or {}).get("sex")
    return month >= pr.ahv_start(person.date_of_birth) and not pr.retired(month, person.date_of_birth, sex)


def missing(db: Session, person: UserProfile, rows: Optional[list[StaffFact]] = None,
            day: Optional[date] = None) -> list[dict]:
    """►► **Welche Pflichtangaben fehlen** (Soll §0.1) – nur bei einer Anstellung mit Lohn. ◄◄
    Gemeldetes fehlt nicht mehr (es wartet auf die Bestätigung, eine Aufgabe des Admins). Je
    Eintrag ``key`` («staff.<Art>»), ``label``, ``section``, ``by`` (wer es einträgt)."""
    from . import time_book
    day = day or clock.today()
    if time_book.wage_contract(time_book.load(db, person), day) is None:
        return []
    rows = rows_of(db, person.object_id) if rows is None else rows
    wanted = list(sf.REQUIRED)
    nationality = known(rows, "nationality", day)
    if nationality is not None and not pr.is_swiss(nationality):
        wanted.append("permit")
    if qst_liable(rows, day, confirmed=False):
        wanted += list(sf.REQUIRED_QST)
        if (known(rows, "civil_status", day) or {}).get("status") in pr.MARRIED:
            wanted.append("spouse")
    out = [{"key": f"staff.{k}", "label": sf.CATALOG[k].label, "section": SECTION,
            "by": sf.CATALOG[k].by} for k in wanted if known(rows, k, day) is None]
    if person.date_of_birth is None:
        out.insert(0, {"key": "date_of_birth", "label": "Geburtsdatum", "section": SECTION,
                       "by": sf.PERSON})
    return out


def residence(db: Session, person: UserProfile) -> tuple[Optional[str], Optional[str]]:
    """Der Wohnkanton (Soll §D) – aus der privaten Standardanschrift."""
    return pr.canton_of(address_book.default(db, person.id, "delivery", address_book.PRIVATE))


def pending(db: Session) -> list[StaffFact]:
    """Gemeldete Angaben, die auf die Bestätigung warten (die jüngste ihrer Kette)."""
    rows = db.query(StaffFact).order_by(StaffFact.id).all()
    gone = {r.replaces_id for r in rows if r.replaces_id}
    return [r for r in rows if r.id not in gone and r.confirmed_by is None]


def names(db: Session, rows: list[StaffFact]) -> dict[int, str]:
    return people.names(db, {r.created_by for r in rows if r.created_by}
                        | {r.confirmed_by for r in rows if r.confirmed_by})


# ─── Die Ansicht ─────────────────────────────────────────────────────────────────────

def view(db: Session, actor: UserProfile, person: UserProfile,
         warnings: Optional[list[str]] = None) -> dict:
    """►► **Die Personalangaben einer Person**, wie die Oberfläche (und die KI als die Person)
    sie liest: je Kette alle Zeilen, was fehlt, Quellensteuer und Wohnkanton. ◄◄"""
    require_see(actor, person)
    rows = rows_of(db, person.object_id)
    today = clock.today()
    gone = {r.replaces_id for r in rows if r.replaces_id}
    force = {id(at(db, person.object_id, r.kind, today, r.key, rows=rows))
             for r in rows}
    who = names(db, rows)
    facts = [{
        "id": r.id, "kind": r.kind, "label": sf.CATALOG[r.kind].label, "key": r.key,
        "valid_from": r.valid_from, "value": r.value or None, "confirmed": r.confirmed_by is not None,
        "confirmed_by": who.get(r.confirmed_by), "created_by": who.get(r.created_by),
        "created_at": r.created_at, "current": r.id not in gone, "in_force": id(r) in force,
        "correction": r.correction,
    } for r in sorted(rows, key=lambda r: r.id, reverse=True) if r.kind in sf.CATALOG]
    canton, why = residence(db, person)
    return {"person_object_id": person.object_id, "facts": facts,
            "missing": missing(db, person, rows), "qst_liable": qst_liable(rows, today),
            "canton": canton, "canton_problem": why,
            "may_admin": policy.may(actor, "pay.admin"), "warnings": warnings or []}


# ─── Der Arbeitsvertrag einer Anstellung ───────────────────────────────────────────────

#: Das Pflichtfeld des Arbeitsvertrags an der Person (Teil ``staff:<Vertrag>``).
CONTRACT_FIELD = "staff.contract"


@dataclass(frozen=True)
class Paper:
    """Der Arbeitsvertrag eines Vertrags: das Papier im Feld und – wenn unterschrieben – der Scan,
    der es abgelöst hat."""
    document: int
    signed: Optional[int] = None


def contract_papers(db: Session, person_object_id: int, contract_ids) -> dict[int, Paper]:
    """►►► **Ist der Arbeitsvertrag unterschrieben?** – EINE Regel für die Anstellung
    (``ContractOut.contract_document`` · ``contract_signed``) und die Aufgabe ``pay-contract``. ◄◄◄

    Je Vertrag das jüngste Papier im Feld ``staff.contract`` (Teil ``staff:<Id>``); unterschrieben
    ist es erst, wenn der von Hand gezeichnete Scan es abgelöst hat (``documents.replace`` – das
    Papier hängt dann am Scan, ``documents.hanging_at``). Die Unterschrift im ERP allein genügt
    nicht (Schriftform). Ein Vertrag ohne Papier fehlt in der Antwort."""
    from ..models import Document, DocumentRef
    from . import documents
    parts = {f"staff:{i}": i for i in contract_ids}
    if not parts:
        return {}
    refs = (db.query(DocumentRef.part, DocumentRef.document_id, Document.object_id)
            .join(Document, Document.id == DocumentRef.document_id)
            .filter(DocumentRef.object_id == person_object_id, DocumentRef.field == CONTRACT_FIELD,
                    DocumentRef.is_active.is_(True), DocumentRef.part.in_(parts),
                    Document.deleted_at.is_(None))
            .order_by(DocumentRef.id).all())
    at = documents.hanging_at(db, [d for _, d, _ in refs])
    out: dict[int, Paper] = {}
    for part, doc_id, nr in refs:            # das jüngste zuletzt; ein unterschriebenes bleibt
        cid = parts[part]
        if out.get(cid) is not None and out[cid].signed is not None and at.get(doc_id) is None:
            continue
        out[cid] = Paper(document=nr, signed=at.get(doc_id))
    return out
