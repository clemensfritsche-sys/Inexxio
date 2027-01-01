"""►►► **Die Unterlagen eines Schritts – EINE Stelle** (Punkt 10, Inhaber 25.12.2026). ◄◄◄

Ein Schritt der Vorlage nennt Dokumente (``content.steps.<i>.documents``: PDF, Bild, 3D-Modell, Video als MP4). Am Auftrag
stehen sie am Schritt, nach der Fassung, nach der er läuft. **Ein Entwurf bindet nichts**; mit der Freigabe wird geprüft
(``assert_release``), hängt jedes Dokument an der Vorlage (``bind``), und was in einer freigegebenen Fassung steht, auch in
einer alten, wird nie gelöscht, abgelöst oder vertraulich. Eine neue Zeichnung ist also immer eine neue Fassung.

Dazu das 3D-Modell, die Zeichnungen und Zuschnitte der Artikelfassung, die gebaut wird (``content.step`` · ``files``) –
abgeleitet, nichts zu pflegen. Eine «weitere Datei» (CAD-Quelle, Fräsprogramm) kommt nie in die Halle.
"""

from __future__ import annotations

from typing import Any, Iterable, Optional

from sqlalchemy import tuple_
from sqlalchemy.orm import Session

from ..domain import article as art
from ..domain import file_text
from ..domain import template as tpl
from ..domain.errors import Conflict, Invalid
from ..domain.words import joined
from ..models import Document, Order, OrderDeviation, Piece, Template, UserProfile, Version
from ..schemas.step import StepDocumentOut
from . import access, documents, objects


def _rows(db: Session, nrs: Iterable[int]) -> dict[int, Document]:
    wanted = set(nrs)
    return {d.object_id: d for d in db.query(Document).filter(Document.object_id.in_(wanted))} if wanted else {}


# ─── Freigeben ──────────────────────────────────────────────────────────────────────────────────────

def _problem(nr: int, doc: Optional[Document], readable: bool, closed: bool) -> Optional[str]:
    word = f"Das Dokument {objects.obj_nr(nr)}"
    if doc is None or not readable:
        return f"{word} gibt es nicht."
    if doc.deleted_at is not None:
        return f"{word} ist gelöscht."
    if closed:
        return f"{word} ist vertraulich. Die Unterlagen eines Schritts muss jedes Personal öffnen können."
    if doc.mime.startswith("video/") and doc.mime != file_text.MP4:
        return f"{word} ist kein MP4. Das Video als MP4 (H.264) speichern, sonst läuft es nicht auf jedem Gerät."
    return None


def release_problem(db: Session, actor: UserProfile, content: dict[str, Any]) -> Optional[tuple[str, str]]:
    """Taugt jede Unterlage dieser Fassung? (Feld, Satz) – sonst ``None``. ↔ ``assert_release``."""
    steps = tpl.steps(content)
    found = {d.object_id: d for d in documents.hold(db, (d for s in steps for d in s.get("documents") or []))}
    refs = documents.refs_of(db, (d.id for d in found.values()))
    closed = access.closed(db, found.values())
    for i, step in enumerate(steps):
        for nr in step.get("documents") or []:
            doc = found.get(nr)
            why = _problem(nr, doc, doc is not None and access.may(actor, refs[doc.id], viewers=doc.viewers),
                           doc is not None and doc.id in closed)
            if why:
                return f"content.steps.{i}.documents", f"Schritt {i + 1}: {why}"
    return None


def assert_release(db: Session, actor: UserProfile, content: dict[str, Any]) -> None:
    why = release_problem(db, actor, content)
    if why:
        raise Invalid(why[1], field=why[0])


def bind(db: Session, content: dict[str, Any], template: int) -> None:
    """Jede Unterlage der freigegebenen Fassung hängt an ihrer Vorlage."""
    for doc in _rows(db, (d for s in tpl.steps(content) for d in s.get("documents") or [])).values():
        documents.attach(db, doc, template)


# ─── Eingefroren ────────────────────────────────────────────────────────────────────────────────────

#: So beginnt der Ort an einem Schritt, der nur in einem Auftrag gilt.
_ORDER = "des Auftrags "


