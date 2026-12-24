"""►►► **Die MWST-Abrechnung einer Gesellschaft – EINE Stelle** (Buchhaltung 1a; gerechnet rein in ``domain/vat_return``). ◄◄◄

Hier wird nur zusammengetragen: die Geldereignisse der Belege, die Spesenquittungen, der Privatanteil Geschäftsauto aus den
Lohnabrechnungen und was von Hand dazukommt (``vat_entries``). **Nichts davon wird als Ergebnis gespeichert** –
freigegeben und eingefroren wird in ``services/vat_release``.

**Welches Quartal zählt, sagt die Buchungsperiode** (``money_events.period``): was nach «abgeschlossen bis» für ein altes
Quartal kommt, steht im nächsten offenen, mit einem Hinweis. Darum ändert auch eine spätere Rücknahme (eine Spesenzeile,
eine neu freigegebene Abrechnung) nie das alte Quartal: sie steht mit Minus dort, wo sie geschah.

Nur der Admin (``policy`` «costs»).
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session, aliased

from ..core import clock
from ..domain import cost_kinds, money, policy, uid, words
from ..domain import vat_return as vr
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import (CompanySettings, Document, MoneyEvent, MoneyLine, Order, PayLine, UserProfile, VatEntry, Voucher, WageSlip)
from . import bank_explain, documents, expenses, objects, payroll_time, place, record_labels, sites

#: Die erste Abrechnung: die Gesellschaft arbeitet ab dem 1.1.2027.
FIRST = vr.LIABLE_FROM
#: Die Lohnart des Privatanteils (``domain/payroll.WAGE_KINDS``).
CAR = "benefit_car"


@dataclass(frozen=True)
class Source:
    """Woher ein Posten kommt: was, welcher Tag, welcher Datensatz öffnet sich."""

    word: str
    day: date
    object_id: Optional[int] = None
    entry_id: Optional[int] = None


Found = list[tuple[vr.Item, Source]]


# ─── Zusammentragen ─────────────────────────────────────────────────────────────────────────────────

def _within(column, first: date):
    return (column >= first) & (column < vr.next_start(first))


def _vouchers(db: Session, company: int, first: date) -> list[Voucher]:
    """Die Belege mit einem Geldereignis in diesem Quartal – gerechnet wird je Beleg seine ganze Geschichte (eine
    Vorauszahlung von früher zählt an der Rechnung von heute)."""
    touched = db.query(MoneyEvent.voucher_id).filter(
        MoneyEvent.company_object_id == company, MoneyEvent.voucher_id.isnot(None), _within(MoneyEvent.period, first))
    return db.query(Voucher).filter(Voucher.id.in_(touched)).order_by(Voucher.id).all()


def event_of(e: MoneyEvent, rows: list[MoneyLine], original: Optional[MoneyEvent]) -> vr.Event:
    """Das Geldereignis für die Rechnung – eine Gegenbuchung unter der Art ihres Originals."""
    of = original or e
    prepaid = (of.kind == money.PAYMENT and of.document_id is not None
               or of.kind == money.REFUND and of.credits_id is not None)
    return vr.Event(e.id, of.kind, e.period, tuple(vr.Row(r.tax_code, r.rate, r.net_chf, r.tax_chf) for r in rows), prepaid,
                    sum((r.net + r.tax for r in rows), Decimal(0)), e.credits_id if of.kind == money.CREDIT else None)


def _late(e: MoneyEvent) -> str:
    """Ein Beleg aus einem früheren Quartal, gebucht erst in diesem (R66)."""
    return f"Beleg vom {clock.day(e.doc_date)}" if vr.quarter_of(e.doc_date) != vr.quarter_of(e.period) else ""


def _of_vouchers(db: Session, company: int, first: date) -> Found:
    vouchers = _vouchers(db, company, first)
    ids = [v.id for v in vouchers]
    events: dict[int, list[MoneyEvent]] = defaultdict(list)
    for e in db.query(MoneyEvent).filter(MoneyEvent.voucher_id.in_(ids)).order_by(MoneyEvent.id) if ids else []:
        events[e.voucher_id].append(e)
    by_id = {e.id: e for es in events.values() for e in es}
    lines: dict[int, list[MoneyLine]] = defaultdict(list)
    for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id.in_(by_id)).order_by(MoneyLine.id) if by_id else []:
        lines[ln.money_event_id].append(ln)
    sources = sources_of(db, vouchers, by_id)
    out: Found = []
    for v in vouchers:
        found = [event_of(e, lines[e.id], by_id.get(e.reverses_id)) for e in events[v.id]]
        items = vr.sale(found) if v.direction == "in" else vr.purchase(found, v.cost_kind)
        for i in items:
            if first <= i.period < vr.next_start(first):
                late = _late(by_id[i.source])
                out.append((replace(i, note=words.joined([i.note, late])), sources[i.source]))
    return out


def sources_of(db: Session, vouchers: list[Voucher], events: dict[int, MoneyEvent]) -> dict[int, Source]:
    """Je Geldereignis: sein Papier, sonst der Ort seines Belegs (Auftrag oder Gesellschaft)."""
    papers = {e.document_id for e in events.values() if e.document_id}
    docs = {d.id: d for d in db.query(Document).filter(Document.id.in_(papers))} if papers else {}
    held = {v.order_id for v in vouchers if v.order_id}
    orders = dict(db.query(Order.id, Order.object_id).filter(Order.id.in_(held)).all()) if held else {}
    places = {v.id: orders.get(v.order_id, v.company_object_id) for v in vouchers}
    parties = record_labels.labels(db, {v.party_object_id for v in vouchers})
    names = {v.id: parties[v.party_object_id].name if v.party_object_id in parties else "" for v in vouchers}
    out = {}
    for e in events.values():
        doc = docs.get(e.document_id)
        word = "Gegenbuchung" if e.reverses_id else doc.art if doc is not None else money.EVENT_WORDS.get(e.kind, e.kind)
        out[e.id] = Source(words.joined([word, e.supplier_number, names.get(e.voucher_id)]), e.doc_date,
                           doc.object_id if doc is not None and doc.deleted_at is None else places.get(e.voucher_id))
    return out


def _of_expenses(db: Session, company: int, first: date) -> Found:
    """►► **Die MWST der bestätigten Spesenquittungen** (Ziffer 405) – mit dem Geldereignis der Bestätigung; eine
    zurückgenommene Zeile steht mit Minus in der Periode ihrer Gegenbuchung. ◄◄"""
    gone = aliased(MoneyEvent)
    rows = (db.query(MoneyEvent, PayLine, gone, Document.object_id)
            .join(PayLine, (PayLine.document_id == MoneyEvent.document_id) & (PayLine.booking_no == MoneyEvent.booking_no)
                  & (PayLine.art == "expenses"))
            .join(Document, Document.id == MoneyEvent.document_id)
            .outerjoin(gone, gone.reverses_id == MoneyEvent.id)
            .filter(MoneyEvent.company_object_id == company, MoneyEvent.kind == "expenses", PayLine.vat.isnot(None), PayLine.voids_id.is_(None))
            .order_by(MoneyEvent.id).all())
    out: Found = []
    for event, line, void, nr in rows:
        source = Source("Spesenquittung", event.doc_date, nr)
        items = [(event.period, line.vat, _late(event))]
        if void is not None:
            items.append((void.period, -line.vat, "zurückgenommen"))
        out += [(vr.Item("405", p, tax=t, source=event.id, note=n), source) for p, t, n in items
                if first <= p < vr.next_start(first)]
    return out


def _car(slip: WageSlip) -> Decimal:
    return sum((Decimal(ln["amount"]) for ln in slip.slip["earnings"] if ln["kind"] == CAR), Decimal(0))


def _of_cars(db: Session, company: int, first: date) -> Found:
    """►► **Privatanteil Geschäftsauto** – aus jeder freigegebenen Abrechnung; eine neue Fassung bringt nur die Differenz,
    in der Periode ihrer Freigabe. ◄◄"""
    rows = db.query(WageSlip, MoneyEvent).outerjoin(MoneyEvent, MoneyEvent.id == WageSlip.money_event_id).filter(
        WageSlip.company_object_id == company).order_by(WageSlip.id).all()
    before = {s.id: _car(s) for s, _ in rows}
    out: Found = []
    for slip, event in rows:
        amount = before[slip.id] - before.get(slip.replaces_id, Decimal(0))
        period = event.period if event is not None else slip.month
        if first <= period < vr.next_start(first):
            source = Source("Privatanteil Geschäftsauto", slip.month, slip.person_object_id)
            out += [(replace(i, note=""), source) for i in vr.benefit(amount, period, slip.id)]
    return out


def entries(db: Session, company: int, first: date) -> list[VatEntry]:
    """Die Einträge von Hand eines Quartals, die gelten."""
    return active_entries(db, [company]).get((company, first), [])


def active_entries(db: Session, companies: Iterable[int]) -> dict[tuple[int, date], list[VatEntry]]:
    """(Gesellschaft, Quartal) → ihre geltenden Einträge von Hand – ohne die zurückgenommenen; eine Abfrage für alle."""
    rows = db.query(VatEntry).filter(VatEntry.company_object_id.in_(list(companies))).order_by(VatEntry.id).all()
    gone = {r.voids_id for r in rows}
    out: dict[tuple[int, date], list[VatEntry]] = {}
    for r in rows:
        if r.voids_id is None and r.id not in gone:
            out.setdefault((r.company_object_id, r.quarter), []).append(r)
    return out


def _by_hand(db: Session, company: int, first: date) -> Found:
    rows = entries(db, company, first)
    docs = dict(db.query(Document.id, Document.object_id).filter(
        Document.id.in_([r.document_id for r in rows])).all()) if rows else {}
    return [(vr.Item(r.box, first, tax=r.amount, source=r.id),
             Source(r.reason, clock.local_day(r.created_at), docs.get(r.document_id), r.id)) for r in rows]


# ─── Was fehlt ──────────────────────────────────────────────────────────────────────────────────────

def _companies_of(db: Session, orders: set[int]) -> dict[int, set[int]]:
    """Auftrag → die Gesellschaften seiner Belege."""
    out: dict[int, set[int]] = defaultdict(set)
    for nr, company in db.query(Order.object_id, Voucher.company_object_id).join(
            Voucher, Voucher.order_id == Order.id).filter(Order.object_id.in_(orders)) if orders else []:
        out[nr].add(company)
    return out


def _missing(db: Session, company, first: date) -> list[dict[str, Any]]:
    """►►► **Was für dieses Quartal noch fehlt** – ungebuchte Lieferantenrechnungen und Einfuhren, offene Spesenquittungen,
    fehlende Ausfuhrnachweise, Bankzeilen ohne Erklärung (dahinter kann eine Rechnung mit MWST stecken), die MWST-Nummer. ◄◄◄ Nur ein Hinweis mit dem Weg dorthin; dieselben Quellen wie die Aufgaben."""
    end = vr.next_start(first)
    nr = company.object_id
    bills = [(word, r) for word, art in (("Lieferantenrechnung buchen", expenses.ART),
                                         ("Einfuhr buchen", expenses.IMPORT_ART))
             for r in expenses.unbooked(db, art=art) if clock.local_day(r["created_at"]) < end]
    proofs = [t for t in place.proof_tasks(db) if clock.local_day(t.since) < end]
    of = _companies_of(db, {r["home"] for _, r in bills} | {t.object_id for t in proofs})

    def ours(where: int) -> bool:
        if where in of:
            return nr in of[where]
        # Ein Auftrag ohne Beleg gehört noch keiner Gesellschaft: er steht beim Betreiber, nie nirgends.
        return where == nr or (sites.by_object_id(db, where) is None and sites.is_operator(db, company))
    out = [] if (company.vat_number or "").strip() else [
        {"word": "MWST-Nummer der Gesellschaft fehlt", "name": "", "object_id": nr, "day": None}]
    out += [{"word": word, "name": r["name"] or "", "object_id": r["doc"], "day": clock.local_day(r["created_at"])}
            for word, r in bills if ours(r["home"])]
    out += [{"word": "Spesenquittung bestätigen", "name": d.name or "", "object_id": person, "day": clock.local_day(d.created_at)}
            for person, d in payroll_time.open_expenses(db, nr) if clock.local_day(d.created_at) < end]
    left = [r["booked_on"] for r in bank_explain.open_lines(db, nr) if r["booked_on"] < end]
    if left:
        out.append({"word": f"Bankzeilen ohne Erklärung: {len(left)}", "name": "", "object_id": nr, "day": left[0]})
    return out + [{"word": "Ausfuhrnachweis fehlt", "name": f"Auftrag {objects.obj_nr(t.object_id)}",
                   "object_id": t.object_id, "day": clock.local_day(t.since)} for t in proofs if ours(t.object_id)]


def _early(db: Session, company: int, first: date) -> list[dict[str, Any]]:
    """►► **Geld vor der Rechnung, aber erst danach eingelesen** ◄◄ – bezahlt in einem früheren Quartal als die erste Rechnung dieses
    Belegs. Die Steuer entsteht mit der Vorauszahlung (MWSTG 40 Abs. 1 Bst. c); hier zählt sie erst mit der Rechnung. Nur ein Hinweis."""
    vouchers = {v.id: v for v in _vouchers(db, company, first) if v.direction == "in"}
    rows = db.query(MoneyEvent).filter(MoneyEvent.voucher_id.in_(vouchers)).order_by(MoneyEvent.id).all() if vouchers else []
    gone = {e.reverses_id for e in rows}
    bills: dict[int, MoneyEvent] = {}
    for e in rows:
        if e.kind in money.INVOICE_KINDS and (e.voucher_id not in bills or e.doc_date < bills[e.voucher_id].doc_date):
            bills[e.voucher_id] = e
    found = [e for e in rows if e.kind == money.PAYMENT and e.document_id is None and e.id not in gone and e.voucher_id in bills
             and e.doc_date < first <= bills[e.voucher_id].period < vr.next_start(first)]
    sources = sources_of(db, list(vouchers.values()), {e.id: e for e in found}) if found else {}
    return [{"word": f"Zahlung vom {clock.day(e.doc_date)} vor der Rechnung vom {clock.day(bills[e.voucher_id].doc_date)}", "name": "",
             "object_id": sources[e.id].object_id, "day": None} for e in found]


# ─── Lesen ──────────────────────────────────────────────────────────────────────────────────────────

def _line(line: vr.Line, sources: dict[int, Source]) -> dict[str, Any]:
    box = vr.BOXES[line.box]
    return {"box": line.box, "word": box.word, "hint": box.hint or None, "net": line.net, "tax": line.tax,
            "rate": line.rate or None, "shows": vr.shows(line.box),
            "items": [{"word": s.word, "day": s.day, "object_id": s.object_id, "entry": s.entry_id, "net": i.net,
                       "tax": i.tax, "note": i.note or None} for i in line.items for s in (sources[id(i)],)]}


@dataclass(frozen=True)
class Quarter:
    """Ein gerechnetes Quartal: die Abrechnung und woher jeder Posten kommt."""

    company: CompanySettings
    first: date
    result: vr.Return
    lines: list[dict[str, Any]]
    checksum: str


def start_of(quarter: str) -> date:
    """Der erste Tag des Quartals – vor 2027 gibt es keine Abrechnung."""
    first = vr.quarter_start(quarter)
    if first < FIRST:
        raise Invalid(f"Die MWST-Abrechnung beginnt mit {vr.quarter_of(FIRST)}.", field="quarter")
    return first


def _checksum(company: CompanySettings, got: vr.Return, sources: dict[int, Source]) -> str:
    """►► **Woran man merkt, dass sich etwas geändert hat**: jede Ziffer mit ihren Posten und die MWST-Nummer – nicht die
    Namen, die daneben stehen. ◄◄"""
    items = sorted([i.box, i.period.isoformat(), str(i.net), str(i.tax), str(i.rate), str(i.source),
                    sources[id(i)].day.isoformat()] for ln in got.lines.values() for i in ln.items)
    raw = json.dumps({"uid": uid.normalize(company.vat_number), "payable": str(got.payable), "items": items},
                     separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def compute(db: Session, company: CompanySettings, first: date) -> Quarter:
    """►► **Ein Quartal rechnen** – für die Ansicht und für die Freigabe dieselbe Stelle. ◄◄"""
    nr = company.object_id
    found = [*_of_vouchers(db, nr, first), *_of_expenses(db, nr, first), *_of_cars(db, nr, first),
             *_by_hand(db, nr, first)]
    got = vr.result(i for i, _ in found)
    sources = {id(i): s for i, s in found}
    return Quarter(company, first, got, [_line(ln, sources) for ln in got.lines.values()],
                   _checksum(company, got, sources))


def view(db: Session, actor: UserProfile, object_id: int, quarter: Optional[str]) -> dict[str, Any]:
    """►►► **Ein Quartal**: jede Ziffer mit ihren Papieren, was zu bezahlen ist, bis wann, was noch fehlt – und was davon
    freigegeben und eingereicht ist (``vat_release.state``). ◄◄◄ Ohne Quartal das
    älteste, das noch einzureichen ist, sonst das laufende (vor 2027 das erste)."""
    from . import vat_release
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id)
    now = max(vr.quarter_start(vr.quarter_of(clock.today())), FIRST)
    first = start_of(quarter) if quarter else next(iter(vat_release.open_quarters(db, [company])[object_id]), now)
    q = compute(db, company, first)
    got = q.result
    return {"quarter": vr.quarter_of(first), "quarters": _quarters(max(now, first)), "due": vr.due_day(first),
            "provisional": vr.next_start(first) > clock.today(), "lines": q.lines, "payable": got.payable,
            "booked": got.booked, "difference": got.difference, "too_far": too_far(got),
            "missing": _missing(db, company, first), "early": _early(db, object_id, first), **vat_release.state(db, q)}


def too_far(got: vr.Return) -> bool:
    """Papiere und Formular liegen weiter auseinander, als Runden es erklärt."""
    return abs(got.difference) > vr.DIFFERENCE_MAX


def _quarters(last: date) -> list[str]:
    out, at = [], FIRST
    while at <= last:
        out.append(vr.quarter_of(at))
        at = vr.next_start(at)
    return out[::-1]


# ─── Von Hand ───────────────────────────────────────────────────────────────────────────────────────

def enter(db: Session, actor: UserProfile, object_id: int, *, quarter: str, box: str, amount: Decimal, reason: str,
          document: int, cost_kind: str) -> VatEntry:
    """►► **Einen Betrag in 410, 415 oder 420 eintragen** – mit Grund und dem Beleg, der ihn zeigt. ◄◄"""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id)
    first = start_of(quarter)
    vr.assert_hand(box, amount, reason)
    if cost_kind not in cost_kinds.KINDS:
        raise Invalid(f"«{cost_kind}» ist keine Kostenart.", field="cost_kind")
    cost_kinds.assert_vat(cost_kind)
    try:
        doc = documents.readable(db, document, actor)
    except NotFound as e:
        raise Invalid(str(e), field="document") from e
    if doc.deleted_at is not None:
        raise Invalid(f"Das Dokument {objects.obj_nr(document)} ist gelöscht.", field="document")
    row = VatEntry(company_object_id=company.object_id, quarter=first, box=box, amount=amount, reason=reason.strip(),
                   document_id=doc.id, cost_kind=cost_kind, created_by=actor.id)
    db.add(row)
    db.flush()
    return row


def void(db: Session, actor: UserProfile, object_id: int, entry_id: int, reason: str) -> VatEntry:
    """Einen Eintrag von Hand zurücknehmen – mit Grund, eine neue Zeile (append-only)."""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id)
    row = db.query(VatEntry).filter(VatEntry.id == entry_id, VatEntry.company_object_id == company.object_id,
                                    VatEntry.voids_id.is_(None)).with_for_update().one_or_none()
    if row is None:
        raise NotFound(f"Den Eintrag «{entry_id}» gibt es in der MWST dieser Gesellschaft nicht.")
    if db.query(VatEntry.id).filter(VatEntry.voids_id == row.id).first() is not None:
        raise Conflict("Dieser Eintrag ist schon zurückgenommen.", code="voided")
    vr.assert_hand(row.box, row.amount, reason)
    back = VatEntry(company_object_id=row.company_object_id, quarter=row.quarter, box=row.box, amount=row.amount,
                    reason=reason.strip(), voids_id=row.id, cost_kind=row.cost_kind, created_by=actor.id)
    db.add(back)
    db.flush()
    return back
