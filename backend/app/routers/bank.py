"""Die Bank einer eigenen Gesellschaft (Buchhaltung 2a, ``services/bank``) – nur der Admin; eingelesen wird über die Bankdatei."""

from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..core.auth import require_admin
from ..core.database import DB
from ..domain import bank_words, number, policy
from ..domain.errors import Invalid
from ..models import UserProfile
from ..schemas.bank import (BankAccountIn, BankChoicesOut, BankLinesOut, BankOut, ExplainIn, ReasonIn, TakeoverIn)
from ..services import bank, bank_explain, takeover

router = APIRouter(prefix="/api/v1/erp/companies", tags=["bank"])


@router.get("/{object_id}/bank", response_model=BankOut, openapi_extra=policy.PRIVATE_ROUTE)
def read_bank(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Die Bankkonten einer eigenen Gesellschaft: Stand laut jüngstem Auszug, und welcher Auszug fehlt."""
    return bank.view(db, actor, object_id)


@router.get("/{object_id}/bank/accounts/{account_id}/lines", response_model=BankLinesOut, openapi_extra=policy.PRIVATE_ROUTE)
def read_bank_lines(object_id: int, account_id: int,
                    month: str = Query(max_length=7, description="Der Monat, JJJJ-MM."),
                    db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Die Zeilen eines Bankkontos in einem Monat, die jüngste zuerst – je Zeile, was sie ist, sonst ein Vorschlag."""
    return {"lines": bank_explain.lines(db, actor, object_id, account_id, month)}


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


@router.get("/{object_id}/bank/lines/{line_id}", response_model=BankChoicesOut, openapi_extra=policy.PRIVATE_ROUTE)
def read_bank_choices(object_id: int, line_id: int, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Was zu einer Bankzeile zur Wahl steht: Wörter, erfasste Zahlungen, offene Rechnungen, Kartenzahlungen, Gegenzeilen."""
    return bank_explain.options(db, actor, object_id, line_id)


@router.post("/{object_id}/bank/lines/{line_id}", response_model=BankOut, openapi_extra=policy.PRIVATE_ROUTE)
def explain_bank_line(object_id: int, line_id: int, body: ExplainIn, db: Session = DB,
                      actor: UserProfile = Depends(require_admin)):
    """Sagen, was eine Bankzeile ist – verknüpft, was schon gebucht ist, sonst bucht es. Genau einmal je Zeile."""
    bank_explain.explain(db, actor, object_id, line_id, bank_explain.Ask(**body.model_dump()))
    return bank.view(db, actor, object_id)


@router.post("/{object_id}/bank/explanations/{explanation_id}/undo", response_model=BankOut, openapi_extra=policy.PRIVATE_ROUTE)
def undo_bank_explanation(object_id: int, explanation_id: int, body: ReasonIn, db: Session = DB,
                          actor: UserProfile = Depends(require_admin)):
    """Eine Erklärung zurücknehmen, mit Grund: was dabei gebucht wurde, wird gegengebucht; die Zeile ist wieder offen."""
    bank_explain.undo(db, actor, object_id, explanation_id, body.reason)
    return bank.view(db, actor, object_id)


def _chf(raw: str, field: str) -> Decimal:
    try:
        found = number.decimal(raw) or Decimal(0)
    except ValueError as exc:
        raise Invalid(str(exc), field=field) from exc
    if found != found.quantize(Decimal("0.01")):
        raise Invalid("Ein Betrag hat höchstens zwei Nachkommastellen.", field=field)
    return found


@router.post("/{object_id}/bank/takeover", response_model=BankOut, openapi_extra=policy.PRIVATE_ROUTE)
def enter_takeover(object_id: int, body: TakeoverIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Den Kauf des Betriebs erfassen: Preis, Aufteilung und Vertrag – einmal je Gesellschaft."""
    takeover.enter(db, actor, object_id, day=body.day, seller=body.seller, price=_chf(body.price, "price"),
                   parts={k: _chf(getattr(body, k), k) for k in bank_words.TAKEOVER_PARTS}, document=body.document)
    return bank.view(db, actor, object_id)


@router.post("/{object_id}/bank/takeover/undo", response_model=BankOut, openapi_extra=policy.PRIVATE_ROUTE)
def undo_takeover(object_id: int, body: ReasonIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Den erfassten Kauf des Betriebs zurücknehmen, mit Grund – danach lässt er sich neu erfassen."""
    takeover.undo(db, actor, object_id, body.reason)
    return bank.view(db, actor, object_id)
