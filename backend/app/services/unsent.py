"""►►► **Gestellt, aber nicht gesendet** (Runde A, 22.12.2026) – eine Offerte oder Rechnung, die noch niemand bekam. ◄◄◄

«Ohne Mail stellen» gibt dem Papier seine Nummer und lässt es liegen; vorher merkte das niemand – die Frist lief, und die
Mahnung kam trotzdem. Die Aufgabe (Büro) steht **am Papier**: dort «Senden» (eine Mail an die Partei) oder «Von Hand
übergeben» (``handed`` – gedruckt mitgegeben, per Post). Abgeleitet, nichts gespeichert ausser diesem Ereignis: gesendet
ist, was in einer Mail steht, die hinausging (nicht aufgegeben, kein Rückläufer). Von selbst erledigt ist sie, sobald
das Papier niemanden mehr braucht – die Offerte beantwortet, abgelaufen oder abgelöst, die Rechnung beglichen, der Auftrag
storniert.

►► **Nachfragen** (``asks``): ist die geltende, offene Offerte ``ASK_AFTER`` draussen, steht genau eine Aufgabe am
Auftrag – bis zum ersten Anruf oder zur ersten Mail mit der Kundschaft zu dieser Offerte ab diesem Tag. ◄◄"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..core import clock, reading
from ..domain import competences as comp
from ..domain import communication as dc
from ..domain import money, policy
from ..domain.errors import Conflict
from ..models import Cancellation, Document, MoneyEvent, Offer, Order, UserProfile, Voucher
from . import communication, log, offers, reminders, tasks
from . import money as beleg

#: Papiere von vorher bleiben ruhig – sie gingen hinaus, bevor es die Aufgabe gab, oder liegen seit langem.
SINCE = date(2026, 12, 22)
KEY = "money-send:{document}"
#: Die Stelle auf der Seite des Dokuments (``data-todo``).
PART = "senden"
#: Das Ereignis «Von Hand übergeben».
HANDED = "document.handed"

_OUT_SQL = text(f"""
SELECT DISTINCT p.object_id FROM message_parties p JOIN messages m ON m.id = p.message_id
 WHERE p.object_id = ANY(:ids) AND NOT m.inbound AND m.is_active AND m.channel <> ALL(:other)
   AND NOT {communication._FAILED.format(m="m")} AND NOT {communication._BOUNCED.format(m="m")}
