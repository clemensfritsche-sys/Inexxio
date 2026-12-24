"""Der Korb nach aussen. Hochladen (nur Personal) gibt es nur noch für ein Bild, das kein
Dokument ist – die gezeichnete Unterschrift; jede andere Datei wird ein Dokument
(``routers/documents``). Ausgeliefert wird über einen unerratbaren Token – die Datei eines vertraulichen
Dokuments dazu nur mit gültiger Signatur (``attachments.sealed_url``)."""

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..core.auth import require_employee
from ..core.actor import public
from ..core.database import DB
from ..models import UserProfile
from ..services import access, attachments as attachments_svc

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
def serve_attachment(
    token: str,
    s: str = Query("", max_length=400, description="Die Signatur der Adresse – nur bei der Datei eines vertraulichen Dokuments."),
    nr: int | None = Query(None, description="Objektnummer des Dokuments, zu dem die Datei gehört – danach heisst sie beim Herunterladen."),
    db: Session = DB,
):
    """Eine abgelegte Datei ausliefern – über ihren unerratbaren Schlüssel, die eines vertraulichen Dokuments nur
    über die befristete Adresse, die das Dokument ausgibt. ``nr`` setzt das ERP (``documents.erp_url``): gehört die
    Datei zu diesem Dokument, trägt sie seinen Namen; jede andere Nummer ändert nichts."""
    from ..services import documents as docs
    att = attachments_svc.get_by_token(db, token)
    doc = docs.of_file(db, att.id)
    closed = doc is not None and bool(access.closed(db, [doc]))
    if closed:
        attachments_svc.assert_seal(s, att, doc.viewers)
    name = docs.download_name(doc, closed=closed) if doc is not None and doc.object_id == nr else None
    return Response(content=attachments_svc.bytes_of(att), media_type=att.mime,
                    headers=attachments_svc.serve_headers(
                        att, public=not closed and docs.is_public_file(db, att.id), closed=closed,
                        filename=name))
