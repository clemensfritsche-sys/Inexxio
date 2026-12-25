"""►►► **Das Schloss** – wer ein Dokument oder eine Nachricht sehen darf (Inhaber 05.12.2026). ◄◄◄

* ``viewers`` leer (``NULL``) = **offen**, wie bisher: wer die Referenz sieht, sieht es.
* ``viewers`` gesetzt = **nur diese Personen** (Objektnummern) – dazu **immer der Admin**. Wer
  nicht darin steht, sieht nichts davon: keine Kachel, keine Zeile im Verlauf, keine Aufgabe, keinen
  Treffer. **Auch Personen von aussen dürfen darin stehen** (Senden U20, Entscheid 9): im ERP sieht
  ohnehin nur Personal (``sees``), nach aussen öffnet sich ein vertrauliches Dokument nur, wer
  angemeldet ist und darin steht (``may_open``) – auch nachträglich: wer herausgenommen wird,
  dessen Link öffnet es nicht mehr. Seine Datei öffnet nur eine befristete, signierte Adresse
  (``attachments.sealed_url``).
* **Die KI liest genau als die Person, für die sie arbeitet** (Inhaber 06.12.2026): ihre Werkzeuge
  bekommen diese Person ausdrücklich als ``viewer`` (``ai_tools.tools_for``) – im «+» wem das
  Gespräch gehört, in Claude über MCP wer angemeldet ist, bei einer Mail wer das Postfach verbunden
  hat. Nur was ohne Person für alle gespeichert wird (das Wissen), liest sie als
  ``ai_tools.reader`` – ohne eigene Nummer, also nur Offenes. Kein Betrachter heisst nur Offenes.
* Ändern (Personen, öffnen) darf **wer es angelegt hat, und der Admin** (``policy`` «lock»); jede
  Änderung steht im Log (der Trigger der Tabelle).

Zwei Formen derselben Regel: ``sees`` (ein Ding) ↔ ``where`` (ein Filter in der Datenbank).

►►► **Persönlich** (``messages.personal``, U86) ist etwas anderes als vertraulich: eine Mail, die nur an persönliche
Adressen ging, sehen **nur diese Personen – auch kein Admin**. ◄◄◄ Für eine Nachricht gelten beide, und nur hier:
``sees_message`` (eine Nachricht) ↔ ``sql`` (jede Abfrage über Nachrichten). Wächter ``test_mail_ein_ort``.
"""

from __future__ import annotations

from typing import Any, Callable, Iterable, Optional

from sqlalchemy import any_, literal, or_, true
from sqlalchemy.orm import Session

from ..domain import policy
from ..domain.errors import Invalid
from ..models import UserProfile


def sees(viewer: Any, viewers: Optional[Iterable[int]]) -> bool:
    """►► **Darf ``viewer`` es sehen?** – nur das Schloss; ob er die Referenz sehen darf, fragt
    ``services/access``. ◄◄"""
    if viewers is None:
        return True
    if viewer is None:
        return False
    if policy.is_admin(viewer):
        return True
    me = getattr(viewer, "object_id", None)
    return policy.is_staff(viewer) and me is not None and me in list(viewers)


def personal_ok(viewer: Any, personal: Optional[Iterable[int]]) -> bool:
    """►► **Die persönliche Mail** – nur, wer sie bekam oder schrieb; der Admin nicht. ◄◄"""
    if personal is None:
        return True
    return viewer is not None and policy.is_staff(viewer) and getattr(viewer, "object_id", None) in list(personal)


def sees_message(viewer: Any, msg: Any) -> bool:
    """**Darf ``viewer`` diese Nachricht sehen?** – beide Regeln."""
    return personal_ok(viewer, msg.personal) and sees(viewer, msg.viewers)


def may_open(viewers: Optional[Iterable[int]], login: Any) -> bool:
    """►► **Öffnet der Link es?** – offen: jeder mit dem Link; abgeschlossen: nur wer angemeldet
    ist und im Schloss steht (oder der Admin). ◄◄"""
    if viewers is None:
        return True
    if login is None:
        return False
    return policy.is_admin(login) or getattr(login, "object_id", None) in list(viewers)


