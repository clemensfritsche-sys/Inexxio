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
from ..domain import year as dy
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import LedgerMove, Log, MoneyEvent, Order, UserProfile, Voucher, YearEntry
from . import assets, bank, bank_explain, journal, ledger_close, log, objects, periods, sites, vat_package, year_close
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
    rows = book.shown
    first = min((p.period for p in rows), default=until)
    new_year = book.start_of(book.year_of(until))
    saldo, year = lg.balances(rows, until), lg.balances(rows, until, new_year)
    profit = -sum((chf for a, chf in year.items() if ac.side_of(a) == ac.PROFIT), ZERO)
    before = -sum((chf for a, chf in saldo.items() if ac.side_of(a) == ac.PROFIT), ZERO) - profit
    own = -sum((chf for a, chf in saldo.items() if ac.side_of(a) == ac.EQUITY), ZERO) + before + profit
    return {"month": f"{until:%Y-%m}", "months": _months(first, clock.today().replace(day=1), until),
            "profit": profit, "bank": saldo.get(ac.BANK, ZERO) + saldo.get(ac.BANK_EUR, ZERO), "own": own,
            "before": before, "parts": _parts(saldo, year), "warning": _warning(own, saldo), "since": None if new_year == date.min else new_year,
            "from_last_year": _from_last_year(book, until), "final": _final(book, until),
            "left_out": _left_out(book, until), "unclear": len([r for r in bank_explain.open_lines(db, book.nr)
                                                                if r["booked_on"] <= ledger_close.end_of(until)]),
            "differences": _differences(db, book), "moves": _moves(db, book, until.year),
            "export_years": _export_years(book),
            "accounts": [{"account": n, "name": ac.ACCOUNTS[n].name} for n in ac.HAND], **_state(db, book)}


def _export_years(book: Book) -> list[int]:
    """Die Geschäftsjahre fürs Paket an den Treuhänder: zuerst das älteste, das vorbei und noch nicht genehmigt ist, dann der Rest, das neuste
    zuerst."""
    today = clock.today()
    first = book.year_of(min((p.period for p in book.derived), default=today))
    years = list(range(book.year_of(today), first - 1, -1))
    papers = year_close.papers(book.db, book.nr)
    todo = [y for y in years if dy.end_of(y) < today and (y not in papers or papers[y][0].state != "approved")]
    return [*todo[-1:], *(y for y in years if y not in todo[-1:])]


def _months(first: date, now: date, until: date) -> list[str]:
    out, last = [], max(now, until)
    while first <= last:
        out.append(f"{first:%Y-%m}")
        first = clock.next_month(first)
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
    if own < 0:
        return ("Die Schulden sind grösser als alles, was der Firma gehört. Jetzt mit dem Treuhänder reden – das Gesetz verlangt "
                "rasch einen Zwischenabschluss.")
    if own < dy.capital_limit(saldo):
        return "Mehr als die Hälfte des Kapitals ist aufgebraucht. Mit dem Treuhänder reden, was zu tun ist."
    return None


def _left_out(book: Book, until: date) -> list[str]:
    """Was in den Zahlen noch fehlt – damit niemand den Gewinn für endgültig hält."""
    decided = {e.item for e in book.entries.get(until.year, [])} if until.month == 12 else set()
    out = [words for item, words in ((dy.STOCK, "Verbrauch und Bestand des Lagers"), (dy.WIP, "Angefangene Aufträge"),
                                     (dy.HOLIDAY, "Offene Ferien und Überstunden"), (dy.TAX, "Gewinn- und Kapitalsteuer"))
           if item not in decided]
    if until.month != 12:
        out.append("Angefangener 13. Lohn")
    open_from = None if book.closed is None else clock.next_month(book.closed.replace(day=1))
    if open_from is None or until >= open_from:
        out.append("Abschreibungen" + (f" ab {open_from:%m.%Y}" if open_from else "") + " (mit dem Abschliessen des Monats)")
    return out


