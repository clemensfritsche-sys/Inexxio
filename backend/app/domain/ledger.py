"""►►► **Vom Geldereignis zur Buchung – rein, ohne Datenbank** (Buchhaltung 3a). ◄◄◄
(Soll ``docs/konzept/buchhaltung-start.md`` §3 und Etappe 3a; die Konten ``domain/accounts``)

Eine ``Posting`` ist ein Betrag in Franken auf einem Konto: **Plus = Soll, Minus = Haben**. Je Quelle ist die Summe 0
(``assert_balanced``).

►► **Drei Gedanken tragen alles:** ◄◄

1. **Jeder Beleg ist ein Saldo** (``Voucher``). Seine Ereignisse kommen in der Reihenfolge des Journals; jede Buchung liest nur,
   was vor ihr war – darum ändert ein späteres Ereignis nie eine frühere Buchung. Was eine Vorauszahlung ist, sagt dieselbe
   Rechnung wie bei der MWST (``vat_return.Prepaid``). Steht der Beleg auf 0, geht ein Rest in Franken auf Kursdifferenzen.
2. **Die Bank bucht nur ihr Auszug.** Eine Zahlung per Überweisung und ihre Bankzeile treffen sich auf der Brücke
   (``accounts.BRIDGE``): was dort steht, ist unterwegs oder noch zu erklären. So ist das Konto Bank immer der Kontostand.
3. **Eine Gegenbuchung ist das Original mit umgekehrten Vorzeichen** – nie neu gerechnet.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Iterable, Mapping, Optional, Sequence

from . import accounts as ac
from . import money as m
from . import vat_return as vr
from .errors import Conflict

ZERO, CENT = Decimal(0), Decimal("0.01")
#: (Konto, Betrag) – Plus = Soll.
Moves = list[tuple[int, Decimal]]
#: So viele Monate trägt der Goodwill (linear; der Treuhänder bestätigt es).
GOODWILL_MONTHS = 60


@dataclass(frozen=True)
class Posting:
    """Ein Betrag auf einem Konto. ``source`` nennt die Quelle (``e12`` Geldereignis, ``l5`` Bankzeile …)."""

    source: str
    period: date
    account: int
    chf: Decimal


@dataclass(frozen=True)
class Fact:
    """Ein Geldereignis eines Belegs, wie es im Journal steht (Zeilen immer positiv, ausser an Gegenbuchung und Gutschrift
    eines Lieferanten). ``event`` ist dasselbe, das die MWST rechnet. ``split``: die Positionen einer Lieferantenrechnung
    am Auftrag (Steuercode, Art, Netto in ihrer Währung)."""

    event: vr.Event
    method: Optional[str] = None
    credits: Optional[int] = None
    reverses: Optional[int] = None
    reason: Optional[str] = None
    split: tuple[tuple[str, str, Decimal], ...] = ()


def merged(source: str, period: date, moves: Iterable[tuple[int, Decimal]]) -> list[Posting]:
    """Je Konto ein Betrag; was sich aufhebt, steht nicht da."""
    by: dict[int, Decimal] = defaultdict(lambda: ZERO)
    for account, chf in moves:
        by[account] += chf
    return [Posting(source, period, a, chf) for a, chf in sorted(by.items()) if chf]


def negated(moves: Iterable[tuple[int, Decimal]]) -> Moves:
    return [(a, -chf) for a, chf in moves]


def spread(total: Decimal, weights: Sequence[tuple[int, Decimal]]) -> Moves:
    """►► Einen Betrag nach Gewicht auf Konten verteilen – der Rest geht an das grösste, kein Rappen verloren. ◄◄"""
    by: dict[int, Decimal] = defaultdict(lambda: ZERO)
    for account, w in weights:
        by[account] += w
    whole = sum(by.values(), ZERO)
    if not whole:
        by = {next(iter(by)): Decimal(1)} if by else {}
        whole = Decimal(1)
    out = {a: (total * w / whole).quantize(CENT, ROUND_HALF_UP) for a, w in by.items()}
    if out:
        out[max(by, key=lambda a: (abs(by[a]), -a))] += total - sum(out.values(), ZERO)
    return list(out.items())


# ---------------------------------------------------------------------------
# Ein Beleg
# ---------------------------------------------------------------------------

@dataclass
class Voucher:
    """►►► **Ein Beleg und sein Saldo** – verkauft (``sale``) oder von einem Lieferanten. ◄◄◄"""

    sale: bool
    cost_kind: Optional[str] = None
    foreign: bool = False
    #: Offen in der Währung des Belegs und in Franken (Verkauf: Plus = man schuldet uns; Einkauf: Minus = wir schulden).
    open: Decimal = ZERO
    open_chf: Decimal = ZERO
    #: Was Anzahlungs- und Teilrechnungen auf «Anzahlungen von Kunden» stehen haben.
    deposits: Decimal = ZERO
    final: bool = False
    prepaid: vr.Prepaid = field(default_factory=vr.Prepaid)
    #: Als Rappen erledigt – das nächste Ereignis nimmt es zurück.
    settled: Decimal = ZERO
    kinds: dict[object, str] = field(default_factory=dict)
    done: dict[object, tuple[Moves, Decimal]] = field(default_factory=dict)
    costs: dict[str, dict[int, Decimal]] = field(default_factory=lambda: defaultdict(lambda: defaultdict(lambda: ZERO)))

    @property
    def account(self) -> int:
        return ac.CUSTOMERS if self.sale else ac.SUPPLIERS

    @property
    def rest(self) -> int:
        """Wohin der letzte Rest geht: in fremder Währung ist es der Kurs, sonst sind es ein paar Rappen."""
        return ac.RATES if self.foreign else ac.DISCOUNT

    def post(self, f: Fact) -> list[Posting]:
        """►► **Was dieses Ereignis bucht** – und der Saldo danach. ◄◄"""
        moves: Moves = [(self.account, self.settled), (self.rest, -self.settled)]
        if f.reverses in self.done:
            back, amount = self.done[f.reverses]
            direct, amount = negated(back), -amount
        else:
            direct, amount = self._sale(f) if self.sale else self._purchase(f)
        self.done[f.event.id] = (direct, amount)
        self.kinds[f.event.id] = f.event.kind
        self.deposits -= sum((chf for a, chf in direct if a == ac.DEPOSITS), ZERO)
        self.open += amount
        moves += direct
        if self.sale:
            moves += self._prepaid(f.event)
        self.open_chf += sum((chf for a, chf in moves if a == self.account), ZERO)
        return merged(f"e{f.event.id}", f.event.period, [*moves, *self._rest()])

    def _prepaid(self, e: vr.Event) -> Moves:
        """Was von den Vorauszahlungen neu als solche gilt oder wegfällt: von «Kunden» zu «Anzahlungen» und Steuer."""
        out: Moves = []
        for r in self.prepaid.after(e):
            out += [(self.account, r.net + r.tax), (ac.DEPOSITS, -r.net), (ac.VAT_OUT, -r.tax)]
        return out

    @property
    def left(self) -> Decimal:
        """Was wirklich offen ist: eine Vorauszahlung ohne Rechnung zählt nicht als Guthaben des Kunden."""
        return self.open + (max(ZERO, self.prepaid.paid - self.prepaid.claimed) if self.sale else ZERO)

    def _rest(self) -> Moves:
        """Steht der Beleg auf 0, ist ein Rest in Franken eine Kursdifferenz; ein paar Rappen offen gelten als erledigt –
        in fremder Währung steckt der Kurs auch dann darin."""
        self.settled = ZERO
        left = self.left
        if not self.open_chf or abs(left) > m.TOLERANCE:
            return []
        rest, self.open_chf = self.open_chf, ZERO
        if left:
            self.settled = rest
        return [(self.account, -rest), (self.rest, rest)]

    # ─── Verkauf ────────────────────────────────────────────────────────────────────────────────────

    def _sale(self, f: Fact) -> tuple[Moves, Decimal]:
        e, rows = f.event, f.event.rows
        gross = sum((r.net + r.tax for r in rows), ZERO)
        tax: Moves = [(ac.VAT_OUT, -r.tax) for r in rows]
        if e.kind in m.INVOICE_KINDS or e.kind == m.OVERPAYMENT:
            return [(ac.CUSTOMERS, gross), *tax, *self._income(e)], e.amount
        if e.kind in (m.CREDIT, m.WRITEOFF):
            return [(ac.CUSTOMERS, -gross), *negated(tax), *self._less(f)], -e.amount
        if e.kind == m.PAYMENT:
            return [(ac.of(ac.PAID_IN, f.method, "Der Weg"), gross), (ac.CUSTOMERS, -gross)], -e.amount
        if e.kind == m.REFUND:
            return [(ac.CUSTOMERS, gross), (ac.of(ac.PAID_IN, f.method, "Der Weg"), -gross)], e.amount
        raise Conflict(f"Das Geldereignis «{e.kind}» kennt der Kontenplan im Verkauf nicht.", code="untranslated")

    def _income(self, e: vr.Event) -> Moves:
        """Eine Anzahlung ist noch kein Ertrag; die Schlussrechnung macht aus dem, was davon noch steht, Ertrag."""
        if e.kind in (m.DEPOSIT, m.PARTIAL):
            return [(ac.DEPOSITS, -r.net) for r in e.rows]
        if e.kind in (m.FEE, m.OVERPAYMENT):
            return [(ac.OTHER_INCOME, -r.net) for r in e.rows]
        return [*((ac.of(ac.INCOME, r.code, "Der Steuercode"), -r.net) for r in e.rows),
                (ac.DEPOSITS, self.deposits), (ac.SALES, -self.deposits)]

    def _less(self, f: Fact) -> Moves:
        """Eine Minderung: zuerst, was als Anzahlung steht, sonst der Ertrag bzw. Skonto oder Verlust."""
        net = sum((r.net for r in f.event.rows), ZERO)
        target = self.kinds.get(f.credits)
        if f.event.kind == m.WRITEOFF:
            account, held = ac.discount_account(f.reason), self.deposits
        else:
            account = ac.OTHER_INCOME if target == m.FEE else ac.SALES
            held = self.deposits if target in (m.DEPOSIT, m.PARTIAL) else ZERO
        first = min(held, net) if held > 0 else ZERO
        return [(ac.DEPOSITS, first), (account, net - first)]

    # ─── Einkauf ────────────────────────────────────────────────────────────────────────────────────

    def _purchase(self, f: Fact) -> tuple[Moves, Decimal]:
        e = f.event
        gross = sum((r.net + r.tax for r in e.rows), ZERO)
        if e.kind in (m.SUPPLIER_INVOICE, m.IMPORT):
            moves: Moves = [(ac.SUPPLIERS, -gross)]
            for r in e.rows:
                cost = spread(r.net, self._weights(f, r.code)) if r.net else []
                for a, chf in cost:
                    self.costs[r.code][a] += chf
                moves += [*cost, *self._input(r, 1)]
            return moves, -e.amount
        if e.kind == m.WRITEOFF:
            moves = [(ac.SUPPLIERS, gross)]
            for r in e.rows:
                moves += [*negated(spread(r.net, self._spent(r.code))), *self._input(r, -1)]
            return moves, e.amount
        if e.kind == m.OVERPAYMENT:
            return [*spread(gross, self._spent(None)), (ac.SUPPLIERS, -gross)], -e.amount
        if e.kind == m.PAYMENT:
            return [(ac.SUPPLIERS, gross), (ac.of(ac.PAID_OUT, f.method, "Der Weg"), -gross)], e.amount
        if e.kind == m.REFUND:
            return [(ac.of(ac.PAID_OUT, f.method, "Der Weg"), gross), (ac.SUPPLIERS, -gross)], -e.amount
        raise Conflict(f"Das Geldereignis «{e.kind}» kennt der Kontenplan im Einkauf nicht.", code="untranslated")

    def _input(self, r: vr.Row, sign: int) -> Moves:
        """Die Vorsteuer; die Bezugsteuer schuldet man und zieht sie zugleich ab."""
        account = ac.VAT_ORDERS if vr.input_box(self.cost_kind) == "400" else ac.VAT_FIRM
        if r.code != m.ACQUISITION:
            return [(account, sign * r.tax)]
        tax = m.acquisition_tax(sign * r.net, r.rate)
        return [(account, tax), (ac.VAT_OUT, -tax)]

    def _weights(self, f: Fact, code: str) -> list[tuple[int, Decimal]]:
        if self.cost_kind is not None:
            return [(ac.of(ac.COSTS, self.cost_kind, "Die Kostenart"), Decimal(1))]
        found = [(ac.of(ac.BILL_LINES, kind, "Die Art der Position"), net) for c, kind, net in f.split if c == code]
        if not found:
            raise Conflict("Eine Lieferantenrechnung am Auftrag hat keine Positionen – so ist unklar, ob es Ware oder Arbeit ist.",
                           code="untranslated")
        return found

    def _spent(self, code: Optional[str]) -> list[tuple[int, Decimal]]:
        """Worauf der Aufwand dieses Belegs steht – dorthin gehen auch Skonto und was der Lieferant behielt."""
        rows = [*self.costs[code].items()] if code in self.costs else [
            x for by in self.costs.values() for x in by.items()]
        if rows:
            return rows
        return [(ac.of(ac.COSTS, self.cost_kind, "Die Kostenart") if self.cost_kind else ac.WORK, Decimal(1))]


# ---------------------------------------------------------------------------
# Was keinen Beleg hat
# ---------------------------------------------------------------------------

def _d(value: Any) -> Decimal:
    return Decimal(str(value or 0))


def _car(slip: Optional[Mapping[str, Any]]) -> Decimal:
    return sum((_d(ln["amount"]) for ln in slip["earnings"] if ln["kind"] == "benefit_car"), ZERO) if slip else ZERO


def wages(slip: Mapping[str, Any], period: date, before: Optional[Mapping[str, Any]] = None) -> Moves:
    """►► **Eine Lohnabrechnung.** ◄◄ Spesen mit Quittung stehen schon bei der Bestätigung (``expense``); hier verlassen sie
    nur die Auszahlung. Der Privatanteil Geschäftsauto hebt sich auf – es bleibt seine Steuer. Eine neue Fassung (``before``)
    bucht nur den Unterschied."""
    tax = sum((i.tax for i in vr.benefit(_car(slip) - _car(before), period, None)), ZERO)
    return [*_slip(slip), *(negated(_slip(before)) if before else []), (ac.STAFF_OTHER, tax), (ac.VAT_OUT, -tax)]


def _slip(slip: Mapping[str, Any]) -> Moves:
    out: Moves = []
    for key, sign in (("earnings", 1), ("deductions", -1), ("after_net", 1)):
        for ln in slip.get(key, ()):
            if ln["kind"] not in ac.WAGES:
                ac.of(ac.WAGES, ln["kind"], "Die Lohnart")
            account = ac.WAGES[ln["kind"]]
            if account is not None:
                out += [(account, sign * _d(ln["amount"])), (ac.PAYABLE, -sign * _d(ln["amount"]))]
    firm = _d(slip["employer"]["total"])
    return [*out, (602, firm), (ac.SOCIAL, -firm)]


def expense(amount: Decimal, vat: Decimal) -> Moves:
    """Eine bestätigte Spesenquittung – mit dem nächsten Lohn ausbezahlt."""
    return [(ac.STAFF_OTHER, amount - vat), (ac.VAT_FIRM, vat), (ac.PAYABLE, -amount)]


def wage_file(total: Decimal) -> Moves:
    """Eine Zahlungsdatei der Löhne."""
    return [(ac.PAYABLE, total), (ac.BRIDGE, -total)]


def depreciation(done: Decimal, retired: Decimal) -> Moves:
    """Abschreibung und ausgebuchter Buchwert."""
    return [(ac.WEAR, done), (ac.SOLD, retired), (ac.FIXED, -done - retired)]


def takeover(parts: Mapping[str, Decimal], price: Decimal) -> Moves:
    """Der Kauf des Betriebs: seine Teile an den Restkaufpreis."""
    return [*((ac.TAKEOVER[k], -v if k == "debts" else v) for k, v in parts.items()), (242, -price)]


def goodwill(total: Decimal, n: int) -> Decimal:
    """►► Was der Goodwill im n-ten Monat verliert (1 bis 60) – linear, zusammen genau der ganze Betrag. ◄◄"""
    if not 1 <= n <= GOODWILL_MONTHS:
        return ZERO

    def until(k: int) -> Decimal:
        return (total * k / GOODWILL_MONTHS).quantize(CENT, ROUND_HALF_UP)
    return until(n) - until(n - 1)


def goodwill_moves(chf: Decimal) -> Moves:
    return [(ac.WEAR, chf), (171, -chf)]


def bank_word(word: str, chf: Decimal) -> Moves:
    """Eine freie Bankbuchung: von der Brücke auf das Konto ihres Worts (Plus = Gutschrift)."""
    return [(ac.BRIDGE, chf), (ac.of(ac.WORDS, word, "Das Wort"), -chf)]


def payout(line: Decimal, cards: Decimal) -> Moves:
    """Die Auszahlung des Kartendienstes: die Zahlungen verlassen «Kartengeld unterwegs», der Unterschied ist die Gebühr."""
    return [(ac.BRIDGE, line), (ac.FEES, cards - line), (ac.CARDS, -cards)]


def bank_line(chf: Decimal, account: int) -> Moves:
    """Eine Zeile des Kontoauszugs – was sie ist, sagt ihre Erklärung."""
    return [(account, chf), (ac.BRIDGE, -chf)]


def difference(chf: Decimal) -> Moves:
    """Was nach dem Verknüpfen auf der Brücke übrig bleibt (Kurs der Bank neben dem Kurs der Zahlung)."""
    return [(ac.BRIDGE, chf), (ac.RATES, -chf)]


def hand_entry(box: str, amount: Decimal, cost_kind: str) -> Moves:
    """►► **Ziffer 410, 415, 420**: mehr Vorsteuer macht den Aufwand kleiner, weniger macht ihn grösser. ◄◄"""
    chf = vr.BY_HAND[box] * amount
    return [(ac.VAT_FIRM, chf), (ac.of(ac.COSTS, cost_kind, "Die Kostenart"), -chf)]


@dataclass(frozen=True)
class VatSums:
    """Was eine freigegebene MWST-Abrechnung trägt."""

    output: Decimal = ZERO
    orders: Decimal = ZERO
    firm: Decimal = ZERO
    payable: Decimal = ZERO


def vat_sums(lines: Iterable[Mapping[str, Any]], payable: Decimal) -> VatSums:
    """Aus den eingefrorenen Ziffern (``vat_releases.data``)."""
    tax = {ln["box"]: sum((_d(i["tax"]) for i in ln["items"]), ZERO) for ln in lines}
    firm = tax.get("405", ZERO) + sum((s * tax.get(b, ZERO) for b, s in vr.BY_HAND.items()), ZERO)
    output = sum((v for b, v in tax.items() if b in (*vr.RATE_BOXES, *vr.ACQUISITION_BOX.values())), ZERO)
    return VatSums(output, tax.get("400", ZERO), firm, payable)


def vat_release(now: VatSums, before: VatSums) -> Moves:
    """►►► **Die Freigabe der MWST**: Umsatzsteuer und Vorsteuer des Quartals gehen auf 0, was zu bezahlen ist, wird Schuld;
    der Rappen dazwischen auf 408. ◄◄◄ Eine Korrektur bucht nur, was sich gegenüber der letzten Freigabe ändert."""
    moves: Moves = [(ac.VAT_OUT, now.output - before.output), (ac.VAT_ORDERS, before.orders - now.orders),
                    (ac.VAT_FIRM, before.firm - now.firm), (ac.VAT, before.payable - now.payable)]
    return [*moves, (ac.DISCOUNT, -sum((chf for _, chf in moves), ZERO))]


# ---------------------------------------------------------------------------
# Kontrolle und Salden
# ---------------------------------------------------------------------------

def unbalanced(postings: Iterable[Posting]) -> dict[str, Decimal]:
    """Quellen, deren Soll nicht gleich ihrem Haben ist – leer, sonst ist die Übersetzung falsch."""
    by: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for p in postings:
        by[p.source] += p.chf
    return {s: chf for s, chf in by.items() if chf}


def balances(postings: Iterable[Posting], until: date, since: Optional[date] = None) -> dict[int, Decimal]:
    """Je Konto sein Saldo aus den Monaten ``since`` bis ``until`` (erste Monatstage, ``since`` leer = von Anfang an)."""
    out: dict[int, Decimal] = defaultdict(lambda: ZERO)
    for p in postings:
        if p.period <= until and (since is None or p.period >= since):
            out[p.account] += p.chf
    return {a: chf for a, chf in sorted(out.items()) if chf}


# ---------------------------------------------------------------------------
# Festschreiben
# ---------------------------------------------------------------------------

def next_month(month: date) -> date:
    return date(month.year + month.month // 12, month.month % 12 + 1, 1)


def placed(derived: Iterable[Posting], written: Sequence[Posting], last: Optional[date]) -> list[Posting]:
    """►►► **Festgeschriebenes bleibt, wo und wie es steht; was erst danach dazukam, steht im nächsten Monat.** ◄◄◄ ``last``:
    der letzte festgeschriebene Monat."""
    have = {p.source for p in written}
    rest = [p for p in derived if p.source not in have]
    if last is not None:
        rest = [replace(p, period=max(p.period, next_month(last))) for p in rest]
    return [*written, *rest]


#: Eine Berichtigung trägt die Quelle, die sie berichtigt, und den Monat, in dem sie steht: ``e12:c2027-05``.
_CORRECTS = ":c"


def _gaps(derived: Iterable[Posting], written: Iterable[Posting]) -> dict[str, dict[int, Decimal]]:
    """Je festgeschriebener Quelle, was heute anders rechnet – samt dem, was davon schon berichtigt ist."""
    now: dict[str, dict[int, Decimal]] = defaultdict(lambda: defaultdict(lambda: ZERO))
    then: dict[str, dict[int, Decimal]] = defaultdict(lambda: defaultdict(lambda: ZERO))
    for p in written:
        then[p.source.split(_CORRECTS)[0]][p.account] += p.chf
    for p in derived:
        if p.source in then:
            now[p.source][p.account] += p.chf
    out = {}
    for source, moves in sorted(then.items()):
        left = {a: now[source][a] - moves[a] for a in sorted({*moves, *now[source]})}
        if any(left.values()):
            out[source] = {a: chf for a, chf in left.items() if chf}
    return out


def deviations(derived: Iterable[Posting], written: Iterable[Posting]) -> list[str]:
    """►► **Welche festgeschriebenen Quellen heute anders rechnen** ◄◄ – leer, sonst hält das Festschreiben an."""
    return list(_gaps(derived, written))


def corrections(derived: Iterable[Posting], written: Iterable[Posting], last: date) -> list[Posting]:
    """►►► **Ist die Übersetzung im Code geändert, wird der Unterschied berichtigt** ◄◄◄ – je Quelle eine Buchung im ersten
    offenen Monat. Das Festgeschriebene bleibt; Kontrollkonten, die niemand umbuchen darf, stimmen danach von selbst."""
    month = next_month(last)
    return [Posting(f"{source}{_CORRECTS}{month:%Y-%m}", month, a, chf)
            for source, moves in _gaps(derived, written).items() for a, chf in moves.items()]
