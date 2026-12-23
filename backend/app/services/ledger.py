"""►►► **Die Buchhaltung einer Gesellschaft – abgeleitet aus dem Journal** (Buchhaltung 3a; gerechnet rein in ``domain/ledger``). ◄◄◄

``Book`` trägt zusammen, was gebucht ist – Belege, Löhne, Spesen, Bank, Anlagen, MWST, Umbuchungen –, in einer festen Zahl
Abfragen, und übersetzt es in Buchungen. **Nichts davon wird hier gespeichert**; festgeschrieben wird in ``ledger_close``, gezeigt in
``ledger_view``. Festgeschriebene Monate liest es, wie sie geschrieben wurden.

**Quellen** (``Posting.source``): ``e<Id>`` Geldereignis · ``l<Id>`` Bankzeile · ``x<Id>`` Kursrest einer erklärten Bankzeile ·
``k<Id>`` derselbe Rest, wo die Bankdatei selbst zuordnete · ``v<Id>`` MWST von Hand · ``t<Id>:<Monat>`` Goodwill · ``s<Id>``
eine Lohnabrechnung von vor dem Journal ·
``y<Id>`` ein Entscheid des Jahresabschlusses, ``y<Id>:b`` seine Rückbuchung (nur in ``shown``) ·
``r<Konto>:<Monat>`` das EUR-Konto zum Kurs seines Monatsendes ·
``<Quelle>:c<Monat>`` die Berichtigung einer festgeschriebenen Quelle, wenn die Übersetzung im Code geändert ist. Eine Quelle, die endet, bekommt eine zweite mit ``:x`` – die erste bleibt.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from functools import cached_property
from typing import Any, Callable, Iterable, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import accounts as ac
from ..domain import bank_words as bw
from ..domain import ledger as lg
from ..domain import ledger_plan as plan
from ..domain import money, words
from ..domain import vat_return as vr
from ..domain import year as dy
from ..domain.errors import Conflict
from ..models import (AssetBooking, BankAccount, BankExplanation, BankLine, CompanySettings, Document, LedgerClosing, LedgerMove,
                      LedgerPost, Log, MoneyEvent, MoneyLine, PayLine, Takeover, VatEntry, VatRelease, Voucher, VoucherLine,
                      WageSlip, YearEntry)
from . import fx, periods, vat_returns

ZERO = Decimal(0)
TEXT_MAX = 200


@dataclass(frozen=True)
class About:
    """Was man zu einer Buchung sieht: der Tag, die Journalnummer, ein Text, der Datensatz dahinter."""

    day: date
    text: str
    journal_no: Optional[int] = None
    object_id: Optional[int] = None


@dataclass(frozen=True)
class Stand:
    """Was an einem Beleg offen ist – je Ereignis der Unterschied, zusammen der Stand: in seiner Währung, in Franken (so steht es im
    Buch), und seine Anzahlungen."""

    voucher: int
    period: date
    open: Decimal
    chf: Decimal
    deposits: Decimal


class Book:
    """►►► **Alle Buchungen einer Gesellschaft.** ◄◄◄"""

    def __init__(self, db: Session, company: CompanySettings) -> None:
        self.db, self.company, self.nr = db, company, company.object_id
        self.closed = periods.closed_until(db, self.nr)
        self.derived: list[lg.Posting] = []
        self.about: dict[str, About] = {}
        self._moves: dict[int, lg.Moves] = {}
        self.rates: dict[tuple[str, date], Decimal] = {}
        self.stands: list[Stand] = []
        self.explained                      # vor den Ereignissen gelesen: sonst fehlte das einer eben entstandenen Erklärung
        for part in (self._vouchers, self._bank_lines, self._revalued, self._others, self._explained, self._by_hand, self._goodwill, self._old_slips):
            part()

    def _add(self, source: str, period: date, moves: Iterable[tuple[int, Decimal]], about: About) -> None:
        rows = lg.merged(source, period, moves)
        if rows:
            self.derived += rows
            self.about[source] = replace(about, text=about.text[:TEXT_MAX])

    def _rows(self, model: Any, *where: Any) -> list[Any]:
        return self.db.query(model).filter(model.company_object_id == self.nr, *where).order_by(model.id).all()

    # ─── Belege ─────────────────────────────────────────────────────────────────────────────────────

    @cached_property
    def events(self) -> list[MoneyEvent]:
        return self._rows(MoneyEvent)

    @cached_property
    def by_id(self) -> dict[int, MoneyEvent]:
        return {e.id: e for e in self.events}

    @cached_property
    def lines(self) -> dict[int, list[MoneyLine]]:
        out: dict[int, list[MoneyLine]] = defaultdict(list)
        for ln in self.db.query(MoneyLine).join(MoneyEvent, MoneyEvent.id == MoneyLine.money_event_id).filter(
                MoneyEvent.company_object_id == self.nr).order_by(MoneyLine.id):
            out[ln.money_event_id].append(ln)
        return out

    def _split(self) -> dict[int, list[tuple[str, str, Decimal]]]:
        """Je Lieferantenrechnung am Auftrag ihre Positionen: Steuercode, Art, Netto."""
        out: dict[int, list[tuple[str, str, Decimal]]] = defaultdict(list)
        for ln, code in self.db.query(VoucherLine, Voucher.currency).join(Voucher, Voucher.id == VoucherLine.voucher_id).filter(
                Voucher.company_object_id == self.nr, VoucherLine.money_event_id.isnot(None)).order_by(VoucherLine.id):
            out[ln.money_event_id].append((ln.tax_code, ln.kind, money.line_net(ln.quantity, ln.price, code)))
        return out

    def _vouchers(self) -> None:
        self.vouchers = {v.id: v for v in self._rows(Voucher)}
        of: dict[int, list[MoneyEvent]] = defaultdict(list)
        for e in self.events:
            if e.voucher_id:
                of[e.voucher_id].append(e)
        split = self._split()
        shown = [e for es in of.values() for e in es]
        sources = vat_returns.sources_of(self.db, list(self.vouchers.values()), {e.id: e for e in shown}) if shown else {}
        for nr, events in of.items():
            v = self.vouchers[nr]
            state = lg.Voucher(v.direction == "in", v.cost_kind, v.currency != money.HOME_CURRENCY)
            had = (ZERO, ZERO)
            for e in events:
                fact = lg.Fact(vat_returns.event_of(e, self.lines[e.id], self.by_id.get(e.reverses_id)), e.method, e.credits_id,
                               e.reverses_id, e.reason, tuple(split.get(e.id, ())))
                s = sources[e.id]
                moves = [(p.account, p.chf) for p in state.post(fact)]
                self._add(f"e{e.id}", e.period, moves,
                          About(s.day, s.word, e.journal_no, s.object_id))
                now = (state.left, state.open_chf)
                self.stands.append(Stand(nr, e.period, *(a - b for a, b in zip(now, had)),
                                         -sum((chf for a, chf in moves if a == ac.DEPOSITS), ZERO)))
                had = now

    # ─── Ereignisse ohne Geldzeilen ─────────────────────────────────────────────────────────────────

    def _others(self) -> None:
        how: dict[str, Callable[[], dict[int, tuple[lg.Moves, str]]]] = {
            "payroll": self._payroll, "payment_file": self._files, "expenses": self._expenses, "depreciation": self._wear,
            money.BANK_ENTRY: self._bank_entries, money.TAKEOVER: self._takeovers, money.VAT_RELEASE: self._vat,
            money.REBOOK: self._rebooked}
        rest = [e for e in self.events if not e.voucher_id]
        found = {k: how[k]() for k in {e.kind for e in rest} & set(how)}
        texts: dict[int, str] = {}
        docs = self._papers(rest)
        for e in rest:
            if e.kind == money.OFFSET and e.reverses_id in self._moves:
                moves, text = lg.negated(self._moves[e.reverses_id]), words.joined(["Gegenbuchung", texts[e.reverses_id]])
            elif e.kind not in how:
                raise Conflict(f"Das Geldereignis «{e.kind}» (Journal Nr. {e.journal_no}) kennt der Kontenplan nicht.",
                               code="untranslated")
            else:
                moves, text = found[e.kind].get(e.id, ([], money.EVENT_WORDS.get(e.kind, e.kind)))
            self._moves[e.id], texts[e.id] = moves, text
            self._add(f"e{e.id}", e.period, moves, About(e.doc_date, text[:TEXT_MAX], e.journal_no, docs.get(e.document_id)))

    def _papers(self, events: list[MoneyEvent]) -> dict[Optional[int], int]:
        ids = {e.document_id for e in events if e.document_id}
        return dict(self.db.query(Document.id, Document.object_id).filter(Document.id.in_(ids)).all()) if ids else {}

    @cached_property
    def slips(self) -> dict[int, WageSlip]:
        return {s.id: s for s in self._rows(WageSlip)}

    def _slip(self, s: WageSlip, period: date) -> lg.Moves:
        before = self.slips.get(s.replaces_id)
        return lg.wages(s.slip, period, before.slip if before is not None else None)

    def _payroll(self) -> dict[int, tuple[lg.Moves, str]]:
        """Ein Lohnlauf ist EINE Buchung ohne Namen – gleich wie viele Abrechnungen darin sind."""
        out: dict[int, tuple[lg.Moves, str]] = {}
        for s in self.slips.values():
            if s.money_event_id in self.by_id:
                moves = out.setdefault(s.money_event_id, ([], f"Lohnlauf {s.month:%m.%Y}"))[0]
                moves += self._slip(s, self.by_id[s.money_event_id].period)
        return out

    def _old_slips(self) -> None:
        for s in self.slips.values():
            if s.money_event_id is None:
                self._add(f"s{s.id}", s.month, self._slip(s, s.month), About(s.month, f"Lohnlauf {s.month:%m.%Y}"))

    def _files(self) -> dict[int, tuple[lg.Moves, str]]:
        files = [e for e in self.events if e.kind == "payment_file"]
        docs = self._papers(files)
        numbers = {docs.get(e.document_id): e for e in files}
        out = {}
        for (p,) in self.db.query(Log.payload).filter(Log.event == "pay.file", Log.object_id == self.nr).order_by(Log.id):
            e = numbers.get(p["document"])
            if e is not None:
                total = sum((Decimal(str(self.slips[i].slip["payout"])) for i in p["slips"]), ZERO)
                out[e.id] = (lg.wage_file(total), f"Lohnzahlungen {p['month'][5:]}.{p['month'][:4]}")
        return out

    def _expenses(self) -> dict[int, tuple[lg.Moves, str]]:
        by_doc = {(e.document_id, e.booking_no): e.id for e in self.events if e.kind == "expenses"}
        rows = self.db.query(PayLine).filter(PayLine.art == "expenses", PayLine.voids_id.is_(None),
                                             PayLine.document_id.in_({d for d, _ in by_doc}))
        return {by_doc[r.document_id, r.booking_no]: (lg.expense(r.amount, r.vat or ZERO), "Spesenquittung")
                for r in rows if (r.document_id, r.booking_no) in by_doc}

    def _wear(self) -> dict[int, tuple[lg.Moves, str]]:
        sums: dict[int, list[Decimal]] = defaultdict(lambda: [ZERO, ZERO])
        for nr, done, away in self.db.query(AssetBooking.money_event_id, AssetBooking.depreciation, AssetBooking.retired).join(
                MoneyEvent, MoneyEvent.id == AssetBooking.money_event_id).filter(MoneyEvent.company_object_id == self.nr):
            sums[nr][0] += done
            sums[nr][1] += away
        return {nr: (lg.depreciation(done, away), "Abschreibung der Anlagen") for nr, (done, away) in sums.items()}

    def _takeovers(self) -> dict[int, tuple[lg.Moves, str]]:
        self.bought = {t.money_event_id: t for t in self._rows(Takeover)}
        return {nr: (lg.takeover({k: getattr(t, k) for k in ac.TAKEOVER}, t.price), "Kauf des Betriebs")
                for nr, t in self.bought.items()}

    def _vat(self) -> dict[int, tuple[lg.Moves, str]]:
        """Jede Freigabe gegen die vorige desselben Quartals – eine Korrektur bucht nur den Unterschied."""
        out: dict[int, tuple[lg.Moves, str]] = {}
        before: dict[date, lg.VatSums] = {}
        for r in self._rows(VatRelease, VatRelease.money_event_id.isnot(None)):
            now = lg.vat_sums(r.data["lines"], r.payable)
            q = vr.quarter_of(r.quarter)
            out[r.money_event_id] = (lg.vat_release(now, before.get(r.quarter, lg.VatSums())),
                                     f"MWST {q[5:]} {q[:4]} freigegeben" + (" (Korrektur)" if r.n > 1 else ""))
            before[r.quarter] = now
        return out

    def _rebooked(self) -> dict[int, tuple[lg.Moves, str]]:
        return {r.money_event_id: ([(r.debit, r.amount), (r.credit, -r.amount)], words.joined(["Umbuchung", r.reason]))
                for r in self._rows(LedgerMove)}

    # ─── Bank ───────────────────────────────────────────────────────────────────────────────────────

    @cached_property
    def explained(self) -> list[BankExplanation]:
        """Jede Erklärung, auch die zurückgenommenen – ihre Buchung und deren Gegenbuchung stehen beide im Journal."""
        return self._rows(BankExplanation)

    def _bank_lines(self) -> None:
        """►► **Jede Zeile des Auszugs** – in ihrem Monat, gegen die Brücke; EUR zum Monatskurs der ESTV. ◄◄"""
        said: dict[int, str] = {}
        undone = {x.undoes_id for x in self.explained}
        for x in self.explained:
            if x.undoes_id is None and x.id not in undone:
                said |= dict.fromkeys(x.line_ids, x.word)
        self.bank: dict[int, tuple[BankLine, Decimal]] = {}
        self.abroad: dict[tuple[int, str], list[tuple[date, Decimal, Decimal]]] = defaultdict(list)
        for ln, code in self.db.query(BankLine, BankAccount.currency).join(BankAccount, BankAccount.id == BankLine.account_id).filter(
                BankAccount.company_object_id == self.nr, BankAccount.is_active).order_by(BankLine.booked_on, BankLine.id):
            chf, month = ln.amount, ln.booked_on.replace(day=1)
            if code != money.HOME_CURRENCY:
                chf = money.to_chf(ln.amount, self._rate(code, month))
                self.abroad[ln.account_id, code].append((month, ln.amount, chf))
            self.bank[ln.id] = (ln, chf)
            word = said.get(ln.id)
            name = "" if word == bw.PAYROLL else ln.party or ln.text or ""
            text = words.joined(["Bankauszug", bw.word_of(word) if word else None, name])
            self._add(f"l{ln.id}", month, lg.bank_line(chf, ac.BANK if code == money.HOME_CURRENCY else ac.BANK_EUR),
                      About(ln.booked_on, text[:TEXT_MAX], object_id=self.nr))

    def _rate(self, code: str, month: date) -> Decimal:
        if (code, month) not in self.rates:
            row = fx.rate_of(self.db, code, month)
            if row is None:
                raise Conflict(fx.missing_words(code, month), code="rate")
            self.rates[code, month] = Decimal(row.rate)
        return self.rates[code, month]

    def _revalued(self) -> None:
        """►► **Ein Konto in EUR steht am Monatsende zum Kurs des Monats** – der Unterschied ist eine Kursdifferenz, gebucht mit
        dem Abschliessen. ◄◄ Ohne das bliebe nach dem letzten Euro ein Rest in Franken stehen. Ein festgeschriebener Monat behält
        seine Differenz: kommt danach noch eine Zeile von seinem Ende, steht sie im nächsten Monat, und dort gleicht sich der Kurs aus."""
        fixed: dict[str, Decimal] = dict(self.db.query(LedgerPost.source, LedgerPost.chf).join(
            LedgerClosing, LedgerClosing.id == LedgerPost.closing_id).filter(
            LedgerClosing.company_object_id == self.nr, LedgerPost.account == ac.BANK_EUR, LedgerPost.source.like("r%")).all())
        for (nr, code), rows in self.abroad.items():
            month, stands = rows[0][0], ZERO
            while self.closed is not None and month <= self.closed:
                own = sum((amount for m, amount, _ in rows if m <= month), ZERO)
                has = sum((chf for m, _, chf in rows if m <= month), ZERO) + stands
                source = f"r{nr}:{month:%Y-%m}"
                if self.last is not None and month <= self.last:
                    left = fixed.get(source, ZERO)
                else:
                    left = (money.to_chf(own, self._rate(code, month)) if own else ZERO) - has
                stands += left
                self._add(source, month, [(ac.BANK_EUR, left), (ac.RATES, -left)],
                          About(month, f"{code}-Konto zum Kurs {month:%m.%Y}", object_id=self.nr))
                month = clock.next_month(month)

    def _bank_entries(self) -> dict[int, tuple[lg.Moves, str]]:
        """Freie Buchung und Kartenauszahlung; ein Übertrag braucht nichts – seine zwei Zeilen heben sich auf."""
        cards: dict[str, Decimal] = {p.source: p.chf for p in self.derived if p.account == ac.CARDS}
        out: dict[int, tuple[lg.Moves, str]] = {}
        amounts = self._amounts()
        for x in self.explained:
            e = self.by_id.get(x.money_event_id)
            if e is None or x.undoes_id is not None:
                continue
            text = words.joined([bw.word_of(x.word), x.note])
            value = money.to_chf(sum((amounts[i] for i in x.line_ids), ZERO), e.rate)
            if x.word == bw.PAYOUT:
                out[e.id] = (lg.payout(value, sum((cards.get(f"e{i}", ZERO) for i in x.event_ids), ZERO)), text)
            elif x.word in ac.WORDS:
                out[e.id] = (lg.bank_word(x.word, value), text)
            else:
                out[e.id] = ([], text)
        return out

    def _amounts(self) -> dict[int, Decimal]:
        """Der Betrag jeder erklärten Zeile – auch eines Kontos, das entfernt ist (seine Erklärungen sind gegengebucht)."""
        ids = {i for x in self.explained for i in x.line_ids}
        return dict(self.db.query(BankLine.id, BankLine.amount).filter(BankLine.id.in_(ids)).all()) if ids else {}

    def _explained(self) -> None:
        """►► **Was nach dem Verknüpfen auf der Brücke bleibt**, ist der Kurs der Bank neben unserem – auf Kursdifferenzen. ◄◄
        Endet die Verknüpfung, geht es zurück."""
        bridge: dict[str, Decimal] = {p.source: p.chf for p in self.derived if p.account == ac.BRIDGE}
        undone = {x.undoes_id: x for x in self.explained if x.undoes_id is not None}
        back = {e.reverses_id: e.period for e in self.events if e.reverses_id}
        linked = {i for x in self.explained for i in x.event_ids}
        keys = {ln.key: ln for ln, _ in self.bank.values()}
        groups: list[tuple[str, list[int], list[int], Optional[date]]] = []
        for x in self.explained:
            if x.undoes_id is None and all(i in self.bank for i in x.line_ids):
                ends = [clock.month_of(clock.local_day(undone[x.id].created_at))] if x.id in undone else []
                ends += [back[i] for i in x.event_ids if i in back]
                groups.append((f"x{x.id}", x.line_ids, [*x.event_ids, *([x.money_event_id] if x.money_event_id else [])],
                               min(ends) if ends else None))
        for e in self.events:
            if e.reference in keys and e.id not in linked:
                groups.append((f"k{keys[e.reference].id}", [keys[e.reference].id], [e.id], back.get(e.id)))
        for source, line_ids, event_ids, end in groups:
            left = sum((bridge.get(f"l{i}", ZERO) for i in line_ids), ZERO) + sum(
                (bridge.get(f"e{i}", ZERO) for i in event_ids), ZERO)
            if not left:
                continue
            start = max([*(self.bank[i][0].booked_on.replace(day=1) for i in line_ids),
                         *(self.by_id[i].period for i in event_ids)])
            about = About(self.bank[line_ids[0]][0].booked_on, "Kurs der Bank", object_id=self.nr)
            self._add(source, start, lg.difference(-left), about)
            if end is not None:
                self._add(f"{source}:x", max(start, end), lg.difference(left), about)

    # ─── MWST von Hand, Goodwill ────────────────────────────────────────────────────────────────────

    def _by_hand(self) -> None:
        rows = {r.id: r for r in self._rows(VatEntry)}
        for r in rows.values():
            month = clock.next_month(clock.next_month(r.quarter))
            moves = lg.hand_entry(r.box, r.amount, r.cost_kind or "other")
            day = clock.local_day(r.created_at)
            if r.voids_id is not None:
                month, moves = max(month, clock.month_of(day)), lg.negated(moves)
            self._add(f"v{r.id}", month, moves, About(day, words.joined([f"MWST von Hand, Ziffer {r.box}", r.reason])[:TEXT_MAX],
                                                      object_id=self.nr))

    def _goodwill(self) -> None:
        """►► **Der Goodwill verliert jeden Monat ein Sechzigstel** – gebucht, sobald der Monat abgeschlossen ist. ◄◄"""
        back = {e.reverses_id: e.period for e in self.events if e.reverses_id}
        for nr, t in getattr(self, "bought", {}).items():
            month, lost = self.by_id[nr].period, ZERO
            for n in range(1, lg.GOODWILL_MONTHS + 1):
                if self.closed is None or month > self.closed or month >= back.get(nr, date.max):
                    break
                chf = lg.goodwill(t.goodwill, n)
                lost += chf
                self._add(f"t{t.id}:{month:%Y-%m}", month, lg.goodwill_moves(chf), About(month, "Abschreibung Goodwill",
                                                                                         object_id=self.nr))
                month = clock.next_month(month)
            if nr in back:
                self._add(f"t{t.id}:x", back[nr], lg.negated(lg.goodwill_moves(lost)),
                          About(back[nr], "Abschreibung Goodwill zurückgenommen", object_id=self.nr))

    # ─── Festgeschriebenes ──────────────────────────────────────────────────────────────────────────

    @cached_property
    def closings(self) -> list[LedgerClosing]:
        return self.db.query(LedgerClosing).filter(LedgerClosing.company_object_id == self.nr).order_by(LedgerClosing.month).all()

    def refresh(self) -> None:
        """Nach dem Festschreiben eines Monats: das Geschriebene neu lesen – das Abgeleitete bleibt."""
        self.__dict__.pop("closings", None)
        self.__dict__.pop("written", None)
        self.__dict__.pop("layers", None)

    @property
    def last(self) -> Optional[date]:
        return self.closings[-1].month if self.closings else None

    @cached_property
    def written(self) -> list[lg.Posting]:
        months = {c.id: c.month for c in self.closings}
        out = []
        for p in self.db.query(LedgerPost).filter(LedgerPost.closing_id.in_(months)).order_by(LedgerPost.id) if months else []:
            out.append(lg.Posting(p.source, months[p.closing_id], p.account, p.chf))
            self.about[p.source] = About(p.day, p.text, p.journal_no, p.object_id)
        return out

    @property
    def postings(self) -> list[lg.Posting]:
        """►► **Was gilt**: Festgeschriebenes, wie es geschrieben ist, danach das Abgeleitete und die Berichtigungen. ◄◄"""
        return [*lg.placed(self.derived, self.written, self.last), *self.corrected]

    @property
    def changed(self) -> bool:
        """Bucht der Code nach einem anderen Kontenplan als im letzten festgeschriebenen Monat?"""
        return bool(self.closings) and self.closings[-1].plan != plan.checksum()

    @property
    def corrected(self) -> list[lg.Posting]:
        """►► **Die Berichtigungen, die noch nicht festgeschrieben sind** ◄◄ – nur nach einer Änderung am Kontenplan; ohne sie ist
        ein Unterschied ein Fehler und hält an (``ledger_close.differs``)."""
        rows = lg.corrections(self.derived, self.written, self.last) if self.changed else []
        for p in rows:
            about = self.about[p.source.split(":c")[0]]
            self.about[p.source] = replace(about, text=words.joined(["Berichtigung der Übersetzung", about.text])[:TEXT_MAX])
        return rows

    # ─── Der Jahresabschluss: eine Schicht neben den Monaten (Buchhaltung 4) ────────────────────────

    def year_of(self, day: date) -> int:
        """Zu welchem Geschäftsjahr ein Tag gehört – das erste darf länger sein als ein Kalenderjahr."""
        first = self.company.first_year_end
        return first.year if first is not None and day <= first else day.year

    def start_of(self, year: int) -> date:
        """Ab hier zählen Ertrag und Aufwand dieses Geschäftsjahrs."""
        first = self.company.first_year_end
        return date.min if first is not None and year <= first.year else date(year, 1, 1)

    @cached_property
    def entries(self) -> dict[int, list[YearEntry]]:
        """Je Jahr die Entscheide, die gelten: keine ersetzte Zeile, keine entfernte."""
        rows = self._rows(YearEntry)
        gone = {r.replaces_id for r in rows}
        out: dict[int, list[YearEntry]] = defaultdict(list)
        for r in rows:
            if r.id not in gone and not r.data.get("gone"):
                out[r.year].append(r)
        return dict(sorted(out.items()))

    def open_at(self, month: date) -> list[Stand]:
        """►► **Was an jedem Beleg am Ende eines Monats offen ist** ◄◄ – seine Summen sind «Kunden schulden uns» und «Lieferanten»."""
        sums: dict[int, list[Decimal]] = defaultdict(lambda: [ZERO, ZERO, ZERO])
        for s in self.stands:
            if s.period <= month:
                sums[s.voucher] = [a + b for a, b in zip(sums[s.voucher], (s.open, s.chf, s.deposits))]
        return [Stand(nr, month, *found) for nr, found in sums.items() if any(found)]

    def foreign_at(self, month: date) -> dict[int, tuple[Decimal, Decimal]]:
        """Was am Ende eines Monats in EUR offen ist: Bank, Kunden, Lieferanten – in EUR und in Franken, wie gebucht."""
        sums: dict[int, list[Decimal]] = defaultdict(lambda: [ZERO, ZERO])
        for rows in self.abroad.values():
            sums[ac.BANK_EUR][0] += sum((amount for m, amount, _ in rows if m <= month), ZERO)
        if ac.BANK_EUR in sums:
            sums[ac.BANK_EUR][1] = lg.balances(self.postings, month).get(ac.BANK_EUR, ZERO)
        for s in self.open_at(month):
            v = self.vouchers[s.voucher]
            if v.currency != money.HOME_CURRENCY and s.chf:
                found = sums[ac.CUSTOMERS if v.direction == "in" else ac.SUPPLIERS]
                found[0] += s.open
                found[1] += s.chf
        return {a: (eur, chf) for a, (eur, chf) in sums.items() if eur or chf}

    def before(self, year: int, earlier: Iterable[lg.Posting] = ()) -> dy.Before:
        """Was am Ende eines Geschäftsjahrs ohne seine eigenen Entscheide dasteht."""
        end, rows = date(year, 12, 1), [*self.postings, *earlier]
        stock = {a: chf for a, chf in lg.balances(rows, end).items() if ac.side_of(a) != ac.PROFIT}
        result = {a: chf for a, chf in lg.balances(rows, end, self.start_of(year)).items() if ac.side_of(a) == ac.PROFIT}
        last = [r.amount for y, found in self.entries.items() if y < year for r in found if r.item == dy.HOLIDAY]
        return dy.Before({**stock, **result}, last[-1] if last else ZERO, self.foreign_at(end))

    @cached_property
    def layers(self) -> dict[int, list[lg.Posting]]:
        """►►► **Die Buchungen jedes Jahresabschlusses** – abgeleitet aus seinen Entscheiden, ein Jahr nach dem anderen. ◄◄◄"""
        out: dict[int, list[lg.Posting]] = {}
        for year, rows in self.entries.items():
            before = self.before(year, [p for found in out.values() for p in found])
            out[year] = dy.layer(year, [as_entry(r) for r in rows], before)
            for r in rows:
                name = dy.ITEMS[r.item].word if r.item in dy.ITEMS else dy.ROWS[r.item].word if r.item in dy.ROWS else ""
                about = About(dy.end_of(year), words.joined([f"Jahresabschluss {year}", name, r.reason])[:TEXT_MAX], object_id=self.nr)
                self.about[f"y{r.id}"] = about
                self.about[f"y{r.id}:b"] = replace(about, day=date(year + 1, 1, 1),
                                                   text=words.joined([f"Aus dem Jahresabschluss {year} zurück", name, r.reason])[:TEXT_MAX])
        return out

    @property
    def shown(self) -> list[lg.Posting]:
        """►► **Was gezeigt wird**: die Monate und dazu die Jahresabschlüsse. ◄◄ Festschreiben und Kontrollen lesen nur
        ``postings`` – ein Abschluss hält den laufenden Betrieb nie an."""
        return [*self.postings, *(p for found in self.layers.values() for p in found)]


def as_entry(r: YearEntry) -> dy.Entry:
    return dy.Entry(r.id, r.item, r.amount, r.debit or 0, r.credit or 0, r.back, Decimal(str(r.data.get("extra") or 0)))
