"""Geld geht hinaus (Neubau E6-1, E6-2) – die Lieferantenrechnung und die Einfuhr am Auftrag und an der Gesellschaft, die Ausgaben je
Kostenart, offene Lieferantenrechnungen und Zahlung, Ausbuchung und Gegenbuchung an einem Ausgabe-Beleg
(``services/expenses`` · ``payments``).

Vor ``routers/money`` angemeldet: ``/orders/{nr}/money/bills`` soll nicht in ``/orders/{nr}/money/{kind}`` fallen."""

from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..core import clock
from ..core.auth import require_employee
from ..core.database import DB
from ..models import UserProfile
from ..schemas.expenses import (BillIn, BillPreviewOut, CompanyBillIn, CompanyExpensesOut, CompanyImportIn,
                                ExpenseVoucherOut, ImportIn, LineOrderIn, OutReverseIn, PayablesOut)
from ..schemas.money import KeepIn, MoneyOut, PaymentOutIn, WriteOffIn
from ..services import expenses, money, payments

router = APIRouter(prefix="/api/v1/erp", tags=["money"])


@router.post("/orders/{object_id}/money/bills/preview", response_model=BillPreviewOut,
             openapi_extra={"x-draft": True})
def order_bill_preview(object_id: int, data: BillIn, db: Session = DB,
                       user: UserProfile = Depends(require_employee)):
    """Eine Lieferantenrechnung am Auftrag prüfen, wie sie gebucht würde – Zeilen je Satz, Summen, Hinweise; nichts gespeichert."""
    return expenses.preview(db, user, object_id, data, at_order=True)


@router.post("/orders/{object_id}/money/bills", response_model=MoneyOut)
def order_bill_book(object_id: int, data: BillIn, db: Session = DB,
                    user: UserProfile = Depends(require_employee)):
    """Eine Lieferantenrechnung am Auftrag buchen – aus dem Dokument «Lieferantenrechnung», mit Journalnummer; das Dokument ist danach eingefroren."""
    expenses.book(db, user, object_id, data, at_order=True)
    return money.view(db, object_id, user)


@router.post("/companies/{object_id}/money/bills/preview", response_model=BillPreviewOut,
             openapi_extra={"x-draft": True})
def company_bill_preview(object_id: int, data: CompanyBillIn, db: Session = DB,
                         user: UserProfile = Depends(require_employee)):
    """Eine Lieferantenrechnung an einer eigenen Gesellschaft (Kosten mit Kostenart) prüfen – nichts gespeichert."""
    return expenses.preview(db, user, object_id, data, at_order=False)


@router.post("/companies/{object_id}/money/bills", response_model=CompanyExpensesOut)
def company_bill_book(object_id: int, data: CompanyBillIn, db: Session = DB,
                      user: UserProfile = Depends(require_employee)):
    """Eine Lieferantenrechnung an einer eigenen Gesellschaft buchen – Kosten ohne Auftrag, mit Kostenart."""
    expenses.book(db, user, object_id, data, at_order=False)
    return expenses.company_view(db, object_id, user)


@router.post("/orders/{object_id}/money/imports", response_model=MoneyOut)
def order_import_book(object_id: int, data: ImportIn, db: Session = DB,
                      user: UserProfile = Depends(require_employee)):
    """Eine Einfuhr am Auftrag buchen – aus der Veranlagungsverfügung: die Einfuhrsteuer in Franken, belastet vom Spediteur oder vom BAZG; das Dokument ist danach eingefroren."""
    expenses.book_import(db, user, object_id, data, at_order=True)
    return money.view(db, object_id, user)


@router.post("/companies/{object_id}/money/imports", response_model=CompanyExpensesOut)
def company_import_book(object_id: int, data: CompanyImportIn, db: Session = DB,
                        user: UserProfile = Depends(require_employee)):
    """Eine Einfuhr an einer eigenen Gesellschaft buchen – ohne Auftrag, mit Kostenart; aus der Veranlagungsverfügung."""
    expenses.book_import(db, user, object_id, data, at_order=False)
    return expenses.company_view(db, object_id, user)


