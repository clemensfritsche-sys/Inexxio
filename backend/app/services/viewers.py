"""►►► **Das Schloss** – wer ein Dokument oder eine Nachricht sehen darf (Inhaber 05.12.2026). ◄◄◄

* ``viewers`` leer (``NULL``) = **offen**, wie bisher: wer die Referenz sieht, sieht es.
* ``viewers`` gesetzt = **nur diese Personen** (Objektnummern, nur Personal) – dazu **immer der
  Admin**. Wer nicht darin steht, sieht nichts davon: keine Kachel, keine Zeile im Verlauf, keine
  Aufgabe, keinen Treffer.
* **Die KI sieht, was die Person sieht, für die sie arbeitet** (Inhaber 06.12.2026): im Gespräch
  im «+» und in Claude über MCP gilt das Schloss der Person (``on_behalf``) – was sie sehen darf,
  liest auch ihre KI; eine andere Person und ihre KI sehen es nicht. **Wo die Antwort der KI
  andere sehen** (Vorschläge aus Mails, «Auf einen Blick», das Wissen), arbeitet sie für niemanden
  und liest nur Offenes (``blind``).
* Ändern (Personen, öffnen) darf **wer es angelegt hat, und der Admin** (``policy`` «lock»); jede
  Änderung steht im Log (der Trigger der Tabelle).

Zwei Formen derselben Regel: ``sees`` (ein Ding) ↔ ``where`` (ein Filter in der Datenbank).
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Iterator, Iterable, Optional

from sqlalchemy import any_, literal, or_, true
from sqlalchemy.orm import Session

from ..domain import policy
from ..domain.errors import Invalid
from ..models import UserProfile


#: ►► **Für wen die KI gerade liest** – nicht gesetzt: wer fragt (ein Mensch); ``None``: für
#:    niemanden, nur Offenes; eine Person: deren Schloss gilt, auch wenn die Leserin der KI
#:    (``ai_tools.reader``) keine eigene Nummer hat. ◄◄
_UNSET: Any = object()
_FOR: ContextVar[Any] = ContextVar("viewers_for", default=_UNSET)


@contextmanager
def _bind(who: Any) -> Iterator[None]:
    token = _FOR.set(who)
    try:
        yield
    finally:
        _FOR.reset(token)


def blind():
    """Alles darin liest nur Offenes – für niemanden (Vorschläge aus Mails, «Auf einen Blick»)."""
    return _bind(None)


def on_behalf(person: Any):
    """Alles darin sieht hinter dem Schloss, was ``person`` sieht (Gespräch im «+», MCP)."""
    return _bind(person)


@contextmanager
def for_ai() -> Iterator[None]:
    """►► **Ein Werkzeug der KI liest** – für die Person, für die sie arbeitet (``on_behalf``
    aussen), sonst für niemanden. Nie mit den Rechten der Leserin allein. ◄◄"""
    if _FOR.get() is _UNSET:
        with blind():
            yield
    else:
        yield


def _who(viewer: Any) -> Any:
    bound = _FOR.get()
    return viewer if bound is _UNSET else bound


def sees(viewer: Any, viewers: Optional[Iterable[int]]) -> bool:
    """►► **Darf ``viewer`` es sehen?** – nur das Schloss; ob er die Referenz sehen darf, fragt
    ``services/access``. ◄◄"""
    if viewers is None:
        return True
    viewer = _who(viewer)
    if viewer is None:
        return False
    if policy.is_admin(viewer):
        return True
    me = getattr(viewer, "object_id", None)
    return policy.is_staff(viewer) and me is not None and me in list(viewers)


def where(column: Any, viewer: Any):
    """Dieselbe Regel als Bedingung einer Abfrage (``column`` = ``Document.viewers`` …)."""
    viewer = _who(viewer)
    if viewer is None:
        return column.is_(None)
    if policy.is_admin(viewer):
        return true()
    me = getattr(viewer, "object_id", None)
    if not policy.is_staff(viewer) or me is None:
        return column.is_(None)
    return or_(column.is_(None), literal(me) == any_(column))


def sql(viewer: Any, alias: str) -> tuple[str, dict]:
    """Dieselbe Regel für eine Abfrage in Text (``communication``): Bedingung und Werte."""
    viewer = _who(viewer)
    if viewer is None:
        return f"{alias}.viewers IS NULL", {}
    if policy.is_admin(viewer):
        return "TRUE", {}
    me = getattr(viewer, "object_id", None)
    if not policy.is_staff(viewer) or me is None:
        return f"{alias}.viewers IS NULL", {}
    return f"({alias}.viewers IS NULL OR :me_viewer = ANY({alias}.viewers))", {"me_viewer": me}


def clean(db: Session, ids: Optional[Iterable[int]], creator: Optional[int]) -> Optional[list[int]]:
    """►► **Die Liste, wie sie gespeichert wird** – ``None`` bleibt offen; sonst ohne Dubletten,
    sortiert, mit der Person, die es angelegt hat. Nur Personal; eine andere Nummer wird
    abgewiesen, nie still weggelassen. ◄◄"""
    if ids is None:
        return None
    wanted = {int(i) for i in ids} | ({creator} if creator else set())
    staff = {oid for (oid,) in db.query(UserProfile.object_id).filter(
        UserProfile.object_id.in_(wanted), UserProfile.role.in_(policy.STAFF_ROLES)).all()}
    strangers = sorted(wanted - staff)
    if strangers:
        raise Invalid(f"Hinter dem Schloss stehen nur Mitarbeitende – «{strangers[0]}» ist keine.",
                      field="viewers")
    return sorted(wanted)


def creator_of(db: Session, created_by: Optional[int]) -> Optional[int]:
    """Die Objektnummer der Person, die es angelegt hat (``created_by`` = ``user_profiles.id``)."""
    if created_by is None:
        return None
    row = db.query(UserProfile.object_id).filter(UserProfile.id == created_by).first()
    return row[0] if row else None


def change_problem(db: Session, who: Any, created_by: Optional[int]) -> Optional[str]:
    """Der Satz, warum ``who`` das Schloss nicht ändern darf – oder ``None``."""
    return policy.problem(who, "lock", creator_of(db, created_by))


def assert_change(db: Session, who: Any, created_by: Optional[int]) -> None:
    policy.require(who, "lock", creator_of(db, created_by))


def change(db: Session, thing: Any, ids: Optional[Iterable[int]], who: Any) -> None:
    """►► **Das Schloss setzen, ändern oder öffnen** (``ids`` = ``None``) – an einem Dokument
    oder einer Nachricht; die Person, die es angelegt hat, bleibt darin. ◄◄"""
    assert_change(db, who, thing.created_by)
    thing.viewers = clean(db, ids, creator_of(db, thing.created_by))


def names(db: Session, ids: Iterable[int]) -> list[tuple[int, str]]:
    """Die Personen hinter dem Schloss mit Namen – in der gespeicherten Reihenfolge."""
    from . import people
    found = {u.object_id: u for u in db.query(UserProfile).filter(
        UserProfile.object_id.in_(list(ids))).all()}
    return [(i, (people.name(found[i]) if i in found else None) or str(i)) for i in ids]
