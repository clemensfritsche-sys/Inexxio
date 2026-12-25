"""►►► **Übrige Mails** – was in Gmail liegt und nicht im ERP steht (U86): Newsletter, Passwort-Mails, Spam. ◄◄◄

Gelesen im Augenblick, **nichts wird gespeichert**: Gmail minus das, was schon im Verlauf steht. Das eigene Postfach liest
nur die Person selbst, das der Gesellschaft nur der Admin. Ins ERP kommt eine Mail erst, wenn ein Mensch sie holt
(``take``); wie es mit ihrem Absender weitergeht, sagt ``mail_place.decide``. **Die KI liest hier nie**
(``services/handgriff`` lässt den Router aus).
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parseaddr
from typing import Any, Optional
from urllib.parse import urlsplit

import httpx
from sqlalchemy.orm import Session

from ..core import outside
from ..domain import communication as dc
from ..domain import policy
from ..domain.errors import Conflict, Forbidden, NotFound, Unavailable
from ..models import Mailbox, Message, MessageCopy, UserProfile
from ..schemas.communication import Attachment, RestDetail, RestLink, RestMail, RestPage, RestTaken
from . import mail_place, mailbox, viewers
from .mail_parse import _attachments, _decode, _parts, text_and_quote
from .people import normalize_email

#: So viele Zeilen hat eine Seite; so viele Seiten von Gmail liest ein Aufruf höchstens, um sie zu füllen.
PAGE, READ_PAGES = 20, 4
_RECEIVED = "-in:sent -in:drafts -in:chats -in:trash -in:spam"
_BUSY = "Gmail antwortet gerade nicht – bitte später noch einmal."


def _open(db: Session, channel: str, who: UserProfile) -> tuple[Mailbox, str]:
    """Das Postfach und sein Zugang – nur für die Person selbst, beim Haus nur für den Admin."""
    if dc.person_of(channel) is not None:
        if not policy.is_staff(who) or who.object_id != dc.person_of(channel):
            raise Forbidden("Ein persönliches Postfach liest nur die Person selbst.")
    else:
        policy.require(who, "mail.rest", None)
        if mailbox.company(db, channel) is None:
            raise NotFound("Dieses Postfach gibt es nicht.")
    mb = mailbox.usable(db, channel)
    token = mailbox._access(mb) if mb is not None else None
    if mb is None or token is None:
        raise Conflict("Das Postfach ist gerade nicht verbunden.", code="mailbox")
    return mb, token


def _call(token: str, path: str, **params: Any) -> dict[str, Any]:
    try:
        r = mailbox._get(token, path, **params)
    except httpx.HTTPError as exc:
        raise Unavailable(_BUSY) from exc
    if r.status_code == 404:
        raise NotFound("Diese Mail gibt es in Gmail nicht mehr.")
    if r.status_code != 200:
        raise Unavailable(_BUSY)
    return r.json()


def _head(raw: dict[str, Any]) -> dict[str, str]:
    return {h["name"].lower(): h["value"] for h in (raw.get("payload") or {}).get("headers", [])}


def _line(raw: dict[str, Any]) -> dict[str, Any]:
    import html
    head = _head(raw)
    name, address = parseaddr(head.get("from", ""))
    return {"id": raw["id"], "sender": name or address, "address": normalize_email(address),
            "subject": dc.subject_line(head.get("subject")) or dc.NO_SUBJECT,
            "at": datetime.fromtimestamp(int(raw.get("internalDate", 0)) / 1000, timezone.utc),
            "snippet": html.unescape(raw.get("snippet") or "")}


def listing(db: Session, channel: str, who: UserProfile, *, spam: bool = False, q: str = "",
            page: Optional[str] = None) -> RestPage:
    """Die neuesten übrigen Mails – seitenweise, ohne die, die im ERP stehen."""
    _, token = _open(db, channel, who)
    query = " ".join(x for x in ("in:spam" if spam else _RECEIVED, q.strip()) if x)
    out: list[RestMail] = []
    for _ in range(READ_PAGES):
        params: dict[str, Any] = {"q": query, "maxResults": PAGE, "includeSpamTrash": "true" if spam else "false"}
        if page:
            params["pageToken"] = page
        found = _call(token, "messages", **params)
        ids = [m["id"] for m in found.get("messages", [])]
        out += _unknown(db, channel, token, ids, who)
        page = found.get("nextPageToken")
        if not page or len(out) >= PAGE:
            break
    return RestPage(mails=out, next=page)


def _unknown(db: Session, channel: str, token: str, ids: list[str], who: UserProfile) -> list[RestMail]:
    """Von diesen die, die ``who`` nicht im ERP sieht – erkannt am Ort, sonst an der Kennung der Mail."""
    here = {g for g, msg in db.query(MessageCopy.gmail_id, Message).join(Message, Message.id == MessageCopy.message_id)
            .filter(MessageCopy.channel == channel, MessageCopy.gmail_id.in_(ids), Message.is_active.is_(True))
            if viewers.sees_message(who, msg)}
    left = [i for i in ids if i not in here]
    if not left:
        return []
    with ThreadPoolExecutor(8) as pool:
        raws = [r for r in pool.map(lambda i: _peek(token, i), left) if r is not None]
    rfc = {(_head(r).get("message-id") or "").strip()[:255]: r["id"] for r in raws}
    known = {rfc[m.rfc_id] for m in db.query(Message).filter(
        Message.rfc_id.in_([k for k in rfc if k]), Message.is_active.is_(True)) if viewers.sees_message(who, m)}
    return [RestMail(**_line(r)) for r in raws if r["id"] not in known]


def _peek(token: str, gmail_id: str) -> Optional[dict[str, Any]]:
    """Der Kopf einer Mail für die Liste – ``None``: inzwischen in Gmail gelöscht."""
    try:
        return _call(token, f"messages/{gmail_id}", format="metadata", metadataHeaders=["From", "Subject", "Message-ID"])
    except NotFound:
        return None


#: Ein Wort, nach dem ein Code steht – ohne eines ist eine Zahl einfach eine Zahl.
_CODE_WORD = re.compile(r"code|pin\b|otp|bestätigung|verif|sicherheit|security|einmal", re.I)
_CODE = re.compile(r"(?<![\w./:=&?%-])(\d{3}[ -]\d{3}|\d{4,8}|(?=[A-Z0-9-]*\d)[A-Z0-9]{3,4}-[A-Z0-9]{3,4})(?![\w/%=-])")
_LINK = re.compile(r"(?P<text>[^\n<>]{0,80}?)[ \t]*<(?P<url>https?://[^<>\s]+)>")
#: So viele Knöpfe stehen da – der Rest ist Beiwerk (Fuss, soziale Netze).
LINKS = 12


def codes(subject: str, body: str) -> list[str]:
    """Die Codes einer Mail zum Kopieren – nur, wo die Mail von einem Code spricht; eine Jahreszahl ist keiner."""
    text = re.sub(r"<https?://[^<>\s]+>|https?://\S+", " ", f"{subject}\n{body}")
    if not _CODE_WORD.search(text):
        return []
    found = [m for m in _CODE.findall(text) if not re.fullmatch(r"(19|20)\d\d", m)]
    return list(dict.fromkeys(found))[:3]


def host_of(url: str) -> str:
    """►► **Wohin ein Link wirklich führt** – leer: das lässt sich nicht sicher sagen, dann steht er nicht da. ◄◄ Der
    Browser liest «\\» als «/», und vor einem «@» steht nur ein Name: beides täuscht eine fremde Domain vor. Eine Domain
    mit fremden Buchstaben steht in ihrer Form mit «xn--»."""
    try:
        at = urlsplit(url)
        host = (at.hostname or "").encode("idna").decode("ascii")
    except ValueError:
        return ""
    if "\\" in url or "@" in at.netloc or not url.isprintable() or not re.fullmatch(r"[a-z0-9.-]+", host):
        return ""
    return host.removeprefix("www.")


def links(body: str) -> tuple[str, list[RestLink]]:
    """Der Text ohne die Adressen dahinter, und die Links einzeln – jeder mit der Domain, zu der er führt."""
    found: dict[str, RestLink] = {}
    for m in _LINK.finditer(body):
        url = m["url"]
        host = host_of(url)
        if host and url not in found:
            found[url] = RestLink(text=" ".join(m["text"].split()) or host, url=url, host=host)
    return _LINK.sub(lambda m: m["text"], body), list(found.values())[:LINKS]


def _mail(token: str, gmail_id: str) -> dict[str, Any]:
    outside.now("Gmail")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", gmail_id):
        raise NotFound("Diese Mail gibt es nicht.")
    raw = _call(token, f"messages/{gmail_id}", format="full")
    if {"SENT", "DRAFT"} & set(raw.get("labelIds") or []):
        raise NotFound("Unter «Übrige Mails» steht nur, was hereinkam.")
    return raw


def detail(db: Session, channel: str, gmail_id: str, who: UserProfile) -> RestDetail:
    """Eine übrige Mail, wie sie dasteht. Aus dem Spam nur als Text: kein Link, kein Knopf."""
    mb, token = _open(db, channel, who)
    raw = _mail(token, gmail_id)
    spam = "SPAM" in (raw.get("labelIds") or [])
    text, quote = text_and_quote(raw.get("payload") or {})
    body, found = links("\n\n".join(x for x in (text, quote) if x))
    line = _line(raw)
    return RestDetail(**line, to=_head(raw).get("to", ""), body=body, links=[] if spam else found,
                      codes=[] if spam else codes(line["subject"], body), spam=spam,
                      attachments=[] if spam else [Attachment(**a) for a in _attachments(raw.get("payload") or {})],
                      keep=mail_place.decision(db, mb.channel, line["address"]))


def _html(raw: dict[str, Any]) -> str:
    return next((t for p in _parts(raw.get("payload") or {})
                 if p.get("mimeType") == "text/html" and not p.get("filename") and (t := _decode(p))), "")


def original(db: Session, channel: str, gmail_id: str, who: UserProfile) -> str:
    """Die Mail, wie sie kam – für den Rahmen ohne Skript (``communication/original.tsx``); aus dem Spam nicht."""
    _, token = _open(db, channel, who)
    raw = _mail(token, gmail_id)
    return "" if "SPAM" in (raw.get("labelIds") or []) else _html(raw)


def original_of(db: Session, msg: Message) -> str:
    """Dasselbe für eine Mail im Verlauf (wer sie sieht, hat der Aufrufer geprüft) – ohne Anmeldecode und ohne den Link,
    der für die Kundschaft handelt."""
    from . import login_link, mail_link
    token, gid = mailbox._where(db, msg)
    if token is None:
        raise Conflict("Das Postfach ist gerade nicht verbunden.", code="mailbox")
    return mail_link.without(db, login_link.without_code(_html(_call(token, f"messages/{gid}", format="full"))))[0]


def attachment(db: Session, channel: str, gmail_id: str, index: int, who: UserProfile) -> tuple[bytes, str, str]:
    """Ein Anhang – ``(Bytes, Sorte, Name)``; abgelegt wird er erst mit «Freigeben» im Entwurf des Dokuments."""
    _, token = _open(db, channel, who)
    raw = _mail(token, gmail_id)
    items = _attachments(raw.get("payload") or {})
    if "SPAM" in (raw.get("labelIds") or []) or not 0 <= index < len(items):
        raise NotFound("Diesen Anhang gibt es nicht.")
    data, mime = mailbox._file(token, gmail_id, items[index])
    return data, mime, str(items[index]["name"])


def take(db: Session, channel: str, gmail_id: str, who: UserProfile, always: bool) -> RestTaken:
    """►► **«Ins ERP holen»** – die Mail wird eine Nachricht wie jede andere; ``always``: ihr Absender kommt künftig immer. ◄◄"""
    mb, token = _open(db, channel, who)
    raw = _mail(token, gmail_id)
    address = _line(raw)["address"]
    if always and address:
        mail_place.decide(db, channel, address, True, who)
    mailbox.ingest(db, mb, raw, wanted=True)
    msg = mail_place.at(db, channel, gmail_id)
    if msg is None or not msg.is_active:
        raise Conflict("Diese Mail liess sich nicht ins ERP holen.")
    return RestTaken(message_id=msg.id, object_id=msg.sender_object_id)


def set_sender(db: Session, channel: str, address: str, keep: Optional[bool], who: UserProfile) -> None:
    """Über einen Absender entscheiden: immer, nie, oder wieder die gewöhnliche Regel."""
    mb, _ = _open(db, channel, who)
    mail_place.decide(db, mb.channel, normalize_email(address), keep, who)
