"""Die Geräteseite der Website – was der QR am Schild öffnet (``services/device``). Ohne Anmeldung, nur lesend; wer Nummer
und Code nicht hat, erfährt nicht einmal, ob es die Nummer gibt."""

from fastapi import APIRouter, Request, Response
from sqlalchemy.orm import Session

from ..core.actor import public
from ..core.database import DB
from ..domain.errors import NotFound, TooMany
from ..models import Attachment
from ..schemas.device import DeviceOut, DevicePart
from ..services import articles, attachments, device, inquiry, sales, visitor

router = APIRouter(prefix="/api/v1/public/device", tags=["website"])

#: Papiere je Absender und Stunde – ein Papier aus unserer Vorlage zu setzen, braucht Rechenzeit.
PAPER_LIMIT = 60


@router.get("/{number}/{code}", response_model=DeviceOut, dependencies=[public("web")])
def read_device(number: str, code: str, request: Request, response: Response, lang: str = "de", db: Session = DB):
    """Ein Gerät mit Nummer und Code vom Schild: Typ, Anleitung, Erklärung und die Teile dazu."""
    response.headers["Cache-Control"] = "no-store"
    out = device.view(db, device.find(db, request, number, code), inquiry.lang_of(lang))
    return {**out, "parts": [DevicePart(number=p.number, slug=p.slug, name=p.name, sentence=p.sentence, price=p.price,
                                        picture=p.pictures[0][1]) for p in out["parts"]]}


@router.get("/{number}/{code}/picture-{width}-{mark}.jpg", dependencies=[public("web")], response_class=Response,
            responses={200: {"content": {"image/jpeg": {}}}})
def device_picture(number: str, code: str, width: int, mark: str, request: Request, db: Session = DB):
    """Das Bild zum Gerät. ``mark`` wechselt mit der Datei."""
    return Response(device.picture(db, device.find(db, request, number, code), width), media_type="image/jpeg",
                    headers={"Cache-Control": "private, max-age=86400"})


@router.get("/{number}/{code}/model-{mark}.glb", dependencies=[public("web")], response_class=Response,
            responses={200: {"content": {sales.MODEL_MIME: {}}}})
def device_model(number: str, code: str, mark: str, request: Request, db: Session = DB):
    """Das grobe 3D-Modell zum Gerät."""
    found = device.find(db, request, number, code)
    row = sales.of(db, articles.get(db, found.article_object_id))
    if row is None or row.model_file_id is None:
        raise NotFound("Zu diesem Gerät gibt es kein 3D-Modell.")
    return Response(attachments.bytes_of(db.get(Attachment, row.model_file_id)), media_type=sales.MODEL_MIME,
                    headers={"Cache-Control": "private, max-age=86400"})


@router.get("/{number}/{code}/{key}-{mark}.pdf", dependencies=[public("web")], response_class=Response,
            responses={200: {"content": {"application/pdf": {}}}})
def device_paper(number: str, code: str, key: str, mark: str, request: Request, db: Session = DB):
    """Die Anleitung (``manual``) oder die Konformitätserklärung (``conformity``) zum Gerät."""
    found = device.find(db, request, number, code)
    if not visitor.allow_sender("device-paper", request, PAPER_LIMIT):
        raise TooMany("Zu viele Papiere in kurzer Zeit. Bitte später noch einmal oder rufen Sie uns an.")
    raw, mime, headers = device.paper(db, found, key)
    return Response(raw, media_type=mime, headers=headers)
