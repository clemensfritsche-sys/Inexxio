"""►►► **Die Perioden – «abgeschlossen bis» je Gesellschaft** (R66, Tor T13). ◄◄◄

* ``closed_until`` – bis wann die Bücher einer Gesellschaft zu sind (die jüngste Zeile von
  ``periods``, append-only; ohne Zeile: nichts zu).
* ``close`` – schliessen, **nur vorwärts** (eine Periode öffnet sich nie wieder), nur der Admin,
  immer bis zum Ende eines Monats. Unter der Sperre des Journals – nie entsteht gleichzeitig ein
  Geldereignis in dem Monat, der eben schliesst.
* ``booking_period`` – die Buchungsperiode eines Geldereignisses: der Monat des Belegdatums, oder,
  ist er zu, der nächste offene Monat (R66: das Belegdatum bleibt).
* **Tor T13** (``domain/money.period_problem``): in einer abgeschlossenen Periode entsteht nichts mehr.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import policy, vat_return
from ..domain.errors import Conflict
from ..models import Period, UserProfile
from . import sites


def closed_until(db: Session, company: int) -> Optional[date]:
    """Bis wann die Gesellschaft abgeschlossen ist – ``None``: nichts ist zu."""
    return db.query(func.max(Period.closed_until)).filter(
        Period.company_object_id == company).scalar()


def booking_period(db: Session, company: int, doc_date: date, *, taxed: bool = False) -> date:
    """►► **Die Buchungsperiode**: der Monat des Belegdatums – ist er zu, der nächste offene. Mit ``taxed`` (es steckt
    geschuldete MWST darin) frühestens der erste Monat der Steuerpflicht: die Steuer einer Vorauszahlung von vorher
    stünde sonst in keiner Abrechnung; der Beleg behält sein Datum. ◄◄"""
    closed = closed_until(db, company)
    period = clock.month_of(doc_date)
    if taxed:
        period = max(period, vat_return.LIABLE_FROM)
    if closed is not None and period <= closed:
        period = clock.next_month(closed)
    return period


def close_problem(closed: Optional[date], until: date,
                  today: Optional[date] = None) -> Optional[str]:
    """Warum sich nicht bis ``until`` schliessen lässt – oder ``None``. Höchstens bis zum Ende
    des laufenden Monats: weil eine Periode sich nie wieder öffnet, sperrte ein Tippfehler
    («2036») sonst die Bücher für Jahre."""
    if clock.next_month(until) - timedelta(days=1) != until:
        return f"Geschlossen wird bis zum Ende eines Monats – nicht bis {until:%d.%m.%Y}."
    limit = clock.next_month(today or clock.today()) - timedelta(days=1)
    if until > limit:
        return (f"Geschlossen wird höchstens bis zum Ende des laufenden Monats "
                f"({limit:%d.%m.%Y}) – nicht bis {until:%d.%m.%Y}.")
    if closed is not None and until <= closed:
        return (f"Abgeschlossen ist schon bis {closed:%d.%m.%Y} – eine Periode öffnet sich nie "
                f"wieder, geschlossen wird nur vorwärts.")
    return None


def close(db: Session, actor: UserProfile, company: int, until: date, *, bank: bool = True) -> Period:
    """►► **Bis ``until`` abschliessen** – nur vorwärts, nur der Admin, nur eine eigene
    Gesellschaft. ◄◄ Zuerst muss die Bank stimmen (Buchhaltung 2b: jeder Auszug da, jede Zeile erklärt) – ausser die
    MWST schliesst (``bank=False``): deren Frist wartet nicht auf eine Bankzeile; was fehlt, steht dort als Hinweis."""
    policy.require(actor, "money.period")
    sites.require_own(db, company)
    locks.xact(db, locks.JOURNAL, company)
    problem = close_problem(closed_until(db, company), until)
    if problem:
        raise Conflict(problem, field="until")
    from . import assets, bank_explain
    problem = bank_explain.close_problem(db, company, until) if bank else None
    if problem:
        raise Conflict(problem, code="bank", field="until")
    assets.book(db, actor, company, until)            # die Abschreibung gehört in den Monat, der jetzt schliesst
    row = Period(company_object_id=company, closed_until=until, created_by=actor.id)
    db.add(row)
    db.flush()
    return row
