"""Diktieren (nur Personal) – live über einen WebSocket, oder eine Aufnahme am Stück (``services/dictation``)."""

from fastapi import APIRouter, Depends, File, Form, UploadFile, WebSocket
from sqlalchemy.orm import Session

from ..core.auth import require_employee
from ..core.database import DB
from ..models import UserProfile
from ..schemas.assistant import SpokenOut
from ..services import dictation

router = APIRouter(prefix="/api/v1/erp/dictation", tags=["assistent"])


@router.websocket("/live")
async def live(ws: WebSocket) -> None:
    """**Mitschreiben** – wer spricht, sagt die erste Nachricht (das Token steht nie in der Adresse)."""
    await dictation.live(ws)


@router.post("", response_model=SpokenOut)
def whole(file: UploadFile = File(..., description="Die Aufnahme oder Tondatei (höchstens 14 MB)"),
          seconds: float = Form(0, ge=0, le=36_000, description="Wie lange sie dauert, in Sekunden (0 = unbekannt)"),
          db: Session = DB, user: UserProfile = Depends(require_employee)):
    """**Eine Aufnahme am Stück abschreiben** – eine Tondatei, oder das Diktat, dessen Leitung abriss."""
    raw = file.file.read(dictation.MAX_WHOLE + 1)
    return SpokenOut(text=dictation.whole(db, raw, file.content_type or "", file.filename or "Aufnahme", seconds, user))
