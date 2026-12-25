"""**Was ist diese Objektnummer, und wie heisst sie?** – für Referenzen.

Eine Referenz zeigt auf eine Objektnummer; gezeigt wird sie als «Typ · Name» mit Nummer.
Gesucht wird über die eine Suche je Art (Personen, Firmen).
Ein Datensatz, der keine eigene Seite hat, ist hier nicht wählbar.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable

from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..core import reading
from ..models import Article, CompanySettings, Document, Order, Piece, Template, UserProfile
from . import lookup, objects, sites
from .objects import obj_nr
from ..domain.words import joined

@dataclass(frozen=True)
class Record:
    object_id: int
    type: str
    name: str

    @property
    def label(self) -> str:
        """«Typ · Name» – ausser der Name beginnt schon mit dem Typ («Auftrag 100000029»)."""
        kind = objects.TYPES.get(self.type)
        word = kind.word if kind else objects.GONE.get(self.type, self.type)
        if not self.name:
            return word
        return self.name if self.name.startswith(word) else joined([word, self.name])


#: Der Name eines vertraulichen Dokuments.
LOCKED = "vertraulich"

def _named(db: Session, ids: set[int], model: type) -> dict[int, str]:
    """Vorlage und Artikel heissen wie ihre jüngste Fassung (``templates.NAME`` · ``articles.NAME``)."""
    from . import articles, templates  # spät: articles → documents → record_labels
    name = templates.NAME if model is Template else articles.NAME
    return {n: v or "" for n, v in db.query(model.object_id, name).filter(model.object_id.in_(ids))}


#: Je Typ: der Name seiner Nummern (eine Abfrage für alle Nummern dieses Typs).
_NAMES: dict[str, Callable[[Session, set[int]], dict[int, str]]] = {
    "user": lambda db, ids: {u.object_id: u.display_name or u.email or "" for u in
                             db.query(UserProfile).filter(UserProfile.object_id.in_(ids))},
    "organization": lambda db, ids: {c.object_id: sites.legal_name(c) or "" for c in
                                     db.query(CompanySettings).filter(CompanySettings.object_id.in_(ids))},
    "document": lambda db, ids: _documents(db, ids),
    "template": lambda db, ids: _named(db, ids, Template),
    "order": lambda db, ids: _orders(db, ids),
    "article": lambda db, ids: _named(db, ids, Article),
    "piece": lambda db, ids: _pieces(db, ids),
}


def document_name(doc: Any) -> str:
    """Wie ein Dokument heisst – für den, der es sehen darf."""
    return joined([doc.art, doc.name])


def _documents(db: Session, ids: set[int]) -> dict[int, str]:
    """Ein vertrauliches Dokument (``access.closed``: Schloss oder privater Teil) nennt hier seinen Namen nicht – ein
    Name erscheint auch dort, wo niemand nach dem Recht fragt (Betrifft, Log)."""
    from . import access
    docs = db.query(Document.id, Document.object_id, Document.art, Document.name, Document.viewers).filter(
        Document.object_id.in_(ids)).all()
    closed = access.closed(db, docs)
    return {d.object_id: LOCKED if d.id in closed else document_name(d) for d in docs}


def _pieces(db: Session, ids: set[int]) -> dict[int, str]:
    """Ein Stück heisst wie die Fassung seines Artikels: «<Artikelnr>-<n> <Name>» (R25) – mit einer Bezeichnung steht sie
    voran."""
    from . import articles  # spät: articles → documents → record_labels
    rows = (db.query(Piece.object_id, Piece.article_object_id, Piece.version_n, articles.NAME, Piece.designation)
            .join(Article, Article.object_id == Piece.article_object_id)
            .filter(Piece.object_id.in_(ids)).all())
    return {p: joined([called, " ".join(x for x in (objects.version_nr(a, n), name or "") if x)])
            for p, a, n, name, called in rows}


def _orders(db: Session, ids: set[int]) -> dict[int, str]:
    """Ein Auftrag heisst wie sein Titel – ohne Titel «für <Person>»."""
    rows = db.query(Order.object_id, Order.title, Order.party_object_id).filter(
        Order.object_id.in_(ids)).all()
    untitled = {p for _, t, p in rows if not t}
    who = {u.object_id: u.display_name or "" for u in
           db.query(UserProfile).filter(UserProfile.object_id.in_(untitled))} if untitled else {}
    return {o: t or (f"für {who[p]}" if who.get(p) else "") for o, t, p in rows}


def labels(db: Session, object_ids: Iterable[int]) -> dict[int, Record]:
    """Name und Typ zu jeder Nummer – der Typ aus der Registry, dann eine Abfrage je
    vorkommendem Typ (nie je Nummer, nie über alle Tabellen)."""
    by_type: dict[str, set[int]] = {}
    for oid, t in objects.types_of(db, object_ids, gone=True).items():
        by_type.setdefault(t, set()).add(oid)
    out: dict[int, Record] = {}
    for t, ids in by_type.items():
        if t in objects.GONE:       # ein früherer Typ: nur sein Wort, seine Tabelle liest niemand
            out.update({oid: Record(oid, t, obj_nr(oid)) for oid in ids})
            continue
        out.update({oid: Record(oid, t, name) for oid, name in _NAMES[t](db, ids).items()})
    return out


def known(db: Session, object_ids: Iterable[int]) -> dict[int, Record]:
    """``labels`` – im Lesedurchgang (``core/reading``) einmal für alle erwarteten Nummern."""
    return reading.each("record", "label", object_ids, lambda ids: labels(db, ids))


SEARCH_LIMIT = 8


def numbers(db: Session, q: str, *, limit: int = SEARCH_LIMIT) -> list[int]:
    """**Ein Datensatz für eine Referenz** – nur die Nummern: Personen und Firmen über ihre
    eine Suche (``people.search`` · ``sites.search``, nur aktive), Aufträge wie im Feed (``orders.listing``), Vorlagen
    und Artikel über Nummer oder Name (``lookup.matches``), Stücke über ``pieces_query``. Benannt wird über ``labels`` – EINE Regel für den Namen.
    Ohne Eingabe nichts: eine Referenz wählt man, man blättert sie nicht durch."""
    from . import articles, templates  # spät: articles → documents → record_labels
    q = (q or "").strip()
    if not q:
        return []
    from . import orders, people
    found = [u.object_id for u in people.search(db, q, limit=limit)]
    found += [c.object_id for c in sites.search(db, q, limit=limit)]
    found += [o.object_id for o in orders.listing(db, q, limit)]
    for model, name in ((Template, templates.NAME), (Article, articles.NAME)):
        found += [n for (n,) in db.query(model.object_id).filter(
            lookup.matches(q, model.object_id, name)).order_by(model.id.desc()).limit(limit)]
    found += [n for (n,) in pieces_query(db, q, Piece.object_id).order_by(Piece.id.desc()).limit(limit)]
    found = list(dict.fromkeys(found))
    exact = [n for n in found if str(n) == lookup.plain(q)]
    return (exact + [n for n in found if n not in exact])[: limit * 3]


def pieces_query(db: Session, q: str, *cols: Any):
    """►► **Welche Stücke meint die Eingabe?** – EINE Treffer-Regel für die Referenzsuche (``numbers``) und die
    Suche der Stücke (``pieces.search``): ein Teil seiner Nummer oder Bezeichnung, der Nummer oder des
    Namens seines Artikels («Halle 2», «Regal», «00249»; Frage 2 a). Verschrottete bleiben hier – ausblenden ist Sache des Zwecks. ◄◄"""
    from . import articles  # spät: articles → documents → record_labels
    return (db.query(*(cols or (Piece,))).join(Article, Article.object_id == Piece.article_object_id)
            .filter(or_(lookup.matches(q, Piece.object_id, articles.NAME, Piece.designation), lookup.matches(q, Article.object_id))))


def named(db: Session, object_ids: list[int]) -> list[Record]:
    """Die Nummern in ihrer Reihenfolge, benannt über ``labels``."""
    found = labels(db, object_ids)
    return [found[n] for n in object_ids if n in found]


def search(db: Session, q: str, *, limit: int = SEARCH_LIMIT) -> list[Record]:
    """``numbers`` benannt – für «welchen Datensatz meinst du?»."""
    return named(db, numbers(db, q, limit=limit))
