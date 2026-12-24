"""►►► **Monate festschreiben – EINE Stelle** (Buchhaltung 3b). ◄◄◄

**Festschreiben** (``post_due``): Monat für Monat ohne Lücke werden die Buchungen gespeichert (``ledger_posts``, append-only), je Monat
eine Prüfsumme über seine Buchungen und den Monat davor. Es geschieht mit «Abschliessen» und mit der Freigabe der MWST; was fehlt,
hält es an und steht als Satz da – **das Abschliessen und die MWST hält es nie auf**. Danach ändert kein Code und keine Eingabe den
Monat mehr: was später dazukommt, steht im nächsten.

Nach welchem Kontenplan gebucht ist, sagt seine Prüfsumme am Monat (``ledger_plan.checksum``); der Plan selbst steht im Log, sobald
der erste Monat nach ihm festgeschrieben ist (GeBüV Art. 4). Eine Unterschrift braucht er nicht (Inhaber 22.12.2026, ``docs/attic.md``).

Nur der Admin (``policy`` «costs»).
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from decimal import Decimal
from typing import Iterable, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..core import clock, locks, report
from ..domain import accounts as ac
from ..domain import currency as cur
from ..domain import errors, policy
from ..domain import ledger as lg
from ..domain import ledger_plan as plan
from ..domain.errors import Conflict
from ..models import BankAccount, BankLine, CompanySettings, LedgerClosing, LedgerPost, MoneyEvent, Period, UserProfile
from . import assets, bank, bank_explain, log, periods, sites, takeover, tasks
from .ledger import About, Book

POSTED, PLAN = "books.posted", "books.plan"


# ---------------------------------------------------------------------------
# Festschreiben
# ---------------------------------------------------------------------------

def end_of(month: date) -> date:
    return clock.next_month(month) - timedelta(days=1)


def due(book: Book) -> list[date]:
    """Die abgeschlossenen Monate, die noch nicht festgeschrieben sind – ab dem ersten mit einer Buchung, ohne Lücke."""
    start = clock.next_month(book.last) if book.last else min((p.period for p in book.derived), default=None)
    out = []
    while start is not None and book.closed is not None and end_of(start) <= book.closed:
        out.append(start)
        start = clock.next_month(start)
    return out


def _digest(previous: Optional[str], month: date, checksum: str, rows: Iterable[tuple[lg.Posting, About]]) -> str:
    body = sorted([p.source, p.account, f"{p.chf:.2f}", a.day.isoformat(), a.journal_no, a.text, a.object_id] for p, a in rows)
    raw = json.dumps([previous, month.isoformat(), checksum, body], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def broken(book: Book) -> Optional[str]:
    """►► **Stimmt die Kette der Prüfsummen?** ◄◄ Sonst der Monat, ab dem sie nicht mehr stimmt."""
    of: dict[date, list[lg.Posting]] = {}
    for p in book.written:
        of.setdefault(p.period, []).append(p)
    previous = None
    for c in book.closings:
        rows = [(p, book.about[p.source]) for p in of.get(c.month, [])]
        if c.previous != previous or c.posts != len(rows) or c.sha256 != _digest(previous, c.month, c.plan, rows):
            return f"Die Prüfsumme von {c.month:%m.%Y} stimmt nicht mehr – Festgeschriebenes ist verändert. Bitte sofort klären."
        previous = c.sha256
    return None


def differs(book: Book) -> Optional[str]:
    """Rechnet der Code von heute Festgeschriebenes anders, obwohl der Kontenplan derselbe ist, stimmt etwas nicht. Ist der Plan
    geändert, wird der Unterschied im nächsten Monat berichtigt (``Book.corrected``) und hält nichts an."""
    found = [] if book.changed else lg.deviations(book.derived, book.written)
    if not found:
        return None
    about = book.about[found[0]]
    return (f"{len(found)} festgeschriebene Buchung{'en rechnen' if len(found) > 1 else ' rechnet'} heute anders, zuerst vom "
            f"{clock.day(about.day)} «{about.text}» – das muss geklärt sein, bevor der nächste Monat festgeschrieben wird.")


def unopened(db: Session, company: int) -> Optional[str]:
    """Beginnt der erste Auszug eines Kontos nicht bei 0, fehlt das Geld davor in der Buchhaltung."""
    for a in bank.accounts_of(db, company):
        chain = bank.chain_of(db, a)
        if chain is not None and chain.opening:
            return (f"Der erste Auszug beginnt am {clock.day(chain.first)} mit {a.currency} {cur.shown(chain.opening, a.currency)}. "
                    f"Zuerst die Auszüge ab der Eröffnung des Kontos einlesen – sonst fehlt dieses Geld in der Bilanz.")
    return None


def assets_gap(db: Session, book: Book) -> tuple[Optional[str], bool]:
    """►► **Stimmt das Konto «Anlagen» mit den Anlagen an den Stücken?** ◄◄ Der Satz, und ob er das
    Festschreiben anhält: steht dort weniger, ist ein Kauf als Aufwand gebucht und zählte doppelt – das hält; steht dort mehr (das
    Gerät ist noch unterwegs, oder niemand schreibt es ab), nicht."""
    listed = assets.book_value(db, book.nr)
    has = lg.balances(book.postings, date.max.replace(day=1)).get(ac.FIXED, Decimal(0))
    if listed == has:
        return None, False
    seen = f"Anlagen: gebucht {cur.shown(has, 'CHF')}, an den Stücken {cur.shown(listed, 'CHF')}."
    if has < listed and takeover.current(db, book.nr) is None:
        return (f"{seen} Kommen die Geräte aus der Übernahme, zuerst den Kauf des Betriebs erfassen (unter «Geld», Bank). Sonst unter «Umbuchen» "
                f"den Kauf auf «{ac.ACCOUNTS[ac.FIXED].name}» buchen, er zählt sonst doppelt als Aufwand."), True
    if has < listed:
        return f"{seen} Unter «Umbuchen» den Kauf auf «{ac.ACCOUNTS[ac.FIXED].name}» buchen, sonst zählt er doppelt als Aufwand.", True
    return f"{seen} Das Gerät an seinem Stück als Anlage eintragen, sonst wird es nicht abgeschrieben.", False


def halt(db: Session, book: Book, month: date) -> Optional[str]:
    """►►► **Warum dieser Monat noch nicht festgeschrieben werden kann** – oder ``None``. ◄◄◄"""
    wrong = lg.unbalanced(book.derived)
    if wrong:
        return f"Soll und Haben sind nicht gleich ({len(wrong)} Buchungen) – die Übersetzung ist falsch."
    gap, holds = assets_gap(db, book)
    return (broken(book) or differs(book) or unopened(db, book.nr) or (gap if holds else None)
            or bank_explain.close_problem(db, book.nr, end_of(month)))


def post_due(db: Session, actor: UserProfile, company: CompanySettings) -> Optional[str]:
    """►►► **Jeden fälligen Monat festschreiben**, einen nach dem anderen – ``None``, sonst der Satz, der anhält. ◄◄◄ Wirft nie,
    und auch nicht wegen eines Fehlers im Code: Abschliessen und MWST gehen weiter, der Abschnitt «Bilanz und Gewinn» zeigt,
    was fehlt; ein Fehler meldet sich beim Betreiber."""
    locks.xact(db, locks.JOURNAL, company.object_id)
    try:
        with db.begin_nested():
            return _post_all(db, actor, company)
    except errors.Rejected as e:
        return str(e)
    except Exception as e:  # noqa: BLE001 – hier darf nichts eine Frist aufhalten
        report.error("Festschreiben gescheitert", company=company.object_id, reason=f"{type(e).__name__}: {e}"[:300])
        return "Das Festschreiben ist an einem Fehler gescheitert – er ist gemeldet. Die Bücher sind trotzdem abgeschlossen."


def _post_all(db: Session, actor: UserProfile, company: CompanySettings) -> Optional[str]:
    book = Book(db, company)
    for month in due(book):
        why = halt(db, book, month)
        if why is not None:
            return why
        _write(db, actor, book, month)
        book.refresh()
    return None


def _write(db: Session, actor: UserProfile, book: Book, month: date) -> None:
    rows = [(p, book.about[p.source]) for p in book.postings if p.period == month]
    previous = book.closings[-1].sha256 if book.closings else None
    sha = _digest(previous, month, plan.checksum(), rows)
    closing = LedgerClosing(company_object_id=book.nr, month=month, plan=plan.checksum(),
                            posts=len(rows), sha256=sha, previous=previous, created_by=actor.id)
    db.add(closing)
    db.flush()
    db.add_all(LedgerPost(closing_id=closing.id, source=p.source, account=p.account, chf=p.chf, day=a.day, journal_no=a.journal_no,
                          text=a.text, object_id=a.object_id) for p, a in rows)
    db.flush()
    if len(book.closings) == 0 or book.changed:
        log.event(db, PLAN, book.nr, {"plan": plan.checksum(), "from": f"{month:%Y-%m}", "tables": plan.tables()})
    log.event(db, POSTED, book.nr, {"month": f"{month:%Y-%m}", "posts": len(rows), "sha256": sha})


def catch_up(db: Session, actor: UserProfile, object_id: int) -> None:
    """«Festschreiben» von Hand – wenn die Bank nachgezogen ist."""
    policy.require(actor, "costs")
    why = post_due(db, actor, sites.require_own(db, object_id))
    if why is not None:
        raise Conflict(why, code="halt")


def close(db: Session, actor: UserProfile, object_id: int, until: date) -> None:
    """►► **Abschliessen** – die Bücher zu, dann festschreiben, was geht. ◄◄"""
    periods.close(db, actor, object_id, until)
    post_due(db, actor, sites.require_own(db, object_id))


def _tasks(db: Session) -> list[tasks.Task]:
    """►► **«Bücher festschreiben»** ◄◄ – ein Monat ist abgeschlossen, aber etwas hält das Festschreiben an (eine Bankzeile, eine Prüfsumme,
    die nicht mehr stimmt). Was es ist, steht unter «Bücher»; hier zählt nur, dass etwas wartet: eine feste Zahl Abfragen."""
    firms = [c.object_id for c in sites.selectable_companies(db)]
    first = dict(db.query(MoneyEvent.company_object_id, func.min(MoneyEvent.period)).filter(
        MoneyEvent.company_object_id.in_(firms)).group_by(MoneyEvent.company_object_id).all())
    done = dict(db.query(LedgerClosing.company_object_id, func.max(LedgerClosing.month)).group_by(LedgerClosing.company_object_id).all())
    closed = dict(db.query(Period.company_object_id, func.max(Period.closed_until)).group_by(Period.company_object_id).all())
    out = []
    for nr in firms:
        month = clock.next_month(done[nr]) if nr in done else first.get(nr)
        if month is not None and nr in closed and end_of(month) <= closed[nr]:
            out.append(tasks.Task(key=f"books-post:{nr}", object_id=nr, part="buecher", competence=None, rule="costs",
                                  since=tasks.start_of(clock.next_month(month))))
    return out


tasks.source(lambda db, staff, now: _tasks(db))


def _kept(db: Session, account: BankAccount) -> bool:
    """Die Zeilen dieses Bankkontos sind festgeschrieben: entfernen geht nicht mehr, nur auflösen."""
    sources = [f"l{i}" for (i,) in db.query(BankLine.id).filter(BankLine.account_id == account.id)]
    return bool(sources) and db.query(LedgerPost.id).filter(LedgerPost.source.in_(sources)).first() is not None


bank.KEPT.append(_kept)