UNION SELECT object_id FROM log WHERE event = :handed AND object_id = ANY(:ids)""")


@dataclass(frozen=True)
class Paper:
    """Ein Papier, das noch hinaus muss: seit wann, und an wen (die Partei des Auftrags)."""

    document: int
    since: datetime
    party: int


def _unsent(db: Session, query: Any, paper: Any, only: Optional[int]) -> list[tuple[Document, Voucher, Order]]:
    """Die Papiere der Abfrage, die in keiner Mail hinausgingen und nicht übergeben sind (``only``: genau dieses)."""
    query = (query.join(Document, Document.id == paper).join(Order, Order.id == Voucher.order_id)
             .filter(Document.deleted_at.is_(None), Document.created_at >= tasks.start_of(SINCE),
                     Voucher.id.notin_(db.query(Cancellation.voucher_id))))
    rows = query.filter(Document.object_id == only).all() if only is not None else query.all()
    gone = {i for (i,) in db.execute(_OUT_SQL, {"ids": [d.object_id for d, _, _ in rows], "handed": HANDED,
                                                "other": list(dc.CHANNELS)})} if rows else set()
    left = [r for r in rows if r[0].object_id not in gone]
    reading.expect("voucher", (v.id for _, v, _ in left))
    beleg.expect(o for _, _, o in left)
    return left


def papers(db: Session, only: Optional[int] = None) -> list[Paper]:
    """►► **Was gestellt, aber nie gesendet ist** – EINE Lesart für Aufgabe und Seite des Dokuments: die geltende, offene
    Offerte und jede Rechnung mit Rest (``only``: genau dieses Papier). ◄◄"""
    offered = _unsent(db, db.query(Document, Voucher, Order).select_from(Offer)
                      .join(Voucher, Voucher.id == Offer.voucher_id)
                      .filter(Offer.valid_until >= clock.today()), Offer.document_id, only)
    found = [r for r in offered if offers.standing_of(db, r[1]) == "open"
             and offers.current(db, r[1]).document_id == r[0].id]
    bills = _unsent(db, db.query(Document, Voucher, Order).select_from(MoneyEvent)
                    .join(Voucher, Voucher.id == MoneyEvent.voucher_id)
                    .filter(MoneyEvent.kind.in_(list(money.INVOICE_KINDS)), Voucher.direction == "in"),
                    MoneyEvent.document_id, only)
    states = reminders.states(db, list({v.id: v for _, v, _ in bills}.values())) if bills else {}
    due = {s.event.document_id for rows in states.values() for s in rows if s.open > money.TOLERANCE}
    return [Paper(d.object_id, d.created_at, o.party_object_id) for d, _, o in [*found, *(r for r in bills if r[0].id in due)]]


def of(db: Session, doc: Document) -> Optional[Paper]:
    """Muss dieses Dokument noch hinaus? – ``None``: nein (oder es ist kein Papier des Geldes)."""
    return next(iter(papers(db, doc.object_id)), None)


def hand_over(db: Session, actor: UserProfile, doc: Document) -> None:
    """►► **«Von Hand übergeben»** – gedruckt mitgegeben oder per Post: wer es stellt, darf es sagen. ◄◄"""
    policy.require(actor, "money.issue")
    if of(db, doc) is None:
        raise Conflict("Dieses Papier wartet nicht mehr aufs Senden.", code="sent")
    log.event(db, HANDED, doc.object_id, {"day": clock.today().isoformat()})


# ---------------------------------------------------------------------------
# Nachfragen
# ---------------------------------------------------------------------------

#: So lange nach dem ersten Versand ist eine offene Offerte nachzufragen – Kalendertage in Europe/Zurich.
ASK_AFTER = timedelta(days=10)
ASK_KEY = "offer-ask:{document}"

#: Eine Mail oder ein Anruf (``m``), der stattfand: Zeitpunkt erreicht, nicht wartend, gescheitert oder zurückgekommen.
_REACHED = ("m.is_active AND m.at <= :now AND m.channel <> ALL(:inside) AND NOT m.outgoing "
            f"AND NOT {communication._FAILED.format(m='m')} AND NOT {communication._BOUNCED.format(m='m')}")

#: Womit die Offerten hinausgingen – je Mail Zeitpunkt, Anliegen und wer von aussen im «An» stand; oder von Hand.
_SENT_SQL = text(f"""
SELECT p.object_id, m.at, m.topic, ARRAY(
         SELECT t.object_id FROM message_parties t JOIN user_profiles u ON u.object_id = t.object_id
          WHERE t.message_id = m.id AND t.role = 'to' AND u.role <> ALL(:staff))
  FROM message_parties p JOIN messages m ON m.id = p.message_id
 WHERE p.object_id = ANY(:ids) AND NOT m.inbound AND m.channel <> 'phone' AND {_REACHED}
