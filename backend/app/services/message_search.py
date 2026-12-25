"""►►► **In Nachrichten und Notizen suchen – nach Wörtern, ohne KI.** ◄◄◄

Die Suche des Feeds findet Datensätze über Nummer und Name; was jemand **notiert oder geschrieben** hat, findet
diese hier: Betreff und Text, alle Wörter müssen vorkommen. Je Datensatz die neueste Fundstelle, dazu der
Ausschnitt. Es gilt, was im Verlauf gilt: das Schloss der Nachricht (``services/viewers``), die Sicht auf den
Datensatz (``history.assert_visible``), und nie ein Link, der für die Kundschaft handelt (``door_links``).
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..domain import communication as dc, door_links
from ..domain.errors import Rejected
from ..models import UserProfile
from ..schemas.communication import MessageHit
from . import viewers as lock

#: Kürzere Eingaben suchen nicht – sie träfen fast alles.
MIN = 3
#: So viele Fundstellen höchstens; gelesen wird etwas mehr, weil je Datensatz nur eine zählt.
LIMIT = 8
_READ = 60
#: So viel Text steht um das Wort herum.
_BEFORE, _AFTER = 30, 90

#: Der Datensatz einer Fundstelle: eine Notiz und alles mit «Betrifft» steht dort; was hereinkam, bei der
#: Absenderin; was hinausging, bei der ersten Empfängerin.
_FIND = """
SELECT m.id, m.at, m.subject, m.body, m.channel, m.inbound, m.sender_object_id, m.personal, m.viewers,
       (SELECT p.object_id FROM message_parties p WHERE p.message_id = m.id AND p.role = 'about'
         ORDER BY p.id LIMIT 1) AS about,
       (SELECT p.object_id FROM message_parties p WHERE p.message_id = m.id AND p.role = 'to'
         ORDER BY p.id LIMIT 1) AS recipient
  FROM messages m
 WHERE m.is_active AND (m.group_id IS NULL OR m.group_id = m.id) AND {lock}
   AND concat_ws(' ', m.subject, m.body) ILIKE ALL(:words)
 ORDER BY m.at DESC, m.id DESC LIMIT :n"""


def _like(word: str) -> str:
    for c in ("\\", "%", "_"):
        word = word.replace(c, "\\" + c)
    return f"%{word}%"


def _place(r: Any) -> Optional[int]:
    if r.channel == dc.NOTE:
        return r.about or r.sender_object_id
    return r.sender_object_id if r.inbound else r.recipient or r.about or r.sender_object_id


def snippet(body: str, words: list[str]) -> str:
    """Ein Ausschnitt um das erste gefundene Wort – ohne Treffer im Text (nur im Betreff) sein Anfang."""
    line = " ".join(body.split())
    low = line.lower()
    found = [i for i in (low.find(w.lower()) for w in words) if i >= 0]
    start = max(0, min(found) - _BEFORE) if found else 0
    end = start + _BEFORE + _AFTER
    return ("… " if start else "") + line[start:end].strip() + (" …" if end < len(line) else "")


def search(db: Session, q: str, viewer: UserProfile) -> list[MessageHit]:
    """►► **Die neuesten Fundstellen**, je Datensatz eine – nur, was ``viewer`` im Verlauf auch sähe. ◄◄"""
    from . import history, record_labels
    words = (q or "").split()
    if len("".join(words)) < MIN:
        return []
    cond, extra = lock.sql(viewer, "m")
    rows = db.execute(text(_FIND.format(lock=cond)),
                      {"words": [_like(w) for w in words], "n": _READ, **extra}).all()
    first: dict[int, Any] = {}
    for r in rows:
        place = _place(r)
        # Das Wort muss auch im gezeigten Text stehen: in einem Link, der verschwindet, zählt es nicht.
        shown = f"{r.subject or ''} {door_links.strip(r.body)}".lower()
        if place and place not in first and all(w.lower() in shown for w in words):
            first[place] = r
    labels = record_labels.labels(db, first)
    sign = lock.signs(db, first.values())
    out: list[MessageHit] = []
    for place, r in first.items():
        if place not in labels:
            continue
        try:
            history.assert_visible(db, place, viewer)
        except Rejected:
            continue
        out.append(MessageHit(message_id=r.id, object_id=place, type=labels[place].type, name=labels[place].name,
                              at=r.at, subject=r.subject, **sign(r),
                              snippet=snippet(door_links.strip(r.body), words)))
        if len(out) == LIMIT:
            break
    return out
