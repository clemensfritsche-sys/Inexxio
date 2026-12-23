"""►►► **Stimmt noch jede abgelegte Datei?** – der monatliche Vergleich der Prüfsummen (GeBüV Art. 3 und 10). ◄◄◄

Jedes Dokument trägt seit dem Ablegen die Prüfsumme seiner Bytes (``documents.sha256``). Der Takt (Aufgabe «files»)
liest jede Datei **einmal im Monat** und vergleicht: ``PER_RUN`` je Lauf, der Reihe nach, bis alle durch sind, die vor
diesem Monat abgelegt wurden.

* **Verändert oder weg** ist ein Befund: ``core/report`` ERROR (Google schickt dem Betreiber eine Mail) und das
  Ereignis ``document.file_broken`` am Dokument. Das ERP ändert nichts – wiederhergestellt wird aus der früheren
  Version im Speicher (``infra/README.md``, «Belege schützen»).
* **Gerade nicht erreichbar** ist keiner: der Lauf endet, der nächste macht dort weiter.
* **Wie weit er ist**, steht im Log: ``tick.files`` mit ``through`` (Dokument-Id) – keine eigene Tabelle.
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import BigInteger, cast, func
from sqlalchemy.orm import Session

from ..core import clock, report
from ..domain.errors import NotFound, Unavailable
from ..models import Attachment, Document, Log
from . import attachments, log, objects, tasks

#: So viele Dateien vergleicht ein Lauf – bei 288 Läufen am Tag ist auch eine grosse Ablage in Stunden durch.
PER_RUN = 20
#: Das Ereignis, unter dem der Takt das Getane festhält (``tick._one``) – darin die Stelle, bis zu der er kam.
EVENT = "tick.files"
#: Der Befund am Dokument.
BROKEN = "document.file_broken"

CHANGED = "Die Datei stimmt nicht mehr mit ihrer Prüfsumme überein."
MISSING = "Die Datei fehlt im Speicher."


def month_start() -> datetime:
    """Der Beginn dieses Monats (Europe/Zurich)."""
    return tasks.start_of(clock.today().replace(day=1))


def reached(db: Session, event: str = EVENT) -> int:
    """Bis zu welchem Dokument (``documents.id``) dieser Monat schon verglichen ist (``log_check``: bis zu welchem
    Tag)."""
    return int(db.query(func.max(cast(Log.payload["through"].astext, BigInteger)))
               .filter(Log.event == event, Log.at >= month_start()).scalar() or 0)


def due(db: Session, after: int, limit: int) -> list[int]:
    """Die nächsten Dokumente mit Prüfsumme, nicht gelöscht, vor diesem Monat abgelegt
    (neue kommen im nächsten dran)."""
    return [i for (i,) in db.query(Document.id).filter(
        Document.id > after, Document.deleted_at.is_(None), Document.sha256.isnot(None),
        Document.created_at < month_start()).order_by(Document.id).limit(limit)]


def problem(db: Session, doc: Document) -> Optional[str]:
    """Was an der Datei dieses Dokuments nicht stimmt – oder ``None``; ``Unavailable``, wenn der Speicher schweigt."""
    att = db.get(Attachment, doc.file_id) if doc.file_id is not None else None
    if att is None:
        return MISSING
    try:
        digest = hashlib.sha256(attachments.bytes_of(att)).hexdigest()
    except NotFound:
        return MISSING
    db.expunge(att)                                 # die Bytes nicht über die ganze Portion halten
    return None if digest == doc.sha256 else CHANGED


def run(db: Session, deadline: float) -> dict[str, int]:
    """►► **Eine Portion vergleichen** – was geschah, als Zahlen für das Log. ◄◄"""
    from . import tick

    def step(db_: Session, doc_id: int) -> Any:
        doc = db_.get(Document, doc_id)
        assert doc is not None
        try:
            why = problem(db_, doc)
        except Unavailable:
            return tick.STOP
        if why:
            report.error(f"Beleg-Prüfung: Dokument {objects.obj_nr(doc.object_id)} – {why}")
            log.event(db_, BROKEN, doc.object_id, {"why": why})
        return doc_id, bool(why)

    ran = tick.each(db, due(db, reached(db), PER_RUN), step, deadline, what="files")
    if not ran.done:
        return {}
    return {"checked": len(ran.done), "broken": sum(b for _, b in ran.done), "through": max(i for i, _ in ran.done)}
