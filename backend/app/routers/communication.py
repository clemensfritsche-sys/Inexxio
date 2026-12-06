"""Kommunikation – Nachricht anlegen, Postfächer, Abgleich (nur Personal)."""

from typing import Optional
from urllib.parse import urlencode

from fastapi import APIRouter, Body, Depends, Query
from fastapi.responses import RedirectResponse, Response
from sqlalchemy.orm import Session

from ..core.auth import require_employee
from ..core.oidc import require_tick
from ..core.config import get_settings
from ..core.actor import public
from ..core.database import DB
from ..models import UserProfile
from ..schemas.communication import (ChannelOut, MailboxOut, MessageIn, MessageOut,
                                     SyncOut, ViewersIn)
from ..services import communication as svc
from ..services import mailbox, portrait
from ..core import signed
from ..domain.errors import NotFound

router = APIRouter(prefix="/api/v1/erp/messages", tags=["communication"])
#: Die Rückkehr von Google – ohne Anmeldung (der Browser kommt von accounts.google.com);
#: wer da zurückkommt, sagt der signierte ``state``.
callback_router = APIRouter(prefix="/api/v1/mail", tags=["communication"])


@router.get("/channels", response_model=list[ChannelOut])
def list_channels(db: Session = DB,
                  _: UserProfile = Depends(require_employee)):
    """Die Kanäle, aus denen ich schreiben kann (Postfächer, Anruf, intern, Notiz)."""
    return svc.channels(db)


@router.get("/mailboxes", response_model=list[MailboxOut])
def mailboxes(company: Optional[int] = Query(None), db: Session = DB,
              user: UserProfile = Depends(require_employee)):
    """Das Postfach dieser (eigenen) Gesellschaft – Adresse, Zustand, darf ich verbinden?
    Persönliche Postfächer gibt es nicht; ohne ``company`` ist die Liste leer."""
    return mailbox.status(db, user, company)


@router.post("/mailboxes/{channel}/connect")
def connect(channel: str, db: Session = DB,
            user: UserProfile = Depends(require_employee)) -> dict[str, str]:
    """Die Adresse bei Google, an der die Zustimmung erteilt wird."""
    return {"url": mailbox.connect_url(db, channel, user)}


@router.delete("/mailboxes/{channel}", status_code=204)
def disconnect(channel: str, db: Session = DB,
               user: UserProfile = Depends(require_employee)) -> None:
    """Ein Postfach trennen – nur ein Admin; die Kontakt-E-Mail der Gesellschaft verschwindet mit."""
    mailbox.disconnect(db, channel, user)


@router.post("/{message_id}/resend", response_model=MessageOut)
def resend(message_id: int, db: Session = DB, user: UserProfile = Depends(require_employee)):
    """Eine Mail, die nicht hinausging, neu senden – sie wartet wieder auf ihr Postfach."""
    msg = svc.resend(db, message_id, user)
    return svc.load(db, [msg.id], user)[0]


@router.post("/{message_id}/viewers", response_model=MessageOut)
def set_viewers(message_id: int, data: ViewersIn, db: Session = DB,
                user: UserProfile = Depends(require_employee)):
    """**Das Schloss ändern** – wer die Nachricht sehen darf (``null`` = offen); nur wer sie
    geschrieben hat, und der Admin (``services/viewers``)."""
    from ..services import viewers
    msg = svc.readable(db, message_id, user)
    viewers.change(db, msg, data.viewers, user)
    db.flush()
    return svc.load(db, [msg.id], user)[0]


@callback_router.post("/push", status_code=204, include_in_schema=False,
                      dependencies=[Depends(require_tick)])
def push(envelope: dict = Body(...), db: Session = DB) -> Response:
    """Gmail meldet über Pub/Sub, dass in einem Postfach etwas Neues ist – es wird abgeholt."""
    import base64
    import json
    data = (envelope.get("message") or {}).get("data") or ""
    try:
        note = json.loads(base64.b64decode(data + "=" * (-len(data) % 4)) or b"{}")
    except ValueError:
        note = {}
    if isinstance(note, dict) and note.get("emailAddress"):
        mailbox.push(db, str(note["emailAddress"]))
    return Response(status_code=204)


