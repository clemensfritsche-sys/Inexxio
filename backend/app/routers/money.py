"""Geld am Auftrag (Neubau E2) – Positionen, Rechnung stellen, Perioden der Gesellschaft
(``services/money`` · ``invoices`` · ``periods``)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..core.auth import require_admin, require_employee
from ..core.database import DB
from ..models import UserProfile
from ..schemas.money import (
    IssuedOut, LineIn, LinePatch, MoneyOut, PaperOut, PeriodIn, PeriodOut, ServiceIn, TermsIn,
)
from ..services import invoices, money, periods, sites

router = APIRouter(prefix="/api/v1/erp", tags=["money"])


@router.get("/orders/{object_id}/money", response_model=MoneyOut)
def money_of(object_id: int, db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Der Abschnitt «Geld» eines Auftrags: Positionen, Summen je Steuersatz, gestellte Rechnungen und ob «Rechnung stellen» geht (sonst der Satz, warum)."""
    return money.view(db, object_id)


@router.post("/orders/{object_id}/lines", response_model=MoneyOut)
def add_line(object_id: int, data: LineIn, db: Session = DB,
             _: UserProfile = Depends(require_employee)):
    """Eine Position (Leistung oder Ware, Preis netto in CHF) an den Beleg des Auftrags – solange keine Rechnung gestellt ist."""
    money.add_line(db, object_id, data)
    return money.view(db, object_id)


@router.patch("/orders/{object_id}/lines/{line_id}", response_model=MoneyOut)
def change_line(object_id: int, line_id: int, data: LinePatch, db: Session = DB,
                _: UserProfile = Depends(require_employee)):
    """Eine Position des Auftrags ändern – nur, was mitkommt; solange keine Rechnung gestellt ist."""
    money.change_line(db, object_id, line_id, data)
    return money.view(db, object_id)


@router.delete("/orders/{object_id}/lines/{line_id}", response_model=MoneyOut)
def drop_line(object_id: int, line_id: int, db: Session = DB,
              _: UserProfile = Depends(require_employee)):
    """Eine Position des Auftrags entfernen – solange keine Rechnung gestellt ist."""
    money.drop_line(db, object_id, line_id)
    return money.view(db, object_id)


@router.patch("/orders/{object_id}/money", response_model=MoneyOut)
def set_terms(object_id: int, data: TermsIn, db: Session = DB,
              _: UserProfile = Depends(require_employee)):
    """Die Zahlungsfrist des Belegs eines Auftrags setzen – solange keine Rechnung gestellt ist."""
    money.set_terms(db, object_id, data.due_days)
    return money.view(db, object_id)


@router.post("/orders/{object_id}/invoice/preview", response_model=PaperOut,
             openapi_extra={"x-draft": True})
def invoice_preview(object_id: int, data: ServiceIn, db: Session = DB,
                    _: UserProfile = Depends(require_employee)):
    """Die Rechnung eines Auftrags als Papier, wie sie freigegeben würde – ohne Nummer; nichts gespeichert, keine Nummer gezogen."""
    return invoices.preview(db, object_id, data)


@router.post("/orders/{object_id}/invoice", response_model=IssuedOut)
def invoice_release(object_id: int, data: ServiceIn, db: Session = DB,
                    user: UserProfile = Depends(require_employee)):
    """Rechnung stellen: Nummer, Papier (Dokument «Rechnung» am Auftrag) und Geldereignis in einem Zug – ohne Mail; senden geht über eine Mail mit «invoice»."""
    event, _doc = invoices.release(db, user, object_id, data)
    return invoices.issued_out(db, event)


@router.get("/companies/{object_id}/periods", response_model=PeriodOut)
def period_of(object_id: int, db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Bis wann die Bücher einer eigenen Gesellschaft abgeschlossen sind."""
    sites.require_own(db, object_id)
    return PeriodOut(company=object_id, closed_until=periods.closed_until(db, object_id))


@router.post("/companies/{object_id}/periods", response_model=PeriodOut)
def period_close(object_id: int, data: PeriodIn, db: Session = DB,
                 user: UserProfile = Depends(require_admin)):
    """Die Bücher einer eigenen Gesellschaft bis zum Ende eines Monats abschliessen – nur vorwärts, nur der Admin."""
    periods.close(db, user, object_id, data.until)
    return PeriodOut(company=object_id, closed_until=periods.closed_until(db, object_id))
