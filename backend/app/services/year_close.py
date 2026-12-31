"""►►► **Der Jahresabschluss – EINE Stelle** (Buchhaltung 4; reine Regeln ``domain/year``, Stichtag ``services/inventory``). ◄◄◄

Das ERP rechnet zu jedem Punkt einen Vorschlag und zeigt, woraus; der Mensch sagt «Stimmt» oder nennt seinen Betrag mit Grund. Daraus
folgen Bilanz, Erfolgsrechnung und Anhang. **Ändert sich ein Vorschlag, geht sein Punkt wieder auf** – eine alte Zahl steht nie still
in der Jahresrechnung.

Der Weg: offen → Papier (``make_paper``) → von Hand unterschrieben (der Scan löst das Papier ab, OR 958 Abs. 3) → genehmigt
(``approve``, OR 804). Unterschrieben heisst: keine Zeile ändert sich mehr. Vor der Genehmigung lässt sich mit Grund neu öffnen.

Gespeichert sind nur die Entscheide (``year_entries``) und die Ereignisse ``books.year`` · ``books.year_signed`` ·
``books.year_open`` · ``books.approved``.
Nur der Admin (``policy`` «costs»).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import cached_property
from typing import Any, Mapping, Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from ..core import clock, locks, reading
from ..domain import accounts as ac
from ..domain import currency as cur
from ..domain import money, payroll, policy, task_order
from ..domain import payroll_time as rules
from ..domain import vat_return as vr
from ..domain import words
from ..domain import year as dy
from ..domain.errors import Conflict, Invalid, NotFound
from ..domain.number import decimal as decimal_of
from ..models import CompanySettings, Document, DocumentRef, Log, MoneyEvent, UserProfile, VatRelease, YearEntry
from . import (assets, documents, log, objects, payroll_final, payroll_time, record_labels, sites, tasks, time_book)
from .inventory import Inventory
from .ledger import Book
from .ledger_close import end_of

ZERO = Decimal(0)
NOTES, FIELD, STOCK_FIELD = "notes", "books.year", "books.inventory"
MADE, SIGNED, OPENED, APPROVED = "books.year", "books.year_signed", "books.year_open", "books.approved"
#: Unter diesem Betrag schlägt das ERP keine Rechnung über Neujahr vor (**unsere** Grenze; von Hand geht jeder Betrag).
SMALL = Decimal(500)
#: Diese Kosten gelten oft über Neujahr hinaus.
AHEAD_KINDS = ("rent", "insurance", "leasing", "it", "vehicle")
#: Rechnungen dieser Arten sind kein Aufwand: eine Anlage, und die Sozialversicherungen (der Lohnlauf hat sie schon gebucht).
NO_COST = ("asset", "social")
REASON_MAX = 200
#: Ab so viel Unterschied meldet sich die Umsatzabstimmung – darunter ist es Runden (**unsere** Grenze).
CHECK_FROM = Decimal(1)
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
    """►► **Je Jahr das gültige Papier und seine Prüfsumme – nur aus den Ereignissen.** ◄◄ Eine Referenz am Dokument sagt nichts:
    sie lässt sich setzen und lösen; unterschrieben ist, was beim Ablegen des Scans geprüft wurde (``_signed``)."""
    made: dict[int, dict] = {}
    signed: dict[int, dict] = {}
    approved: dict[int, dict] = {}
    for event, p in db.query(Log.event, Log.payload).filter(
            Log.object_id == company, Log.event.in_([MADE, SIGNED, OPENED, APPROVED])).order_by(Log.id):
        if event == MADE:
            made[p["year"]] = p
            signed.pop(p["year"], None)
        elif event == SIGNED:
            signed[p["year"]] = p
        elif event == OPENED:
            made.pop(p["year"], None)
            signed.pop(p["year"], None)
        else:
            approved[p["year"]] = p
    docs = {d.object_id: d for d in db.query(Document).filter(Document.object_id.in_([p["document"] for p in made.values()]),
                                                              Document.deleted_at.is_(None))} if made else {}
    out = {}
    for year, p in made.items():
        doc = docs.get(p["document"])
        if doc is not None:
            scan = signed[year]["scan"] if year in signed else None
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
    #: Der Vorschlag ist kaum richtig: angeboten wird zuerst der eigene Betrag.
    doubt: bool = False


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
        rows = [[y, e.item, str(e.amount), e.debit, e.credit, e.back, e.reason, {k: v for k, v in e.data.items() if k != "mark"}]
                for y, found in self.book.entries.items() if y <= self.year for e in found]
        return dy.digest(closing, sorted(rows, key=str), self.company.first_year_start, self.company.first_year_end)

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

    @cached_property
    def theirs(self) -> str:
        """Woran man merkt, dass sich das Eigentum anderer im Inventar geändert hat – leer ohne solches."""
        found = self.inventory.foreign
        return dy.digest(sorted([i.object_id, i.owner_nr] for i in found))[:16] if found else ""

    def _stock(self) -> Proposal:
        rows = [Row(words.joined([i.name, f"{i.rest.normalize():f} {i.unit}".strip(), f"Los {i.lot}" if i.lot else ""]), i.value, i.object_id)
                for i in self.inventory.stock]
        without = [objects.obj_nr(i.object_id) for i in self.inventory.stock if i.value is None]
        gaps = [f"{len(without)} Stück ohne Preis (zuerst {without[0]}) – sie zählen hier nicht mit."] if without else []
        amount, booked = sum((r.amount or ZERO for r in rows), ZERO), self.stands(dy.STOCK) or ZERO
        doubt = not amount and booked > 0
        if doubt:
            gaps.append(f"In den Büchern steht ein Lager von {cur.shown(booked, 'CHF')}, die Stücke im ERP ergeben CHF 0.00. Bitte zählen und mit "
                        "«Ändern» den Wert eintragen – mit 0 wird alles zu Aufwand.")
        return Proposal(amount, rows, gaps, mark=self._mark(rows, gaps) + (f"-{self.theirs}" if self.theirs else ""), doubt=doubt)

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
        rows = [r for r in [*self._late(), *self._ahead(), *self._unbilled(), *self._again()] if r.ref not in self.refs]
        small = [net for e in self._late_bills() if 0 < (net := self._net(e) - self._there(e)) < SMALL]
        gaps = [f"{len(small)} kleine Rechnungen unter {cur.shown(SMALL, 'CHF')} aus dem Januar und Februar stehen nicht hier, zusammen "
                f"{cur.shown(sum(small, ZERO), 'CHF')}."] if small else []
        return Proposal(None, rows, gaps, mark=dy.digest(sorted(r.ref or "" for r in rows))[:16])

    def _net(self, e: MoneyEvent) -> Decimal:
        return sum((ln.net_chf for ln in self.book.lines[e.id]), ZERO)

    def _cost_account(self, source: str) -> Optional[int]:
        found = [(p.chf, p.account) for p in self.book.derived if p.source == source and ac.side_of(p.account) == ac.PROFIT]
        return max(found)[1] if found else None

    def _there(self, e: MoneyEvent) -> Decimal:
        """Was von dieser Rechnung schon im alten Jahr steht: sie ersetzt eine, die erst nach dem Stichtag gegengebucht ist."""
        return sum((self._net(self.book.by_id[old]) for old, new in self.inventory.corrected.items() if e.id in new), ZERO)

    def _supplier_rows(self, kind: str, events: list[MoneyEvent], amount: bool) -> list[Row]:
        names = record_labels.labels(self.db, {self.book.vouchers[e.voucher_id].party_object_id for e in events})
        out = []
        for e in events:
            account, there = self._cost_account(f"e{e.id}"), self._there(e)
            net = self._net(e) - there
            if account is None or net < SMALL:
                continue
            party = self.book.vouchers[e.voucher_id].party_object_id
            text = words.joined([names[party].name if party in names else "", f"Rechnung vom {clock.day(e.doc_date)}",
                                 cur.shown(net + there, "CHF"), f"schon gebucht {cur.shown(there, 'CHF')}" if there else ""])
            out.append(Row(text, net if amount else None, self.book.about[f"e{e.id}"].object_id, kind, f"e{e.id}", account))
        return out

    def _bills(self) -> list[MoneyEvent]:
        gone = {e.reverses_id for e in self.book.events if e.reverses_id} - set(self.inventory.corrected)
        return [e for e in self.book.events if e.kind == money.SUPPLIER_INVOICE and e.id not in gone and e.voucher_id in self.book.vouchers
                and self.book.vouchers[e.voucher_id].cost_kind not in NO_COST]

    def _late_bills(self) -> list[MoneyEvent]:
        """Rechnungen, die im neuen Jahr gebucht sind, datiert bis Ende Februar – der Mensch sagt, welche ins alte gehören."""
        until = date(self.year + 1, 3, 1)
        return [e for e in self._bills() if e.period > self.month and e.doc_date < until]

    def _late(self) -> list[Row]:
        return self._supplier_rows(dy.LATE, self._late_bills(), True)

    def _again(self) -> list[Row]:
        """Was im Vorjahr über Neujahr ging und länger reicht, z. B. eine Garantieverlängerung über drei Jahre."""
        return [Row("Wie im Vorjahr: " + e.reason.removeprefix("Wie im Vorjahr: "), e.amount, None, e.item, f"y{e.id}", e.credit or None)
                for e in self.book.entries.get(self.year - 1, []) if e.item in (dy.AHEAD, dy.PREPAID)]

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
            # Im Dezember ausbezahlte Stunden sind vom Konto weg, der Lohn dafür kommt aber erst im Januar.
            paid = sum((ln.amount for p in payroll_time.payouts(book, self.nr, self.month) for ln in rules.payout_lines(p)), ZERO)
            if paid:
                rows.append(Row(words.joined([person.display_name or "", "Stunden, ausbezahlt im Januar"]),
                                (paid * (1 + share)).quantize(dy.CENT), person.object_id))
        if rows and not share:
            gaps.append("Noch keine Sozialversicherungen gebucht – der Betrag ist ohne sie gerechnet.")
        return Proposal(sum((r.amount for r in rows), ZERO), rows, gaps)

    @cached_property
    def result_before(self) -> dict[int, Decimal]:
        """Was ohne die Entscheide dieses Jahres dasteht."""
        return dict(self._before.saldo)

    def stands(self, item: str) -> Optional[Decimal]:
        """Was zu diesem Punkt schon in den Büchern steht – ``None``, wo er kein Konto trägt."""
        it = dy.ITEMS[item]
        if item == dy.HOLIDAY or not it.account:
            return None
        return it.sign * self.result_before.get(it.account, ZERO)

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
        return Proposal(None, rows, [], mark=self._mark(rows, []))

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
        old = -self.result_before.get(ac.TAX_DUE, ZERO)
        gaps = [f"Auf dem Steuerkonto stehen aus Vorjahren und Zahlungen {cur.shown(abs(old), 'CHF')} {'offen' if old > 0 else 'als Guthaben'}. "
                "Ist ein Vorjahr fertig veranlagt und bezahlt, gehört sein Unterschied hier dazu."] if old and self.year != self.years[0] else []
        if before <= lost:
            gaps.append("Ohne steuerbaren Gewinn bleibt eine kleine Kapital- oder Mindeststeuer – den Betrag sagt der Treuhänder.")
        gaps += [] if due is not None else [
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
        missing = self.notes_missing
        return [*out, missing[1]] if missing else out

    @cached_property
    def notes_missing(self) -> Optional[tuple[str, str]]:
        """Der Anhang gegen die Zahlen von heute – auch, was nach dem Ausfüllen gebucht wurde."""
        return notes_problem(self.notes, self.saldo)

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

    @cached_property
    def ask(self) -> Optional[str]:
        """►► **Eine Rückfrage vor der Jahresrechnung**: Maschinen in den Büchern, die niemand abschreibt – oder ``None``. ◄◄"""
        booked, listed = self.saldo.get(ac.FIXED, ZERO), assets.value_at(self.db, self.nr, self.end)
        if booked - listed < 1:
            return None
        return (f"Maschinen, Fahrzeuge, Einrichtung: In den Büchern stehen {cur.shown(booked, 'CHF')}, an den Stücken {cur.shown(listed, 'CHF')}. "
                f"Auf dem Unterschied ist {self.year} nichts abgeschrieben. Die Geräte zuerst an ihrem Stück als Anlage eintragen – oder ist es "
                "gewollt, weil sie noch nicht in Betrieb sind?")

    def turned(self) -> dict[int, Decimal]:
        """►► **Was auf der falschen Seite steht**: Guthaben von Kunden, Guthaben bei Lieferanten – je Beleg, nie verrechnet. ◄◄"""
        out = {ac.CUSTOMERS: ZERO, ac.SUPPLIERS: ZERO}
        for s in self.book.open_at(self.month):
            into = self.book.vouchers[s.voucher].direction == "in"
            out[ac.CUSTOMERS if into else ac.SUPPLIERS] += max(-s.chf if into else s.chf, ZERO)
        return out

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
                    boxes[ln["box"]] += Decimal(str(ln["net"] or 0))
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


def _number(raw: Optional[str], field: str, places: int, signed: bool = False) -> Decimal:
    try:
        value = decimal_of(raw)
    except ValueError as e:
        raise Invalid(str(e), field=field) from e
    if value is None or (value < 0 and not signed) or abs(value) >= Decimal(10) ** 11:
        raise Invalid("Bitte einen Betrag angeben, 0 oder mehr.", field=field)
    if value != value.quantize(Decimal(1).scaleb(-places)):
        raise Invalid(f"Höchstens {places} Stellen nach dem Punkt.", field=field)
    return value


def _amount(raw: Optional[str], field: str = "amount", signed: bool = False) -> Decimal:
    return _number(raw, field, 2, signed)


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
        value = proposal.amount if amount is None else _amount(amount, signed=item == dy.SOCIAL)
        if value is None:
            raise Invalid(f"«{it.word}»: Dazu macht das ERP keinen Vorschlag – bitte den Betrag angeben (oder 0).", field="amount")
        own = value != (proposal.amount if proposal.amount is not None else y.stands(item) or ZERO)
        why = _reason(reason, "Woher ist der Betrag? Ein Satz genügt." if own else None)
        data["proposal"] = None if proposal.amount is None else str(proposal.amount)
    if item == dy.STOCK and y.theirs:                      # im Entscheid, damit ein älteres Papier nicht mehr gilt
        data["theirs"] = y.theirs
    _save(y, actor, item, y.entry(item), amount=value, reason=why, data=data)


def add_row(db: Session, actor: UserProfile, object_id: int, year: int, *, kind: str, amount: str, reason: str,
            account: Optional[int] = None, origin: Optional[int] = None, to: Optional[int] = None, back: bool = False,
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
        why = ac.hand_problem(origin or 0, to or 0)
        if why:
            raise Invalid(why[1], field=why[0])
        debit, credit = ac.hand_sides(origin, to)
        more = {"debit": debit, "credit": credit, "back": back}
    if source is not None and source.extra:
        more["data"] = {"extra": str(min(source.extra, value))}
    why = _reason(reason, "Was ist es? Ein paar Worte genügen.")
    _row_check(y, kind, value, why, more)
    _save(y, actor, kind, amount=value, reason=why, ref=ref, **more)


def _row_check(y: Year, kind: str, value: Decimal, why: str, more: dict[str, Any]) -> None:
    """Nie mehr weg, als da ist; nie zweimal dieselbe Zeile; nie an einem Konto, das einen eigenen Punkt hat."""
    account = more.get("credit") if kind == dy.PREPAID else ac.SALES if kind == dy.AHEAD else None
    there = y.saldo.get(account, ZERO) * (1 if kind == dy.PREPAID else -1) if account else value
    if value > there:
        raise Invalid(f"Bei «{ac.ACCOUNTS[account].name}» stehen in diesem Jahr nur {cur.shown(max(there, ZERO), 'CHF')}.", field="amount")
    if any((e.item, e.amount, e.reason, e.debit, e.credit) == (kind, value, why, more.get("debit"), more.get("credit")) for e in y.entries):
        raise Conflict(f"Genau diese Zeile steht schon da: «{why}», {cur.shown(value, 'CHF')}.", code="same")
    for side in ("debit", "credit") if kind == dy.FREE else ():
        own = next((i.word for i in dy.ITEMS.values() if i.account and i.account == more[side]), None)
        if own and more[side] != ac.ACCRUED:
            raise Invalid(f"Dieses Konto hat einen eigenen Punkt: Bitte bei «{own}» den Betrag ändern.",
                          field="origin" if more[side] == ac.hand_path(more["debit"], more["credit"])[0] else "to")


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

def notes_problem(notes: dict[str, Any], saldo: Mapping[int, Decimal]) -> Optional[tuple[str, str]]:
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
    if (saldo.get(831) or saldo.get(841)) and not answers["special"]["yes"]:
        return "answers.special", "Anhang: Es ist etwas Einmaliges oder Betriebsfremdes gebucht – das Gesetz verlangt einen Satz dazu."
    for account in dy.SPLIT:
        owed, part = max(-saldo.get(account, ZERO), ZERO), (notes.get("short") or {}).get(str(account))
        name = ac.ACCOUNTS[account].name
        if owed and part in (None, ""):
            return "short", f"Anhang: Wie viel von «{name}» ist in den nächsten zwölf Monaten zurückzuzahlen (oder 0)?"
        if part not in (None, "") and _amount(str(part), "short") > owed:
            return "short", f"Anhang: «{name}» sind nur {cur.shown(owed, 'CHF')}."
    return None


def set_notes(db: Session, actor: UserProfile, object_id: int, year: int, notes: dict[str, Any]) -> None:
    """Die Angaben zum Anhang – ganz, wie sie auf der Karte stehen."""
    y = _open(db, actor, object_id, year)
    why = notes_problem(notes, y.saldo)
    if why:
        raise Invalid(why[1], field=why[0])
    short = {}
    for key, raw in (notes.get("short") or {}).items():
        if key not in {str(a) for a in dy.SPLIT}:
            raise Invalid(f"Konto {key} hat keinen kurzfristigen Teil.", field="short")
        short[key] = str(_amount(str(raw), "short"))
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
        booked = min((p.period for p in Book(db, company).derived), default=None)
        if booked is not None and booked < start.replace(day=1):
            raise Invalid(f"Schon im Monat {booked:%m.%Y} ist etwas gebucht – das Geschäftsjahr beginnt nicht später.",
                          field="start")
        if (end.year - start.year) * 12 + 13 - start.month > 23:
            raise Invalid("Das erste Geschäftsjahr dauert höchstens 23 Monate.", field="end")
        if db.query(YearEntry.id).filter(YearEntry.company_object_id == company.object_id, YearEntry.year < end.year).first():
            raise Conflict(f"Für {end.year - 1} gibt es schon Entscheide im Jahresabschluss.", code="decided")
    company.first_year_start, company.first_year_end = start, end
    db.flush()


# ---------------------------------------------------------------------------
# Unterschreiben, neu öffnen, genehmigen
# ---------------------------------------------------------------------------

def make_paper(db: Session, actor: UserProfile, object_id: int, year: int, sure: bool = False) -> Document:
    """►►► **Die Jahresrechnung drucken** – mit dem Inventar; erst, wenn nichts mehr offen und die Rückfrage (``Year.ask``) beantwortet ist. ◄◄◄"""
    from . import year_paper
    y = _open(db, actor, object_id, year)
    if y.halts:
        raise Conflict(y.halts[0], code="halt")
    if y.paper.state == "waiting":
        raise Conflict("Genau diese Jahresrechnung liegt schon zum Unterschreiben da.", code="same")
    if y.ask and not sure:
        raise Conflict(y.ask, code="ask", field="sure")
    n = db.query(Log.id).filter(Log.event == MADE, Log.object_id == y.nr, Log.payload["year"].astext == str(year)).count() + 1
    stock = year_paper.file(y, actor, "Inventar", year_paper.inventory(y, actor, n), n, STOCK_FIELD, f"books:inventory-{year}-{n}")
    doc = year_paper.file(y, actor, "Jahresrechnung", year_paper.accounts(y, actor, n), n, FIELD, f"books:year-{year}-{n}")
    log.event(db, MADE, y.nr, {"year": year, "document": doc.object_id, "inventory": stock.object_id, "digest": y.digest(), "day": clock.today().isoformat()})
    return doc


def _signed(db: Session, old: Document, new: Document, actor: UserProfile) -> None:
    """►►► **Der unterschriebene Scan kommt** ◄◄◄ – angenommen wird er nur für genau die Zahlen von heute: das gültige Papier, nichts
    mehr offen, das Vorjahr fertig, und ein Scan, der noch keinem Jahr gehört."""
    held = db.query(Log.object_id, Log.payload).filter(Log.event == MADE, Log.payload["document"].astext == str(old.object_id)).first()
    if held is None:
        return
    policy.require(actor, "costs")
    company, year = sites.require_own(db, held.object_id), held.payload["year"]
    locks.xact(db, locks.JOURNAL, company.object_id)
    y = Year(db, company, year)
    if y.paper.state != "waiting" or y.paper.document != old.object_id:
        raise Conflict(f"Dieses Papier gilt nicht mehr, seit dem Drucken hat sich etwas geändert. Bitte die Jahresrechnung {year} neu "
                       "erstellen und diese unterschreiben.", code="stale", field="replaces")
    if y.halts:
        raise Conflict(f"Die Jahresrechnung {year} hat wieder offene Punkte: {y.halts[0]}", code="halt", field="replaces")
    if db.query(Log.id).filter(Log.event == SIGNED, Log.payload["scan"].astext == str(new.object_id)).first():
        raise Conflict("Dieser Scan gehört schon zu einer anderen Jahresrechnung.", code="same", field="replaces")
    log.event(db, SIGNED, y.nr, {"year": year, "document": old.object_id, "scan": new.object_id})


documents.ON_REPLACE.append(_signed)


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
    past = y.papers.get(year - 1)
    if year - 1 in y.years and (past is None or past[0].state != "approved"):
        raise Conflict(f"Zuerst die Jahresrechnung {year - 1} genehmigen.", code="order")
    printed = date.fromisoformat(db.query(Log.payload).filter(
        Log.event == MADE, Log.payload["document"].astext == str(y.paper.document)).order_by(Log.id.desc()).first()[0]["day"])
    if not printed <= day <= clock.today():
        raise Invalid(f"Der Tag der Versammlung liegt zwischen dem {clock.day(printed)} (da entstand das Papier) und heute.", field="day")
    if y.capital_loss and review is None:
        why = ("Die Firma ist überschuldet: Es braucht geprüfte Zwischenabschlüsse zu Fortführungs- und Verkaufswerten, sonst muss das "
               "Gericht benachrichtigt werden (OR 725b). " if y.equity < 0 else
               "Mehr als die Hälfte des Kapitals ist weg: Vor der Genehmigung prüft ein zugelassener Revisor die Jahresrechnung (OR 725a). ")
        raise Invalid(f"{why}Bitte seinen Bericht ablegen und hier wählen.", field="review")
    if review is not None:
        documents.readable(db, review, actor)
        if review in {n for (p,) in db.query(Log.payload).filter(Log.object_id == y.nr, Log.event.in_([MADE, SIGNED]))
                      for n in (p["document"], p.get("scan"))}:
            raise Invalid("Das ist die Jahresrechnung selbst – gesucht ist der Bericht des Revisors dazu.", field="review")
    due, move = dy.reserve_of(y.profit, y.saldo), None
    if due:
        move = ledger_view.rebook(db, actor, y.nr, day=day, origin=ac.CARRIED, to=ac.RESERVE, amount=due,
                           reason=f"Gesetzliche Reserve aus dem Gewinn {year}")
    log.event(db, APPROVED, y.nr, {"year": year, "day": day.isoformat(), "document": y.paper.document, "review": review,
                                    "move": move.id if move is not None else None})


def move_problem(db: Session, company: int, move_id: int) -> Optional[str]:
    """Die Reserve gehört zur Genehmigung – sie lässt sich nicht allein zurücknehmen."""
    found = db.query(Log.id).filter(Log.object_id == company, Log.event == APPROVED, Log.payload["move"].astext == str(move_id)).first()
    return "Das ist die gesetzliche Reserve aus einer genehmigten Jahresrechnung – sie bleibt." if found else None


def _frozen(db: Session, doc: Document) -> Optional[str]:
    """►► **Was einmal unterschrieben war, bleibt für immer** – Papier und Scan, auch nach dem Neuöffnen (OR 958f). ◄◄ Dazu sein
    Inventar und der Bericht des Revisors zu einer Genehmigung."""
    nr = str(doc.object_id)
    if db.query(Log.id).filter(Log.event == SIGNED, or_(Log.payload["document"].astext == nr, Log.payload["scan"].astext == nr)).first():
        return "Das ist eine unterschriebene Jahresrechnung – sie bleibt, wie sie ist. Neu öffnen lässt sie sich an der Gesellschaft."
    made = db.query(Log.payload["document"].astext).filter(Log.event == MADE, Log.payload["inventory"].astext == nr)
    if db.query(Log.id).filter(Log.event == SIGNED, Log.payload["document"].astext.in_(made)).first():
        return "Dieses Inventar gehört zu einer unterschriebenen Jahresrechnung – es bleibt, wie es ist."
    if db.query(Log.id).filter(Log.event == APPROVED, Log.payload["review"].astext == nr).first():
        return "Dieser Bericht gehört zu einer genehmigten Jahresrechnung – er bleibt, wie er ist."
    return None


documents.FROZEN.append(_frozen)
documents.BY_HAND.append(lambda db, doc: db.query(DocumentRef.id).filter(
    DocumentRef.document_id == doc.id, DocumentRef.field == FIELD, DocumentRef.is_active.is_(True)).first() is not None)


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
            "reason": found.reason or None if found else None, "proposal": proposal.amount, "doubt": proposal.doubt, "stands": y.stands(key),
            "sources": _rows_out(proposal.rows),
            "gaps": proposal.gaps or [], "rows": [{"id": e.id, "kind": e.item, "word": dy.ROWS[e.item].word if e.item in dy.ROWS else
                                                   "Von «{}» auf «{}»".format(*(ac.ACCOUNTS[a].name for a in ac.hand_path(e.debit, e.credit))),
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
                "notes_done": y.notes_missing is None,
                "ask": None if y.locked else y.ask,
                "vat_check": {"books": check[0], "vat": check[1]} if check and abs(check[0] - check[1]) >= CHECK_FROM else None,
                "paper": {"state": y.paper.state, "document": y.paper.document, "signed": y.paper.signed,
                          "approved": (y.paper.approved or {}).get("day")},
                "accounts": [{"account": n, "name": ac.ACCOUNTS[n].name} for n in ac.HAND],
                "costs": [{"account": n, "name": ac.ACCOUNTS[n].name} for n in cost_accounts()]}


def counting(db: Session, actor: UserProfile, object_id: int, year: int) -> tuple[str, bytes]:
    """►► **Die Zählliste**: was laut ERP im Lager ist, auch was anderen gehört, mit einer leeren Spalte «Gezählt». ◄◄"""
    from . import vat_package
    policy.require(actor, "costs")
    y = Year(db, sites.require_own(db, object_id), year)
    raw = vat_package.table(["Stück", "Artikel", "Name", "Los", "Laut ERP", "Einheit", "Wert CHF", "Gehört", "Gezählt", "Bemerkung"], [
        [objects.obj_nr(i.object_id), objects.obj_nr(i.article), i.name, i.lot, f"{i.rest.normalize():f}", i.unit,
         None if i.value is None else f"{i.value:.2f}", i.owner or None, None, None] for i in [*y.inventory.stock, *y.inventory.foreign]])
    return f"Zaehlliste-{year}-{objects.obj_nr(y.nr)}.csv", raw


# ---------------------------------------------------------------------------
# Die Aufgabe
# ---------------------------------------------------------------------------

#: Ab diesem Tag des Jahres steht seine Aufgabe da (Monat, Tag).
TASK_FROM = (12, 20)


def _tasks(db: Session) -> list[tasks.Task]:
    """►► **«Jahresabschluss»** – je Jahr ab dem 20. Dezember bis zur Genehmigung: zuerst das Lager (fällig Ende Januar), dann der ganze
    Abschluss (fällig am 30. Juni). ◄◄ Nur Gesellschaften mit Buchungen; ein altes Jahr verstummt nie."""
    now = clock.today()
    last = now.year if (now.month, now.day) >= TASK_FROM else now.year - 1
    active = {c.object_id: c for c in sites.selectable_companies(db)}
    since = dict(db.query(MoneyEvent.company_object_id, func.min(MoneyEvent.period)).filter(
        MoneyEvent.company_object_id.in_(active), MoneyEvent.period <= date(last, 12, 1)).group_by(MoneyEvent.company_object_id).all())
    done = {(nr, p["year"]) for nr, p in db.query(Log.object_id, Log.payload).filter(Log.event == APPROVED, Log.object_id.in_(since))}
    counted = set(db.query(YearEntry.company_object_id, YearEntry.year).filter(
        YearEntry.company_object_id.in_(since), YearEntry.item == dy.STOCK).distinct().tuples())
    out = []
    for nr, booked in sorted(since.items()):
        first = active[nr].first_year_end
        for year in range(max(booked.year, first.year if first else 0), last + 1):
            if (nr, year) not in done:
                day = date(year + 1, 6, 30) if (nr, year) in counted else date(year + 1, 1, 31)
                out.append(tasks.Task(key=f"books-year:{nr}:{year}", object_id=nr, part="abschluss", competence=None,
                                      since=tasks.start_of(date(year, *TASK_FROM)), rule="costs",
                                      timing=task_order.deadline(day)))
    return out


tasks.source(lambda db, staff, now: _tasks(db))
