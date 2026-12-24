"""«Bilanz und Gewinn» einer eigenen Gesellschaft (Buchhaltung 3a · 3b, ``services/ledger_view`` · ``ledger_close``) – nur der Admin."""

from datetime import date
from decimal import Decimal
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..core.auth import require_admin
from ..core.database import DB
from ..domain import policy
from ..models import UserProfile
from ..schemas.ledger import AMOUNT, LedgerMoveIn, LedgerMovePreview, LedgerOut, LedgerReasonIn, LedgerSheetOut
from ..services import ledger_close, ledger_view, vat_package

router = APIRouter(prefix="/api/v1/erp/companies", tags=["ledger"])
_MONTH = Query(None, max_length=7, description="Der Monat, JJJJ-MM; leer = jetzt.")


@router.get("/{object_id}/ledger", response_model=LedgerOut, openapi_extra=policy.PRIVATE_ROUTE)
def read_ledger(object_id: int, month: Optional[str] = _MONTH, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Bilanz und Gewinn am Ende eines Monats: verdient, auf der Bank, eigenes Geld, jede Zeile mit ihren Konten."""
    return ledger_view.view(db, actor, object_id, month)


@router.get("/{object_id}/ledger/accounts/{account}", response_model=LedgerSheetOut, openapi_extra=policy.PRIVATE_ROUTE)
def read_ledger_account(object_id: int, account: int, month: Optional[str] = _MONTH, db: Session = DB,
                        actor: UserProfile = Depends(require_admin)):
    """Ein Konto in einem Monat: Anfangsstand, jede Buchung mit ihrem Datensatz, Endstand."""
    return ledger_view.sheet(db, actor, object_id, account, month)


@router.post("/{object_id}/ledger/moves", response_model=LedgerOut, openapi_extra=policy.PRIVATE_ROUTE)
def rebook_ledger(object_id: int, body: LedgerMoveIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Umbuchen: ein Betrag von einem Konto auf ein anderes, mit Grund – z. B. eine falsche Kostenart oder das Inventar."""
    ledger_view.rebook(db, actor, object_id, day=body.day, origin=body.origin, to=body.to, amount=Decimal(body.amount),
                       reason=body.reason)
    return ledger_view.view(db, actor, object_id, None)


@router.get("/{object_id}/ledger/moves/preview", response_model=LedgerMovePreview, openapi_extra=policy.PRIVATE_ROUTE)
def preview_ledger_move(object_id: int, origin: int = Query(description="Von diesem Konto."), to: int = Query(description="Auf dieses Konto."),
                        amount: str = Query(max_length=16, pattern=AMOUNT, description="Der Betrag in CHF, z. B. 120.50."),
                        day: Optional[date] = Query(None, description="Der Tag, für den es gilt; leer = heute."),
                        year: Optional[int] = Query(None, ge=2026, le=2100, description="Für eine Buchung des Treuhänders: das Geschäftsjahr."),
                        db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Vorher und nachher: was eine Umbuchung oder eine Buchung des Treuhänders an ihren zwei Konten ändern würde – nichts wird gespeichert."""
    return ledger_view.preview_move(db, actor, object_id, origin=origin, to=to, amount=Decimal(amount), day=day, year=year)


@router.post("/{object_id}/ledger/moves/{move_id}/undo", response_model=LedgerOut, openapi_extra=policy.PRIVATE_ROUTE)
def undo_ledger_move(object_id: int, move_id: int, body: LedgerReasonIn, db: Session = DB,
                     actor: UserProfile = Depends(require_admin)):
    """Eine Umbuchung zurücknehmen – mit Grund; sie wird gegengebucht."""
    ledger_view.take_back(db, actor, object_id, move_id, body.reason)
    return ledger_view.view(db, actor, object_id, None)


@router.post("/{object_id}/ledger/post", response_model=LedgerOut, openapi_extra=policy.PRIVATE_ROUTE)
def post_ledger(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Abgeschlossene Monate festschreiben, die es noch nicht sind – danach ändern sie sich nie mehr."""
    ledger_close.catch_up(db, actor, object_id)
    return ledger_view.view(db, actor, object_id, None)


@router.get("/{object_id}/ledger/export", response_class=StreamingResponse, openapi_extra=policy.PRIVATE_ROUTE)
def export_ledger(object_id: int, year: int = Query(ge=2026, le=2100, description="Das Jahr."), db: Session = DB,
                  actor: UserProfile = Depends(require_admin)):
    """Ein Jahr als ZIP für den Treuhänder: Buchungen, Salden, Kontenplan, Prüfsummen."""
    p = ledger_view.export(db, actor, object_id, year)
    return StreamingResponse(vat_package.stream(p), media_type="application/zip", headers={
        "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(vat_package.file_name(p))}"})
