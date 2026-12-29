"""►►► **Senden und Unterschreiben – ein Dokument nach aussen.** ◄◄◄

* **Senden** ist eine Mail an einer Person (``services/sending``): die Dokumente stehen als
  «Betrifft» an ihr, sie trägt ihren Link (``services/mail_link``), **ohne Ablauf**.
* **Um eine Unterschrift gebeten wird nur mit der Mail** (``ask``, die EINE Stelle, die
  ``DocumentSignature`` anlegt): wer einen Block auf dem Papier hat (``a4.signers_on``) und die
  Mail bekommt – nie bei der Freigabe. Wer keine E-Mail hat, wird nie gebeten.
* **Unterschreiben** (``sign`` · ``decline``): wer auf der Seite ist (``mail_link.person``) und
  als Unterzeichner verlangt ist, unterschreibt (ein Zug auf dem Bildschirm) oder lehnt ab, mit Grund. Beides
  ist endgültig; **«Abgelehnt» ist das Ende** – danach unterschreibt niemand mehr.
* **Die Unterschrift steht auf dem Papier** (``signed_html``): das eingefrorene Papier trägt
  je Unterzeichner eine Marke; gezeigt wird es mit den Unterschriften darin. Gültig ist erst
  die Fassung, auf der alle stehen (Zustand ``Freigegeben``) – das Papier selbst ändert sich
  nie.
* **Gelöscht** führt ein alter Link auf einen Hinweis (410) – nie auf einen Fehler (``usable``).
* **Eine Liste der Unterzeichner** (``signers``): je Block auf dem Papier die Person, ihr Stand
  (offen · angefragt · unterschrieben · abgelehnt) und was jetzt geht – «Anfragen» (eine Mail an
  sie) oder, steht man selbst darin, «Unterschreiben» gleich im ERP (``sign_here``). Hängt das
  Dokument an einem anderen (von Hand unterschrieben und abgelöst, ``documents.replace``), geht
  nichts mehr – auch nicht über einen alten Link.
"""

from __future__ import annotations

import base64
import io
from html import escape
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock, report
from ..domain import communication as dc
from ..domain import documents as dd
from ..models import Document, DocumentSignature, MailLink, Message, UserProfile
from . import a4, documents, legal, paper_pdf, people
from ..domain import tongue
from ..domain.errors import Conflict, Gone, Invalid, TooLarge

#: So gross darf ein Unterschriftszug sein (PNG).
MAX_SIGNATURE_BYTES = 400 * 1024


# ---------------------------------------------------------------------------
# Verlangen und senden
# ---------------------------------------------------------------------------

def ask(db: Session, doc: Document, person_ids: list[int]) -> None:
    """►►► **Wer unterschreiben soll** – die EINE Stelle, die darum bittet: wer einen Block auf
    dem Papier hat und die Mail mit ihm bekommt (``services/sending.attach``). Wer schon gebeten
    ist, bleibt es; wer keine E-Mail hat, bekäme keinen Link und wird nie gebeten. ◄◄◄"""
    if documents.by_hand(db, doc):
        return
    have = {s.person_object_id for s in documents.signatures_of(db, [doc.id])[doc.id]}
    for oid in dict.fromkeys(person_ids):
        person = people.by_object_id(db, oid)
        if person is None or not person.email or oid in have:
            continue
        db.add(DocumentSignature(document_id=doc.id, person_object_id=oid,
                                 name=person.display_name or person.email or str(oid)))
    db.flush()


# ---------------------------------------------------------------------------
# Die Seite nach aussen
# ---------------------------------------------------------------------------

def usable(db: Session, docs: list[Document]) -> list[Document]:
    """Die Dokumente einer Mail, die es noch gibt – **ist keins mehr da, ist es ein Hinweis
    (410), kein Fehler**."""
    alive = [d for d in docs if d.deleted_at is None]
    if not alive:
        raise Gone("Dieses Dokument ist nicht mehr verfügbar. Bei Fragen antworten Sie bitte auf unsere Mail.")
    return alive


def signed_html(html: str, sigs: list[DocumentSignature], number: Optional[int] = None) -> str:
    """►►► **Das Papier mit seinen Unterschriften und seiner Nummer** – abgeleitet, nie
    gespeichert. ◄◄◄"""
    if number is not None:
        with tongue.speaking(a4.language_of(html)):
            html = html.replace(a4.NR_MARK, a4.numbered(str(number)))
    for s in sigs:
        mark = a4.SIG_MARK.format(s.person_object_id)
        if s.signed_at and s.image:
            # Das Datum zuerst, in einer Zeile, dann die Unterschrift – auf derselben Linie.
            day = clock.day(s.signed_at)
            put = (f'<span style="white-space:nowrap">{escape(day)}</span><img alt="Unterschrift" '
                   f'src="data:image/png;base64,{base64.b64encode(s.image).decode("ascii")}">')
        elif s.declined_at:
            put = f'<span class="bad">abgelehnt: {escape(s.reason or "")}</span>'
        else:
            put = ""
        html = html.replace(mark, put)
    return html


