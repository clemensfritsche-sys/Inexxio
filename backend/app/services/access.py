"""►►► **Wer was sieht – EINE Regel, zwei Funktionen.** ◄◄◄

``may`` prüft ein einzelnes Dokument, ``visible`` filtert eine Abfrage. Seiten, Suche,
Downloads, Links und die KI fragen nur diese beiden; niemand entscheidet selbst. Was nicht
erlaubt ist, ist verboten.

**Regel 9: Wer die Referenz sehen darf, sieht das Dokument** – und, trägt es ein **Schloss**
(``services/viewers``), nur wer darin steht (und der Admin). Ein Arztzeugnis hängt am Nachweis einer Absenz (``time:<id>``); die
Zeiterfassung sehen nur die Person selbst und der Admin (``time_book.may_see``) – also
auch das Zeugnis. Hat ein Dokument mehrere Referenzen, muss man alle sehen dürfen. Ohne
Referenz sieht es das ganze Personal.

Die KI fragt mit dem Akteur, für den sie arbeitet – sie sieht nie mehr als er.
"""

from __future__ import annotations

import re

from sqlalchemy import and_, any_, exists, func, literal, not_, or_
from sqlalchemy.orm import Query, aliased

from ..domain import documents as dd
from ..models import Document, DocumentRef, UserProfile
from ..domain import policy
from . import viewers as lock


#: ►►► **Die privaten Teile.** Eine Referenz an einem solchen Teil sieht nur die Person, an der
#: sie hängt, und der Admin (``policy`` «private»). Ein Teil, der hier nicht steht, gehört zu
#: einem Datensatz, den jedes Personal sieht. ◄◄◄
PRIVATE = frozenset(dd.PRIVATE_PARTS)
_SIGNED = re.compile(dd.SIGNED_PART)


def _by_name(part: str, viewer: UserProfile, viewers: list[int] | None) -> bool:
    """Der Zahlungsauftrag der Löhne (``dd.SIGNED_PART``) – für die Person, die in seinem Schloss steht."""
    return viewer.object_id in (viewers or ()) and _SIGNED.match(part or "") is not None


def may(viewer: UserProfile | None, refs: list[DocumentRef], *,
        viewers: list[int] | None) -> bool:
    """Darf ``viewer`` ein Dokument mit diesen (aktiven) Referenzen und diesem Schloss sehen?"""
    if not policy.is_staff(viewer) or not lock.sees(viewer, viewers):
        return False
    for ref in refs:
        if (dd.part_kind(ref.part) in PRIVATE and not policy.may(viewer, "private", ref.object_id)
                and not _by_name(ref.part, viewer, viewers)):
            return False
    return True


def visible(query: Query, viewer: UserProfile | None) -> Query:
    """Dieselbe Regel als Filter einer Abfrage auf ``Document`` – in der Datenbank, nicht
    nachträglich: eine Liste zeigt nie, was ``may`` verbieten würde."""
    if not policy.is_staff(viewer):
        return query.filter(False)
    query = query.filter(lock.where(Document.viewers, viewer))
    if policy.is_admin(viewer):
        return query
    ref = aliased(DocumentRef)
    forbidden = exists().where(and_(
        ref.document_id == Document.id,
        ref.is_active.is_(True),
        or_(*[ref.part.like(f"{kind}:%") for kind in PRIVATE]),
        ref.object_id != (viewer.object_id or 0),
        not_(and_(ref.part.op("~")(dd.SIGNED_PART),
                  func.coalesce(literal(viewer.object_id or 0) == any_(Document.viewers), False))),
    )).correlate(Document)
    return query.filter(~forbidden)
