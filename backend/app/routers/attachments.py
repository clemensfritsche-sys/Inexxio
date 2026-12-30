"""Der Korb nach aussen. Hochladen (nur Personal) gibt es nur noch für ein Bild, das kein
Dokument ist – die gezeichnete Unterschrift; jede andere Datei wird ein Dokument
(``routers/documents``). Ausgeliefert wird über einen unerratbaren Token – die Datei eines vertraulichen
Dokuments dazu nur mit gültiger Signatur (``attachments.sealed_url``)."""

from pathlib import Path

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..core.auth import require_employee
from ..core.actor import public
from ..core.database import DB
from ..domain.errors import NotFound
from ..models import Document, UserProfile
from ..services import access, attachments as attachments_svc, documents as docs_svc, paper_pdf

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


def _as_pdf(db: Session, doc: Document | None, *, own_name: bool, closed: bool) -> Response:
    if doc is None or doc.deleted_at is not None:
        raise NotFound("Dieses Dokument gibt es nicht als Papier.")
    html = paper_pdf.html_of(db, doc)
    name = Path(docs_svc.download_name(doc, closed=closed)).stem + ".pdf" if own_name else paper_pdf.name_of(html)
    # Gelesen ist alles: das Setzen dauert, und solange hält diese Anfrage keine Verbindung zur Datenbank.
    db.rollback()
    return Response(content=paper_pdf.render(html), media_type="application/pdf",
                    headers=paper_pdf.headers(name, closed=closed))


@router.get("/api/v1/attachments/{token}", dependencies=[public("link")])
def serve_attachment(
    token: str,
    s: str = Query("", max_length=400, description="Die Signatur der Adresse – nur bei der Datei eines vertraulichen Dokuments."),
    nr: int | None = Query(None, description="Objektnummer des Dokuments, zu dem die Datei gehört – danach heisst sie beim Herunterladen."),
    n: str = Query("", max_length=40, description="Die Marke der Seite einer Mail: die Datei heisst nach dem Dokument, ohne unsere Nummer."),
    pdf: bool = Query(False, description="Ein Papier aus unserer Vorlage (Rechnung, Offerte, AGB …) als PDF herunterladen (`pdf_url` des Dokuments)."),
    db: Session = DB,
):
    """Eine abgelegte Datei ausliefern – über ihren unerratbaren Schlüssel, die eines vertraulichen Dokuments nur
    über die befristete Adresse, die das Dokument ausgibt. ``nr`` setzt das ERP (``documents.erp_url``): gehört die
    Datei zu diesem Dokument, trägt sie seinen Namen; jede andere Nummer ändert nichts. ``n`` setzt die Seite einer Mail (``documents.outside_file``). ``pdf``: dasselbe Papier mit seinen Unterschriften als PDF (``services/paper_pdf``)."""
    att = attachments_svc.get_by_token(db, token)
    doc = docs_svc.of_file(db, att.id)
    closed = doc is not None and bool(access.closed(db, [doc]))
    if closed:
        attachments_svc.assert_seal(s, att, doc.viewers)
    if pdf:
        return _as_pdf(db, doc, own_name=nr is not None and doc is not None and doc.object_id == nr, closed=closed)
    said = None
    if doc is not None and doc.object_id == nr:
        said = docs_svc.download_name(doc, closed=closed)
    elif doc is not None and attachments_svc.may_name(n, token):
        said = docs_svc.outside_name(doc, closed=closed)
    return Response(content=attachments_svc.bytes_of(att), media_type=att.mime,
                    headers=attachments_svc.serve_headers(
                        att, public=not closed and docs_svc.is_public_file(db, att.id), closed=closed,
                        filename=said))
