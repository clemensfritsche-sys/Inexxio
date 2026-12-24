"""►►► **Wie der Lohn gezeigt wird** – der Lauf eines Monats (Admin), die Abrechnungen einer
Person (sie selbst und der Admin) und die Lohnzahlungen der Gesellschaft. Nur Ableitungen;
geschrieben wird in ``services/payroll``. ◄◄◄

Der Zustand einer Abrechnung ist abgeleitet: **freigegeben** → **in Datei** (eine Zahlungsdatei
nennt sie) → **bezahlt** (``pay.paid`` zu dieser Datei); ohne Auszahlung bleibt sie freigegeben.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import payroll as pr
from ..domain import policy
from ..domain import timekeeping as tk
from ..models import Document, UserProfile, WageSlip
from . import documents, leaving, pay_slips, payroll, payroll_year, staff_facts, time_book

RELEASED, FILED, PAID = "released", "filed", "paid"


def _doc_nr(db: Session, document_id: Optional[int]) -> Optional[int]:
    doc = db.get(Document, document_id) if document_id else None
    return doc.object_id if doc is not None else None


def _file(db: Session, document_id: Optional[int]) -> Optional[str]:
    """Der Link der Datei – auch nach dem Austritt öffnet die Person ihr Papier damit (Konto, ohne ERP)."""
    doc = db.get(Document, document_id) if document_id else None
    return documents.file_url(db, doc) if doc is not None else None


def _doc_url(db: Session, number: int) -> Optional[str]:
    doc = db.query(Document).filter(Document.object_id == number).first()
    return documents.file_url(db, doc) if doc is not None else None


def state_of(db: Session, slip: WageSlip) -> str:
    c, m = slip.company_object_id, slip.month
    if slip.id in pay_slips.paid_slips(db, c, m):
        return PAID
    if slip.id in pay_slips.filed_slips(db, c, m):
        return FILED
    return RELEASED


def _slip_out(db: Session, s: WageSlip) -> dict:
    return {"id": s.id, "month": f"{s.month:%Y-%m}", "company_object_id": s.company_object_id,
            "kind": s.kind, "gross": s.slip["gross"], "net": s.slip["net"],
            "payout": s.slip["payout"], "document": _doc_nr(db, s.document_id),
            "url": _file(db, s.document_id),
            "state": state_of(db, s), "checksum": s.checksum, "time": s.slip.get("time")}


def _line_out(line, void=None) -> dict:
    return {"id": line.id, "month": f"{line.month:%Y-%m}", "art": line.art,
            "word": pr.WAGE_KINDS[line.art].word, "amount": str(line.amount),
            "reason": line.reason, "created_at": line.created_at,
            "voided_reason": void.reason if void is not None else None,
            "voided_at": void.created_at if void is not None else None}


def _qst(db: Session, company: int, month: date, rates, today: date) -> list[dict]:
    """Je Kanton der Sätze: die Tarifdatei des Jahres, die Abrechnung der Periode und warum sie
    jetzt nicht geht."""
    from . import documents, payroll_qst
    out = []
    for setting in (rates.qst if rates is not None else []):
        period = payroll_qst.period_of(month, setting.period)
        tariff = documents.field_document(db, company, payroll.TARIFF_FIELD,
                                          payroll.tariff_part(setting.canton, month.year))
        report = documents.field_document(db, company, "pay.qst",
                                          payroll_qst.qst_part(setting.canton, period))
        out.append({"canton": setting.canton, "year": month.year, "period": period.label,
                    "period_word": period.word,
                    "tariff": tariff.object_id if tariff is not None else None,
                    "report": report.object_id if report is not None else None,
                    "report_problem": payroll_qst.report_problem(db, company, setting.canton,
                                                                 month, today)})
    return out


def _text(amount: Optional[Decimal]) -> Optional[str]:
    return None if amount is None else str(amount)


def _akonto(db: Session, company: int, month: date, rates) -> Optional[dict]:
    """Das AHV-Akonto der Periode, in die der Monat fällt – ob und wann es gemeldet ist."""
    from . import payroll_qst
    if rates is None:
        return None
    period = payroll_qst.akonto_period(month, rates.ahv_akonto_monthly)
    return {"period": period.label, "period_word": period.word,
            "due": payroll_qst.akonto_due(period),
            "reported_at": payroll_qst.akonto_reported(db, company, period.label),
            "amount": _text(payroll_qst.akonto_amounts(db, company, month.year).get(period.label)),
            "problem": payroll_qst.akonto_problem(db, company, period.label)}


def _label(art: str) -> str:
    """Das Wort einer Anmeldung: die Absenzart, bei der Quellensteuer «Quellensteuer»."""
    return "Quellensteuer" if art == "qst" else tk.ART_BY_KEY[art].label


def run(db: Session, actor: UserProfile, company: int, month: date) -> dict:
    """►► **Der Lauf eines Monats** (Admin): je Person die Vorschau – Abrechnung oder Halt –,
    was freigegeben ist, die Zahlungsdatei und ob sie bezahlt ist. Schreibt nichts. ◄◄"""
    from . import pay_rates
    rows = payroll.preview(db, actor, company, month)
    today = clock.today()
    rates = pay_rates.at(db, company, month)
    pay = pr.payday(month, pay_slips.holidays_of(db, company, month.year))
    files = pay_slips.events(db, company, "pay.file", month)
    paid = {e.payload["msg_id"]: e.payload["day"]
            for e in pay_slips.events(db, company, "pay.paid", month)}
    finals = {s.id for s in db.query(WageSlip).filter(WageSlip.company_object_id == company,
                                                       WageSlip.month == month,
                                                       WageSlip.kind != "regular")}
    out = [{"msg_id": f.payload["msg_id"], "document": f.payload["document"],
            "created": f.payload["created"], "paid": paid.get(f.payload["msg_id"]),
            "execution": payroll.execution_of(db, company, f), "url": _doc_url(db, f.payload["document"]),
            "final": any(int(i) in finals for i in f.payload["slips"]),
            "journal_no": f.payload.get("journal_no")} for f in files]
    current = next((f for f in out if f["paid"] is None), out[-1] if out else None)
    return {
        "company_object_id": company, "month": f"{month:%Y-%m}",
        "release_problem": payroll.release_problem(month, clock.today()),
        "payday": pay, "execution": pr.execution_day(pay),
        "people": [{
            "object_id": pm.person.object_id, "name": pm.person.display_name, "kind": pm.released.kind if pm.closed else pm.kind,
            "slip": pm.slip, "checksum": pm.checksum, "halts": pm.halts,
            "released": _slip_out(db, pm.released) if pm.released is not None else None,
            "changed": pm.released is not None and not pm.closed and pm.checksum is not None
                       and pm.released.checksum != pm.checksum,
            "lines": [_line_out(x) for x in pay_slips.hand_lines(db, pm.person.object_id, month)],
            "early": pm.wait(today), "drift": pm.drift, "settle": pm.settle,
        } for pm in rows],
        "file": current,
        "files": out,
        "left_out": payroll.left_out(db, company, month),
        "qst": _qst(db, company, month, rates, today),
        "akonto": _akonto(db, company, month, rates),
        "journal_no": [e.payload["journal_no"] for e in pay_slips.events(db, company, "pay.released", month)
                       if e.payload.get("journal_no")],
        **_second(db, actor, company, month),
    }


def _second(db: Session, actor: UserProfile, company: int, month: date) -> dict:
    """E7 (Tor T11): die zweite Person, der Stand des jüngsten Auftrags und warum die Datei noch nicht entsteht –
    abgeleitet; ist nichts auszuzahlen (oder hält etwas an), sagt das die Datei selbst."""
    from ..domain import gates
    from ..domain.errors import Rejected
    from . import pay_journal, sites
    firm = sites.by_object_id(db, company)
    checker = pay_journal.checker_of(db, firm) if firm is not None else None
    bank = payroll.debtor_problem(firm) if firm is not None else None
    if checker is None:
        return {"checker": None, "order": None, "file_problem": bank[1] if bank else None}
    who = {"object_id": checker.object_id, "name": checker.display_name or checker.email or ""}
    try:
        todo = payroll.pending(db, firm, month)
    except Rejected:
        return {"checker": who, "order": None, "file_problem": bank[1] if bank else None}
    order, _ = pay_journal.order_state(db, company, month, todo.slip_ids, checker.object_id)
    why = gates.check("T11", who["name"], actor.object_id == checker.object_id, order)
    return {"checker": who, "order": {"state": order.state, "document": order.number}, 
            "file_problem": bank[1] if bank else why}


def person(db: Session, actor: UserProfile, who: UserProfile) -> dict:
    """►► **Die Abrechnungen einer Person** – sie selbst und der Admin (``pay.see``). ◄◄"""
    staff_facts.require_see(actor, who)
    slips = pay_slips.slips(db, person=who.object_id)
    lines = pay_slips.lines_with_voids(db, who.object_id)
    from . import payroll_time
    done = payroll_time.confirmed(db, who.object_id)
    admin = policy.may(actor, "pay.admin")
    regs = payroll_time.registrations_open(db, who) if admin else []
    return {"object_id": who.object_id,
            "slips": [_slip_out(db, s) for s in reversed(slips)],
            "lines": [_line_out(x, v) for x, v in reversed(lines)],
            "expenses": [{"document": d.object_id, "name": d.name or "", "created_at": d.created_at,
                          "facts": d.facts, "read": payroll_time.expense_read(d.facts),
                          "line_id": done.get(d.id)}
                         for d in reversed(payroll_time.expense_documents(db, who.object_id))],
            "registrations": [{"task": r.key(who.object_id), "kind": r.kind, "part": r.part,
                               "art": r.art, "label": _label(r.art), "day": r.day,
                               "until": r.until, "since": r.since, "due": r.due} for r in regs],
            "death_pay": leaving.death_due(db, who) if admin else None,
            "vacation_cut": _cuts(db, who) if admin else [],
            "certificates": payroll_year.certificates(db, who)}


def _cuts(db: Session, who: UserProfile) -> list[dict]:
    """Die offenen Ferienkürzungen mit Vorschlag – dieselbe Lesart wie die Aufgabe ``pay-cut``."""
    from . import payroll_final
    book = time_book.load(db, who)
    a = leaving.exit_day(db, who, book)
    return [{"year": c.year, "months": c.months, "minutes": c.rest, "day": end}
            for c, end in payroll_final.open_cuts(book, a, clock.today())]


def payments(db: Session, actor: UserProfile, company: int) -> dict:
    """►► **Die Lohnzahlungen einer Gesellschaft** – je Monat Zahl, Summe der Auszahlungen und
    Zustand (Admin). Die Zahlungen-Liste der Belege bleibt, wie sie ist. ◄◄"""
    payroll.require_company(db, actor, company)
    by_month: dict[date, list[WageSlip]] = {}
    for s in pay_slips.slips(db, company=company):
        by_month.setdefault(s.month, []).append(s)
    out = []
    for month in sorted(by_month, reverse=True):
        slips = [s for s in by_month[month] if Decimal(s.slip["payout"]) > 0]
        states = {state_of(db, s) for s in slips}
        state = (PAID if states == {PAID} else FILED if states <= {PAID, FILED} and states
                 else RELEASED)
        out.append({"month": f"{month:%Y-%m}", "count": len({s.person_object_id for s in slips}),
                    "payout": str(sum((Decimal(s.slip["payout"]) for s in slips), Decimal("0.00"))),
                    "state": state,
                    "payday": pr.payday(month, pay_slips.holidays_of(db, company, month.year))})
    return {"company_object_id": company, "months": out}