def _final(book: Book, until: date) -> bool:
    """Ist das Jahr dieses Dezembers unterschrieben? Dann sind die Zahlen nicht mehr vorläufig."""
    found = year_close.papers(book.db, book.nr).get(until.year) if until.month == 12 else None
    return found is not None and found[0].state in ("signed", "approved")


def _from_last_year(book: Book, until: date) -> Optional[Decimal]:
    """So viel gehört im Gewinn dieses Jahres zu Rechnungen über den letzten Jahreswechsel – darum beginnt der Januar nicht bei 0."""
    rows = [p.chf for p in book.layers.get(until.year - 1, []) if p.period.year == until.year and ac.side_of(p.account) == ac.PROFIT]
    return -sum(rows, ZERO) or None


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
    fixed = {p.source for p in book.corrected}
    if fixed:
        out.append(f"Die Übersetzung im ERP ist geändert: {'eine festgeschriebene Buchung wird' if len(fixed) == 1 else f'{len(fixed)} festgeschriebene Buchungen werden'} "
                   f"im nächsten Monat berichtigt.")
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
    """Abgeschlossen, festgeschrieben – und was als Nächstes fehlt."""
    todo = ledger_close.due(book)
    why = ledger_close.halt(db, book, todo[0]) if todo else ledger_close.broken(book) or ledger_close.differs(book)
    return {"closed": book.closed, "written": ledger_close.end_of(book.last) if book.last else None, "due": len(todo), "halt": why}


# ---------------------------------------------------------------------------
# Ein Konto
# ---------------------------------------------------------------------------

def sheet(db: Session, actor: UserProfile, object_id: int, account: int, month: Optional[str]) -> dict[str, Any]:
    """►► **Ein Konto in einem Monat**: Anfangsstand, jede Buchung, Endstand. ◄◄ Ein Konto von Gewinn oder Verlust beginnt am
    Anfang des Geschäftsjahrs bei 0."""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id)
    if account not in ac.ACCOUNTS:
        raise NotFound(f"Ein Konto {account} gibt es nicht.")
    at = _month(month)
    book = Book(db, company)
    rows = [p for p in book.shown if p.account == account]
    sign, start = _sign(account), book.start_of(book.year_of(at)) if ac.side_of(account) == ac.PROFIT else date.min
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
            origin, to = ac.hand_path(r.debit, r.credit)
            out.append({"id": r.id, "day": e.doc_date, "journal_no": e.journal_no, "origin": ac.ACCOUNTS[origin].name,
                        "to": ac.ACCOUNTS[to].name, "amount": r.amount, "reason": r.reason})
    return out


def preview_move(db: Session, actor: UserProfile, object_id: int, *, origin: int, to: int, amount: Decimal, day: Optional[date],
                 year: Optional[int]) -> dict[str, Any]:
    """►► **Vorher → nachher** ◄◄ – was eine Umbuchung an ihren zwei Zeilen ändert, mit dem Vorzeichen der Seite; nichts wird gespeichert.
    Mit ``year`` der Stand Ende Dezember (Buchung des Treuhänders), sonst am Ende des Monats, in dem sie zählt."""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id)
    _movable(origin, to)
    at = date(year, 12, 1) if year else periods.booking_period(db, company.object_id, day or clock.today())
    book = Book(db, company)
    saldo, running = lg.balances(book.shown, at), lg.balances(book.shown, at, book.start_of(book.year_of(at)))
    debit, _ = ac.hand_sides(origin, to)
    lines = []
    for account in (origin, to):
        before = _sign(account) * (running if ac.side_of(account) == ac.PROFIT else saldo).get(account, ZERO) + ZERO    # nie «-0.00»
        step = _sign(account) * (amount if account == debit else -amount)
        lines.append({"account": account, "name": ac.ACCOUNTS[account].name, "before": before, "after": before + step})
    return {"month": f"{at:%Y-%m}", "lines": lines}


def _movable(origin: int, to: int) -> None:
    why = ac.hand_problem(origin, to)
    if why:
        raise Invalid(why[1], field=why[0])


