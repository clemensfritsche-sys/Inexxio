"""►►► **Dokumente – die drei Schreibstellen und ihre Ableitungen.** ◄◄◄

* ``file`` gibt frei: Datei in den Korb, Nummer, Art, Name, Referenzen – in einem Schritt.
  Vorher gibt es nichts (Regel 2). Dieselbe Datei zweimal ist dasselbe Dokument (Regel 1).
* ``add_refs`` (auch ``attach``) / ``detach`` / ``set_field`` ändern Referenzen – ``add_refs`` ist
  die eine Stelle, die eine gewöhnliche Referenz anlegt. Eine Referenz aus einem
  Pflichtfeld entfernt man nie hier, sondern ändert sie dort, wo das Feld steht (Regel 6).
* ``delete`` löscht, was nirgends hängt (Regel 8): Datei und Text sind weg, der Datensatz
  bleibt mit Art, Name, wer, wann, Grund.

Was sie ändern, schreibt die Datenbank selbst ins Log (``domain/log``). Sonst schreibt niemand in diese Tabellen. Wer was sieht,
entscheidet ``services/access`` – hier wird nur gefragt.
"""

from __future__ import annotations

import hashlib
import mimetypes
import os
import re
from dataclasses import dataclass
from pathlib import PurePath
from datetime import date
from typing import Callable, Iterable, Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session, aliased

from ..domain import documents as dd, file_text
from ..models import Attachment, Document, DocumentRef, DocumentSignature, UserProfile
from . import access, attachments, lookup, objects, record_labels, scan_pdf
from ..domain.errors import Conflict, Invalid, NotFound
from ..core import clock


@dataclass(frozen=True)
class RefIn:
    """Eine Referenz, wie sie gesetzt wird."""

    object_id: int
    part: Optional[str] = None
    field: Optional[str] = None


#: ►►► **Dokumente, die sich nie ablösen und nie löschen lassen** – je Bereich eine Satz-Funktion
#: (``None`` = nicht betroffen). Das Geld meldet das Rechnungspapier an (``services/invoices``,
#: R60, R71); dieses Modul kennt das Geld nicht. ◄◄◄
FROZEN: list[Callable[[Session, Document], Optional[str]]] = []
#: Wer ein Dokument als Beleg braucht, das im Feld abgelöst werden darf, aber nie gelöscht (die AGB einer Offerte).
KEPT: list[Callable[[Session, Document], Optional[str]]] = []

#: ►► **Was ein Modul über ein Dokument sagt** – ein Etikett ohne Handlung auf der Dokumentseite (E6-1: «gebucht |
#: Journal 17» an einer Lieferantenrechnung). Jedes Modul meldet sich an; das erste, das etwas sagt, gilt. ◄◄
STAMPS: list[Callable[[Session, Document], Optional[str]]] = []


#: ►► **Papiere, die niemand mehr unterschreibt**, weil sie nicht mehr gelten – je Bereich eine Satz-Funktion. ◄◄
SPENT: list[Callable[[Session, Document], Optional[str]]] = []


#: ►► **Papiere, die nur von Hand unterschrieben gelten** (die Jahresrechnung) – die Unterschrift kommt mit dem Scan, nie im ERP. ◄◄
BY_HAND: list[Callable[[Session, Document], bool]] = []


def by_hand(db: Session, doc: Document) -> bool:
    return any(fn(db, doc) for fn in BY_HAND)


def spent(db: Session, doc: Document) -> bool:
    return any(fn(db, doc) for fn in SPENT)


def stamp_of(db: Session, doc: Document) -> Optional[str]:
    """Das Etikett eines Moduls an ``doc`` – oder ``None``."""
    return next((said for fn in STAMPS if (said := fn(db, doc))), None)


#: Wer wissen muss, dass ein Papier abgelöst wird (alt, neu, wer) – prüft und wirft, bevor sich etwas ändert.
ON_REPLACE: list[Callable[[Session, Document, Document, UserProfile], None]] = []


