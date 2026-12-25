"""Übrige Mails – was in Gmail liegt und nicht im ERP steht (``services/mail_rest``). Die KI ruft hier nichts."""

from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..core.auth import require_employee
from ..core.database import DB
from ..models import UserProfile
from ..schemas.communication import OriginalOut, RestDetail, RestPage, RestSenderIn, RestTaken, RestTakeIn
from ..services import communication as comm
from ..services import mail_rest as svc

router = APIRouter(prefix="/api/v1/erp/messages", tags=["communication"])
#: Bilder von aussen nur auf Wunsch: der Absender kann sehen, dass seine Mail geöffnet wurde.
PICTURES = Query(False, description="true = der Server holt auch die Bilder von aussen.")


@router.get("/mailboxes/{channel}/rest", response_model=RestPage)
def list_rest(channel: str, spam: bool = Query(False, description="true = der Spam, sonst das Übrige."),
              q: str = Query("", max_length=200, description="Suchwörter, wie in Gmail."),
              page: Optional[str] = Query(None, max_length=200, description="Die nächste Seite (`next` der vorigen)."),
              db: Session = DB, user: UserProfile = Depends(require_employee)):
    """Die übrigen Mails eines Postfachs – gelesen aus Gmail, nichts gespeichert."""
    return svc.listing(db, channel, user, spam=spam, q=q, page=page)


@router.get("/mailboxes/{channel}/rest/{gmail_id}", response_model=RestDetail)
def read_rest(channel: str, gmail_id: str, db: Session = DB, user: UserProfile = Depends(require_employee)):
    """Eine übrige Mail öffnen."""
    return svc.detail(db, channel, gmail_id, user)


@router.get("/mailboxes/{channel}/rest/{gmail_id}/original", response_model=OriginalOut)
def rest_original(channel: str, gmail_id: str, pictures: bool = PICTURES, db: Session = DB,
                  user: UserProfile = Depends(require_employee)):
    """Eine übrige Mail, wie sie kam."""
    return svc.original(db, channel, gmail_id, user, pictures)


@router.get("/mailboxes/{channel}/rest/{gmail_id}/attachments/{index}")
def rest_attachment(channel: str, gmail_id: str, index: int, db: Session = DB,
                    user: UserProfile = Depends(require_employee)) -> Response:
    """Ein Anhang einer übrigen Mail – als Download im Sandkasten, geöffnet im Entwurf eines Dokuments."""
    return download(*svc.attachment(db, channel, gmail_id, index, user))


@router.post("/mailboxes/{channel}/rest/{gmail_id}/take", response_model=RestTaken)
def take_rest(channel: str, gmail_id: str, data: RestTakeIn, db: Session = DB,
              user: UserProfile = Depends(require_employee)):
    """Eine übrige Mail ins ERP holen."""
    return svc.take(db, channel, gmail_id, user, data.always)


@router.put("/mailboxes/{channel}/senders", status_code=204)
def decide_sender(channel: str, data: RestSenderIn, db: Session = DB,
                  user: UserProfile = Depends(require_employee)) -> None:
    """Über einen Absender entscheiden – künftig immer ins ERP, nie, oder wieder die gewöhnliche Regel."""
    svc.set_sender(db, channel, data.address, data.keep, user)


@router.get("/{message_id}/original", response_model=OriginalOut)
def message_original(message_id: int, pictures: bool = PICTURES, db: Session = DB,
                     user: UserProfile = Depends(require_employee)):
    """Eine Mail aus dem Verlauf, wie sie kam."""
    return svc.original_of(db, comm.readable(db, message_id, user), pictures)


def download(raw: bytes, mime: str, name: str) -> Response:
    """Eine fremde Datei: nie angezeigt, immer als Download im Sandkasten."""
    return Response(content=raw, media_type=mime, headers={
        "Content-Security-Policy": "sandbox", "X-Content-Type-Options": "nosniff",
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})