def _closed(db: Session, doc: Document, sigs: list[DocumentSignature], at: Optional[int]) -> bool:
    """►► **Hier unterschreibt niemand mehr** – gelöscht, abgelehnt (das Ende für alle) oder an
    einem anderen Dokument (abgelöst) oder nicht mehr gültig (``documents.SPENT``) oder nur von Hand (``documents.BY_HAND``). Die EINE Regel für ERP und Link. ◄◄"""
    return (doc.deleted_at is not None or at is not None or any(s.declined_at for s in sigs)
            or documents.spent(db, doc) or documents.by_hand(db, doc))


def view(db: Session, doc: Document, person: Optional[int]) -> dict[str, Any]:
    """**Was die Seite zu einem Dokument zeigt** – das Papier (mit Unterschriften), Zustand, was
    ``person`` (wer auf der Seite ist) tun kann."""
    sigs = documents.signatures_of(db, [doc.id])[doc.id]
    at = documents.hanging_at(db, [doc.id])[doc.id]
    raw = documents.raw_of(db, doc)
    html = (signed_html(raw.decode("utf-8", "replace"), sigs, doc.object_id) if raw and doc.mime == "text/html"
            else legal.html_of(db, doc))
    url = documents.file_url(db, doc)
    mine = next((s for s in sigs if person is not None and s.person_object_id == person), None)
    can = (["sign", "decline"] if mine and not mine.signed_at and not mine.declined_at
           and not _closed(db, doc, sigs, at) else [])
    return {"object_id": doc.object_id, "art": doc.art, "name": legal.name_of(doc) or doc.name,
            "status": documents.status_of(doc, sigs, at, []), "mime": doc.mime, "html": html,
            **({"url": None, "filename": None} if html else documents.outside_file(db, doc)),
            "pdf_url": paper_pdf.link(url, html),
            "signers": [{"name": s.name, "signed_at": s.signed_at, "declined_at": s.declined_at}
                        for s in sigs],
            "actions": can, "hangs_at": at}


def signers(db: Session, doc: Document, sigs: list[DocumentSignature], blocks: list[int],
            at: Optional[int], me: Optional[int]) -> list[dict[str, Any]]:
    """►►► **Wer unterschreibt – EINE Liste** für die Seite eines Dokuments im ERP. ◄◄◄ Je
    Block auf dem Papier (``a4.signers_on``, in seiner Reihenfolge; wer ohne Block gebeten wurde,
    danach) die Person, ihr Stand und was jetzt geht – die Oberfläche rechnet nichts nach:
    ``sign`` (ich selbst, noch offen oder angefragt), ``ask`` (jemand anders, noch offen, mit
    E-Mail – eine Mail an sie); angefragt heisst warten, nachgefasst wird wie mit jeder Mail."""
    by = {s.person_object_id: s for s in sigs}
    closed = _closed(db, doc, sigs, at)
    out: list[dict[str, Any]] = []
    for oid in dict.fromkeys([*blocks, *by]):
        s = by.get(oid)
        person = people.by_object_id(db, oid)
        state = ("signed" if s and s.signed_at else "declined" if s and s.declined_at
                 else "asked" if s else "open")
        actions: list[str] = []
        if not closed and state in ("open", "asked"):
            if oid == me:
                actions = ["sign"]
            elif state == "open" and person is not None and person.email:
                actions = ["ask"]
        out.append({"object_id": oid, "state": state, "actions": actions,
                    "name": s.name if s else (person.display_name if person else None) or str(oid),
                    "at": (s.signed_at or s.declined_at) if s else None,
                    "reason": s.reason if s else None})
    return out


def _mine(db: Session, doc: Document, person: Optional[int]) -> DocumentSignature:
    if doc.deleted_at is not None or "sign" not in view(db, doc, person)["actions"]:
        raise Conflict("Hier ist nichts mehr zu unterschreiben – laden Sie die Seite neu.")
    return (db.query(DocumentSignature).filter(DocumentSignature.document_id == doc.id,
                                               DocumentSignature.person_object_id == person)
            .with_for_update().first())


