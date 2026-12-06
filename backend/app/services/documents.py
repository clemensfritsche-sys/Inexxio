"""►►► **Dokumente – die drei Schreibstellen und ihre Ableitungen.** ◄◄◄

* ``file`` gibt frei: Datei in den Korb, Nummer, Art, Name, Referenzen – in einem Schritt.
  Vorher gibt es nichts (Regel 2). Dieselbe Datei zweimal ist dasselbe Dokument (Regel 1).
* ``attach`` / ``detach`` / ``set_field`` ändern Referenzen. Eine Referenz aus einem
  Pflichtfeld entfernt man nie hier, sondern ändert sie dort, wo das Feld steht (Regel 6).
* ``replace`` löst ein Dokument durch ein neues ab – wie einen Artikel, ohne dass etwas wandert.
* ``delete`` löscht, was nirgends hängt (Regel 8): Datei und Text sind weg, der Datensatz
  bleibt mit Art, Name, wer, wann, Grund.

Was sie ändern, schreibt die Datenbank selbst ins Log (``domain/log``). Sonst schreibt niemand in diese Tabellen. Wer was sieht,
entscheidet ``services/access`` – hier wird nur gefragt.
"""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass
from typing import Iterable, Optional

from sqlalchemy import String, func, or_
from sqlalchemy.orm import Session

from ..domain import documents as dd, step
from ..models import Attachment, Document, DocumentRef, DocumentSignature, UserProfile
from . import access, attachments, objects, record_labels
from ..domain.errors import Conflict, Invalid, NotFound
from ..core import clock


@dataclass(frozen=True)
class RefIn:
    """Eine Referenz, wie sie gesetzt wird."""

    object_id: int
    part: Optional[str] = None
    field: Optional[str] = None


# ---------------------------------------------------------------------------
# Lesen
# ---------------------------------------------------------------------------

def refs_of(db: Session, doc_ids: Iterable[int]) -> dict[int, list[DocumentRef]]:
    ids = set(doc_ids)
    out: dict[int, list[DocumentRef]] = {i: [] for i in ids}
    if not ids:
        return out
    for r in (db.query(DocumentRef).filter(DocumentRef.document_id.in_(ids),
                                           DocumentRef.is_active.is_(True))
              .order_by(DocumentRef.id).all()):
        out[r.document_id].append(r)
    return out


def signatures_of(db: Session, doc_ids: Iterable[int]) -> dict[int, list[DocumentSignature]]:
    ids = set(doc_ids)
    out: dict[int, list[DocumentSignature]] = {i: [] for i in ids}
    if not ids:
        return out
    for s in (db.query(DocumentSignature).filter(DocumentSignature.document_id.in_(ids))
              .order_by(DocumentSignature.id).all()):
        out[s.document_id].append(s)
    return out


def status_of(doc: Document, sigs: list[DocumentSignature]) -> str:
    return dd.status(dd.Facts(
        deleted=doc.deleted_at is not None, requested=len(sigs),
        signed=sum(1 for s in sigs if s.signed_at), declined=sum(1 for s in sigs if s.declined_at),
        replaced=doc.replaced_by_id is not None))


def by_object_id(db: Session, object_id: int) -> Document:
    doc = db.query(Document).filter(Document.object_id == object_id).first()
    if doc is None:
        raise NotFound(f"Ein Dokument {objects.obj_nr(object_id)} "
                                                    f"gibt es nicht.")
    return doc


def readable(db: Session, object_id: int, viewer: UserProfile) -> Document:
    """Ein Dokument, das ``viewer`` sehen darf – sonst 404 (wer es nicht sehen darf, erfährt
    auch nicht, dass es es gibt)."""
    doc = by_object_id(db, object_id)
    if not access.may(viewer, refs_of(db, [doc.id])[doc.id], viewers=doc.viewers):
        raise NotFound(f"Ein Dokument {objects.obj_nr(object_id)} "
                                                    f"gibt es nicht.")
    return doc


def file_url(db: Session, doc: Document) -> Optional[str]:
    return file_urls(db, [doc]).get(doc.id)


