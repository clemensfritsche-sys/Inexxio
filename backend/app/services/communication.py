"""►►► **Kommunikation – der eine Dienst** (CRM Schritt 2, ``domain/communication``). ◄◄◄

* ``create``  – eine Nachricht anlegen. Dieselbe Funktion für jede Art (auch die Notiz).
* ``page`` – der Verlauf **in Seiten** (die neuesten zuerst, ``before`` ist
  der Cursor): einer Person, aller Personen einer Firma, oder die Nachrichten, die einen
  beliebigen Datensatz «betreffen» (``scope``). Nie alles auf einmal.
* ``open_threads`` – die offenen Anliegen (Aufgaben, ``services/tasks``).

**Offen ist eine Ableitung**, keine Spalte: an uns gerichtet (``domain.to_us``),
Zeitpunkt erreicht, und keine **spätere Nachricht von uns mit demselben Betreff**
(``domain.topic``) erreicht ihren Absender (``answered``). Eine Spalte wäre die zweite
Wahrheit, die beim ersten vergessenen Nachziehen falsch wird. Das Anliegen selbst steht als
Spalte da (``messages.topic``, aus dem Betreff, der sich nie ändert) – so ist «beantwortet»
**eine Abfrage** (``_ANSWERED``), die je Kandidatin nur ihr eigenes Anliegen ansieht.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, Callable, Iterable, Optional

from sqlalchemy import any_, func, text
from sqlalchemy.orm import Session

from ..domain import communication as dc
from ..domain.words import joined
from ..models import Document, Mailbox, Message, MessageCopy, MessageParty, UserProfile
from ..schemas.communication import ChannelOut, MailLetterOut, MessageIn, MessageOut, PersonRef
from ..domain.policy import STAFF_ROLES
from ..domain.errors import Conflict, Invalid, NotFound
from ..domain import policy
from ..core import clock
from . import mail_link, sending
from . import viewers as lock



def _aware(t: datetime) -> datetime:
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def channel_out(key: str, label: Optional[str] = None, name: Optional[str] = None
                ) -> ChannelOut:
    """Ein Kanal – ein Postfach heisst wie seine Adresse (``mailbox.address_of``) und
    trägt den Namen, in dem es hinausgeht (``name``)."""
    c = dc.channel(key)
    return ChannelOut(key=c.key, label=label or c.label, kind=c.kind, outside=c.outside,
                      mail=dc.is_mail(key), personal=dc.person_of(key) is not None, name=name)


def _labels(db: Session, keys: Iterable[str]) -> dict[str, tuple[str, Optional[str]]]:
    """Je Postfach seine Adresse und die Gesellschaft, für die es steht. Ein Verlauf nennt
    damit nie eine nackte Adresse («→ INEXXIO GmbH»)."""
    from .mailbox import address_of, firm_of
    from .sites import legal_name
    out = {}
    for k in {k for k in keys if dc.is_mail(k)}:
        firm = firm_of(db, k)
        out[k] = (address_of(db, k), legal_name(firm) if firm else None)
    return out


def channels(db: Session, actor: Optional[UserProfile] = None) -> list[ChannelOut]:
    """►►► **Worüber geschrieben werden kann** – im eigenen Namen: eine E-Mail über das Postfach einer eigenen
    Gesellschaft (zuerst, das ist die Vorgabe) oder das eigene persönliche. ◄◄◄

    Nur **verbundene** Postfächer (Betreiber zuerst): ein anderes könnte die Mail nicht
    hinausschicken. Ist keines verbunden, gibt es keine E-Mail – nur Telefon und Intern."""
    from . import mailbox
    from .sites import find_operator, selectable_companies
    op = find_operator(db)
    firms = sorted(selectable_companies(db), key=lambda c: (op is None or c.id != op.id, c.id))
    keys = [k for k in (dc.company(c.object_id) for c in firms if c.object_id)
            if mailbox.usable(db, k) is not None]
    if actor is not None and actor.object_id and policy.is_staff(actor) \
            and mailbox.usable(db, mine := dc.person(actor.object_id)) is not None:
        keys.append(mine)
    keys += list(dc.CHANNELS)
    labels = _labels(db, keys)
    out = [channel_out(k, *labels.get(k, (None, None))) for k in keys]
    for c in out:
        if c.mail:
            c.closing, c.signature = _letter_end(db, c.key, actor)
    return out


def letter(db: Session, channel: str, to: list[int], documents: list[int], order: Optional[int],
           actor: UserProfile) -> MailLetterOut:
    """►► **Womit eine Mail an diese Personen beginnt und endet** – Sprache (``sending.mail_language``: auch die Dokumente und
    das Papier, das sie stellt, zählen), Anrede, Gruss, wie ``outbox.build`` sie setzt. ◄◄"""
    from . import inquiry, mail_layout as layout, outbox
    if not dc.is_mail(channel):
        raise Invalid("Anrede und Gruss gibt es nur für eine E-Mail.", field="channel")
    stated = SimpleNamespace(order=order) if order is not None else None
    lang = sending.mail_language(db, to, sending.documents_of(db, documents, actor), stated)
    return MailLetterOut(language=lang, hello=inquiry.hello("", lang).strip(), closing=layout.closing(outbox.firm(db, channel), lang))


def _letter_end(db: Session, key: str, actor: Optional[UserProfile]) -> tuple[str, list[str]]:
    """Gruss und Unterschrift einer Mail aus diesem Postfach – wie ``outbox.build`` sie setzt."""
    from . import mail_layout as layout, outbox
    firm = outbox.firm(db, key)
    signer = layout.as_signer(actor) if actor is not None and policy.is_staff(actor) else None
    return layout.closing(firm), layout.signature_lines(firm, signer)


# ---------------------------------------------------------------------------
# Personen
# ---------------------------------------------------------------------------

def _people(db: Session, ids: Iterable[int]) -> dict[int, UserProfile]:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    rows = db.query(UserProfile).filter(UserProfile.object_id.in_(ids)).all()
    return {u.object_id: u for u in rows}


def _firms(db: Session, people: dict[int, UserProfile]) -> dict[int, str]:
    """Objektnummer der Firma → ihr Name mit Rechtsform – einmal je Antwort, nicht je Zeile."""
    from ..models import CompanySettings
    from .sites import legal_name
    ids = {u.company_object_id for u in people.values() if u.company_object_id}
    if not ids:
        return {}
    rows = db.query(CompanySettings).filter(CompanySettings.object_id.in_(ids)).all()
    return {c.object_id: legal_name(c) for c in rows}


def _is_staff(people: dict[int, UserProfile], oid: int) -> bool:
    u = people.get(oid)
    return policy.is_staff(u)


def _ref(people: dict[int, UserProfile], oid: int,
         firms: Optional[dict[int, str]] = None) -> PersonRef:
    u = people.get(oid)
    return PersonRef(object_id=oid, name=(u.display_name if u else str(oid)),
                     staff=_is_staff(people, oid),
                     company=(firms or {}).get(u.company_object_id) if u else None,
                     email=(u.email or None) if u else None)


def reply_all(sender: int, roles: dict[str, list[int]]) -> list[int]:
    """►►► **Wen «Antworten» vorbelegt – alle, wie «Allen antworten».** ◄◄◄ Der Absender
    und jeder im «An» und «Cc» der Nachricht, in dieser Reihenfolge, ohne Dubletten; wer
    nicht dabei sein soll, nimmt der Mensch heraus. Bcc bleibt unsichtbar und damit
    draussen. Unsere Postfächer sind keine Personen und kommen gar nicht vor."""
    out: list[int] = []
    for oid in (sender, *roles.get("to", []), *roles.get("cc", [])):
        if oid is not None and oid not in out:
            out.append(oid)
    return out


def _assert_people(db: Session, ids: set[int]) -> None:
    found = set(_people(db, ids))
    missing = sorted(ids - found)
    if missing:
        raise Invalid(f"Person «{missing[0]}» gibt es nicht.")


def _assert_records(db: Session, ids: set[int]) -> None:
    """**«Betrifft» darf jeder Datensatz sein** – eine Person, eine Firma, ein Auftrag, ein
    Artikel, ein Stück, ein Dokument. Er muss nur existieren."""
    from .record_labels import labels
    missing = sorted(ids - set(_people(db, ids)) - set(labels(db, ids)))
    if missing:
        raise Invalid(f"Datensatz «{missing[0]}» gibt es nicht.")


# ---------------------------------------------------------------------------
# Anlegen
# ---------------------------------------------------------------------------

def create(db: Session, data: MessageIn, actor: UserProfile) -> Message:
    """**Eine Nachricht – dieselbe Funktion für E-Mail, Anruf, Notiz, Frage, Erinnerung.**

    **Absender ist, wer angemeldet ist** – geschrieben wird nie in fremdem Namen; im Namen
    einer eigenen Gesellschaft schon (ihr Postfach ist der Kanal). Die Angaben müssen
    existieren.

    ►►► **Jede Nachricht hat einen Betreff** – E-Mail, Anruf, interne Nachricht. Der Betreff ist das
    Anliegen; ohne ihn liesse sich nicht sagen, was eine Nachricht erledigt. **Eine Notiz braucht
    keinen**: sie erledigt nichts und wartet auf nichts (``dc.is_note``), nur Text oder Betreff und einen
    Datensatz. Dazu der Altbestand: das «erledigt ohne Antwort» einer Nachricht, die selbst keinen
    Betreff trägt (dann betrifft es wenigstens ihren Absender). ◄◄◄

    **Intern heisst intern**: an eine interne Nachricht gehen nur Mitarbeiter – wen sie
    betrifft, steht im «Betrifft». **«Betrifft» darf jeder Datensatz sein** (die Notiz am
    Auftrag); An, Cc und Bcc sind immer Personen – nur sie bekommen etwas."""
    try:
        dc.channel(data.channel)
    except ValueError as exc:
        raise Invalid(str(exc), field="channel") from exc
    if not actor.object_id:
        raise Invalid("Ohne Objektnummer lässt sich nichts schreiben.")
    if data.channel == dc.INTERN and not (data.to or data.cc or data.bcc) and data.at and _aware(data.at) > clock.utcnow():
        data = data.model_copy(update={"to": [actor.object_id]})    # eine Erinnerung an mich, keine Notiz
    roles = {"to": data.to, "cc": data.cc, "bcc": data.bcc, "about": data.about}
    _assert_people(db, {i for r in ("to", "cc", "bcc") for i in roles[r]})
    _assert_records(db, set(data.about))
    body = (data.body or "").strip()
    subject = dc.subject_line(data.subject)
    if dc.is_note(data.channel, body, data.to, data.cc, data.bcc):
        if not body and not subject:
            raise Invalid("Eine Notiz braucht einen Text.", field="body")
    elif not subject and data.invoice is None and (body or not data.about):
        raise Invalid("Eine Nachricht braucht einen Betreff – er ist das "
                      "Anliegen, zu dem sie gehört.", field="subject")
    if not dc.channel(data.channel).outside:
        _assert_internal(db, roles)
    if dc.is_mail(data.channel) and not data.incoming and policy.is_staff(actor):
        sending.assert_address(db, roles)           # vor allem anderen: keine Zeile, keine Papiernummer
    if data.delivery != "mail":
        if data.documents or data.invoice is not None:
            raise Invalid("Dokumente gehen in einer gewöhnlichen Mail hinaus – nicht in einem "
                          f"{dc.DELIVERIES[data.delivery]}.", field="documents")
        return _create_group(db, data, actor, subject, body)
    sender = actor.object_id
    if data.incoming:
        sender, roles = _incoming_call(data, roles, actor)
    elif (body or data.documents or data.invoice) and dc.is_mail(data.channel) \
            and policy.is_staff(actor):
        _assert_mail(data, roles)
    docs, papers = _documents(db, data, actor, roles)
    if papers:                                # die Mail heisst wie ihr (erstes) Papier: «Rechnung 100000207»
        subject = sending.paper_subject(papers[0], sending.language_at(db, data.invoice),
                                        sending.reminded(data.invoice))
    msg = Message(sender_object_id=sender, channel=data.channel, subject=subject, body=body,
                  at=_aware(data.at) if data.at else clock.utcnow(), created_by=actor.id,
                  inbound=data.incoming or not policy.is_staff(actor),
                  viewers=lock.clean(db, data.viewers, actor.object_id))
    if docs and msg.viewers is None:
        msg.viewers = sending.lock_of(docs)
    msg.personal = _personal_of(db, data, actor, roles)
    order = [data.invoice.order] if data.invoice is not None else []
    write(db, msg, {**roles, "about": [*roles["about"], *order,
                                       *(d.object_id for d in docs if d.object_id is not None)]},
          answers=_answered_by(db, data, actor))
    _assert_asked(db, msg, roles["to"], actor)
    lang = sending.mail_language(db, roles["to"], docs, data.invoice)
    extra = _closed(sending.attach(db, msg, docs, roles, lang) if docs else None, data)
    _hand_to_mailbox(db, msg, roles, extra=extra, lang=lang)
    return msg


def _personal_of(db: Session, data: MessageIn, actor: UserProfile, roles: dict[str, list[int]]) -> Optional[list[int]]:
    """►► **Wer eine hier geschriebene Nachricht sieht, wenn sie persönlich ist** – sonst ``None``. ◄◄ Aus dem eigenen
    Postfach: ich und wer von uns sie bekommt. Was intern an eine persönliche Mail anschliesst («Erledigt», eine Frage
    dazu), bleibt bei denselben Personen: ihr Betreff stünde sonst bei allen. Eine Mail des Hauses ist nie persönlich."""
    if dc.company_of(data.channel) is not None:
        return None
    if dc.person_of(data.channel) is not None:
        own = {actor.object_id}
    else:
        before = _answered_by(db, data, actor) or _said_before(db, data, actor)
        if before is None or before.personal is None:
            return None
        own = {actor.object_id, *before.personal}
    people = _people(db, [i for r in ("to", "cc", "bcc") for i in roles[r]])
    return sorted(own | {i for i, u in people.items() if policy.is_staff(u)})


def _said_before(db: Session, data: MessageIn, actor: UserProfile) -> Optional[Message]:
    """Die letzte Nachricht desselben Anliegens mit einer der betroffenen Personen – so, wie ``actor`` sie sieht."""
    topic, who = dc.topic(data.subject), [*data.to, *data.about]
    if not topic or not who or data.channel == dc.NOTE:
        return None
    cond, extra = lock.sql(actor, "m")
    row = db.execute(text(f"SELECT m.id FROM messages m WHERE m.is_active AND m.topic = :topic AND {cond} "
                          "AND (m.sender_object_id = ANY(:p) OR EXISTS (SELECT 1 FROM message_parties x "
                          "WHERE x.message_id = m.id AND x.object_id = ANY(:p))) "
                          "ORDER BY m.at DESC, m.id DESC LIMIT 1"), {"topic": topic, "p": who, **extra}).first()
    return db.get(Message, row[0]) if row else None


def _answered_by(db: Session, data: MessageIn, actor: UserProfile) -> Optional[Message]:
    """Die Nachricht, auf die diese antwortet (``MessageIn.answers``) – nur eine, die ``actor`` sieht."""
    if data.answers is None:
        return None
    try:
        return readable(db, data.answers, actor)
    except NotFound as exc:
        raise Invalid(str(exc), field="answers") from exc


def preview(db: Session, data: MessageIn, actor: UserProfile) -> str:
    """►► **Die Mail, wie sie hinausginge** – dieselbe Anlage (``create``) in einem Savepoint,
    gelesen, dann zurückgerollt: es gibt keine zweite Vorlage, die abweichen könnte. Hinaus geht
    ohnehin erst nach dem Speichern (``core/outside``). ◄◄"""
    if not dc.is_mail(data.channel):
        raise Invalid("Eine Vorschau gibt es nur für eine E-Mail.", field="channel")
    from . import attachments
    sp = db.begin_nested()
    try:
        token = sending.PREVIEW.set(True)    # eine Rechnung wird nur gezeigt, nie gestellt
        try:
            with attachments.in_database():   # zurückgerollt: nichts in den Bucket
                return create(db, data, actor).html or ""
        finally:
            sending.PREVIEW.reset(token)
    finally:
        sp.rollback()
        db.expire_all()


def _closed(extra: Any, data: MessageIn) -> Any:
    """Der Gruss, wie ihn der Mensch im Entwurf liess (``MessageIn.closing``) – sonst der der
    Vorlage (``mail_layout.greeting_of``)."""
    if data.closing is None:
        return extra
    from dataclasses import replace
    from . import mail_layout as layout
    return replace(extra or layout.Extra(), closing=data.closing)


def _documents(db: Session, data: MessageIn, actor: UserProfile,
               roles: dict[str, list[int]]) -> tuple[list[Document], list[Document]]:
    """►► **Was die Mail hinausträgt** (``services/sending``): die gewählten Dokumente. Nur eine
    E-Mail von uns mit Empfänger trägt Dokumente – und mit ``invoice`` die Papiere, die sie
    stellt («Freigeben und senden»; in der Vorschau nur Papiere ohne Nummer). Gibt alle Dokumente und
    davon die gestellten Papiere zurück. ◄◄"""
    if not data.documents and data.invoice is None:
        return [], []
    if not dc.is_mail(data.channel) or data.incoming or not policy.is_staff(actor):
        raise Invalid("Dokumente gehen in einer E-Mail von uns hinaus.",
                      field="documents" if data.documents else "invoice")
    docs = sending.documents_of(db, data.documents, actor)
    if dc.person_of(data.channel) is not None and (data.invoice is not None or sending.of_the_house(db, docs)):
        raise Invalid("Offerten, Rechnungen und Mahnungen gehen immer von der Adresse der Gesellschaft hinaus.",
                      field="channel")
    papers = sending.invoice_paper(db, actor, data.invoice) if data.invoice is not None else []
    docs += papers
    sending.assert_send(db, actor, [d for d in docs if d.id is not None], roles)
    return docs, papers


def _assert_group(db: Session, data: MessageIn, actor: UserProfile, body: str) -> list[int]:
    """**Rundschreiben und Newsletter** – die Regeln, und für den Newsletter das Tor: er
    geht nur an Angemeldete. Gibt die Empfänger zurück (ohne Dubletten)."""
    what = dc.DELIVERIES[data.delivery]
    if not dc.is_mail(data.channel) or data.incoming or not policy.is_staff(actor):
        raise Invalid(f"Ein {what} ist eine E-Mail von uns.")
    if dc.person_of(data.channel) is not None:
        raise Invalid(f"Ein {what} geht immer von der Adresse der Gesellschaft hinaus.", field="channel")
    if data.cc or data.bcc:
        raise Invalid(f"Ein {what} geht an jede Person einzeln – "
                                        f"ohne Cc und Bcc.")
    ids = list(dict.fromkeys(data.to))
    if not ids or not body:
        raise Invalid(f"Ein {what} braucht Empfänger und Text.")
    if data.delivery == "newsletter":
        from .newsletter import subscribed
        ok = subscribed(db, ids)
        missing = [i for i in ids if i not in ok]
        if missing:
            who = _people(db, missing[:1])[missing[0]].display_name
            raise Invalid(f"«{who}» ist nicht für den Newsletter angemeldet "
                                            f"– er geht nur an Angemeldete.")
    return ids


def _create_group(db: Session, data: MessageIn, actor: UserProfile,
                  subject: Optional[str], body: str) -> Message:
    """►►► **Je Empfänger eine Nachricht** – mit eigener Anrede, im «An» nur er. ◄◄◄ Alle
    zeigen auf die erste (``group_id``). Hinaus gehen sie über den Abgleich
    (``mailbox.send_due``, je Lauf eine Handvoll), nicht in dieser Anfrage: hundert Mails
    in einem Klick hielten ihn sonst minutenlang fest. Gibt die erste zurück."""
    from . import mail_link
    from .inquiry import hello
    ids = _assert_group(db, data, actor, body)
    lang = mail_link.language_of(db, ids)          # EIN Text, EINE Sprache – auch für Anrede und Fuss
    people = _people(db, ids)
    at = _aware(data.at) if data.at else clock.utcnow()
    first: Optional[Message] = None
    for oid in ids:
        msg = Message(sender_object_id=actor.object_id, channel=data.channel, subject=subject,
                      body=f"{hello(people[oid].display_name, lang)}\n\n{body}", at=at,
                      created_by=actor.id, newsletter=data.delivery == "newsletter",
                      group_id=first.id if first else None,
                      viewers=lock.clean(db, data.viewers, actor.object_id))
        roles = {"to": [oid], "cc": [], "bcc": [], "about": []}
        write(db, msg, roles)
        if first is None:
            first, msg.group_id = msg, msg.id
        _hand_to_mailbox(db, msg, roles, now=False, extra=_closed(None, data), lang=lang)
    assert first is not None
    return first


def _assert_mail(data: MessageIn, roles: dict[str, list[int]]) -> None:
    """**Eine E-Mail braucht einen Empfänger** – eine ohne «An» hätte keinen Adressaten
    (den Betreff verlangt ``create`` für jede Nachricht)."""
    if not roles["to"]:
        raise Invalid("Eine E-Mail braucht mindestens einen Empfänger im «An».")


def _assert_internal(db: Session, roles: dict[str, list[int]]) -> None:
    """**An eine interne Nachricht gehen nur Mitarbeiter.** Sie verlässt das Haus nie – ein
    Kunde im «An» bekäme sie nicht, und sie wartete für immer auf ihn. Wen sie betrifft,
    steht im «Betrifft»."""
    people = _people(db, [i for r in ("to", "cc", "bcc") for i in roles[r]])
    outside = [u for u in people.values() if not policy.is_staff(u)]
    if outside:
        raise Invalid(f"Eine interne Nachricht geht nur an Mitarbeiter – "
                                        f"«{outside[0].display_name}» gehört ins «Betrifft».")


def _assert_asked(db: Session, msg: Message, to: list[int], actor: UserProfile) -> None:
    """**Wer intern gefragt wird, muss die Frage sehen** – stünde die Person nicht im Schloss (dem eigenen oder dem der
    beantworteten Nachricht), bekäme sie still keine Aufgabe (``tasks.may``). Wer sich selbst erinnert, steht danach darin."""
    if msg.channel != dc.INTERN or msg.viewers is None:
        return
    if actor.object_id in to and actor.object_id not in msg.viewers:
        msg.viewers = sorted({*msg.viewers, actor.object_id})
    left_out = [u for i, u in _people(db, to).items() if i not in msg.viewers]
    if left_out:
        raise Invalid(f"«{left_out[0].display_name}» sieht diese Nachricht nicht. Zuerst ins Schloss aufnehmen.", field="to")


def _incoming_call(data: MessageIn, roles: dict[str, list[int]], actor: UserProfile
                   ) -> tuple[int, dict[str, list[int]]]:
    """«Wurde angerufen»: der eine Kontakt im «An» ist der Anrufer, ich der Angerufene."""
    if not dc.channel(data.channel).live:
        raise Invalid("«Wurde angerufen» gibt es nur bei einem Anruf.")
    if len(roles["to"]) != 1:
        raise Invalid("Ein eingehender Anruf hat genau einen Anrufer.")
    return roles["to"][0], {**roles, "to": [actor.object_id]}


def write(db: Session, msg: Message, roles: dict[str, list[int]], *,
          answers: Optional[Message] = None, refs: Iterable[str] = (),
          thread: tuple[str, Optional[str]] = ("", None)) -> Message:
    """**Die eine Schreibstelle** – für eine erfasste wie für eine abgeglichene Nachricht
    (``services/mailbox``): Zeile und Beteiligte (ohne Dubletten). Das Anliegen
    (``topic``) setzt das Modell mit dem Betreff (``Message._topic``).

    **Das Schloss erbt der Faden** (``_inherited``): eine Nachricht ohne eigenes Schloss trägt das der Nachricht, auf die
    sie antwortet – ``answers`` (im ERP), ``refs`` (die Kennungen einer Mail), ``thread`` (Postfach und Gmails
    Unterhaltung). Ist jene wieder offen, ist sie es auch. Eine persönliche erbt nichts: sie hat ihre eigene Regel.

    **Intern an niemanden, mit Text, ist eine Notiz** (``dc.NOTE``): sie bittet um nichts und
    beantwortet nichts – das entscheidet der Server, nicht die Eingabe. Ohne Text bleibt sie,
    was sie ist: «Erledigt ohne Antwort» (``_ANSWERED``)."""
    if dc.is_note(msg.channel, msg.body or "", *(roles.get(r) for r in ("to", "cc", "bcc"))):
        msg.channel = dc.NOTE
    if msg.personal is None and (owner := dc.person_of(msg.channel)) is not None:
        msg.personal = [owner]          # aus einem persönlichen Postfach geht nie etwas offen hinaus
    if msg.viewers is None and msg.personal is None:
        msg.viewers = _inherited(db, msg, roles, answers, list(refs), thread)
    db.add(msg)
    db.flush()
    seen: set[tuple[int, str]] = set()
    for role, ids in roles.items():
        for oid in ids:
            if (oid, role) not in seen:
                seen.add((oid, role))
                db.add(MessageParty(message_id=msg.id, object_id=oid, role=role))
    db.flush()
    return msg


#: Die letzte Nachricht des Fadens – je Weg eine Bedingung, gefragt in dieser Reihenfolge (``_before``).
#: Eine persönliche Mail dazwischen zählt nicht: sie trägt kein Schloss, das jemand gesetzt oder geöffnet hätte.
_LAST = ("SELECT m.viewers FROM messages m WHERE m.is_active AND m.personal IS NULL AND m.id <> :id AND {} "
         "ORDER BY m.at DESC, m.id DESC LIMIT 1")
_BY_REFS = text(_LAST.format("m.rfc_id = ANY(:refs)"))
_BY_THREAD = text(_LAST.format("m.id IN (SELECT c.message_id FROM message_copies c "
                               "WHERE c.thread_id = :thread AND c.channel = :channel)"))
_BY_TOPIC = text(_LAST.format("""m.topic = :topic AND (m.sender_object_id = ANY(:p) OR EXISTS (
    SELECT 1 FROM message_parties x WHERE x.message_id = m.id AND x.object_id = ANY(:p)))"""))


def _before(db: Session, msg: Message, roles: dict[str, list[int]], refs: list[str],
            thread: tuple[str, Optional[str]]) -> Optional[Any]:
    """►►► **Die Nachricht, an die ``msg`` anschliesst** – ihr Schloss als Zeile, ``None``: es gibt keine. ◄◄◄

    Zuerst der wirkliche Faden: die Kennungen der Mail (``References``), dann Gmails Unterhaltung. Fehlt beides, das
    Anliegen: was wir selbst unter demselben Betreff schreiben, und von aussen nur eine Antwort («Re:»), immer mit
    derselben Person von aussen (intern: derselben Person). Eine fremde Anfrage mit zufällig gleichem Betreff
    («Offerte») gehört nicht dazu."""
    args = {"id": msg.id or 0}
    if refs and (row := db.execute(_BY_REFS, {**args, "refs": refs}).first()):
        return row
    if thread[1] and (row := db.execute(_BY_THREAD, {**args, "thread": thread[1], "channel": thread[0]}).first()):
        return row
    if not msg.topic or (msg.inbound and not dc.is_reply(msg.subject)):
        return None
    people = _people(db, [msg.sender_object_id, *(i for ids in roles.values() for i in ids)])
    outside = [i for i, u in people.items() if not policy.is_staff(u)]
    return db.execute(_BY_TOPIC, {**args, "topic": msg.topic, "p": outside or list(people)}).first()


def _inherited(db: Session, msg: Message, roles: dict[str, list[int]], answers: Optional[Message],
               refs: list[str], thread: tuple[str, Optional[str]]) -> Optional[list[int]]:
    """Das Schloss der Nachricht, an die ``msg`` anschliesst – ``None``: sie ist offen, oder es gibt keine."""
    if answers is not None:
        return list(answers.viewers) if answers.viewers is not None else None
    row = _before(db, msg, roles, refs, thread)
    return list(row[0]) if row and row[0] is not None else None


def inherit(db: Session, msg: Message) -> None:
    """Das Schloss des Fadens an eine Mail, die persönlich begann und jetzt beim Haus liegt (``mail_place.also_here``)."""
    if msg.viewers is not None:
        return
    here = db.query(MessageCopy).filter(MessageCopy.message_id == msg.id, MessageCopy.channel == msg.channel).first()
    msg.viewers = _inherited(db, msg, _roles(db, [msg.id])[msg.id], None, [],
                             (msg.channel, here.thread_id if here else None))
    db.flush()


# ---------------------------------------------------------------------------
# Persönlich – öffnen, und was nicht hierher gehört
# ---------------------------------------------------------------------------

def open_to_all(db: Session, message_id: int, who: UserProfile, whole: bool) -> Message:
    """►►► **«Für alle öffnen»** – ab jetzt sehen sie alle, überall: Verlauf, Suche, Aufgaben, KI, Anhänge. ◄◄◄ Das darf,
    wer sie bekam oder schrieb. ``whole``: das ganze Gespräch – jede persönliche Mail desselben Anliegens mit
    denselben Personen von aussen, die ``who`` sieht. Was später persönlich dazukommt, ist wieder persönlich."""
    from .mail_place import fresh
    msg = fresh(db, readable(db, message_id, who))
    if msg.personal is None:
        raise Conflict("Diese Nachricht sehen schon alle.")
    found = _conversation(db, msg, who) if whole else [msg]
    for m in {msg.id: msg, **{m.id: m for m in found}}.values():
        m.personal = None
    db.flush()
    return msg


def _outside(db: Session, msg: Message) -> list[int]:
    """Die Personen einer Nachricht, die nicht zu uns gehören – gibt es keine, alle anderen als ich."""
    roles = _roles(db, [msg.id])[msg.id]
    people = _people(db, [msg.sender_object_id, *(i for ids in roles.values() for i in ids)])
    return [i for i, u in people.items() if not policy.is_staff(u)] or list(people)


def _conversation(db: Session, msg: Message, who: UserProfile) -> list[Message]:
    if msg.topic in (dc.topic(None), dc.topic(dc.NO_SUBJECT)):
        return [msg]            # ohne Betreff ist es kein Gespräch: sonst ginge Fremdes mit auf
    people = _outside(db, msg)
    involved = db.query(MessageParty.message_id).filter(MessageParty.object_id.in_(people))
    return db.query(Message).filter(
        Message.is_active.is_(True), Message.topic == msg.topic, any_(Message.personal) == who.object_id,
        Message.sender_object_id.in_(people) | Message.id.in_(involved)).all()


def dismiss_problem(who: UserProfile, msg: Message) -> Optional[str]:
    """Der Satz, warum ``who`` diese Mail nicht aus dem ERP nehmen darf – oder ``None``. Nur eine Mail, die Gmail
    brachte: persönlich, wer sie bekam; beim Haus der Admin."""
    if not dc.is_mail(msg.channel) or msg.created_by is not None or msg.html:
        return "Aus dem ERP nehmen lässt sich nur eine Mail, die aus dem Postfach kam."
    return None if msg.personal is not None else policy.problem(who, "mail.dismiss", None)


def dismiss(db: Session, message_id: int, who: UserProfile, never: bool) -> None:
    """►► **«Gehört nicht ins ERP»** – die Mail wird geleert und steht nirgends mehr; in Gmail bleibt sie, unter «Übrige
    Mails» auch. ◄◄ ``never``: dieser Absender kommt künftig nie mehr herein. Bekam sie noch jemand von uns
    persönlich, sehe nur ich sie nicht mehr."""
    from . import mail_place
    msg = mail_place.fresh(db, readable(db, message_id, who))
    problem = dismiss_problem(who, msg)
    if problem:
        if msg.personal is None and dc.is_mail(msg.channel):
            policy.require(who, "mail.dismiss", None)
        raise Conflict(problem)
    if never and msg.inbound:
        sender = _people(db, [msg.sender_object_id]).get(msg.sender_object_id)
        if sender is not None and sender.email:
            box = msg.channel if msg.personal is None else dc.person(who.object_id)
            mail_place.decide(db, box, sender.email, False, who)
    rest = [i for i in msg.personal or [] if i != who.object_id]
    staff = [i for i, u in _people(db, rest).items() if policy.is_staff(u)]
    if staff:
        msg.personal = sorted(staff)
    else:
        msg.is_active, msg.subject, msg.body, msg.quote, msg.attachments = False, None, "", None, None
    db.flush()


def readable(db: Session, message_id: int, viewer: UserProfile) -> Message:
    """Eine Nachricht, die ``viewer`` sehen darf – sonst 404 (hinter dem Schloss gibt es sie
    für ihn nicht)."""
    msg = db.query(Message).filter(Message.id == message_id, Message.is_active.is_(True)).first()
    if msg is None or not lock.sees_message(viewer, msg):
        raise NotFound("Diese Nachricht gibt es nicht.")
    return msg


def retract_problem(db: Session, who: UserProfile, msg: Message) -> Optional[str]:
    """Der Satz, warum ``who`` diese Nachricht nicht zurücknehmen darf – oder ``None``. Nur eine Notiz:
    alles andere hat jemand bekommen oder erledigt ein Anliegen."""
    if msg.channel != dc.NOTE:
        return "Zurücknehmen lässt sich nur eine Notiz."
    return policy.problem(who, "note.retract", lock.creator_of(db, msg.created_by))


def assert_retract(db: Session, who: UserProfile, msg: Message) -> None:
    if msg.channel != dc.NOTE:
        raise Conflict(retract_problem(db, who, msg) or "")
    policy.require(who, "note.retract", lock.creator_of(db, msg.created_by))


def retract(db: Session, message_id: int, who: UserProfile) -> None:
    """►► **Eine Notiz zurücknehmen** – sie steht nirgends mehr (Verlauf, Suche, Wissen der KI); die Zeile
    bleibt, das Log hält fest, wer es war. Berichtigen heisst: zurücknehmen und neu schreiben. ◄◄"""
    msg = readable(db, message_id, who)
    assert_retract(db, who, msg)
    msg.is_active = False
    db.flush()


def _hand_to_mailbox(db: Session, msg: Message, roles: dict[str, list[int]], *,
                     now: bool = True, extra: Any = None, lang: Optional[str] = None) -> None:
    """**Eine Mail von uns nach aussen geht hinaus** – über das Postfach ihres Kanals. Das
    Postfach ist Pflicht: eine Mail, die das ERP als «verschickt» zeigt und die nie
    hinausging, wäre schlimmer als eine Ablehnung. Einen Modus «nur erfassen» gibt es nicht."""
    from . import mailbox, outbox
    outward = roles["to"] or roles["cc"] or roles["bcc"]
    if not (dc.is_mail(msg.channel) and outward):
        return
    if msg.inbound:
        return          # eine eingegangene Mail, von Hand erfasst – sie ging nie hinaus
    sender = _people(db, [msg.sender_object_id]).get(msg.sender_object_id)
    mailbox.assert_may_send(db, msg.channel, sender)
    msg.outgoing = True
    outbox.build(db, msg, extra=extra, lang=lang)       # gebaut jetzt – der Verlauf ist ab hier, was hinausgeht
    if now:
        mailbox.send_after(db)




# ---------------------------------------------------------------------------
# Beantwortet – EINE Abfrage
# ---------------------------------------------------------------------------

#: ►►► **Beantwortet ist, was eine spätere Nachricht VON UNS mit demselben Betreff
#: erreicht** – als Bedingung über eine Kandidatin ``m`` (Spalten ``id``, ``at``,
#: ``sender_object_id``, ``topic``, ``inbound``). ◄◄◄ Die eine Fassung der Regel; ``answered``
#: fragt sie für eine Liste, ``_UNANSWERED`` für alle, die an uns gehen. Je Kandidatin liest
#: sie nur ihr eigenes Anliegen ab ihrem Zeitpunkt (Index ``ix_messages_topic_at``).
#:
#: * **von uns** heisst: sie ging hinaus (``inbound`` aus) – die Richtung der Nachricht,
#:   nicht die Rolle ihres Absenders;
#: * **und sie ist auch draussen**: eine Mail, die noch wartet (``outgoing``) oder nicht
#:   gesendet wurde (``_FAILED``), hat niemanden erreicht und beantwortet nichts;
#: * **erreicht**: ihr Absender ist an der Antwort beteiligt (Absender, An, Cc, Bcc,
#:   Betrifft) – damit erledigt eine Antwort alle offenen Nachrichten des Anliegens;
#: * **wer fragt, beantwortet seine Frage nicht selbst** – ausser was von aussen kam (ein
#:   Mitarbeiter von seiner privaten Adresse) und der Erinnerung an mich (ich stehe in
#:   ihrem «An»);
#: * **was von aussen kam, bekommt die Antwort nach aussen** (eine Mail, ein Anruf);
#:   intern erledigt es nur die Nachricht ohne Text («Erledigt ohne Antwort»). «Ohne
#:   Text» heisst: kein Zeichen ausser Leerraum (``!~ '\S'``, wie ``str.strip``).
#: * **was eine Kollegin beantwortet, ist beantwortet**: schreibt sie von ihrer Adresse an uns alle (eine Mail
#:   zwischen uns ist für beide Seiten «an uns»), zählt es, wenn sie angesprochen war (``_BY_US``);
#: * eine **persönliche** Mail erledigt nur, wer sie sieht: eine Antwort des Hauses unter demselben Betreff gilt einer
#:   anderen Mail. Wer sie ans Haus weitergibt (Weiterleiten in Gmail), hat seine Aufgabe erledigt (``_PASSED_ON``);
#: * eine **geplante** Antwort (Zeitpunkt in der Zukunft) beantwortet noch nichts.
#: Wer zu uns gehört – einmal je Abfrage gelesen (``MATERIALIZED``: ein paar Zeilen, und der
#: Planer schätzt danach richtig, statt jede Nachricht teuer einzupreisen). Gebraucht nur
#: noch für «an einen Mitarbeiter» (die Erinnerung, die interne Frage).
_STAFF = ("WITH staff AS MATERIALIZED (SELECT object_id FROM user_profiles "
          "WHERE role = ANY(:staff) AND object_id IS NOT NULL) ")

#: ►►► **Nicht gesendet – die EINE Regel** (über eine Nachricht ``{m}``): der Versand gab auf
#: (``mail.gave_up``), sie wartet nicht mehr und ging nie hinaus (sie liegt in keinem Postfach). Gelesen
#: von «beantwortet» (``_ANSWERED``) und von der Anzeige an der Mail (``failed``). ◄◄◄
_FAILED = ("(NOT {m}.outgoing AND NOT EXISTS (SELECT 1 FROM message_copies k WHERE k.message_id = {m}.id) AND EXISTS ("
           "SELECT 1 FROM log g WHERE g.event = 'mail.gave_up' AND g.table_name = 'messages' "
           "AND g.row_key = {m}.id::text))")


#: ►►► **Nicht zugestellt** (über eine Nachricht ``{m}``): sie ging hinaus, aber ein Rückläufer
#: kam zurück (``mail.bounced``, ``mailbox._bounced``). Sie hat niemanden erreicht und
#: beantwortet nichts (``_ANSWERED``); an der Mail steht der Grund (``undelivered``). ◄◄◄
_BOUNCED = ("EXISTS (SELECT 1 FROM log b WHERE b.event = 'mail.bounced' "
            "AND b.table_name = 'messages' AND b.row_key = {m}.id::text)")


def undelivered(db: Session, ids: list[int]) -> dict[int, str]:
    """Welche dieser Nachrichten kamen nicht an – und der Satz dazu (``_BOUNCED``)?"""
    if not ids:
        return {}
    rows = db.execute(text(
        "SELECT DISTINCT ON (m.id) m.id, b.payload FROM messages m JOIN log b "
        "ON b.event = 'mail.bounced' AND b.table_name = 'messages' AND b.row_key = m.id::text "
        "WHERE m.id = ANY(:ids) ORDER BY m.id, b.id"), {"ids": list(ids)})
    out = {}
    for mid, payload in rows:
        p = payload or {}
        out[mid] = " – ".join(x for x in (p.get("recipients"), p.get("reason")) if x) or "zurückgekommen"
    return out


#: ►►► **Ein Anhang, der schon ein Dokument ist** – beim Freigeben aus einer Mail merkt sich das
#: Ereignis ``document.origin`` (``note_origin``), aus welcher Nachricht und welchem Anhang die
#: Datei kam. An der Mail steht dann das Dokument statt des Anhangs (``filed``). ◄◄◄
ORIGIN = "document.origin"


def note_origin(db: Session, document_object_id: int, message_id: int, index: int) -> None:
    """Der Anhang ``index`` der Nachricht ``message_id`` ist das Dokument – nur, wenn es den
    Anhang gibt (sonst merkt sich nichts etwas Falsches)."""
    msg = db.get(Message, message_id)
    if msg is None or not 0 <= index < len(msg.attachments or []):
        raise Invalid("Diesen Anhang gibt es nicht.", field="origin")
    from . import log
    log.event(db, ORIGIN, document_object_id, {"message": message_id, "index": index})


def filed(db: Session, ids: list[int]) -> dict[tuple[int, int], tuple[int, str]]:
    """Welche Anhänge dieser Nachrichten sind schon Dokumente – ``(Nachricht, Anhang)`` →
    ``(Nummer, «Art · Name»)``; ein gelöschtes Dokument zählt nicht, das jüngste gilt."""
    if not ids:
        return {}
    rows = db.execute(text(
        "SELECT (l.payload ->> 'message')::bigint, (l.payload ->> 'index')::int, d.object_id, "
        "d.art, d.name FROM log l JOIN documents d ON d.object_id = l.object_id "
        "WHERE l.event = :e AND (l.payload ->> 'message')::bigint = ANY(:ids) "
        "AND d.deleted_at IS NULL ORDER BY l.id"), {"e": ORIGIN, "ids": list(ids)})
    return {(m, i): (oid, joined([art, name])) for m, i, oid, art, name in rows}


def failed(db: Session, ids: list[int]) -> set[int]:
    """Welche dieser Nachrichten gingen nicht hinaus (``_FAILED``)?"""
    if not ids:
        return set()
    rows = db.execute(text(f"SELECT m.id FROM messages m WHERE m.id = ANY(:ids) AND "
                           f"{_FAILED.format(m='m')}"), {"ids": list(ids)})
    return {i for (i,) in rows}


def resend(db: Session, message_id: int, actor: UserProfile) -> Message:
    """**Neu senden** – eine Mail, die nicht hinausging, wieder zum Versand geben. Gezählt
    werden die Versuche danach von vorn (``mail.resend``)."""
    from . import log, mailbox
    msg = readable(db, message_id, actor)
    if not dc.is_mail(msg.channel):
        raise NotFound("Diese Mail gibt es nicht.")
    if message_id not in failed(db, [message_id]):
        raise Invalid(f"Die Mail «{msg.subject or ''}» wartet nicht auf einen neuen Versuch.")
    mailbox.assert_may_send(db, msg.channel, actor)
    sending.assert_address(db, _roles(db, [msg.id])[msg.id])
    msg.outgoing = True
    log.event(db, "mail.resend", None if msg.personal else msg.sender_object_id, {}, table="messages", row=msg.id)
    mailbox.send_after(db)
    return msg


_BY_US = """(NOT r.inbound OR (r.sender_object_id <> m.sender_object_id AND EXISTS (
            SELECT 1 FROM message_parties a JOIN user_profiles u ON u.object_id = a.object_id AND u.role = ANY(:staff)
             WHERE a.message_id = m.id AND a.role IN ('to', 'cc') AND a.object_id = r.sender_object_id)))"""
_PASSED_ON = "(m.personal IS NOT NULL AND r.personal IS NULL AND r.inbound AND r.sender_object_id = ANY(m.personal))"
#: Wozu eine Antwort gehört: zum selben Anliegen. Oder – nur bei einer Anfrage der Website, aus der ein Auftrag wurde
#: (``services/wishes``) – zu diesem Auftrag: geht seine Offerte hinaus, ist die Anfrage beantwortet.
_SAME_TOPIC = "r.topic = m.topic"
_SAME_ORDER = """r.id IN (SELECT b.message_id FROM message_parties a JOIN orders o ON o.object_id = a.object_id
            JOIN message_parties b ON b.object_id = a.object_id AND b.role = 'about'
           WHERE a.message_id = m.id AND a.role = 'about')"""
_ANSWER_BY = """SELECT {what} FROM messages r
   WHERE {link} AND r.is_active AND r.at <= :now AND r.id <> m.id
     AND r.channel <> 'note' AND NOT r.outgoing AND """ + _BY_US + """
     AND (m.personal IS NULL OR r.sender_object_id = ANY(m.personal))
     AND NOT """ + _FAILED.format(m="r") + """
     AND NOT """ + _BOUNCED.format(m="r") + """
     AND (r.at > m.at OR (r.at = m.at AND r.id > m.id))
     AND (m.inbound OR r.sender_object_id <> m.sender_object_id OR EXISTS (
            SELECT 1 FROM message_parties own WHERE own.message_id = m.id
               AND own.role = 'to' AND own.object_id = m.sender_object_id))
     AND (r.channel <> ALL(:inside) OR r.body !~ '\\S' OR NOT m.inbound)
     AND (r.sender_object_id = m.sender_object_id OR """ + _PASSED_ON + """ OR EXISTS (
            SELECT 1 FROM message_parties w WHERE w.message_id = r.id
               AND w.object_id = m.sender_object_id)){more}"""
_ANSWER = _ANSWER_BY.replace("{link}", _SAME_TOPIC)
_ANSWERED = "(EXISTS ({}) OR (m.wish IS NOT NULL AND EXISTS ({})))".format(
    *(_ANSWER_BY.replace("{link}", link).replace("{what}", "1").replace("{more}", "") for link in (_SAME_TOPIC, _SAME_ORDER)))


def _rule_params() -> dict:
    return {"staff": list(STAFF_ROLES), "now": clock.utcnow(),
            "inside": [k for k, c in dc.CHANNELS.items() if not c.outside]}


def answered(db: Session, ids: list[int]) -> set[int]:
    """►►► **Welche dieser Nachrichten sind beantwortet?** (``_ANSWERED``) ◄◄◄

    Gefragt wird **über alle Nachrichten**, nicht nur die geladenen: im Verlauf einer
    Person, die aus dem Cc genommen wurde, steht die Antwort nicht – erledigt ist die
    Nachricht trotzdem, und zwar überall gleich. Schreibt ein Kunde im selben Anliegen nach,
    wartet seine Nachricht weiter: sie ist jünger als die Antwort."""
    if not ids:
        return set()
    rows = db.execute(text(f"SELECT m.id FROM messages m WHERE m.id = ANY(:ids) "
                           f"AND {_ANSWERED}"),
                      {"ids": list(ids), **_rule_params()})
    return {i for (i,) in rows}


def answered_apart(db: Session, ids: list[int], viewer: Optional[UserProfile]) -> dict[int, str]:
    """►► **«Persönlich beantwortet»** – die Mail an uns ist erledigt, aber die Antwort sieht dieser Betrachter nicht. ◄◄
    Nachricht → wer antwortete; nur, wenn im Verlauf keine Antwort steht, die alle sehen."""
    if not ids:
        return {}
    apart = (_ANSWER.replace("{what}", "r.sender_object_id")
             .replace("{more}", " AND r.personal IS NOT NULL AND NOT :me = ANY(r.personal) ORDER BY r.at LIMIT 1"))
    seen = _ANSWER.replace("{what}", "1").replace("{more}", " AND (r.personal IS NULL OR :me = ANY(r.personal))")
    rows = db.execute(text(f"SELECT m.id, ({apart}) FROM messages m WHERE m.id = ANY(:ids) AND m.inbound "
                           f"AND m.personal IS NULL AND NOT EXISTS ({seen})"),
                      {"ids": list(ids), "me": getattr(viewer, "object_id", None) or 0, **_rule_params()}).all()
    found = {mid: oid for mid, oid in rows if oid}
    people = _people(db, found.values())
    return {mid: people[oid].display_name for mid, oid in found.items() if oid in people}


# ---------------------------------------------------------------------------
# Lesen – in Seiten
# ---------------------------------------------------------------------------

#: So viele Einträge hat eine Seite des Verlaufs – wie WhatsApp: die neuesten, ältere beim
#: Rollen.
PAGE = 30
#: Ein Cursor: (Zeitpunkt, id) – geliefert wird, was **davor** liegt.
Before = tuple[datetime, int]


def scope(db: Session, object_id: int) -> list[int]:
    """►►► **Wessen Nachrichten im Verlauf eines Datensatzes stehen** (Regel 2). ◄◄◄ Eine
    Firma spiegelt ihre Personen (dazu, was sie selbst betrifft); jeder andere Datensatz ist
    er selbst – eine Person als Absenderin oder Beteiligte, alles andere über «Betrifft».
    (Personen hat nur eine Firma: ``company_object_id`` zeigt auf nichts anderes.)"""
    return [object_id, *(oid for (oid,) in db.query(UserProfile.object_id).filter(
        UserProfile.company_object_id == object_id, UserProfile.object_id.isnot(None)).all())]


_INVOLVED = ("(m.sender_object_id = ANY(:t) OR m.id IN ("
             "SELECT message_id FROM message_parties WHERE object_id = ANY(:t)))")

_PAGE = f"""
SELECT m.id, m.at, m.group_id FROM messages m
 WHERE m.is_active AND {_INVOLVED} AND {{lock}} AND (m.at, m.id) < (:bat, :bid)
 ORDER BY m.at DESC, m.id DESC LIMIT :n"""

#: ►► **Ein Rundschreiben steht im Verlauf EINMAL.** ◄◄ Je Gruppe die Kopie an diese
#:    Person(en), sonst die erste – unter den Kopien, die im Verlauf stehen; dazu, an wie
#:    viele es ging. Ohne Zustand: eine Kopie erscheint, wenn sie die gewählte ist – so
#:    bleibt eine Gruppe auch über eine Seitengrenze hinweg eine Zeile.
_GROUPS = f"""
SELECT m.group_id, count(*) AS n,
       min(m.id) FILTER (WHERE {_INVOLVED} AND EXISTS (
           SELECT 1 FROM message_parties p WHERE p.message_id = m.id AND p.role = 'to'
              AND p.object_id = ANY(:t))) AS mine,
       min(m.id) FILTER (WHERE {_INVOLVED}) AS first
  FROM messages m WHERE m.group_id = ANY(:g) AND m.is_active AND {{lock}}
 GROUP BY m.group_id"""

def latest(db: Session) -> int:
    """Die Nummer der jüngsten Nachricht – steigt sie, ist etwas Neues da (die Oberfläche frischt
    den Verlauf auf)."""
    return int(db.query(func.max(Message.id)).scalar() or 0)


#: Die unerreichbare Grenze – «vor allem».
_END = (datetime(9999, 1, 1, tzinfo=timezone.utc), 2 ** 62)


def page(db: Session, targets: list[int], before: Optional[Before], limit: int,
         viewer: Optional[UserProfile]) -> tuple[list[tuple[int, datetime]], dict[int, int]]:
    """►►► **Eine Seite des Verlaufs** – die ``limit`` neuesten Nachrichten vor ``before``,
    an denen einer der ``targets`` beteiligt ist (Absender oder Partei), die neueste zuerst;
    dazu je Rundschreiben, an wie viele es ging. ◄◄◄ Gelesen werden nur Nummer und Zeit, in
    Stücken, bis die Seite voll ist – nie der ganze Verlauf. Was hinter einem Schloss steht,
    das ``viewer`` nicht öffnet, gibt es hier nicht (``services/viewers``)."""
    out: list[tuple[int, datetime]] = []
    sizes: dict[int, int] = {}
    if not targets or limit <= 0:
        return out, sizes
    bound = before or _END
    cond, extra = lock.sql(viewer, "m")
    page_sql, groups_sql = text(_PAGE.format(lock=cond)), text(_GROUPS.format(lock=cond))
    while len(out) < limit:
        batch = db.execute(page_sql, {"t": targets, "bat": bound[0], "bid": bound[1],
                                      "n": limit * 2, **extra}).all()
        if not batch:
            break
        groups = {r.group_id for r in batch if r.group_id}
        reps: dict[int, int] = {}
        if groups:
            for g, n, mine, first in db.execute(groups_sql, {"t": targets, "g": list(groups),
                                                             **extra}):
                reps[g] = mine or first
                sizes[mine or first] = n
        for r in batch:
            if not r.group_id or reps.get(r.group_id) == r.id:
                out.append((r.id, r.at))
                if len(out) == limit:
                    break
        bound = (batch[-1].at, batch[-1].id)
        if len(batch) < limit * 2:
            break
    shown = {i for i, _ in out}
    return out, {k: v for k, v in sizes.items() if k in shown}


def _names(db: Session, ids: Iterable[int]) -> dict[int, str]:
    """Wie ein beteiligter Datensatz heisst, der keine Person ist («Auftrag · …»)."""
    from .record_labels import labels
    return {k: r.label for k, r in labels(db, ids).items()}


def _roles(db: Session, ids: list[int]) -> dict[int, dict[str, list[int]]]:
    """Die Beteiligten je Nachricht: Rolle → Nummern."""
    out: dict[int, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    if ids:
        for mid, oid, role in db.query(MessageParty.message_id, MessageParty.object_id,
                                       MessageParty.role).filter(
                MessageParty.message_id.in_(ids)).order_by(MessageParty.id).all():
            out[mid][role].append(oid)
    return out


def load(db: Session, ids: list[int], viewer: Optional[UserProfile] = None) -> list[MessageOut]:
    """Die Nachrichten, wie die Oberfläche sie zeigt – ``viewer`` sagt, ob er das Schloss
    ändern darf (``may_lock``). Wer was sehen darf, hat der Aufrufer schon gefiltert."""
    from . import wishes
    if not ids:
        return []
    msgs = db.query(Message).filter(Message.id.in_(ids)).order_by(Message.at, Message.id).all()
    by_msg = _roles(db, ids)
    involved = {m.sender_object_id for m in msgs} | {i for m in msgs for i in (m.personal or [])} | {
        i for r in by_msg.values() for v in r.values() for i in v}
    people = _people(db, involved)
    names = _names(db, involved - set(people))
    extra = _mail_extra(db, msgs, by_msg, viewer)
    done = answered(db, [m.id for m in msgs])
    lost = failed(db, [m.id for m in msgs])
    back = undelivered(db, [m.id for m in msgs])
    docs = filed(db, [m.id for m in msgs])
    ordered = wishes.taken(db, [m.id for m in msgs if m.wish is not None])
    now = clock.utcnow()
    labels = _labels(db, [m.channel for m in msgs])
    firms = _firms(db, people)
    # Gelesen wird ohne Links, die für die Empfängerin handeln – gespeichert bleibt, was hinausging.
    clean = mail_link.without(db, *(t for m in msgs for t in (m.body, m.quote)))
    out = [_out(m, by_msg[m.id], m.id in done, people, now, labels, firms, names,
                texts=(clean[2 * i], clean[2 * i + 1]))
           for i, m in enumerate(msgs)]
    locked = {m.id: m for m in msgs}
    shown = _people(db, {i for m in msgs for i in (m.viewers or [])})
    for o in out:
        m = locked[o.id]
        if m.viewers is not None:
            o.viewers = [_ref(shown, i, firms) for i in m.viewers]
        if m.personal is not None:
            o.personal = [_ref(people, i, firms) for i in m.personal if i in people]
        o.may_lock = (viewer is not None and m.personal is None
                      and lock.change_problem(db, viewer, m.created_by) is None)
        if viewer is not None and dc.is_mail(m.channel):        # mir selbst antworte ich nicht
            o.reply_all = [p for p in o.reply_all if p.object_id != viewer.object_id] or o.reply_all
        if not _sees_bcc(m, viewer):
            o.bcc = []
        for key, value in extra.get(o.id, {}).items():
            setattr(o, key, value)
        o.may_retract = viewer is not None and retract_problem(db, viewer, m) is None
        o.failed = o.id in lost
        o.offer = m.wish is not None and o.id not in ordered
        o.undelivered = back.get(o.id)
        for i, a in enumerate(o.attachments):
            if (o.id, i) in docs:
                a.document_object_id, a.document_name = docs[(o.id, i)]
    return out


def _sees_bcc(m: Message, viewer: Optional[UserProfile]) -> bool:
    """Eine Blindkopie nennt das ERP nur, wer die Mail schrieb – was das Haus schreibt, schrieben alle."""
    own = dc.person_of(m.channel) is not None or (m.created_by is None and dc.is_mail(m.channel)
                                                  and m.sender_object_id != dc.company_of(m.channel))
    return not own or (viewer is not None and viewer.object_id == m.sender_object_id)


def _mail_extra(db: Session, msgs: list[Message], roles: dict[int, dict[str, list[int]]],
                viewer: Optional[UserProfile]) -> dict[int, dict[str, Any]]:
    """Was die Oberfläche an einer Mail dazu wissen muss, so wie ``viewer`` sie sieht: woraus eine Antwort hinausgeht,
    wo sie in Gmail liegt, was er mit ihr darf, und was ein anderer schon getan hat."""
    from . import mail_place, mailbox
    mails = [m for m in msgs if dc.is_mail(m.channel)]
    if not mails or viewer is None:
        return {}
    places = mail_place.copies(db, [m.id for m in mails])
    mine = dc.person(viewer.object_id) if viewer.object_id else ""
    ready = bool(mine) and mailbox.usable(db, mine) is not None
    house = next((c.key for c in channels(db) if c.mail), None)
    apart = answered_apart(db, [m.id for m in mails], viewer)
    before = _house_before(db, [m.id for m in mails if m.personal is not None and m.inbound], viewer)
    out: dict[int, dict[str, Any]] = {}
    for m in mails:
        own = dc.person_of(m.channel) is not None
        # Zuerst das Postfach des Kanals; ein persönliches nur, wenn es das eigene ist.
        spot = next((c for c in sorted(places.get(m.id, []), key=lambda c: c.channel != m.channel)
                     if dc.person_of(c.channel) is None or c.channel == mine), None)
        address = mailbox.address_of(db, spot.channel) if spot else None
        out[m.id] = {
            "reply_channel": (mine if ready and own and (m.personal is not None or m.channel == mine) else house if own else m.channel),
            "gmail_url": mailbox.gmail_url(address, spot) if spot and address else None,
            "may_open": m.personal is not None and viewer.object_id in m.personal,
            "may_dismiss": dismiss_problem(viewer, m) is None,
            "original": m.id in places,
            "answered_apart": apart.get(m.id),
            "house_before": m.id in before,
        }
    return out


_HOUSE_BEFORE = """SELECT m.id FROM messages m JOIN LATERAL (
    SELECT p.personal, p.viewers FROM messages p
     WHERE p.is_active AND p.topic = m.topic AND p.topic <> '' AND p.at < m.at AND p.channel <> ALL(:plain)
       AND (p.sender_object_id = m.sender_object_id OR EXISTS (
            SELECT 1 FROM message_parties x WHERE x.message_id = p.id AND x.object_id = m.sender_object_id))
     ORDER BY p.at DESC, p.id DESC LIMIT 1) last ON last.personal IS NULL AND {}
 WHERE m.id = ANY(:ids)"""


def _house_before(db: Session, ids: list[int], viewer: UserProfile) -> set[int]:
    """Welche dieser persönlichen Mails führen ein Gespräch weiter, das bisher beim Haus lief? – die letzte Mail davor,
    dasselbe Anliegen, dieselbe Person; nur, wenn ``viewer`` jene auch sieht."""
    if not ids:
        return set()
    seen, params = lock.sql(viewer, "last")
    rows = db.execute(text(_HOUSE_BEFORE.format(seen)), {"ids": ids, "plain": list(dc.CHANNELS), **params})
    return {i for (i,) in rows}


def _state(m, roles: dict[str, list[int]], answered: bool,
           staff: Callable[[int], bool], now: datetime) -> tuple[bool, bool]:
    """►►► **Offen und überfällig – die EINE Regel** (Regel 3). ◄◄◄ Gelesen vom Verlauf
    (``_out``) **und** von den Aufgaben (``open_threads``): zwei Fassungen hiessen zwei
    Antworten für dieselbe Nachricht."""
    at = _aware(m.at)
    is_open = (at <= now and not answered and asks_somebody(m, roles) and dc.to_us(
        channel_key=m.channel, inbound=m.inbound,
        to_staff=any(staff(i) for i in roles.get("to", []))))
    return is_open, is_open and now - at > dc.OVERDUE_AFTER


def asks_somebody(m: Any, roles: dict[str, list[int]]) -> bool:
    """►► **Die Aufgabe gehört, wer im «An» steht** – eine persönliche Mail, in der ich nur im Cc oder in der
    Blindkopie stehe, bittet mich um nichts. ◄◄ Beim Haus bittet jede (``asked``)."""
    return m.personal is None or not m.inbound or bool(set(roles.get("to", [])) & set(m.personal))


def asked(m: Any, roles: dict[str, list[int]], boxes: frozenset[int]) -> Optional[tuple[int, ...]]:
    """►► **Wer von uns gefragt ist** – ``None``: das Haus, wer immer Büro macht. ◄◄ Steht das Haus nicht im «An», aber
    jemand von uns mit eigenem Postfach (``boxes``), ist es diese Person."""
    to = roles.get("to", [])
    if m.personal is not None:
        return tuple(sorted(set(to) & set(m.personal)))
    if m.to_house:
        return None
    return tuple(sorted(set(to) & boxes)) or None


def _out(m: Message, roles: dict[str, list[int]], answered: bool,
         people: dict[int, UserProfile], now: datetime,
         labels: dict[str, tuple[str, Optional[str]]],
         firms: Optional[dict[int, str]] = None,
         names: Optional[dict[int, str]] = None, *, texts: tuple[str, str]) -> MessageOut:
    def ref(i: int) -> PersonRef:
        """Eine Person wie immer; ein anderer Datensatz («Betrifft», die Gesellschaft als
        Absenderin einer automatischen Mail) mit seinem Namen."""
        if i in people or not names or i not in names:
            return _ref(people, i, firms)
        return PersonRef(object_id=i, name=names[i])
    sender = ref(m.sender_object_id)
    refs = {r: [ref(i) for i in roles.get(r, [])] for r in dc.ROLES}
    at = _aware(m.at)
    is_open, overdue = _state(m, roles, answered, lambda i: _is_staff(people, i), now)
    address, name = labels.get(m.channel, (None, None))
    body, signature = (dc.split_signature(texts[0], sender.name) if dc.is_mail(m.channel)
                       else (texts[0], None))
    return MessageOut(
        id=m.id, channel=channel_out(m.channel, address, name), sender=sender,
        to=refs["to"], cc=refs["cc"], bcc=refs["bcc"], about=refs["about"],
        subject=m.subject, topic=dc.title(m.subject), body=body, signature=signature, at=at,
        quote=texts[1] or None,
        reply_subject=dc.reply_subject(m.subject),
        reply_all=[_ref(people, i, firms) for i in reply_all(m.sender_object_id, roles)
                   if i in people],
        ours=not m.inbound, open=is_open,
        overdue=overdue, planned=at > now,
        pending=bool(m.outgoing), attachments=m.attachments or [],
        to_house=m.to_house and dc.is_mail(m.channel) and m.inbound,
        delivery=dc.delivery_of(m.group_id, m.newsletter),
    )


#: Die Nachrichten, die an uns gehen können und nicht beantwortet sind – Kandidatinnen für
#: «offen». Was wir selbst hinausschicken, ist nie offen; ein stiller Kanal (Gespräch,
#: Notiz) auch nicht. Was hier steht, entscheidet danach ``_state`` – die eine Regel.
_UNANSWERED = text(f"""{_STAFF}
SELECT m.id, m.at, m.channel, m.sender_object_id, m.inbound, m.viewers, m.topic, m.personal, m.to_house
  FROM messages m
 WHERE m.is_active AND m.at <= :now AND m.channel <> ALL(:quiet)
   AND (m.inbound
        OR m.id IN (SELECT t.message_id FROM message_parties t
                     WHERE t.role = 'to' AND t.object_id IN (SELECT object_id FROM staff)))
   AND NOT {_ANSWERED}""")


def _open_messages(db: Session) -> tuple[list[tuple[Any, dict[str, list[int]]]], frozenset[int]]:
    """►► **Die offenen Nachrichten** (mit ihren Beteiligten) und wer davon Personal ist. ◄◄
    Dieselbe Regel wie im Verlauf (``_state``, ``_ANSWERED``). **Gezählt, nicht gebaut**: die
    Datenbank liefert nur, was an uns geht und unbeantwortet ist (``_UNANSWERED``) – ein paar
    Zeilen statt des ganzen Bestands; erst für sie werden Beteiligte geladen und ``_state``
    gefragt."""
    params = {**_rule_params(), "quiet": [k for k in dc.CHANNELS if dc.quiet(k)]}
    msgs = db.execute(_UNANSWERED, params).all()
    if not msgs:
        return [], frozenset()
    roles = _roles(db, [m.id for m in msgs])
    everyone = {m.sender_object_id for m in msgs} | {
        i for r in roles.values() for v in r.values() for i in v}
    staff = frozenset(oid for (oid,) in db.query(UserProfile.object_id).filter(
        UserProfile.object_id.in_(everyone), UserProfile.role.in_(STAFF_ROLES)).all())
    now = params["now"]
    return ([(m, roles[m.id]) for m in msgs
             if _state(m, roles[m.id], False, staff.__contains__, now)[0]], staff)


@dataclass(frozen=True)
class OpenThread:
    """Ein offenes Anliegen als Aufgabe (``services/tasks``): wo es steht, seit wann, und – an
    eine Mitarbeiterin intern – nur für sie."""
    place: int
    topic: str
    at: datetime
    only: Optional[int]
    #: Das Schloss der Nachricht – nur wer darin steht, bekommt die Aufgabe (``None``: offen).
    viewers: Optional[tuple[int, ...]] = None
    #: Eine persönliche Mail: nur diese Personen, auch kein Admin.
    personal: Optional[tuple[int, ...]] = None
    #: Wer von uns im «An» steht (``asked``) – ``None``: das Haus.
    asked: Optional[tuple[int, ...]] = None


def open_threads(db: Session) -> list[OpenThread]:
    """►► **Die offenen Anliegen** – dieselbe Regel wie im Verlauf (``_state``).
    Von aussen: am Absender (eine fremde Person). Intern an Personal: an jeder Angesprochenen,
    nur für sie. Je Ort und Anliegen eines, mit der ältesten offenen Nachricht. ◄◄"""
    found: dict[tuple, OpenThread] = {}
    messages, staff = _open_messages(db)
    boxes = frozenset(i for (c,) in db.query(Mailbox.channel).filter(Mailbox.is_active.is_(True))
                      if (i := dc.person_of(c)) is not None and i in staff) if messages else frozenset()
    for m, roles in messages:
        topic = m.topic or ""
        locked = tuple(m.viewers) if m.viewers is not None else None
        apart = tuple(m.personal) if m.personal is not None else None
        whom = asked(m, roles, boxes) if m.inbound else None
        places = ([(m.sender_object_id, None)] if m.inbound else
                  [(i, i) for i in roles.get("to", []) if i in staff])
        for place, only in places:
            at = _aware(m.at)
            key = (place, topic, locked, apart, whom)
            old = found.get(key)
            if old is None or at < old.at:
                found[key] = OpenThread(place=place, topic=topic, at=at, only=only, viewers=locked,
                                        personal=apart, asked=whom)
    return list(found.values())