def frozen_problem(db: Session, doc: Document) -> Optional[str]:
    """Warum ``doc`` unverrückbar ist – oder ``None``."""
    return next((why for fn in FROZEN if (why := fn(db, doc))), None)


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


#: Die Personen mit einem Unterschriftsblock auf einem Papier, in seinen Angaben (``facts``) – mit der Freigabe
#: gelesen (``file``): das Papier ändert sich nie, eine Liste muss es darum nie öffnen.
SIGNERS_FACT = "signers"


def _blocks_on(raw: bytes, mime: str) -> list[int]:
    from . import a4
    return a4.signers_on(raw.decode("utf-8", "replace")) if mime == "text/html" else []


def status_of(doc: Document, sigs: list[DocumentSignature], at: Optional[int] = None,
              blocks: Optional[list[int]] = None) -> str:
    """Der Zustand; ``at`` = das Dokument, an dem es hängt (``hanging_at``); ``blocks`` = wer einen Block auf dem
    Papier hat, wenn es ohnehin offen liegt (sonst aus den Angaben)."""
    if blocks is None:
        blocks = list((doc.facts or {}).get(SIGNERS_FACT) or [])
    return dd.status(dd.Facts(
        deleted=doc.deleted_at is not None, requested=len(sigs),
        signed=sum(1 for s in sigs if s.signed_at), declined=sum(1 for s in sigs if s.declined_at),
        hangs=at is not None, open=len(set(blocks) - {s.person_object_id for s in sigs})))


def hanging_at(db: Session, doc_ids: Iterable[int]) -> dict[int, Optional[int]]:
    """►► **An welchem Dokument ein Dokument hängt** – je Dokument die Nummer (die neueste), sonst
    ``None``. Eine abgelöste Fassung hängt am neuen Dokument (der Scan, auf dem alle
    unterschrieben haben), eine Anlage an ihrem Vertrag (Regel 4). Wer so hängt, wird nicht mehr
    unterschrieben. ◄◄"""
    ids = set(doc_ids)
    out: dict[int, Optional[int]] = {i: None for i in ids}
    if not ids:
        return out
    target = aliased(Document)
    for doc_id, nr in (db.query(DocumentRef.document_id, target.object_id)
                       .join(target, target.object_id == DocumentRef.object_id)
                       .filter(DocumentRef.document_id.in_(ids), DocumentRef.is_active.is_(True),
                               target.deleted_at.is_(None))
                       .order_by(DocumentRef.id).all()):
        out[doc_id] = nr
    return out


def by_object_id(db: Session, object_id: int) -> Document:
    doc = db.query(Document).filter(Document.object_id == object_id).first()
    if doc is None:
        raise NotFound(f"Ein Dokument {objects.obj_nr(object_id)} "
                                                    f"gibt es nicht.")
    return doc


def hold(db: Session, object_ids: Iterable[int]) -> list[Document]:
    """►► **Diese Dokumente festhalten** ◄◄ – ihre Zeilen, frisch gelesen, bis zum Ende der Anfrage. Wer löscht, ablöst, das
    Schloss setzt oder einfriert, tut es nacheinander: sonst sähe keiner von zweien, was der andere gerade tut."""
    db.flush()
    return (db.query(Document).filter(Document.object_id.in_(set(object_ids))).order_by(Document.id)
            .with_for_update(key_share=True).populate_existing().all())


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
    """Je Dokument der Link seiner Datei – EINE Abfrage für alle. Der eines vertraulichen Dokuments ist befristet
    (``attachments.sealed_url``): ausgegeben wird er nur, wo das Dokument selbst schon gezeigt werden darf."""
    by_file = {d.file_id: d for d in docs if d.file_id is not None}
    if not by_file:
        return {}
    closed = access.closed(db, by_file.values())
    rows = db.query(Attachment.id, Attachment.token).filter(Attachment.id.in_(list(by_file))).all()
    return {by_file[i].id: attachments.sealed_url(i, t, by_file[i].viewers) if by_file[i].id in closed
            else attachments.public_url_of(t) for i, t in rows}