UNION ALL SELECT object_id, at, '', NULL FROM log WHERE event = :handed AND object_id = ANY(:ids)""")

#: Welche Offerten seit ihrem Tag (``due``) einen Kontakt hatten: jemand der Kundschaft ist beteiligt, UND die Nachricht
#: trägt den Auftrag, das Papier oder das Anliegen der Offerten-Mail.
_TOUCHED_SQL = text(f"""
SELECT DISTINCT o.doc
  FROM jsonb_to_recordset(CAST(:offers AS jsonb))
       AS o(doc bigint, ord bigint, due timestamptz, people bigint[], topics text[])
  CROSS JOIN LATERAL (
       SELECT p.message_id AS id FROM message_parties p WHERE p.object_id IN (o.ord, o.doc)
       UNION SELECT t.id FROM messages t WHERE t.topic = ANY(o.topics) AND t.at >= o.due) c
  JOIN messages m ON m.id = c.id
 WHERE m.at >= o.due AND {_REACHED}
   AND (m.sender_object_id = ANY(o.people) OR EXISTS (
        SELECT 1 FROM message_parties x WHERE x.message_id = m.id AND x.object_id = ANY(o.people)))""")


@dataclass(frozen=True)
class Ask:
    """Eine Offerte, zu der nachzufragen ist: ihr Papier, der Auftrag, seit wann."""

    document: int
    order: int
    since: datetime


def _due(db: Session, rows: list[tuple[Document, Order]], params: dict[str, Any]) -> list[dict[str, Any]]:
    """Welche dieser Offerten lange genug draussen sind – mit ihrem Tag, der Kundschaft und den Anliegen."""
    sent: dict[int, list[Any]] = {}
    for doc, at, topic, people in db.execute(_SENT_SQL, {**params, "ids": [d.object_id for d, _ in rows], "handed": HANDED,
                                                         "staff": list(policy.STAFF_ROLES)}):
        sent.setdefault(doc, []).append((at, topic, people or []))
    found = []
    for d, o in rows:
        mails = sent.get(d.object_id)
        day = clock.local_day(min(at for at, _, _ in mails)) + ASK_AFTER if mails else None
        if day is not None and day <= clock.today():
            found.append({"doc": d.object_id, "ord": o.object_id, "due": tasks.start_of(day).isoformat(),
                          "people": sorted({o.party_object_id, *(i for _, _, p in mails for i in p)}),
                          "topics": sorted({t for _, t, _ in mails if t})})
    return found


def asks(db: Session, only: Optional[int] = None) -> list[Ask]:
    """►► **Zu welchen Offerten jetzt nachzufragen ist** – EINE Lesart für die Aufgabe und den Knopf an der Offerte
    (``only``: genau dieses Papier). ◄◄ Zwei Abfragen für alle Offerten; ein Kontakt vor dem Tag zählt nicht – sonst
    löschte ein «Danke, erhalten» das Nachfragen für immer."""
    query = (db.query(Document, Voucher, Order).select_from(Offer).join(Voucher, Voucher.id == Offer.voucher_id)
             .join(Document, Document.id == Offer.document_id).join(Order, Order.id == Voucher.order_id)
             .filter(Offer.valid_until >= clock.today(), Document.deleted_at.is_(None)))
    rows = {d.object_id: (d, v, o) for d, v, o in (query.filter(Document.object_id == only) if only is not None else query)}
    params = {"now": clock.utcnow(), "inside": [k for k, c in dc.CHANNELS.items() if not c.outside]}
    due = _due(db, [(d, o) for d, _, o in rows.values()], params) if rows else []
    gone = {i for (i,) in db.execute(_TOUCHED_SQL, {**params, "offers": json.dumps(due)})} if due else set()
    left = [(x, *rows[x["doc"]]) for x in due if x["doc"] not in gone]
    reading.expect("voucher", (v.id for _, _, v, _ in left))
    beleg.expect(o for _, _, _, o in left)
    return [Ask(x["doc"], x["ord"], datetime.fromisoformat(x["due"])) for x, d, v, _ in left
            if offers.standing_of(db, v) == "open" and offers.current(db, v).document_id == d.id]


def _tasks(db: Session) -> list[tasks.Task]:
    return [*(tasks.Task(key=KEY.format(document=p.document), object_id=p.document, part=PART, competence=comp.BUERO,
                         since=p.since) for p in papers(db)),
            *(tasks.Task(key=ASK_KEY.format(document=a.document), object_id=a.order, part=offers.PART,
                         competence=comp.BUERO, since=a.since) for a in asks(db))]


tasks.source(lambda db, staff, now: _tasks(db))
