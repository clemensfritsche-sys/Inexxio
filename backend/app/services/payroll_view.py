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
from ..models import Document, UserProfile, WageSlip
from . import payroll, staff_facts

RELEASED, FILED, PAID = "released", "filed", "paid"
STATE_WORDS = {RELEASED: "freigegeben", FILED: "in Datei", PAID: "bezahlt"}


def _doc_nr(db: Session, document_id: Optional[int]) -> Optional[int]:
    doc = db.get(Document, document_id) if document_id else None
    return doc.object_id if doc is not None else None


def state_of(db: Session, slip: WageSlip) -> str:
    c, m = slip.company_object_id, slip.month
    if slip.id in payroll.paid_slips(db, c, m):
        return PAID
    if slip.id in payroll.filed_slips(db, c, m):
        return FILED
    return RELEASED


def _slip_out(db: Session, s: WageSlip) -> dict:
    return {"id": s.id, "month": f"{s.month:%Y-%m}", "company_object_id": s.company_object_id,
            "kind": s.kind, "gross": s.slip["gross"], "net": s.slip["net"],
            "payout": s.slip["payout"], "document": _doc_nr(db, s.document_id),
            "state": state_of(db, s), "checksum": s.checksum}


def _line_out(line) -> dict:
    return {"id": line.id, "month": f"{line.month:%Y-%m}", "art": line.art,
            "word": pr.WAGE_KINDS[line.art].word, "amount": str(line.amount),
            "reason": line.reason, "created_at": line.created_at}


def run(db: Session, actor: UserProfile, company: int, month: date) -> dict:
    """►► **Der Lauf eines Monats** (Admin): je Person die Vorschau – Abrechnung oder Halt –,
    was freigegeben ist, die Zahlungsdatei und ob sie bezahlt ist. Schreibt nichts. ◄◄"""
    rows = payroll.preview(db, actor, company, month)
    pay = pr.payday(month, payroll.holidays_of(db, company, month.year))
    files = payroll.events(db, company, "pay.file", month)
    paid = {e.payload["msg_id"]: e.payload["day"]
            for e in payroll.events(db, company, "pay.paid", month)}
    out = [{"msg_id": f.payload["msg_id"], "document": f.payload["document"],
            "created": f.payload["created"], "paid": paid.get(f.payload["msg_id"])} for f in files]
    current = next((f for f in out if f["paid"] is None), out[-1] if out else None)
    return {
        "company_object_id": company, "month": f"{month:%Y-%m}",
        "release_problem": payroll.release_problem(month, clock.today()),
        "payday": pay, "execution": pr.execution_day(pay),
        "people": [{
            "object_id": pm.person.object_id, "name": pm.person.display_name,
            "slip": pm.slip, "checksum": pm.checksum, "halts": pm.halts,
            "released": _slip_out(db, pm.released) if pm.released is not None else None,
            "changed": pm.released is not None and pm.checksum is not None
                       and pm.released.checksum != pm.checksum,
            "lines": [_line_out(x) for x in payroll.hand_lines(db, pm.person.object_id, month)],
        } for pm in rows],
        "file": current,
        "files": out,
    }


def person(db: Session, actor: UserProfile, who: UserProfile) -> dict:
    """►► **Die Abrechnungen einer Person** – sie selbst und der Admin (``pay.see``). ◄◄"""
    staff_facts.require_see(actor, who)
    slips = payroll.slips(db, person=who.object_id)
    lines = [x for s_month in sorted({s.month for s in slips} | _line_months(db, who))
             for x in payroll.hand_lines(db, who.object_id, s_month)]
    return {"object_id": who.object_id,
            "slips": [_slip_out(db, s) for s in reversed(slips)],
            "lines": [_line_out(x) for x in reversed(lines)]}


def _line_months(db: Session, who: UserProfile) -> set[date]:
    from ..models import PayLine
    return {m for (m,) in db.query(PayLine.month).filter(
        PayLine.person_object_id == who.object_id).distinct().all()}


def payments(db: Session, actor: UserProfile, company: int) -> dict:
    """►► **Die Lohnzahlungen einer Gesellschaft** – je Monat Zahl, Summe der Auszahlungen und
    Zustand (Admin). Die Zahlungen-Liste der Belege bleibt, wie sie ist. ◄◄"""
    payroll.require_company(db, actor, company)
    by_month: dict[date, list[WageSlip]] = {}
    for s in payroll.slips(db, company=company):
        by_month.setdefault(s.month, []).append(s)
    out = []
    for month in sorted(by_month, reverse=True):
        slips = [s for s in by_month[month] if Decimal(s.slip["payout"]) > 0]
        states = {state_of(db, s) for s in slips}
        state = (PAID if states == {PAID} else FILED if states <= {PAID, FILED} and states
                 else RELEASED)
        out.append({"month": f"{month:%Y-%m}", "count": len(slips),
                    "payout": str(sum((Decimal(s.slip["payout"]) for s in slips), Decimal("0.00"))),
                    "state": state,
                    "payday": pr.payday(month, payroll.holidays_of(db, company, month.year))})
    return {"company_object_id": company, "months": out}