def rebook(db: Session, actor: UserProfile, object_id: int, *, day: date, origin: int, to: int, amount: Decimal,
           reason: str) -> LedgerMove:
    """►►► **Umbuchen**: ein Betrag von einem Konto auf ein anderes, mit Grund. ◄◄◄ Für das, was die Übersetzung nicht wissen kann:
    falsche Kostenart, Inventar, Steuern, der Verkauf einer Anlage. Nie an Bank, offenen Posten oder MWST."""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id).object_id
    _movable(origin, to)
    if amount <= 0:
        raise Invalid("Der Betrag ist grösser als 0.", field="amount")
    text = _reason(reason)
    if day > clock.today():
        raise Invalid(f"Der {clock.day(day)} liegt in der Zukunft.", field="day")
    debit, credit = ac.hand_sides(origin, to)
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
    held = year_close.move_problem(db, company, row.id)
    if held:
        raise Conflict(held, code="approved")
    why = _reason(reason)
    # Den Grund liest nur der Admin (``books.*``) – am Geldereignis, das jedes Personal sieht, steht er nicht.
    event = journal.offset(db, actor, db.get(MoneyEvent, row.money_event_id), "Umbuchung zurückgenommen")
    log.event(db, "books.undone", company, {"journal_no": event.journal_no, "reason": why})


# ---------------------------------------------------------------------------
# Für den Treuhänder
# ---------------------------------------------------------------------------

def export(db: Session, actor: UserProfile, object_id: int, year: int) -> vat_package.Package:
    """►► **Ein Geschäftsjahr für den Treuhänder und fürs Archiv**: jede Buchung mit Soll und Haben, die Salden, der Kontenplan, die
    festgeschriebenen Monate, der Jahresabschluss mit jedem Entscheid, offene Rechnungen, Anlagen, und jedes Papier dahinter (Löhne
    ohne Betrag und ohne Papier). ◄◄"""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id)
    book = Book(db, company)
    rows = sorted((p for p in book.shown if book.year_of(p.period) == year), key=lambda p: (p.period, book.about[p.source].day, p.source,
                                                                                      p.account))
    done = {c.month for c in book.closings}
    posts = [[f"{p.period:%Y-%m}", a.day.isoformat(), a.journal_no, p.source, a.text,
              objects.obj_nr(a.object_id) if a.object_id else None, p.account, ac.ACCOUNTS[p.account].name,
              _num(p.chf) if p.chf > 0 else None, _num(-p.chf) if p.chf < 0 else None, "Jahresabschluss" if p.source.startswith("y") else "ja" if p.period in done else "nein"]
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
            for c in book.closings if book.year_of(c.month) == year])),
        *_year_tables(db, actor, book, year)], _year_papers(db, book, year))


def _year_tables(db: Session, actor: UserProfile, book: Book, year: int) -> list[tuple[str, bytes]]:
    """Was zum Jahresabschluss gehört: die Entscheide, offene Rechnungen am 31. Dezember, die Anlagen, der Vergleich mit der MWST."""
    table, end = vat_package.table, date(year, 12, 1)
    word = {**{k: i.word for k, i in dy.ITEMS.items()}, **{k: r.word for k, r in dy.ROWS.items()}, year_close.NOTES: "Angaben zum Anhang"}
    valid = {e.id for e in book.entries.get(year, [])}
    every = db.query(YearEntry).filter(YearEntry.company_object_id == book.nr, YearEntry.year == year).order_by(YearEntry.id).all()
    decided = [["ja" if e.id in valid else "nein", word[e.item], _num(e.amount), e.debit, e.credit, "ja" if dy.goes_back(year_close.as_row(e)) else "nein", e.reason,
                e.data.get("extra"), clock.local_day(e.created_at).isoformat()] for e in every]
    still = [[objects.obj_nr(book.vouchers[s.voucher].party_object_id), "Kunde" if book.vouchers[s.voucher].direction == "in" else "Lieferant",
              book.vouchers[s.voucher].currency, _num(s.open), _num(s.chf), _num(s.deposits)] for s in book.open_at(end)]
    held = assets.register(db, actor, book.nr, dy.end_of(year))["rows"]
    out = [("Jahresabschluss.csv", table(["Gilt", "Punkt", "Betrag CHF", "Soll", "Haben", "Am 1. Januar zurück", "Grund", "Kurs oder Anzahlung",
                                          "Am"], decided)),
           ("Offene-Rechnungen.csv", table(["Partei", "Art", "Währung", "Offen", "Offen CHF", "Anzahlungen CHF"], still)),
           ("Anlagen.csv", table(["Stück", "Name", "Art", "Seit", "Anschaffung CHF", "Buchwert CHF"], [
               [objects.obj_nr(r["piece"]), r["name"], r["word"], r["since"].isoformat(), _num(r["cost"]), _num(r["book_value"])]
               for r in held]))]
    y = year_close.Year(db, book.company)
    if year in y.years:
        of_year = year_close.Year(db, book.company, year)
        out.append(("Anhang.csv", table(["Angabe", "Antwort"], _answers(of_year.notes))))
        check = of_year.vat_check()
        if check:
            out.append(("Abgleich-MWST.csv", table(["Umsatz Buchhaltung CHF", "MWST Ziffer 200 minus 235 CHF", "Unterschied CHF"], [
                [_num(check[0]), _num(check[1]), _num(check[0] - check[1])]])))
    return out


