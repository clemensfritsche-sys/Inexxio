"""**Was ist diese Objektnummer, und wie heisst sie?** – für Referenzen.

Eine Referenz zeigt auf eine Objektnummer; gezeigt wird sie als «Typ · Name» mit Nummer.
Gesucht wird mit derselben Bedingung wie überall (``lookup.matches``: Nummer ODER Name).
Ein Datensatz, der keine eigene Seite hat, ist hier nicht wählbar.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable

from sqlalchemy.orm import Session

from ..models import Article, CompanySettings, Document, Instance, Order, UserProfile
from . import lookup, objects, sites
from .objects import obj_nr

@dataclass(frozen=True)
class Record:
    object_id: int
    type: str
    name: str

    @property
    def label(self) -> str:
        """«Typ · Name» – ausser der Name beginnt schon mit dem Typ («Auftrag 100000029»)."""
        kind = objects.TYPES.get(self.type)
        word = kind.word if kind else self.type
        if not self.name:
            return word
        return self.name if self.name.startswith(word) else f"{word} · {self.name}"


def _articles(db: Session, ids: Iterable[int]) -> dict[int, str]:
    rows = db.query(Article.id, Article.name).filter(Article.id.in_(set(ids))).all()
    return {i: n for i, n in rows}


def _instance_names(db: Session, ids: set[int]) -> dict[int, str]:
    insts = db.query(Instance.object_id, Instance.article_id).filter(Instance.object_id.in_(ids)).all()
    names = _articles(db, (a for _, a in insts))
    return {oid: names.get(aid) or "" for oid, aid in insts}


#: Der Name eines Dokuments hinter dem Schloss.
LOCKED = "vertraulich"

#: Je Typ: der Name seiner Nummern (eine Abfrage für alle Nummern dieses Typs).
_NAMES: dict[str, Callable[[Session, set[int]], dict[int, str]]] = {
    "user": lambda db, ids: {u.object_id: u.display_name or u.email or "" for u in
                             db.query(UserProfile).filter(UserProfile.object_id.in_(ids))},
    "organization": lambda db, ids: {c.object_id: sites.legal_name(c) or "" for c in
                                     db.query(CompanySettings).filter(CompanySettings.object_id.in_(ids))},
    "order": lambda db, ids: {o.object_id: o.name or obj_nr(o.object_id) for o in
                              db.query(Order).filter(Order.object_id.in_(ids))},
    "article": lambda db, ids: {a: n or "" for a, n in
                                db.query(Article.object_id, Article.name).filter(Article.object_id.in_(ids))},
    "instance": _instance_names,
    # Ein Dokument mit Schloss (``services/viewers``) nennt hier seinen Namen nicht – ein Name
    # erscheint auch dort, wo niemand nach dem Schloss fragt (Betrifft, Log).
    "document": lambda db, ids: {d: LOCKED if v is not None else f"{art} · {name}"
                                 for d, art, name, v in
                                 db.query(Document.object_id, Document.art, Document.name,
                                          Document.viewers)
                                 .filter(Document.object_id.in_(ids))},
}


def labels(db: Session, object_ids: Iterable[int]) -> dict[int, Record]:
    """Name und Typ zu jeder Nummer – der Typ aus der Registry, dann eine Abfrage je
    vorkommendem Typ (nie je Nummer, nie über alle Tabellen)."""
    by_type: dict[str, set[int]] = {}
    for oid, t in objects.types_of(db, object_ids).items():
        by_type.setdefault(t, set()).add(oid)
    out: dict[int, Record] = {}
    for t, ids in by_type.items():
        out.update({oid: Record(oid, t, name) for oid, name in _NAMES[t](db, ids).items()})
    return out


SEARCH_LIMIT = 8


def numbers(db: Session, q: str, *, limit: int = SEARCH_LIMIT) -> list[int]:
    """**Ein Datensatz für eine Referenz** – nur die Nummern: Personen und Firmen über ihre
    eine Suche (``people.search`` · ``sites.search``, nur aktive), dazu Artikel, Aufträge,
    Instanzen (``lookup.matches``). Benannt wird über ``labels`` – EINE Regel für den Namen.
    Ohne Eingabe nichts: eine Referenz wählt man, man blättert sie nicht durch."""
    q = (q or "").strip()
    if not q:
        return []
    from . import people
    found = [u.object_id for u in people.search(db, q, limit=limit)]
    found += [c.object_id for c in sites.search(db, q, limit=limit)]
    found += [o for (o,) in db.query(Order.object_id).filter(
        lookup.matches(q, Order.object_id)).limit(limit)]
    found += [a for (a,) in db.query(Article.object_id).filter(
        Article.object_id.isnot(None), lookup.matches(q, Article.object_id, Article.name))
        .limit(limit)]
    found += [i for (i,) in db.query(Instance.object_id)
              .join(Article, Article.id == Instance.article_id)
              .filter(lookup.matches(q, Instance.object_id, Article.name)).limit(limit)]
    found = list(dict.fromkeys(found))
    exact = [n for n in found if str(n) == q]
    return (exact + [n for n in found if n not in exact])[: limit * 2]


def named(db: Session, object_ids: list[int]) -> list[Record]:
    """Die Nummern in ihrer Reihenfolge, benannt über ``labels``."""
    found = labels(db, object_ids)
    return [found[n] for n in object_ids if n in found]


def search(db: Session, q: str, *, limit: int = SEARCH_LIMIT) -> list[Record]:
    """``numbers`` benannt – für «welchen Datensatz meinst du?»."""
    return named(db, numbers(db, q, limit=limit))