def erp_url(db: Session, doc: Document) -> Optional[str]:
    """Der Link der Datei **im ERP**: er nennt die Nummer des Dokuments, und die Datei heisst beim Herunterladen
    danach (``download_name``). Website und Konto bekommen ``file_url`` – dort behält sie ihren Namen."""
    url = file_url(db, doc)
    return attachments.numbered(url, doc.object_id) if url else None


def outside_file(db: Session, doc: Document) -> dict[str, Optional[str]]:
    """**Die Datei auf der Seite einer Mail** – ihre Adresse und wie sie dort heisst: nach dem Dokument, ohne unsere
    Nummer (``outside_name``)."""
    url = file_url(db, doc)
    if url is None:
        return {"url": None, "filename": None}
    token = db.query(Attachment.token).filter(Attachment.id == doc.file_id).scalar()
    return {"url": attachments.named(url, token), "filename": outside_name(doc, closed=bool(access.closed(db, [doc])))}


#: Was in einem Dateinamen nicht stehen kann (Windows, macOS, Linux).
_NOT_IN_NAMES = re.compile(r'[\\/:|]')
_DROPPED = re.compile(r'[*?"<>\x00-\x1f\x7f\u200e\u200f\u202a-\u202e\u2066-\u2069]')
_ENDING = re.compile(r"\.[A-Za-z0-9]{1,8}")


def download_name(doc: Document, *, closed: bool) -> str:
    """►► **Wie eine abgelegte Datei heisst, die man aus dem ERP herunterlädt** ◄◄ – «100000149 Rechnung Hydro AG.pdf»: so
    findet man vom Papier in einem Ordner zurück zum Dokument. Ein vertrauliches nennt nur seine Nummer. Gerechnet beim
    Ausliefern; die Datei und ihr ursprünglicher Name (``filename``) bleiben, wie sie sind."""
    return f"{doc.object_id} {'' if closed else _title(doc)}".rstrip(" .") + ending(doc)


def outside_name(doc: Document, *, closed: bool) -> str:
    """**Wie sie bei der Kundschaft heisst** – «Rechnung Hydro AG.pdf» statt «scan.pdf», ohne unsere Nummer. Ein
    vertrauliches heisst nur «Dokument»."""
    return (not closed and _title(doc).rstrip(" .") or "Dokument") + ending(doc)


def _title(doc: Document) -> str:
    """Art und Name, so wie sie in einem Dateinamen stehen können."""
    return file_title(doc.name if doc.name.casefold().startswith(doc.art.casefold()) else f"{doc.art} {doc.name}")


def file_title(words: str) -> str:
    """Ein Text, so wie er in einem Dateinamen stehen kann."""
    clean = " ".join(_DROPPED.sub(" ", _NOT_IN_NAMES.sub("-", words)).split())
    return clean[:120].rsplit(" ", 1)[0] if len(clean) > 120 else clean


def ending(doc: Document) -> str:
    ending = os.path.splitext(doc.filename or "")[1]
    return (ending if _ENDING.fullmatch(ending) else mimetypes.guess_extension(doc.mime) or "").lower()


def of_file(db: Session, attachment_id: int) -> Optional[Document]:
    """Das Dokument, zu dem eine Datei gehört – oder ``None`` (ein Bild, eine Datei im Korb)."""
    return db.query(Document).filter(Document.file_id == attachment_id).first()


