"""►►► **Eine Mail des Hauses hinausschicken – EINE Stelle.** ◄◄◄

Jede Mail, die das ERP an eine Person schickt – eine Antwort aus dem Verlauf, das Papier
eines Belegs, ein Dokument zum Unterschreiben, die Eingangsbestätigung, die Bitte um
Bestätigung des Newsletters –, entsteht hier, auf demselben Weg:

1. **Wer schreibt**: der Mensch, der sie auslöst (Personal) – sonst die Gesellschaft hinter
   dem Postfach. Nie der Admin, der das Postfach verbunden hat.
2. **Gebaut beim Anlegen, einmal** (``build``): Vorlage, Unterschrift, Fuss. Was im Verlauf
   steht, ist ab diesem Augenblick, was hinausgeht – der Versand baut nichts mehr.
3. **Zum Versand gegeben** (``outgoing``): sie geht hinaus, oder sie wartet auf ihr Postfach,
   bis es verbunden ist – nie steht sie still als «gesendet» da. Einen dritten Weg gibt es nicht.

Die Gesellschaft, wie sie in Unterschrift und Fuss steht, kommt aus ``firm`` – ebenfalls
nur hier.
"""

from dataclasses import replace
from typing import Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import communication as dc
from ..domain import policy, tongue
from ..models import Document, Message, MessageParty, UserProfile
from . import mail_layout as layout
from . import people


def firm(db: Session, channel: str) -> layout.Firm:
    """Die Gesellschaft hinter einem Postfach – mit seiner Adresse; ist es nicht verbunden, mit
    ihrer Kontakt-E-Mail."""
    from . import mailbox
    box = mailbox.active(db, channel)
    company = mailbox.firm_of(db, channel)
    address = box.address if box is not None else ((company.email or "") if company else "")
    return layout.firm_of(company, address)


def signer(db: Session, msg: Message) -> Optional[layout.Signer]:
    """Wer unterschreibt: der Mensch, der die Mail **geschrieben** hat (``created_by``),
    sofort erkennbar als Mitarbeiter – aus seinem eigenen Postfach mit Foto (``portrait``). Eine
    automatische Mail unterschreibt das Unternehmen (``None``)."""
    from . import portrait
    if msg.created_by is None:
        return None
    person = people.by_object_id(db, msg.sender_object_id)
    if not policy.is_staff(person):
        return None
    own = dc.person_of(msg.channel or "") == person.object_id
    return layout.as_signer(person, portrait.address(db, person) if own else "")


def build(db: Session, msg: Message, *, extra: Optional[layout.Extra] = None,
          lang: Optional[str] = None) -> None:
    """►►► **Die Mail bauen – beim Anlegen, einmal.** ◄◄◄ Aus ihrem Text wird die Mail der
    einen Vorlage (``mail_layout.compose``): ``html`` ist, was hinausgeht, ``body`` der
    Inhalt, wie er im Verlauf steht – Wort für Wort. Ein Newsletter trägt den Abmeldelink
    seiner Empfängerin im Fuss. ``lang``: die Sprache des Texts, wenn der Aufrufer sie weiss (eine
    automatische Mail, ein Rundschreiben), sonst die der Empfängerinnen (``mail_link.language_of``)."""
    from . import mail_link
    to = [i for (i,) in db.query(MessageParty.object_id).filter(MessageParty.message_id == msg.id, MessageParty.role == "to")]
    lang = tongue.of(lang) if lang else mail_link.language_of(db, to)
    unsubscribe = None
    if msg.newsletter:
        from .newsletter import footer
        unsubscribe = footer(to[0], lang) if to else None
    mail = layout.compose(msg.subject or "", msg.body or "", firm(db, msg.channel),
                          signer(db, msg), extra=extra, unsubscribe=unsubscribe, lang=lang)
    msg.body, msg.html = mail.body, mail.html
    db.flush()


def deliver(db: Session, *, channel: str, to: list[int], subject: str, lead: str,
            author: Optional[UserProfile] = None,
            extra: Optional[layout.Extra] = None, lang: Optional[str] = None,
            documents: Optional[list[Document]] = None, word: Optional[str] = None,
            about: Optional[list[int]] = None) -> Message:
    """**Eine Mail des Hauses an Personen** – anlegen, bauen, zum Versand geben. ``author``
    ist, wer sie auslöst; ist es kein Personal (ein Kunde auf seiner Seite, der Takt, die
    Website), schreibt die Gesellschaft.

    **Mit ``documents``** bekommt sie ihren Link (``services/mail_link``) und den einen Knopf
    «… ansehen» (``word``: das Wort eines Papiers); die Dokumente stehen als «Betrifft» an der
    Mail – so steht sie im Verlauf jedes Dokuments. ``about``: weitere Datensätze, die sie
    betrifft (der Auftrag). ``lang``: die Sprache von ``subject`` und ``lead``; ohne Angabe die der
    Empfängerinnen (``mail_link.language_of``)."""
    from . import mail_link, mailbox, sending
    from .communication import write
    sending.assert_address(db, {"to": to})
    staff = author is not None and policy.is_staff(author) and author.object_id
    msg = Message(sender_object_id=author.object_id if staff else dc.company_of(channel),
                  channel=channel, subject=subject, body=lead, at=clock.utcnow(),
                  created_by=author.id if staff else None, outgoing=True)
    docs = list(documents or [])
    lang = tongue.of(lang) if lang else mail_link.language_of(db, to)
    token = mail_link.new_token() if docs else None
    if token is not None:
        extra = replace(extra or layout.Extra(), action=mail_link.button(token, docs, word, lang))
    write(db, msg, {"to": to, "cc": [], "bcc": [],
                    "about": [*(about or []), *(d.object_id for d in docs)]})
    if token is not None:
        mail_link.attach(db, msg, token)
    build(db, msg, extra=extra, lang=lang)
    mailbox.send_after(db)
    return msg
