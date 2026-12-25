"""►►► **Die Fassung – EINE Stelle** (Zielbild Fassung 9: R3, R19, R21, R23; Bauplan E2). ◄◄◄

Eine Fassung «<Nummer>-<n>» friert den Inhalt **und den Namen** eines Dings ein (die Vorlage und – seit E8 – der
Artikel). ``n`` beginnt bei 1 und ist lückenlos je Ding: vergeben unter der Sperre
``locks.VERSION`` je Ding (R3), eindeutig in der Datenbank. Eine freigegebene Fassung ändert sich
nie – die Tabelle ist append-only (``domain/log.APPEND_ONLY``, R19); ändern heisst: die nächste
Fassung freigeben.

Freigeben darf, wer die Fähigkeit «Konstruieren» hat, und der Admin (R23, ``policy``
«version.release»); es braucht einen Grund und keine Lücke (Tor T1, ``template.release_problem``).
"""

from __future__ import annotations

from typing import Any, Callable, Optional

from sqlalchemy.orm import Session

from ..core import locks, reading
from ..domain import policy, template
from ..models import UserProfile, Version, VersionConfirmation


def of(db: Session, thing_object_id: int) -> list[Version]:
    """Die Fassungen eines Dings, die erste zuerst."""
    return list(reading.one("thing", "versions", thing_object_id, lambda ids: reading.grouped(
        db.query(Version).filter(Version.thing_object_id.in_(ids)).order_by(Version.n), "thing_object_id")) or [])


def latest(db: Session, thing_object_id: int) -> Optional[Version]:
    """Die jüngste Fassung eines Dings – oder ``None``, solange keine freigegeben ist."""
    return next(reversed(of(db, thing_object_id)), None)


def confirmations(db: Session, thing_object_id: int) -> dict[int, VersionConfirmation]:
    """Die Bestätigungen der zweiten Person (T9) an einem Ding, je Fassung (``versions.id``)."""
    def many(ids: list[int]) -> dict[int, dict[int, VersionConfirmation]]:
        out: dict[int, dict[int, VersionConfirmation]] = {}
        for nr, c in db.query(Version.thing_object_id, VersionConfirmation).join(
                Version, Version.id == VersionConfirmation.version_id).filter(Version.thing_object_id.in_(ids)):
            out.setdefault(nr, {})[c.version_id] = c
        return out
    return reading.one("thing", "confirmations", thing_object_id, many) or {}


def by_n(db: Session, thing_object_id: int, n: int) -> Optional[Version]:
    """Genau die Fassung ``n`` eines Dings – oder ``None``."""
    return (db.query(Version).filter(Version.thing_object_id == thing_object_id, Version.n == n)
            .one_or_none())


def append(db: Session, actor: UserProfile, thing_object_id: int, name: str, reason: Any,
           build: Callable[[Optional[Version]], dict[str, Any]]) -> Version:
    """►► **Die nächste Fassung eines Dings anlegen – EINE Stelle für Vorlage und Artikel** (R3, R19, R23). ◄◄ Recht,
    dann die Sperre je Ding; ``build(jüngste)`` prüft unter der Sperre (Form, Tore, «nichts geändert») und gibt den
    Inhalt. ``n`` = die jüngste + 1, lückenlos. Speichert mit ``flush``, nie ``commit``."""
    policy.require(actor, "version.release")
    locks.xact(db, locks.VERSION, thing_object_id)
    last = latest(db, thing_object_id)
    content = build(last)
    version = Version(thing_object_id=thing_object_id, n=(last.n if last is not None else 0) + 1, name=name,
                      content=content, reason=str(reason or "").strip(), released_by=actor.id)
    db.add(version)
    db.flush()
    return version


def cleaned(content: Any) -> dict[str, Any]:
    """Der Inhalt einer alten Fassung in der heutigen Form (``template.clean``: eine Fassung vor E11 hat keine
    Prüfpunkte, die heutige Form trägt ``checks: []``) – nur zum Vergleichen; lässt er sich nicht mehr lesen, wie
    er ist."""
    from ..domain.errors import Invalid
    try:
        return template.clean(dict(content or {}))
    except Invalid:
        return dict(content or {})


def release(db: Session, actor: UserProfile, thing_object_id: int, content: Any,
            reason: Any, name: str) -> Version:
    """►► **Eine Fassung einer Vorlage freigeben** – Recht (R23), Form (``template.clean``), Tor T1 (R21), nie ohne
    Änderung gegenüber der jüngsten (``template.assert_changed``), dann die nächste Nummer je Ding unter
    Sperre (R3); ``name`` ist der Name, den das Ding mit dieser Fassung trägt. ◄◄"""
    policy.require(actor, "version.release")
    from . import step_documents, uses
    clean = template.clean(content)
    template.assert_release(clean, reason)
    uses.assert_release(db, clean)
    step_documents.assert_release(db, actor, clean)

    def build(last: Optional[Version]) -> dict[str, Any]:
        if last is not None:
            template.assert_changed(clean, name, cleaned(last.content), last.name, last.n)
        return clean
    version = append(db, actor, thing_object_id, name, reason, build)
    step_documents.bind(db, clean, thing_object_id)
    return version
