"""►►► **Das Paket einer Artikel-Fassung für den Lieferanten** (Inhaber 30.12.2026). ◄◄◄

Ein ZIP mit genau dem, was zu dieser Fassung gehört: 3D-Modell, Zeichnungen, Zuschnitte – jede Datei mit Nummer und
Fassung im Namen, damit beim Lieferanten nie zwei Stände gleich heissen. Nur eine Fassung, nach der noch gebaut wird
(gültig oder aufbrauchen). «Weitere Dateien» (CAD-Quelle, Fräsprogramm) bleiben im Haus. Gesendet wird nichts: das ZIP
lädt ein Mensch herunter.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..domain import article as art
from ..domain.errors import Conflict, NotFound
from ..models import Article, Document
from . import access, articles, documents, objects, versions
from .vat_package import Package, Paper

#: In diesen Zuständen wird nach der Fassung noch gebaut.
OPEN = ("valid", "use_up")


def problem(state: str, content: dict) -> str | None:
    """Warum es zu dieser Fassung kein Paket gibt – ``None`` = es gibt eines."""
    if state not in OPEN:
        return f"Diese Fassung ist {art.STATES.get(state, state)} – nach ihr wird nicht bestellt."
    if not content.get("step") and all(f["role"] == "other" for f in art.files(content)):
        return "Zu dieser Fassung gibt es keine Unterlagen für einen Lieferanten."
    return None


def package(db: Session, found: Article, n: int) -> Package:
    version = versions.by_n(db, found.object_id, n)
    nr = objects.version_nr(found.object_id, n)
    if version is None:
        raise NotFound(f"Fassung {nr} gibt es nicht.")
    why = problem(articles.states(db, found)[n].state, version.content)
    if why:
        raise Conflict(why, code="article_package")
    wanted = [(version.content["step"], "3D-Modell", None)] if version.content.get("step") else []
    count: dict[str, int] = {}
    for f in art.files(version.content):
        if f["role"] == "other":
            continue
        count[f["role"]] = count.get(f["role"], 0) + 1
        wanted.append((f["doc"], f"{art.ROLES[f['role']]} {count[f['role']]}", f.get("note")))
    docs = {d.object_id: d for d in db.query(Document).filter(Document.object_id.in_([w[0] for w in wanted]))}
    closed = access.closed(db, docs.values())
    papers = []
    for doc_nr, word, note in wanted:
        doc = docs.get(doc_nr)
        if doc is None or doc.deleted_at is not None or doc.id in closed:
            # Nur an Fassungen von früher möglich. Ein halbes Paket sähe aus wie ein ganzes.
            raise Conflict(f"Das Dokument {objects.obj_nr(doc_nr)} der Fassung {nr} ist gelöscht oder vertraulich.",
                           code="article_package")
        papers.append(Paper(documents.file_title(" ".join(x for x in (nr, word, note) if x)) + documents.ending(doc),
                            doc.file_id))
    return Package(nr, [], papers)