@router.post("/sync", response_model=SyncOut)
def sync(db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Die Postfächer abgleichen und Fälliges senden (je Lauf höchstens 20 – so geht ein
    Rundschreiben nach und nach hinaus) – abgeglichen höchstens alle 30 Sekunden je
    Postfach. Ruft das ERP, solange es offen ist; ohne Anbindung ein No-op. Ein Postfach,
    das Gmail selbst meldet (Push), holt der Browser nicht ab – er erfährt über ``latest``,
    dass etwas Neues da ist. Ohne offenen Browser tut dasselbe der Takt (``services/tick``)."""
    from sqlalchemy import func
    from ..models import Message
    new, sent = mailbox.sync_all(db, browser=True)
    latest = db.query(func.max(Message.id)).scalar() or 0
    return SyncOut(new=new, sent=sent, latest=latest)


@callback_router.get("/callback", include_in_schema=False, dependencies=[public("link")])
def callback(code: str = "", state: str = "", error: str = "",
             db: Session = DB) -> RedirectResponse:
    """Rückkehr von Google nach der Zustimmung – verbindet das Postfach und führt zurück ins ERP."""
    problem = ("Die Verbindung wurde bei Google abgebrochen." if error or not code
               else mailbox.callback(db, code, state))
    query = urlencode({"mail": problem or "ok"})
    return RedirectResponse(f"{get_settings().frontend_base_url.rstrip('/')}/erp?{query}",
                            status_code=303)


@callback_router.get("/portrait/{name}", include_in_schema=False)
def portrait_image(name: str) -> Response:
    """Das Bild in der Unterschrift einer Mail – einmal gerechnet, dann vom CDN gehalten
    (``….jpg``; ältere Mails fragen ``….gif`` und bekommen dasselbe Bild)."""
    token, dot, ext = name.rpartition(".")
    if not dot or ext not in ("jpg", "gif"):
        raise NotFound("Dieses Bild gibt es nicht.")
    try:
        data, final = portrait.image(token)
    except signed.BadLink:
        raise NotFound("Dieses Bild gibt es nicht.")
    age = 31_536_000 if final else 300
    return Response(data, media_type="image/jpeg",
                    headers={"Cache-Control": f"public, max-age={age}, s-maxage={age}"})


# Die offenen Nachrichten je Person zählt ``GET /erp/todo`` mit (``services/todo``) – EINE
# Zahl am Symbol für alles, was zu tun ist.


@router.get("/{message_id}/attachments/{index}")
def attachment(message_id: int, index: int, db: Session = DB,
               user: UserProfile = Depends(require_employee)) -> Response:
    """**Ein Anhang zum Öffnen im Entwurf** – die Datei, wie sie kam (``mailbox.attachment``).
    Ausgeliefert als Download in einem Sandkasten: angezeigt wird sie im Entwurf."""
    from urllib.parse import quote
    msg = svc.readable(db, message_id, user)
    raw, mime, name = mailbox.attachment(db, msg, index)
    db.flush()
    return Response(content=raw, media_type=mime, headers={
        "Content-Security-Policy": "sandbox", "X-Content-Type-Options": "nosniff",
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


# Den Verlauf liest ``GET /erp/history/{object_id}`` (``services/history``) – EIN Verlauf
# für jeden Datensatz, in Seiten; Nachrichten sind ein Teil davon.


@router.post("", response_model=MessageOut)
def create(
    data: MessageIn,
    db: Session = DB,
    user: UserProfile = Depends(require_employee),
):
    """Eine Nachricht anlegen – Mail, Rundschreiben, Newsletter, Anruf, intern, Notiz oder Erinnerung; eine Mail geht nach dem Speichern hinaus."""
    msg = svc.create(db, data, user)
    db.flush()
    return next(m for m in svc.load(db, [msg.id], user))
