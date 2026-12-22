"""Die Bank einer eigenen Gesellschaft (Buchhaltung 2a, ``services/bank``) – nur der Admin; eingelesen wird über die Bankdatei."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..core.auth import require_admin
from ..core.database import DB
from ..domain import policy
from ..models import UserProfile
from ..schemas.bank import BankAccountIn, BankLinesOut, BankOut
from ..services import bank

router = APIRouter(prefix="/api/v1/erp/companies", tags=["bank"])


@router.get("/{object_id}/bank", response_model=BankOut, openapi_extra=policy.PRIVATE_ROUTE)
def read_bank(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Die Bankkonten einer eigenen Gesellschaft: Stand laut jüngstem Auszug, und welcher Auszug fehlt."""
    return bank.view(db, actor, object_id)


@router.get("/{object_id}/bank/accounts/{account_id}/lines", response_model=BankLinesOut, openapi_extra=policy.PRIVATE_ROUTE)
def read_bank_lines(object_id: int, account_id: int,
                    month: str = Query(max_length=7, description="Der Monat, JJJJ-MM."),
                    db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Die Zeilen eines Bankkontos in einem Monat, die jüngste zuerst."""
    return {"lines": bank.lines(db, actor, object_id, account_id, month)}


@router.post("/{object_id}/bank/accounts", response_model=BankOut, openapi_extra=policy.PRIVATE_ROUTE)
def add_bank_account(object_id: int, body: BankAccountIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Ein Bankkonto hinterlegen (IBAN und Währung) – ab dann nimmt die Gesellschaft seine Auszüge an."""
    bank.add_account(db, actor, object_id, body.iban, body.currency)
    return bank.view(db, actor, object_id)


@router.delete("/{object_id}/bank/accounts/{account_id}", response_model=BankOut, openapi_extra=policy.PRIVATE_ROUTE)
def remove_bank_account(object_id: int, account_id: int, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Ein Bankkonto entfernen – seine Auszüge bleiben gespeichert, zählen aber nicht mehr."""
    bank.remove_account(db, actor, object_id, account_id)
    return bank.view(db, actor, object_id)
