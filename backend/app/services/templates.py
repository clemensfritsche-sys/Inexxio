"""►►► **Die Vorlage – EINE Stelle** (Zielbild Fassung 9 §3.1, Teil 5; R19, R28; Bauplan E2). ◄◄◄

Eine Vorlage ist «so machen wir es immer»: eigene Objektnummer, Name – und ihre Fassungen
(``services/versions``). **Den Inhalt trägt nur die Fassung**: einen gespeicherten Entwurf gibt es
nicht (die Tabelle hat keine Spalte dafür – eine Kopie neben der Fassung wäre die zweite Wahrheit).
Der Entwurf lebt im Browser; «Fassung freigeben» nimmt den Inhalt im Aufruf entgegen. Ohne Fassung
gilt als Entwurf der leere Inhalt (``template.empty``) mit seiner offenen Pflichtwahl.

**Der Name gehört zur Fassung** (Inhaber 20.12.2026): vor der ersten Fassung ist er frei änderbar
(``templates.name``, der Name des Entwurfs); ab der ersten trägt ihn die Fassung (``versions.name``)
und er ändert sich nur mit einer neuen (``name_problem`` ↔ ``assert_name``). Die Vorlage heisst wie
ihre jüngste Fassung (``NAME`` – EINE Regel, auch für Suche und Namen der Referenzen), ein Auftrag
wie **seine** Fassung.
"""

from __future__ import annotations

import re
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..domain import template as tpl
from ..domain.errors import Invalid, NotFound
from ..models import Template, UserProfile, Version
from . import lookup, objects, versions

#: Höchstens so lang ist ein Name.
NAME_MAX = 200

#: ►►► **Der Name einer Vorlage, als SQL** – der ihrer jüngsten Fassung, ohne Fassung der des
#: Entwurfs. EINE Regel für Liste, Suche und Namen der Referenzen (``record_labels``). ◄◄◄
NAME = func.coalesce(
    select(Version.name).where(Version.thing_object_id == Template.object_id)
    .order_by(Version.n.desc()).limit(1).correlate(Template).scalar_subquery(),
    Template.name)

#: «100000202-2» – eine bestimmte Fassung (R4); gesucht wird dann die Vorlage.
_VERSION_NR = re.compile(r"^\s*(\d+)\s*-\s*\d+\s*$")


def _name(raw: Any) -> str:
    name = str(raw or "").strip()
    if not name:
        raise Invalid("Eine Vorlage braucht einen Namen.", field="name")
    if len(name) > NAME_MAX:
        raise Invalid(f"Der Name ist zu lang (höchstens {NAME_MAX} Zeichen).", field="name")
    return name


def get(db: Session, object_id: int) -> Template:
    """Die Vorlage zu einer Nummer – sonst ``NotFound``."""
    found = db.query(Template).filter(Template.object_id == object_id).one_or_none()
    if found is None:
        raise NotFound(f"Vorlage «{objects.obj_nr(object_id)}» gibt es nicht.", field="template")
    return found


def name_of(db: Session, found: Template) -> str:
    """Wie die Vorlage heisst – der Name ihrer jüngsten Fassung, ohne Fassung der des Entwurfs."""
    last = versions.latest(db, found.object_id)
    return last.name if last is not None else (found.name or "")


def listing(db: Session, q: str = "", limit: int = 200) -> list[Template]:
    """Die Vorlagen, die jüngste zuerst – mit ``q`` nur, was die Nummer oder den Namen trifft
    («100000202-2» sucht die Vorlage 100000202)."""
    hit = _VERSION_NR.match(q or "")
    return (db.query(Template).filter(lookup.matches(hit.group(1) if hit else q,
                                                     Template.object_id, NAME))
            .order_by(Template.id.desc()).limit(limit).all())


def create(db: Session, actor: UserProfile, name: Any) -> Template:
    """Eine Vorlage anlegen – noch ohne Fassung (die erste gibt ``release`` frei)."""
    found = Template(object_id=objects.next_object_id(db, "template"), name=_name(name),
                     created_by=actor.id)
    db.add(found)
    db.flush()
    return found


def name_problem(db: Session, found: Template) -> Optional[str]:
    """►► **Warum sich der Name nicht einfach so ändert** – ab der ersten Fassung ändert er sich nur
    mit einer neuen Fassung; sonst ``None`` (Entwurf: frei). ◄◄"""
    if versions.latest(db, found.object_id) is None:
        return None
    return (f"Der Name der Vorlage {objects.obj_nr(found.object_id)} gehört zur Fassung – eine neue "
            "Fassung ändert ihn (im Entwurf der nächsten Fassung).")


def assert_name(db: Session, found: Template) -> None:
    """``name_problem`` als Tor – abgewiesen am Feld ``name``."""
    why = name_problem(db, found)
    if why:
        raise Invalid(why, field="name")


def update(db: Session, found: Template, fields: dict[str, Any]) -> Template:
    """Den Namen ändern – nur vor der ersten Fassung; danach ändern Name und Inhalt sich nur durch
    eine neue Fassung (R19)."""
    if "name" in fields:
        assert_name(db, found)
        found.name = _name(fields["name"])
    db.flush()
    return found


def release(db: Session, actor: UserProfile, found: Template, content: Any,
            reason: Any, name: Any = None) -> Version:
    """Die nächste Fassung dieser Vorlage freigeben (``versions.release``: R21, R23, T1) – mit
    ``name`` (leer = der bisherige). Ab jetzt trägt die Fassung den Namen; der des Entwurfs wird
    leer (sonst stünde er zweimal)."""
    given = str(name or "").strip()
    version = versions.release(db, actor, found.object_id, content, reason,
                               _name(given or name_of(db, found)))
    found.name = None
    db.flush()
    return version


def draft(db: Session, found: Template) -> dict[str, Any]:
    """Wovon der nächste Entwurf ausgeht: der Inhalt der jüngsten Fassung, sonst der leere."""
    last = versions.latest(db, found.object_id)
    return dict(last.content) if last is not None else tpl.empty()