def basket_file(db: Session, token: str) -> Attachment:
    """Eine Datei aus dem Korb über ihren Schlüssel (Gespräch, Vorschlag) – die Datei eines vertraulichen Dokuments
    ist hier keine: sie öffnet nur über das Dokument."""
    att = attachments.get_by_token(db, token)
    doc = of_file(db, att.id)
    if doc is not None and access.closed(db, [doc]):
        raise NotFound("Diese Datei gibt es im Korb nicht.")
    return att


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
    """►►► **Die Suche – reine Datenbank, kein KI-Aufruf.** ◄◄◄ Nummer, Art, Name und Dateiname als
    Teilstring; über den Volltext jedes Wort, egal wo es steht: Art, Name, Dateiname, gelesener Text und Stichworte
    (Deutsch und Englisch, beim Lesen von der KI geschrieben). Geht darum auch ohne KI."""
    query = access.visible(db.query(Document), viewer)
    q = (q or "").strip()
    if q:
        words = " & ".join(w for w in "".join(c if c.isalnum() else " " for c in q).split())
        tests = [lookup.matches(q, Document.object_id, Document.art, Document.name,
                                Document.filename, Document.keywords)]
        if words:
            # «GmbH_Meldung.xlsx» wäre für den Volltext EIN Wort – in Namen trennt alles, was kein Buchstabe ist.
            title = func.regexp_replace(func.concat_ws(" ", Document.art, Document.name, Document.filename),
                                        "[^[:alnum:]]+", " ", "g")
            # Eine Nummer mit Abständen steht im gelesenen Text meist ohne («100 000 216»).
            nr = lookup.plain(q)
            wanted = f"({words}:*) | {nr}:*" if nr != q and nr.isdigit() else words + ":*"
            tests.append(func.to_tsvector("simple", func.concat_ws(" ", title, Document.text, Document.keywords))
                         .op("@@")(func.to_tsquery("simple", wanted)))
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

def name_of(filename: Optional[str]) -> str:
    """Ein Name aus dem Dateinamen – der Vorschlag, wenn niemand die Datei lesen konnte."""
    return " ".join(PurePath(filename or "").stem.replace("_", " ").split())[:dd.NAME_MAX]


def check_refs(db: Session, refs: list[RefIn], field: Optional[str] = None) -> list[RefIn]:
    """Die Referenzen, wie sie gesetzt werden – ohne Dubletten; eine unbekannte Nummer, ein
    falscher Teil oder ein unbekanntes Pflichtfeld wird abgewiesen (mit ``field``, woher sie kam)."""
    out: list[RefIn] = []
    known = objects.types_of(db, (r.object_id for r in refs))     # eine Abfrage für alle
    for r in refs:
        if r.part is not None and not dd.PART.match(r.part):
            raise Invalid(f"«{r.part}» ist kein Teil eines Datensatzes.")
        if r.field is not None and r.field not in dd.FIELDS:
            raise Invalid(f"Ein Pflichtfeld «{r.field}» gibt es nicht.")
        if r.object_id not in known:
            raise Invalid(f"Einen Datensatz {objects.obj_nr(r.object_id)} gibt es nicht.", field=field)
        if r not in out:
            out.append(r)
    return out


