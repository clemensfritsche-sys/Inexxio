"""►►► **Das Journal – die Journalnummer je Gesellschaft, lückenlos** (R5). ◄◄◄

Jedes Geldereignis trägt eine Journalnummer, lückenlos je eigener Gesellschaft. Vergeben wird
sie **nur hier**: die nächste = die höchste + 1, **unter der Sperre des Journals dieser
Gesellschaft** (``core/locks.JOURNAL``, bis zum Ende der Transaktion) – keine Postgres-Sequenz,
denn eine Sequenz vergibt auch Nummern, deren Transaktion scheitert (Lücke). Wer die Sperre hält,
sieht nach ihrem Ende die Nummer des Vorgängers; der eindeutige Index
``uq_money_events_journal`` ist das Netz darunter.
"""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..core import locks
from ..models import MoneyEvent


def next_number(db: Session, company: int) -> int:
    """►► **Die nächste Journalnummer der Gesellschaft** – sperrt das Journal bis zum Ende der
    Transaktion; die Nummer gilt nur, wenn das Geldereignis in derselben Transaktion entsteht. ◄◄"""
    locks.xact(db, locks.JOURNAL, company)
    top = db.query(func.max(MoneyEvent.journal_no)).filter(
        MoneyEvent.company_object_id == company).scalar()
    return int(top or 0) + 1