def _answers(notes: dict[str, Any]) -> list[list[Any]]:
    """Die Angaben zum Anhang als Zeilen."""
    if not notes:
        return []
    return [["Vollzeitstellen", dy.STAFF[notes["staff"]]], ["Verzicht auf eine Revisionsstelle", "ja" if notes["audit"] else "nein"],
            *([q.word, notes["answers"][k]["text"] if notes["answers"][k]["yes"] else "keine"] for k, q in dy.QUESTIONS.items()),
            *([f"{ac.ACCOUNTS[int(a)].name}, in zwölf Monaten fällig", chf] for a, chf in notes["short"].items())]


def _year_papers(db: Session, book: Book, year: int) -> list[vat_package.Paper]:
    """Jedes Papier hinter den Geldereignissen des Jahres – ohne Löhne –, dazu Inventar, Jahresrechnung und das Unterschriebene."""
    events = [e for e in book.events if book.year_of(e.period) == year]
    orders = dict(db.query(Voucher.id, Order.object_id).join(Order, Order.id == Voucher.order_id).filter(
        Voucher.id.in_({e.voucher_id for e in events if e.voucher_id})).all())
    scans = [n for (p,) in db.query(Log.payload).filter(Log.object_id == book.nr, Log.event.in_([year_close.SIGNED, year_close.APPROVED]))
             .order_by(Log.id) if p["year"] == year for n in (p.get("scan"), p.get("review")) if n]
    return [*vat_package.papers_of(db, events, [], orders), *(x for n in dict.fromkeys(scans) for x in vat_package.paper_of(db, n)), *vat_package.papers_in(db, book.nr, [
        (year_close.FIELD, f"books:year-{year}-"), (year_close.STOCK_FIELD, f"books:inventory-{year}-")])]


def _num(value: Decimal) -> str:
    return f"{value:.2f}"


def _sums(book: Book, year: int) -> list[list[Any]]:
    """Je Konto Anfang, Soll, Haben, Ende (Plus = Soll) – Gewinn und Verlust früherer Jahre stehen auf 305."""
    start: dict[int, Decimal] = defaultdict(lambda: ZERO)
    debit: dict[int, Decimal] = defaultdict(lambda: ZERO)
    credit: dict[int, Decimal] = defaultdict(lambda: ZERO)
    for p in book.shown:
        if book.year_of(p.period) < year:
            start[305 if ac.side_of(p.account) == ac.PROFIT else p.account] += p.chf
        elif book.year_of(p.period) == year:
            (debit if p.chf > 0 else credit)[p.account] += abs(p.chf)
    return [[a, ac.ACCOUNTS[a].name, ac.GROUPS[ac.ACCOUNTS[a].group].law, _num(start[a]), _num(debit[a]), _num(credit[a]),
             _num(start[a] + debit[a] - credit[a])] for a in ac.ACCOUNTS if start[a] or debit[a] or credit[a]]
