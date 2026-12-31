"""►►► **«Gehört» – EINE Stelle** (Produkte, U114): wem ein Stück gehört, das bei uns liegt, und ab welchem Tag. ◄◄◄

Jede Angabe ist eine Zeile in ``piece_owners`` und heisst: **ab diesem Tag und weiter.** An einem Tag gilt die jüngste Zeile, deren
Tag nicht danach liegt; ohne Zeile (oder mit leerem Besitzer) gilt, was abgeleitet ist (``pieces.ours``): gewöhnlich gehört es uns.
So steht im Inventar per 31.12., wem es an jenem Tag gehörte – auch wenn es im Januar wechselt oder jemand den Fehler erst im März
bemerkt. Es ist eine Tatsache und bucht nichts; ist das Jahr schon unterschrieben, fragt das ERP nach (``ask``)."""

from __future__ import annotations

from datetime import date
from typing import Iterable, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import piece as dp
from ..domain.errors import Conflict, Invalid
from ..models import Piece, PieceOwner, UserProfile
from . import objects, sites

#: Ein Abschnitt: ab diesem Tag gehört es diesem (leer = uns).
Span = tuple[date, Optional[int]]


def at(db: Session, piece_ids: Iterable[int], day: Optional[date] = None) -> dict[int, int]:
    """►► **Wem die Stücke an einem Tag gehörten** (ohne Tag: heute) – nur die, die jemand anderem gehörten. ◄◄"""
    ids = list(set(piece_ids))
    if not ids:
        return {}
    rows = db.execute(text("SELECT DISTINCT ON (piece_id) piece_id, owner_object_id FROM piece_owners "
                           "WHERE piece_id = ANY(:ids) AND day <= :day ORDER BY piece_id, id DESC"),
                      {"ids": ids, "day": day or clock.today()}).all()
    return {p: o for p, o in rows if o is not None}


def _spans(rows: Iterable[Span]) -> list[Span]:
    """Aus den Zeilen, die älteste zuerst, die Abschnitte: jede deckt alles ab ihrem Tag zu."""
    out: list[Span] = []
    for day, owner in rows:
        out = [s for s in out if s[0] < day]
        if (out[-1][1] if out else None) != owner:
            out.append((day, owner))
    return out


def _holds(spans: list[Span], day: date) -> Optional[int]:
    return next((o for d, o in reversed(spans) if d <= day), None)


def _rows(db: Session, found: Piece) -> list[Span]:
    return [(r.day, r.owner_object_id) for r in db.query(PieceOwner).filter(PieceOwner.piece_id == found.id).order_by(PieceOwner.id)]


def now(db: Session, found: Piece) -> tuple[Optional[int], Optional[date]]:
    """Wem es heute gehört (leer = uns) und seit wann – der Tag fehlt, solange es immer uns gehörte."""
    spans = _spans(_rows(db, found))
    return (spans[-1][1], spans[-1][0]) if spans else (None, None)


def valid(db: Session, raw: Optional[int], ours: int) -> Optional[int]:
    """Eine Person oder Firma. Die Gesellschaft, bei der das Stück geführt wird (``ours``), heisst dasselbe wie leer: es gehört uns –
    gespeichert wird immer leer, sonst hielte ``at`` das Stück für fremd."""
    if raw is None or raw == ours:
        return None
    if objects.resolve_object_type(db, raw) not in ("user", "organization"):
        raise Invalid(f"«{objects.obj_nr(raw)}» ist keine Person und keine Firma.", field="owner")
    firm = sites.by_object_id(db, raw)
    if firm is not None and firm.is_own:
        raise Invalid(f"«{sites.legal_name(firm)}» ist auch unsere Gesellschaft, geführt wird das Stück aber bei "
                      f"«{sites.legal_name(sites.by_object_id(db, ours))}». Hier steht nur diese oder jemand Fremdes.", field="owner")
    return raw


def write(db: Session, actor: UserProfile, found: Piece, owner: Optional[int], day: Optional[date] = None) -> None:
    """Eine Zeile – beim Eingang, beim Abteilen und beim Ändern."""
    db.add(PieceOwner(piece_id=found.id, owner_object_id=owner, day=day or clock.today(), created_by=actor.id))
    db.flush()


