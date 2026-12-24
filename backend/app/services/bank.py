"""►►► **Die Bank einer Gesellschaft** – Konten, Auszüge, jede Zeile (Buchhaltung 2a). ◄◄◄
(Soll ``docs/konzept/buchhaltung-start.md`` «Etappe 2a»; gelesen und geprüft rein in ``domain/bank``)

Ein Kontoauszug (camt.053) kommt über «Bankdatei einlesen» herein (``services/bank_file``, wer Zahlungen erfasst); dort werden
Zahlungen den Rechnungen zugeordnet, hier wird der Auszug **ganz** übernommen: ``plan`` prüft ohne zu schreiben – das Konto ist
eines dieser Gesellschaft, der Auszug geht auf, er passt zu den früheren –, ``store`` speichert, was neu ist. Dieselbe Buchung
steht je Konto genau einmal. Den Stand und die Zeilen sieht nur der Admin (``policy`` «bank»): darunter sind die Löhne.

**Welches Konto?** Was der Admin hinterlegt hat, dazu die IBAN der Gesellschaft – die braucht niemand ein zweites Mal
einzutippen: ihr Konto entsteht mit dem ersten Auszug. (Steht dort eine QR-IBAN, hinterlegt der Admin die gewöhnliche:
der Auszug nennt nie die QR-IBAN.)
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Callable, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import bank, camt, policy
from ..domain import currency as cur
from ..domain import iban as ib
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import BankAccount, BankLine, BankStatement, CompanySettings, Document, MoneyEvent, UserProfile
from . import documents, sites


#: Was beim Entfernen eines Kontos mitgeht (``bank_explain`` meldet sich an).
ON_REMOVE: list[Callable[[Session, UserProfile, BankAccount], None]] = []
#: Hält etwas das Konto fest, wird es aufgelöst statt entfernt (``ledger_close``: seine Zeilen sind festgeschrieben).
KEPT: list[Callable[[Session, BankAccount], bool]] = []


def accounts_of(db: Session, company: int) -> list[BankAccount]:
    return (db.query(BankAccount).filter(BankAccount.company_object_id == company, BankAccount.is_active)
            .order_by(BankAccount.currency, BankAccount.id).all())


def _known(company: CompanySettings, accounts: list[BankAccount]) -> dict[str, Optional[str]]:
    """IBAN → Währung: die hinterlegten Konten und die IBAN der Gesellschaft (Währung noch offen)."""
    own = ib.compact(company.iban)
    known: dict[str, Optional[str]] = {own: None} if own and not ib.is_qr(own) else {}
    return known | {a.iban: a.currency for a in accounts}


# ---------------------------------------------------------------------------
# Prüfen und speichern
# ---------------------------------------------------------------------------

@dataclass
class Part:
    """Ein Auszug der Datei, wie er übernommen würde."""

    account: Optional[BankAccount]
    statement: bank.Statement
    seen: bool
    new: list[tuple[int, bank.Line]]


@dataclass
class Plan:
    parts: list[Part] = field(default_factory=list)
    #: Je Lücke ein Satz – der Auszug wird trotzdem übernommen.
    gaps: list[str] = field(default_factory=list)


def plan(db: Session, company: CompanySettings, raw: bytes) -> Plan:
    """►►► **Was der Auszug bringt** – geprüft, nichts gespeichert. ◄◄◄ Weist ab: ein fremdes Konto, einen Auszug, der nicht
    aufgeht oder nicht zu den früheren passt. Eine Anzeige (camt.054) nennt keinen Stand – geprüft wird nur ihr Konto."""
    statements = bank.statements(raw)
    accounts = accounts_of(db, company.object_id)
    known = _known(company, accounts)
    if not statements:
        for iban in bank.accounts_in(camt.parse(raw)):
            _assert_account(iban, None, known)
        return Plan()
    groups: dict[str, list[bank.Statement]] = defaultdict(list)
    for s in statements:
        _assert_account(s.iban, s.currency, known)
        groups[s.iban or ""].append(s)
    out = Plan()
    for iban, group in groups.items():
        account = next((a for a in accounts if a.iban == iban), None)
        _plan_account(db, account, group, out)
    return out


def _assert_account(iban: Optional[str], currency: Optional[str], known: dict[str, Optional[str]]) -> None:
    why = bank.account_problem(iban, currency, known)
    if why:
        raise Invalid(why, field="file")


def _plan_account(db: Session, account: Optional[BankAccount], group: list[bank.Statement], out: Plan) -> None:
    if len({s.currency for s in group}) > 1:
        raise Invalid("Die Bankdatei nennt für dasselbe Konto zwei Währungen.", field="file")
    marks, entries, extents, total = _so_far(db, account, [x.entry for s in group for x in s.lines])
    for s in group:
        fresh: list[tuple[int, bank.Line]] = []
        places: dict[str, int] = defaultdict(int)
        for x in s.lines:
            places[x.entry] += 1
            if x.entry not in entries:
                fresh.append((places[x.entry], x))
        entries |= set(places)
        total += sum((x.amount for _, x in fresh), Decimal(0))
        if s.mark not in marks:
            extents.append(bank.Extent(s.start, s.end, s.number, s.page, s.last, s.opening, s.closing))
        out.parts.append(Part(account, s, s.mark in marks, fresh))
        marks.add(s.mark)
    chain = bank.chain(extents, group[0].currency)
    if chain is not None:
        bank.assert_sum(chain, total, group[0].currency)
        out.gaps += chain.gaps


def _so_far(db: Session, account: Optional[BankAccount], asked: list[str]
            ) -> tuple[set[str], set[str], list[bank.Extent], Decimal]:
    """Was vom Konto schon da ist: die Auszüge, welche der gefragten Buchungen, und die Summe aller Zeilen."""
    if account is None:
        return set(), set(), [], Decimal(0)
    rows = _statements(db, account)
    entries = {e for (e,) in db.query(BankLine.entry).filter(BankLine.account_id == account.id, BankLine.entry.in_(asked))}
    return {r.mark for r in rows}, entries, [_extent(r) for r in rows], _total(db, account)


def _statements(db: Session, account: BankAccount) -> list[BankStatement]:
    return db.query(BankStatement).filter(BankStatement.account_id == account.id).order_by(BankStatement.id).all()


def _extent(r: BankStatement) -> bank.Extent:
    return bank.Extent(r.start_on, r.end_on, r.number, r.page, r.last_page, r.opening, r.closing)


def _total(db: Session, account: BankAccount) -> Decimal:
    return db.query(func.coalesce(func.sum(BankLine.amount), 0)).filter(BankLine.account_id == account.id).scalar()


def lock(db: Session, company: int) -> None:
    """Ein Auszug nach dem anderen – dieselbe Sperre wie das Journal, das dabei ebenso schreibt."""
    locks.xact(db, locks.JOURNAL, company)


def store(db: Session, actor: UserProfile, company: CompanySettings, found: Plan, doc: Document) -> None:
    """►► **Den geprüften Auszug speichern** – nur, was neu ist; unter ``lock``, mit dem frischen ``plan``. ◄◄"""
    for p in found.parts:
        s = p.statement
        account = p.account or next((a for a in accounts_of(db, company.object_id) if a.iban == s.iban), None)
        if account is None:
            account = _add(db, actor, company.object_id, s.iban or "", s.currency)
        row = db.query(BankStatement).filter(BankStatement.account_id == account.id, BankStatement.mark == s.mark).first()
        if row is None:
            row = BankStatement(account_id=account.id, mark=s.mark, number=s.number, page=s.page, last_page=s.last,
                                start_on=s.start, end_on=s.end, opening=s.opening, closing=s.closing, document_id=doc.id,
                                created_by=actor.id)
            db.add(row)
            db.flush()
            if account.closed_on is not None and s.end > account.closed_on:
                account.closed_on = None                  # es lebt noch
        db.add_all([BankLine(account_id=account.id, statement_id=row.id, entry=x.entry, position=n, key=x.key,
                             booked_on=x.booked_on, value_on=x.value_on, amount=x.amount, reference=x.reference,
                             party=x.party, text=x.text, reversal=x.reversal) for n, x in p.new])
        db.flush()


def _frozen(db: Session, doc: Document) -> Optional[str]:
    """Die Datei eines gelesenen Auszugs ist der Beleg jeder seiner Zeilen."""
    held = db.query(BankStatement.id).filter(BankStatement.document_id == doc.id).first()
    return "Aus dieser Datei stehen Zeilen in der Bank – sie bleibt, wie sie ist." if held else None


documents.FROZEN.append(_frozen)


# ---------------------------------------------------------------------------
# Konten
# ---------------------------------------------------------------------------

def _add(db: Session, actor: UserProfile, company: int, iban: str, currency: str) -> BankAccount:
    held = db.query(BankAccount).filter(BankAccount.iban == iban, BankAccount.is_active).first()
    if held is not None:
        where = "bei dieser Gesellschaft" if held.company_object_id == company else "bei einer anderen Gesellschaft"
        raise Conflict(f"Das Konto {ib.grouped(iban)} ist schon {where} hinterlegt.", code="duplicate", field="iban")
    row = BankAccount(company_object_id=company, iban=iban, currency=currency, created_by=actor.id)
    db.add(row)
    db.flush()
    return row


def add_account(db: Session, actor: UserProfile, object_id: int, iban: str, currency: str) -> BankAccount:
    """►► **Ein Bankkonto hinterlegen** – IBAN und Währung; nur der Admin. ◄◄"""
    policy.require(actor, "bank")
    company = sites.require_own(db, object_id)
    lock(db, company.object_id)
    value = ib.of(iban)
    if value is None:
        raise Invalid("Die IBAN fehlt.", field="iban")
    if ib.is_qr(value):
        raise Invalid("Das ist die QR-IBAN – sie steht nur auf der QR-Rechnung. Der Kontoauszug nennt die gewöhnliche IBAN "
                      "des Kontos.", field="iban")
    if currency not in bank.ACCOUNTS:
        raise Invalid(f"Geführt werden Konten in {' und '.join(bank.ACCOUNTS)}.", field="currency")
    return _add(db, actor, company.object_id, value, currency)


def remove_account(db: Session, actor: UserProfile, object_id: int, account_id: int) -> None:
    """►► **Ein Konto entfernen** (ausgeblendet) – die gelesenen Auszüge bleiben gespeichert, zählen aber nicht mehr. ◄◄ Sind
    Zeilen festgeschrieben, wird es aufgelöst: alles bleibt, nur ein Auszug wird keiner mehr erwartet."""
    policy.require(actor, "bank")
    company = sites.require_own(db, object_id)
    lock(db, company.object_id)
    account = _one(db, company.object_id, account_id)
    if any(held(db, account) for held in KEPT):
        account.closed_on = _last_day(db, account)
        db.flush()
        return
    for forget in ON_REMOVE:
        forget(db, actor, account)
    account.is_active = False
    db.flush()


def _last_day(db: Session, account: BankAccount) -> date:
    """Bis wann ein Konto lief, das bei der Bank aufgelöst ist – es steht auf 0."""
    chain = chain_of(db, account)
    if chain is None or chain.closing or chain.gaps:
        raise Conflict("Buchungen dieses Kontos sind festgeschrieben. Ist es bei der Bank aufgelöst, zuerst den letzten Auszug mit "
                       "Stand 0 einlesen – dann lässt es sich hier auflösen.", code="posted")
    return chain.end


def _one(db: Session, company: int, account_id: int) -> BankAccount:
    row = db.query(BankAccount).filter(BankAccount.id == account_id, BankAccount.company_object_id == company,
                                       BankAccount.is_active).one_or_none()
    if row is None:
        raise NotFound(f"Das Bankkonto «{account_id}» gibt es bei dieser Gesellschaft nicht.")
    return row


# ---------------------------------------------------------------------------
# Zeigen
# ---------------------------------------------------------------------------

def view(db: Session, actor: UserProfile, object_id: int) -> dict[str, Any]:
    """►► **Die Konten mit ihrem Stand** – der Schlussstand des jüngsten Auszugs, dazu je Lücke ein Satz. ◄◄"""
    policy.require(actor, "bank")
    company = sites.require_own(db, object_id)
    from . import bank_explain, takeover
    nr = company.object_id
    left = bank_explain.open_lines(db, nr)
    return {"accounts": [_account_out(db, a, [r for r in left if r["account_id"] == a.id]) for a in accounts_of(db, nr)],
            "pockets": bank_explain.pockets(db, nr), "unseen": bank_explain.unseen(db, nr),
            "takeover": takeover.view(db, nr)}


def chain_of(db: Session, a: BankAccount) -> Optional[bank.Chain]:
    """Die Auszüge eines Kontos hintereinander – Stand, Zeitraum, Lücken."""
    return bank.chain([_extent(r) for r in _statements(db, a)], a.currency)


def _opening_hint(chain: bank.Chain, currency: str) -> list[str]:
    """Ein Konto beginnt bei 0 – steht am Anfang schon Geld da, fehlen die Zeilen davor (sie erklären, woher es kam)."""
    if not chain.opening:
        return []
    return [f"Der erste Auszug beginnt am {clock.day(chain.first)} mit {currency} {cur.shown(chain.opening, currency)} – bitte auch "
            f"die Auszüge ab der Eröffnung des Kontos einlesen."]


def _account_out(db: Session, a: BankAccount, left: list[Any]) -> dict[str, Any]:
    chain = chain_of(db, a)
    month = func.to_char(BankLine.booked_on, "YYYY-MM")
    months = [m for (m,) in db.query(month).filter(BankLine.account_id == a.id).distinct().order_by(month.desc())]
    return {"id": a.id, "name": bank.ACCOUNTS[a.currency], "iban": ib.grouped(a.iban), "currency": a.currency, "closed_on": a.closed_on, "kept": any(held(db, a) for held in KEPT),
            "balance": chain.closing if chain else None, "since": chain.first if chain else None,
            "until": chain.end if chain else None, "gaps": [*_opening_hint(chain, a.currency), *chain.gaps] if chain else [],
            "months": [{"month": m, "open": sum(1 for r in left if f"{r['booked_on']:%Y-%m}" == m)} for m in months]}


def month_rows(db: Session, company: int, account_id: int, month: str
               ) -> tuple[BankAccount, list[tuple[BankLine, int]], dict[str, int]]:
    """Die Zeilen eines Monats, die jüngste zuerst, je mit der Nummer ihrer Bankdatei – und welche davon eine Zahlung buchte
    (Referenz → Journalnummer). Was eine Zeile ist, sagt ``bank_explain``."""
    account = _one(db, company, account_id)
    first = _month(month)
    rows = (db.query(BankLine, Document.object_id).join(BankStatement, BankStatement.id == BankLine.statement_id)
            .join(Document, Document.id == BankStatement.document_id)
            .filter(BankLine.account_id == account.id, BankLine.booked_on >= first, BankLine.booked_on < _next(first))
            .order_by(BankLine.booked_on.desc(), BankLine.id.desc()).all())
    booked = dict(db.query(MoneyEvent.reference, MoneyEvent.journal_no).filter(
        MoneyEvent.company_object_id == company, MoneyEvent.reference.in_([x.key for x, _ in rows])).all())
    return account, [(x, nr) for x, nr in rows], booked


def _month(value: str) -> date:
    try:
        return date.fromisoformat(f"{value}-01")
    except ValueError:
        raise Invalid(f"«{value}» ist kein Monat – gemeint ist JJJJ-MM, z. B. 2027-01.", field="month") from None


def _next(first: date) -> date:
    return date(first.year + first.month // 12, first.month % 12 + 1, 1)


def reversals(found: Plan) -> list[str]:
    """Je Storno der Bank ein Satz – eine Zahlung dazu bucht ein Mensch zurück."""
    return [f"Storno der Bank vom {clock.day(x.booked_on)}: {p.statement.currency} {_shown(x, p)}"
            f"{f', {x.party}' if x.party else ''}. Unter «Bank» als «Zurückgekommen» erklären: was damit bezahlt war, ist danach wieder offen."
            for p in found.parts for _, x in p.new if x.reversal]


def _shown(x: bank.Line, p: Part) -> str:
    from ..domain.currency import shown
    return shown(x.amount, p.statement.currency)
