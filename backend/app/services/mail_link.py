"""►►► **Der Link einer Mail** (Änderungsakte U20, ``docs/history/konzept/senden-bauplan.md``). ◄◄◄

* **Ein Link gehört zur Mail**, nicht zum Dokument: je Mail höchstens einer (``mail_links``),
  ohne Ablauf. Er öffnet EINE Seite mit den Dokumenten der Mail – eins oder mehrere.
* **Die Dokumente einer Mail** sind ihre Parteien mit Rolle ``about``, die ein Dokument sind –
  keine eigene Liste. So steht die Mail von selbst im Verlauf jedes ihrer Dokumente.
* **Für wen der Link ist** (``person``): ging die Mail an genau eine Person (An, ohne Cc/Bcc),
  ist sie es. **Wer auf der Seite handelt** (``acting``, Entscheid 5): angemeldet die Person selbst;
  sonst die eine Empfängerin – aber nur, wenn nichts davon vertraulich ist. Wen ein Dokument nicht
  nennt, der hat dort keinen Knopf (kein Hinweis).
* **Was der Link öffnet** (``opens``): ein offenes Dokument jeder mit dem Link, ein vertrauliches
  nur, wer angemeldet im Schloss steht (``viewers.may_open``) – gefragt bei jedem Aufruf.
* **Bei uns liest ihn niemand** (``without``): der Link handelt als die Empfängerin – im Verlauf, für die KI und
  über MCP steht statt seiner die Nummer des Dokuments (``domain/door_links``). Gespeichert und gesendet bleibt er.
* Der Knopf der Mail entsteht hier (``button``): «<Wort> ansehen» bzw. «n Dokumente ansehen».
"""

from __future__ import annotations

import secrets
from typing import Iterable, Optional

from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..domain import door_links
from ..domain.errors import NotFound
from ..models import Document, MailLink, Message, MessageParty
from . import mail_layout, viewers


#: Die Sprachen, die ``/dokument`` spricht (wie ``schemas.admin.Language``); Deutsch braucht kein ``lang``.
LANGUAGES = ("de", "fr", "en", "it")


def url(token: str, lang: Optional[str] = None) -> str:
    """**Die Adresse der Seite** – ``/dokument?t=…``, ohne Anmeldung; ``lang`` (nicht Deutsch) hängt
    ``&lang=…`` an, die Seite spricht dann die Sprache der Empfängerin."""
    tail = f"&lang={lang}" if lang in LANGUAGES and lang != "de" else ""
    return f"{get_settings().frontend_base_url.rstrip('/')}/dokument?t={token}{tail}"


def language_of(db: Session, people: Iterable[int]) -> Optional[str]:
    """►► **Die Sprache des Links** – die der ersten Empfängerin (``user_profiles.language``), ``None``
    bei Deutsch oder ohne Person. ◄◄"""
    from . import people as persons
    for nr in people:
        who = persons.by_object_id(db, nr)
        if who is not None:
            lang = (who.language or "de").lower()
            return lang if lang in LANGUAGES and lang != "de" else None
    return None


def new_token() -> str:
    return secrets.token_urlsafe(24)


def button(token: str, documents: list[Document], word: Optional[str] = None,
           lang: Optional[str] = None) -> mail_layout.Action:
    """►► **Der eine Knopf der Mail** – immer «… ansehen»: ein Papier nennt sein Wort
    (``word``: «Offerte»), ein Dokument «Dokument», mehrere ihre Zahl; der Link in der Sprache der
    Empfängerin (``lang``, ``language_of``). ◄◄"""
    n = len(documents)
    label = (f"{word or 'Dokument'} ansehen" if n == 1 else f"{n} Dokumente ansehen")
    return mail_layout.Action(title="", text="", label=label, url=url(token, lang))


