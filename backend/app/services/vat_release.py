"""►►► **Die MWST-Abrechnung freigeben – EINE Stelle** (Buchhaltung 1b). ◄◄◄

Freigeben heisst: die Zahlen des Quartals stehen fest (``vat_releases``, append-only), die Datei für die ESTV liegt als Dokument
an der Gesellschaft (Feld ``vat.return``, eingefroren, nur der Admin), und **die Bücher sind bis zum Ende des Quartals zu**
(``services/periods``) – was danach kommt, steht im nächsten Quartal, nie still im alten.

Hochladen und einreichen tut ein Mensch im Portal der ESTV; «Eingereicht» hält den Tag fest (Ereignis ``vat.submitted``).

**Rechnet das Quartal später anders** (ein Eintrag von Hand, die MWST-Nummer), sagt es die Ansicht, und man gibt neu frei. War die
vorige Fassung schon eingereicht, ist die neue eine **Korrekturabrechnung**: sie ersetzt sie bei der ESTV ganz, mit allen
Zahlen (eCH-0217 Ziff. 3.1).

Nur der Admin (``policy`` «costs»).
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Iterable, Optional

from sqlalchemy import any_, func
from sqlalchemy.orm import Session, aliased

from ..core import clock, locks
from ..domain import money, policy, task_order, vat_file
from ..domain import vat_return as vr
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import BankExplanation, BankLine, CompanySettings, Document, Log, MoneyEvent, ObjectRef, UserProfile, VatRelease
from . import address, documents, journal, log, payroll, periods, sites, tasks, vat_returns

FIELD = "vat.return"
#: Der Abschnitt an der Gesellschaft (``data-todo``).
SECTION = "mwst"
SUBMITTED = "vat.submitted"


def _word(first: date) -> str:
    q = vr.quarter_of(first)
    return f"{q[5:]} {q[:4]}"


def end_of(first: date) -> date:
    """Der letzte Tag des Quartals."""
    return vr.next_start(first) - timedelta(days=1)


# ─── Lesen ──────────────────────────────────────────────────────────────────────────────────────────

def releases(db: Session, company: int, first: date) -> list[VatRelease]:
    """Die Freigaben dieses Quartals, die älteste zuerst – die letzte gilt."""
    return db.query(VatRelease).filter(VatRelease.company_object_id == company, VatRelease.quarter == first).order_by(
        VatRelease.n).all()


def submitted(db: Session, *companies: int) -> dict[int, str]:
    """Freigabe → der Tag, an dem sie eingereicht wurde."""
    rows = db.query(Log.payload).filter(Log.event == SUBMITTED, Log.object_id.in_(companies)).order_by(Log.id)
    return {p["release"]: p["day"] for (p,) in rows}


def release_problem(q: vat_returns.Quarter, done: list[VatRelease]) -> Optional[tuple[str, str]]:
    """►► **Warum sich dieses Quartal nicht freigeben lässt** – (Kennung, Satz) oder ``None``. ◄◄"""
    if end_of(q.first) >= clock.today():
        return "early", f"Das Quartal läuft noch – freigeben geht ab dem {clock.day(vr.next_start(q.first))}."
    if done and done[-1].checksum == q.checksum:
        return "released", f"Die MWST {_word(q.first)} ist mit genau diesen Zahlen schon freigegeben."
    why = vat_file.number_problem(q.company.vat_number) or vat_file.name_problem(sites.legal_name(q.company))
    if why:
        return "halt", why
    if vat_returns.too_far(q.result):
        return "halt", (f"Papiere und Formular liegen CHF {abs(q.result.difference):.2f} auseinander – das ist mehr als "
                        f"Runden und muss zuerst geklärt sein.")
    return None


def state(db: Session, q: vat_returns.Quarter) -> dict[str, Any]:
    """Was die Ansicht über die Freigabe sagt: die Fassungen, ob sich seither etwas geändert hat, und was als Nächstes geht."""
    nr = q.company.object_id
    done, days = releases(db, nr, q.first), submitted(db, nr)
    docs = {d.id: d for d in db.query(Document).filter(Document.id.in_([r.document_id for r in done]))} if done else {}
    urls = documents.file_urls(db, docs.values())
    problem = release_problem(q, done)
    closed = periods.closed_until(db, nr)
    return {"checksum": q.checksum, "problem": problem[1] if problem else None,
            "changed": bool(done) and done[-1].checksum != q.checksum,
            "correction": any(r.id in days for r in done), "to_pay": unpaid(db, [nr])[nr].get(q.first),
            "closes": None if closed is not None and closed >= end_of(q.first) else end_of(q.first),
            "releases": [{"id": r.id, "n": r.n, "correction": r.correction, "payable": r.payable,
                          "day": clock.local_day(r.created_at), "document": docs[r.document_id].object_id, "url": urls[r.document_id], "filename": docs[r.document_id].filename,
                          "submitted": days.get(r.id)} for r in reversed(done)]}


# ─── Freigeben ──────────────────────────────────────────────────────────────────────────────────────

def release(db: Session, actor: UserProfile, object_id: int, quarter: str, checksum: str) -> VatRelease:
    """►►► **Ein Quartal freigeben**: Bücher zu, Zahlen fest, Datei abgelegt – ganz oder gar nicht. ◄◄◄ Unter der Sperre des
    Journals: zwischen dem Rechnen und dem Schliessen kommt kein Geldereignis dazu. Freigegeben wird genau, was die Ansicht
    zeigte (``checksum``, sonst 409 ``stale``)."""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id)
    nr, first = company.object_id, vat_returns.start_of(quarter)
    locks.xact(db, locks.JOURNAL, nr)
    q = vat_returns.compute(db, company, first)
    done = releases(db, nr, first)
    if q.checksum != checksum:
        raise Conflict(f"Die MWST {_word(first)} hat sich inzwischen geändert – bitte neu laden und noch einmal prüfen.",
                       code="stale", field="checksum")
    problem = release_problem(q, done)
    if problem:
        raise Conflict(problem[1], code=problem[0])
    # Vor dem Schliessen: die Umbuchung der Steuer auf die Schuld gehört noch in das Quartal (Buchhaltung 3a).
    event = journal.event(db, actor, nr, money.VAT_RELEASE, end_of(first))
    closed = periods.closed_until(db, nr)
    if closed is None or closed < end_of(first):
        periods.close(db, actor, nr, end_of(first), bank=False)
    n = len(done) + 1
    days = submitted(db, nr)
    correction = any(r.id in days for r in done)
    doc = _file(db, actor, q, n, correction)
    row = VatRelease(company_object_id=nr, quarter=first, n=n, correction=correction, payable=q.result.payable,
                     data=_frozen_data(db, q), checksum=q.checksum, document_id=doc.id, money_event_id=event.id,
                     created_by=actor.id)
    db.add(row)
    db.flush()
    log.event(db, "vat.released", nr, {"quarter": vr.quarter_of(first), "n": n, "correction": correction,
                                       "document": doc.object_id})
    from . import ledger_close
    ledger_close.post_due(db, actor, company)
    return row


def _frozen_data(db: Session, q: vat_returns.Quarter) -> dict[str, Any]:
    """Die Ziffern mit ihren Papieren, wie freigegeben – und welche Einträge von Hand darin sind."""
    from fastapi.encoders import jsonable_encoder
    return {"lines": jsonable_encoder(q.lines, custom_encoder={vr.D: str}),
            "entries": [e.id for e in vat_returns.entries(db, q.company.object_id, q.first)]}


def _file(db: Session, actor: UserProfile, q: vat_returns.Quarter, n: int, correction: bool) -> Document:
    """Die Datei für die ESTV als Dokument der Gesellschaft – nur der Admin sieht sie."""
    nr, quarter = q.company.object_id, vr.quarter_of(q.first)
    reference = f"MWST-{quarter}-{nr}-{n}"
    raw = vat_file.build(q.result, vat_file.Head(q.company.vat_number or "", sites.legal_name(q.company), q.first,
                                                 correction, reference, clock.utcnow()))
    name = f"MWST {_word(q.first)}" + (f" ({n})" if n > 1 else "") + (" Korrektur" if correction else "")
    doc, _ = documents.file(db, raw=raw, filename=f"{reference}.xml", mime="application/xml", art="MWST-Abrechnung",
                            name=name, source="vat", refs=[], actor=actor, viewers=[],
                            facts={"quarter": quarter, "reference": reference})
    payroll.admin_only(db, doc)
    documents.set_field(db, document_object_id=doc.object_id, object_id=nr, part=f"vat:{quarter}-{n}", field=FIELD)
    return doc


def _frozen(db: Session, doc: Document) -> Optional[str]:
    """Die Datei einer Freigabe wird nie abgelöst und nie gelöscht."""
    row = db.query(VatRelease.quarter).filter(VatRelease.document_id == doc.id).first()
    return f"Diese Datei gehört zur freigegebenen MWST {_word(row[0])} – sie bleibt, wie sie ist." if row else None


documents.FROZEN.append(_frozen)


# ─── Eingereicht ────────────────────────────────────────────────────────────────────────────────────

def one(db: Session, actor: UserProfile, object_id: int, release_id: int) -> tuple[CompanySettings, VatRelease]:
    """Eine Freigabe dieser Gesellschaft – nur für den Admin."""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id)
    row = db.query(VatRelease).filter(VatRelease.id == release_id,
                                      VatRelease.company_object_id == company.object_id).one_or_none()
    if row is None:
        raise NotFound(f"Die Freigabe «{release_id}» gibt es in der MWST dieser Gesellschaft nicht.")
    return company, row


def submit(db: Session, actor: UserProfile, object_id: int, release_id: int, day: date) -> VatRelease:
    """►► **Eingereicht** – an diesem Tag im Portal der ESTV; nur die letzte Freigabe, genau einmal. ◄◄"""
    company, row = one(db, actor, object_id, release_id)
    nr = company.object_id
    locks.xact(db, locks.JOURNAL, nr)
    if row.id in submitted(db, nr):
        raise Conflict(f"Die MWST {_word(row.quarter)} ist schon als eingereicht vermerkt.", code="submitted")
    if releases(db, nr, row.quarter)[-1].id != row.id:
        raise Conflict("Es gibt eine neuere Freigabe – eingereicht wird die letzte.", code="replaced")
    released = clock.local_day(row.created_at)
    if not released <= day <= clock.today():
        raise Invalid(f"Der Tag liegt zwischen der Freigabe ({clock.day(released)}) und heute.", field="day")
    log.event(db, SUBMITTED, nr, {"quarter": vr.quarter_of(row.quarter), "release": row.id, "day": day.isoformat()})
    return row


# ─── Die Aufgabe ────────────────────────────────────────────────────────────────────────────────────

def open_quarters(db: Session, companies: Iterable[CompanySettings]) -> dict[int, list[date]]:
    """►► **Die vergangenen Quartale, die noch einzureichen sind** ◄◄ – je Gesellschaft das älteste zuerst, ab dem, in dem es sie
    gibt. Offen ist ein Quartal bis «Eingereicht», und wieder, wenn seither von Hand etwas dazukam. Eine feste Zahl Abfragen, gleich
    wie viele Gesellschaften und Quartale (die Aufgaben fragen bei jedem Laden)."""
    firms = {c.object_id: c for c in companies}
    last: dict[tuple[int, date], tuple[int, list[int]]] = {}
    for nr, first, rid, ids in db.query(VatRelease.company_object_id, VatRelease.quarter, VatRelease.id,
                                        VatRelease.data["entries"]).filter(
            VatRelease.company_object_id.in_(firms)).order_by(VatRelease.n):
        last[nr, first] = (rid, ids)
    days = submitted(db, *firms)
    by_hand = vat_returns.active_entries(db, firms)
    booked = {(nr, vr.quarter_start(vr.quarter_of(period))) for nr, period in db.query(
        MoneyEvent.company_object_id, MoneyEvent.period).filter(MoneyEvent.company_object_id.in_(firms)).distinct()}
    born = dict(db.query(ObjectRef.object_id, ObjectRef.created_at).filter(ObjectRef.object_id.in_(firms)).all())

    def is_open(nr: int, first: date) -> bool:
        if (nr, first) in last:
            rid, ids = last[nr, first]
            return rid not in days or ids != [e.id for e in by_hand.get((nr, first), [])]
        return bool((firms[nr].vat_number or "").strip()) or (nr, first) in booked

    out: dict[int, list[date]] = {}
    for nr in firms:
        first = vat_returns.FIRST
        if nr in born:
            first = max(first, vr.quarter_start(vr.quarter_of(clock.local_day(born[nr]))))
        out[nr] = []
        while vr.next_start(first) <= clock.today():
            if is_open(nr, first):
                out[nr].append(first)
            first = vr.next_start(first)
    return out


def unpaid(db: Session, companies: Iterable[int]) -> dict[int, dict[date, Decimal]]:
    """►► **Eingereicht, aber noch nicht bezahlt** ◄◄ – je Gesellschaft die Quartale mit dem Betrag, der noch fehlt. Bezahlt ist, was an
    Bankzeilen «MWST bezahlt oder erhalten» heisst; es deckt die Quartale der Reihe nach, ein Guthaben zählt mit. Unter CHF 1 ist nichts offen."""
    out: dict[int, dict[date, Decimal]] = {nr: {} for nr in companies}
    days = submitted(db, *out)
    owed: dict[int, dict[date, Decimal]] = {nr: {} for nr in out}
    for nr, first, rid, payable in db.query(VatRelease.company_object_id, VatRelease.quarter, VatRelease.id, VatRelease.payable).filter(
            VatRelease.company_object_id.in_(out)).order_by(VatRelease.quarter, VatRelease.n):
        if rid in days:
            owed[nr][first] = payable
    if not any(owed.values()):
        return out
    undone = aliased(BankExplanation)
    paid = dict(db.query(BankExplanation.company_object_id, func.sum(-BankLine.amount * func.coalesce(MoneyEvent.rate, 1))).join(
        BankLine, BankLine.id == any_(BankExplanation.line_ids)).outerjoin(
        MoneyEvent, MoneyEvent.id == BankExplanation.money_event_id).outerjoin(undone, undone.undoes_id == BankExplanation.id).filter(
        BankExplanation.company_object_id.in_(out), BankExplanation.word == "vat", BankExplanation.undoes_id.is_(None),
        undone.id.is_(None)).group_by(BankExplanation.company_object_id).all())
    for nr, quarters in owed.items():
        left = -paid.get(nr, Decimal(0))
        for first, payable in quarters.items():
            left += payable
            if (missing := min(left, payable)) >= 1:
                out[nr][first] = missing.quantize(Decimal("0.01"))
    return out


def _tasks(db: Session) -> list[tasks.Task]:
    """►► **«MWST einreichen»** – ab dem ersten Tag nach dem Quartal bis «Eingereicht»; danach **«MWST bezahlen»** bis zur Bankzeile. ◄◄
    Beide fällig mit der Frist der ESTV; nur der Admin, ohne Betrag. Nur Gesellschaften in der Schweiz und in Liechtenstein."""
    if vr.next_start(vat_returns.FIRST) > clock.today():
        return []
    firms = [c for c in sites.selectable_companies(db) if address.iso2(c.country) in ("CH", "LI")]
    todo = [_task(f"vat-return:{nr}:", nr, first) for nr, quarters in open_quarters(db, firms).items() for first in quarters]
    return todo + [_task(f"vat-pay:{nr}:", nr, first) for nr, quarters in unpaid(db, [c.object_id for c in firms]).items()
                   for first in quarters]


def _task(key: str, nr: int, first: date) -> tasks.Task:
    return tasks.Task(key=f"{key}{vr.quarter_of(first)}", object_id=nr, part=SECTION, since=tasks.start_of(vr.next_start(first)),
                      competence=None, rule="costs", timing=task_order.deadline(vr.due_day(first)))


tasks.source(lambda db, staff, now: _tasks(db))
