"""Artikel und ihre Fassungen (Neubau E8, ``services/articles`` · ``versions``)."""

from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse, StreamingResponse
from sqlalchemy.orm import Session

from ..core import reading
from ..core.auth import require_employee
from ..core.database import DB
from ..domain import article as art
from ..domain import policy
from ..models import Article, Document, DocumentRef, UserProfile
from ..schemas.article import (ArticleCheckIn, ArticleCheckOut, ArticleFileOut, ArticleIn, ArticleOut, ArticlePatch,
                               ArticleVersionIn, ArticleVersionOut, DiffOut, GapOut, StepIn, StepOut)
from ..schemas.common import NamedRef
from ..services import article_package, articles, people, record_labels, vat_package, versions
from ..services.objects import version_nr

router = APIRouter(prefix="/api/v1/erp", tags=["articles"])


def _ref(db: Session, object_id: Optional[int]) -> Optional[NamedRef]:
    if object_id is None:
        return None
    found = articles.by_object_id(db, object_id)
    return NamedRef(object_id=object_id, name=articles.name_of(db, found) if found else "")


def _template_ref(db: Session, object_id: Optional[int]) -> Optional[NamedRef]:
    if object_id is None:
        return None
    return NamedRef(object_id=object_id, name=record_labels.known(db, [object_id])[object_id].name)


def _in_field(db: Session, found: Article, field: str) -> dict[Optional[str], NamedRef]:
    """Die Dokumente in einem Pflichtfeld des Artikels, je Teil."""
    rows = reading.one("thing", f"field:{field}", found.object_id, lambda ids: reading.grouped(
        db.query(DocumentRef.object_id.label("thing"), DocumentRef.part, Document.object_id, Document.name)
        .join(Document, Document.id == DocumentRef.document_id)
        .filter(DocumentRef.object_id.in_(ids), DocumentRef.field == field,
                DocumentRef.is_active.is_(True), Document.deleted_at.is_(None)), "thing")) or []
    return {part: NamedRef(object_id=nr, name=name or "") for _, part, nr, name in rows}


def view(db: Session, found: Article, viewer: UserProfile) -> ArticleOut:
    """Der Artikel, wie man ihn sieht – mit dem Zustand jeder Fassung und dem Schloss «Fassung freigeben» (R84)."""
    rows = versions.of(db, found.object_id)
    st = articles.states(db, found, rows)
    done = versions.confirmations(db, found.object_id)
    ids = {v.released_by for v in rows} | {c.confirmed_by for c in done.values()}
    who = {i: NamedRef(object_id=u.object_id, name=u.display_name or "") for i, u in people.by_ids(db, ids).items()}
    steps = _in_field(db, found, articles.STEP_FIELD)
    papers = _in_field(db, found, articles.FILE_FIELD)
    may = policy.may(viewer, "version.release")
    sent = articles.onshape_states(db, found)
    out = []
    for v in rows:
        nr = version_nr(found.object_id, v.n)
        waiting = st[v.n].state == "waiting"
        why = (policy.problem(viewer, "version.release")
               or art.confirm_problem(nr, st[v.n].state, v.released_by == viewer.id)) if waiting else None
        conf = done.get(v.id)
        out.append(ArticleVersionOut(
            n=v.n, version_nr=nr, name=v.name, reason=v.reason, released_by=who.get(v.released_by),
            released_at=v.created_at, content=v.content, state=st[v.n].state, until=st[v.n].until, until_order=st[v.n].order,
            confirmed_by=who.get(conf.confirmed_by) if conf else None,
            may_confirm=waiting and why is None, confirm_problem=why,
            step=steps.get(articles.step_part(v.n)),
            files=[ArticleFileOut(document=ref, role=f["role"], note=f.get("note")) for f in art.files(v.content)
                   if (ref := papers.get(articles.file_part(v.n, f["doc"]))) is not None],
            may_package=article_package.problem(st[v.n].state, v.content) is None,
            onshape=sent.get(v.n, (None, None))[0], onshape_note=sent.get(v.n, (None, None))[1],
            may_rewrite=may and v.content.get("onshape") is not None
            and articles.rewrite_problem(db, found, v.n, version=v, state=st[v.n].state,
                                         sent=sent.get(v.n, ("", ""))[0]) is None))
    current = next((v for v in rows if st[v.n].state == "valid"), None)
    nxt = articles.successor(db, found)
    return ArticleOut(
        object_id=found.object_id, name=articles.name_of(db, found),
        version_nr=version_nr(found.object_id, current.n) if current else None,
        rename_problem=articles.name_problem(db, found), versions=out, draft=articles.draft(db, found),
        may_release=may and nxt is None,
        release_problem=policy.problem(viewer, "version.release") or articles.replaced_problem(db, found),
        replaces=_ref(db, found.replaces_object_id), replaced_by=_ref(db, nxt.object_id) if nxt else None,
        min_stock=found.min_stock, check_months=found.check_months, check_meter=found.check_meter,
        deadline_template=_template_ref(db, found.deadline_template_id), deadline_lead_days=found.deadline_lead_days,
        warranty_months=found.warranty_months,
        created_at=found.created_at)


def _change(body: ArticleVersionIn) -> art.Change:
    return art.Change(body.interchangeable, body.previous, body.use_up_until, body.use_up_order, tuple(body.kept))