def _where(db: Session, doc: Document) -> Optional[str]:
    """Wo das Dokument fest steht: an einem Schritt, der nur in einem Auftrag gilt (R86), sonst in der jüngsten freigegebenen
    Fassung einer Vorlage – «Fassung Nr-n, Schritt k»."""
    added = (db.query(OrderDeviation.content, Order.object_id).join(Order, Order.id == OrderDeviation.order_id)
             .filter(OrderDeviation.kind == "added", OrderDeviation.content["documents"].contains([doc.object_id])).first())
    if added is not None:
        return f"{_ORDER}{objects.obj_nr(added[1])}, Schritt «{added[0]['what']}»"
    v = (db.query(Version).join(Template, Template.object_id == Version.thing_object_id)
         .filter(Version.content["steps"].contains([{"documents": [doc.object_id]}])).order_by(Version.id.desc()).first())
    if v is None:
        return None
    n = next(i for i, s in enumerate(tpl.steps(v.content), start=1) if doc.object_id in (s.get("documents") or []))
    return f"der Vorlage {objects.version_nr(v.thing_object_id, v.n)}, Schritt {n}"


def _frozen(db: Session, doc: Document) -> Optional[str]:
    at = _where(db, doc)
    if at and at.startswith(_ORDER):
        return f"Das ist eine Unterlage {at}. Der Schritt gilt nur in diesem Auftrag, und seine Unterlage bleibt, wie sie ist."
    return at and f"Das ist eine Unterlage {at}. Sie bleibt, wie sie ist. Eine neue kommt mit einer neuen Fassung der Vorlage."


documents.FROZEN.append(_frozen)


def lock_problem(db: Session, doc: Document) -> Optional[str]:
    """Warum ``doc`` nicht vertraulich werden kann – jedes Personal muss die Unterlage am Schritt öffnen können."""
    at = _where(db, doc)
    return at and f"Das ist eine Unterlage {at}. Jedes Personal muss sie öffnen können."


def _replacing(db: Session, old: Document, new: Document, actor: UserProfile) -> None:
    """Wer ein vertrauliches Dokument ablöst, erbt sein Schloss und seine privaten Referenzen – eine Unterlage nie."""
    if access.closed(db, [old]) and (why := lock_problem(db, new)) is not None:
        raise Conflict(why, field="replaces")


documents.ON_REPLACE.append(_replacing)


# ─── Am Auftrag ─────────────────────────────────────────────────────────────────────────────────────

def _models(db: Session, pieces: list[Piece]) -> list[tuple[str, int]]:
    """Je Artikelfassung der Stücke («Nr-n») die Nummern ihrer Unterlagen: zuerst das 3D-Modell, dann Zeichnung und
    Zuschnitt."""
    keys = list(dict.fromkeys((p.article_object_id, p.version_n) for p in pieces))
    if not keys:
        return []
    content = {(v.thing_object_id, v.n): v.content or {} for v in db.query(Version).filter(
        tuple_(Version.thing_object_id, Version.n).in_(keys))}
    out = []
    for k in keys:
        c = content.get(k, {})
        nrs = [c.get("step"), *(f["doc"] for f in art.files(c) if f["role"] != "other")]
        out += [(objects.version_nr(*k), nr) for nr in nrs if nr]
    return out


def _out(nr: int, doc: Optional[Document], closed: set[int]) -> StepDocumentOut:
    problem = ("gibt es nicht" if doc is None else "gelöscht" if doc.deleted_at is not None
               else "vertraulich" if doc.id in closed else None)
    if doc is None or problem:
        return StepDocumentOut(object_id=nr, problem=problem)
    return StepDocumentOut(object_id=nr, name=joined([doc.art, doc.name]), mime=doc.mime)


def shown(db: Session, steps: list[dict[str, Any]], pieces: list[Piece]
          ) -> tuple[dict[int, StepDocumentOut], list[StepDocumentOut]]:
    """►► **Was am Auftrag zu öffnen ist** ◄◄ – je Nummer die Unterlage aller Schritte, dazu, was zu den Fassungen der Stücke gehört. EINE
    Abfrage für alle Dokumente; ein vertrauliches (nachträglich privat geworden) nie mit Namen. Lesen ist kein Öffnen:
    ins Log schreibt erst ``GET /documents/{nr}``."""
    models = _models(db, pieces)
    wanted = {d for s in steps for d in s.get("documents") or []}
    found = _rows(db, wanted | {nr for _, nr in models})
    closed = access.closed(db, found.values())
    return ({nr: _out(nr, found.get(nr), closed) for nr in wanted},
            [_out(nr, found.get(nr), closed).model_copy(update={"version_nr": word}) for word, nr in models])
