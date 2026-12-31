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
from ..schemas.communication import (ChannelOut, MailboxOut, MailLetterOut, MailPreview, MessageHit, MessageIn, MessageOut,
                                     DismissIn, LatestOut, MailWriteIn, MailWriteOut, OpenIn, ViewersIn)
from ..services import communication as svc
from ..services import handgriff, mail_layout, mail_write, mailbox, message_search, portrait
from ..domain.errors import NotFound

router = APIRouter(prefix="/api/v1/erp/messages", tags=["communication"])
#: Die Rückkehr von Google – ohne Anmeldung (der Browser kommt von accounts.google.com);
#: wer da zurückkommt, sagt der signierte ``state``.
callback_router = APIRouter(prefix="/api/v1/mail", tags=["communication"])


@router.get("/channels", response_model=list[ChannelOut])
def list_channels(db: Session = DB,
                  me: UserProfile = Depends(require_employee)):
    """Die Kanäle, aus denen ich schreiben kann (Postfächer mit Gruss und Unterschrift, Anruf, intern, Notiz)."""
    return svc.channels(db, me)


@router.get("/letter", response_model=MailLetterOut)
def mail_letter(channel: str = Query(description="Das Postfach («c» und die Objektnummer der Gesellschaft), wie in /channels."),
                to: list[int] = Query(default=[], description="Objektnummern der Personen im «An»."),
                documents: list[int] = Query(default=[], description="Objektnummern der Dokumente, die sie trägt."),
                order: Optional[int] = Query(None, description="Objektnummer des Auftrags, dessen Papier sie stellt."),
                db: Session = DB, me: UserProfile = Depends(require_employee)):
    """Womit eine Mail an diese Personen beginnt und endet – Sprache, Anrede und Gruss, wie sie hinausgeht."""
    return svc.letter(db, channel, to, documents, order, me)


@router.get("/mailboxes", response_model=list[MailboxOut])
def mailboxes(company: Optional[int] = Query(None, description="Objektnummer einer eigenen Gesellschaft."),
              person: Optional[int] = Query(None, description="Objektnummer der Person – nur die eigene."),
              db: Session = DB, user: UserProfile = Depends(require_employee)):
    """Das Postfach dieser (eigenen) Gesellschaft oder das eigene persönliche – Adresse, Zustand, darf ich verbinden?"""
    return mailbox.status(db, user, company, person)


@router.post("/mailboxes/{channel}/connect")
def connect(channel: str, db: Session = DB,
            user: UserProfile = Depends(require_employee)) -> dict[str, str]:
    """Die Adresse bei Google, an der die Zustimmung erteilt wird."""
    return {"url": mailbox.connect_url(db, channel, user)}


@router.delete("/mailboxes/{channel}", status_code=204)
def disconnect(channel: str, db: Session = DB,
               user: UserProfile = Depends(require_employee)) -> None:
    """Ein Postfach trennen – das der Gesellschaft ein Admin (ihre Kontakt-E-Mail verschwindet mit), das persönliche die Person selbst."""
    mailbox.disconnect(db, channel, user)


@router.post("/{message_id}/resend", response_model=MessageOut)
def resend(message_id: int, db: Session = DB, user: UserProfile = Depends(require_employee)):
    """Eine Mail, die nicht hinausging, neu senden – sie wartet wieder auf ihr Postfach."""
    msg = svc.resend(db, message_id, user)
    return svc.load(db, [msg.id], user)[0]


@router.post("/{message_id}/retract", status_code=204)
def retract(message_id: int, db: Session = DB, user: UserProfile = Depends(require_employee)) -> None:
    """Eine Notiz zurücknehmen – nur wer sie schrieb, und der Admin; berichtigen heisst zurücknehmen und neu schreiben."""
    svc.retract(db, message_id, user)


@router.get("/search", response_model=list[MessageHit])
def search(q: str = Query("", max_length=200, description="Wörter aus Betreff oder Text; alle müssen vorkommen, ab drei Zeichen."),
           db: Session = DB, user: UserProfile = Depends(require_employee)):
    """Nachrichten und Notizen nach Wörtern suchen – die neuesten Fundstellen mit ihrem Datensatz."""
    return message_search.search(db, q, user)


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


@router.post("/{message_id}/open", response_model=MessageOut)
def open_message(message_id: int, data: OpenIn, db: Session = DB, user: UserProfile = Depends(require_employee)):
    """Eine persönliche Mail für alle öffnen – nur diese oder das ganze Gespräch; ab dann steht sie überall wie jede andere."""
    msg = svc.open_to_all(db, message_id, user, data.whole)
    return svc.load(db, [msg.id], user)[0]


@router.post("/{message_id}/dismiss", status_code=204)
def dismiss_message(message_id: int, data: DismissIn, db: Session = DB,
                    user: UserProfile = Depends(require_employee)) -> None:
    """Eine Mail aus dem ERP nehmen («Gehört nicht ins ERP») – in Gmail bleibt sie; auf Wunsch kommt der Absender nie mehr herein."""
    svc.dismiss(db, message_id, user, data.never)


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