def sign(db: Session, doc: Document, person: Optional[int], image_data_url: str) -> None:
    """**Unterschreiben** – ein Zug als PNG; festgehalten mit Zeitpunkt und der Prüfsumme des
    Papiers, das unterschrieben wurde."""
    sig = _mine(db, doc, person)
    image = png(image_data_url)
    sig.image, sig.signed_at, sig.sha256 = image, clock.utcnow(), doc.sha256
    db.flush()


def sign_by_link(db: Session, link: MailLink, doc: Document, person: Optional[int], image_data_url: str) -> None:
    """►► **Unterschreiben auf ``/dokument``** – wie ``sign``; wer unterschrieb, bekommt gleich eine Bestätigung an die bei uns
    hinterlegte Adresse, vom selben Postfach wie die Mail mit dem Link (``acknowledge``). ◄◄"""
    from . import acknowledge, newsletter, objects
    sign(db, doc, person, image_data_url)
    sig = next(s for s in documents.signatures_of(db, [doc.id])[doc.id] if s.person_object_id == person)
    # Was das ERP selbst schreibt, schreibt die Gesellschaft – auch wenn die Mail mit dem Link persönlich hinausging.
    asked = db.get(Message, link.message_id).channel
    channel = asked if dc.person_of(asked) is None else newsletter.sending_channel(db)
    if channel is None:
        report.warn(f"Bestätigung zu {doc.object_id} nicht gesendet: kein Postfach der Gesellschaft ist verbunden.")
        return
    acknowledge.send(db, acknowledge.SIGNED, channel=channel, to=person,
                     nr=objects.obj_nr(doc.object_id), art=doc.art, name=sig.name, at=sig.signed_at,
                     about=[doc.object_id], viewers=doc.viewers)


def sign_here(db: Session, doc: Document, me: UserProfile, image_data_url: str) -> None:
    """►► **Ich unterschreibe gleich im ERP** – nur wer einen Block auf dem Papier hat, mit
    derselben Regel wie die Liste (``signers``: ``sign``) und demselben Zug wie über den Link. Kein
    Umweg über eine Mail an mich selbst. ◄◄"""
    sigs = documents.signatures_of(db, [doc.id])[doc.id]
    raw = documents.raw_of(db, doc) if doc.mime == "text/html" else None
    blocks = a4.signers_on(raw.decode("utf-8", "replace")) if raw else []
    at = documents.hanging_at(db, [doc.id])[doc.id]
    row = next((x for x in signers(db, doc, sigs, blocks, at, me.object_id)
                if x["object_id"] == me.object_id), None)
    if row is None or "sign" not in row["actions"]:
        raise Conflict("Hier ist für dich nichts zu unterschreiben – lade die Seite neu.")
    sig = next((s for s in sigs if s.person_object_id == me.object_id), None)
    if sig is None:
        sig = DocumentSignature(document_id=doc.id, person_object_id=me.object_id,
                                name=me.display_name or me.email or str(me.object_id))
        db.add(sig)
    sig.image, sig.signed_at, sig.sha256 = png(image_data_url), clock.utcnow(), doc.sha256
    db.flush()


def decline(db: Session, doc: Document, person: Optional[int], reason: str) -> None:
    """**Ablehnen** – mit Grund; endgültig, für alle."""
    reason = dd.clean(reason, dd.REASON_MAX)
    if not reason:
        raise Invalid("Bitte nennen Sie kurz den Grund.")
    sig = _mine(db, doc, person)
    sig.declined_at, sig.reason = clock.utcnow(), reason
    db.flush()


def mine(person: UserProfile) -> Optional[str]:
    """**Meine hinterlegte Unterschrift** als ``data:``-URL – oder nichts."""
    raw = person.signature
    return f"data:image/png;base64,{base64.b64encode(raw).decode('ascii')}" if raw else None


def keep(person: UserProfile, image_data_url: Optional[str]) -> None:
    """**Hinterlegen, ersetzen oder entfernen** (``None``) – nur die Person selbst (die Route ist
    ihre eigene). Ein Papier behält seine Kopie; nichts daran ändert sich."""
    person.signature = png(image_data_url) if image_data_url is not None else None


def png(data_url: str) -> bytes:
    """Ein Unterschriftszug aus der Zeichenfläche – nur ein echtes, kleines PNG."""
    head, _, data = (data_url or "").partition(",")
    if head != "data:image/png;base64" or not data:
        raise Invalid("Die Unterschrift fehlt.")
    try:
        raw = base64.b64decode(data, validate=True)
        from PIL import Image
        Image.open(io.BytesIO(raw)).verify()
    except Exception:
        raise Invalid("Die Unterschrift ist kein lesbares Bild.")
    if len(raw) > MAX_SIGNATURE_BYTES:
        raise TooLarge("Die Unterschrift ist zu gross.")
    return raw

