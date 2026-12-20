"""Vorlagen und ihre Fassungen (Neubau E2, ``services/templates`` · ``versions``)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..core.auth import require_employee
from ..core.database import DB
from ..domain import policy
from ..domain import template as tpl
from ..models import Template, UserProfile
from ..schemas.common import NamedRef
from ..schemas.process import TemplateIn, TemplateOut, TemplatePatch, VersionIn, VersionOut
from ..services import templates, versions
from ..services.objects import version_nr

router = APIRouter(prefix="/api/v1/erp", tags=["templates"])


def view(db: Session, found: Template, viewer: UserProfile) -> TemplateOut:
    """Die Vorlage, wie man sie sieht – mit dem Schloss «Fassung freigeben» (R84)."""
    all_versions = versions.of(db, found.object_id)
    ids = {v.released_by for v in all_versions}
    who = {u.id: NamedRef(object_id=u.object_id, name=u.display_name or "")
           for u in db.query(UserProfile).filter(UserProfile.id.in_(ids))} if ids else {}
    draft = templates.draft(db, found)
    gaps = tpl.gaps(draft)
    # Das Schloss (R84): erst das Recht, dann die erste Lücke (T1) – den Grund nennt man beim Freigeben.
    problem = policy.problem(viewer, "version.release") or (gaps[0] if gaps else None)
    return TemplateOut(
        object_id=found.object_id, name=templates.name_of(db, found),
        rename_problem=templates.name_problem(db, found),
        versions=[VersionOut(n=v.n, version_nr=version_nr(v.thing_object_id, v.n), name=v.name,
                             reason=v.reason,
                             released_by=who.get(v.released_by),
                             released_at=v.created_at, content=v.content) for v in all_versions],
        draft=draft, gaps=gaps,
        may_release=policy.may(viewer, "version.release"), release_problem=problem,
        created_at=found.created_at)


@router.get("/templates", response_model=list[TemplateOut])
def list_templates(q: str = Query("", max_length=200, description="Nummer oder Name (Teil)."),
                   db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Die Vorlagen, die jüngste zuerst – mit ``q`` nur, was Nummer oder Name trifft."""
    return [view(db, t, viewer) for t in templates.listing(db, q)]


@router.post("/templates", response_model=TemplateOut, status_code=201)
def create_template(body: TemplateIn, db: Session = DB,
                    actor: UserProfile = Depends(require_employee)):
    """Eine Vorlage anlegen – noch ohne Fassung; die erste gibt «Fassung freigeben» frei."""
    return view(db, templates.create(db, actor, body.name), actor)


@router.get("/templates/{object_id}", response_model=TemplateOut)
def get_template(object_id: int, db: Session = DB,
                 viewer: UserProfile = Depends(require_employee)):
    """Eine Vorlage mit ihren Fassungen, den Lücken des Entwurfs und dem Schloss «Freigeben»."""
    return view(db, templates.get(db, object_id), viewer)


@router.patch("/templates/{object_id}", response_model=TemplateOut)
def update_template(object_id: int, body: TemplatePatch, db: Session = DB,
                    actor: UserProfile = Depends(require_employee)):
    """Den Namen einer Vorlage ändern – nur vor der ersten Fassung; danach ändern Name und Inhalt sich
    nur mit einer neuen Fassung."""
    found = templates.update(db, templates.get(db, object_id), body.model_dump(exclude_unset=True))
    return view(db, found, actor)


@router.post("/templates/{object_id}/versions", response_model=TemplateOut, status_code=201)
def release_version(object_id: int, body: VersionIn, db: Session = DB,
                    actor: UserProfile = Depends(require_employee)):
    """Die nächste Fassung einer Vorlage freigeben – mit Grund und ohne Lücke (T1), mit ihrem Namen,
    nur wer «Konstruieren» kann oder der Admin (R23)."""
    found = templates.get(db, object_id)
    templates.release(db, actor, found, body.content, body.reason, body.name)
    return view(db, found, actor)
