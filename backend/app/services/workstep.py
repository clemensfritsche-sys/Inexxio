"""►►► **Der Arbeitsschritt – Anleitung, Unterlagen, Hilfsmittel** (Testlauf B4/B23/B50). ◄◄◄

Was ein Schritt trägt und wie es geprüft wird, steht im Kern (``domain/modules``: ``guides`` ·
``equips``, ``clean_step``). Hier steht, wofür es die Datenbank braucht – an EINER Stelle:

- ``problems`` – gibt es die Unterlagen (Dokument, nicht gelöscht) und Hilfsmittel (Artikel)?
  Dieselbe Prüfung für Artikel-Vorlage und Auftrag, im Entwurf und bei der Freigabe.
- ``link`` – **jede Unterlage hängt am Datensatz** (Artikel bzw. Auftrag), Teil ``step:<id>``,
  Pflichtfeld ``step.document``: so steht sie in seinen Kacheln, mit Schloss statt ×, und lässt
  sich nicht löschen (Regel 8). Die Liste am Schritt (``config.documents``) bleibt die Aussage;
  die Referenz ist ihre Folge, geschrieben einmal mit dem Schritt.
- ``aids`` – die Hilfsmittel, wie die Oberfläche sie zeigt: Artikel mit dem Ort ihrer Instanzen.
  **Nie verbraucht, nie reserviert** – ein Hilfsmittel ist eine Auskunft.
"""

from __future__ import annotations

from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from ..domain import modules, statuses as st, step
from ..models import Article, Document, Instance, InstanceUnit
from ..schemas.place import PlaceRef
from ..schemas.process import AidInstance, StepAid, StepDocument
from . import documents, objects, places, record_labels

#: Das Pflichtfeld einer Unterlage – Schloss statt ×, nie von aussen gesetzt (``fields``).
FIELD = "step.document"

#: Wie viele Instanzen eines Hilfsmittels höchstens genannt werden.
SHOWN = 5


def _numbers(config: Optional[dict[str, Any]], key: str) -> list[int]:
    """Die Nummern unter ``key`` – tolerant, denn die Form prüft ``clean_step``."""
    out: list[int] = []
    for item in (config or {}).get(key) or []:
        try:
            out.append(int(item))
        except (TypeError, ValueError):
            continue
    return out


def problems(db: Session, steps: list[dict[str, Any]]) -> list[str]:
    """►► Je Unterlage, die es nicht gibt, und je Hilfsmittel, das kein Artikel ist, ein Satz. ◄◄"""
    docs = {n for s in steps for n in _numbers(s.get("config"), modules.DOCUMENTS)}
    aids = {n for s in steps for n in _numbers(s.get("config"), modules.AIDS)}
    have_docs = {o for (o,) in db.query(Document.object_id).filter(
        Document.object_id.in_(docs), Document.deleted_at.is_(None))} if docs else set()
    have_aids = {o for (o,) in db.query(Article.object_id).filter(
        Article.object_id.in_(aids))} if aids else set()
    out = [f"Unterlage {objects.obj_nr(n)}: ein Dokument mit dieser Nummer gibt es nicht."
           for n in sorted(docs - have_docs)]
    out += [f"Hilfsmittel {objects.obj_nr(n)}: einen Artikel mit dieser Nummer gibt es nicht."
            for n in sorted(aids - have_aids)]
    return out + _model_problems(db, steps)


def _model_problems(db: Session, steps: list[dict[str, Any]]) -> list[str]:
    """►► Ein Prüfpunkt mit Bezug aufs 3D-Modell: das Modell hängt als Unterlage am selben
    Schritt (so trägt es die Referenz mit Schloss), und das Mass gibt es darin. ◄◄"""
    out: list[str] = []
    parsed: dict[int, set[str]] = {}
    for s in steps:
        config = s.get("config") or {}
        own = set(_numbers(config, modules.DOCUMENTS))
        for p in config.get("points") or []:
            ref = (p or {}).get("model") if isinstance(p, dict) else None
            if not ref:
                continue
            nr, dim, label = ref.get("document"), ref.get("dim"), p.get("label")
            if nr not in own:
                out.append(f"«{label}»: das Modell {objects.obj_nr(nr)} ist keine Unterlage dieses "
                           f"Schritts – erst als Unterlage anhängen.")
                continue
            if nr not in parsed:
                doc = db.query(Document).filter(Document.object_id == nr,
                                                Document.deleted_at.is_(None)).first()
                raw = documents.raw_of(db, doc) if doc is not None else None
                parsed[nr] = ({d.id for d in step.parse(raw.decode("utf-8", "replace")).dims}
                              if raw and step.is_step(raw) else set())
            if dim not in parsed[nr]:
                out.append(f"«{label}»: das Mass gibt es im Modell {objects.obj_nr(nr)} nicht.")
    return out


def link(db: Session, owner_object_id: int, rows: Iterable[Any]) -> None:
    """►► Jede Unterlage eines Schritts hängt am Datensatz – Teil ``step:<id>``, Feld
    ``step.document``. Die Schritte brauchen schon ihre ``id`` (nach ``flush``). ◄◄"""
    for row in rows:
        numbers = _numbers(row.config, modules.DOCUMENTS)
        if not numbers:
            continue
        found = {d.object_id: d for d in db.query(Document).filter(
            Document.object_id.in_(numbers))}
        for n in numbers:
            documents.add_refs(db, found[n], [documents.RefIn(
                object_id=owner_object_id, part=f"step:{row.id}", field=FIELD)], None)


def aids(db: Session, config: Optional[dict[str, Any]]) -> list[StepAid]:
    """►► Die Hilfsmittel eines Schritts – je Artikel seine Instanzen mit Ort (höchstens
    ``SHOWN``; verschrottete zählen nicht). ◄◄"""
    numbers = _numbers(config, modules.AIDS)
    if not numbers:
        return []
    named = {a.object_id: a for a in db.query(Article).filter(Article.object_id.in_(numbers))}
    rows = (db.query(Article.object_id, Instance.object_id)
            .join(Instance, Instance.article_id == Article.id)
            .join(InstanceUnit, InstanceUnit.instance_id == Instance.id)
            .filter(Article.object_id.in_(numbers),
                    InstanceUnit.status.notin_(st.TERMINAL_UNIT_STATUSES))
            .distinct().order_by(Instance.object_id).all())
    by_article: dict[int, list[int]] = {}
    for article, instance in rows:
        by_article.setdefault(article, []).append(instance)
    where = places.where_instances(db, [i for ids in by_article.values() for i in ids[:SHOWN]])
    return [StepAid(
        article_object_id=n,
        name=named[n].name if n in named else objects.obj_nr(n),
        instances=[AidInstance(object_id=i, place=PlaceRef.of(where.get(i)))
                   for i in by_article.get(n, [])[:SHOWN]])
        for n in numbers]


def named_documents(db: Session, config: Optional[dict[str, Any]]) -> list[StepDocument]:
    """►► Die Unterlagen eines Schritts mit Namen – wie überall benannt (``record_labels``:
    ein abgeschlossenes Dokument heisst «vertraulich»). ◄◄"""
    numbers = _numbers(config, modules.DOCUMENTS)
    named = record_labels.labels(db, numbers) if numbers else {}
    return [StepDocument(object_id=n, name=named[n].name if n in named else objects.obj_nr(n))
            for n in numbers]