def file(db: Session, *, raw: bytes, filename: Optional[str], mime: str, art: str, name: str,
         source: str, refs: list[RefIn], actor: Optional[UserProfile],
         text: Optional[str] = None,
         keywords: Optional[str] = None, facts: Optional[dict] = None,
         viewers: Optional[list[int]] = None,
         object_id: Optional[int] = None, language: Optional[str] = None,
         ) -> tuple[Document, bool]:
    """►►► **Freigeben – die einzige Stelle, an der ein Dokument entsteht.** ◄◄◄

    Gibt ``(Dokument, schon_da)`` zurück: dieselbe Datei ein zweites Mal legt nichts an,
    sondern liefert das vorhandene (Regel 1). Art und Name sind Pflicht – ohne KI tippt sie
    der Mensch (Regel 3); die Referenz darf leer sein.

    Ohne ``actor`` gibt das System frei (ein Beleg, den die Partei über ihren Link auslöst;
    die Übernahme beim Start). ``viewers`` ist das Schloss (``services/viewers``): leer = offen;
    eine Datei, die es schon gibt, behält ihres.

    ``object_id``: die Nummer ist schon gezogen (``objects.next_object_id(db, "document")``),
    weil sie auf dem Papier selbst steht – die Rechnung (R1). Dann gibt es kein «schon da»: liegt
    dieselbe Datei schon ab, ist das ein Konflikt, nie still ein anderes Dokument.

    ``language``: ohne Angabe steht sie auf dem Papier selbst (``a4.written_in``); eine fremde Datei hat keine."""
    from . import a4
    art, name = dd.clean(art, dd.ART_MAX), dd.clean(name, dd.NAME_MAX)
    if not art or not name:
        raise Invalid("Ohne Art und Name lässt sich nichts freigeben.", field="name" if art else "art")
    if source not in dd.SOURCES:
        raise Invalid(f"Eine Quelle «{source}» gibt es nicht.")
    facts = dd.clean_facts(facts)
    digest = hashlib.sha256(raw or b"").hexdigest()
    same = (db.query(Document).filter(Document.sha256 == digest,
                                      Document.deleted_at.is_(None)).first())
    if same is not None:
        if object_id is not None:
            raise Conflict(f"Diese Datei ist schon das Dokument {objects.obj_nr(same.object_id)}.")
        return same, True
    if object_id is not None:
        db.flush()                                    # die gezogene Nummer steht in der Registry
    if object_id is not None and (objects.resolve_object_type(db, object_id) != "document"
                                  or db.query(Document.id).filter(
                                      Document.object_id == object_id).first() is not None):
        raise Invalid(f"Die Nummer {objects.obj_nr(object_id)} ist keine freie Dokumentnummer.")
    refs = check_refs(db, refs)
    mime = file_text.sniff(raw, mime)
    if blocks := _blocks_on(raw, mime):
        facts = {**(facts or {}), SIGNERS_FACT: blocks}
    by = actor.id if actor is not None else None
    att = attachments.store_raw(db, raw, filename, mime)
    doc = Document(object_id=object_id or objects.next_object_id(db, "document"), art=art, name=name,
                   source=source, file_id=att.id, mime=mime, filename=filename or None,
                   byte_size=len(raw), sha256=digest, created_by=by,
                   text=(text or "").replace("\x00", "")[:20000] or None,
                   keywords=(keywords or "").replace("\x00", "")[:4000] or None,
                   facts=facts or None, language=language or a4.written_in(raw),
                   viewers=viewers_of(db, viewers, actor))
    db.add(doc)
    db.flush()
    for r in refs:
        db.add(DocumentRef(document_id=doc.id, object_id=r.object_id, part=r.part,
                           field=r.field))
    db.flush()
    return doc, False


def viewers_of(db: Session, ids: Optional[list[int]], actor: Optional[UserProfile]
               ) -> Optional[list[int]]:
    from . import viewers
    return viewers.clean(db, ids, actor.object_id if actor is not None else None)


def add_refs(db: Session, doc: Document, refs: list[RefIn]) -> list[DocumentRef]:
    """►►► **Referenzen an ein vorhandenes Dokument – die EINE Schreibstelle.** ◄◄◄ Von Hand
    (``attach``), beim Senden (an die Empfänger), wenn dieselbe Datei ein zweites Mal kommt
    (Regel 1) und doch dorthin gehört, wohin die zweite Freigabe zeigte. Was schon hängt, bleibt
    (eine Zeile je Referenz); nie auf sich selbst, nie an ein gelöschtes. Gibt je Eingang die
    Referenz zurück."""
    if doc.deleted_at is not None:
        raise Conflict("Ein gelöschtes Dokument hängt nirgends mehr an.")
    have = {(r.object_id, r.part, r.field): r for r in refs_of(db, [doc.id])[doc.id]}
    out: list[DocumentRef] = []
    for r in check_refs(db, refs):
        if r.object_id == doc.object_id:
            raise Invalid("Ein Dokument zeigt nicht auf sich selbst.", field="object_id")
        key = (r.object_id, r.part, r.field)
        if key not in have:
            have[key] = DocumentRef(document_id=doc.id, object_id=r.object_id, part=r.part,
                                    field=r.field)
            db.add(have[key])
        out.append(have[key])
    db.flush()
    return out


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


