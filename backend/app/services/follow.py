"""►►► **Was aus einer eingehenden Mail folgt** (Projektakte §4.3, Bauplan «Der Takt»). ◄◄◄

Die Kundin schreibt, unten in der Signatur steht eine neue Telefonnummer – die KI bereitet einen
**Handgriff** vor (``ai.converse``, Aufgabe ``follow``, im Takt). Geprüft wird nur, was:

* **von aussen an uns** kam – aus dem Postfach einer eigenen Gesellschaft, über das Formular der Website oder als
  Antwort auf eine Offerte (Ablehnung per Link); diese beiden ohne Gmail-Nummer und nur, solange sie jünger als
  ``FRESH`` sind (sonst käme beim ersten Lauf der ganze Bestand),
* **von einer Person** – auch die **erste Mail eines neuen Absenders** (der Abgleich legt ihn
  eben erst an, mit Name und E-Mail; Telefon, Firma und Funktion stehen nur in der Signatur –
  genau dort lohnt das Lesen am meisten); Massenpost legt der Abgleich gar nicht erst an,
  Spam der Website ist vorher aussortiert,
* **nach der Einführung** – der Startpunkt ist ein Ereignis (``follow.start``, die höchste
  Nachrichtennummer beim ersten Lauf), keine Spalte; ältere Mails bleiben, wie sie sind,
* **je Mail einmal** – Ereignis ``mail.followed`` (mit der Nummer der Nachricht), geschrieben
  bei Erfolg oder nach dem ``TRIES``-ten Fehlschlag; ein vorübergehender Fehler (529, Netz,
  Zeitgrenze) zählt als ``mail.follow_failed`` und die Mail kommt im nächsten Takt wieder. Am
  Deckel kein Versuch und kein Zählen.

Ergebnis sind Handgriffe mit der Mail als Quelle (``services/handgriff``, Probelauf mit den
Rechten der Person, die das Postfach verbunden hat). Sie stehen am Datensatz und zählen dort in
«zu tun»; ausgeführt wird erst, wenn ein Mensch es tippt. Gelesen wird als dieselbe Person – ihre
Rechte, ihr Schloss (EINE Regel, ``ai_tools``).
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Optional

from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..core import clock
from ..models import Message, UserProfile
from . import ai, log, mail_link, people
from ..domain import policy

#: So viele Mails je Lauf des Takts.
PER_RUN = 5
#: So oft wird eine Mail höchstens versucht – danach gilt sie als geprüft (mit dem Grund).
TRIES = 3
#: So knapp vor der Mail angelegt, gilt eine Person als «aus dieser Mail entstanden».
NEW_WITHIN = timedelta(minutes=1)
#: So alt darf eine Nachricht ohne Gmail-Nummer (Formular, Offerte) beim Lesen höchstens sein.
FRESH = timedelta(days=7)


class FollowAnswer(BaseModel):
    note: str = Field(description="Ein Satz für das Protokoll: was du vorbereitet hast, oder «nichts»")


FOLLOW_FORMAT = """
Eine Mail ist eingegangen. Was folgt daraus im ERP (eine neue Telefonnummer aus der Signatur,
eine Bestellung, ein Termin, Wissen zu einem Datensatz)? Bereite es mit `vorbereiten` vor – je
Handlung ein Handgriff am richtigen Datensatz; ein Mensch entscheidet. Folgt nichts, bereite
nichts vor. Antwortformat: `note` – ein Satz, was du vorbereitet hast.
"""
def start(db: Session) -> Optional[int]:
    """Die höchste Nachrichtennummer bei der Einführung – ``None`` vor dem ersten Lauf."""
    v = db.execute(text("SELECT (payload ->> 'after')::bigint FROM log WHERE event = "
                        "'follow.start' ORDER BY id LIMIT 1")).scalar()
    return None if v is None else int(v)


def begin(db: Session) -> int:
    """Der erste Lauf: den Startpunkt festhalten (ältere Mails bleiben, wie sie sind)."""
    after = int(db.execute(text("SELECT coalesce(max(id), 0) FROM messages")).scalar() or 0)
    log.event(db, "follow.start", None, {"after": after})
    return after


_CANDIDATES = text("""
SELECT m.id FROM messages m
  JOIN user_profiles u ON u.object_id = m.sender_object_id
 WHERE m.id > :after AND m.is_active AND m.created_by IS NULL
   AND (m.gmail_id IS NOT NULL OR m.created_at >= :fresh)
   AND m.viewers IS NULL
   AND m.channel ~ '^c[0-9]+$' AND NOT m.outgoing
   AND m.inbound
   AND NOT EXISTS (SELECT 1 FROM log l WHERE l.event = 'mail.followed'
                     AND l.object_id = m.sender_object_id
                     AND (l.payload ->> 'message')::bigint = m.id)
 ORDER BY m.id LIMIT :n""")


def due(db: Session, limit: int = PER_RUN) -> list[int]:
    """Die Mails, die noch auf ihre Folgen warten – die ältesten zuerst."""
    after = start(db)
    if after is None:
        begin(db)
        return []
    return [r.id for r in db.execute(_CANDIDATES, {"after": after, "n": limit,
                                                         "fresh": clock.utcnow() - FRESH})]


def _owner(db: Session, msg: Message) -> Optional[UserProfile]:
    """In wessen Namen vorbereitet wird (Probelauf, Deckel): wer das Postfach verbunden hat
    (Personal). Gelesen wird nur Offenes – den Vorschlag sieht jedes Personal."""
    from . import mailbox
    mb = mailbox.active(db, msg.channel)
    if mb is None:
        return None
    person = people.by_object_id(db, mb.owner_object_id)
    return person if policy.is_staff(person) else None


def _content(db: Session, msg: Message, sender: UserProfile) -> list[dict[str, Any]]:
    from . import ai_tools, memory
    said, quote = mail_link.without(db, msg.body, msg.quote)
    body = f"Betreff: {msg.subject or ''}\n\n{said}"
    if quote:                   # weitergeleitet: die eigentliche Sache steht im Zitat
        body += f"\n\nZitat darunter:\n{quote}"
    cases = memory.as_prompt(memory.search(db, body, actor=ai_tools.reader(), kinds=("handgriff",)))
    head = (f"Eine Mail an uns von {sender.display_name} ({sender.object_id}), "
            f"am {msg.at.isoformat(timespec='minutes')}.")
    if sender.created_at and msg.created_at and sender.created_at >= msg.created_at - NEW_WITHIN:
        head += (" Die Person ist eben erst aus dieser Mail entstanden – bekannt sind nur Name und "
                 "E-Mail. Was ihre Signatur sagt (Telefon, Funktion, Firma), bereite vor.")
    return [{"type": "text", "text": head + ("\n\n" + cases if cases else "") + "\n\n" + body}]


def _tools(db: Session, msg: Message, sender: UserProfile, owner: UserProfile) -> list[ai.Tool]:
    """Lesen, nachschlagen, vorbereiten – ohne Weglegen und Ausführen: aus einer Mail wird nur
    vorbereitet (die Handgriffe stehen am Datensatz, wer ihn öffnet, entscheidet). Dieselben
    Werkzeuge wie das «+» (``ai_tools``). **Den Vorschlag sieht jedes Personal – also liest die
    KI nur Offenes** (``reader``, dieselbe Regel wie «Auf einen Blick»); der Probelauf läuft als
    die Person, die das Postfach verbunden hat."""
    from . import ai_tools
    return [*ai_tools.tools_for(db, ai_tools.reader()),
            *ai_tools.erp_tools(db, owner, home=sender.object_id, source=("mail", msg.id),
                                lookup=False, sees=ai_tools.reader())]


def failed(db: Session, message_id: int, problem: str) -> None:
    """►► **Ein Fehlschlag zählt** (``mail.follow_failed``) – der ``TRIES``-te schliesst die
    Mail ab (``mail.followed`` mit dem Grund). Dieselbe Stelle für «die KI lieferte nichts» und
    für eine Ausnahme im Takt (``tick.each``). ◄◄"""
    sender = db.execute(text("SELECT sender_object_id FROM messages WHERE id = :m"),
                        {"m": message_id}).scalar()
    log.event(db, "mail.follow_failed", sender, {"message": message_id, "problem": problem})
    if log.tries(db, "mail.follow_failed", "message", message_id) >= TRIES:
        log.event(db, "mail.followed", sender, {"message": message_id, "handgriffe": 0,
                                                "problem": problem})


def follow_one(db: Session, message_id: int) -> Optional[int]:
    """►►► **Eine Mail auf ihre Folgen prüfen** – gibt die Zahl der Handgriffe zurück, oder
    ``None``, wenn die KI gerade nicht da ist (dann kommt die Mail im nächsten Lauf wieder). Ein
    Fehlschlag zählt; erst der ``TRIES``-te schliesst die Mail ab. ◄◄◄"""
    msg = db.get(Message, message_id)
    sender = people.by_object_id(db, msg.sender_object_id)
    owner = _owner(db, msg)
    if owner is None or sender is None:
        log.event(db, "mail.followed", msg.sender_object_id,
                  {"message": msg.id, "problem": "Kein Personal an diesem Postfach."})
        return 0
    if not ai.available(db):
        return None
    from .talk import AUFTRAG
    before = _made(db, msg.id)
    from . import ai_tools
    answer = ai.converse(db, task="follow", actor=owner,
                         system=AUFTRAG + "\n" + FOLLOW_FORMAT + "\n" + ai_tools.catalog(),
                         content=_content(db, msg, sender), schema=FollowAnswer,
                         tools=_tools(db, msg, sender, owner))
    if answer is None:
        if not ai.available(db):
            return None
        failed(db, msg.id, ai.problem() or "Die KI hat nichts geliefert.")
        return 0
    made = _made(db, msg.id) - before
    log.event(db, "mail.followed", sender.object_id, {"message": msg.id, "handgriffe": made})
    return made


def _made(db: Session, message_id: int) -> int:
    return int(db.execute(text("SELECT count(*) FROM log WHERE event = 'handgriff' "
                               "AND (payload ->> 'mail')::bigint = :m"), {"m": message_id}).scalar() or 0)


def run(db: Session, deadline: float, limit: int = PER_RUN) -> tuple[int, int]:
    """Der Takt: die fälligen Mails, je eine Transaktion (``tick.each`` – eine, die wirft, zählt
    als Fehlschlag und hält die übrigen nicht auf). Gibt (Mails, Handgriffe) zurück – «Mails»
    zählt auch die gescheiterten Versuche."""
    from . import tick

    def step(db: Session, mid: int) -> object:
        found = follow_one(db, mid)
        return tick.STOP if found is None else found

    ran = tick.each(db, due(db, limit), step, deadline, what="follow", failed=failed)
    return len(ran.done) + ran.failed, sum(ran.done)