@router.get("/companies/{object_id}/money/expenses", response_model=CompanyExpensesOut)
def company_expenses(object_id: int, db: Session = DB, user: UserProfile = Depends(require_employee)):
    """Die Ausgaben einer eigenen Gesellschaft je Kostenart – je Lieferant mit Saldo – und die Lieferantenrechnungen, die auf das Buchen warten."""
    return expenses.company_view(db, object_id, user)


@router.get("/companies/{object_id}/payables", response_model=PayablesOut)
def company_payables(object_id: int, after: Optional[str] = None, db: Session = DB,
                     _: UserProfile = Depends(require_employee)):
    """Offene Lieferantenrechnungen einer eigenen Gesellschaft – die fälligen zuerst, 30 je Seite."""
    return expenses.payables(db, object_id, after=after)


@router.post("/money/vouchers/{voucher_id}/payments", response_model=ExpenseVoucherOut)
def out_payment(voucher_id: int, data: PaymentOutIn, db: Session = DB,
                user: UserProfile = Depends(require_employee)):
    """Eine Zahlung an einen Lieferanten erfassen (Betrag brutto, Valuta, Weg, Referenz) – an eine bestimmte seiner Rechnungen oder der Reihe nach, verteilt nach ihren Sätzen; nie online, nie vor der Lieferantenrechnung."""
    voucher = expenses.voucher_by_id(db, voucher_id)
    payments.record(db, user, voucher, day=data.day or clock.today(), amount=payments.amount_of(data.amount),
                    method=data.method, payer=data.payer, reference=data.reference, chf=payments.chf_of(data.chf),
                    pays=expenses.open_bill(db, voucher, data.pays), sure=data.sure)
    return expenses.voucher_view(db, voucher, user)


@router.post("/money/vouchers/{voucher_id}/writeoff", response_model=ExpenseVoucherOut)
def out_write_off(voucher_id: int, data: WriteOffIn, db: Session = DB,
                  user: UserProfile = Depends(require_employee)):
    """Den offenen Rest an einen Lieferanten ausbuchen – je Steuersatz, mit Grund (Skonto, Rundung, Kulanz)."""
    voucher = expenses.voucher_by_id(db, voucher_id)
    payments.write_off(db, user, voucher, day=data.day or clock.today(), reason=data.reason)
    return expenses.voucher_view(db, voucher, user)


@router.post("/money/vouchers/{voucher_id}/keep", response_model=ExpenseVoucherOut)
def out_keep(voucher_id: int, data: KeepIn, db: Session = DB, user: UserProfile = Depends(require_employee)):
    """Zu viel an einen Lieferanten Bezahltes als Aufwand behalten – je Steuersatz."""
    voucher = expenses.voucher_by_id(db, voucher_id)
    payments.keep_overpayment(db, user, voucher, day=data.day or clock.today())
    return expenses.voucher_view(db, voucher, user)


@router.post("/money/vouchers/{voucher_id}/reverse", response_model=ExpenseVoucherOut)
def out_reverse(voucher_id: int, data: OutReverseIn, db: Session = DB,
                user: UserProfile = Depends(require_employee)):
    """Eine falsch erfasste Zahlung, Ausbuchung, Überzahlung, Einfuhr oder Lieferantenrechnung gegenbuchen – genau einmal, mit Grund; ist sie bezahlt, zuerst die Zahlung. Danach lässt sich dasselbe Papier neu buchen."""
    voucher = expenses.voucher_by_id(db, voucher_id)
    expenses.event_of(db, voucher, data.event)
    payments.reverse(db, user, data.event, reason=data.reason)
    return expenses.voucher_view(db, voucher, user)


@router.post("/money/vouchers/{voucher_id}/lines/{line_id}/order", response_model=ExpenseVoucherOut)
def out_line_order(voucher_id: int, line_id: int, data: LineOrderIn, db: Session = DB,
                   user: UserProfile = Depends(require_employee)):
    """Eine gebuchte Position einer Lieferantenrechnung einem anderen Auftrag zuordnen – nur die Kosten wandern, Rechnung und Zahlung bleiben."""
    voucher = expenses.voucher_by_id(db, voucher_id)
    expenses.move_line(db, user, voucher, line_id, data.order)
    return expenses.voucher_view(db, voucher, user)
