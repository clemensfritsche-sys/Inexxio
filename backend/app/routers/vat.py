"""Die MWST-Abrechnung einer eigenen Gesellschaft (Buchhaltung 1a, ``services/vat_returns``) – nur der Admin."""

from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..core.auth import require_admin
from ..core.database import DB
from ..domain import policy
from ..domain import vat_return as vr
from ..models import UserProfile
from ..schemas.vat import VatEntryIn, VatReturnOut, VatVoidIn
from ..services import vat_returns

router = APIRouter(prefix="/api/v1/erp/companies", tags=["vat"])


@router.get("/{object_id}/vat", response_model=VatReturnOut, openapi_extra=policy.PRIVATE_ROUTE)
def read_vat(object_id: int, quarter: Optional[str] = Query(None, max_length=7, description=f"{vr.QUARTER_FORM} Leer = dieses."),
             db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Die MWST eines Quartals: jede Ziffer mit ihren Papieren, was zu bezahlen ist und was noch fehlt."""
    return vat_returns.view(db, actor, object_id, quarter)


@router.post("/{object_id}/vat/entries", response_model=VatReturnOut, openapi_extra=policy.PRIVATE_ROUTE)
def enter_vat(object_id: int, body: VatEntryIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Einen Betrag von Hand eintragen (Ziffer 410, 415 oder 420) – mit Grund und Beleg."""
    vat_returns.enter(db, actor, object_id, quarter=body.quarter, box=body.box, amount=Decimal(body.amount),
                      reason=body.reason, document=body.document)
    return vat_returns.view(db, actor, object_id, body.quarter)


@router.post("/{object_id}/vat/entries/{entry_id}/void", response_model=VatReturnOut, openapi_extra=policy.PRIVATE_ROUTE)
def void_vat(object_id: int, entry_id: int, body: VatVoidIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Einen Eintrag von Hand zurücknehmen – mit Grund; er bleibt im Verlauf."""
    vat_returns.void(db, actor, object_id, entry_id, body.reason)
    return vat_returns.view(db, actor, object_id, body.quarter)
