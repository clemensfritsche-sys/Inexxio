"""►►► **Geld im Neubau – rein** (Zielbild Fassung 9 §6, R58–R68; Bauplan E2). ◄◄◄

Keine Datenbank, keine Uhr: was eine Regel braucht (Tag, Positionen, Inhalt der Fassung), bekommt
sie als Argument.

* **Steuercodes mit Gültigkeit** (R63): ``CODES`` (Schlüssel → Wort, Pflichtsatz, Art) und
  ``RATES`` – je Stichtag der ganze Satz (wie ``payroll_federal``). ``rate_of(code, day)`` sagt den
  Satz am Leistungsdatum; vor dem ersten Stichtag gibt es keinen (abgewiesen, nie geraten).
* **Rundung je Satz auf der Summe** – EINE Stelle: ``tax_on`` (kaufmännisch, ``currency.round_to``);
  ``domain/voucher`` (Bibliothek bis E3) rundet über dieselbe Funktion. ``split`` teilt Positionen
  je Steuercode auf, ``totals`` sagt Netto · Steuer · Brutto.
* **Welcher Code an einer Position wählbar ist** folgt der Anschrift (``choices`` →
  ``voucher.vat_choices``, EINE Regel). In E2 gesperrt: Ware ins Ausland und Fremdwährung –
  «kommt mit E5» (``line_problem``, ``currency_problem``).
* **Preis 0 braucht einen Grund** (R68): ``ZERO_REASONS``.
* **Tor T13** (``period_problem``): in einer abgeschlossenen Periode entsteht nichts.
* **Tor T7** (``invoice_problem``): die Rechnung kommt am Schluss – nur, wenn die Fassung des
  Auftrags «Rechnung am Schluss» sagt –, und jede Position zu Preis 0 trägt einen Grund.
* **E3 «Geld kommt herein»**: ``balance`` – Saldo und Zustand aus den Ereignissen (``Entry``,
  Vorzeichen ``SIGN``, Toleranz 0.05), EINE Funktion; ``allocate`` – einen Betrag (brutto) anteilig
  auf die Steuercodes verteilen, Steuer aus dem Brutto heraus (``tax_in``), auf den Rappen genau
  (Skonto je Satz, MWSTG 41); ``settle_kind`` · ``reason_problem`` – wie der Rest ausgeglichen wird und
  wann ein Grund Pflicht ist; die Wege einer Zahlung ``METHODS``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Iterable, Optional

from . import currency as cur
from . import gates
from . import template
from . import voucher as vo
from .errors import Conflict

D = Decimal

#: Die Hauswährung – in E2 die einzige (Fremdwährung kommt mit E5).
HOME_CURRENCY = "CHF"

#: Die Rechnungsarten (``money_events.kind``) – in E2 nur die Einzelrechnung.
INVOICE = "invoice"
INVOICE_KINDS: dict[str, str] = {INVOICE: "Einzel"}

#: Was eine Position ist (``voucher_lines.kind``).
LINE_KINDS: dict[str, str] = {"service": "Leistung", "goods": "Ware"}

#: ►► **Gründe für Preis 0** (R68, ``voucher_lines.zero_reason``). ◄◄
ZERO_REASONS: dict[str, str] = {"garantie": "Garantie", "kulanz": "Kulanz", "muster": "Muster",
                                "geschenk": "Geschenk"}

#: Was in E2 noch nicht geht – der Satz, der es sagt.
LATER_E5 = "kommt mit E5"


@dataclass(frozen=True)
class Code:
    """Ein Steuercode: Wort, Pflichtsatz auf dem Papier, ob Inland, und – wenn er gesperrt ist –
    warum."""

    key: str
    word: str
    note: Optional[str] = None
    domestic: bool = True
    closed: Optional[str] = None


#: ►►► **Die Steuercodes unseres Verkaufs.** ◄◄◄ Wort und Pflichtsatz aus der Bibliothek
#: (``voucher.VAT_RATES``, eine Stelle für die Wörter); Ware ins Ausland ist ein Code, in E2 gesperrt.
CODES: dict[str, Code] = {
    v.key: Code(key=v.key, word=v.label, note=v.note, domestic=v.key in vo.DOMESTIC_VAT,
                closed=(f"Ware ins Ausland {LATER_E5}." if v.key == vo.EXPORT_VAT else None))
    for v in vo.VAT_RATES if v.key != vo.NONE_VAT
}

#: ►►► **Die Sätze je Stichtag – der ganze Satz** (R63). ◄◄◄ Ein neuer Satz ist eine neue Zeile;
#: eine alte ändert sich nie (gestellte Rechnungen tragen ihren Satz eingefroren).
RATES: dict[date, dict[str, Decimal]] = {
    # MWSTG Art. 25, gültig 1.1.2018–31.12.2023 (Ablauf der IV-Zusatzfinanzierung).
    date(2018, 1, 1): {"normal": D("7.70"), "reduced": D("2.50"), "lodging": D("3.70"),
                       "export": D("0.00"), "reverse": D("0.00"), "outside": D("0.00")},
    # MWSTG Art. 25, gültig ab 1.1.2024 (Zusatzfinanzierung AHV 21, Volksabstimmung 25.9.2022).
    date(2024, 1, 1): {"normal": D("8.10"), "reduced": D("2.60"), "lodging": D("3.80"),
                       "export": D("0.00"), "reverse": D("0.00"), "outside": D("0.00")},
}


def code_problem(code: Any) -> Optional[str]:
    """Warum ``code`` kein Steuercode ist – oder ``None``."""
    if code not in CODES:
        return (f"«{code}» ist kein Steuercode. Möglich: "
                + ", ".join(f"{c.key} ({c.word})" for c in CODES.values()) + ".")
    return None


def rate_of(code: str, day: date) -> Decimal:
    """►► **Der Satz eines Codes am Leistungsdatum** – vor dem ersten Stichtag keiner. ◄◄"""
    problem = code_problem(code)
    if problem:
        raise ValueError(problem)
    since = [d for d in RATES if d <= day]
    if not since:
        raise ValueError(f"Für den {day:%d.%m.%Y} kennt das ERP keinen Steuersatz.")
    return RATES[max(since)][code]


def rate_problem(code: str, first: date, last: date) -> Optional[str]:
    """Ein Leistungszeitraum über einen Satzwechsel – zwei Sätze für eine Position: ``None``,
    wenn der Satz durchgehend gilt."""
    try:
        a, b = rate_of(code, first), rate_of(code, last)
    except ValueError as exc:
        return str(exc)
    if a != b:
        return (f"Der Leistungszeitraum geht über einen Wechsel des Satzes «{CODES[code].word}» "
                f"({a} % → {b} %) – zwei Rechnungen, je eine Periode.")
    return None


def tax_on(net: Decimal, rate: Decimal, currency: str) -> Decimal:
    """►►► **Die Steuer auf einer Summe – die EINE Rundung** (kaufmännisch, auf die kleinste
    Einheit der Währung). ◄◄◄"""
    return cur.round_to(net * rate / D(100), currency)


def line_net(quantity: Decimal, price: Decimal, currency: str) -> Decimal:
    """Netto einer Position: Menge × Preis, gerundet auf die Währung."""
    return cur.round_to(D(quantity) * D(price), currency)


def split(nets: Iterable[tuple[str, Decimal]], currency: str, day: date) -> list[dict[str, str]]:
    """►►► **Die Aufteilung je Steuercode – gerundet auf der Summe, nicht je Position.** ◄◄◄

    ``nets`` = (Code, Netto) je Position. **Positionen über null zählen** – eine zu Preis 0 steht
    auf dem Papier, aber nicht in der Aufteilung. Je Code eine Zeile ``{code, rate, word, note,
    net, tax}`` (Text, Geld nie als float), höchster Satz zuerst."""
    zero = cur.round_to(D(0), currency)
    buckets: dict[str, Decimal] = {}
    for code, net in nets:
        if net == 0:
            continue
        buckets[code] = buckets.get(code, zero) + net
    order = list(CODES)
    rows = []
    for code, net in buckets.items():
        rate = rate_of(code, day)
        rows.append({"code": code, "rate": f"{rate:.2f}", "word": CODES[code].word,
                     "note": CODES[code].note, "net": cur.money(net, currency),
                     "tax": cur.money(tax_on(net, rate, currency), currency)})
    return sorted(rows, key=lambda r: (-D(r["rate"]), order.index(r["code"])))


def totals(rows: list[dict[str, str]], currency: str) -> dict[str, str]:
    """Netto · Steuer · Brutto einer Aufteilung."""
    zero = cur.round_to(D(0), currency)
    net = sum((D(r["net"]) for r in rows), zero)
    tax = sum((D(r["tax"]) for r in rows), zero)
    return {"net": cur.money(net, currency), "tax": cur.money(tax, currency),
            "gross": cur.money(net + tax, currency)}


def choices(*, service: bool, delivery_country: Optional[str], seat_country: Optional[str],
            business: bool) -> tuple[str, ...]:
    """Welche Codes an einer Position wählbar sind – die Anschrift entscheidet
    (``voucher.vat_choices``, EINE Regel); der erste ist der Vorschlag."""
    return vo.vat_choices(service=service, delivery_country=delivery_country,
                          seat_country=seat_country, business=business)


def paper_word(gross: Decimal, codes: Iterable[str]) -> str:
    """Wie das Papier heisst: über 0 ins Ausland ohne Preis die «Proforma-Rechnung», sonst
    «Rechnung»."""
    if gross == 0 and vo.EXPORT_VAT in set(codes):
        return vo.PROFORMA_WORD
    return vo.INVOICE_NOUN


def currency_problem(code: str) -> Optional[str]:
    """In E2 nur die Hauswährung."""
    if code != HOME_CURRENCY:
        return f"Fremdwährung ({code}) {LATER_E5} – in E2 rechnet das ERP in {HOME_CURRENCY}."
    return None


def line_problem(*, kind: str, code: str, price: Decimal, zero_reason: Optional[str],
                 allowed: tuple[str, ...]) -> Optional[tuple[str, str]]:
    """►► **Was an einer Position nicht passt** – (Feld, Satz) oder ``None``: Art, Code (nach
    Anschrift wählbar, nicht gesperrt), Grund nur bei Preis 0. Preis 0 ohne Grund hält erst das
    Tor T7 (die Position darf so stehen, bis gestellt wird – ``zero_problem``). ◄◄"""
    if kind not in LINE_KINDS:
        return "kind", f"«{kind}» ist keine Art einer Position. Möglich: service (Leistung), goods (Ware)."
    problem = code_problem(code)
    if problem:
        return "tax_code", problem
    if CODES[code].closed:
        return "tax_code", CODES[code].closed
    if code not in allowed:
        return "tax_code", (f"«{CODES[code].word}» passt nicht zur Anschrift des Kunden – möglich: "
                            + ", ".join(CODES[c].word for c in allowed) + ".")
    if zero_reason is not None and zero_reason not in ZERO_REASONS:
        return "zero_reason", f"«{zero_reason}» ist kein Grund. Möglich: {', '.join(ZERO_REASONS.values())}."
    if zero_reason is not None and price != 0:
        return "zero_reason", "Einen Grund gibt es nur bei Preis 0."
    return None


def zero_problem(line: dict[str, Any]) -> Optional[str]:
    """R68: Preis 0 verlangt einen Grund – der Satz an der Position (``pos``, ``text``,
    ``price``, ``zero_reason``), oder ``None``."""
    if D(line["price"]) == 0 and not line.get("zero_reason"):
        return (f"Position {line['pos']} «{line['text']}» hat Preis 0 – dafür braucht es einen "
                f"Grund: {', '.join(ZERO_REASONS.values())}.")
    return None


@gates.gate("T7")
def invoice_problem(content: dict[str, Any], lines: list[dict[str, Any]]) -> Optional[str]:
    """►►► **Tor T7 «Rechnung»** – die Rechnung kommt am Schluss (die Fassung des Auftrags sagt
    «Rechnung am Schluss»); Preis 0 nur mit Grund (R68). ◄◄◄"""
    if not template.invoices_at_end(content):
        return "Die Fassung dieses Auftrags stellt keine Rechnung am Schluss."
    return next((why for ln in lines if (why := zero_problem(ln))), None)


@gates.gate("T13", error=Conflict)
def period_problem(closed: Optional[date], period: date) -> Optional[str]:
    """►► **Tor T13 «Periode»** (R66) – in einer abgeschlossenen Periode entsteht nichts mehr.
    ``closed`` = abgeschlossen bis (``None``: nichts zu), ``period`` = der erste Tag des Monats. ◄◄"""
    if closed is not None and period <= closed:
        return (f"Die Periode {period:%m.%Y} ist abgeschlossen (bis {closed:%d.%m.%Y}) – "
                f"darin entsteht nichts mehr; es gilt die nächste offene Periode.")
    return None


# ---------------------------------------------------------------------------
# E3 «Geld kommt herein»: Arten, Wege, Saldo, Verteilen
# ---------------------------------------------------------------------------

#: Die Geldereignisse von E3 (``money_events.kind``).
PAYMENT, WRITEOFF, OVERPAYMENT, OFFSET = "payment", "writeoff", "overpayment", "offset"

#: ►► **Wie ein Geldereignis den Saldo bewegt** (+ schuldet uns mehr, − weniger). ◄◄ Eine Gegenbuchung
#: trägt die Zeilen ihres Originals mit umgekehrtem Vorzeichen und zählt mit dem Vorzeichen des
#: Originals – so hebt sie es genau auf.
SIGN: dict[str, int] = {INVOICE: 1, OVERPAYMENT: 1, PAYMENT: -1, WRITEOFF: -1}

#: Was sich gegenbuchen lässt (eine Gegenbuchung nie – sie selbst wäre das Original).
REVERSIBLE: tuple[str, ...] = (PAYMENT, WRITEOFF, OVERPAYMENT)

#: Die Wörter der Geldereignisse – für Liste und Verlauf.
EVENT_WORDS: dict[str, str] = {INVOICE: "Rechnung", PAYMENT: "Zahlung", WRITEOFF: "Ausbuchung",
                               OVERPAYMENT: "Überzahlung behalten", OFFSET: "Gegenbuchung"}

#: ►► **Der Weg einer Zahlung** (``money_events.method``). ◄◄ ``online`` bucht nur der Zahlungsdienst.
ONLINE = "online"
METHODS: dict[str, str] = {"bank": "Überweisung", "cash": "Bar", "card": "Karte am Terminal",
                           ONLINE: "Online mit Karte"}

#: ►►► **Die Toleranz** – |offen| ≤ 0.05 gilt als beglichen, ohne Buchung (Rundung). ◄◄◄
TOLERANCE = D("0.05")

#: Der Zustand eines Belegs – Schlüssel → Wort.
STATES: dict[str, str] = {"open": "offen", "partial": "teilweise", "settled": "beglichen",
                          "overpaid": "überzahlt"}

#: Vorschläge für den Grund einer Ausbuchung (frei änderbar).
WRITEOFF_REASONS: tuple[str, ...] = ("Skonto", "Rundung", "Kulanz", "Uneinbringlich")


@dataclass(frozen=True)
class Entry:
    """Ein Geldereignis für den Saldo: Art, Brutto (Σ seiner Zeilen) und – bei einer Gegenbuchung –
    die Art des Originals."""

    kind: str
    gross: Decimal
    reverses: Optional[str] = None


def signed(entry: Entry) -> Decimal:
    """Der Beitrag eines Ereignisses zum Saldo."""
    kind = entry.reverses if entry.kind == OFFSET else entry.kind
    if kind not in SIGN:
        raise ValueError(f"«{entry.kind}» bewegt keinen Saldo in E3.")
    return SIGN[kind] * entry.gross


@dataclass(frozen=True)
class Balance:
    """►► **Der Saldo eines Belegs – abgeleitet, nie gespeichert.** ◄◄

    ``open = gestellt + behalten − bezahlt − ausgebucht`` (Gegenbuchungen heben ihr Original auf)."""

    claimed: Decimal
    paid: Decimal
    written_off: Decimal
    kept: Decimal
    open: Decimal
    state: str

    @property
    def owed(self) -> bool:
        """Es ist mehr als die Toleranz offen."""
        return self.open > TOLERANCE

    @property
    def overpaid(self) -> bool:
        return self.open < -TOLERANCE


def _sum(entries: list[Entry], kind: str) -> Decimal:
    return sum((signed(e) * SIGN[kind] for e in entries
                if (e.reverses if e.kind == OFFSET else e.kind) == kind), D(0))


def balance(entries: Iterable[Entry]) -> Balance:
    """►►► **Saldo und Zustand aus den Ereignissen** – EINE Funktion. ◄◄◄ Zustand: ``open`` (nichts
    bezahlt, nichts ausgebucht), ``partial``, ``settled`` (|offen| ≤ Toleranz), ``overpaid`` (offen <
    −Toleranz). Fällig ist eine Frage des Datums – die stellt der Dienst (``overdue``)."""
    rows = list(entries)
    open_ = sum((signed(e) for e in rows), D(0))
    claimed, paid = _sum(rows, INVOICE), _sum(rows, PAYMENT)
    off, kept = _sum(rows, WRITEOFF), _sum(rows, OVERPAYMENT)
    if abs(open_) <= TOLERANCE:
        state = "settled"
    elif open_ < 0:
        state = "overpaid"
    elif paid == 0 and off == 0:
        state = "open"
    else:
        state = "partial"
    return Balance(claimed=claimed, paid=paid, written_off=off, kept=kept, open=open_, state=state)


def overdue(b: Balance, due: Optional[date], today: date) -> bool:
    """Fällig seit «Zahlbar bis»: der Tag ist vorbei und mehr als die Toleranz offen."""
    return due is not None and today > due and b.owed


def tax_in(gross: Decimal, rate: Decimal, currency: str) -> Decimal:
    """►► **Die Steuer aus dem Brutto heraus** – ``brutto × Satz / (100 + Satz)``, gerundet über
    dieselbe Rundung wie ``tax_on`` (kaufmännisch, ``currency.round_to``). ◄◄"""
    return cur.round_to(gross * rate / (D(100) + rate), currency)


def allocate(amount: Decimal, weights: dict[str, Decimal], currency: str, day: date,
             rates: Optional[dict[str, Decimal]] = None) -> list[dict[str, str]]:
    """►►► **Einen Betrag (brutto) auf die Steuercodes verteilen** – anteilig nach den Brutto-Beträgen
    je Code (``weights``), je Code auf die kleinste Einheit gerundet; **die Differenz geht an den
    grössten Code**, Σ stimmt genau. Steuer je Code aus dem Brutto heraus (``tax_in``), der Satz aus
    ``rates`` (eingefroren an der Rechnung) oder am Tag ``day`` (``rate_of``). ◄◄◄

    Zeilen wie ``split`` (``code, rate, word, note, net, tax``) plus ``gross``, höchster Satz zuerst."""
    amount = cur.round_to(D(amount), currency)
    used = {c: D(w) for c, w in weights.items() if D(w) != 0}
    total = sum(used.values(), D(0))
    if amount == 0:
        return []
    if not used or total == 0:
        raise ValueError("Es gibt nichts, nach dem sich der Betrag auf die Steuersätze verteilen liesse.")
    order = list(CODES)
    shares = {c: cur.round_to(amount * w / total, currency) for c, w in used.items()}
    top = max(used, key=lambda c: (abs(used[c]), -order.index(c) if c in order else 0))
    shares[top] += amount - sum(shares.values(), D(0))
    rows = []
    for code, gross in shares.items():
        if gross == 0:                       # ein Satz ohne Anteil bekommt keine Zeile
            continue
        rate = D(rates[code]) if rates and code in rates else rate_of(code, day)
        tax = tax_in(gross, rate, currency)
        rows.append({"code": code, "rate": f"{rate:.2f}", "word": CODES[code].word if code in CODES
                     else code, "note": CODES[code].note if code in CODES else None,
                     "net": cur.money(gross - tax, currency), "tax": cur.money(tax, currency),
                     "gross": cur.money(gross, currency)})
    return sorted(rows, key=lambda r: (-D(r["rate"]), order.index(r["code"]) if r["code"] in order
                                       else len(order)))


#: Wo ein Grund Pflicht ist – Ausbuchung (Entgeltsminderung, MWSTG 41) und Gegenbuchung.
REASON_REQUIRED: tuple[str, ...] = (WRITEOFF, OFFSET)
#: Die Länge eines Grundes (``money_events.reason``).
REASON_MAX = 200


def settle_kind(b: Balance) -> Optional[str]:
    """Wie sich der Rest ausgleichen lässt: zu wenig → ``writeoff``, zu viel → ``overpayment``,
    innerhalb der Toleranz → nichts."""
    if b.owed:
        return WRITEOFF
    if b.overpaid:
        return OVERPAYMENT
    return None


def reason_problem(kind: str, reason: Optional[str]) -> Optional[str]:
    """Warum der Grund nicht passt – oder ``None``: Pflicht an Ausbuchung und Gegenbuchung, höchstens
    ``REASON_MAX`` Zeichen (nie gekürzt)."""
    text = (reason or "").strip()
    if kind in REASON_REQUIRED and not text:
        what = "Eine Ausbuchung" if kind == WRITEOFF else "Eine Gegenbuchung"
        return f"{what} braucht einen Grund (z. B. {', '.join(WRITEOFF_REASONS)})." \
            if kind == WRITEOFF else f"{what} braucht einen Grund – was war falsch?"
    if len(text) > REASON_MAX:
        return f"Der Grund ist zu lang ({len(text)} Zeichen, höchstens {REASON_MAX})."
    return None
