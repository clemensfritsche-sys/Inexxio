"""►►► **Das Journal – die Journalnummer je Gesellschaft, lückenlos** (R5). ◄◄◄

Jedes Geldereignis trägt eine Journalnummer, lückenlos je eigener Gesellschaft. Vergeben wird
sie **nur hier**: die nächste = die höchste + 1, **unter der Sperre des Journals dieser
Gesellschaft** (``core/locks.JOURNAL``, bis zum Ende der Transaktion) – keine Postgres-Sequenz,
denn eine Sequenz vergibt auch Nummern, deren Transaktion scheitert (Lücke). Wer die Sperre hält,
sieht nach ihrem Ende die Nummer des Vorgängers; der eindeutige Index
``uq_money_events_journal`` ist das Netz darunter.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import gates, money
from ..models import MoneyEvent, UserProfile
from . import periods


def next_number(db: Session, company: int) -> int:
    """►► **Die nächste Journalnummer der Gesellschaft** – sperrt das Journal bis zum Ende der
    Transaktion; die Nummer gilt nur, wenn das Geldereignis in derselben Transaktion entsteht. ◄◄"""
    locks.xact(db, locks.JOURNAL, company)
    top = db.query(func.max(MoneyEvent.journal_no)).filter(
        MoneyEvent.company_object_id == company).scalar()
    return int(top or 0) + 1


def event(db: Session, actor: Optional[UserProfile], company: int, kind: str, day: date, **more: Any) -> MoneyEvent:
    """►► **Ein Geldereignis ohne Geldzeilen buchen** (Lohn, Bankbuchung, Kauf des Betriebs) – Nummer unter der Sperre, Periode des
    Tages oder die nächste offene, Tor T13. ◄◄ Seine Beträge stehen anderswo, wo nur der Admin sie sieht."""
    number = next_number(db, company)
    period = periods.booking_period(db, company, day)
    gates.require("T13", periods.closed_until(db, company), period)
    row = MoneyEvent(journal_no=number, company_object_id=company, kind=kind, doc_date=day, tax_point=day, period=period,
                     created_by=actor.id if actor is not None else None, **{"currency": "CHF", **more})
    db.add(row)
    db.flush()
    return row


def offset(db: Session, actor: Optional[UserProfile], row: MoneyEvent, reason: str) -> MoneyEvent:
    """►► **Ein Geldereignis ohne Geldzeilen gegenbuchen** – heute, mit Grund; das Original bleibt. ◄◄"""
    return event(db, actor, row.company_object_id, money.OFFSET, clock.today(), reverses_id=row.id, reason=reason,
                 currency=row.currency, rate=row.rate, rate_source=row.rate_source, rate_date=row.rate_date)