def file_urls(db: Session, docs: Iterable[Document]) -> dict[int, str]:
    """Je Dokument der Link seiner Datei – EINE Abfrage für alle."""
    by_file = {d.file_id: d.id for d in docs if d.file_id is not None}
    if not by_file:
        return {}
    rows = db.query(Attachment.id, Attachment.token).filter(Attachment.id.in_(list(by_file))).all()
    return {by_file[i]: attachments.public_url_of(t) for i, t in rows}


def is_public_file(db: Session, attachment_id: int) -> bool:
    """Ist diese Datei **öffentlich**? Nur die Rechtstexte einer eigenen Gesellschaft (AGB,
    Datenschutz – die Website zeigt sie jedem); alles andere ist privat."""
    from . import legal
    return db.query(DocumentRef.id).join(Document, Document.id == DocumentRef.document_id).filter(
        Document.file_id == attachment_id, Document.deleted_at.is_(None),
        DocumentRef.field.in_(tuple(legal.FIELD_OF.values()))).first() is not None


def shown_on(db: Session, object_id: int, viewer: UserProfile) -> list[Document]:
    """►►► **Regel 4: Ein Dokument erscheint genau dort, wohin seine Referenz zeigt.** ◄◄◄
    Keine Vererbung – auch nicht von der Person zur Firma."""
    q = (db.query(Document).join(DocumentRef, DocumentRef.document_id == Document.id)
         .filter(DocumentRef.object_id == object_id, DocumentRef.is_active.is_(True),
                 Document.deleted_at.is_(None)))
    return access.visible(q, viewer).distinct().order_by(Document.object_id).all()


def search(db: Session, viewer: UserProfile, q: str = "", *, limit: int = 100,
           offset: int = 0) -> list[Document]:
    """►►► **Die Suche – reine Datenbank, kein KI-Aufruf.** ◄◄◄ Nummer, Art und Name als
    Teilstring; der gelesene Text und die Stichworte (Deutsch und Englisch, beim Lesen von der
    KI geschrieben) über den Volltext. Geht darum auch ohne KI."""
    query = access.visible(db.query(Document), viewer)
    q = (q or "").strip()
    if q:
        like = f"%{q.lower()}%"
        words = " & ".join(w for w in "".join(c if c.isalnum() else " " for c in q).split())
        tests = [func.cast(Document.object_id, String).like(f"%{q}%"),
                 func.lower(Document.art).like(like), func.lower(Document.name).like(like),
                 func.lower(func.coalesce(Document.keywords, "")).like(like)]
        if words:
            tests.append(func.to_tsvector("simple", func.coalesce(Document.text, "") + " " +
                                          func.coalesce(Document.keywords, ""))
                         .op("@@")(func.to_tsquery("simple", words + ":*")))
        query = query.filter(or_(*tests))
    return query.order_by(Document.object_id.desc()).offset(offset).limit(limit).all()


def snippet(doc: Document, q: str) -> Optional[str]:
    """Wo im gelesenen Text das Gesuchte steht – ein Ausschnitt für die Trefferliste."""
    q = (q or "").strip().lower()
    text = doc.text or ""
    if not q or not text:
        return None
    at = text.lower().find(q.split()[0])
    if at < 0:
        return None
    start = max(0, at - 40)
    return ("… " if start else "") + " ".join(text[start:at + 80].split()) + " …"


# ---------------------------------------------------------------------------
# Schreiben
# ---------------------------------------------------------------------------

