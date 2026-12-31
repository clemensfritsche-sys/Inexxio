"""►►► **Fristen – EINE Stelle** (Neubau E14; R54–R56, Zielbild 6.7). ◄◄◄

Eine Frist ist ein Dokument mit «gültig bis» an einem Stück, einer Person oder einer Firma – nichts Eigenes wird
gespeichert. Am Stück zählt je Dokumentart das Dokument, das am längsten gilt: das neue Zeugnis löst das alte ab. An
Person und Firma zählt jedes, bis ein Mensch «Abgelöst durch …» sagt (``domain/deadline.current``). Ein Prüfprotokoll des
ERP zählt am Stück nur, wenn es gilt (``finish_papers.standing``). Ab «gültig bis» minus Vorlauf (am Papier einstellbar,
sonst am Artikel, sonst 30 Tage) ist sie eine Aufgabe des Büros ``deadline:<Dokument>:<Ding>``.

* **«Starten»** öffnet den Entwurf eines Auftrags (Vorlage am Artikel); der Auftrag merkt sich das Dokument
  (``orders.deadline_document_id``) und die Aufgabe ruht, solange er läuft. Ist er zu Ende und kein neues Dokument da,
  steht sie wieder da – nichts geht still verloren.
* **«Dieser Auftrag ist die Prüfung dieses Stücks»** (``exam_arts``): aus einer Frist gestartet, oder nach der Prüfvorlage
  des Artikels. Solange das Stück darin steckt, ruhen seine Fristen dieser Arten (``_resting``); das Prüfprotokoll mit
  «gültig bis» löst sie ab (``supersede``) und schlägt das Datum gleich vor.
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
from ..domain import piece as dp
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import Article, Document, DocumentRef, Log, Order, OrderPiece, Piece, StepFact, UserProfile, Version
from ..schemas.common import NamedRef
from . import access, documents, log, objects, record_labels, tasks

EVENT, PART = "deadline.dropped", "fristen"
KEY = "deadline:{document}:{thing}"
PROTOCOL_ART = "Prüfprotokoll"
#: An welchen Dingen eine Frist hängen kann.
THINGS = ("piece", "user", "organization")
#: So weit schaut die Aufgabenliste voraus – der längste Vorlauf, den ein Papier oder Artikel haben kann.
AHEAD = 365


@dataclass(frozen=True)
class Held:
    """Was an den Dingen hängt: die Papiere mit «gültig bis», davon die, die zählen, und die Dokumente (nach Nummer)."""

    counting: list[dd.Paper]
    docs: dict[int, Document]
    #: Dazu die nicht abgelösten, die eines mit längerem Datum verdeckt.
    open: list[dd.Paper]


def _held(db: Session, *, things: Optional[Iterable[int]] = None) -> Held:
    """►► **Welche Fristen zählen** ◄◄ – alle Dokumente mit «gültig bis» an Dingen, ohne die abgelösten; am Stück ein
    Prüfprotokoll nur, wenn es gilt."""
    from . import finish_papers
    q = _refs(db).filter(Document.valid_until.isnot(None))
    if things is not None:
        q = q.filter(DocumentRef.object_id.in_(set(things)))
    rows = q.all()
    kinds = objects.types_of(db, {t for _, t in rows}) if rows else {}
    found = [(d, t) for d, t in rows if kinds.get(t) in THINGS]
    own = {t for t, kind in kinds.items() if kind == "piece"}
    good = finish_papers.standing(db, {d.object_id for d, t in found if t in own})
    papers = [dd.Paper(d.object_id, t, d.art, d.valid_until) for d, t in found
              if t not in own or t in good.get(d.object_id, {t})]
    gone = _replaced(db, papers, own)
    return Held(dd.current(papers, own, gone), {d.object_id: d for d, _ in found},
                [p for p in papers if (p.document, p.thing) not in gone])


def _refs(db: Session) -> Any:
    """Dokument und Ding, an dem es hängt."""
    return (db.query(Document, DocumentRef.object_id).join(DocumentRef, DocumentRef.document_id == Document.id)
            .filter(Document.deleted_at.is_(None), DocumentRef.is_active.is_(True)))


def _replaced(db: Session, papers: list[dd.Paper], own: set[int]) -> set[tuple[int, int]]:
    """►► **Was abgelöst ist** ◄◄ – (Dokument, Ding) mit «Abgelöst durch …» für genau dieses «gültig bis», solange das
    neue Papier noch an diesem Ding hängt und, ein Prüfprotokoll am Stück (``own``), dort gilt. Ersetzt ein Scan das neue
    Papier, gilt der Scan (``documents.hanging_at``)."""
    from . import finish_papers
    if not papers:
        return set()
    until = {(p.document, p.thing): p.until.isoformat() for p in papers}
    said = {(int(e.payload["document"]), e.object_id, int(e.payload["by"])) for e in db.query(Log).filter(
        Log.event == EVENT, Log.payload["by"].astext.isnot(None))
        if until.get((int(e.payload["document"]), e.object_id)) == e.payload["until"]}
    good = finish_papers.standing(db, {by for _, thing, by in said if thing in own}) if said else {}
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

    return {(document, thing) for document, thing, by in said
            if hangs(by, thing) and (thing not in own or thing in good.get(by, {thing}))}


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


def _running(db: Session, held: Held, papers: Iterable[dd.Paper],
             own: dict[int, tuple[Piece, Optional[Article]]]) -> dict[tuple[int, int], Order]:
    """Je Frist (Dokument, Ding) der laufende Auftrag, der sie erledigt – der jüngste. An Person und Firma der aus ihr
    gestartete; am Stück nach ``_resting``."""
    from . import planning
    papers = list(papers)
    loose = {held.docs[p.document].id for p in papers if p.thing not in own}
    by_doc = {o.deadline_document_id: o for o in db.query(Order).filter(Order.deadline_document_id.in_(loose)).order_by(Order.id)
              if not planning.closed(db, o)} if loose else {}
    rest = _resting(db, {p.thing: own[p.thing] for p in papers if p.thing in own})
    found = {(p.document, p.thing): rest.get((p.thing, p.art)) if p.thing in own
             else by_doc.get(held.docs[p.document].id) for p in papers}
    return {k: o for k, o in found.items() if o is not None}


def _arts(order: Order, start: Optional[str], template: int, article: Optional[Article]) -> set[str]:
    """►►► **Ist dieser Auftrag die Prüfung dieses Stücks?** ◄◄◄ – aus einer Frist gestartet, oder nach der Prüfvorlage des
    Artikels. Dann die Arten, die er erledigt: das Prüfprotokoll und die Art des Startdokuments (``start``); sonst keine."""
    if order.deadline_document_id is None and (article is None or article.deadline_template_id != template):
        return set()
    return {PROTOCOL_ART} | ({start} if start else set())


def exam_arts(db: Session, order: Order, found: Piece) -> set[str]:
    """``_arts`` für einen Auftrag und ein Stück darin – leer: er ist nicht seine Prüfung."""
    doc = db.get(Document, order.deadline_document_id) if order.deadline_document_id else None
    article = db.query(Article).filter(Article.object_id == found.article_object_id).one_or_none()
    return _arts(order, doc.art if doc else None, db.get(Version, order.version_id).thing_object_id, article)


def _resting(db: Session, own: dict[int, tuple[Piece, Optional[Article]]]) -> dict[tuple[int, str], Order]:
    """►► **Welche Arten am Stück ruhen** ◄◄ – (Stück, Art) → der Auftrag: solange es in seiner Prüfung steckt, oder die aus
    seiner Frist gestartete es noch nicht gegriffen hat. Losgelassen oder abgeschlossen: es ruht nichts mehr."""
    from . import planning
    if not own:
        return {}
    nr = {p.id: t for t, (p, _) in own.items()}
    held = {(op.order_id, op.piece_id): op.released_at is None for op in db.query(OrderPiece).filter(
        OrderPiece.piece_id.in_(nr)).order_by(OrderPiece.id)}
    started = db.query(Order.id, DocumentRef.object_id).join(DocumentRef, DocumentRef.document_id == Order.deadline_document_id).filter(
        DocumentRef.is_active.is_(True), DocumentRef.object_id.in_(own)).all()
    pairs = {(o, nr[p]) for (o, p), here in held.items() if here}
    pairs |= {(o, t) for o, t in started if (o, own[t][0].id) not in held}
    out: dict[tuple[int, str], Order] = {}
    for o, art, template in (db.query(Order, Document.art, Version.thing_object_id)
                             .join(Version, Version.id == Order.version_id)
                             .outerjoin(Document, Document.id == Order.deadline_document_id)
                             .filter(Order.id.in_({o for o, _ in pairs})).order_by(Order.id)) if pairs else []:
        mine = [(t, arts) for i, t in pairs if i == o.id and (arts := _arts(o, art, template, own[t][1]))]
        if mine and not planning.closed(db, o):
            out |= {(t, a): o for t, arts in mine for a in arts}
    return out


def supersede(db: Session, order: Order, found: Piece, new: Document) -> None:
    """►► **Ein Prüfprotokoll mit Datum löst ab, was es erledigt** ◄◄ – am Stück jede offene Frist der Arten dieser Prüfung,
    auch eine mit längerem Datum; war der Auftrag nicht seine Prüfung, nur ein früheres «Prüfprotokoll»."""
    db.flush()
    for p in replaced_by(db, order, found):
        if p.document != new.object_id:
            _say(db, p, by=new.object_id)


def replaced_by(db: Session, order: Order, found: Piece, viewer: Optional[UserProfile] = None) -> list[dd.Paper]:
    """Die offenen Fristen am Stück, die ein Prüfprotokoll dieses Auftrags mit Datum ablöst – mit ``viewer`` nur die aus
    Dokumenten, die er sehen darf."""
    arts = exam_arts(db, order, found) or {PROTOCOL_ART}
    out = [p for p in _held(db, things=[found.object_id]).open if p.art in arts]
    if viewer is None or not out:
        return out
    seen = _visible(db, viewer, {p.document for p in out})
    return [p for p in out if p.document in seen]


def _gone(db: Session, held: Iterable[Piece]) -> set[int]:
    """Stücke ohne Frist: verschrottet oder aufgebraucht (Objektnummern)."""
    from . import pieces
    return {s.piece.object_id for s in pieces.facts_of(db, list(held)).values() if s.state in (*dp.GONE, "used")}


def expired(db: Session, things: Iterable[int]) -> dict[int, dd.Paper]:
    """►► **Welche dieser Stücke abgelaufen sind** ◄◄ – Stück (Nummer) → die Frist, die am längsten vorbei ist: das Papier, das
    zählt, gilt nicht mehr. Ohne «gültig bis» ist nichts abgelaufen; woran mit Grund nicht mehr erinnert wird, zählt nicht."""
    past = [p for p in _held(db, things=things).counting if p.until < clock.today()]
    off = _dropped(db, {p.document for p in past})
    return {p.thing: p for p in reversed(past) if (p.document, p.thing, p.until.isoformat()) not in off}


def expired_problem(db: Session, piece: int) -> Optional[str]:
    """►► **Warum mit diesem Stück nicht gearbeitet und nicht gemessen wird** ◄◄ – der Satz, oder ``None``: nichts ist abgelaufen."""
    over = expired(db, [piece]).get(piece)
    return None if over is None else (f"das Stück {objects.obj_nr(over.thing)} ist seit dem {clock.day(over.until)} abgelaufen "
                                      f"({over.art}). Zuerst prüfen und das neue Papier am Stück ablegen.")


def _lead(doc: Document, article: Optional[Article]) -> Optional[int]:
    """Der Vorlauf in Tagen: was am Papier steht, sonst am Artikel, sonst keiner (``dd.LEAD_DEFAULT``)."""
    return doc.lead_days if doc.lead_days is not None else article.deadline_lead_days if article else None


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
        since = dd.due_from(p.until, _lead(docs[p.document], article))
        if since <= today:
            due.append((p, since))
    gone = _gone(db, [held[p.thing][0] for p, _ in due if p.thing in held])
    off = _dropped(db, {p.document for p, _ in due})
    busy = _running(db, held_now, [p for p, _ in due], held)
    # An einem privaten Teil (Absenz, Anstellung) ohne Schloss: das Büro sieht das Papier nicht, der Admin kümmert sich.
    private = access.closed(db, [docs[p.document] for p, _ in due if docs[p.document].viewers is None])
    return [tasks.Task(key=KEY.format(document=p.document, thing=p.thing), object_id=p.thing, part=PART,
                       competence=None if docs[p.document].id in private else competences.BUERO, since=tasks.start_of(since),
                       rule="admin" if docs[p.document].id in private else "erp",
                       viewers=tuple(docs[p.document].viewers) if docs[p.document].viewers is not None else None)
            for p, since in due if p.thing not in gone and (p.document, p.thing, p.until.isoformat()) not in off
            and (p.document, p.thing) not in busy]


tasks.source(lambda db, staff, now: _tasks(db))


def view(db: Session, viewer: UserProfile, thing: int) -> list[dict[str, Any]]:
    """►► **Die Fristen eines Dings** – was zählt, bis wann, ab wann es sich meldet, wer es erledigt, was es ablösen
    kann. Ein vertrauliches Dokument sieht nur, wer es sehen darf (``access``). ◄◄"""
    from . import versions
    found = _held(db, things=[thing])
    docs = found.docs
    seen = _visible(db, viewer, {p.document for p in found.counting})
    now = [p for p in found.counting if p.document in seen]
    if not now:
        return []
    own = _articles(db, [thing])
    held = own.get(thing)
    article = held[1] if held else None
    gone = bool(_gone(db, [held[0]])) if held else False
    off, busy = _dropped(db, {p.document for p in now}), _running(db, found, now, own)
    template = article.deadline_template_id if article else None
    last = versions.latest(db, template) if template else None
    today = clock.today()
    endless = _endless(db, viewer, thing, {p.art for p in now})
    out = []
    for p in now:
        order = busy.get((p.document, p.thing))
        since = dd.due_from(p.until, _lead(docs[p.document], article))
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
    """Die Dokumente dieser Arten an ``thing``, die ohne Ende gelten (kein «gültig bis») – nur, was die Person sieht. Ein
    Prüfprotokoll des ERP nie: leer heisst dort «die bisherige Frist gilt weiter»."""
    from . import finish_papers
    rows = access.visible(_refs(db).filter(DocumentRef.object_id == thing, Document.valid_until.is_(None),
                                           Document.art.in_(arts)), viewer)
    return {d.object_id: d for d, _ in rows if not finish_papers.is_protocol(d)}


def _visible(db: Session, viewer: UserProfile, numbers: Iterable[int]) -> set[int]:
    """Welche dieser Dokumente (Nummern) die Person sehen darf."""
    return {i for (i,) in access.visible(db.query(Document.object_id).filter(Document.object_id.in_(set(numbers))), viewer)}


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
    _say(db, dd.Paper(document, thing, found["art"], found["until"]), by=by, why=why)


def _say(db: Session, p: dd.Paper, *, by: Optional[int] = None, why: str = "") -> None:
    log.event(db, EVENT, p.thing, {"document": p.document, "until": p.until.isoformat(),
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
