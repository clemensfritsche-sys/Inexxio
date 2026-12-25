"""►►► **Fristen – EINE Stelle** (Neubau E14; R54–R56, Zielbild 6.7). ◄◄◄

Eine Frist ist ein Dokument mit «gültig bis» an einem Stück, einer Person oder einer Firma – nichts Eigenes wird
gespeichert. Am Stück zählt je Dokumentart das Dokument, das am längsten gilt: das neue Zeugnis löst das alte ab. An
Person und Firma zählt jedes, bis ein Mensch «Abgelöst durch …» sagt (``domain/deadline.current``). Ab «gültig bis» minus Vorlauf (am Artikel einstellbar, sonst 30 Tage) ist sie eine Aufgabe
des Büros ``deadline:<Dokument>:<Ding>``.

* **«Starten»** öffnet den Entwurf eines Auftrags (Vorlage am Artikel); der Auftrag merkt sich das Dokument
  (``orders.deadline_document_id``) und die Aufgabe ruht, solange er läuft. Ist er zu Ende und kein neues Dokument da,
  steht sie wieder da – nichts geht still verloren.
* **«Abgelöst durch …»** und **«Nicht mehr erinnern»** (mit Grund) sind dasselbe Ereignis ``deadline.dropped`` und gelten
  genau für dieses «gültig bis». Mit ``by`` (dem neuen Papier) verschwindet die Frist – solange das neue Papier noch an
  diesem Ding hängt (``_replaced``); sonst steht die alte wieder da.
* **Der Vorschlag** für das nächste «gültig bis» (``proposal``, R55) kommt aus dem Prüfintervall des Artikels und den
  Zählerständen des Stücks (Prüfpunkte mit ``meter``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import checks as dc
from ..domain import competences
from ..domain import deadline as dd
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import Article, Document, DocumentRef, Log, Order, Piece, StepFact, UserProfile
from ..schemas.common import NamedRef
from . import documents, log, objects, record_labels, tasks, viewers

EVENT, PART = "deadline.dropped", "fristen"
KEY = "deadline:{document}:{thing}"
#: An welchen Dingen eine Frist hängen kann.
THINGS = ("piece", "user", "organization")
#: So weit schaut die Aufgabenliste voraus – der längste Vorlauf, den ein Artikel haben kann.
AHEAD = 365


@dataclass(frozen=True)
class Held:
    """Was an den Dingen hängt: die Papiere mit «gültig bis», davon die, die zählen, und die Dokumente (nach Nummer)."""

    counting: list[dd.Paper]
    docs: dict[int, Document]


def _held(db: Session, *, thing: Optional[int] = None) -> Held:
    """►► **Welche Fristen zählen** ◄◄ – alle Dokumente mit «gültig bis» an Dingen, ohne die abgelösten."""
    q = _refs(db).filter(Document.valid_until.isnot(None))
    if thing is not None:
        q = q.filter(DocumentRef.object_id == thing)
    rows = q.all()
    kinds = objects.types_of(db, {t for _, t in rows}) if rows else {}
    found = [(d, t) for d, t in rows if kinds.get(t) in THINGS]
    papers = [dd.Paper(d.object_id, t, d.art, d.valid_until) for d, t in found]
    own = {t for t, kind in kinds.items() if kind == "piece"}
    return Held(dd.current(papers, own, _replaced(db, papers)), {d.object_id: d for d, _ in found})


def _refs(db: Session) -> Any:
    """Dokument und Ding, an dem es hängt."""
    return (db.query(Document, DocumentRef.object_id).join(DocumentRef, DocumentRef.document_id == Document.id)
            .filter(Document.deleted_at.is_(None), DocumentRef.is_active.is_(True)))


def _replaced(db: Session, papers: list[dd.Paper]) -> set[tuple[int, int]]:
    """►► **Was abgelöst ist** ◄◄ – (Dokument, Ding) mit «Abgelöst durch …» für genau dieses «gültig bis», solange das
    neue Papier noch an diesem Ding hängt. Ersetzt ein Scan das neue Papier, gilt der Scan (``documents.hanging_at``)."""
    if not papers:
        return set()
    until = {(p.document, p.thing): p.until.isoformat() for p in papers}
    said = {(int(e.payload["document"]), e.object_id, int(e.payload["by"])) for e in db.query(Log).filter(
        Log.event == EVENT, Log.payload["by"].astext.isnot(None))
        if until.get((int(e.payload["document"]), e.object_id)) == e.payload["until"]}
    here: dict[int, set[int]] = {}
    after: dict[int, Optional[int]] = {}
    todo = {by for _, _, by in said}
    while todo:
        ids = {d.id: d.object_id for d in db.query(Document).filter(Document.object_id.in_(todo), Document.deleted_at.is_(None))}
        here |= {ids[i]: {r.object_id for r in refs} for i, refs in documents.refs_of(db, ids).items()}
        after |= {ids[i]: at for i, at in documents.hanging_at(db, ids).items()}
        todo = {at for at in after.values() if at is not None and at not in here}

    def hangs(by: Optional[int], thing: int) -> bool:
        seen: set[int] = set()
        while by in here and by not in seen:
            if thing in here[by]:
                return True
            seen.add(by)
            by = after[by]
        return False

    return {(document, thing) for document, thing, by in said if hangs(by, thing)}


def _articles(db: Session, things: Iterable[int]) -> dict[int, tuple[Piece, Optional[Article]]]:
    """Je Stück (Nummer) das Stück und sein Artikel – für Vorlauf und Vorlage."""
    held = db.query(Piece).filter(Piece.object_id.in_(set(things))).all()
    arts = {a.object_id: a for a in db.query(Article).filter(
        Article.object_id.in_({p.article_object_id for p in held}))} if held else {}
    return {p.object_id: (p, arts.get(p.article_object_id)) for p in held}


def _dropped(db: Session, documents: Iterable[int]) -> set[tuple[int, int, str]]:
    """Woran mit Grund nicht mehr erinnert wird – (Dokument, Ding, gültig bis); «Abgelöst durch» liest ``_replaced``."""
    ids = [str(i) for i in set(documents)]
    if not ids:
        return set()
    return {(int(e.payload["document"]), e.object_id, e.payload["until"]) for e in db.query(Log).filter(
        Log.event == EVENT, Log.payload["document"].astext.in_(ids), Log.payload["by"].astext.is_(None))}


def _running(db: Session, docs: Iterable[Document]) -> dict[int, Order]:
    """Je Dokument (``documents.id``) der laufende Auftrag, der seine Frist erledigt – der jüngste."""
    from . import planning
    ids = [d.id for d in docs]
    out: dict[int, Order] = {}
    for o in db.query(Order).filter(Order.deadline_document_id.in_(ids)).order_by(Order.id) if ids else []:
        if not planning.closed(db, o):
            out[o.deadline_document_id] = o
    return out


def _gone(db: Session, held: Iterable[Piece]) -> set[int]:
    """Stücke ohne Frist: verschrottet oder aufgebraucht (Objektnummern)."""
    from . import pieces
    return {s.piece.object_id for s in pieces.facts_of(db, list(held)).values() if s.state in ("scrapped", "used")}


def _tasks(db: Session) -> list[tasks.Task]:
    """►► **Die Aufgaben** – je Dokument und Ding eine, ab Vorlauf; ruht, solange ein Auftrag dafür läuft. ◄◄"""
    today = clock.today()
    held_now = _held(db)
    docs = held_now.docs
    near = [p for p in held_now.counting if p.until <= today + timedelta(days=AHEAD)]
    if not near:
        return []
    held = _articles(db, {p.thing for p in near})
    due: list[tuple[dd.Paper, date]] = []
    for p in near:
        article = held[p.thing][1] if p.thing in held else None
        since = dd.due_from(p.until, article.deadline_lead_days if article else None)
        if since <= today:
            due.append((p, since))
    gone = _gone(db, [held[p.thing][0] for p, _ in due if p.thing in held])
    off = _dropped(db, {p.document for p, _ in due})
    busy = _running(db, [docs[p.document] for p, _ in due])
    return [tasks.Task(key=KEY.format(document=p.document, thing=p.thing), object_id=p.thing, part=PART,
                       competence=competences.BUERO, since=tasks.start_of(since),
                       viewers=tuple(docs[p.document].viewers) if docs[p.document].viewers is not None else None)
            for p, since in due if p.thing not in gone and (p.document, p.thing, p.until.isoformat()) not in off
            and docs[p.document].id not in busy]


tasks.source(lambda db, staff, now: _tasks(db))


def view(db: Session, viewer: UserProfile, thing: int) -> list[dict[str, Any]]:
    """►► **Die Fristen eines Dings** – was zählt, bis wann, ab wann es sich meldet, wer es erledigt, was es ablösen
    kann. Ein abgeschlossenes Dokument sieht nur, wer im Schloss steht. ◄◄"""
    from . import versions
    found = _held(db, thing=thing)
    docs = found.docs
    now = [p for p in found.counting if viewers.sees(viewer, docs[p.document].viewers)]
    if not now:
        return []
    held = _articles(db, [thing]).get(thing)
    article = held[1] if held else None
    gone = bool(_gone(db, [held[0]])) if held else False
    off, busy = _dropped(db, {p.document for p in now}), _running(db, [docs[p.document] for p in now])
    template = article.deadline_template_id if article else None
    last = versions.latest(db, template) if template else None
    today = clock.today()
    endless = _endless(db, viewer, thing, {p.art for p in now})
    out = []
    for p in now:
        order = busy.get(docs[p.document].id)
        since = dd.due_from(p.until, article.deadline_lead_days if article else None)
        silent = (p.document, p.thing, p.until.isoformat()) in off
        state = ("dropped" if silent else "ended" if gone else "running" if order is not None
                 else "over" if p.until < today else "due" if since <= today else "later")
        new = dd.replacements(p, now, [dd.Paper(d.object_id, thing, d.art, date.max) for d in endless.values()])
        out.append({"document": p.document, "name": docs[p.document].name, "art": p.art, "until": p.until,
                    "since": since, "state": state, "order": order.object_id if order else None,
                    "template": template, "template_name": last.name if last else None,
                    "replacements": [NamedRef(object_id=r.document, name=record_labels.document_name(
                        docs.get(r.document) or endless[r.document])) for r in new]})
    return out


def _endless(db: Session, viewer: UserProfile, thing: int, arts: set[str]) -> dict[int, Document]:
    """Die Dokumente dieser Arten an ``thing``, die ohne Ende gelten (kein «gültig bis») – nur, was die Person sieht."""
    return {d.object_id: d for d, _ in _refs(db).filter(DocumentRef.object_id == thing, Document.valid_until.is_(None),
                                                        Document.art.in_(arts)) if viewers.sees(viewer, d.viewers)}


def drop(db: Session, actor: UserProfile, thing: int, document: int, reason: Any = None, by: Optional[int] = None) -> None:
    """►► **«Abgelöst durch …»** (``by``, eines aus ``replacements``) **oder «Nicht mehr erinnern»** (mit Grund) ◄◄ – mit
    Namen im Verlauf, nur für dieses «gültig bis»: wird das Datum geändert, erinnert es wieder."""
    why = str(reason or "").strip()
    if by is None and not why or len(why) > 500:
        raise Invalid("Mit Grund – höchstens 500 Zeichen.", field="reason")
    found = next((d for d in view(db, actor, thing) if d["document"] == document), None)
    if found is None:
        raise NotFound(f"Eine Frist aus dem Dokument {objects.obj_nr(document)} gibt es hier nicht.", field="document")
    if by is not None and by not in {r.object_id for r in found["replacements"]}:
        raise Invalid("Dieses Papier löst die Frist nicht ab: es hängt am selben Datensatz, zählt selbst noch und gilt "
                      "länger.", field="by")
    if found["state"] == "dropped" and by is None:
        raise Conflict("Daran wird schon nicht mehr erinnert.", code="dropped")
    log.event(db, EVENT, thing, {"document": document, "until": found["until"].isoformat(),
                                 **({"by": by} if by is not None else {}), **({"reason": why} if why else {})})


# ─── Der Vorschlag (R55) ────────────────────────────────────────────────────────────────────────────

def readings(db: Session, found: Piece) -> list[dd.Reading]:
    """►► **Die Zählerstände eines Stücks** – die gültigen Antworten auf Prüfpunkte mit ``meter``, der früheste
    zuerst. ◄◄"""
    from . import steps
    ids = {i for (i,) in db.query(StepFact.order_id).filter(StepFact.piece_id == found.id).distinct()}
    out: list[tuple[Any, dd.Reading]] = []
    for order in db.query(Order).filter(Order.id.in_(ids)) if ids else []:
        got = steps.load(db, order)
        live = {a.id for a in got.prog.answers.values()}
        facts = {f.id: f for f in got.facts if f.piece_id == found.id}
        for a in got.answers:
            fact = facts.get(a.fact_id)
            if fact is None or a.id not in live or not a.values:
                continue
            points = dc.of_step(got.steps[fact.step - 1]) if fact.step <= len(got.steps) else []
            if a.point < len(points) and points[a.point].get("meter"):
                out.append((a.created_at, dd.Reading(clock.local_day(fact.created_at), Decimal(a.values[-1]))))
    return [r for _, r in sorted(out, key=lambda x: x[0])]


def proposal(db: Session, found: Piece, base: Optional[date] = None) -> dict[str, Any]:
    """Was das Prüfintervall ab ``base`` (sonst heute) als «gültig bis» vorschlägt – und der letzte Zählerstand."""
    article = db.query(Article).filter(Article.object_id == found.article_object_id).one_or_none()
    rows = readings(db, found)
    got = dd.propose(base or clock.today(), article.check_months if article else None,
                     article.check_meter if article else None, rows)
    last = rows[-1] if rows else None
    return {"until": got.until if got else None, "by": got.by if got else None,
            "at_meter": got.at_meter if got else None, "meter": last.value if last else None,
            "meter_day": last.day if last else None}
