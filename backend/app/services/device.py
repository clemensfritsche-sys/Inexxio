"""►►► **Die Geräteseite – was der QR am Schild öffnet** (Produkte, Stufe 3 und 4). ◄◄◄

Wer am Gerät steht, liest Nummer und sechs Zeichen (``domain/tag``) und braucht weder Konto noch App.

- **Offen ist nur, was am Gerät ohnehin gilt** (``view``): Typ, Baujahr, Tragfähigkeit, Anleitung, Konformitätserklärung und
  die Teile. **Nie** Kunde, Standort, Bezeichnung, Preise von früher, Verlauf oder Prüfstand.
- **Nichts wird behauptet**: Baujahr und Tragfähigkeit stehen nur da, wenn sie in der Mappe stehen (``conformity``).
- **Die Teile kommen aus dem, was verbaut ist** (``_articles``; H12), nie aus Onshape: aus dem Gerät, sonst aus dem jüngsten
  gleichen, dazu, was für dieses Gerät schon bestellt wurde. Gezeigt wird nur, was die Website verkauft.
- **Raten lohnt sich nicht** (``find``): nach 30 falschen Versuchen je Absender und 1000 je Nummer ist für eine Stunde Schluss.
  Die Antwort ist immer dieselbe, ob es die Nummer gibt oder nicht.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from decimal import Decimal
from typing import Any, NamedTuple, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session
from starlette.requests import Request

from ..domain import conformity as dk
from ..domain import piece as dp
from ..domain import tag
from ..domain.errors import Invalid, NotFound, TooMany
from ..models import Attachment, Document, Piece, StepUse, UserProfile, WebOrder
from . import (access, articles, attachments, conformity, documents, fields, finish_papers, objects, paper_pdf, pieces, removals, sales,
               visitor)

#: «Anleitung für die Geräteseite» – am Stück, sonst am Artikel; ohne beide die Anleitung aus der Mappe.
MANUAL_FIELD = "device.manual"
#: Falsche Versuche je Stunde: je Absender, und je Nummer über alle Absender.
WRONG, WRONG_NUMBER = 30, 1000
#: So tief stecken Teile in Teilen, und so viele Stücke sieht die Liste an.
DEPTH, MOST = 6, 500
_UNKNOWN = "Diese Nummer und diese Zeichen passen nicht zusammen. Bitte lesen Sie beides noch einmal vom Schild ab."


class Paper(NamedTuple):
    """Ein Papier zum Gerät: ``manual`` (Anleitung) oder ``conformity`` (Konformitätserklärung)."""
    key: str
    doc: Document


# ─── Finden ─────────────────────────────────────────────────────────────────────────────────────────

def match(db: Session, number: Any, code: Any) -> Optional[Piece]:
    """Das Stück zu Nummer und Code – ``None``: sie passen nicht zusammen."""
    digits = re.sub(r"\D", "", str(number or ""))
    nr, said = int(digits) if re.fullmatch(r"[1-9][0-9]{8}", digits) else None, tag.clean(code)
    found = db.query(Piece).filter(Piece.object_id == nr).first() if nr and said else None
    return found if found is not None and tag.same(found.tag_code, said or "") else None


def match_ref(db: Session, ref: Any) -> Optional[Piece]:
    """Dasselbe aus einer Angabe, «100000825-K7M2Q9» – so reist das Gerät mit einer Anfrage oder Bestellung mit."""
    number, _, code = str(ref or "").partition("-")
    return match(db, number, code)


def find(db: Session, request: Request, number: Any, code: Any) -> Piece:
    """►► **Die Tür**: das Stück, oder immer derselbe Satz. ◄◄ Gezählt werden nur falsche Versuche."""
    keys = ((f"device:{visitor.sender_key(request)}", WRONG), (f"device-number:{str(number)[:20]}", WRONG_NUMBER))
    if any(visitor.tried(key) >= most for key, most in keys):
        raise TooMany("Zu viele Versuche. Bitte warten Sie eine Stunde oder rufen Sie uns an.")
    found = match(db, number, code)
    if found is None:
        for key, most in keys:
            visitor.count(key, most)
        raise NotFound(_UNKNOWN)
    return found


# ─── Was darauf steht ───────────────────────────────────────────────────────────────────────────────

def _open(db: Session, doc: Optional[Document]) -> Optional[Document]:
    """Nur, was jeder sehen darf und noch da ist."""
    return doc if doc is not None and doc.deleted_at is None and doc.file_id is not None and not access.closed(db, [doc]) else None


def manual_of(db: Session, found: Piece) -> Optional[Document]:
    """Die Anleitung: am Stück, aus seiner Mappe, sonst am Artikel – das Genaueste zuerst."""
    own = _open(db, documents.field_document(db, found.object_id, MANUAL_FIELD))
    if own is not None:
        return own
    entry = conformity.entries_of(db, found).get("manual")
    nrs = (entry.value.get("documents") or []) if entry is not None and entry.confirmed else []
    filed = db.query(Document).filter(Document.object_id == nrs[-1]).first() if nrs else None
    return _open(db, filed) or _open(db, documents.field_document(db, found.article_object_id, MANUAL_FIELD))


def papers_of(db: Session, found: Piece) -> list[Paper]:
    """Anleitung und unterschriebene Konformitätserklärung – unsere oder die des Herstellers."""
    out = [Paper("manual", doc)] if (doc := manual_of(db, found)) is not None else []
    state = finish_papers.conformity_of(db, found)
    nr = state.number if state.state == "signed" else None
    if nr is None:
        entries = conformity.entries_of(db, found)
        given = next((e for k in ("maker", "outside") if (e := entries.get(k)) is not None and e.confirmed), None)
        nr = next(iter((given.value.get("documents") or []) if given is not None else []), None)
    doc = _open(db, db.query(Document).filter(Document.object_id == nr).first()) if nr else None
    return [*out, *([Paper("conformity", doc)] if doc is not None else [])]


def facts_of(db: Session, found: Piece) -> tuple[Optional[int], Optional[str]]:
    """Baujahr und Tragfähigkeit in kg – nur aus der bestätigten Mappe."""
    data = conformity.entries_of(db, found).get("data")
    if data is None or not data.confirmed:
        return None, None
    cap = data.value.get("capacity_kg")
    return data.value.get("year"), dk.plain(Decimal(cap)) if cap else None


def name_of(db: Session, found: Piece, lang: str) -> str:
    """Der Typ in der Sprache der Seite – nie die Bezeichnung des Stücks, darin steht oft der Kunde."""
    article = articles.get(db, found.article_object_id)
    row, name = sales.of(db, article), articles.name_of(db, article)
    said = sales.translation(name, row, lang) if row is not None else None
    return said["name"] if said else name


# ─── Die Teile ──────────────────────────────────────────────────────────────────────────────────────

def _built_in(db: Session, found: Piece) -> set[int]:
    """Die Artikel, die in diesem Gerät stecken – auch, was in einer verbauten Baugruppe steckt."""
    out: set[int] = set()
    seen, level = {found.id}, [found]
    for _ in range(DEPTH):
        below = {x.source.id: x.source for p in level for x in removals.inside(db, p)}
        level = [p for i, p in below.items() if i not in seen]
        seen |= set(below)
        out |= {p.article_object_id for p in below.values()}
        if not level or len(seen) > MOST:
            break
    return out


def _articles(db: Session, found: Piece) -> set[int]:
    """►► **Welche Teile zu diesem Gerät gehören** (H12). ◄◄"""
    ordered = {a for (a,) in db.query(WebOrder.article_object_id).filter(
        WebOrder.device_object_id == found.object_id, WebOrder.order_id.isnot(None)).distinct()}
    built = _built_in(db, found)
    if not built:
        twins = (db.query(Piece).filter(Piece.article_object_id == found.article_object_id, Piece.id != found.id)
                 .order_by(Piece.version_n != found.version_n, Piece.id.desc()).limit(5))
        built = next((got for p in twins if (got := _built_in(db, p))), set())
    return built | ordered


def _often(db: Session, numbers: set[int]) -> Counter[int]:
    """Wie oft ein Artikel verbaut oder auf der Website bestellt wurde – danach stehen die Teile."""
    out: Counter[int] = Counter()
    if numbers:
        out.update(dict(db.query(Piece.article_object_id, func.count(StepUse.id)).join(StepUse, StepUse.piece_id == Piece.id)
                        .filter(Piece.article_object_id.in_(numbers), StepUse.quantity.isnot(None))
                        .group_by(Piece.article_object_id).tuples()))
        out.update(dict(db.query(WebOrder.article_object_id, func.count(WebOrder.id)).filter(
            WebOrder.article_object_id.in_(numbers), WebOrder.order_id.isnot(None)).group_by(WebOrder.article_object_id).tuples()))
    return out


def parts_of(db: Session, found: Piece, lang: str) -> list[sales.Part]:
    """►► **Die Teile zu diesem Gerät**, die häufigsten zuerst – nur, was auf der Website steht. ◄◄"""
    numbers = _articles(db, found) - {found.article_object_id}
    shown = [p for p in sales.parts(db, lang) if p.number in numbers] if numbers else []
    often = _often(db, {p.number for p in shown})
    return sorted(shown, key=lambda p: (-often[p.number], p.name.lower(), p.number))


# ─── Die Dateien ────────────────────────────────────────────────────────────────────────────────────

def file_mark(file_id: Optional[int]) -> str:
    """Wechselt mit der Datei: eine neue Datei hat eine neue Adresse."""
    return hashlib.sha256(f"device-file:{file_id}".encode()).hexdigest()[:8]


def _headers(found: Piece, key: str) -> dict[str, str]:
    """Der Name der Datei nennt nur das Gerät: im Namen eines Dokuments steht oft der Kunde."""
    return {"Content-Disposition": f'inline; filename="{key}-{objects.obj_nr(found.object_id)}.pdf"',
            "Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"}


def paper(db: Session, found: Piece, key: str) -> tuple[bytes, str, dict[str, str]]:
    """Ein Papier zum Gerät – ein Papier aus unserer Vorlage als PDF."""
    doc = next((p.doc for p in papers_of(db, found) if p.key == key), None)
    if doc is None:
        raise NotFound("Dieses Papier gibt es zu diesem Gerät nicht.")
    att = db.get(Attachment, doc.file_id)
    if att.mime == attachments.PAPER:
        html = paper_pdf.html_of(db, doc)
        db.rollback()
        return paper_pdf.render(html), "application/pdf", _headers(found, key)
    return attachments.bytes_of(att), att.mime, {**attachments.serve_headers(att), **_headers(found, key)}


def picture(db: Session, found: Piece, width: int) -> bytes:
    """Das Bild des Artikels, zu dem das Gerät gehört."""
    doc = sales.picture_of(db, articles.get(db, found.article_object_id), "frei")
    if doc is None or width not in sales.WIDTHS:
        raise NotFound("Dieses Bild gibt es nicht.")
    return attachments.as_jpeg(attachments.bytes_of(db.get(Attachment, doc.file_id)), width)


def _manual_field(db: Session, actor: UserProfile, doc: Document, object_id: int, part: Optional[str], extra: dict[str, Any]) -> None:
    """Die Anleitung am Artikel oder am Stück: ein PDF oder Papier, das jeder lesen darf – der QR am Schild zeigt es offen."""
    if objects.resolve_object_type(db, object_id) not in ("article", "piece"):
        raise Invalid("Die Anleitung gehört an einen Artikel oder an ein Stück.", field="object")
    if doc.mime not in ("application/pdf", attachments.PAPER):
        raise Invalid("Die Anleitung ist ein PDF.", field="document")
    if access.closed(db, [doc]):
        raise Invalid("Das Dokument ist vertraulich, die Anleitung stünde aber für jeden offen, der den Code am Gerät liest.", field="document")


fields.handler(MANUAL_FIELD, _manual_field)


def view(db: Session, found: Piece, lang: str) -> dict[str, Any]:
    """►►► **Die Geräteseite** – alles, was jemand mit Nummer und Code sehen darf. ◄◄◄"""
    base = f"/api/v1/public/device/{objects.obj_nr(found.object_id)}/{found.tag_code}"
    article = articles.get(db, found.article_object_id)
    row, picture_doc = sales.of(db, article), sales.picture_of(db, article, "frei")
    year, capacity = facts_of(db, found)
    return {
        "number": found.object_id, "code": found.tag_code, "name": name_of(db, found, lang), "year": year, "capacity_kg": capacity,
        "scrapped": pieces.seen(db, found).state in dp.GONE,
        "picture": f"{base}/picture-{{w}}-{file_mark(picture_doc.file_id)}.jpg" if picture_doc is not None else None,
        "model": f"{base}/model-{file_mark(row.model_file_id)}.glb" if row is not None and row.model_file_id else None,
        "papers": [{"key": p.key, "url": f"{base}/{p.key}-{file_mark(p.doc.file_id)}.pdf"} for p in papers_of(db, found)],
        "parts": parts_of(db, found, lang),
    }
