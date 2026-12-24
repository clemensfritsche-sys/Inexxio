"""►►► **Die MWST-Abrechnung – rein** (Buchhaltung Etappe 1a, ``docs/konzept/buchhaltung-start.md`` §5). ◄◄◄

Keine Datenbank, keine Uhr. Aus den Geldereignissen eines Belegs werden **Posten** (``Item``): welche Ziffer des Formulars
der ESTV, welcher Betrag in Franken, aus welchem Ereignis. Die Abrechnung ist ihre Summe – nie gespeichert.

* **Vereinbarte Entgelte** (MWSTG 39 Abs. 1): der Umsatz zählt mit der Rechnung, nie mit der Zahlung. **Ausnahme die
  Vorauszahlung** (MWSTG 40 Abs. 1 Bst. c): sie zählt mit dem Geldeingang, und die spätere Rechnung zählt nur noch, was
  darüber hinausgeht (``sale``) – so zählt jeder Franken genau einmal.
* **Minderung** (Gutschrift, Skonto, uneinbringlich, zurückbezahlte Vorauszahlung) steht in Ziffer 235; war das Entgelt
  von der Steuer befreit oder im Ausland, sinkt zugleich 220 bzw. 221 – sonst zöge man es zweimal ab.
* **Schadenersatz** ist kein Entgelt: nur Ziffer 910.
* **Vorsteuer** (``purchase``): Material und Fremdarbeiten (und alles am Auftrag) 400, das Übrige 405. Die Bezugsteuer
  steht in 383 und gleich hoch als Vorsteuer.
* **Geschuldet ist Umsatz × Satz, ohne Runden dazwischen** (``result``) – so rechnet der Bund die Datei nach. Unsere Papiere
  runden je Rechnung; der Unterschied wird gezeigt (``Return.difference``), über ``DIFFERENCE_MAX`` stimmt etwas nicht.
* Ein unbekannter Steuercode oder Satz **hält an** (mit einem Satz), nie still unter «Übriges».
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, Optional

from . import money as m
from .errors import Conflict, Invalid

D = Decimal
CENT = D("0.01")
ZERO = D(0)

#: ►► Ab wann der Unterschied zwischen Formular und Papieren kein Runden mehr ist (**unsere** Grenze, je Quartal). ◄◄
DIFFERENCE_MAX = D("1.00")

#: ►► **Der Beginn der MWST-Pflicht** (von der ESTV bestätigt): die erste Abrechnung ist das erste Quartal 2027. ◄◄
LIABLE_FROM = date(2027, 1, 1)


@dataclass(frozen=True)
class Box:
    """Eine Ziffer des Formulars: ihr Wort und wofür sie steht (Hover)."""

    word: str
    hint: str = ""


#: ►►► **Die Ziffern des Formulars der ESTV** (Sätze seit 1.1.2024), in seiner Reihenfolge. ◄◄◄
BOXES: dict[str, Box] = {
    "200": Box("Total der Entgelte", "Alle Rechnungen netto, auch Ausfuhr; dazu Vorauszahlungen, für die noch keine Rechnung steht."),
    "220": Box("Ausfuhr", "Von der Steuer befreit – braucht den Ausfuhrnachweis."),
    "221": Box("Leistungen im Ausland", "Ort der Leistung im Ausland."),
    "235": Box("Entgeltsminderungen", "Gutschriften, Skonto, uneinbringliche Forderungen, zurückbezahlte Vorauszahlungen."),
    "299": Box("Steuerbarer Umsatz", "Total minus Abzüge."),
    "302": Box("Normalsatz bis 2023"), "303": Box("Normalsatz"),
    "312": Box("Reduzierter Satz bis 2023"), "313": Box("Reduzierter Satz"),
    "342": Box("Beherbergung bis 2023"), "343": Box("Beherbergung"),
    "382": Box("Bezugsteuer bis 2023"),
    "383": Box("Bezugsteuer", "Dienstleistungen aus dem Ausland – geschuldet und gleich hoch als Vorsteuer abgezogen."),
    "399": Box("Geschuldete Steuer"),
    "400": Box("Vorsteuer auf Material und Dienstleistungen", "Alles an Aufträgen, Material, Fremdarbeiten, Einfuhr."),
    "405": Box("Vorsteuer auf Investitionen und Betriebsaufwand", "Alle übrigen Kosten, Anschaffungen, Spesen."),
    "410": Box("Einlageentsteuerung", "Vorsteuer von früher, die man erst jetzt abziehen darf – von Hand, mit Grund und Beleg."),
    "415": Box("Vorsteuerkorrektur", "Vorsteuer zurückgeben, z. B. weil etwas nun privat genutzt wird – von Hand, mit Grund und Beleg."),
    "420": Box("Vorsteuerkürzung", "Vorsteuer kürzen, z. B. wegen Subventionen – von Hand, mit Grund und Beleg."),
    "479": Box("Abziehbare Vorsteuer"),
    "500": Box("Zu bezahlen"), "510": Box("Guthaben"),
    "910": Box("Kein Entgelt", "Schadenersatz und Entschädigungen – ohne Steuer."),
}

#: Satz → Ziffer (Umsatz) – ein neuer Satz braucht hier eine neue Zeile, sonst hält die Abrechnung an.
RATE_BOX: dict[Decimal, str] = {D("8.10"): "303", D("7.70"): "302", D("2.60"): "313", D("2.50"): "312",
                                D("3.80"): "343", D("3.70"): "342"}
ACQUISITION_BOX: dict[Decimal, str] = {D("8.10"): "383", D("7.70"): "382"}
RATE_BOXES: tuple[str, ...] = tuple(b for b in BOXES if b in RATE_BOX.values())

#: Steuercode unseres Verkaufs ohne Steuer → Ziffer, die ihn vom Total abzieht.
FREE_BOX: dict[str, str] = {"export": "220", m.ABROAD: "221", "reverse": "221", "outside": "221"}

#: Vorsteuer: Material und Leistungen Dritter – und alles, was an einem Auftrag hängt.
DIRECT_KINDS: tuple[str, ...] = ("material", "subcontract")
#: Was von Hand dazukommt – und ob es die Vorsteuer erhöht.
BY_HAND: dict[str, int] = {"410": 1, "415": -1, "420": -1}


def shows(box: str) -> str:
    """Was die Ziffer auf dem Formular trägt: den Umsatz (``net``), die Steuer (``tax``) oder beides."""
    if box in RATE_BOX.values() or box in ACQUISITION_BOX.values():
        return "both"
    return "net" if box in ("200", "220", "221", "235", "299", "910") else "tax"


def input_box(cost_kind: Optional[str]) -> str:
    """►► **400 oder 405** – ohne Kostenart (am Auftrag) 400. ◄◄"""
    return "400" if cost_kind is None or cost_kind in DIRECT_KINDS else "405"


# ─── Das Quartal ────────────────────────────────────────────────────────────────────────────────────

_QUARTER = re.compile(r"^(20\d\d)-Q([1-4])$")
QUARTER_FORM = "Das Quartal, z. B. 2027-Q1."


def quarter_of(day: date) -> str:
    return f"{day.year}-Q{(day.month - 1) // 3 + 1}"


def quarter_problem(value: str) -> Optional[str]:
    """Warum das kein Quartal ist – oder ``None``."""
    return None if _QUARTER.match(value or "") else f"«{value}» ist kein Quartal – so: 2027-Q1."


def quarter_start(value: str) -> date:
    """Der erste Tag des Quartals; eine falsche Form wird am Feld ``quarter`` abgewiesen."""
    why = quarter_problem(value)
    if why:
        raise Invalid(why, field="quarter")
    year, q = value.split("-Q")
    return date(int(year), 3 * int(q) - 2, 1)


def next_start(first: date) -> date:
    """Der erste Tag des folgenden Quartals."""
    return date(first.year + (first.month == 10), (first.month + 2) % 12 + 1, 1)


# ─── Posten ─────────────────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Row:
    """Eine Geldzeile in Franken."""

    code: str
    rate: Decimal
    net: Decimal
    tax: Decimal


@dataclass(frozen=True)
class Event:
    """Ein Geldereignis eines Belegs. ``kind`` ist bei einer Gegenbuchung die Art des Originals (ihre Zeilen tragen das
    Minus schon); ``prepaid``: eine Vorauszahlung mit Quittung, ihre Rückzahlung oder ihre Gegenbuchung; ``gross``: der
    Betrag in der Währung des Belegs (leer = seine Franken)."""

    id: object
    kind: str
    period: date
    rows: tuple[Row, ...]
    prepaid: bool = False
    gross: Optional[Decimal] = None
    #: Eine Gutschrift: welche Rechnung (``id``) sie mindert.
    credits: object = None

    @property
    def amount(self) -> Decimal:
        """Der Betrag in der Währung des Belegs."""
        return sum((r.net + r.tax for r in self.rows), ZERO) if self.gross is None else self.gross


@dataclass(frozen=True)
class Item:
    """Ein Posten der Abrechnung: Ziffer, Umsatz und Steuer, Monat, und woher er kommt."""

    box: str
    period: date
    net: Decimal = ZERO
    tax: Decimal = ZERO
    rate: Decimal = ZERO
    source: object = None
    note: str = ""


def _taxed_box(code: str, rate: Decimal) -> str:
    if code not in m.CODES or rate not in RATE_BOX:
        raise Conflict(f"Der Steuercode «{code}» mit {rate} % hat keine Ziffer in der MWST-Abrechnung.")
    return RATE_BOX[rate]


def _output(event: Event, row: Row, *, minus: bool, note: str = "") -> list[Item]:
    """Ein Entgelt (``minus``: seine Minderung) auf die Ziffern verteilt."""
    if row.net == 0 and row.tax == 0:
        return []
    sign = -1 if minus else 1

    def item(box: str, net: Decimal, tax: Decimal = ZERO) -> Item:
        return Item(box, event.period, net, tax, row.rate, event.id, note)
    if row.code == m.DAMAGES:
        return [item("910", sign * row.net)]
    out = [item("235" if minus else "200", row.net)]
    if row.code in FREE_BOX:
        return [*out, item(FREE_BOX[row.code], sign * row.net)]
    return [*out, item(_taxed_box(row.code, row.rate), sign * row.net, sign * row.tax)]


def _pair() -> list[Decimal]:
    return [ZERO, ZERO]


@dataclass
class Prepaid:
    """►►► **Die Vorauszahlungen eines Belegs – EINE Anrechnung**, für die MWST und für die Bücher (``domain/ledger``). ◄◄◄

    ``after`` sagt je Ereignis, was sich ändert: eine Vorauszahlung zählt, bis eine Rechnung sie deckt. Auch was nach der
    Rechnung zurückbezahlt oder behalten wurde, ist keine Vorauszahlung mehr – sonst zählte es zweimal. Gedeckt wird in der
    Währung des Belegs; eine Kursdifferenz ist keine offene Vorauszahlung.

    Eine zweite Schlussrechnung ersetzt die erste («Rechnung ersetzen»): beanspruchen kann dieselbe Leistung nur eine –
    sonst gälte von zu viel bezahltem Geld nach dem Ersetzen weniger als Vorauszahlung, und seine Steuer fehlte."""

    held: dict[tuple[str, Decimal], list[Decimal]] = field(default_factory=lambda: defaultdict(_pair))
    counted: dict[tuple[str, Decimal], list[Decimal]] = field(default_factory=lambda: defaultdict(_pair))
    paid: Decimal = ZERO
    claimed: Decimal = ZERO
    #: Was die geltende Schlussrechnung beansprucht – die nächste nimmt es zurück.
    final: Decimal = ZERO
    #: Je Anzahlungs- und Teilrechnung: was sie beansprucht, und was davon noch nicht gutgeschrieben ist.
    early: dict[object, list[Decimal]] = field(default_factory=dict)

    def after(self, e: Event) -> list[Row]:
        """Was mit diesem Ereignis als Vorauszahlung dazukommt oder (Minus) wegfällt."""
        if e.prepaid:
            sign = -1 if e.kind == m.REFUND else 1
            self.paid += sign * e.amount
            for r in e.rows:
                self.held[r.code, r.rate][0] += sign * r.net
                self.held[r.code, r.rate][1] += sign * r.tax
        elif e.kind in (*m.INVOICE_KINDS, m.OVERPAYMENT, m.REFUND):
            self.claimed += e.amount
            if e.kind == m.INVOICE:
                self.claimed -= self.final
                self.final = e.amount
            elif e.kind in m.EARLIER_KINDS:
                self.early[e.id] = [e.amount, e.amount]
        elif e.kind == m.CREDIT and e.credits in self.early:
            # Ganz gutgeschrieben beansprucht eine Anzahlung nichts mehr; ein Teil ist ein Nachlass (``services/money.counted``).
            whole = self.early[e.credits]
            whole[1] -= e.amount
            if whole[1] == 0:
                self.claimed -= self.early.pop(e.credits)[0]
        share = max(ZERO, self.paid - self.claimed) / self.paid if self.paid > 0 else ZERO
        out = []
        for key in list(self.held):
            want = [(v * share).quantize(CENT, ROUND_HALF_UP) for v in self.held[key]]
            net, tax = (w - c for w, c in zip(want, self.counted[key]))
            self.counted[key] = want
            if net or tax:
                out.append(Row(*key, net, tax))
        return out


#: Was der Verkauf für ein Entgelt hält, was für eine Minderung – alles andere bewegt nur Geld.
_CLAIMS = (*m.INVOICE_KINDS, m.OVERPAYMENT)
_REDUCTIONS = (m.CREDIT, m.WRITEOFF)
_MONEY_ONLY = (m.PAYMENT, m.REFUND)


def sale(events: Iterable[Event]) -> list[Item]:
    """►►► **Ein Beleg, den wir stellen** – seine Ereignisse in der Reihenfolge des Journals. ◄◄◄

    Vorauszahlungen zählen, soweit keine Rechnung sie deckt. Deckt später eine sie, steht mit ihr ein Posten «Vorauszahlung
    schon abgerechnet» mit Minus – im Quartal der Rechnung; das frühere Quartal bleibt, wie es war."""
    out: list[Item] = []
    pre = Prepaid()
    for e in events:
        if e.kind not in (*_CLAIMS, *_REDUCTIONS, *_MONEY_ONLY):
            raise Conflict(f"Das Geldereignis «{e.kind}» kennt die MWST-Abrechnung im Verkauf nicht.")
        if e.kind in (*_CLAIMS, *_REDUCTIONS):
            for r in e.rows:
                out += _output(e, r, minus=e.kind in _REDUCTIONS)
        note = "Vorauszahlung schon abgerechnet" if e.kind in _CLAIMS else "Vorauszahlung"
        for r in pre.after(e):
            back = e.kind == m.REFUND
            row = Row(r.code, r.rate, -r.net, -r.tax) if back else r
            out += _output(e, row, minus=back, note="Vorauszahlung zurückbezahlt" if back else note)
    return out


def purchase(events: Iterable[Event], cost_kind: Optional[str]) -> list[Item]:
    """►►► **Ein Beleg eines Lieferanten** – Vorsteuer wie auf seiner Rechnung, minus Skonto; die Bezugsteuer beidseitig. ◄◄◄
    Zahlungen und eine behaltene Überzahlung bewegen keine Steuer (Vorsteuer gibt es nur mit einer Rechnung)."""
    box = input_box(cost_kind)
    out: list[Item] = []
    for e in events:
        if e.kind in (*_MONEY_ONLY, m.OVERPAYMENT):
            continue
        if e.kind not in (m.SUPPLIER_INVOICE, m.IMPORT, m.WRITEOFF):
            raise Conflict(f"Das Geldereignis «{e.kind}» kennt die MWST-Abrechnung im Einkauf nicht.")
        sign = -1 if e.kind == m.WRITEOFF else 1
        for r in e.rows:
            if r.code not in m.PURCHASE_CODES:
                raise Conflict(f"Der Steuercode «{r.code}» hat keine Ziffer in der MWST-Abrechnung.")
            net, tax = sign * r.net, sign * r.tax
            if r.code == m.ACQUISITION:
                if r.rate not in ACQUISITION_BOX:
                    raise Conflict(f"Die Bezugsteuer mit {r.rate} % hat keine Ziffer in der MWST-Abrechnung.")
                tax = m.acquisition_tax(net, r.rate)
                out.append(Item(ACQUISITION_BOX[r.rate], e.period, net, tax, r.rate, e.id))
            if tax:
                out.append(Item(box, e.period, net, tax, r.rate, e.id,
                                "Bezugsteuer" if r.code == m.ACQUISITION else ""))
    return out


def benefit(amount: Decimal, period: date, source: object) -> list[Item]:
    """►► **Privatanteil Geschäftsauto** (MWSTV 47): der Betrag im Lohnausweis versteht sich inklusive Steuer. ◄◄"""
    if amount == 0:
        return []
    rate = m.rate_of("normal", period)
    tax = m.tax_in(abs(amount), rate, m.HOME_CURRENCY) * (1 if amount > 0 else -1)
    event = Event(source, m.INVOICE, period, ())
    return _output(event, Row("normal", rate, amount - tax, tax), minus=False, note="Privatanteil Geschäftsauto")


def due_day(first: date) -> date:
    """►► **Bis wann eingereicht und bezahlt** (MWSTG 71 · 86): 60 Tage nach dem Quartal – die ESTV nennt den letzten Tag
    des zweiten Monats danach. ◄◄"""
    after = next_start(first)
    return date(after.year, after.month + 2, 1) - timedelta(days=1)


def unpaid(owed: dict[date, Decimal], paid: Decimal) -> dict[date, Decimal]:
    """►► **Wie viel je eingereichtem Quartal noch offen ist** ◄◄ – zusammen nie mehr als alle Quartale minus alles Bezahlte: die ESTV
    verrechnet Schuld und Guthaben. Bezahlt wird das älteste zuerst, offen ist darum das jüngste. Unter CHF 1 ist nichts offen."""
    out: dict[date, Decimal] = {}
    left = sum(owed.values(), Decimal(0)) - paid
    for first in sorted(owed, reverse=True):
        if (missing := min(left, owed[first])) >= 1:
            out[first] = missing
            left -= missing
    return out


# ─── Die Abrechnung ─────────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Line:
    """Eine Ziffer mit Umsatz und Steuer – je nach Ziffer zählt das eine oder beides."""

    box: str
    net: Decimal
    tax: Decimal
    rate: Decimal
    items: tuple[Item, ...] = ()


@dataclass(frozen=True)
class Return:
    """►► **Ein Quartal**: die Ziffern, was zu bezahlen ist (Minus = Guthaben), und was unsere Papiere sagen. ◄◄"""

    lines: dict[str, Line]
    payable: Decimal
    booked: Decimal

    @property
    def difference(self) -> Decimal:
        """Papiere minus Formular – nur Runden, solange es unter ``DIFFERENCE_MAX`` bleibt."""
        return self.booked - self.payable

    def net(self, box: str) -> Decimal:
        return self.lines[box].net if box in self.lines else ZERO

    def tax(self, box: str) -> Decimal:
        return self.lines[box].tax if box in self.lines else ZERO


def _round(value: Decimal) -> Decimal:
    return value.quantize(CENT, ROUND_HALF_UP)


def result(items: Iterable[Item]) -> Return:
    """►►► **Die Posten eines Quartals zur Abrechnung summiert.** ◄◄◄ Die Steuer je Satz rechnet neu aus dem Umsatz;
    gerundet wird erst der Betrag, den man bezahlt."""
    by: dict[str, list[Item]] = defaultdict(list)
    for i in items:
        by[i.box].append(i)
    net = {b: sum((i.net for i in rows), ZERO) for b, rows in by.items()}
    tax = {b: sum((i.tax for i in rows), ZERO) for b, rows in by.items()}
    lines: dict[str, Line] = {}
    owed = booked = ZERO
    for b, rows in by.items():
        if b in (*RATE_BOXES, *ACQUISITION_BOX.values()):
            exact = net[b] * rows[0].rate / 100
            owed += exact
            booked += tax[b]
            lines[b] = Line(b, net[b], _round(exact), rows[0].rate, tuple(rows))
        elif b in ("400", "405", *BY_HAND):
            lines[b] = Line(b, ZERO, tax[b], ZERO, tuple(rows))
        else:
            lines[b] = Line(b, net[b], ZERO, ZERO, tuple(rows))
    taxable = net.get("200", ZERO) - sum((net.get(b, ZERO) for b in ("220", "221", "235")), ZERO)
    if taxable != sum((net.get(b, ZERO) for b in RATE_BOXES), ZERO):
        raise Conflict("Der steuerbare Umsatz ist nicht gleich der Summe je Satz – eine Ziffer fehlt.")
    prior = tax.get("400", ZERO) + tax.get("405", ZERO) + sum((s * tax.get(b, ZERO) for b, s in BY_HAND.items()), ZERO)
    payable = _round(owed - prior)
    lines["299"] = Line("299", taxable, ZERO, ZERO)
    lines["399"] = Line("399", ZERO, _round(owed), ZERO)
    lines["479"] = Line("479", ZERO, prior, ZERO)
    end = "500" if payable >= 0 else "510"
    lines[end] = Line(end, ZERO, abs(payable), ZERO)
    return Return({b: lines[b] for b in BOXES if b in lines}, payable, booked - prior)


# ─── Von Hand: 410 · 415 · 420 ──────────────────────────────────────────────────────────────────────

REASON_MAX = 200


def hand_problem(box: str, amount: Decimal, reason: str) -> Optional[tuple[str, str]]:
    """►► **Warum dieser Eintrag von Hand nicht geht** – (Feld, Satz) oder ``None``. ◄◄"""
    if box not in BY_HAND:
        return "box", f"Von Hand gibt es nur {', '.join(BY_HAND)} – alles andere rechnet das ERP aus den Belegen."
    if amount <= 0 or amount != _round(amount):
        return "amount", "Der Betrag ist grösser als 0, in Franken und Rappen – ob er dazukommt oder abgeht, sagt die Ziffer."
    if not reason.strip():
        return "reason", "Der Grund fehlt – er steht in der Abrechnung neben dem Betrag."
    if len(reason.strip()) > REASON_MAX:
        return "reason", f"Der Grund ist zu lang – höchstens {REASON_MAX} Zeichen."
    return None


def early_problem(day: date, way: str) -> Optional[str]:
    """►► **Steuer auf einem Beleg von vor der MWST-Pflicht** – der Satz mit dem Weg (``way``), oder ``None``. ◄◄ Sie stünde in
    keiner Abrechnung und bliebe für immer als Guthaben in den Büchern; dasselbe macht ein Tippfehler im Jahr."""
    if day >= LIABLE_FROM:
        return None
    return (f"Der Beleg vom {day:%d.%m.%Y} stammt aus der Zeit vor der MWST-Pflicht ({LIABLE_FROM:%d.%m.%Y}): seine Steuer käme in keine "
            f"Abrechnung. {way} Was davon abziehbar ist, kommt im ersten Quartal 2027 unter «MWST» in Ziffer 410. Stimmt das Jahr?")


def vat_problem(gross: Decimal, vat: Decimal, day: date) -> Optional[str]:
    """►► **Kann diese MWST auf dieser Quittung stehen?** Höchstens der Normalsatz im Hundert (5 Rappen Rundung). ◄◄"""
    if vat != _round(vat) or vat < 0:
        return "Die MWST in Franken und Rappen, nicht unter 0."
    early = early_problem(day, "Die MWST auf 0 setzen, der Betrag bleibt.") if vat else None
    if early:
        return early
    most = m.tax_in(gross, m.rate_of("normal", day), m.HOME_CURRENCY)
    if vat > most + D("0.05"):
        return f"So viel MWST kann nicht darin sein – bei CHF {gross:.2f} höchstens {most:.2f}."
    return None


def assert_hand(box: str, amount: Decimal, reason: str) -> None:
    """Dieselbe Regel als Tor."""
    why = hand_problem(box, amount, reason)
    if why:
        raise Invalid(why[1], field=why[0])