def attach(db: Session, doc: Document, object_id: int) -> DocumentRef:
    """**Eine Referenz von Hand** – auf einen ganzen Datensatz (``add_refs``). Teile setzt nur
    ein Feld."""
    return add_refs(db, doc, [RefIn(object_id=object_id)])[0]


def detach(db: Session, doc: Document, ref_id: int) -> None:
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


def replace(db: Session, new: Document, old_object_id: int, actor: UserProfile) -> Document:
    """►►► **Ein Dokument löst ein anderes ab** – nur Referenzen, in derselben Anfrage wie die
    Freigabe (ganz oder gar nicht). ◄◄◄ Typisch: das Papier kommt von Hand fertig unterschrieben
    zurück, der Scan ist ab jetzt das gültige Dokument. Der Scan übernimmt die Referenzen des
    Originals (ein Pflichtfeld bleibt, wo es ist – Regel 6) und sein Schloss, wenn er selbst offen
    ist; das Original hängt danach am Scan, wie die alte AGB an der neuen (Regel 4). Wer die
    Referenz am Original wieder entfernt, hat es rückgängig gemacht – gemerkt wird nichts."""
    old = readable(db, old_object_id, actor)
    hold(db, [old.object_id, new.object_id])
    frozen = frozen_problem(db, old)
    if frozen:
        raise Conflict(frozen, field="replaces")
    if old.id == new.id:
        raise Invalid("Ein Dokument löst sich nicht selbst ab.", field="replaces")
    if old.deleted_at is not None:
        raise Conflict(f"Das Dokument {objects.obj_nr(old.object_id)} ist gelöscht.", field="replaces")
    at = hanging_at(db, [old.id])[old.id]
    if at is not None:
        raise Conflict(f"Das Dokument {objects.obj_nr(old.object_id)} hängt schon an "
                       f"{objects.obj_nr(at)}.", field="replaces")
    for check in ON_REPLACE:
        check(db, old, new, actor)
    moving = [r for r in refs_of(db, [old.id])[old.id] if not r.field]
    add_refs(db, new, [RefIn(object_id=r.object_id, part=r.part) for r in moving])
    for r in moving:
        r.is_active = False
    if new.viewers is None and old.viewers is not None:
        new.viewers = list(old.viewers)
    if new.valid_until is None:
        new.valid_until = old.valid_until
    if new.lead_days is None:
        new.lead_days = old.lead_days
    add_refs(db, old, [RefIn(object_id=new.object_id)])
    return new


def set_valid_until(db: Session, doc: Document, until: Optional[date]) -> None:
    """►► **«Gültig bis» setzen – die eine Stelle**, beim Ablegen und danach. ◄◄ Leer = ohne Ende."""
    if doc.deleted_at is not None:
        raise Conflict("Das Dokument ist gelöscht.", code="deleted")
    if (why := validity_problem(doc)) is not None:
        raise Conflict(why, field="valid_until")
    doc.valid_until = until
    db.flush()


def set_lead(db: Session, doc: Document, days: Optional[int]) -> None:
    """**So viele Tage vor «gültig bis» erinnert das ERP** – auch an einem Papier, dessen Datum feststeht. Leer = der Vorlauf
    des Artikels, sonst 30 Tage (``domain/deadline.LEAD_DEFAULT``)."""
    if doc.deleted_at is not None:
        raise Conflict("Das Dokument ist gelöscht.", code="deleted")
    doc.lead_days = days
    db.flush()


