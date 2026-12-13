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
"""

from __future__ import annotations

import base64
import io
from html import escape
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import documents as dd
from ..models import Document, DocumentSignature, UserProfile
from . import a4, documents, people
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
        html = html.replace(a4.NR_MARK, f"Nr. {number} · ")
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


def view(db: Session, doc: Document, person: Optional[int]) -> dict[str, Any]:
    """**Was die Seite zu einem Dokument zeigt** – das Papier (mit Unterschriften), Zustand, was
    ``person`` (wer auf der Seite ist) tun kann."""
    sigs = documents.signatures_of(db, [doc.id])[doc.id]
    raw = documents.raw_of(db, doc)
    html = signed_html(raw.decode("utf-8", "replace"), sigs, doc.object_id) if raw and doc.mime == "text/html" else None
    mine = next((s for s in sigs if person is not None and s.person_object_id == person), None)
    over = any(s.declined_at for s in sigs)
    can = ["sign", "decline"] if mine and not mine.signed_at and not mine.declined_at and not over else []
    return {"object_id": doc.object_id, "art": doc.art, "name": doc.name,
            "status": documents.status_of(doc, sigs), "mime": doc.mime, "html": html,
            "url": None if html else documents.file_url(db, doc), "filename": doc.filename,
            "signers": [{"name": s.name, "signed_at": s.signed_at, "declined_at": s.declined_at}
                        for s in sigs],
            "actions": can}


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

