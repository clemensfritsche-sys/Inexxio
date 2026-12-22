"""Der Korb nach aussen. Hochladen (nur Personal) gibt es nur noch für ein Bild, das kein
Dokument ist – die gezeichnete Unterschrift; jede andere Datei wird ein Dokument
(``routers/documents``). Ausgeliefert wird über einen unerratbaren Token."""

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..core.auth import require_employee
from ..core.actor import public
from ..core.database import DB
from ..models import UserProfile
from ..services import attachments as attachments_svc

router = APIRouter(tags=["attachments"])


class UploadResult(BaseModel):
    #: Die Nummer des Bildes; die ``url`` ist, wie man es zeigt.
    id: int
    url: str


@router.post("/api/v1/erp/attachments", response_model=UploadResult, status_code=201)
def upload_attachment(
    file: UploadFile = File(..., description="Das Bild (höchstens 20 MB; abgelegt als JPEG)."),
    db: Session = DB,
    user: UserProfile = Depends(require_employee),
):
    """Ein Bild ablegen, das kein Dokument ist (die gezeichnete Unterschrift) – jede andere Datei wird ein Dokument."""
    raw = file.file.read()
    att = attachments_svc.store_image(db, raw, file.filename)
    db.flush()
    return UploadResult(id=att.id, url=attachments_svc.public_url(att))


@router.get("/api/v1/attachments/{token}", dependencies=[public("link")])
def serve_attachment(token: str, db: Session = DB):
    """Ein abgelegtes Bild ausliefern – über seinen unerratbaren Schlüssel."""
    from ..services import documents as docs
    att = attachments_svc.get_by_token(db, token)
    return Response(content=attachments_svc.bytes_of(att), media_type=att.mime,
                    headers=attachments_svc.serve_headers(
                        att, public=docs.is_public_file(db, att.id)))