def where(column: Any, viewer: Any):
    """Dieselbe Regel als Bedingung einer Abfrage (``column`` = ``Document.viewers`` …)."""
    if viewer is None:
        return column.is_(None)
    if policy.is_admin(viewer):
        return true()
    me = getattr(viewer, "object_id", None)
    if not policy.is_staff(viewer) or me is None:
        return column.is_(None)
    return or_(column.is_(None), literal(me) == any_(column))


def sql(viewer: Any, alias: str) -> tuple[str, dict]:
    """``sees_message`` für eine Abfrage in Text (``communication`` · ``message_search``): Bedingung und Werte."""
    me = getattr(viewer, "object_id", None)
    if viewer is None or not policy.is_staff(viewer):
        return f"({alias}.viewers IS NULL AND {alias}.personal IS NULL)", {}
    if me is None:          # der gemeinsame Betrachter (``ai_tools.reader``): nur Offenes
        return (f"({alias}.personal IS NULL AND "
                f"{'TRUE' if policy.is_admin(viewer) else f'{alias}.viewers IS NULL'})"), {}
    mine = f"({alias}.personal IS NULL OR :me_viewer = ANY({alias}.personal))"
    if policy.is_admin(viewer):
        return mine, {"me_viewer": me}
    return f"({mine} AND ({alias}.viewers IS NULL OR :me_viewer = ANY({alias}.viewers)))", {"me_viewer": me}


def clean(db: Session, ids: Optional[Iterable[int]], creator: Optional[int]) -> Optional[list[int]]:
    """►► **Die Liste, wie sie gespeichert wird** – ``None`` bleibt offen; sonst ohne Dubletten,
    sortiert, mit der Person, die es angelegt hat. Jede Person (auch von aussen); eine Nummer, die
    keine Person ist, wird abgewiesen, nie still weggelassen. ◄◄"""
    if ids is None:
        return None
    wanted = {int(i) for i in ids} | ({creator} if creator else set())
    known = {oid for (oid,) in db.query(UserProfile.object_id).filter(
        UserProfile.object_id.in_(wanted)).all()}
    strangers = sorted(wanted - known)
    if strangers:
        raise Invalid(f"Hinter dem Schloss stehen nur Personen – «{strangers[0]}» ist keine.",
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
    oder einer Nachricht; die Person, die es angelegt hat, bleibt darin. ◄◄ Eine persönliche Mail öffnet
    ``communication.open_to_all``."""
    if getattr(thing, "personal", None) is not None:
        raise Invalid("Diese Mail ist persönlich – zuerst für alle öffnen.", field="viewers")
    assert_change(db, who, thing.created_by)
    thing.viewers = clean(db, ids, creator_of(db, thing.created_by))


def signs(db: Session, things: Iterable[Any]) -> Callable[[Any], dict[str, Any]]:
    """►► **Das Zeichen einer Zeile** («Nur du», «Vertraulich») für viele Dinge mit ``personal`` und ``viewers`` – die Namen
    in EINER Abfrage. Gibt je Ding die zwei Felder der Antwort. ◄◄"""
    ids = {i for t in things for i in (*(t.personal or ()), *(t.viewers or ()))}
    found = dict(names(db, ids)) if ids else {}

    def of(thing: Any) -> dict[str, Any]:
        return {f: None if (who := getattr(thing, f)) is None else [{"object_id": i, "name": found[i]} for i in who]
                for f in ("personal", "viewers")}
    return of


def names(db: Session, ids: Iterable[int]) -> list[tuple[int, str]]:
    """Die Personen hinter dem Schloss mit Namen – in der gespeicherten Reihenfolge."""
    from . import people
    found = {u.object_id: u for u in db.query(UserProfile).filter(
        UserProfile.object_id.in_(list(ids))).all()}
    return [(i, (people.name(found[i]) if i in found else None) or str(i)) for i in ids]
