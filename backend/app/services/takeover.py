"""►►► **Der Kauf des Betriebs** (Buchhaltung 2b, C7) – einmal je Gesellschaft: Preis, Aufteilung, Vertrag. ◄◄◄

Erfasst am Tag der Übergabe, ob bezahlt oder nicht: was davon bezahlt ist, sagen die Bankzeilen «Kaufpreis des Betriebs». Nur für
den Kauf im Meldeverfahren (ohne MWST). Falsch erfasst: zurücknehmen mit Grund (Gegenbuchung), dann neu – das Original bleibt.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..core import clock
from ..domain import bank_words as bw
from ..domain import money, policy
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import Document, MoneyEvent, Takeover, UserProfile
from . import access, bank, expenses, journal, objects, sites


def current(db: Session, company: int) -> Optional[Takeover]:
    """Der geltende Kauf – kein gegengebuchter."""
    gone = db.query(MoneyEvent.reverses_id).filter(MoneyEvent.reverses_id.isnot(None))
    return db.query(Takeover).filter(Takeover.company_object_id == company, Takeover.money_event_id.notin_(gone)).order_by(
        Takeover.id.desc()).first()


def view(db: Session, company: int) -> Optional[dict[str, Any]]:
    row = current(db, company)
    if row is None:
        return None
    event = db.get(MoneyEvent, row.money_event_id)
    return {"day": event.doc_date, "journal_no": event.journal_no, "seller": row.seller, "price": row.price,
            "document": db.get(Document, event.document_id).object_id,
            "parts": [{"key": k, "word": w, "amount": getattr(row, k) * sign}
                      for k, (w, sign) in bw.TAKEOVER_PARTS.items() if getattr(row, k)]}


def enter(db: Session, actor: UserProfile, object_id: int, *, day: date, seller: str, price: Decimal,
          parts: dict[str, Decimal], document: int) -> Takeover:
    """►►► **Den Kauf erfassen** – die Teile ergeben auf den Rappen den Preis, der Vertrag ist der Beleg. ◄◄◄"""
    policy.require(actor, "bank")
    company = sites.require_own(db, object_id).object_id
    bank.lock(db, company)
    if current(db, company) is not None:
        raise Conflict("Der Kauf des Betriebs ist schon erfasst – zuerst zurücknehmen.", code="duplicate")
    if day > clock.today():
        raise Invalid(f"Der {clock.day(day)} liegt in der Zukunft.", field="day")
    if not seller.strip():
        raise Invalid("Von wem ist der Betrieb gekauft?", field="seller")
    bw.assert_takeover(price, parts)
    doc = paper(db, actor, document)
    if expenses.booked_event(db, doc) is not None:
        raise Conflict(f"Das Dokument {objects.obj_nr(doc.object_id)} ist schon der Beleg einer anderen Buchung.",
                       code="duplicate", field="document")
    before = db.query(func.max(MoneyEvent.booking_no)).filter(MoneyEvent.document_id == doc.id).scalar() or 0
    event = journal.event(db, actor, company, money.TAKEOVER, day, document_id=doc.id, booking_no=before + 1)
    row = Takeover(company_object_id=company, money_event_id=event.id, seller=seller.strip(), price=price, created_by=actor.id,
                   **parts)
    db.add(row)
    db.flush()
    return row


def paper(db: Session, actor: UserProfile, nr: int) -> Document:
    """Ein abgelegtes Dokument als Beleg – eines, das die Person sehen darf."""
    doc = access.visible(db.query(Document).filter(Document.object_id == nr, Document.deleted_at.is_(None)), actor).first()
    if doc is None:
        raise Invalid(f"Das Dokument {objects.obj_nr(nr)} gibt es nicht.", field="document")
    return doc


def undo(db: Session, actor: UserProfile, object_id: int, reason: str) -> None:
    """Zurücknehmen mit Grund – danach lässt sich der Kauf neu erfassen."""
    policy.require(actor, "bank")
    company = sites.require_own(db, object_id).object_id
    bank.lock(db, company)
    row = current(db, company)
    if row is None:
        raise NotFound("Es ist kein Kauf des Betriebs erfasst.")
    if not (reason or "").strip():
        raise Invalid("Warum? Der Grund gehört dazu.", field="reason")
    journal.offset(db, actor, db.get(MoneyEvent, row.money_event_id), reason.strip())
