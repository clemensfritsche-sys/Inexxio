"""Geld am Auftrag (Neubau E2 · E3) – Positionen, Rechnung stellen, Zahlungen und Ausgleich, Perioden,
offene Posten und die Bankdatei der Gesellschaft (``services/money`` · ``invoices`` · ``payments`` ·
``periods`` · ``bank_file``)."""

from typing import Optional

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from ..core.auth import require_admin, require_employee
from ..core.database import DB
from ..models import UserProfile
from ..core import clock
from ..schemas.money import (
    BankFileOut, IssuedOut, KeepIn, LineIn, LinePatch, MoneyOut, OpenItemsOut, PaperOut, PaymentIn, PeriodIn,
    PeriodOut, ReverseIn, ServiceIn, TermsIn, WriteOffIn,
)
from ..domain import camt
from ..services import bank_file, invoices, money, payments, periods, sites

router = APIRouter(prefix="/api/v1/erp", tags=["money"])


@router.get("/orders/{object_id}/money", response_model=MoneyOut)
def money_of(object_id: int, db: Session = DB, user: UserProfile = Depends(require_employee)):
    """Der Abschnitt «Geld» eines Auftrags: Positionen, Summen je Steuersatz, gestellte Rechnungen, ob «Rechnung stellen» geht (sonst der Satz, warum), Saldo mit Zustand und die Geldereignisse."""
    return money.view(db, object_id, user)


@router.post("/orders/{object_id}/lines", response_model=MoneyOut)
def add_line(object_id: int, data: LineIn, db: Session = DB,
             user: UserProfile = Depends(require_employee)):
    """Eine Position (Leistung oder Ware, Preis netto in CHF) an den Beleg des Auftrags – solange keine Rechnung gestellt ist."""
    money.add_line(db, object_id, data)
    return money.view(db, object_id, user)


@router.patch("/orders/{object_id}/lines/{line_id}", response_model=MoneyOut)
def change_line(object_id: int, line_id: int, data: LinePatch, db: Session = DB,
                user: UserProfile = Depends(require_employee)):
    """Eine Position des Auftrags ändern – nur, was mitkommt; solange keine Rechnung gestellt ist."""
    money.change_line(db, object_id, line_id, data)
    return money.view(db, object_id, user)


@router.delete("/orders/{object_id}/lines/{line_id}", response_model=MoneyOut)
def drop_line(object_id: int, line_id: int, db: Session = DB,
              user: UserProfile = Depends(require_employee)):
    """Eine Position des Auftrags entfernen – solange keine Rechnung gestellt ist."""
    money.drop_line(db, object_id, line_id)
    return money.view(db, object_id, user)


@router.patch("/orders/{object_id}/money", response_model=MoneyOut)
def set_terms(object_id: int, data: TermsIn, db: Session = DB,
              user: UserProfile = Depends(require_employee)):
    """Die Zahlungsfrist des Belegs eines Auftrags setzen – solange keine Rechnung gestellt ist."""
    money.set_terms(db, object_id, data.due_days)
    return money.view(db, object_id, user)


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


@router.post("/orders/{object_id}/money/payments", response_model=MoneyOut)
def payment_record(object_id: int, data: PaymentIn, db: Session = DB,
                   user: UserProfile = Depends(require_employee)):
    """Eine Zahlung zum Auftrag erfassen (Betrag brutto, Valuta, Weg, Zahler, Referenz) – nach der Rechnung verteilt nach ihren Sätzen, vorher eine Vorauszahlung mit Quittung."""
    voucher = payments.voucher_for_order(db, object_id)
    payments.record(db, user, voucher, day=data.day or clock.today(), amount=payments.amount_of(data.amount),
                    method=data.method, payer=data.payer, reference=data.reference)
    return money.view(db, object_id, user)


@router.post("/orders/{object_id}/money/writeoff", response_model=MoneyOut)
def payment_write_off(object_id: int, data: WriteOffIn, db: Session = DB,
                      user: UserProfile = Depends(require_employee)):
    """Den offenen Rest der Rechnung des Auftrags ausbuchen – je Steuersatz, mit Grund (Skonto, Rundung, Kulanz, Uneinbringlich)."""
    voucher = payments.voucher_for_order(db, object_id)
    payments.write_off(db, user, voucher, day=data.day or clock.today(), reason=data.reason)
    return money.view(db, object_id, user)


@router.post("/orders/{object_id}/money/keep", response_model=MoneyOut)
def payment_keep(object_id: int, data: KeepIn, db: Session = DB,
                 user: UserProfile = Depends(require_employee)):
    """Eine Überzahlung am Auftrag behalten – das Zuviel wird Entgelt, je Steuersatz."""
    voucher = payments.voucher_for_order(db, object_id)
    payments.keep_overpayment(db, user, voucher, day=data.day or clock.today())
    return money.view(db, object_id, user)


@router.post("/money/events/{event_id}/reverse", response_model=MoneyOut)
def payment_reverse(event_id: int, data: ReverseIn, db: Session = DB,
                    user: UserProfile = Depends(require_employee)):
    """Eine falsch erfasste Zahlung, Ausbuchung oder Überzahlung gegenbuchen – genau einmal, mit Grund; eine Online-Zahlung nie von Hand."""
    event = payments.reverse(db, user, event_id, reason=data.reason)
    return money.view(db, payments.place_of(db, payments.voucher_of_event(db, event)), user)


@router.get("/companies/{object_id}/open-items", response_model=OpenItemsOut)
def open_items(object_id: int, after: Optional[str] = None, db: Session = DB,
               _: UserProfile = Depends(require_employee)):
    """Offene Posten einer eigenen Gesellschaft: je Rechnung, die noch offen ist, Partei, Datum, fällig und offen – die ältesten fälligen zuerst, 30 je Seite (`after` = `next` der vorigen Seite)."""
    return payments.open_items(db, object_id, after=after)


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


#: Die Bankdatei – ein Feld der Form.
BANK_FILE = File(..., description=f"Die Bankdatei: camt.054 (Gutschriftsanzeige) oder camt.053 "
                                  f"(Kontoauszug) als XML, höchstens {camt.MAX_BYTES // 1024 // 1024} MB.")


def _read(file: UploadFile) -> bytes:
    """Höchstens eine Grenze mehr als erlaubt lesen – der Rest wird nie geladen."""
    return file.file.read(camt.MAX_BYTES + 1)


@router.post("/companies/{object_id}/bank-file/preview", response_model=BankFileOut,
             openapi_extra={"x-draft": True})
def bank_file_preview(object_id: int, file: UploadFile = BANK_FILE, db: Session = DB,
                      user: UserProfile = Depends(require_employee)):
    """Eine Bankdatei (camt.054/camt.053) einer eigenen Gesellschaft lesen: je Gutschrift zugeordnet (Rechnung, Partei, offen), schon erfasst oder ohne Zuordnung mit Grund – nichts gespeichert."""
    return bank_file.preview(db, user, object_id, _read(file))


@router.post("/companies/{object_id}/bank-file", response_model=BankFileOut)
def bank_file_book(object_id: int, file: UploadFile = BANK_FILE, db: Session = DB,
                   user: UserProfile = Depends(require_employee)):
    """Eine Bankdatei übernehmen: jede zugeordnete Gutschrift als Zahlung (Überweisung, Referenz der Bank) buchen und die Datei als Dokument «Bankauszug» an die Gesellschaft legen – dieselbe Datei zweimal bucht nichts doppelt."""
    return bank_file.book(db, user, object_id, _read(file), file.filename)