@router.get("/articles", response_model=list[ArticleOut])
def list_articles(q: str = Query("", max_length=200, description="Nummer oder Name (Teil)."),
                  limit: int = Query(100, ge=1, le=200, description="Höchstens so viele."),
                  offset: int = Query(0, ge=0, description="Ab dem wievielten."),
                  db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Die Artikel, der jüngste zuerst – mit ``q`` nur, was Nummer oder Name trifft."""
    found = articles.listing(db, q, limit, offset)
    with reading.once():
        articles.expect(db, found)
        return [view(db, a, viewer) for a in found]


@router.get("/articles/tags", response_model=list[str])
def article_tags(q: str = Query("", max_length=120, description="Ein Teil des Merkmals; leer = die häufigsten."),
                 db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Merkmale, die Artikel schon tragen – die häufigsten zuerst, damit man sie überall gleich schreibt."""
    return articles.tags_in_use(db, q)


@router.post("/articles", response_model=ArticleOut, status_code=201)
def create_article(body: ArticleIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Einen Artikel anlegen – noch ohne Fassung; die erste gibt «Fassung freigeben» frei."""
    return view(db, articles.create(db, actor, body.name), actor)


@router.get("/articles/{object_id}", response_model=ArticleOut)
def get_article(object_id: int, db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Ein Artikel mit seinen Fassungen (Zustand je Fassung), dem Entwurf und dem Schloss «Freigeben»."""
    return view(db, articles.get(db, object_id), viewer)


@router.patch("/articles/{object_id}", response_model=ArticleOut)
def update_article(object_id: int, body: ArticlePatch, db: Session = DB,
                   actor: UserProfile = Depends(require_employee)):
    """Was am Artikel ohne Fassung steht ändern: Mindestbestand, Prüfintervall, Garantie, aktiviert – den Namen nur
    vor der ersten Fassung."""
    found = articles.update(db, articles.get(db, object_id), body.model_dump(exclude_unset=True))
    return view(db, found, actor)


@router.post("/articles/{object_id}/check", response_model=ArticleCheckOut, openapi_extra={"x-draft": True})
def check_version(object_id: int, body: ArticleCheckIn, db: Session = DB,
                  viewer: UserProfile = Depends(require_employee)):
    """Einen Entwurf prüfen, ohne zu speichern: Lücken, Vergleich zur Vorfassung, neue Nummer, zweite Person."""
    c = articles.check(db, viewer, articles.get(db, object_id), body.content, body.reason, _change(body))
    return ArticleCheckOut(gaps=[GapOut(field=f, sentence=s) for f, s in c.gaps],
                           diff=[DiffOut(**d) for d in c.diff], asks_change=c.asks_change, new_number=c.new_number,
                           needs_second=c.needs_second, stale=c.stale, problem=c.problem, problem_field=c.problem_field, recall=c.recall)


@router.post("/articles/{object_id}/versions", response_model=ArticleOut, status_code=201)
def release_version(object_id: int, body: ArticleVersionIn, db: Session = DB,
                    actor: UserProfile = Depends(require_employee)):
    """Die nächste Fassung eines Artikels freigeben – mit Grund und ohne Lücke (T1), ab der zweiten mit «austauschbar?»
    (R20: Nein oder Unsicher legt einen neuen Artikel an, die Antwort ist dann er); nur wer «Konstruieren» kann oder der
    Admin (R23)."""
    found, _ = articles.release(db, actor, articles.get(db, object_id), body.content, body.reason, body.name,
                                _change(body))
    return view(db, found, actor)


@router.post("/articles/{object_id}/versions/{n}/confirm", response_model=ArticleOut)
def confirm_version(object_id: int, n: int, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Als zweite Person eine wartende Fassung bestätigen (T9) – nie, wer sie freigab; danach gilt sie."""
    found = articles.get(db, object_id)
    articles.confirm(db, actor, found, n)
    return view(db, found, actor)


@router.post("/articles/{object_id}/versions/{n}/onshape", response_model=ArticleOut)
def rewrite_onshape(object_id: int, n: int, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Die Nummer der gültigen Fassung noch einmal ans Teil in Onshape schreiben – wie es ausging, steht an der Fassung."""
    found = articles.get(db, object_id)
    articles.rewrite(db, actor, found, n)
    return view(db, found, actor)


@router.post("/articles/{object_id}/step", response_model=StepOut, status_code=201)
def fetch_step(object_id: int, body: StepIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Den STEP-Abzug eines Teils aus Onshape holen – er wird ein Dokument «3D-Modell» am Artikel; seine Nummer gehört
    in den Entwurf (`step`)."""
    doc = articles.fetch_step(db, actor, articles.get(db, object_id), body.url, body.version, body.part, body.name)
    return StepOut(document=NamedRef(object_id=doc.object_id, name=doc.name or ""))


@router.get("/articles/{object_id}/versions/{n}/package", response_class=StreamingResponse)
def package(object_id: int, n: int, db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Die Unterlagen einer Fassung für den Lieferanten als ZIP: 3D-Modell, Zeichnungen, Zuschnitte – nur wenn nach ihr noch
    gebaut wird; ohne die weiteren Dateien (CAD-Quelle, Fräsprogramm)."""
    p = article_package.package(db, articles.get(db, object_id), n)
    return StreamingResponse(vat_package.stream(p), media_type="application/zip", headers={
        "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(vat_package.file_name(p))}"})


@router.get("/articles/{object_id}/label", response_class=HTMLResponse)
def label(object_id: int, n: Optional[int] = Query(None, ge=1, description="Die Fassung; leer = die gültige."),
          db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Das Etikett einer Fassung (62 × 29 mm): QR, gross «Nummer-n» und der Name – zum Drucken im Browser."""
    return HTMLResponse(articles.label_html(db, articles.get(db, object_id), n))

