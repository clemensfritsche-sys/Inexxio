"""►►► **Die Vorlage – EINE Stelle** (Zielbild Fassung 9 §3.1, Teil 5; R19, R28; Bauplan E2). ◄◄◄

Eine Vorlage ist «so machen wir es immer»: eigene Objektnummer, Name, Sparte – und ihre Fassungen
(``services/versions``). **Den Inhalt trägt nur die Fassung**: einen gespeicherten Entwurf gibt es
nicht (die Tabelle hat keine Spalte dafür – eine Kopie neben der Fassung wäre die zweite Wahrheit).
Der Entwurf lebt im Browser; «Fassung freigeben» nimmt den Inhalt im Aufruf entgegen. Ohne Fassung
gilt als Entwurf der leere Inhalt (``template.empty``) mit seiner offenen Pflichtwahl.
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from ..domain import template as tpl
from ..domain.errors import Invalid, NotFound
from ..models import Template, UserProfile, Version
from . import lookup, objects, versions


def _name(raw: Any) -> str:
    name = str(raw or "").strip()
    if not name:
        raise Invalid("Eine Vorlage braucht einen Namen.", field="name")
    return name


def _branch(raw: Any) -> Optional[str]:
    return str(raw).strip() or None if raw is not None else None


def get(db: Session, object_id: int) -> Template:
    """Die Vorlage zu einer Nummer – sonst ``NotFound``."""
    found = db.query(Template).filter(Template.object_id == object_id).one_or_none()
    if found is None:
        raise NotFound(f"Vorlage «{objects.obj_nr(object_id)}» gibt es nicht.", field="template")
    return found


def listing(db: Session, q: str = "", limit: int = 200) -> list[Template]:
    """Die Vorlagen, die jüngste zuerst – mit ``q`` nur, was die Nummer oder den Namen trifft."""
    return (db.query(Template).filter(lookup.matches(q, Template.object_id, Template.name))
            .order_by(Template.id.desc()).limit(limit).all())


def create(db: Session, actor: UserProfile, name: Any, branch: Any = None) -> Template:
    """Eine Vorlage anlegen – noch ohne Fassung (die erste gibt ``release`` frei)."""
    found = Template(object_id=objects.next_object_id(db, "template"), name=_name(name),
                     branch=_branch(branch), created_by=actor.id)
    db.add(found)
    db.flush()
    return found


def update(db: Session, found: Template, fields: dict[str, Any]) -> Template:
    """Name und Sparte ändern – der Inhalt ändert sich nur durch eine neue Fassung (R19)."""
    if "name" in fields:
        found.name = _name(fields["name"])
    if "branch" in fields:
        found.branch = _branch(fields["branch"])
    db.flush()
    return found


def release(db: Session, actor: UserProfile, found: Template, content: Any,
            reason: Any) -> Version:
    """Die nächste Fassung dieser Vorlage freigeben (``versions.release``: R21, R23, T1)."""
    return versions.release(db, actor, found.object_id, content, reason)


def draft(db: Session, found: Template) -> dict[str, Any]:
    """Wovon der nächste Entwurf ausgeht: der Inhalt der jüngsten Fassung, sonst der leere."""
    last = versions.latest(db, found.object_id)
    return dict(last.content) if last is not None else tpl.empty()