def _field_refs(db: Session, object_id: int, field: str, part: Optional[str]):
    """Die gültigen Referenzen eines Pflichtfelds an einem Datensatz (ohne Teil: der ganze)."""
    q = db.query(DocumentRef).filter(DocumentRef.object_id == object_id,
                                     DocumentRef.field == field, DocumentRef.is_active.is_(True))
    return q.filter(DocumentRef.part == part) if part else q.filter(DocumentRef.part.is_(None))


def set_field(db: Session, *, document_object_id: int, object_id: int, part: Optional[str],
              field: str) -> Document:
    """►►► **Ein Pflichtfeld setzen oder ändern – nie leeren.** ◄◄◄ Das Feld zeigt danach auf
    dieses Dokument; ein vorheriges verliert die Referenz (und lässt sich dann löschen)."""
    doc = by_object_id(db, document_object_id)
    if doc.deleted_at is not None:
        raise Conflict(f"Dokument {objects.obj_nr(doc.object_id)} ist gelöscht.")
    check_refs(db, [RefIn(object_id=object_id, part=part, field=field)])
    old = _field_refs(db, object_id, field, part).all()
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
    ref = _field_refs(db, object_id, field, part).order_by(DocumentRef.id.desc()).first()
    return db.get(Document, ref.document_id) if ref is not None else None


def validity_problem(doc: Document) -> Optional[str]:
    """Warum sich «gültig bis» nicht von Hand ändern lässt – es steht auf dem Papier (``facts.valid_until``) – oder ``None``."""
    return "Das Datum steht auf dem Papier. Ein neues Protokoll erstellen." if "valid_until" in (doc.facts or {}) else None


def delete_problem(db: Session, doc: Document) -> Optional[str]:
    """Warum sich dieses Dokument (noch) nicht löschen lässt – oder ``None``."""
    if doc.deleted_at is not None:
        return "Es ist schon gelöscht."
    kept = frozen_problem(db, doc) or next((why for fn in KEPT if (why := fn(db, doc))), None)
    if kept:
        return kept
    if refs_of(db, [doc.id])[doc.id]:
        return "Erst die Referenz entfernen – gelöscht wird nur, was nirgends hängt."
    return None


def delete(db: Session, doc: Document, reason: str, actor: UserProfile) -> None:
    """►►► **Löschen – nur, was nirgends hängt (Regel 8).** ◄◄◄ Die Datei und alles Gelesene
    sind danach weg, auch die Unterschriftsbilder; der Datensatz bleibt im Feed mit Art, Name,
    wer, wann und Grund. Offene Links zeigen «nicht mehr verfügbar»."""
    hold(db, [doc.object_id])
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


def label_refs(db: Session, refs: list[DocumentRef]) -> dict[int, record_labels.Record]:
    return record_labels.labels(db, (r.object_id for r in refs))


def one_file(parts: list[tuple[bytes, str, Optional[str]]]) -> tuple[bytes, str, Optional[str]]:
    """►► **Eine Datei – oder mehrere gescannte Seiten, die EIN PDF werden** (je Teil: Bytes,
    Sorte, Dateiname). Die eine Stelle für den Entwurf eines Dokuments und das «+» – darum prüft
    sie auch die Grösse: was nicht freigegeben werden kann, wird gar nicht erst gelesen. ◄◄"""
    if len(parts) > 1:
        if any(not (mime or "").startswith("image/") for _, mime, _ in parts):
            raise Invalid("Mehrere Dateien auf einmal gehen nur mit Bildern, sie werden ein PDF.", field="files")
        out = scan_pdf.build([raw for raw, _, _ in parts]), "application/pdf", "scan.pdf"
    else:
        out = parts[0]
    attachments.assert_size(out[0])
    return out