def problem(db: Session, found: Piece) -> Optional[str]:
    """Warum sich «Gehört» an diesem Stück nie setzen lässt – oder ``None``."""
    from . import pieces
    if found.origin == "customer" or not pieces.ours(db, [found])[found.id]:
        return "Das Stück gehört schon einem Kunden."
    line = pieces._root(db, found).voucher_line_id
    if line is not None and pieces.bill_live(db, pieces.line_place(db, line)[0]):
        return "Das Stück ist über eine Lieferantenrechnung gekauft: Es gehört uns."
    return None


def gone(db: Session, found: Piece) -> bool:
    """Verkauft oder verschrottet: dann lässt sich nur noch sagen, wem es **vorher** gehörte."""
    from . import pieces
    return (not pieces.ours(db, [found], sale=True)[found.id]
            or pieces._latest_marks(db, [found.id]).get(found.id) in dp.GONE)


def _allowed(db: Session, found: Piece, owner: Optional[int], since: date) -> None:
    from . import assets
    why = problem(db, found) if owner is not None else None
    if why is not None:
        raise Conflict(why, field="owner")
    if since > clock.today():
        raise Invalid("«Seit» liegt nicht in der Zukunft.", field="since")
    if gone(db, found) and since >= clock.today():
        raise Conflict("Das Stück ist verkauft oder verschrottet. Ändern lässt sich nur, wem es vorher gehörte: mit einem "
                       "früheren Tag bei «Seit».", field="since")
    held = assets.read(db, [found]).get(found.id) if owner is not None else None
    if held is not None and held.rows and (held.end is None or held.end > since):
        raise Conflict("Das Stück steht in unseren Anlagen. Zuerst dort den Abgang eintragen, spätestens an diesem Tag.", field="owner")


def _ask(db: Session, found: Piece, old: list[Span], new: list[Span]) -> Optional[str]:
    """►► **Die Rückfrage**: ändert sich der Besitzer an einem Stichtag, dessen Jahresrechnung unterschrieben ist? ◄◄"""
    from . import year_close
    years = sorted(y for y, (paper, _) in year_close.papers(db, found.company_object_id).items() if paper.state in year_close.FIXED
                   and clock.local_day(found.created_at) <= date(y, 12, 31)
                   and _holds(old, date(y, 12, 31)) != _holds(new, date(y, 12, 31)))
    if not years:
        return None
    return (f"Das Inventar {years[0]} ist unterschrieben und nennt einen anderen Besitzer. Es bleibt, wie es ist. Trotzdem eintragen? "
            "Zählt der Unterschied, die Jahresrechnung neu öffnen oder die Korrektur im laufenden Jahr machen.")


def change(db: Session, actor: UserProfile, found: Piece, raw: Optional[int], since: Optional[date] = None, sure: bool = False) -> None:
    """►►► **«Gehört» ändern** ◄◄◄ – jemand anderem (Teile im Regal, eine Maschine) oder leer = uns, ab ``since`` (ohne: heute, bei
    demselben Besitzer sein bisheriger Tag). Rückt «Seit» beim selben Besitzer nach hinten, gilt davor wieder, wer es vor ihm war."""
    locks.xact(db, locks.PIECE, found.article_object_id)
    owner, rows = valid(db, raw, found.company_object_id), _rows(db, found)
    spans = _spans(rows)
    held, begun = spans[-1][::-1] if spans else (None, None)
    day = since or (begun if owner == held else None) or clock.today()
    if owner == held and day == begun or not spans and owner is None:
        return
    _allowed(db, found, owner, day)
    fresh: list[Span] = [(day, owner)]
    if owner == held and begun is not None and day > begun:
        fresh.insert(0, (begun, spans[-2][1] if len(spans) > 1 else None))
    why = None if sure else _ask(db, found, spans, _spans([*rows, *fresh]))
    if why is not None:
        raise Conflict(why, code="ask", field="sure")
    for start, who in fresh:
        write(db, actor, found, who, start)