@router.get("/latest", response_model=LatestOut)
def latest(db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Die Nummer der jüngsten Nachricht – steigt sie, ist etwas Neues da (abgeholt haben es
    Gmails Meldung oder der Takt; der Browser gleicht nichts ab)."""
    return LatestOut(latest=svc.latest(db))


@callback_router.get("/callback", include_in_schema=False, dependencies=[public("link")])
def callback(code: str = "", state: str = "", error: str = "",
             db: Session = DB) -> RedirectResponse:
    """Rückkehr von Google nach der Zustimmung – verbindet das Postfach und führt zurück ins ERP."""
    problem = ("Die Verbindung wurde bei Google abgebrochen." if error or not code
               else mailbox.callback(db, code, state))
    query = urlencode({"mail": problem or "ok"})
    return RedirectResponse(f"{get_settings().frontend_base_url.rstrip('/')}/erp?{query}",
                            status_code=303)


@callback_router.get("/portrait/{name}", include_in_schema=False, dependencies=[public("link")])
def portrait_image(name: str, db: Session = DB) -> Response:
    """Das Foto einer Unterschrift (``services/portrait``). Was es nicht (mehr) gibt – das Foto einer Person, die nicht mehr
    hier arbeitet, das Bild einer Mail von früher (``….jpg``, noch ältere ``….gif``) –, zeigt das Zeichen des Hauses."""
    stem, _, kind = name.rpartition(".")
    if kind not in ("png", "jpg", "gif"):
        raise NotFound("Dieses Bild gibt es nicht.")
    keep = {"Cache-Control": "public, max-age=86400, s-maxage=86400"}
    raw = portrait.picture(db, stem) if kind == "png" else None
    if raw is not None:
        return Response(content=raw, media_type="image/png", headers={**keep, "X-Content-Type-Options": "nosniff"})
    target = get_settings().frontend_base_url.rstrip("/") + mail_layout.SIGNET
    return RedirectResponse(target, status_code=302, headers=keep)


@callback_router.get("/picture/{name}", include_in_schema=False, dependencies=[public("link")])
def letter_picture(name: str) -> Response:
    """Ein Bild aus dem Text einer Mail (``mail_layout.PICTURES``), wie das ERP sie zeigt – die Mail selbst trägt es."""
    raw = mail_layout.picture_file(name)
    if raw is None:
        raise NotFound("Dieses Bild gibt es nicht.")
    return Response(content=raw, media_type="image/jpeg", headers={
        "Cache-Control": "public, max-age=86400, s-maxage=86400", "X-Content-Type-Options": "nosniff"})


# Die offenen Nachrichten je Person zählt ``GET /erp/todo`` mit (``services/todo``) – EINE
# Zahl am Symbol für alles, was zu tun ist.


@router.get("/{message_id}/attachments/{index}")
def attachment(message_id: int, index: int, db: Session = DB,
               user: UserProfile = Depends(require_employee)) -> Response:
    """**Ein Anhang zum Öffnen im Entwurf** – die Datei, wie sie kam (``mailbox.attachment``).
    Ausgeliefert als Download in einem Sandkasten: angezeigt wird sie im Entwurf."""
    from .mail_rest import download
    msg = svc.readable(db, message_id, user)
    raw, mime, name = mailbox.attachment(db, msg, index)
    db.flush()
    return download(raw, mime, name)


# Den Verlauf liest ``GET /erp/history/{object_id}`` (``services/history``) – EIN Verlauf
# für jeden Datensatz, in Seiten; Nachrichten sind ein Teil davon.


@router.post("", response_model=MessageOut)
def create(
    data: MessageIn,
    proposal: Optional[int] = Query(None, description="Der Vorschlag, aus dem sie kommt – mit ihr erledigt, genau einmal."),
    db: Session = DB,
    user: UserProfile = Depends(require_employee),
):
    """Eine Nachricht anlegen – Mail, Rundschreiben, Newsletter, Anruf, intern, Notiz oder Erinnerung; eine Mail geht nach dem Speichern hinaus."""
    if proposal is not None:        # zuerst: ist er schon erledigt, entsteht keine zweite Nachricht
        handgriff.settle(db, user, proposal, None)
    msg = svc.create(db, data, user)
    db.flush()
    return next(m for m in svc.load(db, [msg.id], user))


@router.post("/write", response_model=MailWriteOut, openapi_extra={"x-draft": True})
def write_mail(data: MailWriteIn, db: Session = DB, user: UserProfile = Depends(require_employee)):
    """Den Text einer Mail entwerfen (KI) – er steht danach in der Eingabe; nichts gespeichert, nichts gesendet."""
    return MailWriteOut(text=mail_write.write(db, user, data))


@router.post("/preview", response_model=MailPreview, openapi_extra={"x-draft": True})
def preview(
    data: MessageIn,
    db: Session = DB,
    user: UserProfile = Depends(require_employee),
):
    """Die Vorschau einer Mail – genau so, wie sie hinausginge (dieselbe Anlage, zurückgerollt); nichts gespeichert, nichts gesendet."""
    html = svc.preview(db, data, user)
    db.rollback()
    return MailPreview(html=html)
