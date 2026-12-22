"""►►► **Der Jahresabschluss – EINE Stelle** (Buchhaltung 4; reine Regeln ``domain/year``, Stichtag ``services/inventory``). ◄◄◄

Das ERP rechnet zu jedem Punkt einen Vorschlag und zeigt, woraus; der Mensch sagt «Stimmt» oder nennt seinen Betrag mit Grund. Daraus
folgen Bilanz, Erfolgsrechnung und Anhang. **Ändert sich ein Vorschlag, geht sein Punkt wieder auf** – eine alte Zahl steht nie still
in der Jahresrechnung.

Der Weg: offen → Papier (``make_paper``) → von Hand unterschrieben (der Scan löst das Papier ab, OR 958 Abs. 3) → genehmigt
(``approve``, OR 804). Unterschrieben heisst: keine Zeile ändert sich mehr. Vor der Genehmigung lässt sich mit Grund neu öffnen.

Gespeichert sind nur die Entscheide (``year_entries``) und die Ereignisse ``books.year`` · ``books.year_open`` · ``books.approved``.
Nur der Admin (``policy`` «costs»).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import cached_property
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock, locks, reading
from ..domain import accounts as ac
from ..domain import currency as cur
from ..domain import money, payroll, policy
from ..domain import vat_return as vr
from ..domain import words
from ..domain import year as dy
from ..domain.errors import Conflict, Invalid, NotFound
from ..domain.number import decimal as decimal_of
from ..models import CompanySettings, Document, DocumentRef, Log, MoneyEvent, UserProfile, VatRelease, YearEntry
from . import (documents, log, objects, payroll_final, record_labels, sites, tasks, time_book)
from .inventory import Inventory
from .ledger import Book
from .ledger_close import end_of

ZERO = Decimal(0)
NOTES, FIELD, STOCK_FIELD = "notes", "books.year", "books.inventory"
MADE, OPENED, APPROVED = "books.year", "books.year_open", "books.approved"
#: Unter diesem Betrag schlägt das ERP keine Rechnung über Neujahr vor (**unsere** Grenze; von Hand geht jeder Betrag).
SMALL = Decimal(500)
#: Diese Kosten gelten oft über Neujahr hinaus.
AHEAD_KINDS = ("rent", "insurance", "leasing", "it", "vehicle")
REASON_MAX = 200
#: In diesen Zuständen ändert sich keine Zeile mehr.
FIXED = ("signed", "approved")


# ---------------------------------------------------------------------------
# Der Stand eines Jahres
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Paper:
    """Die Jahresrechnung auf Papier: ``none`` · ``waiting`` (gedruckt, noch nicht unterschrieben) · ``changed`` · ``signed`` ·
    ``approved``."""

    state: str = "none"
    document: Optional[int] = None
    signed: Optional[int] = None
    approved: Optional[dict] = None


def papers(db: Session, company: int) -> dict[int, tuple[Paper, Optional[str]]]:
    """Je Jahr das gültige Papier und seine Prüfsumme – aus den Ereignissen."""
    made: dict[int, dict] = {}
    approved: dict[int, dict] = {}
    for event, p in db.query(Log.event, Log.payload).filter(
            Log.object_id == company, Log.event.in_([MADE, OPENED, APPROVED])).order_by(Log.id):
        if event == MADE:
            made[p["year"]] = p
        elif event == OPENED:
            made.pop(p["year"], None)
        else:
            approved[p["year"]] = p
    docs = {d.object_id: d for d in db.query(Document).filter(Document.object_id.in_([p["document"] for p in made.values()]),
                                                              Document.deleted_at.is_(None))} if made else {}
    at = documents.hanging_at(db, [d.id for d in docs.values()]) if docs else {}
    out = {}
    for year, p in made.items():
        doc = docs.get(p["document"])
        if doc is not None:
            scan = at[doc.id]
            state = "approved" if year in approved else "signed" if scan else "waiting"
            out[year] = (Paper(state, doc.object_id, scan, approved.get(year)), p["digest"])
    return out


@dataclass
class Row:
    """Eine Zeile hinter einem Vorschlag, oder ein Vorschlag für eine Zeile über Neujahr."""

    text: str
    amount: Optional[Decimal] = None
    object_id: Optional[int] = None
    kind: Optional[str] = None
    ref: Optional[str] = None
    account: Optional[int] = None
    extra: Decimal = ZERO


@dataclass
class Proposal:
    """Was das ERP zu einem Punkt vorschlägt, woraus, und was darin fehlt."""

    amount: Optional[Decimal] = None
    rows: list[Row] | None = None
    gaps: list[str] | None = None
    #: Woran man merkt, dass sich der Vorschlag geändert hat.
    mark: str = ""


class Year:
    """►►► **Ein Geschäftsjahr einer Gesellschaft** – Buch, Entscheide, Vorschläge. ◄◄◄"""

    def __init__(self, db: Session, company: CompanySettings, year: Optional[int] = None) -> None:
        self.db, self.company, self.nr = db, company, company.object_id
        self.book = Book(db, company)
        self.papers = papers(db, self.nr)
        self.years = self._years()
        self.year = year or self._current()
        if self.years and self.year not in self.years:
            raise NotFound(f"Ein Geschäftsjahr {self.year} gibt es bei dieser Gesellschaft nicht.")
        self.end, self.month = dy.end_of(self.year), date(self.year, 12, 1)

    def _years(self) -> list[int]:
        """Von der ersten Buchung bis heute – ein Jahr erscheint ab dem 1. Dezember."""
        first = min((p.period for p in self.book.derived), default=None)
        if first is None:
            return []
        now = clock.today()
        last = now.year if now.month == 12 else now.year - 1
        return [y for y in range(self.book.year_of(first), last + 1) if self.book.year_of(date(y, 12, 31)) == y]

    def _current(self) -> int:
        """Das älteste, das noch nicht genehmigt ist."""
        return next((y for y in self.years if y not in self.papers or self.papers[y][0].state != "approved"),
                    self.years[-1] if self.years else clock.today().year)

    # ─── Entscheide ─────────────────────────────────────────────────────────────────────────────────

    @cached_property
    def entries(self) -> list[YearEntry]:
        return self.book.entries.get(self.year, [])

    def entry(self, item: str) -> Optional[YearEntry]:
        return next((e for e in self.entries if e.item == item), None)

    @cached_property
    def notes(self) -> dict[str, Any]:
        found = self.entry(NOTES)
        return dict(found.data) if found is not None else {}

    @cached_property
    def refs(self) -> set[str]:
        return {e.ref for e in self.entries if e.ref}

    @cached_property
    def paper(self) -> Paper:
        found = self.papers.get(self.year)
        if found is None:
            return Paper()
        paper, digest = found
        return Paper("changed", paper.document) if paper.state == "waiting" and digest != self.digest() else paper

    def digest(self) -> str:
        """Worauf die Jahresrechnung steht: der festgeschriebene Dezember, jeder Entscheid bis zu diesem Jahr, das erste Jahr."""
        closing = next((c.sha256 for c in self.book.closings if c.month == self.month), None)
        rows = [[e.id, e.item, str(e.amount), e.debit, e.credit, e.back, e.data] for y, found in self.book.entries.items()
                if y <= self.year for e in found]
        return dy.digest(closing, rows, self.company.first_year_start, self.company.first_year_end)

    # ─── Salden ─────────────────────────────────────────────────────────────────────────────────────

    @cached_property
    def saldo(self) -> dict[int, Decimal]:
        """Jedes Konto am 31. Dezember; Gewinn und Verlust früherer Jahre stehen auf dem Vortrag."""
        out: dict[int, Decimal] = defaultdict(lambda: ZERO)
        start = self.book.start_of(self.year)
        for p in self.book.shown:
            if p.period <= self.month:
                out[ac.CARRIED if ac.side_of(p.account) == ac.PROFIT and p.period < start else p.account] += p.chf
        return {a: chf for a, chf in out.items() if chf}

    @cached_property
    def result(self) -> dict[int, Decimal]:
        return {a: chf for a, chf in self.saldo.items() if ac.side_of(a) == ac.PROFIT}

    @property
    def profit(self) -> Decimal:
        return -sum(self.result.values(), ZERO)

    @property
    def equity(self) -> Decimal:
        return self.profit - sum((chf for a, chf in self.saldo.items() if ac.side_of(a) == ac.EQUITY), ZERO)

    # ─── Vorschläge ─────────────────────────────────────────────────────────────────────────────────

    @cached_property
    def inventory(self) -> Inventory:
        late = frozenset(int(r[1:]) for r in self.refs if r.startswith("e"))
        return Inventory(self.book, self.year, late)

    @cached_property
    def proposals(self) -> dict[str, Proposal]:
        found = {dy.STOCK: self._stock(), dy.WIP: self._wip(), dy.CUTOFF: self._cutoff(), dy.HOLIDAY: self._holiday(),
                 dy.DOUBTFUL: self._doubtful(), dy.TAX: self._tax()}
        for p in found.values():
            p.mark = p.mark or ("" if p.amount is None else str(p.amount))
        return found

    def _stock(self) -> Proposal:
        rows = [Row(words.joined([i.name, f"{i.rest.normalize():f} {i.unit}".strip(), f"Los {i.lot}" if i.lot else ""]), i.value, i.object_id)
                for i in self.inventory.stock]
        without = [objects.obj_nr(i.object_id) for i in self.inventory.stock if i.value is None]
        gaps = [f"{len(without)} Stück ohne Preis (zuerst {without[0]}) – sie zählen hier nicht mit."] if without else []
        return Proposal(sum((r.amount or ZERO for r in rows), ZERO), rows, gaps, mark=self._mark(rows, gaps))

    def _wip(self) -> Proposal:
        jobs = [j for j in self.inventory.jobs if f"o{j.order.object_id}" not in self.refs]
        rows = [Row(words.joined([j.title, f"Preis {cur.shown(j.price, 'CHF')}" if j.price is not None and j.price < j.cost else ""]),
                    j.value, j.order.object_id) for j in jobs]
        gaps = [f"{j.title}: {', '.join(j.gaps)}." for j in jobs if j.gaps]
        return Proposal(sum((j.value for j in jobs), ZERO), rows, gaps, mark=self._mark(rows, gaps))

    @staticmethod
    def _mark(rows: list[Row], gaps: list[str]) -> str:
        """Betrag und Lücken – ein anderer Name ändert nichts."""
        return dy.digest([[r.object_id, str(r.amount)] for r in rows], len(gaps))[:16]

    def _cutoff(self) -> Proposal:
        rows = [r for r in [*self._late(), *self._ahead(), *self._unbilled()] if r.ref not in self.refs]
        return Proposal(None, rows, [], mark=dy.digest(sorted(r.ref or "" for r in rows))[:16])

    def _cost_account(self, source: str) -> Optional[int]:
        found = [(p.chf, p.account) for p in self.book.derived if p.source == source and ac.side_of(p.account) == ac.PROFIT]
        return max(found)[1] if found else None

    def _supplier_rows(self, kind: str, events: list[MoneyEvent], amount: bool) -> list[Row]:
        names = record_labels.labels(self.db, {self.book.vouchers[e.voucher_id].party_object_id for e in events})
        out = []
        for e in events:
            account, net = self._cost_account(f"e{e.id}"), sum((ln.net_chf for ln in self.book.lines[e.id]), ZERO)
            if account is None or net < SMALL:
                continue
            party = self.book.vouchers[e.voucher_id].party_object_id
            out.append(Row(words.joined([names[party].name if party in names else "", f"Rechnung vom {clock.day(e.doc_date)}",
                                         cur.shown(net, "CHF")]), net if amount else None, self.book.about[f"e{e.id}"].object_id,
                           kind, f"e{e.id}", account))
        return out

    def _bills(self) -> list[MoneyEvent]:
        gone = {e.reverses_id for e in self.book.events if e.reverses_id}
        return [e for e in self.book.events if e.kind == money.SUPPLIER_INVOICE and e.id not in gone and e.voucher_id in self.book.vouchers
                and self.book.vouchers[e.voucher_id].cost_kind != "asset"]

    def _late(self) -> list[Row]:
        """Rechnungen, die im neuen Jahr gebucht sind, datiert bis Ende Februar – der Mensch sagt, welche ins alte gehören."""
        until = date(self.year + 1, 3, 1)
        return self._supplier_rows(dy.LATE, [e for e in self._bills() if e.period > self.month and e.doc_date < until], True)

    def _ahead(self) -> list[Row]:
        """Bezahltes, das oft über Neujahr hinaus gilt: je Lieferant die letzte Rechnung des Jahres."""
        last: dict[int, MoneyEvent] = {}
        for e in self._bills():
            if (self.book.vouchers[e.voucher_id].cost_kind in AHEAD_KINDS and e.period <= self.month
                    and e.doc_date.year == self.year):
                last[e.voucher_id] = e
        return self._supplier_rows(dy.PREPAID, list(last.values()), False)

    def _unbilled(self) -> list[Row]:
        return [Row(words.joined([j.title, "fertig, noch keine Schlussrechnung"]), j.price, j.order.object_id, dy.UNBILLED,
                    f"o{j.order.object_id}", ac.SALES, j.deposits) for j in self.inventory.jobs if j.finished and j.price]

    def _holiday(self) -> Proposal:
        """►► **Offene Ferien und Stunden** zum Stundenlohn, mit den Beiträgen der Firma – je Person nie unter 0. ◄◄"""
        wages, social = (max(self.result_before.get(a, ZERO), ZERO) for a in (ac.WAGE, ac.WAGE_SOCIAL))
        share = social / wages if wages else ZERO
        rows, gaps = [], []
        for person in self.db.query(UserProfile).filter(UserProfile.company_object_id == self.nr).order_by(UserProfile.id):
            book = time_book.load(self.db, person)
            contract = time_book.contract_on(book, self.end)
            if contract is None:
                continue
            hours, vacation = payroll_final.closing(book, self.end)
            minutes = max(hours + vacation, 0)
            rate = payroll.hourly(Decimal(contract.monthly_wage), contract.weekly_minutes, bool(contract.thirteenth))
            if minutes:
                rows.append(Row(words.joined([person.display_name or "", f"{minutes / 60:.1f} Stunden"]),
                                (rate * minutes / 60 * (1 + share)).quantize(dy.CENT), person.object_id))
        if rows and not share:
            gaps.append("Noch keine Sozialversicherungen gebucht – der Betrag ist ohne sie gerechnet.")
        return Proposal(sum((r.amount for r in rows), ZERO), rows, gaps)

    @cached_property
    def result_before(self) -> dict[int, Decimal]:
        """Was ohne die Entscheide dieses Jahres dasteht."""
        return dict(self._before.saldo)

    @cached_property
    def _before(self) -> dy.Before:
        return self.book.before(self.year, [p for y, found in self.book.layers.items() if y < self.year for p in found])

    def _doubtful(self) -> Proposal:
        """Kein Betrag – aber welche Rechnungen am Jahresende seit über drei Monaten offen waren."""
        rows = []
        for s in self.book.open_at(self.month):
            v = self.book.vouchers[s.voucher]
            bills = [e for e in self.book.events if e.voucher_id == v.id and e.kind in money.INVOICE_KINDS and e.period <= self.month]
            if v.direction == "in" and s.chf > money.TOLERANCE and bills and (self.end - bills[-1].doc_date).days > 90:
                rows.append(Row(f"Offen seit {clock.day(bills[-1].doc_date)}", s.chf, self.book.about[f"e{bills[-1].id}"].object_id))
        return Proposal(None, rows, [], mark=str(len(rows)))

    def _tax(self) -> Proposal:
        """Die Steuer aus dem Gewinn vor Steuern, nach Abzug der Verluste der sieben Jahre davor."""
        before = self.profit + self.result.get(ac.INCOME_TAX, ZERO)
        lost = ZERO
        for y in range(self.year - 7, self.year):
            of_year = -sum((p.chf for p in self.book.shown if ac.side_of(p.account) == ac.PROFIT
                            and self.book.year_of(p.period) == y), ZERO)
            lost = max(lost - of_year, ZERO)
        canton = (self.company.time_rules or {}).get("canton")
        due = dy.tax_of(before, lost, canton)
        rows = [Row("Gewinn vor Steuern", before)] + ([Row("Verluste aus Vorjahren", -lost)] if lost else [])
        if due:
            rows.append(Row("Bund und Kanton St. Gallen, Stand 2026", due))
        gaps = [] if due is not None else [
            f"Für den Kanton {canton} kennt das ERP keinen Satz – den Betrag sagt der Treuhänder." if canton else
            "Der Kanton der Gesellschaft fehlt – er steht bei ihren Feiertagen."]
        return Proposal(due, rows, gaps, mark=str(before - lost))

    # ─── Was noch fehlt ─────────────────────────────────────────────────────────────────────────────

    @property
    def needs_rate(self) -> bool:
        return bool(self.book.foreign_at(self.month))

    def state_of(self, item: str) -> str:
        """``open`` · ``again`` (seither rechnet das ERP anders) · ``done``."""
        found, proposal = self.entry(item), self.proposals.get(item)
        if found is None:
            return "open"
        return "again" if proposal is not None and found.data.get("mark") != proposal.mark else "done"

    @property
    def locked(self) -> bool:
        """Unterschrieben – oder ein späteres Jahr baut schon darauf auf."""
        return self.paper.state in FIXED or any(y > self.year and p.state in FIXED for y, (p, _) in self.papers.items())

    @cached_property
    def before(self) -> list[str]:
        """Was ausserhalb der Liste noch fehlt: das Jahr vorbei, die Monate festgeschrieben, das Vorjahr fertig, die MWST freigegeben."""
        out = []
        if self.end >= clock.today():
            out.append(f"Das Geschäftsjahr läuft noch bis {clock.day(self.end)}.")
        if self.book.last is None or self.book.last < self.month:
            upto = clock.day(end_of(self.book.last)) if self.book.last else "noch gar nicht"
            out.append(f"Zuerst alle Monate bis Dezember {self.year} abschliessen und festschreiben (heute: {upto}).")
        past = self.year - 1
        if past in self.years and (past not in self.papers or self.papers[past][0].state not in FIXED):
            out.append(f"Zuerst die Jahresrechnung {past} unterschreiben.")
        return out + self._vat_missing()

    @cached_property
    def halts(self) -> list[str]:
        """►►► **Was vor der Jahresrechnung noch fehlt** – je ein Satz: ``before`` und jeder offene Punkt der Liste. ◄◄◄"""
        out = [*self.before]
        needed = [*dy.NEEDED, *([dy.RATE] if self.needs_rate else [])]
        for key, item in dy.ITEMS.items():
            state = self.state_of(key) if key in needed else "done"
            if state != "done":
                out.append(f"«{item.word}» ist noch offen." if state == "open" else f"«{item.word}» rechnet heute anders – noch einmal ansehen.")
        missing = notes_problem(self.notes)
        return [*out, missing[1]] if missing else out

    def _vat_missing(self) -> list[str]:
        """Die MWST-Quartale des Kalenderjahrs, die nicht freigegeben sind."""
        if self.year < 2027 or not (self.company.vat_number or "").strip():
            return []
        done = {q for (q,) in self.db.query(VatRelease.quarter).filter(VatRelease.company_object_id == self.nr)}
        left = [vr.quarter_of(q) for q in (date(self.year, m, 1) for m in (1, 4, 7, 10)) if q not in done]
        return [f"Zuerst die MWST freigeben: {', '.join(left)}."] if left else []

    @cached_property
    def capital_loss(self) -> bool:
        return self.equity < dy.capital_limit(self.saldo)

    def short(self) -> dict[int, Decimal]:
        return {int(k): Decimal(str(v)) for k, v in (self.notes.get("short") or {}).items()}

    def vat_check(self) -> Optional[tuple[Decimal, Decimal]]:
        """►► **Umsatz der Buchhaltung gegen die MWST** (Umsatzabstimmung, MWSTG 72) – (Buchhaltung, Ziffer 200 minus 235) des
        Kalenderjahrs; der Unterschied hat einen Grund oder ist ein Fehler. ◄◄"""
        last: dict[date, dict] = {}
        for row in self.db.query(VatRelease).filter(VatRelease.company_object_id == self.nr, VatRelease.quarter >= date(self.year, 1, 1),
                                                    VatRelease.quarter <= self.end).order_by(VatRelease.n):
            last[row.quarter] = row.data
        if len(last) < 4:
            return None
        boxes: dict[str, Decimal] = defaultdict(lambda: ZERO)
        for data in last.values():
            for ln in data["lines"]:
                if ln["box"] in ("200", "235"):
                    boxes[ln["box"]] += abs(Decimal(str(ln["net"] or 0)))
        booked = -sum((p.chf for p in self.book.postings if p.period.year == self.year
                       and p.account in (ac.SALES, ac.OTHER_INCOME, ac.DISCOUNT, ac.LOST, ac.DEPOSITS)), ZERO)
        return booked, boxes["200"] - boxes["235"]


# ---------------------------------------------------------------------------
# Entscheiden
# ---------------------------------------------------------------------------

def _open(db: Session, actor: UserProfile, object_id: int, year: int) -> Year:
    """Das Jahr zum Ändern: gesperrt gelesen, und nur, solange nichts unterschrieben ist."""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id)
    locks.xact(db, locks.JOURNAL, company.object_id)
    found = Year(db, company, year)
    if not found.years:
        raise Conflict("Bei dieser Gesellschaft ist noch nichts gebucht.", code="empty")
    if found.locked:
        raise Conflict(f"Die Jahresrechnung {year} ist unterschrieben – zuerst mit Grund neu öffnen.", code="signed")
    return found


def _save(y: Year, actor: UserProfile, item: str, old: Optional[YearEntry] = None, **more: Any) -> YearEntry:
    row = YearEntry(company_object_id=y.nr, year=y.year, item=item, replaces_id=old.id if old is not None else None, created_by=actor.id,
                    **{"amount": ZERO, "reason": "", "data": {}, **more})
    y.db.add(row)
    y.db.flush()
    return row


def _number(raw: Optional[str], field: str, places: int) -> Decimal:
    try:
        value = decimal_of(raw)
    except ValueError as e:
        raise Invalid(str(e), field=field) from e
    if value is None or value < 0 or value >= Decimal(10) ** 11:
        raise Invalid("Bitte einen Betrag angeben, 0 oder mehr.", field=field)
    if value != value.quantize(Decimal(1).scaleb(-places)):
        raise Invalid(f"Höchstens {places} Stellen nach dem Punkt.", field=field)
    return value


def _amount(raw: Optional[str], field: str = "amount") -> Decimal:
    return _number(raw, field, 2)


def _reason(raw: Optional[str], need: Optional[str] = None) -> str:
    text = " ".join((raw or "").split())
    if need and not text:
        raise Invalid(need, field="reason")
    if len(text) > REASON_MAX:
        raise Invalid(f"Höchstens {REASON_MAX} Zeichen.", field="reason")
    return text


def decide(db: Session, actor: UserProfile, object_id: int, year: int, item: str, *, amount: Optional[str] = None,
           reason: Optional[str] = None) -> None:
    """►►► **Einen Punkt entscheiden** ◄◄◄ – ohne Betrag gilt der Vorschlag («Stimmt»); ein eigener Betrag trägt seinen Grund."""
    if item not in dy.ITEMS or item == dy.FREE:
        raise NotFound(f"Den Punkt «{item}» gibt es im Jahresabschluss nicht.")
    y = _open(db, actor, object_id, year)
    it, proposal = dy.ITEMS[item], y.proposals.get(item, Proposal())
    data: dict[str, Any] = {"mark": proposal.mark}
    if item == dy.CUTOFF:
        value, why = ZERO, _reason(reason)
    elif item == dy.RATE:
        rate = _number(amount, "amount", 6)
        if not Decimal("0.5") <= rate <= Decimal(2):
            raise Invalid("Der Kurs sagt, wie viele Franken ein Euro kostet, z. B. 0.9315.", field="amount")
        value, why = ZERO, _reason(reason, "Woher ist der Kurs? (z. B. Kursliste der ESTV per 31. Dezember)")
        data["extra"] = str(rate)
    else:
        value = proposal.amount if amount is None else _amount(amount)
        if value is None:
            raise Invalid(f"«{it.word}»: Dazu macht das ERP keinen Vorschlag – bitte den Betrag angeben (oder 0).", field="amount")
        own = value != (proposal.amount if proposal.amount is not None else ZERO)
        why = _reason(reason, "Woher ist der Betrag? Ein Satz genügt." if own else None)
        data["proposal"] = None if proposal.amount is None else str(proposal.amount)
    _save(y, actor, item, y.entry(item), amount=value, reason=why, data=data)


def add_row(db: Session, actor: UserProfile, object_id: int, year: int, *, kind: str, amount: str, reason: str,
            account: Optional[int] = None, debit: Optional[int] = None, credit: Optional[int] = None, back: bool = False,
            ref: Optional[str] = None) -> None:
    """►► **Eine Zeile über Neujahr oder eine Buchung des Treuhänders** ◄◄ – jede mit Grund."""
    if kind not in dy.ROWS and kind != dy.FREE:
        raise Invalid(f"Eine Zeile «{kind}» gibt es nicht.", field="kind")
    y = _open(db, actor, object_id, year)
    value = _amount(amount)
    if value <= 0:
        raise Invalid("Der Betrag ist grösser als 0.", field="amount")
    source = None
    if ref:
        source = next((r for r in y.proposals[dy.CUTOFF].rows or [] if r.ref == ref and r.kind == kind), None)
        if source is None:
            raise Conflict("Dieser Vorschlag ist schon übernommen oder gilt nicht mehr.", code="stale")
        account = account or source.account
    more: dict[str, Any] = {}
    if kind in (dy.LATE, dy.PREPAID):
        if account not in cost_accounts():
            raise Invalid("Welche Kosten sind es? Bitte eine Zeile der Liste wählen.", field="account")
        more = {"debit" if kind == dy.LATE else "credit": account}
    elif kind == dy.FREE:
        why = ac.hand_problem(debit or 0, credit or 0)
        if why:
            raise Invalid(why[1], field=why[0])
        more = {"debit": debit, "credit": credit, "back": back}
    if source is not None and source.extra:
        more["data"] = {"extra": str(min(source.extra, value))}
    _save(y, actor, kind, amount=value, reason=_reason(reason, "Was ist es? Ein paar Worte genügen."), ref=ref, **more)


def cost_accounts() -> list[int]:
    """Die Konten der laufenden Kosten – zur Wahl bei Rechnungen über Neujahr."""
    return [n for n, a in ac.ACCOUNTS.items() if a.group in ("material", "staff", "running", "finance") and n not in (ac.RATES, ac.RISK)]


def remove_row(db: Session, actor: UserProfile, object_id: int, year: int, row_id: int) -> None:
    """Eine Zeile entfernen – sie bleibt gespeichert, gilt aber nicht mehr."""
    y = _open(db, actor, object_id, year)
    old = next((e for e in y.entries if e.id == row_id and (e.item in dy.ROWS or e.item == dy.FREE)), None)
    if old is None:
        raise NotFound(f"Die Zeile «{row_id}» gibt es in diesem Jahresabschluss nicht.")
    _save(y, actor, old.item, old, data={"gone": True})


# ---------------------------------------------------------------------------
# Die Angaben zum Anhang
# ---------------------------------------------------------------------------

def notes_problem(notes: dict[str, Any]) -> Optional[tuple[str, str]]:
    """►► **Was im Anhang noch fehlt** (OR 959c) – (Feld, Satz) oder ``None``. ◄◄"""
    if not notes:
        return "staff", "Die Angaben zum Anhang fehlen noch."
    if notes.get("staff") not in dy.STAFF:
        return "staff", "Anhang: Wie viele Vollzeitstellen waren es im Jahr?"
    answers = notes.get("answers") or {}
    for key, q in dy.QUESTIONS.items():
        got = answers.get(key)
        if got is None:
            return f"answers.{key}", f"Anhang: «{q.ask}» ist noch nicht beantwortet."
        if got.get("yes") and not (got.get("text") or "").strip():
            return f"answers.{key}", f"Anhang: Zu «{q.word}» gehört ein Satz."
    if notes.get("audit") is None:
        return "audit", "Anhang: Verzichtet die Firma auf eine Revisionsstelle?"
    return None


def set_notes(db: Session, actor: UserProfile, object_id: int, year: int, notes: dict[str, Any]) -> None:
    """Die Angaben zum Anhang – ganz, wie sie auf der Karte stehen."""
    y = _open(db, actor, object_id, year)
    why = notes_problem(notes)
    if why:
        raise Invalid(why[1], field=why[0])
    short = {}
    for key, raw in (notes.get("short") or {}).items():
        if key not in {str(a) for a in dy.SPLIT}:
            raise Invalid(f"Konto {key} hat keinen kurzfristigen Teil.", field="short")
        value, owed = _amount(str(raw), "short"), max(-y.saldo.get(int(key), ZERO), ZERO)
        if value > owed:
            raise Invalid(f"«{ac.ACCOUNTS[int(key)].name}» sind nur {cur.shown(owed, 'CHF')}.", field="short")
        short[key] = str(value)
    if (y.saldo.get(831) or y.saldo.get(841)) and not notes["answers"]["special"]["yes"]:
        raise Invalid("Es ist etwas Einmaliges oder Betriebsfremdes gebucht – das Gesetz verlangt einen Satz dazu.",
                      field="answers.special")
    _save(y, actor, NOTES, y.entry(NOTES), data={**notes, "short": short})


def set_first_year(db: Session, actor: UserProfile, object_id: int, start: Optional[date], end: Optional[date]) -> None:
    """►► **Das erste Geschäftsjahr** – vom Eintrag im Handelsregister bis zum 31. Dezember, höchstens 23 Monate. ◄◄"""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id)
    locks.xact(db, locks.JOURNAL, company.object_id)
    if any(p.state in FIXED for p, _ in papers(db, company.object_id).values()):
        raise Conflict("Es ist schon eine Jahresrechnung unterschrieben – das erste Geschäftsjahr steht fest.", code="signed")
    if (start is None) != (end is None):
        raise Invalid("Beginn und Ende gehören zusammen.", field="end" if end is None else "start")
    if start is not None and end is not None:
        if (end.month, end.day) != (12, 31):
            raise Invalid("Ein Geschäftsjahr endet hier immer am 31. Dezember.", field="end")
        if not 0 <= end.year - start.year <= 1 or start >= end:
            raise Invalid("Das erste Geschäftsjahr endet im Jahr der Gründung oder am 31. Dezember danach.", field="end")
        if db.query(YearEntry.id).filter(YearEntry.company_object_id == company.object_id, YearEntry.year < end.year).first():
            raise Conflict(f"Für {end.year - 1} gibt es schon Entscheide im Jahresabschluss.", code="decided")
    company.first_year_start, company.first_year_end = start, end
    db.flush()


# ---------------------------------------------------------------------------
# Unterschreiben, neu öffnen, genehmigen
# ---------------------------------------------------------------------------

def make_paper(db: Session, actor: UserProfile, object_id: int, year: int) -> Document:
    """►►► **Die Jahresrechnung drucken** – mit dem Inventar; erst, wenn nichts mehr offen ist. ◄◄◄"""
    from . import year_paper
    y = _open(db, actor, object_id, year)
    if y.halts:
        raise Conflict(y.halts[0], code="halt")
    if y.paper.state == "waiting":
        raise Conflict("Genau diese Jahresrechnung liegt schon zum Unterschreiben da.", code="same")
    n = db.query(Log.id).filter(Log.event == MADE, Log.object_id == y.nr, Log.payload["year"].astext == str(year)).count() + 1
    year_paper.file(y, actor, "Inventar", year_paper.inventory(y, actor), n, STOCK_FIELD, f"books:inventory-{year}-{n}")
    doc = year_paper.file(y, actor, "Jahresrechnung", year_paper.accounts(y, actor), n, FIELD, f"books:year-{year}-{n}")
    log.event(db, MADE, y.nr, {"year": year, "document": doc.object_id, "digest": y.digest()})
    return doc


def reopen(db: Session, actor: UserProfile, object_id: int, year: int, reason: str) -> None:
    """Eine unterschriebene Jahresrechnung neu öffnen – vor der Genehmigung, solange das nächste Jahr nicht unterschrieben ist."""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id)
    locks.xact(db, locks.JOURNAL, company.object_id)
    found = papers(db, company.object_id)
    state = found[year][0].state if year in found else "none"
    if state == "approved":
        raise Conflict(f"Die Jahresrechnung {year} ist genehmigt – eine Korrektur gehört ins laufende Jahr.", code="approved")
    if state != "signed":
        raise Conflict(f"Die Jahresrechnung {year} ist nicht unterschrieben – sie lässt sich so ändern.", code="open")
    later = [y for y, (p, _) in found.items() if y > year and p.state in FIXED]
    if later:
        raise Conflict(f"Die Jahresrechnung {later[0]} baut darauf auf und ist schon unterschrieben.", code="later")
    log.event(db, OPENED, company.object_id, {"year": year, "document": found[year][0].document,
                                              "reason": _reason(reason, "Warum? Der Grund gehört dazu.")})


def approve(db: Session, actor: UserProfile, object_id: int, year: int, day: date, review: Optional[int] = None) -> None:
    """►►► **Genehmigt an der Gesellschafterversammlung** (OR 804) ◄◄◄ – dabei geht der gesetzliche Teil des Gewinns in die Reserve;
    der Rest bleibt in der Firma. Bei Kapitalverlust nur mit dem Bericht der Revisionsstelle (OR 725a)."""
    from . import ledger_view
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id)
    locks.xact(db, locks.JOURNAL, company.object_id)
    y = Year(db, company, year)
    if y.paper.state != "signed":
        raise Conflict("Genehmigen lässt sich nur eine unterschriebene Jahresrechnung." if y.paper.state != "approved"
                       else f"Die Jahresrechnung {year} ist schon genehmigt.", code="state")
    if not y.end < day <= clock.today():
        raise Invalid(f"Der Tag der Versammlung liegt zwischen dem {clock.day(y.end)} und heute.", field="day")
    if y.capital_loss and review is None:
        raise Invalid("Mehr als die Hälfte des Kapitals ist weg: Vor der Genehmigung prüft ein zugelassener Revisor die Jahresrechnung. "
                      "Bitte seinen Bericht ablegen und hier wählen.", field="review")
    if review is not None:
        documents.readable(db, review, actor)
    due = dy.reserve_of(y.profit, y.saldo)
    if due:
        ledger_view.rebook(db, actor, y.nr, day=day, debit=ac.CARRIED, credit=ac.RESERVE, amount=due,
                           reason=f"Gesetzliche Reserve aus dem Gewinn {year}")
    log.event(db, APPROVED, y.nr, {"year": year, "day": day.isoformat(), "document": y.paper.document, "review": review})


def _frozen(db: Session, doc: Document) -> Optional[str]:
    """Unterschrieben bleibt sie, wie sie ist – ein erst gedrucktes Papier löst der unterschriebene Scan ab."""
    mine = db.query(DocumentRef.document_id).filter(DocumentRef.object_id == doc.object_id, DocumentRef.is_active)
    numbers = [str(doc.object_id), *(str(nr) for (nr,) in db.query(Document.object_id).filter(Document.id.in_(mine)))]
    held = db.query(Log.object_id, Log.payload).filter(Log.event == MADE, Log.payload["document"].astext.in_(numbers)).first()
    if held is None:
        return None
    paper = papers(db, held.object_id).get(held.payload["year"], (Paper(), None))[0]
    return ("Das ist eine unterschriebene Jahresrechnung – sie bleibt, wie sie ist. Neu öffnen lässt sie sich an der Gesellschaft."
            if paper.state in FIXED and str(paper.document) in numbers else None)


documents.FROZEN.append(_frozen)


# ---------------------------------------------------------------------------
# Was der Block «Jahresabschluss» zeigt
# ---------------------------------------------------------------------------

def _rows_out(rows: Optional[list[Row]]) -> list[dict[str, Any]]:
    return [{"text": r.text, "amount": r.amount, "object_id": r.object_id, "kind": r.kind, "ref": r.ref, "account": r.account}
            for r in rows or []]


def _card(y: Year, key: str) -> dict[str, Any]:
    it, found, proposal = dy.ITEMS[key], y.entry(key), y.proposals.get(key, Proposal())
    kinds = tuple(dy.ROWS) if key == dy.CUTOFF else (dy.FREE,) if key == dy.FREE else ()
    mine = [e for e in y.entries if e.item in kinds]
    amount = found.data.get("extra") if key == dy.RATE and found else found.amount if found and it.account or found and key == dy.TAX else None
    return {"item": key, "word": it.word, "text": it.text, "state": "done" if key == dy.FREE or y.locked else y.state_of(key), "amount": amount,
            "reason": found.reason or None if found else None, "proposal": proposal.amount, "sources": _rows_out(proposal.rows),
            "gaps": proposal.gaps or [], "rows": [{"id": e.id, "kind": e.item, "word": dy.ROWS[e.item].word if e.item in dy.ROWS else
                                                   f"Von «{ac.ACCOUNTS[e.credit].name}» auf «{ac.ACCOUNTS[e.debit].name}»",
                                                   "amount": e.amount, "text": e.reason, "back": dy.goes_back(as_row(e))} for e in mine]}


def as_row(e: YearEntry) -> dy.Entry:
    from .ledger import as_entry
    return as_entry(e)


def view(db: Session, actor: UserProfile, object_id: int, year: Optional[int] = None) -> dict[str, Any]:
    """►►► **Der Block «Jahresabschluss»**: die Punkte von oben nach unten, was noch fehlt, das Ergebnis. ◄◄◄"""
    policy.require(actor, "costs")
    company = sites.require_own(db, object_id)
    with reading.once():
        y = Year(db, company, year)
        if not y.years:
            return {"year": None, "years": [], "first_start": company.first_year_start, "first_end": company.first_year_end,
                    "cards": [], "halts": [], "loans": [], "accounts": [], "costs": []}
        keys = [k for k in dy.ITEMS if k != dy.RATE or y.needs_rate]
        check = y.vat_check()
        loans = [{"account": a, "name": ac.ACCOUNTS[a].name, "amount": -y.saldo[a]} for a in dy.SPLIT if y.saldo.get(a, ZERO) < 0]
        return {"year": y.year, "years": y.years[::-1], "end": y.end, "over": y.end < clock.today(),
                "first": y.year == y.years[0], "first_start": company.first_year_start, "first_end": company.first_year_end,
                "due": date(y.year + 1, 6, 30), "cards": [_card(y, k) for k in keys],
                "halts": [] if y.locked else y.before, "profit": y.profit,
                "own": y.equity, "tax": y.result.get(ac.INCOME_TAX, ZERO), "capital_loss": y.capital_loss,
                "reserve": dy.reserve_of(y.profit, y.saldo), "notes": y.notes or None, "loans": loans,
                "notes_done": notes_problem(y.notes) is None,
                "vat_check": {"books": check[0], "vat": check[1]} if check and check[0] != check[1] else None,
                "paper": {"state": y.paper.state, "document": y.paper.document, "signed": y.paper.signed,
                          "approved": (y.paper.approved or {}).get("day")},
                "accounts": [{"account": n, "name": ac.ACCOUNTS[n].name} for n in ac.HAND],
                "costs": [{"account": n, "name": ac.ACCOUNTS[n].name} for n in cost_accounts()]}


def counting(db: Session, actor: UserProfile, object_id: int, year: int) -> tuple[str, bytes]:
    """►► **Die Zählliste**: was laut ERP im Lager ist, mit einer leeren Spalte «Gezählt». ◄◄"""
    from . import vat_package
    policy.require(actor, "costs")
    y = Year(db, sites.require_own(db, object_id), year)
    raw = vat_package.table(["Stück", "Artikel", "Name", "Los", "Laut ERP", "Einheit", "Wert CHF", "Gezählt", "Bemerkung"], [
        [objects.obj_nr(i.object_id), objects.obj_nr(i.article), i.name, i.lot, f"{i.rest.normalize():f}", i.unit,
         None if i.value is None else f"{i.value:.2f}", None, None] for i in y.inventory.stock])
    return f"Zaehlliste-{year}-{objects.obj_nr(y.nr)}.csv", raw


# ---------------------------------------------------------------------------
# Die Aufgabe
# ---------------------------------------------------------------------------

def _tasks(db: Session) -> list[tasks.Task]:
    """►► **«Jahresabschluss»** – ab dem 20. Dezember bis zur Genehmigung: zuerst das Lager (fällig Ende Januar), dann der ganze
    Abschluss (fällig am 30. Juni). ◄◄ Nur Gesellschaften mit Buchungen."""
    now = clock.today()
    year = now.year if (now.month, now.day) >= (12, 20) else now.year - 1
    active = {c.object_id: c for c in sites.selectable_companies(db)}
    firms = {nr for (nr,) in db.query(MoneyEvent.company_object_id).filter(
        MoneyEvent.company_object_id.in_(active), MoneyEvent.period <= date(year, 12, 1)).distinct()}
    done = {(nr, p["year"]) for nr, p in db.query(Log.object_id, Log.payload).filter(Log.event == APPROVED, Log.object_id.in_(firms))}
    counted = {nr for (nr,) in db.query(YearEntry.company_object_id).filter(
        YearEntry.company_object_id.in_(firms), YearEntry.year == year, YearEntry.item == dy.STOCK)}
    out = []
    for nr in sorted(firms):
        first = active[nr].first_year_end
        if (nr, year) not in done and (first is None or first.year <= year):
            day = date(year + 1, 6, 30) if nr in counted else date(year + 1, 1, 31)
            out.append(tasks.Task(key=f"books-year:{nr}:{year}", object_id=nr, part="abschluss", competence=None,
                                  since=tasks.start_of(day), rule="costs"))
    return out


tasks.source(lambda db, staff, now: _tasks(db))
