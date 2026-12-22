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
from ..domain.errors import Conflict, Invalid, NotFound
from ..core import reading
from ..models import Template, UserProfile, Version, VersionConfirmation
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


def listing(db: Session, q: str = "", limit: int = 200, offset: int = 0) -> list[Template]:
    """Die Vorlagen, die jüngste zuerst – mit ``q`` nur, was die Nummer oder den Namen trifft
    («100000202-2» sucht die Vorlage 100000202)."""
    hit = _VERSION_NR.match(q or "")
    return (db.query(Template).filter(lookup.matches(hit.group(1) if hit else q,
                                                     Template.object_id, NAME))
            .order_by(Template.id.desc()).offset(offset).limit(limit).all())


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


# ─── Tor T9: eine geänderte Prüfung gilt erst mit der zweiten Person (R22, E11) ────────────────────

def confirmed_ids(db: Session, version_ids: list[int]) -> dict[int, int]:
    """Fassung (``versions.id``) → wer bestätigte (``user_profiles.id``)."""
    if not version_ids:
        return {}
    return {c.version_id: c.confirmed_by for c in
            db.query(VersionConfirmation).filter(VersionConfirmation.version_id.in_(version_ids))}


def _confirmed_of(db: Session, ids: list[int]) -> dict[Any, set[int]]:
    """Je Vorlage die bestätigten Fassungen (``versions.id``) – eine Abfrage."""
    out: dict[Any, set[int]] = {}
    for nr, v in db.query(Version.thing_object_id, Version.id).join(
            VersionConfirmation, VersionConfirmation.version_id == Version.id).filter(Version.thing_object_id.in_(ids)):
        out.setdefault(nr, set()).add(v)
    return out


def states(db: Session, object_id: int) -> dict[int, str]:
    """►► **Der Zustand jeder Fassung einer Vorlage** – abgeleitet (``template.version_states``). ◄◄"""
    rows = versions.of(db, object_id)
    ok = reading.one("thing", "confirmed", object_id, lambda ids: _confirmed_of(db, ids)) or set()
    return tpl.version_states(objects.obj_nr(object_id),
                              [(v.n, versions.cleaned(v.content), v.id in ok) for v in rows])


def needs_second(db: Session, object_id: int) -> dict[int, bool]:
    """Je Fassung: braucht sie eine zweite Person (sie ändert eine Prüfung)?"""
    rows = versions.of(db, object_id)
    out, prev = {}, None
    for v in rows:
        content = versions.cleaned(v.content)
        out[v.n] = tpl.needs_second(prev, content)
        prev = content
    return out


def valid(db: Session, object_id: int) -> Optional[Version]:
    """►► **Die Fassung, die gilt** – die jüngste ohne offene zweite Person (T9); ``None`` ohne gültige. ◄◄"""
    got = states(db, object_id)
    n = next((k for k, s in got.items() if s == "valid"), None)
    return next((v for v in versions.of(db, object_id) if v.n == n), None)


def usable_problem(db: Session, object_id: int, n: int) -> Optional[str]:
    """Warum ein Auftrag nicht nach Fassung ``n`` laufen kann – sie wartet auf die zweite Person (T9) oder galt nie."""
    st = states(db, object_id).get(n)
    nr = objects.version_nr(object_id, n)
    if st == "waiting":
        from ..domain import article as art
        return art.pending_problem(nr, True, False)
    if st == "skipped":
        return f"Fassung {nr} galt nie – sie wurde abgelöst, bevor eine zweite Person sie bestätigte."
    return None


def confirm(db: Session, actor: UserProfile, found: Template, n: int) -> Version:
    """►► **Die zweite Person bestätigt Fassung ``n``** (R22, T9) – nur eine wartende, nie wer sie freigab; genau
    einmal. Dieselbe Regel wie am Artikel (``article.confirm_problem``). ◄◄"""
    from ..core import locks
    from ..domain import article as art
    from ..domain import policy
    policy.require(actor, "version.release")
    locks.xact(db, locks.VERSION, found.object_id)
    version = versions.by_n(db, found.object_id, n)
    if version is None:
        raise NotFound(f"Fassung {objects.version_nr(found.object_id, n)} gibt es nicht.")
    why = art.confirm_problem(objects.version_nr(found.object_id, n), states(db, found.object_id).get(n),
                              version.released_by == actor.id)
    if why:
        raise Conflict(why, code="gate_T9")
    db.add(VersionConfirmation(version_id=version.id, confirmed_by=actor.id))
    db.flush()
    return version


def _confirm_tasks(db: Session) -> list:
    """►► **Aufgabe «Fassung bestätigen»** (T9) – je wartende Fassung einer Vorlage eine, für «Konstruieren», nie für
    wer sie freigab. Nur Vorlagen mit mehr als einer Fassung können warten (die erste ändert keine Prüfung); alles in
    drei Abfragen gelesen. ◄◄"""
    from ..domain import competences
    from ..models import UserProfile as Person
    from . import tasks
    multi = (db.query(Version.thing_object_id).join(Template, Template.object_id == Version.thing_object_id)
             .filter(Version.n > 1).distinct().subquery())
    rows = db.query(Version).filter(Version.thing_object_id.in_(db.query(multi))).order_by(Version.n).all()
    if not rows:
        return []
    ok = confirmed_ids(db, [v.id for v in rows])
    by_thing: dict[int, list[Version]] = {}
    for v in rows:
        by_thing.setdefault(v.thing_object_id, []).append(v)
    waiting: list[Version] = []
    for object_id, vs in by_thing.items():
        got = tpl.version_states(objects.obj_nr(object_id),
                                 [(v.n, versions.cleaned(v.content), v.id in ok) for v in vs])
        waiting += [v for v in vs if got[v.n] == "waiting"]
    ids = {v.released_by for v in waiting if v.released_by}
    who = {p.id: p.object_id for p in db.query(Person).filter(Person.id.in_(ids))} if ids else {}
    return [tasks.Task(key=f"template-confirm:{v.thing_object_id}:{v.n}", object_id=v.thing_object_id,
                       part="fassungen", competence=competences.KONSTRUIEREN, since=v.created_at, second=True,
                       not_for=(who[v.released_by],) if v.released_by in who else ()) for v in waiting]


def _register() -> None:
    from . import tasks
    tasks.source(lambda db, staff, now: _confirm_tasks(db))


_register()