def sniff(raw: bytes, mime: str) -> str:
    """Die Sorte an den ersten Bytes – nicht am Dateinamen."""
    if raw[:5] == b"%PDF-":
        return "application/pdf"
    if raw[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    if step.is_step(raw):
        return step.MIME
    return (mime or "application/octet-stream").split(";")[0].strip()[:100]


def _check_refs(db: Session, refs: list[RefIn]) -> list[RefIn]:
    out: list[RefIn] = []
    for r in refs:
        if r.part is not None and not dd.PART.match(r.part):
            raise Invalid(f"«{r.part}» ist kein Teil eines Datensatzes.")
        if r.field is not None and r.field not in dd.FIELDS:
            raise Invalid(f"Ein Pflichtfeld «{r.field}» gibt es nicht.")
        if objects.resolve_object_type(db, r.object_id) is None:
            raise Invalid(f"Einen Datensatz {objects.obj_nr(r.object_id)} gibt es nicht.")
        if r not in out:
            out.append(r)
    return out


def file(db: Session, *, raw: bytes, filename: Optional[str], mime: str, art: str, name: str,
         source: str, refs: list[RefIn], actor: Optional[UserProfile],
         text: Optional[str] = None,
         keywords: Optional[str] = None, facts: Optional[dict] = None,
         viewers: Optional[list[int]] = None,
         replaces: Optional[int] = None,
         ) -> tuple[Document, bool]:
    """►►► **Freigeben – die einzige Stelle, an der ein Dokument entsteht.** ◄◄◄

    Gibt ``(Dokument, schon_da)`` zurück: dieselbe Datei ein zweites Mal legt nichts an,
    sondern liefert das vorhandene (Regel 1). Art und Name sind Pflicht – ohne KI tippt sie
    der Mensch (Regel 3); die Referenz darf leer sein.

    Ohne ``actor`` gibt das System frei (ein Beleg, den die Partei über ihren Link auslöst;
    die Übernahme beim Start). ``viewers`` ist das Schloss (``services/viewers``): leer = offen;
    eine Datei, die es schon gibt, behält ihres. ``replaces`` ist das Dokument, das es ersetzt
    (``replace``) – Teil der Freigabe, kein Zwischenzustand."""
    art, name = dd.clean(art, dd.ART_MAX), dd.clean(name, dd.NAME_MAX)
    if not art or not name:
        raise Invalid("Ohne Art und Name lässt sich nichts freigeben.")
    if source not in dd.SOURCES:
        raise Invalid(f"Eine Quelle «{source}» gibt es nicht.")
    facts = dd.clean_facts(facts)
    predecessor = _predecessor_for(db, replaces)
    digest = hashlib.sha256(raw or b"").hexdigest()
    same = (db.query(Document).filter(Document.sha256 == digest,
                                      Document.deleted_at.is_(None)).first())
    if same is not None:
        if predecessor is not None:
            replace(db, predecessor=predecessor, successor=same)
        return same, True
    refs = _check_refs(db, refs)
    mime = sniff(raw, mime)
    by = actor.id if actor is not None else None
    att = attachments.store_raw(db, raw, filename, mime)
    doc = Document(object_id=objects.next_object_id(db, "document"), art=art, name=name,
                   source=source, file_id=att.id, mime=mime, filename=filename or None,
                   byte_size=len(raw), sha256=digest, created_by=by,
                   text=(text or None) and text[:20000], keywords=(keywords or None) and keywords[:4000],
                   facts=facts or None,
                   viewers=viewers_of(db, viewers, actor))
    db.add(doc)
    db.flush()
    for r in refs:
        db.add(DocumentRef(document_id=doc.id, object_id=r.object_id, part=r.part,
                           field=r.field))
    db.flush()
    if predecessor is not None:
        replace(db, predecessor=predecessor, successor=doc)
    return doc, False


# ---------------------------------------------------------------------------
# Ersetzen – wie ein Artikel (``services/articles``)
# ---------------------------------------------------------------------------
#
# **Ein Dokument wird nicht überschrieben, es wird ersetzt.** Die eine Angabe
# ``replaced_by_id`` (alt → neu) entsteht mit der Freigabe des Nachfolgers; «Inaktiv» ist ihre
# Bedeutung. **Nichts wandert**: das alte Dokument behält jede Referenz, auch in Pflichtfeldern –
# das neue steht nur dort, wohin seine Freigabe zeigt. Ein Dokument in einer Reihe wird nicht
# gelöscht (``delete_problem``).

#: Wie weit eine Reihe gelesen wird – zyklensicher und gekappt.
MAX_CHAIN = 50


def replaceable_problem(predecessor: Document) -> Optional[str]:
    """►►► **Lässt sich dieses Dokument ersetzen?** ◄◄◄ ``None`` = ja. Zwei Formen derselben
    Regel: ``assert_replaceable`` wirft und kennt dazu den Nachfolger."""
    if predecessor.deleted_at is not None:
        return f"Dokument {objects.obj_nr(predecessor.object_id)} ist gelöscht – es lässt sich nicht ersetzen."
    if predecessor.replaced_by_id:
        return (f"Dokument {objects.obj_nr(predecessor.object_id)} ist bereits ersetzt – Nachfolger ist "
                f"{objects.obj_nr(predecessor.replaced_by_id)}. Ersetzt wird immer die neueste Fassung.")
    return None


def assert_replaceable(db: Session, predecessor: Document, successor: Document) -> None:
    """Wie ``replaceable_problem`` – dazu Selbstbezug, ein zweiter Vorgänger und ein Kreis."""
    problem = replaceable_problem(predecessor)
    if problem:
        raise Invalid(problem, field="replaces_object_id")
    if predecessor.object_id == successor.object_id:
        raise Invalid("Ein Dokument kann sich nicht selbst ersetzen – es ist dieselbe Datei.",
                      field="replaces_object_id")
    before = predecessor_of(db, successor)
    if before is not None:
        raise Invalid(f"Dokument {objects.obj_nr(successor.object_id)} ersetzt bereits "
                      f"{objects.obj_nr(before.object_id)} – ein Dokument hat höchstens einen Vorgänger.",
                      field="replaces_object_id")
    if predecessor.object_id in {d.object_id for d in chain_of(db, successor)}:
        raise Invalid(f"Dokument {objects.obj_nr(predecessor.object_id)} steht bereits in der Reihe von "
                      f"{objects.obj_nr(successor.object_id)} – daraus entstünde ein Kreis.",
                      field="replaces_object_id")


def replace(db: Session, *, predecessor: Document, successor: Document) -> None:
    """Den Vorgänger ablösen – **eine** Angabe, sonst nichts (keine Referenz wandert)."""
    assert_replaceable(db, predecessor, successor)
    predecessor.replaced_by_id = successor.object_id
    db.flush()


def _predecessor_for(db: Session, object_id: Optional[int]) -> Optional[Document]:
    """Das zu ersetzende Dokument laden und **vor** der Nummernvergabe prüfen – gesperrt, damit
    zwei gleichzeitige Freigaben es nicht beide ersetzen."""
    if object_id is None:
        return None
    found = (db.query(Document).filter(Document.object_id == int(object_id))
             .with_for_update().first())
    if found is None:
        raise Invalid(f"Ein Dokument {objects.obj_nr(int(object_id))} gibt es nicht – es kann nicht "
                      f"ersetzt werden.", field="replaces_object_id")
    problem = replaceable_problem(found)
    if problem:
        raise Invalid(problem, field="replaces_object_id")
    return found


def chain_of(db: Session, doc: Document) -> list[Document]:
    """Die Reihe **ab** diesem Dokument: ``[Nachfolger … neuestes]``."""
    out: list[Document] = []
    seen = {doc.object_id}
    cur = doc
    while cur.replaced_by_id and cur.replaced_by_id not in seen and len(out) < MAX_CHAIN:
        seen.add(cur.replaced_by_id)
        nxt = db.query(Document).filter(Document.object_id == cur.replaced_by_id).first()
        if nxt is None:
            break
        out.append(nxt)
        cur = nxt
    return out


def predecessor_of(db: Session, doc: Document) -> Optional[Document]:
    """Wen löst dieses Dokument ab? – die Gegenrichtung von ``replaced_by_id``, als Abfrage."""
    return db.query(Document).filter(Document.replaced_by_id == doc.object_id).first()


def viewers_of(db: Session, ids: Optional[list[int]], actor: Optional[UserProfile]
               ) -> Optional[list[int]]:
    from . import viewers
    return viewers.clean(db, ids, actor.object_id if actor is not None else None)


def add_refs(db: Session, doc: Document, refs: list[RefIn], actor: Optional[UserProfile]) -> None:
    """Referenzen an ein **vorhandenes** Dokument – wenn dieselbe Datei ein zweites Mal kommt
    (Regel 1) und doch dorthin gehört, wohin die zweite Freigabe zeigte."""
    have = {(r.object_id, r.part, r.field) for r in refs_of(db, [doc.id])[doc.id]}
    for r in _check_refs(db, refs):
        if (r.object_id, r.part, r.field) not in have:
            db.add(DocumentRef(document_id=doc.id, object_id=r.object_id, part=r.part,
                               field=r.field))
    db.flush()


def unread(doc: Document) -> bool:
    """**Noch nie gelesen** – die eine Regel, ob das Lesen aussteht. Gelesen ist, was Text,
    Stichworte oder Angaben trägt; ein Lesen ohne Text (eine Zeichnung) hinterlässt ``""``.
    Nicht «kein Text»: sonst liest die KI eine Zeichnung bei jedem Öffnen neu."""
    return (doc.file_id is not None and doc.text is None and not doc.keywords
            and not doc.facts)


def raw_of(db: Session, doc: Optional[Document]) -> Optional[bytes]:
    """Die Datei eines Dokuments – oder ``None`` (gelöscht)."""
    if doc is None or doc.file_id is None:
        return None
    from . import attachments
    att = db.query(Attachment).filter(Attachment.id == doc.file_id).first()
    return attachments.bytes_of(att) if att is not None else None


def attach(db: Session, doc: Document, object_id: int, actor: UserProfile) -> DocumentRef:
    """**Eine Referenz von Hand** – auf einen ganzen Datensatz. Teile setzt nur ein Feld."""
    if doc.deleted_at is not None:
        raise Conflict("Ein gelöschtes Dokument hängt nirgends mehr an.")
    (ref_in,) = _check_refs(db, [RefIn(object_id=object_id)])
    found = (db.query(DocumentRef).filter(
        DocumentRef.document_id == doc.id, DocumentRef.object_id == object_id,
        DocumentRef.part.is_(None), DocumentRef.field.is_(None),
        DocumentRef.is_active.is_(True)).first())
    if found is not None:
        return found
    ref = DocumentRef(document_id=doc.id, object_id=object_id)
    db.add(ref)
    db.flush()
    return ref


def detach(db: Session, doc: Document, ref_id: int, actor: UserProfile) -> None:
    """Eine Referenz entfernen – ausser ihr Datensatz braucht sie (Regel 6)."""
    ref = (db.query(DocumentRef).filter(DocumentRef.id == ref_id, DocumentRef.document_id == doc.id,
                                        DocumentRef.is_active.is_(True)).first())
    if ref is None:
        raise NotFound("Diese Referenz gibt es nicht (mehr).")
    if ref.field:
        raise Conflict(f"Das ist ein Pflichtfeld ({dd.FIELDS.get(ref.field, ref.field)}) – geändert wird es "
            f"dort, nie leer.")
    ref.is_active = False
    db.flush()


def set_field(db: Session, *, document_object_id: int, object_id: int, part: Optional[str],
              field: str, actor: Optional[UserProfile]) -> Document:
    """►►► **Ein Pflichtfeld setzen oder ändern – nie leeren.** ◄◄◄ Das Feld zeigt danach auf
    dieses Dokument; ein vorheriges verliert die Referenz (und lässt sich dann löschen)."""
    doc = by_object_id(db, document_object_id)
    if doc.deleted_at is not None:
        raise Conflict(f"Dokument {objects.obj_nr(doc.object_id)} ist gelöscht.")
    _check_refs(db, [RefIn(object_id=object_id, part=part, field=field)])
    old = (db.query(DocumentRef).filter(
        DocumentRef.object_id == object_id, DocumentRef.field == field,
        (DocumentRef.part == part) if part else DocumentRef.part.is_(None),
        DocumentRef.is_active.is_(True)).all())
    if any(r.document_id == doc.id for r in old):
        return doc
    for r in old:
        r.is_active = False
    db.add(DocumentRef(document_id=doc.id, object_id=object_id, part=part, field=field))
    db.flush()
    return doc


def field_document(db: Session, object_id: int, field: str,
                   part: Optional[str] = None) -> Optional[Document]:
    """Welches Dokument steht in diesem Pflichtfeld?"""
    q = (db.query(Document).join(DocumentRef, DocumentRef.document_id == Document.id)
         .filter(DocumentRef.object_id == object_id, DocumentRef.field == field,
                 DocumentRef.is_active.is_(True)))
    q = q.filter(DocumentRef.part == part) if part else q.filter(DocumentRef.part.is_(None))
    return q.order_by(DocumentRef.id.desc()).first()


def delete_problem(db: Session, doc: Document) -> Optional[str]:
    """Warum sich dieses Dokument (noch) nicht löschen lässt – oder ``None``."""
    if doc.deleted_at is not None:
        return "Es ist schon gelöscht."
    if doc.replaced_by_id or predecessor_of(db, doc) is not None:
        return "Es steht in einer Reihe (ersetzt oder ersetzt ein anderes) – es bleibt, wie ein Artikel."
    if refs_of(db, [doc.id])[doc.id]:
        return "Erst die Referenz entfernen – gelöscht wird nur, was nirgends hängt."
    return None


def delete(db: Session, doc: Document, reason: str, actor: UserProfile) -> None:
    """►►► **Löschen – nur, was nirgends hängt (Regel 8).** ◄◄◄ Die Datei und alles Gelesene
    sind danach weg, auch die Unterschriftsbilder; der Datensatz bleibt im Feed mit Art, Name,
    wer, wann und Grund. Offene Links zeigen «nicht mehr verfügbar»."""
    problem = delete_problem(db, doc)
    if problem:
        raise Conflict(problem)
    reason = dd.clean(reason, dd.REASON_MAX)
    if not reason:
        raise Invalid("Gelöscht wird mit Grund.")
    att = db.query(Attachment).filter(Attachment.id == doc.file_id).first() if doc.file_id else None
    for s in db.query(DocumentSignature).filter(DocumentSignature.document_id == doc.id).all():
        s.image = None
    doc.file_id, doc.sha256, doc.text, doc.keywords, doc.facts = None, None, None, None, None
    doc.deleted_at, doc.deleted_by, doc.delete_reason = clock.utcnow(), actor.id, reason
    if att is not None:
        from . import attachments
        db.flush()
        attachments.discard(db, att)
    db.flush()


# ---------------------------------------------------------------------------
# Vorschaubild – abgeleitet, nie gespeichert
# ---------------------------------------------------------------------------

def pdf_pages(raw: bytes) -> Optional[int]:
    try:
        import pypdfium2 as pdfium
        return len(pdfium.PdfDocument(raw))
    except Exception:
        return None


def preview_png(raw: bytes, mime: str, width: int = 360) -> Optional[bytes]:
    """**Die erste Seite als kleines Bild** – für die Kacheln. Bei Bildern das Bild selbst,
    bei einem PDF die erste Seite; sonst nichts (die Kachel zeigt dann die Sorte)."""
    try:
        from PIL import Image
        if mime == "application/pdf":
            import pypdfium2 as pdfium
            page = pdfium.PdfDocument(raw)[0]
            img = page.render(scale=width / max(page.get_width(), 1)).to_pil()
        elif mime.startswith("image/") and mime != "image/svg+xml":
            img = Image.open(io.BytesIO(raw))
            img.thumbnail((width, width * 2))
        else:
            return None
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="PNG", optimize=True)
        return buf.getvalue()
    except Exception:
        return None


def label_refs(db: Session, refs: list[DocumentRef]) -> dict[int, record_labels.Record]:
    return record_labels.labels(db, (r.object_id for r in refs))


def pages_to_pdf(pages: list[bytes]) -> bytes:
    """**Gescannte Seiten werden ein PDF** – Seite für Seite, in der Reihenfolge des Scans."""
    from PIL import Image, ImageOps
    imgs = []
    for raw in pages:
        try:
            img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw)))
            imgs.append(img.convert("RGB"))
        except Exception:
            raise Invalid("Eine Seite ist kein lesbares Bild.")
    if not imgs:
        raise Invalid("Keine Seite.")
    buf = io.BytesIO()
    imgs[0].save(buf, format="PDF", save_all=True, append_images=imgs[1:], resolution=150)
    return buf.getvalue()
