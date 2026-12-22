"""►►► **«Bilanz und Gewinn»** – was die Buchhaltung einer Gesellschaft zeigt (Buchhaltung 3a). ◄◄◄

``view`` – der Stand am Ende eines Monats: verdient, auf der Bank, eigenes Geld, dann vier Teile mit ihren Zeilen · ``sheet`` – ein
Konto in einem Monat, Buchung für Buchung · ``rebook`` · ``take_back`` – die Umbuchung · ``export`` – ein Jahr als Tabellen für
den Treuhänder.

Auf dem Bildschirm gibt es kein Soll und Haben: jede Zahl steht mit dem Vorzeichen, das man erwartet (ein Ertrag und eine Schuld
mit Plus, ein Aufwand mit Minus). Nur der Admin (``policy`` «costs»).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import accounts as ac
from ..domain import currency as cur
from ..domain import ledger as lg
from ..domain import money, policy
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import LedgerMove, MoneyEvent, UserProfile
from . import bank, bank_explain, journal, ledger_close, log, objects, sites, vat_package
from .ledger import Book

ZERO = Decimal(0)
REASON_MAX = 200


def _month(text: Optional[str]) -> date:
    if not text:
        return clock.today().replace(day=1)
    try:
        return date.fromisoformat(f"{text}-01")
    except ValueError as e:
        raise Invalid(f"«{text}» ist kein Monat (JJJJ-MM).", field="month") from e


def _sign(account: int) -> int:
    """So wird ein Konto gezeigt: Guthaben und Vermögen wie gebucht, Schulden, Eigenes und Gewinn umgekehrt."""
    return 1 if ac.side_of(account) == ac.ASSETS else -1


# ---------------------------------------------------------------------------
# Der Stand
# ---------------------------------------------------------------------------

def view(db: Session, actor: UserProfile, object_id: int, month: Optional[str]) -> dict[str, Any]:
    """►►► **Der Stand am Ende eines Monats** – ohne Wahl: jetzt. ◄◄◄"""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id)
    until = _month(month)
    book = Book(db, company)
    rows = book.postings
    first = min((p.period for p in rows), default=until)
    new_year = date(until.year, 1, 1)
    saldo, year = lg.balances(rows, until), lg.balances(rows, until, new_year)
    profit = -sum((chf for a, chf in year.items() if ac.side_of(a) == ac.PROFIT), ZERO)
    before = -sum((chf for a, chf in saldo.items() if ac.side_of(a) == ac.PROFIT), ZERO) - profit
    own = -sum((chf for a, chf in saldo.items() if ac.side_of(a) == ac.EQUITY), ZERO) + before + profit
    return {"month": f"{until:%Y-%m}", "months": _months(first, max(until, clock.today().replace(day=1))),
            "profit": profit, "bank": saldo.get(ac.BANK, ZERO) + saldo.get(ac.BANK_EUR, ZERO), "own": own,
            "before": before, "parts": _parts(saldo, year), "warning": _warning(own, saldo),
            "left_out": _left_out(book, until), "unclear": len([r for r in bank_explain.open_lines(db, book.nr)
                                                                if r["booked_on"] <= ledger_close.end_of(until)]),
            "differences": _differences(db, book), "moves": _moves(db, book, until.year),
            "accounts": [{"account": n, "name": ac.ACCOUNTS[n].name} for n in ac.HAND], **_state(db, book)}


def _months(first: date, last: date) -> list[str]:
    out = []
    while first <= last:
        out.append(f"{first:%Y-%m}")
        first = lg.next_month(first)
    return out[::-1]


def _parts(saldo: dict[int, Decimal], year: dict[int, Decimal]) -> list[dict[str, Any]]:
    """Gewinn oder Verlust zuerst (seit 1. Januar), dann was wir haben, was wir schulden, eigenes Geld – nur Zeilen mit Betrag."""
    out = []
    for side in (ac.PROFIT, ac.ASSETS, ac.DEBTS, ac.EQUITY):
        found = year if side == ac.PROFIT else saldo
        groups = []
        for key, g in ac.GROUPS.items():
            lines = [{"account": a, "name": ac.ACCOUNTS[a].name, "hint": ac.ACCOUNTS[a].hint or None, "amount": _sign(a) * chf}
                     for a, chf in found.items() if ac.ACCOUNTS[a].group == key]
            if g.side == side and lines:
                groups.append({"key": key, "word": g.word, "law": g.law, "lines": lines,
                               "amount": sum((ln["amount"] for ln in lines), ZERO)})
        out.append({"key": side, "groups": groups, "amount": sum((g["amount"] for g in groups), ZERO)})
    return out


def _warning(own: Decimal, saldo: dict[int, Decimal]) -> Optional[str]:
    """►► **Kapitalverlust und Überschuldung** (OR 725a, 725b) – ein Satz, bevor es zu spät ist. ◄◄"""
    capital = -(saldo.get(301, ZERO) + saldo.get(302, ZERO))
    if own < 0:
        return ("Die Schulden sind grösser als alles, was der Firma gehört. Jetzt mit dem Treuhänder reden – das Gesetz verlangt "
                "rasch einen Zwischenabschluss.")
    if capital > 0 and own < capital / 2:
        return "Mehr als die Hälfte des Stammkapitals ist aufgebraucht. Mit dem Treuhänder reden, was zu tun ist."
    return None


def _left_out(book: Book, until: date) -> list[str]:
    """Was in den Zahlen noch fehlt – damit niemand den Gewinn für endgültig hält."""
    open_from = None if book.closed is None else lg.next_month(book.closed.replace(day=1))
    out = ["Verbrauch und Bestand des Lagers", "Offene Ferien und angefangener 13. Lohn", "Gewinn- und Kapitalsteuer"]
    if open_from is None or until >= open_from:
        out.append("Abschreibungen" + (f" ab {open_from:%m.%Y}" if open_from else "") + " (mit dem Abschliessen des Monats)")
    return out


def _differences(db: Session, book: Book) -> list[str]:
    """►► **Kontrollen gegen das, was anderswo steht** ◄◄ – je Unterschied ein Satz; angehalten wird darum nichts."""
    saldo = lg.balances(book.postings, date.max.replace(day=1))
    out = []
    chains = [bank.chain_of(db, a) for a in bank.accounts_of(db, book.nr) if a.currency == money.HOME_CURRENCY]
    stated, has = sum((c.closing for c in chains if c is not None), ZERO), saldo.get(ac.BANK, ZERO)
    early = ledger_close.unopened(db, book.nr)
    if early:
        out.append(early)
    elif stated != has:
        out.append(f"Bank: gebucht {cur.shown(has, 'CHF')}, auf dem Auszug {cur.shown(stated, 'CHF')}.")
    gap, _ = ledger_close.assets_gap(db, book)
    out += [gap] if gap else []
    where = {"cash": ac.CASH, "cards": ac.CARDS, "credit_card": 216, "private": 226, "takeover": 242}
    pockets = {p["key"]: (p["word"], p["amount"]) for p in bank_explain.pockets(db, book.nr)}
    moved = {a for m in _valid_moves(db, book.nr) for a in (m.debit, m.credit)}
    for key, account in where.items():
        word, other = pockets.get(key, (ac.ACCOUNTS[account].name, ZERO))
        has = _sign(account) * saldo.get(account, ZERO)
        if has != other and account not in moved:
            out.append(f"{word}: gebucht {cur.shown(has, 'CHF')}, aus den Belegen {cur.shown(other, 'CHF')}.")
    return out


def _state(db: Session, book: Book) -> dict[str, Any]:
    """Abgeschlossen, festgeschrieben, gegengelesen – und was als Nächstes fehlt."""
    found = ledger_close.plans(db, [book.nr])[book.nr]
    todo = ledger_close.due(book)
    why = ledger_close.halt(db, book, todo[0], found) if todo else ledger_close.broken(book) or ledger_close.differs(book)
    return {"closed": book.closed, "written": ledger_close.end_of(book.last) if book.last else None, "due": len(todo), "halt": why,
            "plan": {"state": found.state, "person": found.person, "document": found.number}}


# ---------------------------------------------------------------------------
# Ein Konto
# ---------------------------------------------------------------------------

def sheet(db: Session, actor: UserProfile, object_id: int, account: int, month: Optional[str]) -> dict[str, Any]:
    """►► **Ein Konto in einem Monat**: Anfangsstand, jede Buchung, Endstand. ◄◄ Ein Konto von Gewinn oder Verlust beginnt am
    1. Januar bei 0."""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id)
    if account not in ac.ACCOUNTS:
        raise NotFound(f"Ein Konto {account} gibt es nicht.")
    at = _month(month)
    book = Book(db, company)
    rows = [p for p in book.postings if p.account == account]
    sign, start = _sign(account), date(at.year, 1, 1) if ac.side_of(account) == ac.PROFIT else date.min
    opening = sign * sum((p.chf for p in rows if start <= p.period < at), ZERO)
    shown = [{"day": a.day, "text": a.text, "journal_no": a.journal_no, "object_id": a.object_id, "amount": sign * p.chf}
             for p in rows if p.period == at for a in (book.about[p.source],)]
    shown.sort(key=lambda r: (r["day"], r["journal_no"] or 0))
    return {"account": account, "name": ac.ACCOUNTS[account].name, "month": f"{at:%Y-%m}", "opening": opening, "rows": shown,
            "closing": opening + sum((r["amount"] for r in shown), ZERO)}


# ---------------------------------------------------------------------------
# Umbuchen
# ---------------------------------------------------------------------------

def _valid_moves(db: Session, company: int) -> list[LedgerMove]:
    gone = db.query(MoneyEvent.reverses_id).filter(MoneyEvent.company_object_id == company, MoneyEvent.reverses_id.isnot(None))
    return db.query(LedgerMove).filter(LedgerMove.company_object_id == company, LedgerMove.money_event_id.notin_(gone)).order_by(
        LedgerMove.id.desc()).all()


def _moves(db: Session, book: Book, year: int) -> list[dict[str, Any]]:
    out = []
    for r in _valid_moves(db, book.nr):
        e = book.by_id[r.money_event_id]
        if e.period.year == year:
            out.append({"id": r.id, "day": e.doc_date, "journal_no": e.journal_no, "to": ac.ACCOUNTS[r.debit].name,
                        "origin": ac.ACCOUNTS[r.credit].name, "amount": r.amount, "reason": r.reason})
    return out


def rebook(db: Session, actor: UserProfile, object_id: int, *, day: date, debit: int, credit: int, amount: Decimal,
           reason: str) -> LedgerMove:
    """►►► **Umbuchen**: ein Betrag von einem Konto auf ein anderes, mit Grund. ◄◄◄ Für das, was die Übersetzung nicht wissen kann:
    falsche Kostenart, Inventar, Steuern, der Verkauf einer Anlage. Nie an Bank, offenen Posten oder MWST."""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id).object_id
    why = ac.hand_problem(debit, credit)
    if why:
        raise Invalid(why[1], field=why[0])
    if amount <= 0:
        raise Invalid("Der Betrag ist grösser als 0.", field="amount")
    text = _reason(reason)
    if day > clock.today():
        raise Invalid(f"Der {clock.day(day)} liegt in der Zukunft.", field="day")
    event = journal.event(db, actor, company, money.REBOOK, day)
    row = LedgerMove(company_object_id=company, money_event_id=event.id, debit=debit, credit=credit, amount=amount, reason=text,
                     created_by=actor.id)
    db.add(row)
    db.flush()
    return row


def _reason(reason: str) -> str:
    text = (reason or "").strip()
    if not text or len(text) > REASON_MAX:
        raise Invalid(f"Warum? Der Grund gehört dazu (höchstens {REASON_MAX} Zeichen).", field="reason")
    return text


def take_back(db: Session, actor: UserProfile, object_id: int, move_id: int, reason: str) -> None:
    """Eine Umbuchung zurücknehmen – mit der Gegenbuchung, das Original bleibt."""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id).object_id
    locks.xact(db, locks.JOURNAL, company)
    row = db.query(LedgerMove).filter(LedgerMove.id == move_id, LedgerMove.company_object_id == company).one_or_none()
    if row is None:
        raise NotFound(f"Die Umbuchung «{move_id}» gibt es bei dieser Gesellschaft nicht.")
    if all(r.id != row.id for r in _valid_moves(db, company)):
        raise Conflict("Diese Umbuchung ist schon zurückgenommen.", code="voided")
    why = _reason(reason)
    # Den Grund liest nur der Admin (``books.*``) – am Geldereignis, das jedes Personal sieht, steht er nicht.
    event = journal.offset(db, actor, db.get(MoneyEvent, row.money_event_id), "Umbuchung zurückgenommen")
    log.event(db, "books.undone", company, {"journal_no": event.journal_no, "reason": why})


# ---------------------------------------------------------------------------
# Für den Treuhänder
# ---------------------------------------------------------------------------

def export(db: Session, actor: UserProfile, object_id: int, year: int) -> vat_package.Package:
    """►► **Ein Jahr als Tabellen**: jede Buchung mit Soll und Haben, die Salden, der Kontenplan, die festgeschriebenen Monate. ◄◄"""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id)
    book = Book(db, company)
    rows = sorted((p for p in book.postings if p.period.year == year), key=lambda p: (p.period, book.about[p.source].day, p.source,
                                                                                      p.account))
    done = {c.month for c in book.closings}
    posts = [[f"{p.period:%Y-%m}", a.day.isoformat(), a.journal_no, p.source, a.text,
              objects.obj_nr(a.object_id) if a.object_id else None, p.account, ac.ACCOUNTS[p.account].name,
              _num(p.chf) if p.chf > 0 else None, _num(-p.chf) if p.chf < 0 else None, "ja" if p.period in done else "nein"]
             for p in rows for a in (book.about[p.source],)]
    table = vat_package.table
    return vat_package.Package(f"Buchhaltung-{year}-{objects.obj_nr(book.nr)}", [
        ("Buchungen.csv", table(["Monat", "Tag", "Journal Nr", "Buchung", "Text", "Objekt", "Konto", "Name", "Soll CHF", "Haben CHF",
                                 "Festgeschrieben"], posts)),
        ("Salden.csv", table(["Konto", "Name", "Zeile im Abschluss", "Anfang", "Soll CHF", "Haben CHF", "Ende"], _sums(book, year))),
        ("Konten.csv", table(["Konto", "Name", "Gruppe", "Zeile im Abschluss", "Wozu"], [
            [n, a.name, ac.GROUPS[a.group].word, ac.GROUPS[a.group].law, a.hint] for n, a in ac.ACCOUNTS.items()])),
        ("Festgeschrieben.csv", table(["Monat", "Buchungen", "Prüfsumme", "Prüfsumme davor", "Prüfsumme Kontenplan", "Am"], [
            [f"{c.month:%Y-%m}", c.posts, c.sha256, c.previous, c.plan, clock.local_day(c.created_at).isoformat()]
            for c in book.closings if c.month.year == year]))], [])


def _num(value: Decimal) -> str:
    return f"{value:.2f}"


def _sums(book: Book, year: int) -> list[list[Any]]:
    """Je Konto Anfang, Soll, Haben, Ende (Plus = Soll) – Gewinn und Verlust früherer Jahre stehen auf 305."""
    start: dict[int, Decimal] = defaultdict(lambda: ZERO)
    debit: dict[int, Decimal] = defaultdict(lambda: ZERO)
    credit: dict[int, Decimal] = defaultdict(lambda: ZERO)
    for p in book.postings:
        if p.period.year < year:
            start[305 if ac.side_of(p.account) == ac.PROFIT else p.account] += p.chf
        elif p.period.year == year:
            (debit if p.chf > 0 else credit)[p.account] += abs(p.chf)
    return [[a, ac.ACCOUNTS[a].name, ac.GROUPS[ac.ACCOUNTS[a].group].law, _num(start[a]), _num(debit[a]), _num(credit[a]),
             _num(start[a] + debit[a] - credit[a])] for a in ac.ACCOUNTS if start[a] or debit[a] or credit[a]]