def attach(db: Session, msg: Message, token: str) -> MailLink:
    """Der Link gehört ab jetzt zu ``msg`` – angelegt mit der Mail, im selben Zug."""
    link = MailLink(token=token, message_id=msg.id)
    db.add(link)
    db.flush()
    return link


def by_token(db: Session, token: str) -> MailLink:
    link = (db.query(MailLink).filter(MailLink.token == token).first()
            if token and len(token) <= 64 else None)
    if link is None:
        raise NotFound("Diesen Link gibt es nicht.")
    return link


def without(db: Session, *texts: Optional[str]) -> list[str]:
    """►►► **Diese Texte, wie sie bei uns jemand liest** – ohne Links, die für eine Person handeln; an der Stelle
    eines ``/dokument``-Links die Nummer seiner Dokumente (EINE Abfrage, nur wenn einer vorkommt). ◄◄◄"""
    found = set().union(*(door_links.tokens(t) for t in texts))
    numbers: dict[str, str] = {}
    if found:
        for token, nr in (db.query(MailLink.token, Document.object_id)
                          .join(MessageParty, MessageParty.message_id == MailLink.message_id)
                          .join(Document, Document.object_id == MessageParty.object_id)
                          .filter(MailLink.token.in_(found), MessageParty.role == "about")
                          .order_by(MessageParty.id)):
            numbers[token] = f"{numbers[token]}, {nr}" if token in numbers else str(nr)
    return [door_links.strip(t, numbers) for t in texts]


def documents(db: Session, link: MailLink) -> list[Document]:
    """►► **Die Dokumente der Mail** – in der Reihenfolge, in der sie dazukamen. ◄◄"""
    rows = (db.query(Document)
            .join(MessageParty, (MessageParty.object_id == Document.object_id)
                  & (MessageParty.role == "about"))
            .filter(MessageParty.message_id == link.message_id)
            .order_by(MessageParty.id).all())
    return rows


def person(db: Session, link: MailLink) -> Optional[int]:
    """►► **Für wen der Link ist** – die eine Person im «An» einer Mail ohne Cc und Bcc; sonst
    niemand Bestimmtes. ◄◄"""
    parties = (db.query(MessageParty.object_id, MessageParty.role)
               .filter(MessageParty.message_id == link.message_id,
                       MessageParty.role.in_(("to", "cc", "bcc"))).all())
    to = [oid for oid, role in parties if role == "to"]
    return to[0] if len(parties) == 1 and len(to) == 1 else None


def first_of(db: Session, document_object_ids: Iterable[int]) -> dict[int, MailLink]:
    """►► **Mit welcher Mail ein Dokument zuerst hinausging** – je Dokument der älteste Link
    einer Mail, die es nennt; ohne Mail (``Nur ablegen``) keiner. ◄◄"""
    ids = list(dict.fromkeys(document_object_ids))
    if not ids:
        return {}
    rows = (db.query(MessageParty.object_id, MailLink)
            .join(MailLink, MailLink.message_id == MessageParty.message_id)
            .filter(MessageParty.role == "about", MessageParty.object_id.in_(ids))
            .order_by(MailLink.id).all())
    out: dict[int, MailLink] = {}
    for oid, link in rows:
        out.setdefault(int(oid), link)
    return out


def opens(docs: list[Document], login: Optional[object]) -> list[Document]:
    """►► **Die Dokumente, die dieser Link ``login`` öffnet** – das Schloss gilt bei jedem
    Aufruf, auch nachträglich. ◄◄"""
    return [d for d in docs if viewers.may_open(d.viewers, login)]


def acting(db: Session, link: MailLink, docs: list[Document],
           login: Optional[object]) -> Optional[int]:
    """►► **Wer auf der Seite handelt** – angemeldet die Person selbst; ohne Anmeldung die eine
    Empfängerin, solange kein Dokument der Mail vertraulich ist; sonst niemand. ◄◄"""
    if login is not None:
        return getattr(login, "object_id", None)
    if any(d.viewers is not None for d in docs):
        return None
    return person(db, link)
