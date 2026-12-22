"""Die MWST-Abrechnung einer eigenen Gesellschaft (Buchhaltung 1a · 1b, ``services/vat_returns`` · ``vat_release``) – nur der Admin."""

from decimal import Decimal
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..core.auth import require_admin
from ..core.database import DB
from ..domain import policy
from ..domain import vat_return as vr
from ..models import UserProfile
from ..schemas.vat import VatEntryIn, VatReleaseIn, VatReturnOut, VatSubmitIn, VatVoidIn
from ..services import vat_package, vat_release, vat_returns

router = APIRouter(prefix="/api/v1/erp/companies", tags=["vat"])


@router.get("/{object_id}/vat", response_model=VatReturnOut, openapi_extra=policy.PRIVATE_ROUTE)
def read_vat(object_id: int, quarter: Optional[str] = Query(None, max_length=7, description=f"{vr.QUARTER_FORM} Leer = das älteste noch einzureichende, sonst das laufende."),
             db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Die MWST eines Quartals: jede Ziffer mit ihren Papieren, was zu bezahlen ist und was noch fehlt."""
    return vat_returns.view(db, actor, object_id, quarter)


@router.post("/{object_id}/vat/entries", response_model=VatReturnOut, openapi_extra=policy.PRIVATE_ROUTE)
def enter_vat(object_id: int, body: VatEntryIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Einen Betrag von Hand eintragen (Ziffer 410, 415 oder 420) – mit Grund und Beleg."""
    vat_returns.enter(db, actor, object_id, quarter=body.quarter, box=body.box, amount=Decimal(body.amount),
                      reason=body.reason, document=body.document, cost_kind=body.cost_kind)
    return vat_returns.view(db, actor, object_id, body.quarter)


@router.post("/{object_id}/vat/entries/{entry_id}/void", response_model=VatReturnOut, openapi_extra=policy.PRIVATE_ROUTE)
def void_vat(object_id: int, entry_id: int, body: VatVoidIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Einen Eintrag von Hand zurücknehmen – mit Grund; er bleibt im Verlauf."""
    vat_returns.void(db, actor, object_id, entry_id, body.reason)
    return vat_returns.view(db, actor, object_id, body.quarter)


@router.post("/{object_id}/vat/releases", response_model=VatReturnOut, openapi_extra=policy.PRIVATE_ROUTE)
def release_vat(object_id: int, body: VatReleaseIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Ein Quartal freigeben: Zahlen einfrieren, Datei für die ESTV ablegen, Bücher bis dahin abschliessen."""
    vat_release.release(db, actor, object_id, body.quarter, body.checksum)
    return vat_returns.view(db, actor, object_id, body.quarter)


@router.post("/{object_id}/vat/releases/{release_id}/submitted", response_model=VatReturnOut,
             openapi_extra=policy.PRIVATE_ROUTE)
def submit_vat(object_id: int, release_id: int, body: VatSubmitIn, db: Session = DB,
               actor: UserProfile = Depends(require_admin)):
    """Vermerken, dass die Abrechnung im Portal der ESTV eingereicht ist – genau einmal."""
    row = vat_release.submit(db, actor, object_id, release_id, body.day)
    return vat_returns.view(db, actor, object_id, vr.quarter_of(row.quarter))


@router.get("/{object_id}/vat/releases/{release_id}/package", response_class=StreamingResponse,
            openapi_extra=policy.PRIVATE_ROUTE)
def vat_package_file(object_id: int, release_id: int, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Das Paket einer Freigabe als ZIP: Datei der ESTV, Posten, Journal, Belege und Prüfsummen."""
    p = vat_package.package(db, actor, object_id, release_id)
    return StreamingResponse(vat_package.stream(p), media_type="application/zip", headers={
        "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(vat_package.file_name(p))}"})
