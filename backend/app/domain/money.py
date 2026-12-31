"""►►► **Geld im Neubau – rein** (Zielbild Fassung 9 §6, R58–R68; Bauplan E2). ◄◄◄

Keine Datenbank, keine Uhr: was eine Regel braucht (Tag, Positionen, Inhalt der Fassung), bekommt
sie als Argument.

* **Steuercodes mit Gültigkeit** (R63): ``CODES`` (Schlüssel → Wort, Pflichtsatz, Art) und
  ``RATES`` – je Stichtag der ganze Satz (wie ``payroll_federal``). ``rate_of(code, day)`` sagt den
  Satz am Leistungsdatum; vor dem ersten Stichtag gibt es keinen (abgewiesen, nie geraten).
* **Rundung je Satz auf der Summe** – EINE Stelle: ``tax_on`` (kaufmännisch, ``currency.round_to``).
  ``split`` teilt Positionen je Steuercode auf, ``totals`` sagt Netto · Steuer · Brutto.
* **Welcher Code an einer Position wählbar ist** folgt dem Ort der Leistung (``choices`` →
  ``vat_place.decide``, EINE Regel: Art der Position, Ort der Arbeit, Lieferland, Firma oder privat,
  Lieferbedingung, Montage).
* **E5b-1 «Währung und Kurs»**: verkauft wird in CHF oder EUR (``sale_currency`` aus dem Land,
  ``currency_problem`` ↔ ``assert_currency``); umgerechnet an EINER Stelle ``to_chf`` (kaufmännisch auf den
  Rappen), je Zeile ``chf_rows``, ein Betrag der Bank genau verteilt ``spread_chf`` (``bank_rate``); die Kurszeile
  des Papiers ``rate_line`` und «MWST … in CHF …» ``chf_tax_lines``.
* **Preis 0 braucht einen Grund** (R68): ``ZERO_REASONS``.
* **Tor T13** (``period_problem``): in einer abgeschlossenen Periode entsteht nichts.
* **Tor T7** (``invoice_problem``): die Rechnung kommt am Schluss – nur, wenn die Fassung des
  Auftrags «Rechnung am Schluss» sagt –, und jede Position zu Preis 0 trägt einen Grund.
* **E4 «Offerte, Zusage, Anzahlung, Schlussrechnung»** (unten): Stufe des Belegs ``stage``, Tor T2
  ``work_problem``, Eigentumswahl ``ownership_problem``,
  Anzahlung und Teil ``part_problem`` ↔ ``part_amount``, Abzug je Satz ``final_rows``, Fingerabdruck
  der Offerte ``fingerprint`` und wann sie sich annehmen lässt ``offer_state``.
* **E5a «Korrigieren und mahnen»** (unten): Gutschrift ``credit_left`` · ``credit_whole`` ·
  ``credit_nets`` · ``credit_grosses`` (je Satz nie mehr als gestellt, die Steuer des Rests genau),
  je Position ``line_credit_problem`` ↔ ``line_credit``; Rückzahlung ``refund_problem``, behalten nur,
  was zu viel bezahlt ist (``keepable`` · ``keep_problem``); Mahnung ``next_reminder`` ·
  ``remind_problem`` ↔ ``assert_remind``; der Storno als Stufe ``cancelled``.
* **E6-1 «Lieferantenrechnung»** (unten): die Steuercodes des Einkaufs ``PURCHASE_CODES`` (normal, reduced,
  lodging, none – ``purchase_choices`` nach dem Sitz des Lieferanten, ``purchase_code_problem``), die Positionsarten ``BILL_KINDS`` (Ware · Kosten, ``bill_line_problem`` ↔
  ``assert_bill_line``) und die Zeilen je Satz **wie gedruckt** (``bill_rows``, Hinweis ``printed_tax_hint``).
* **E6-2 «Einfuhr, Bezugsteuer, Einstand»** (unten): die Einfuhr ``import_rows`` (eine Zeile ``import``, Netto 0,
  ``import_problem``), die Bezugsteuer abgeleitet ``acquisition_tax`` (gespeichert 0, ``UNTAXED``), wie viel eines
  Bruttos Steuer ist ``held_tax`` (Zahlung und Ausbuchung je Code), die Bezugskosten ``LANDED`` und der Einstand je
  Ware ``landed`` (nach Wert, Rest an die grösste).
* **E3 «Geld kommt herein»**: ``balance`` – Saldo und Zustand aus den Ereignissen (``Entry``,
  Vorzeichen ``SIGN``, Toleranz 0.05), EINE Funktion; ``allocate`` – einen Betrag (brutto) anteilig
  auf die Steuercodes verteilen, Steuer aus dem Brutto heraus (``tax_in``), auf den Rappen genau
  (Skonto je Satz, MWSTG 41); ``settle_kind`` · ``reason_problem`` – wie der Rest ausgeglichen wird und
  wann ein Grund Pflicht ist; die Wege einer Zahlung ``METHODS``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Iterable, Optional

from . import currency as cur
from . import gates
from . import hs
from . import papers
from . import template
from .tongue import say
from .words import SEP, either
from . import vat_place as vp
from .errors import Conflict, Invalid

D = Decimal

#: Die Hauswährung – in ihr wird gebucht; verkauft wird auch in EUR (E5b-1, ``SALE_CURRENCIES``).
HOME_CURRENCY = "CHF"

#: Die Richtung eines Belegs (``vouchers.direction``): Geld kommt herein (wir stellen Rechnung) oder geht hinaus
#: (wir bekommen Rechnung).
IN, OUT = "in", "out"

#: Die Rechnungsarten (``money_events.kind``, R61): die Rechnung am Schluss – allein «Rechnung», nach
#: Anzahlungs- oder Teilrechnungen die «Schlussrechnung» (E4) –, die Anzahlungs- und die Teilrechnung,
#: und die Rechnung «Stornogebühr» (E5a – ihr Papier heisst «Rechnung»).
INVOICE, DEPOSIT, PARTIAL, FEE = "invoice", "deposit", "partial", "fee"
INVOICE_KINDS: dict[str, str] = {INVOICE: "Schlussrechnung", DEPOSIT: "Anzahlungsrechnung",
                                 PARTIAL: "Teilrechnung", FEE: "Rechnung Stornogebühr"}


def paper_title(art: str) -> str:
    """►► **Das grosse Wort auf dem Papier und im Betreff seiner Mail** (B2, Inhaber 20.12.2026): jede Art
    einer Rechnung – Schluss-, Anzahlungs-, Teilrechnung, Stornogebühr – heisst dort «Rechnung»; die Art
    selbst bleibt im ERP (``Document.art``, Listen) und steht auf dem Papier als erste Zeile. Alle übrigen
    Papiere behalten ihr Wort. ◄◄"""
    return papers.INVOICE_NOUN if art in INVOICE_KINDS.values() else art


#: Was vor der Schlussrechnung gestellt wird – sie zieht es je Satz ab.
EARLIER_KINDS: tuple[str, ...] = (DEPOSIT, PARTIAL)

#: Was eine Position ist (``voucher_lines.kind``) – die Arten des Orts der Leistung (``vat_place.KINDS``):
#: Ware · Arbeit (``work``, mit Ort) · Arbeit, die nur plant, berät, schult (``service``).
LINE_KINDS: dict[str, str] = vp.KINDS

@dataclass(frozen=True)
class Unit:
    """Eine Einheit einer Position: das Zeichen, wie es auf dem Papier steht (= der Schlüssel), das
    Wort und der Code nach UN/ECE Recommendation 20 (für die E-Rechnung)."""
    sign: str
    word: str
    code: str


#: ►►► **Die Einheiten einer Position – eine feste, kleine Liste** (Inhaber 20.12.2026). ◄◄◄
#: Gespeichert wird das Zeichen (``voucher_lines.unit``); die erste ist der Vorschlag.
UNITS: dict[str, Unit] = {u.sign: u for u in (
    Unit("Stk", "Stück", "H87"), Unit("h", "Stunde", "HUR"), Unit("m", "Meter", "MTR"),
    Unit("m²", "Quadratmeter", "MTK"), Unit("m³", "Kubikmeter", "MTQ"),
    Unit("kg", "Kilogramm", "KGM"), Unit("l", "Liter", "LTR"), Unit("km", "Kilometer", "KMT"),
    Unit("Monat", "Monat", "MON"), Unit("Pauschal", "Pauschal", "LS"),
)}
#: Ohne Wahl: Stück.
DEFAULT_UNIT = "Stk"


def unit_problem(unit: Any) -> Optional[str]:
    """►► **Ist das eine Einheit der Liste?** – der Satz nennt die erlaubten, sonst ``None``. ◄◄"""
    if unit in UNITS:
        return None
    return f"«{unit}» ist keine Einheit. Möglich: {either(UNITS)}."


def assert_unit(unit: Any) -> str:
    """Die Einheit – leer = Stück; eine unbekannte wird abgewiesen (Feld ``unit``), nie umgedeutet."""
    found = DEFAULT_UNIT if unit is None or str(unit).strip() == "" else str(unit).strip()
    problem = unit_problem(found)
    if problem:
        raise Invalid(problem, field="unit")
    return found


#: ►► **Gründe für Preis 0** (R68, ``voucher_lines.zero_reason``). ◄◄
ZERO_REASONS: dict[str, str] = {"garantie": "Garantie", "kulanz": "Kulanz", "muster": "Muster",
                                "geschenk": "Geschenk"}


@dataclass(frozen=True)
class Code:
    """Ein Steuercode: Wort, Pflichtsatz auf dem Papier, ob Inland, ob ein Entgelt."""

    key: str
    word: str
    note: Optional[str] = None
    domestic: bool = True
    #: Ein Entgelt (``True``) – oder kein Entgelt, nicht der MWST unterliegend (Schadenersatz): dann
    #: steht keine Steuerzeile auf dem Papier, und an einer Position ist der Code nie wählbar.
    taxable: bool = True


#: Der Code für **Schadenersatz** (E5 Runde 2, A1 · G): eine Stornogebühr als Annullierungsentschädigung nach
#: AGB Ziff. 12.2 ist kein Entgelt (MWSTG Art. 18 Abs. 2 Bst. i, MWST-Info 04 Ziff. 3.8) – Satz 0, auf dem
#: Papier **keine Zeile MWST und kein Vermerk** (Gremium 20.12.2026). In der Abrechnung Ziffer 910 –
#: nachzuprüfen (``mwst-ort-und-codes.md`` §8). Nur an der Stornogebühr, nie an einer Position.
DAMAGES = "damages"
#: ►► **Lieferung im Ausland** (G): Ort der Lieferung ausserhalb der Schweiz (MWSTG Art. 7 Abs. 1 Bst. a) –
#: Werklieferung, Arbeit beim Kunden, Montage mit Einbau. In der Abrechnung Ziffer 221. ◄◄
ABROAD = "abroad"
#: ►► E15 (R73): der Code der **Vermietung** (``vat_place.RENT``). ◄◄
RENT = vp.RENT
#: Die Ware ins Ausland.
EXPORT = vp.EXPORT
#: Die Wörter der drei Sätze im Inland – im Verkauf (``CODES``) und im Einkauf (``PURCHASE_CODES``) dieselben.
DOMESTIC_WORDS: dict[str, str] = {"normal": "Normalsatz", "reduced": "Reduziert", "lodging": "Beherbergung"}
#: ►►► **Die Steuercodes unseres Verkaufs.** ◄◄◄ Der Nullsatz trägt mehrere Tatbestände, je mit eigenem
#: Pflichtsatz – gespeichert wird darum der Schlüssel, nicht die Zahl.
CODES: dict[str, Code] = {c.key: c for c in (
    *(Code(key, word) for key, word in DOMESTIC_WORDS.items()),
    Code(EXPORT, "Export", "Steuerfreie Ausfuhr (Art. 23 Abs. 2 MWSTG)", domestic=False),
    Code(vp.REVERSE, "Reverse Charge", "Steuerschuldnerschaft des Leistungsempfängers", domestic=False),
    Code(vp.OUTSIDE, "Nicht im Inland steuerbar",
         "Ort der Dienstleistung im Ausland (MWSTG Art. 8 Abs. 1) – nicht im Inland steuerbar", domestic=False),
    Code(ABROAD, "Lieferung im Ausland",
         "Ort der Lieferung im Ausland (Art. 7 Abs. 1 Bst. a MWSTG) – in der Schweiz nicht steuerbar.", domestic=False),
    Code(RENT, "Vermietung", "Vermietung – das Mietobjekt bleibt Eigentum der Vermieterin."),
    Code(DAMAGES, "Nicht steuerbar (Schadenersatz)", taxable=False),
)}

#: ►►► **Die Sätze je Stichtag – der ganze Satz** (R63). ◄◄◄ Ein neuer Satz ist eine neue Zeile;
#: eine alte ändert sich nie (gestellte Rechnungen tragen ihren Satz eingefroren).
RATES: dict[date, dict[str, Decimal]] = {
    # MWSTG Art. 25, gültig 1.1.2018–31.12.2023 (Ablauf der IV-Zusatzfinanzierung).
    date(2018, 1, 1): {"normal": D("7.70"), "reduced": D("2.50"), "lodging": D("3.70"),
                       "export": D("0.00"), "reverse": D("0.00"), "outside": D("0.00"),
                       ABROAD: D("0.00"), DAMAGES: D("0.00"), RENT: D("7.70")},
    # MWSTG Art. 25, gültig ab 1.1.2024 (Zusatzfinanzierung AHV 21, Volksabstimmung 25.9.2022).
    date(2024, 1, 1): {"normal": D("8.10"), "reduced": D("2.60"), "lodging": D("3.80"),
                       "export": D("0.00"), "reverse": D("0.00"), "outside": D("0.00"),
                       ABROAD: D("0.00"), DAMAGES: D("0.00"), RENT: D("8.10")},
}


def code_problem(code: Any) -> Optional[str]:
    """Warum ``code`` kein Steuercode ist – oder ``None``."""
    if code not in CODES:
        return (f"«{code}» ist kein Steuercode. Möglich: "
                + ", ".join(f"{c.key} ({c.word})" for c in CODES.values() if c.taxable) + ".")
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


def choices(kind: str, work_place: Optional[str], place: vp.Place,
            lines: Iterable[tuple[str, Optional[str]]]) -> tuple[str, ...]:
    """Welche Codes an einer Position wählbar sind – der Ort der Leistung entscheidet
    (``vat_place.decide``, EINE Regel); der erste ist der Vorschlag."""
    return vp.decide(kind, work_place, place, lines).codes


def paper_word(gross: Decimal, codes: Iterable[str]) -> str:
    """Wie das Papier heisst: über 0 ins Ausland ohne Preis die «Proforma-Rechnung», sonst
    «Rechnung»."""
    if gross == 0 and EXPORT in set(codes):
        return papers.PROFORMA_WORD
    return papers.INVOICE_NOUN


#: ►► **In diesen Währungen verkauft das ERP** (E5b-1, D3): der QR-Zahlteil kennt nur sie. ◄◄
SALE_CURRENCIES: tuple[str, ...] = (HOME_CURRENCY, "EUR")


def sale_currency(country: Optional[str]) -> str:
    """►► **Die Währung eines neuen Belegs** (W1): aus dem Land der Rechnungsanschrift (ISO-2,
    ``countries.CURRENCY``) – nur, wenn das ERP in ihr verkauft, sonst die Hauswährung. ◄◄"""
    from .countries import CURRENCY
    code = CURRENCY.get((country or "").upper(), HOME_CURRENCY)
    return code if code in SALE_CURRENCIES else HOME_CURRENCY


def currency_problem(code: str) -> Optional[str]:
    """►► **In welcher Währung ein Verkauf gehen kann** (W2): CHF oder EUR – der Zahlteil kennt nur sie. ◄◄"""
    if code not in SALE_CURRENCIES:
        return (f"«{code}» geht nicht – verkauft wird in " + either(list(SALE_CURRENCIES))
                + " (der QR-Zahlteil kennt nur sie).")
    return None


def assert_currency(code: str) -> None:
    """Dieselbe Regel als Tor (``currency_problem``), am Feld ``currency``."""
    problem = currency_problem(code)
    if problem:
        raise Invalid(problem, field="currency")


# ── E5b-1 «Währung und Kurs» – umrechnen an EINER Stelle ─────────────────────────────────────────

#: ►► **Woher ein Kurs kommt** (``money_events.rate_source``, W4): das Monatsmittel der ESTV (Vorgabe),
#: der Betrag der Bank (Überweisung, bar mit Beleg), der Betrag der Karte am Terminal. ◄◄
ESTV, BANK, CARD_RATE, CASH_RATE = "ESTV-Monatsmittel", "Bank", "Karte", "Kasse"
RATE_SOURCES: dict[str, str] = {ESTV: "ESTV-Monatsmittelkurs, publiziert um den 25. des Vormonats",
                                BANK: "Der Betrag, den die Bank in Franken gutschrieb oder belastete",
                                CARD_RATE: "Der Betrag in Franken auf dem Beleg des Terminals",
                                CASH_RATE: "Der Betrag in Franken, den die Kasse bei der Barzahlung festhielt"}
#: Nachkommastellen eines Kurses (``fx_rates.rate``, ``money_events.rate``).
RATE_PLACES = 6


def to_chf(amount: Decimal, rate: Optional[Decimal]) -> Decimal:
    """►►► **Ein Betrag in Franken – die EINE Rundung** (W5): Betrag × Kurs, kaufmännisch auf den Rappen
    (``currency.round_to``, ROUND_HALF_UP). Ohne Kurs (CHF) der Betrag selbst. ◄◄◄"""
    if rate is None:
        return cur.round_to(D(amount), HOME_CURRENCY)
    return cur.round_to(D(amount) * D(rate), HOME_CURRENCY)


def chf_rows(rows: Iterable[dict[str, Any]], rate: Optional[Decimal]) -> list[tuple[Decimal, Decimal]]:
    """Je Zeile (``net``, ``tax``) die Franken – ``to_chf`` je Betrag (Monatskurs, Karte)."""
    return [(to_chf(D(r["net"]), rate), to_chf(D(r["tax"]), rate)) for r in rows]


def spread_chf(rows: list[dict[str, Any]], chf: Decimal, rate: Decimal) -> list[tuple[Decimal, Decimal]]:
    """►► **Ein Betrag der Bank auf die Zeilen verteilt** (W5): je Betrag ``to_chf``, die Differenz zum
    Franken-Betrag der Bank geht an den grössten Betrag – Σ Netto + Steuer in CHF = ``chf`` genau. ◄◄"""
    out = [list(pair) for pair in chf_rows(rows, rate)]
    diff = cur.round_to(D(chf), HOME_CURRENCY) - sum((a + b for a, b in out), D(0))
    if out and diff:
        cells = [(abs(D(r[k])), i, j) for i, r in enumerate(rows) for j, k in enumerate(("net", "tax"))]
        _, i, j = max(cells)
        out[i][j] += diff
    return [(a, b) for a, b in out]


def official_rate(rows: Iterable[dict[str, Any]], *, prepaid: bool) -> bool:
    """►►► **Rechnet dieses Geld die Steuer zum Kurs der ESTV?** (MWSTV 45 Abs. 1, 3 und 5) ◄◄◄ – ja, wo mit ihm die
    Steuer entsteht: eine Vorauszahlung vor der Rechnung (``prepaid``, MWSTG 40 Abs. 1 Bst. c) mit einem Satz über 0,
    und die Rückzahlung, die sie korrigiert. Der Franken-Betrag der Bank ist dafür kein Kurs – er bleibt als Tatsache
    im Ereignis. Nach der Rechnung (die Steuer steht schon fest) und ohne Steuer (Ausfuhr) gilt der Betrag der Bank."""
    return prepaid and any(D(r["rate"]) != 0 for r in rows)


def rest_chf(rows: Iterable[dict[str, Any]], base: Iterable[tuple[Decimal, Decimal]],
             left: dict[str, tuple[Decimal, Decimal, Decimal, Decimal]]) -> list[tuple[Decimal, Decimal]]:
    """►► **Wer den Rest nimmt, nimmt ihn auch in Franken** – je Zeile ``base``; ist sie genau, was von ihrem Code
    noch steht (``left`` = Netto, Steuer, beides in Franken), der Rest in Franken: so heben sich Papier und Korrekturen
    in CHF genau auf. ◄◄"""
    out = []
    for row, pair in zip(rows, base):
        rest = left.get(row["code"])
        out.append(rest[2:] if rest is not None and (D(row["net"]), D(row["tax"])) == rest[:2] else pair)
    return out


def bank_rate(chf: Decimal, amount: Decimal) -> Decimal:
    """Der Kurs einer Zahlung mit Franken-Betrag der Bank: CHF ÷ Betrag, auf sechs Stellen."""
    return (D(chf) / D(amount)).quantize(D(1).scaleb(-RATE_PLACES), rounding=ROUND_HALF_UP)


#: ►► **Wie weit der Kurs aus einem Franken-Betrag vom Monatskurs abweichen darf** (Befund der Prüfung von E5b-1):
#: 10 % – mehr ist ein Tippfehler (× 10, vertauschte Ziffern), keine Kursbewegung eines Monats. ◄◄
BANK_RATE_SPREAD = D("0.10")


def bank_rate_problem(amount: Decimal, chf: Decimal, month_rate: Optional[Decimal], currency: str) -> Optional[str]:
    """►► **Passt der Franken-Betrag zum Betrag in Fremdwährung?** – ``None``, wenn der Kurs daraus (``bank_rate``)
    höchstens ``BANK_RATE_SPREAD`` vom Monatskurs abweicht; ohne Monatskurs (oder ohne Beträge) keine Prüfung. ◄◄"""
    if month_rate is None or D(amount) <= 0 or D(chf) <= 0:
        return None
    rate = bank_rate(chf, amount)
    if abs(rate - D(month_rate)) <= D(month_rate) * BANK_RATE_SPREAD:
        return None
    near = to_chf(D(amount), D(month_rate))
    return (f"{HOME_CURRENCY} {cur.shown(D(chf), HOME_CURRENCY)} für {currency} {cur.shown(D(amount), currency)} "
            f"ergäbe einen Kurs von {rate_shown(rate)} – der Monatskurs ist {rate_shown(D(month_rate))} (etwa "
            f"{HOME_CURRENCY} {cur.shown(near, HOME_CURRENCY)}). Mehr als 10 % daneben: den Betrag auf dem Beleg "
            f"prüfen.")


def rate_shown(rate: Decimal) -> str:
    """Ein Kurs, wie er dasteht: fünf Stellen, wenn die sechste 0 ist (ESTV), sonst sechs."""
    six = f"{D(rate):.{RATE_PLACES}f}"
    return six[:-1] if six.endswith("0") else six


def rate_line(currency: str, rate: Decimal, source: str, rate_date: date) -> str:
    """►► **Die Kurszeile eines Papiers** (§2.3): «Kurs 0.94000 CHF/EUR | ESTV-Monatsmittel 03.2027» bzw.
    «Kurs der Gutschrift 0.931400 CHF/EUR (Bank, 12.03.2027)». ◄◄"""
    pair = f"{HOME_CURRENCY}/{currency}"
    if source == ESTV:
        return say("Kurs {rate} {pair}", rate=rate_shown(rate), pair=pair) + f"{SEP}{say(ESTV)} {rate_date:%m.%Y}"
    return say("Kurs der Gutschrift {rate} {pair} ({source}, {day})", rate=f"{D(rate):.{RATE_PLACES}f}", pair=pair,
               source=say(source), day=f"{rate_date:%d.%m.%Y}")


def chf_tax_lines(rows: Iterable[dict[str, Any]], tax_chf: Iterable[Decimal]) -> list[str]:
    """Je Satz mit Steuer über 0 «MWST 8.1 % in CHF 76.14» – aus den Franken der Zeilen, nie neu gerechnet."""
    out = []
    for r, tax in zip(rows, tax_chf):
        if D(tax) > 0:
            out.append(say("MWST {rate} % in {amount}", rate=f"{D(r['rate']).normalize():f}",
                           amount=f"{HOME_CURRENCY} {cur.shown(D(tax), HOME_CURRENCY)}"))
    return out


def line_problem(*, kind: str, code: str, price: Decimal, zero_reason: Optional[str],
                 allowed: tuple[str, ...], work_place: Optional[str] = None) -> Optional[tuple[str, str]]:
    """►► **Was an einer Position nicht passt** – (Feld, Satz) oder ``None``: Art und Ort der Arbeit, Code
    (nach dem Ort der Leistung wählbar), Grund nur bei Preis 0. Preis 0 ohne Grund hält erst das Tor T7 (die
    Position darf so stehen, bis gestellt wird – ``zero_problem``). ◄◄"""
    if kind not in LINE_KINDS:
        return "kind", (f"«{kind}» ist keine Art einer Position. Möglich: "
                        + ", ".join(f"{k} ({w})" for k, w in LINE_KINDS.items()) + ".")
    place = vp.work_place_problem(kind, work_place)
    if place:
        return "work_place", place
    problem = code_problem(code)
    if problem:
        return "tax_code", problem
    if not CODES[code].taxable:
        return "tax_code", f"«{CODES[code].word}» gibt es nur an der Stornogebühr, nie an einer Position."
    if code not in allowed:
        return "tax_code", (f"«{CODES[code].word}» passt nicht zum Ort der Leistung – möglich: "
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


# ---------------------------------------------------------------------------
# E5b-2 «Zoll, Proforma, Ausfuhrnachweis» (Bau-Soll e5b-e6 §3, A2–A4)
# ---------------------------------------------------------------------------

#: Die Länder, die die Oberfläche als Ursprung zuerst anbietet (ohne Vorbelegung – D7); jedes andere
#: Land aus ``countries.ISO2`` über «andere …».
ORIGIN_FIRST: tuple[str, ...] = ("CH", "DE", "AT", "IT", "FR")
#: ►► **Die Sätze der Zollangaben** – eine Stelle (Feld, Position, Papier). ◄◄
NEED_HS = f"Zolltarifnummer fehlt – {hs.RULE.replace(', mit oder ohne Punkt', '')}."
NEED_ORIGIN = "Ursprung fehlt – das Land, in dem die Ware hergestellt ist (ISO-2, z. B. CH)."
NEED_CUSTOMS_VALUE = ("Zollwert je Einheit fehlt – ohne Preis braucht der Zoll einen Wert je Einheit "
                      "(z. B. 150.00).")
#: Der Satz unter der Summe der Proforma-Rechnung.
PROFORMA_NOTE = "Ohne Berechnung – Wert nur für Zollzwecke."


def origin_problem(value: Optional[str]) -> Optional[str]:
    """Warum ``value`` kein Ursprungsland ist (ISO-2 aus ``countries.ISO2``) – leer ist erlaubt."""
    from .countries import ISO2
    if value is None or value in ISO2:
        return None
    return f"«{value}» ist kein Land – das Ursprungsland als ISO-2, z. B. CH, DE, IT."


def needs_customs(kind: str, code: str) -> bool:
    """►► **Fragt diese Position nach Zollangaben?** – nur eine Ware mit Ausfuhr (Code ``export``, A2). ◄◄"""
    return kind == vp.GOODS and code == vp.EXPORT


def customs_problem(line: Any) -> Optional[tuple[str, str]]:
    """►►► **Was einer Ware mit Ausfuhr für das Papier fehlt** (A2) – (Feld, Satz) oder ``None``: die
    Zolltarifnummer (``domain/hs``), der Ursprung (ISO-2, ohne Vorbelegung), bei Preis 0 der Zollwert je Einheit.
    ``line`` trägt ``kind``, ``tax_code``, ``price``, ``hs_code``, ``origin``, ``customs_value``. Eine Ware im
    Inland fragt nichts; die Position darf so stehen – es hält erst das Papier (``customs_halt``). ◄◄◄"""
    if not needs_customs(line.kind, line.tax_code):
        return None
    if not line.hs_code:
        return "hs_code", NEED_HS
    wrong = hs.problem(line.hs_code)
    if wrong:
        return "hs_code", wrong
    if not line.origin:
        return "origin", NEED_ORIGIN
    if D(line.price) == 0 and line.customs_value is None:
        return "customs_value", NEED_CUSTOMS_VALUE
    return None


def customs_halt(lines: Iterable[Any]) -> Optional[tuple[str, str]]:
    """Der erste Halt der Zollangaben über alle Positionen – (Feld ``lines.{i}.<feld>``, Satz mit Position) oder
    ``None`` (``i`` ab 0, in der Reihenfolge der Positionen, wie ``vat_place.order_halt``)."""
    lines = list(lines)
    for i, ln in enumerate(lines):
        found = customs_problem(ln)
        if found:
            return f"lines.{i}.{found[0]}", f"Position {ln.pos} «{ln.text}»: {found[1]}"
    return _discount_to_zero(lines)


def _discount_to_zero(lines: list[Any]) -> Optional[tuple[str, str]]:
    """Eine Ausfuhr über 0, die erst ein Abzug auf 0 bringt, ist keine Proforma: ihr «Wert für Zollzwecke»
    wäre 0.00. Halt am Preis des Abzugs – die Ware gehört mit Preis 0 und Zollwert auf die Proforma."""
    if vp.EXPORT not in {ln.tax_code for ln in lines}:
        return None
    if sum((D(ln.quantity) * D(ln.price) for ln in lines), D(0)) != 0:
        return None
    for i, ln in enumerate(lines):
        if D(ln.price) < 0:
            return (f"lines.{i}.price", f"Position {ln.pos} «{ln.text}»: ein Abzug bringt die Ausfuhr auf 0 – "
                    "das wäre eine Proforma mit Zollwert 0. Für die Proforma die Ware mit Preis 0 und ihrem Zollwert "
                    "erfassen, ohne Abzug.")
    return None


def customs_unit(line: Any) -> Decimal:
    """Der Wert je Einheit für den Zoll: der Preis – bei Preis 0 der Zollwert."""
    return D(line.customs_value) if D(line.price) == 0 and line.customs_value is not None else D(line.price)


def customs_total(lines: Iterable[Any], currency: str) -> Decimal:
    """►► **«Wert für Zollzwecke»** (A4) – Σ Menge × (Preis, bei 0 der Zollwert je Einheit). ◄◄"""
    return sum((line_net(ln.quantity, customs_unit(ln), currency) for ln in lines), cur.round_to(D(0), currency))


def proforma_rows(split: list[dict[str, str]], codes: Iterable[str], currency: str) -> list[dict[str, str]]:
    """►►► **Die Geldzeilen einer Rechnung – die Proforma mit einer Zeile ``export`` 0.00/0.00** (D6). ◄◄◄
    Eine Rechnung über 0 hat keine Aufteilung (``split`` zählt nur Positionen über null); trägt eine ihrer
    Positionen ``export``, bekommt das Geldereignis trotzdem eine Zeile – so sehen Code und Aufgabe
    «Ausfuhrnachweis» die Proforma. Sonst ``split`` unverändert."""
    if split or vp.EXPORT not in set(codes):
        return split
    zero = cur.money(D(0), currency)
    c = CODES[vp.EXPORT]
    return [{"code": c.key, "rate": f"{D(0):.2f}", "word": c.word, "note": c.note, "net": zero, "tax": zero}]


@gates.gate("T7")
def invoice_problem(content: dict[str, Any], lines: list[dict[str, Any]]) -> Optional[str]:
    """►►► **Tor T7 «Rechnung»** – der Auftrag stellt Rechnungen (die Verrechnung der Fassung ist nicht
    «Keine Rechnung», D1) – das gilt für die Schluss-, die Anzahlungs- und die Teilrechnung; Preis 0
    nur mit Grund (R68). ◄◄◄"""
    if not template.invoices_at_end(content):
        return (f"Die Fassung dieses Auftrags stellt keine Rechnung (Verrechnung "
                f"«{template.WORDS['billing'][template.NONE]}»).")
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

#: Die Geldereignisse von E3 (``money_events.kind``) – und von E5a die Gutschrift und die Rückzahlung.
PAYMENT, WRITEOFF, OVERPAYMENT, OFFSET = "payment", "writeoff", "overpayment", "offset"
CREDIT, REFUND = "credit", "refund"
#: E6-1: die Rechnung eines Lieferanten an uns (``money_events.kind``) – sie fordert wie eine Rechnung, nur
#: schulden **wir** (am Beleg ``out``); eine Gutschrift des Lieferanten ist dieselbe Art mit Minus.
SUPPLIER_INVOICE = "supplier_invoice"
#: E6-2: die **Einfuhr** – die Einfuhrsteuer aus der Veranlagungsverfügung, belastet vom Spediteur oder vom BAZG
#: (``money_events.kind``); eine Zeile mit dem Code ``import`` (derselbe Schlüssel), Netto 0, Steuer = Betrag.
IMPORT = "import"
#: Buchhaltung 2b: was eine Bankzeile ohne Rechnung ist (``domain/bank_words``), und der Kauf des Betriebs – ohne Geldzeilen,
#: die Beträge stehen an der Bankzeile bzw. in ``takeovers`` (nur der Admin sieht sie).
BANK_ENTRY, TAKEOVER = "bank", "takeover"
#: Buchhaltung 3b: die Freigabe der MWST und die Umbuchung zwischen zwei Konten – auch ohne Geldzeilen.
VAT_RELEASE, REBOOK = "vat", "rebook"
#: ►► **Was fordert** – jede Rechnungsart unseres Verkaufs, die Lieferantenrechnung (E6-1) und die Einfuhr (E6-2).
#: Am Beleg ``in`` schuldet uns die Partei, am Beleg ``out`` schulden wir; der Saldo rechnet in beiden gleich
#: (``balance``). ◄◄
CLAIM_KINDS: tuple[str, ...] = (*INVOICE_KINDS, SUPPLIER_INVOICE, IMPORT)

#: ►► **Wie ein Geldereignis den Saldo bewegt** (+ schuldet uns mehr, − weniger). ◄◄ Eine Gegenbuchung
#: trägt die Zeilen ihres Originals mit umgekehrtem Vorzeichen und zählt mit dem Vorzeichen des
#: Originals – so hebt sie es genau auf. Eine Gutschrift mindert wie eine Zahlung (Zeilen positiv), eine
#: Rückzahlung erhöht wie eine Rechnung (E5a, G8 · Z1).
SIGN: dict[str, int] = {INVOICE: 1, DEPOSIT: 1, PARTIAL: 1, FEE: 1, OVERPAYMENT: 1, REFUND: 1,
                        PAYMENT: -1, WRITEOFF: -1, CREDIT: -1, SUPPLIER_INVOICE: 1, IMPORT: 1}

#: ►► **Was mit Minus dasteht** (Zeitlinie am Auftrag): eine Gutschrift mindert die Forderung, eine
#: Rückzahlung geht hinaus. ◄◄ Nur die Anzeige – der Saldo rechnet mit ``SIGN``.
MINUS: tuple[str, ...] = (CREDIT, REFUND)

#: Was sich gegenbuchen lässt (eine Gegenbuchung nie – sie selbst wäre das Original; eine Gutschrift
#: nie – falsch gutgeschrieben ist eine neue Rechnung, G7). Die Einfuhr auch: sie hat kein Gegenpapier (22.12.2026).
#: Und die Lieferantenrechnung, wenn sie bei uns falsch gebucht ist (31.12.2026): gegenbuchen, dasselbe Papier neu
#: buchen. Ist das Papier selbst falsch, kommt vom Lieferanten eine Gutschrift.
REVERSIBLE: tuple[str, ...] = (PAYMENT, WRITEOFF, OVERPAYMENT, REFUND, IMPORT, SUPPLIER_INVOICE)

#: Die Wörter der Geldereignisse – für Liste und Verlauf.
EVENT_WORDS: dict[str, str] = {INVOICE: "Rechnung", DEPOSIT: "Anzahlungsrechnung",
                               PARTIAL: "Teilrechnung", FEE: "Rechnung Stornogebühr",
                               PAYMENT: "Zahlung", WRITEOFF: "Ausbuchung",
                               OVERPAYMENT: "Überzahlung behalten", OFFSET: "Gegenbuchung",
                               CREDIT: "Gutschrift", REFUND: "Rückzahlung",
                               SUPPLIER_INVOICE: "Lieferantenrechnung", IMPORT: "Einfuhr",
                               BANK_ENTRY: "Bankbuchung", TAKEOVER: "Kauf des Betriebs",
                               VAT_RELEASE: "MWST freigegeben", REBOOK: "Umbuchung"}

#: ►► **Der Weg einer Zahlung** (``money_events.method``). ◄◄ ``online`` bucht nur der Zahlungsdienst.
ONLINE = "online"
#: Jemand hat privat bezahlt (nur beim Lieferanten): die Rechnung ist beglichen, die Firma schuldet es dieser Person.
PRIVATE = "private"
METHODS: dict[str, str] = {"bank": "Überweisung", "cash": "Bar", "card": "Karte am Terminal",
                           ONLINE: "Online mit Karte", PRIVATE: "Privat bezahlt"}

#: ►► **Der Knopf «Zahlung erfassen»** – vor der ersten Rechnung ist es eine Vorauszahlung (sie
#: bekommt eine Quittung), danach eine Zahlung an die Rechnung. ◄◄
PAY_WORDS: dict[str, str] = {"before": "Vorauszahlung erfassen", "after": "Zahlung erfassen"}


def pay_word(billed: bool) -> str:
    """Wie der Knopf heisst – ``billed``: gibt es schon eine Rechnung (jeder Art)?"""
    return PAY_WORDS["after" if billed else "before"]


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

    ``open = gestellt + behalten + zurückbezahlt − bezahlt − ausgebucht − gutgeschrieben``
    (Gegenbuchungen heben ihr Original auf)."""

    claimed: Decimal
    paid: Decimal
    written_off: Decimal
    kept: Decimal
    open: Decimal
    state: str
    credited: Decimal = D(0)
    refunded: Decimal = D(0)

    @property
    def owed(self) -> bool:
        """Es ist mehr als die Toleranz offen."""
        return self.open > TOLERANCE

    @property
    def overpaid(self) -> bool:
        return self.open < -TOLERANCE


def _sum(entries: list[Entry], *kinds: str) -> Decimal:
    return sum((signed(e) * SIGN[kinds[0]] for e in entries
                if (e.reverses if e.kind == OFFSET else e.kind) in kinds), D(0))


def balance(entries: Iterable[Entry]) -> Balance:
    """►►► **Saldo und Zustand aus den Ereignissen** – EINE Funktion. ◄◄◄ Zustand: ``open`` (nichts
    bezahlt, nichts ausgebucht, nichts gutgeschrieben), ``partial``, ``settled`` (|offen| ≤ Toleranz),
    ``overpaid`` (offen < −Toleranz). Fällig ist eine Frage des Datums – die stellt der Dienst
    (``overdue``)."""
    rows = list(entries)
    open_ = sum((signed(e) for e in rows), D(0))
    claimed, paid = _sum(rows, *CLAIM_KINDS), _sum(rows, PAYMENT)
    off, kept = _sum(rows, WRITEOFF), _sum(rows, OVERPAYMENT)
    credited, refunded = _sum(rows, CREDIT), _sum(rows, REFUND)
    if abs(open_) <= TOLERANCE:
        state = "settled"
    elif open_ < 0:
        state = "overpaid"
    elif paid == 0 and off == 0 and credited == 0:
        state = "open"
    else:
        state = "partial"
    return Balance(claimed=claimed, paid=paid, written_off=off, kept=kept, open=open_, state=state,
                   credited=credited, refunded=refunded)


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
    grössten Code**, Σ stimmt genau. Steuer je Code aus dem Brutto heraus (``held_tax``: ``tax_in``; die
    Bezugsteuer und «ohne MWST» haben keine, die Einfuhr ist ganz Steuer), der Satz aus ``rates`` (eingefroren
    an der Rechnung) oder am Tag ``day`` (``rate_of``). ◄◄◄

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
        tax = held_tax(code, gross, rate, currency)
        rows.append({"code": code, "rate": f"{rate:.2f}", "word": CODES[code].word if code in CODES
                     else PURCHASE_CODES.get(code, code), "note": CODES[code].note if code in CODES else None,
                     "net": cur.money(gross - tax, currency), "tax": cur.money(tax, currency),
                     "gross": cur.money(gross, currency)})
    return sorted(rows, key=lambda r: (-D(r["rate"]), order.index(r["code"]) if r["code"] in order
                                       else len(order)))


#: Wo ein Grund Pflicht ist – Ausbuchung (Entgeltsminderung, MWSTG 41), Gegenbuchung und Gutschrift
#: (E5a, G5: er steht auf dem Papier).
REASON_REQUIRED: tuple[str, ...] = (WRITEOFF, OFFSET, CREDIT)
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


def reason_problem(kind: str, reason: Optional[str], *, minus: bool = False) -> Optional[str]:
    """Warum der Grund nicht passt – oder ``None``: Pflicht an Ausbuchung, Gegenbuchung und Gutschrift, an einer
    Lieferantenrechnung mit Summe unter 0 (``minus``: die Gutschrift des Lieferanten, E6-1), höchstens
    ``REASON_MAX`` Zeichen (nie gekürzt)."""
    text = (reason or "").strip()
    if kind == SUPPLIER_INVOICE and minus and not text:
        return ("Eine Gutschrift des Lieferanten (Summe unter 0) braucht einen Grund – wofür gibt er Geld zurück "
                "(z. B. Rücksendung, Preisnachlass)?")
    if kind in REASON_REQUIRED and not text:
        if kind == WRITEOFF:
            return f"Eine Ausbuchung braucht einen Grund (z. B. {', '.join(WRITEOFF_REASONS)})."
        if kind == CREDIT:
            return (f"Eine Gutschrift braucht einen Grund – er steht auf dem Papier (z. B. "
                    f"{', '.join(CREDIT_REASONS)}).")
        return "Eine Gegenbuchung braucht einen Grund – was war falsch?"
    if len(text) > REASON_MAX:
        return f"Der Grund ist zu lang ({len(text)} Zeichen, höchstens {REASON_MAX})."
    return None


def assert_reason(kind: str, reason: Optional[str], *, minus: bool = False) -> str:
    """Dieselbe Regel als Tor – der Grund ohne Rand, sonst ``Invalid`` am Feld ``reason``."""
    why = reason_problem(kind, reason, minus=minus)
    if why:
        raise Invalid(why, field="reason")
    return (reason or "").strip()


# ---------------------------------------------------------------------------
# E4 «Offerte, Zusage, Anzahlung, Schlussrechnung» (R15, R45, R61; Tor T2)
# ---------------------------------------------------------------------------

#: ►► **Die Stufen eines Belegs** – abgeleitet, nie gespeichert (``stage``). ◄◄
DRAFT, OFFERED, ACCEPTED, INVOICED, CANCELLED = "draft", "offered", "accepted", "invoiced", "cancelled"
STAGES: dict[str, str] = {DRAFT: "Entwurf", OFFERED: "offeriert", ACCEPTED: "zugesagt",
                          INVOICED: "verrechnet", CANCELLED: "storniert"}


def stage(*, final: bool, accepted: bool, offer_valid: bool, cancelled: bool = False) -> str:
    """►►► **Die Stufe des Belegs – EINE Ableitung**: storniert (E5a) ≻ verrechnet (die Schlussrechnung
    ist gestellt) ≻ zugesagt ≻ offeriert (eine gültige Offerte ohne Zusage) ≻ Entwurf. ◄◄◄"""
    if cancelled:
        return CANCELLED
    if final:
        return INVOICED
    if accepted:
        return ACCEPTED
    return OFFERED if offer_valid else DRAFT


#: ►► **Wohin das Eigentum an der Ware geht** (R15, ``vouchers.ownership``) – Pflichtwahl ohne
#: Vorbelegung, sobald eine Position «Ware» ist; nicht auf dem Papier (gelesen ab E9). ◄◄
OWNERSHIP: dict[str, str] = {"party": "geht an die Partei", "us": "bleibt bei uns"}
GOODS = "goods"


def ownership_problem(kinds: Iterable[str], ownership: Optional[str]) -> Optional[str]:
    """Warum die Eigentumswahl fehlt oder nicht passt – oder ``None``: Pflicht, sobald eine Position
    «Ware» ist; ohne sie keine Offerte und keine Rechnung."""
    if ownership is not None and ownership not in OWNERSHIP:
        return (f"«{ownership}» ist keine Eigentumswahl. Möglich: "
                + ", ".join(f"{k} ({w})" for k, w in OWNERSHIP.items()) + ".")
    if ownership is None and GOODS in set(kinds):
        return ("Der Beleg hat Ware – zuerst wählen, wohin das Eigentum geht: «geht an die Partei» "
                "oder «bleibt bei uns».")
    return None


def owned_kinds(rows: Iterable[Any]) -> list[str]:
    """Die Arten der Positionen, die nach dem Eigentum fragen – was vermietet wird, bleibt immer unser (R73)."""
    return [ln.kind for ln in rows if ln.tax_code != RENT]


def rent_problem(codes: Iterable[str], due_days: int) -> Optional[str]:
    """►► **Eine Miete läuft auf Rechnung** (T7, R73) – die Zahlungsfrist ist länger als 0 Tage. ◄◄"""
    if RENT in set(codes) and due_days <= 0:
        return "Eine Miete läuft auf Rechnung – die Zahlungsfrist ist länger als 0 Tage."
    return None


@dataclass(frozen=True)
class Deposit:
    """Die Anzahlung, auf die T2 wartet: Nummer der (ersten) Anzahlungsrechnung, was davon offen ist."""

    number: str
    open: Decimal
    currency: str = HOME_CURRENCY


@gates.gate("T2")
def work_problem(content: dict[str, Any], *, accepted: bool,
                 deposit: Optional[Deposit] = None, deposited: bool = False) -> Optional[str]:
    """►►► **Tor T2 «Geld vorher»** (R45) – steht in der Fassung ``offer``, beginnt die Arbeit erst
    mit der Zusage; bei ``deposit`` erst, wenn die Anzahlungsrechnung bezahlt ist (offen ≤ Toleranz).
    ``deposit`` = die gestellte Anzahlung (``None``: es gibt keine), ``deposited`` = sie ist
    bezahlt. ◄◄◄"""
    before = template.money_before(content)
    if before == "nothing":
        return None
    if not accepted:
        return "Wartet auf die Zusage."
    if before != template.DEPOSIT or deposited:
        return None
    if deposit is None:
        return "Wartet auf die Anzahlung – die Anzahlungsrechnung ist noch nicht gestellt."
    return (f"Wartet auf die Anzahlung von {deposit.currency} {cur.shown(deposit.open, deposit.currency)} "
            f"(Rechnung {deposit.number}).")


def deposit_open(deposits: Decimal, claimed: Decimal, open_: Decimal) -> Decimal:
    """Was von den Anzahlungsrechnungen noch offen ist – bezahlt wird zuerst die Anzahlung: von allem
    Gestellten (``claimed``) ist ``claimed − open`` beglichen, davon zuerst die Anzahlungen."""
    settled = claimed - open_
    return max(D(0), deposits - max(D(0), settled))


def part_problem(total: Decimal, earlier: Decimal, *, percent: Optional[int],
                 amount: Optional[Decimal], currency: str = HOME_CURRENCY
                 ) -> Optional[tuple[str, str]]:
    """►► **Warum diese Anzahlung bzw. Teilrechnung nicht geht** – (Feld, Satz) oder ``None``: genau
    eins von Prozent (ganze Zahl 1–100) und Betrag (brutto, > 0); zusammen mit den früheren
    höchstens das Total – der Satz nennt den Rest. ◄◄"""
    if (percent is None) == (amount is None):
        return "amount", "Entweder ein Anteil in Prozent oder ein Betrag – genau eins von beiden."
    if percent is not None and (isinstance(percent, bool) or not 1 <= percent <= 100):
        return "percent", f"«{percent}» ist kein Anteil – eine ganze Zahl von 1 bis 100."
    value = _part_value(total, percent, amount, currency)
    if value <= 0:
        return "amount", "Der Betrag ist grösser als 0."
    rest = total - earlier
    if value > rest:
        return "amount", (f"Anzahlung und Teilrechnungen zusammen gehen höchstens bis zum Total "
                          f"{currency} {cur.shown(total, currency)} – offen sind noch "
                          f"{currency} {cur.shown(max(rest, D(0)), currency)}.")
    return None


def _part_value(total: Decimal, percent: Optional[int], amount: Optional[Decimal],
                currency: str) -> Decimal:
    if percent is not None:
        return cur.round_to(total * D(percent) / D(100), currency)
    return D(amount)


def part_amount(total: Decimal, earlier: Decimal, *, percent: Optional[int],
                amount: Optional[Decimal], currency: str = HOME_CURRENCY) -> Decimal:
    """Dieselbe Regel als Tor – der Betrag brutto, sonst ``Invalid`` mit Feld und Satz."""
    why = part_problem(total, earlier, percent=percent, amount=amount, currency=currency)
    if why:
        raise Invalid(why[1], field=why[0])
    return _part_value(total, percent, amount, currency)


def final_rows(whole: list[dict[str, str]], earlier: Iterable[Iterable[dict[str, Any]]],
               currency: str = HOME_CURRENCY) -> list[dict[str, str]]:
    """►►► **Die Geldzeilen der Schlussrechnung je Satz: ganz − Σ frühere** (R61) – Netto **und**
    Steuer je für sich, so ist Σ Steuer aller Rechnungen eines Belegs = Steuer der Gesamtleistung, auf
    den Rappen (I22). ``whole`` = die Aufteilung der ganzen Leistung (``split``), ``earlier`` = die
    Zeilen der früheren Rechnungen (``code, rate, net, tax``). Ein Satz, der danach 0 ist, bekommt
    keine Zeile. ◄◄◄"""
    rows: dict[str, dict[str, Any]] = {
        r["code"]: {"code": r["code"], "rate": D(r["rate"]), "net": D(r["net"]), "tax": D(r["tax"])}
        for r in whole}
    for event in earlier:
        for ln in event:
            row = rows.setdefault(ln["code"], {"code": ln["code"], "rate": D(ln["rate"]),
                                               "net": D(0), "tax": D(0)})
            row["net"] -= D(ln["net"])
            row["tax"] -= D(ln["tax"])
    order = list(CODES)
    out = [{"code": r["code"], "rate": f"{r['rate']:.2f}",
            "word": CODES[r["code"]].word if r["code"] in CODES else r["code"],
            "note": CODES[r["code"]].note if r["code"] in CODES else None,
            "net": cur.money(r["net"], currency), "tax": cur.money(r["tax"], currency)}
           for r in rows.values() if r["net"] != 0 or r["tax"] != 0]
    return sorted(out, key=lambda r: (-D(r["rate"]), order.index(r["code"]) if r["code"] in order
                                      else len(order)))


def _cumulate(upto: Decimal, whole: dict[str, Decimal], had: dict[str, Decimal],
              currency: str) -> dict[str, Decimal]:
    """Brutto je Code für «alles bisher Gestellte samt dieser Rechnung» (``upto``): anteilig nach der
    ganzen Leistung (``whole``), je Code gehalten zwischen dem bisher Gestellten (``had``) und der
    ganzen Leistung; der Rest der Rundung geht Rappen für Rappen an den Code, der am weitesten
    zurückliegt. Σ = ``upto`` genau; bei ``upto`` = Total ist es genau ``whole``."""
    unit = cur.quantum(currency)
    total = sum(whole.values(), D(0))
    exact = {c: upto * w / total for c, w in whole.items()} if total else dict(had)
    lo = {c: min(had[c], whole[c]) for c in whole}
    hi = {c: max(had[c], whole[c]) for c in whole}
    got = {c: min(max(cur.round_to(exact[c], currency), lo[c]), hi[c]) for c in whole}
    rest = upto - sum(got.values(), D(0))
    while rest != 0:
        step = unit if rest > 0 else -unit
        room = [c for c in got if lo[c] <= got[c] + step <= hi[c]]
        if not room:                          # nur bei einem Betrag über dem Total – vorher abgewiesen
            raise ValueError("Der Betrag passt nicht in die ganze Leistung.")
        pick = max(room, key=lambda c: ((exact[c] - got[c]) * (1 if step > 0 else -1), abs(whole[c])))
        got[pick] += step
        rest -= step
    return got


def allocate_part(amount: Decimal, whole: list[dict[str, str]],
                  before: dict[str, tuple[Decimal, Decimal]],
                  currency: str = HOME_CURRENCY) -> list[dict[str, str]]:
    """►►► **Eine Anzahlungs- bzw. Teilrechnung je Satz – kumulativ verteilt** (R61, E4). ◄◄◄

    Verteilt wird **alles bisher Gestellte samt diesem Betrag** nach der ganzen Leistung je Satz
    (``whole`` = ``split``); davon ab geht, was frühere Rechnungen je Code schon gestellt haben
    (``before`` = Code → (Brutto, Steuer)). So ist keine Zeile negativ – auch nicht die der
    Schlussrechnung (``final_rows``), nach noch so vielen kleinen Teilen. Die Steuer aus dem Brutto
    heraus (``tax_in``) auf dem kumulierten Betrag, gehalten zwischen dem bisher Gestellten und der
    Steuer der ganzen Leistung (so bleiben Netto und Steuer je Code ≥ 0 und gehen am Ende genau auf).
    Zeilen wie ``allocate`` (``code, rate, word, note, net, tax, gross``)."""
    amount = cur.round_to(D(amount), currency)
    gross = {r["code"]: D(r["net"]) + D(r["tax"]) for r in whole}
    gross = {c: g for c, g in gross.items() if g != 0}
    if amount == 0:
        return []
    if not gross:
        raise ValueError("Es gibt nichts, nach dem sich der Betrag auf die Steuersätze verteilen liesse.")
    info = {r["code"]: r for r in whole}
    had = {c: D(before.get(c, (D(0), D(0)))[0]) for c in gross}
    had_tax = {c: D(before.get(c, (D(0), D(0)))[1]) for c in gross}
    upto = _cumulate(sum(had.values(), D(0)) + amount, gross, had, currency)
    order = list(CODES)
    rows = []
    for code, g in upto.items():
        part = g - had[code]
        if part == 0:
            continue
        whole_tax, rate = D(info[code]["tax"]), D(info[code]["rate"])
        tax = whole_tax if g == gross[code] else tax_in(g, rate, currency)
        if gross[code] > 0:
            low = max(had_tax[code], whole_tax - (gross[code] - g))
            tax = min(max(tax, low), min(whole_tax, had_tax[code] + part))
        tax -= had_tax[code]
        rows.append({"code": code, "rate": f"{rate:.2f}", "word": CODES[code].word if code in CODES
                     else code, "note": CODES[code].note if code in CODES else None,
                     "net": cur.money(part - tax, currency), "tax": cur.money(tax, currency),
                     "gross": cur.money(part, currency)})
    return sorted(rows, key=lambda r: (-D(r["rate"]), order.index(r["code"]) if r["code"] in order
                                       else len(order)))


def rate_change_problem(rates: dict[str, Decimal], earlier: Iterable[dict[str, Any]],
                        what: str = "Schlussrechnung") -> Optional[str]:
    """►► **Ein Satzwechsel zwischen den Rechnungen eines Belegs** – oder ``None``. ``rates`` = Code →
    Satz dieser Rechnung, ``earlier`` = die früheren (``word``, ``number``, ``rows`` mit ``code`` und
    ``rate``). Rechnet eine frühere einen Code mit einem anderen Satz, geht der Abzug je Satz nicht auf –
    der Satz folgt dem Tag der Leistung (MWST-Info 19 Ziff. 2.1). Nur gutschreiben genügt nicht: die Schlussrechnung
    zieht die frühere weiter ab – darum Storno und ein neuer Auftrag. ◄◄"""
    for e in earlier:
        for row in e["rows"]:
            now = rates.get(row["code"])
            if now is not None and D(now) != D(row["rate"]):
                word = CODES[row["code"]].word if row["code"] in CODES else row["code"]
                return (f"Die {e['word']} {e['number']} rechnet «{word}» mit {D(row['rate']):.2f} %, die "
                        f"{what} mit {D(now):.2f} %. Es gilt der Satz am Tag der Leistung: "
                        f"stimmt der Leistungszeitraum, den Auftrag stornieren (das schreibt die {e['word']} gut) und "
                        f"in einem neuen Auftrag mit dem Satz des Leistungstags neu stellen.")
    return None


def credit_receipts(receipts: list[dict[str, Any]], amounts: list[Decimal],
                    currency: str = HOME_CURRENCY) -> list[list[dict[str, Any]]]:
    """►►► **Quittungen der Reihe nach auf die Rechnungen anrechnen – nie doppelt** (R65, E4). ◄◄◄

    ``receipts`` = die Vorauszahlungen, älteste zuerst (``number``, ``day``, ``rows`` je Code mit
    ``code, rate, word, gross, tax``); ``amounts`` = der Betrag jeder Rechnung des Belegs in ihrer
    Reihenfolge. Jede Rechnung bekommt die noch nicht angerechneten Quittungen – höchstens bis zu ihrem
    eigenen Betrag, der Rest geht zur nächsten (anteilig je Code, Steuer anteilig). Je Rechnung die
    Liste der Anteile (``number, day, gross, rows``) – das «Bereits erhalten» ihres Papiers."""
    left = [{"number": r["number"], "day": r["day"],
             "rows": {x["code"]: {"code": x["code"], "rate": D(x["rate"]), "word": x["word"],
                                  "gross": D(x["gross"]), "tax": D(x["tax"])} for x in r["rows"]}}
            for r in receipts]
    out: list[list[dict[str, Any]]] = []
    for amount in amounts:
        room, got = max(D(amount), D(0)), []
        for r in left:
            have = sum((x["gross"] for x in r["rows"].values()), D(0))
            if room <= 0 or have <= 0:
                continue
            take = min(have, room)
            rows = _receipt_part(r["rows"], take, have, r["day"], currency)
            for x in rows:
                r["rows"][x["code"]]["gross"] -= x["gross"]
                r["rows"][x["code"]]["tax"] -= x["tax"]
            room -= take
            got.append({"number": r["number"], "day": r["day"], "gross": take, "rows": rows})
        out.append(got)
    return out


def _receipt_part(rows: dict[str, dict[str, Any]], take: Decimal, have: Decimal, day: date,
                  currency: str) -> list[dict[str, Any]]:
    """Ein Anteil ``take`` einer Quittung (noch ``have``) je Code – ganz, wenn alles genommen wird."""
    if take == have:
        return [dict(x) for x in rows.values() if x["gross"] != 0]
    shares = allocate(take, {c: x["gross"] for c, x in rows.items()}, currency, day,
                      {c: x["rate"] for c, x in rows.items()})
    return [{**rows[s["code"]], "gross": D(s["gross"]),
             "tax": cur.round_to(rows[s["code"]]["tax"] * D(s["gross"]) / rows[s["code"]]["gross"],
                                 currency)} for s in shares]


def fingerprint(lines: Iterable[dict[str, Any]], ownership: Optional[str], currency: str, *,
                due_days: Optional[int] = None, to: Iterable[str] = (),
                codes: Iterable[dict[str, Any]] = (),
                deposit: Optional[tuple[Optional[int], Optional[Decimal]]] = None,
                loop: Optional[str] = None, delivery: Optional[str] = None) -> str:
    """►► **Der Fingerabdruck einer Offerte** – die Prüfsumme der Positionen (Art, Text, Menge,
    Einheit, Preis, Steuercode, Grund), der Eigentumswahl, der Zahlungsfrist (``due_days``), der
    Anschrift der Partei, wie sie auf dem Papier steht (``to``), der Steuercodes mit ihrem Satz
    (``codes`` = ``split``) und der Anzahlung, die die Offerte nennt (``deposit`` = Prozent, Betrag –
    D4; ohne Anzahlung nicht im Text, so bleibt der Abdruck älterer Offerten gleich); dazu die Wiederholung, wie sie
    auf dem Papier steht (``loop``, E15), und die Lieferbedingung (``delivery``: «DAP Wels», leer = keine genannt;
    ``None`` nur für die Form bis zum 29.12.2026, der sie fehlte). Ändert sich eins davon, gilt die Offerte nicht mehr. ◄◄"""
    import hashlib
    import json
    rows = [[str(ln["kind"]), str(ln["text"]), qty_text(ln['quantity']),
             ln.get("unit") or "", f"{D(ln['price']):.2f}", str(ln["tax_code"]),
             ln.get("zero_reason") or ""] for ln in lines]
    body = json.dumps({"lines": rows, "ownership": ownership, "currency": currency,
                       "due_days": due_days, "to": list(to),
                       "codes": [[str(c["code"]), f"{D(c['rate']):.2f}"] for c in codes],
                       **({"deposit": [deposit[0], None if deposit[1] is None else f"{D(deposit[1]):.2f}"]}
                          if deposit is not None and deposit != (None, None) else {}),
                       **({"loop": loop} if loop else {}),
                       **({"delivery": delivery} if delivery is not None else {})},
                      ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


#: ►► **Ob sich eine Offerte annehmen lässt** – Schlüssel → Satz (``offer_state``). ◄◄ ``open`` =
#: annehmbar; jeder andere sagt, warum nicht.
OFFER_STATES: dict[str, str] = {
    "open": "Die Offerte lässt sich annehmen.",
    "accepted": "Die Offerte ist angenommen.",
    "rejected": "Die Offerte ist abgelehnt.",
    "superseded": "Die Offerte ist durch eine neuere ersetzt.",
    "changed": "Die Offerte gilt nicht mehr – die Positionen haben sich seither geändert.",
    "expired": "Die Offerte ist abgelaufen.",
    "cancelled": "Der Auftrag ist storniert – die Offerte lässt sich nicht mehr annehmen.",
}
#: Wie lange eine Offerte gilt, wenn nichts anderes steht.
OFFER_DAYS = 30


def offer_state(*, accepted: bool, current: bool, same: bool, valid_until: date,
                today: date, cancelled: bool = False, rejected: bool = False) -> str:
    """►►► **Die Lage einer Offerte** – angenommen ≻ abgelehnt (D5) ≻ storniert (E5a) ≻ ersetzt (nicht
    die jüngste des Belegs) ≻ verändert (Fingerabdruck anders) ≻ abgelaufen (``valid_until`` vorbei) ≻
    ``open``. ◄◄◄"""
    if accepted:
        return "accepted"
    if rejected:
        return "rejected"
    if cancelled:
        return "cancelled"
    if not current:
        return "superseded"
    if not same:
        return "changed"
    if today > valid_until:
        return "expired"
    return "open"


#: ►► **Wie eine Zusage kam** (``acceptances.via``) – ``link`` nur über ``/dokument``. ◄◄
LINK = "link"
ACCEPT_WAYS: dict[str, str] = {LINK: "per Link", "mail": "per Mail", "phone": "am Telefon",
                               "letter": "per Brief", "site": "vor Ort"}

#: ►► **Warum eine Offerte abgelehnt wurde** (D5, ``offer_rejections.reason``) – freiwillig. ◄◄
REJECT_REASONS: dict[str, str] = {"price": "Preis", "date": "Termin", "competitor": "anderer Anbieter",
                                  "postponed": "verschoben", "other": "anderer Grund"}
#: Welche Lagen einer Offerte sich ablehnen lassen: annehmbar, abgelaufen oder bei uns verändert – nie eine
#: angenommene, abgelehnte, ersetzte oder stornierte.
REJECTABLE = ("open", "expired", "changed")
#: Wie lang der freie Satz zur Ablehnung sein darf.
REJECT_NOTE_MAX = 500


def reject_words(reason: Optional[str], note: Optional[str]) -> str:
    """Der Grund einer Ablehnung in Worten – «Preis: zu teuer», «Preis», «zu teuer» oder leer."""
    word = REJECT_REASONS.get(reason or "", "")
    text_ = " ".join(str(note or "").split())
    return ": ".join(p for p in (word, text_) if p)


def offer_deposit_problem(*, deposit: bool, percent: Optional[int], amount: Optional[Decimal],
                          gross: Decimal, currency: str = HOME_CURRENCY) -> Optional[tuple[str, str]]:
    """►►► **Was an der Anzahlung einer Offerte nicht passt** (D4) – (Feld, Satz) oder ``None``. Nur bei
    der Verrechnung mit Anzahlung, dort genau eins von Anteil (ganze Zahl 1–100) und Betrag (brutto, > 0,
    höchstens das Total). ◄◄◄"""
    if not deposit:
        if percent is not None or amount is not None:
            return ("deposit_percent" if percent is not None else "deposit_amount",
                    "Eine Anzahlung nennt die Offerte nur, wenn die Fassung des Auftrags eine verlangt.")
        return None
    if (percent is None) == (amount is None):
        return "deposit_percent", "Die Anzahlung: entweder ein Anteil in Prozent oder ein Betrag – genau eins."
    if percent is not None and (isinstance(percent, bool) or not isinstance(percent, int)
                                or not 1 <= percent <= 100):
        return "deposit_percent", f"«{percent}» ist kein Anteil – eine ganze Zahl von 1 bis 100."
    if amount is not None and D(amount) <= 0:
        return "deposit_amount", "Die Anzahlung ist grösser als 0."
    if amount is not None and D(amount) > gross:
        return "deposit_amount", (f"Die Anzahlung geht höchstens bis zum Total {currency} "
                                  f"{cur.shown(gross, currency)}.")
    return None


def assert_offer_deposit(*, deposit: bool, percent: Optional[int], amount: Optional[Decimal],
                         gross: Decimal, currency: str = HOME_CURRENCY) -> None:
    """Dieselbe Regel als Tor – ``Invalid`` am Feld."""
    why = offer_deposit_problem(deposit=deposit, percent=percent, amount=amount, gross=gross,
                                currency=currency)
    if why:
        raise Invalid(why[1], field=why[0])


def offer_deposit(percent: Optional[int], amount: Optional[Decimal], gross: Decimal,
                  currency: str = HOME_CURRENCY) -> Optional[Decimal]:
    """Der Betrag der Anzahlung brutto, die eine Offerte nennt – ``None``: keine."""
    if amount is not None:
        return D(amount)
    if percent is not None:
        return cur.round_to(gross * D(percent) / D(100), currency)
    return None


# ---------------------------------------------------------------------------
# E5a «Korrigieren und mahnen» (R60; Soll e5-korrigieren-mahnen-ausland.md G1–G8, Z1–Z3, M1–M6)
# ---------------------------------------------------------------------------

#: ►► **Die drei Formen einer Gutschrift** (G2). ◄◄
BY_WHOLE, BY_LINES, BY_RATES = "whole", "lines", "rates"
CREDIT_MODES: dict[str, str] = {BY_WHOLE: "Ganze Rechnung", BY_LINES: "Je Position", BY_RATES: "Betrag je Satz"}
#: Vorschläge für den Grund einer Gutschrift (frei änderbar, G5).
CREDIT_REASONS: tuple[str, ...] = ("Mängel", "Preisnachlass", "Rücknahme", "Falsch verrechnet")
#: Der Grund der Gutschriften eines Storno – er steht auf ihrem Papier (S2).
STORNO_REASON = "Storno"
#: Die Bezeichnung der Rechnung «Stornogebühr», vorbelegt (S2).
FEE_TEXT = "Stornogebühr"
#: ►►► **Der Rechtsgrund der Stornogebühr – Pflicht, ohne Vorbelegung** (E5 Runde 2, A1 · G). ◄◄◄
#: Vergütung erbrachter Leistung: mit dem Code der Leistung; Annullierungsentschädigung: kein Entgelt, ohne
#: MWST (Code ``DAMAGES``) – immer wählbar, wenn storniert wird (die Prüfung der AGB-Klausel entfernt, Inhaber
#: 20.12.2026: ob Schadenersatz oder Entgelt, entscheidet der Grund der Zahlung, nicht die AGB).
FEE_REMUNERATION, FEE_DAMAGES = "remuneration", "damages"
FEE_KINDS: dict[str, str] = {
    FEE_REMUNERATION: "Vergütung erbrachter Leistung",
    FEE_DAMAGES: "Annullierungsentschädigung",
}


def fee_problem(kind: Optional[str], code: Optional[str], allowed: tuple[str, ...]
                ) -> Optional[tuple[str, str]]:
    """►► **Was am Rechtsgrund der Stornogebühr nicht passt** – (Feld, Satz) oder ``None`` (A1, G). ◄◄

    Der Grund ist Pflicht (``fee.kind``); die Annullierungsentschädigung ohne Steuercode; eine Vergütung braucht einen Code der
    Leistung aus ``allowed`` (``fee.tax_code``). ↔ ``assert_fee``."""
    if kind not in FEE_KINDS:
        return "fee.kind", ("Wählen Sie den Rechtsgrund der Stornogebühr: «" + "» oder «".join(FEE_KINDS.values())
                            + "».")
    if kind == FEE_DAMAGES:
        if code not in (None, "", DAMAGES):
            return "fee.tax_code", ("Schadenersatz ist kein Entgelt und trägt keine MWST – ohne Steuercode.")
        return None
    if not code:
        return "fee.tax_code", "Eine Vergütung braucht einen Steuercode – den Code der Leistung."
    if code_problem(code) or not CODES[code].taxable or code not in allowed:
        return "fee.tax_code", (f"«{code}» passt nicht – möglich: "
                                + ", ".join(CODES[c].word for c in allowed if c in CODES) + ".")
    return None


def assert_fee(kind: Optional[str], code: Optional[str], allowed: tuple[str, ...]) -> str:
    """Weist ab, was ``fee_problem`` nennt; gibt den Steuercode der Gebühr zurück."""
    found = fee_problem(kind, code, allowed)
    if found:
        raise Invalid(found[1], field=found[0])
    return DAMAGES if kind == FEE_DAMAGES else str(code)


def _code_row(code: str, rate: Any, net: Decimal, tax: Decimal, currency: str) -> dict[str, str]:
    return {"code": code, "rate": f"{D(rate):.2f}", "word": CODES[code].word if code in CODES else code,
            "note": CODES[code].note if code in CODES else None, "net": cur.money(net, currency),
            "tax": cur.money(tax, currency), "gross": cur.money(net + tax, currency)}


def _by_rate(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    order = list(CODES)
    return sorted(rows, key=lambda r: (-D(r["rate"]), order.index(r["code"]) if r["code"] in order
                                       else len(order)))


def credit_left(invoice: Iterable[dict[str, Any]], credits: Iterable[Iterable[dict[str, Any]]],
                currency: str = HOME_CURRENCY) -> list[dict[str, str]]:
    """►►► **Was je Steuercode einer Rechnung noch gutschreibbar ist** (G3) – ihre Zeile minus alle
    Gutschriften zu ihr, **Netto und Steuer je für sich**; der Satz bleibt der eingefrorene der Rechnung
    (G4). ``invoice`` = ihre Zeilen (``code, rate, net, tax``), ``credits`` = die Zeilen jeder
    Gutschrift zu ihr. Ein Code ohne Rest steht nicht da. ◄◄◄"""
    rows: dict[str, dict[str, Any]] = {
        r["code"]: {"rate": D(r["rate"]), "net": D(r["net"]), "tax": D(r["tax"])} for r in invoice}
    for credit in credits:
        for r in credit:
            row = rows.setdefault(r["code"], {"rate": D(r["rate"]), "net": D(0), "tax": D(0)})
            row["net"] -= D(r["net"])
            row["tax"] -= D(r["tax"])
    return _by_rate([_code_row(c, r["rate"], r["net"], r["tax"], currency)
                     for c, r in rows.items() if r["net"] != 0 or r["tax"] != 0])


def writeoff_left(lefts: list[list[dict[str, str]]], off: Iterable[dict[str, Any]],
                  currency: str = HOME_CURRENCY) -> list[list[dict[str, str]]]:
    """►►► **Eine Ausbuchung mindert wie eine Gutschrift** (E5a, Befund der Prüfung) – sie zieht vom
    Gutschreibbaren ab, **je Steuercode, Netto und Steuer je für sich, jüngste Rechnung zuerst**, nie unter 0.
    ``lefts`` = der Rest je Rechnung nach ihren Gutschriften (älteste zuerst, wie ``credit_left``), ``off`` =
    die Zeilen der Ausbuchungen, die nicht gegengebucht sind (eine Gegenbuchung gibt den Rest wieder frei).
    So schreibt ein Storno nach einer Ausbuchung nur gut, was übrig ist, und keine Gutschrift macht aus
    Ausgebuchtem eine Rückzahlung. ◄◄◄"""
    take: dict[str, list[Decimal]] = {}
    for r in off:
        row = take.setdefault(r["code"], [D(0), D(0)])
        row[0] += D(r["net"])
        row[1] += D(r["tax"])
    out: list[list[dict[str, str]]] = []
    for left in reversed(lefts):
        rows = []
        for r in left:
            want = take.get(r["code"], [D(0), D(0)])
            net, tax = D(r["net"]), D(r["tax"])
            cut_net, cut_tax = min(max(want[0], D(0)), max(net, D(0))), min(max(want[1], D(0)), max(tax, D(0)))
            want[0] -= cut_net
            want[1] -= cut_tax
            if net - cut_net != 0 or tax - cut_tax != 0:
                rows.append(_code_row(r["code"], r["rate"], net - cut_net, tax - cut_tax, currency))
        out.append(rows)
    return list(reversed(out))


def left_words(left: list[dict[str, str]], currency: str = HOME_CURRENCY) -> str:
    """Der Rest in Worten – «CHF 320.00 netto zu 8.1 % (345.92 brutto)», je Satz; ohne Rest «nichts
    mehr»."""
    if not left:
        return "nichts mehr"
    return SEP.join(f"{currency} {cur.shown(D(r['net']), currency)} netto zu {D(r['rate']):.1f} % "
                      f"({cur.shown(D(r['net']) + D(r['tax']), currency)} brutto)" for r in left)


def credit_whole(left: list[dict[str, str]]) -> list[dict[str, str]]:
    """«Ganze Rechnung» (G2): alles Gutschreibbare je Code – Netto und Steuer genau der Rest, kein
    Rundungsrest bleibt."""
    return [dict(r) for r in left]


def _credit_why(left: list[dict[str, str]], amounts: dict[str, Decimal], *, gross: bool,
                currency: str) -> Optional[tuple[Optional[str], str]]:
    used = {c: D(v) for c, v in amounts.items() if D(v) != 0}
    if not used:
        return None, "Eine Gutschrift ist grösser als 0."
    rest = {r["code"]: r for r in left}
    what = "brutto" if gross else "netto"
    for code, value in used.items():
        word = CODES[code].word if code in CODES else code
        if value < 0:
            return code, f"Der Betrag zu «{word}» ist grösser als 0."
        if value != cur.round_to(value, currency):
            return code, f"«{value}» hat mehr Nachkommastellen, als {currency} kennt."
        row = rest.get(code)
        cap = (D(row["net"]) + (D(row["tax"]) if gross else D(0))) if row is not None else D(0)
        if value > cap:
            return code, (f"{currency} {cur.shown(value, currency)} {what} zu «{word}» ist mehr, als die "
                          f"Rechnung noch hergibt. Gutschreibbar sind noch {left_words(left, currency)}.")
    return None


def credit_problem(left: list[dict[str, str]], amounts: dict[str, Decimal], *, gross: bool,
                   currency: str = HOME_CURRENCY) -> Optional[str]:
    """►►► **Warum diese Beträge je Steuercode nicht gutschreibbar sind** (G3) – oder ``None``.
    ``amounts`` = Code → Betrag (``gross``: brutto, «Betrag je Satz»; sonst netto, aus den Positionen).
    Je Code höchstens der Rest; der Satz nennt den Rest je Satz. ◄◄◄"""
    why = _credit_why(left, amounts, gross=gross, currency=currency)
    return why[1] if why else None


def credit_rows(left: list[dict[str, str]], amounts: dict[str, Decimal], *, gross: bool,
                currency: str = HOME_CURRENCY, field: str = "rates",
                fields: Optional[dict[str, str]] = None) -> list[dict[str, str]]:
    """►►► **Die Zeilen einer Gutschrift je Satz** – dieselbe Regel als Tor (``credit_problem``, sonst
    ``Invalid`` am Feld: dem Pfad des Codes aus ``fields`` – «rates.1.gross» –, sonst ``field``). Netto
    (aus den Positionen): Steuer = ``tax_on`` mit dem Satz der Rechnung; erreicht das Netto den Rest, ist
    die Steuer genau der Rest (G4). Brutto («Betrag je Satz»): Steuer aus dem Brutto heraus (``tax_in``);
    erreicht es den Rest, genau der Rest. Nie mehr Steuer als ihr Rest, nie mehr Netto als seiner. ◄◄◄"""
    why = _credit_why(left, amounts, gross=gross, currency=currency)
    if why:
        code, sentence = why
        raise Invalid(sentence, field=(fields or {}).get(code or "", field))
    rest = {r["code"]: r for r in left}
    rows = []
    for code, value in amounts.items():
        value = D(value)
        if value == 0:
            continue
        r = rest[code]
        rate, net_left, tax_left = D(r["rate"]), D(r["net"]), D(r["tax"])
        if (gross and value == net_left + tax_left) or (not gross and value == net_left):
            net, tax = net_left, tax_left
        elif gross:
            tax = min(max(tax_in(value, rate, currency), value - net_left), tax_left)
            net = value - tax
        else:
            net, tax = value, min(tax_on(value, rate, currency), tax_left)
        rows.append(_code_row(code, rate, net, tax, currency))
    return _by_rate(rows)


@dataclass(frozen=True)
class LineLeft:
    """Eine Position einer Rechnung und was an ihr noch gutschreibbar ist (``credit_lines`` abgezogen)."""

    id: int
    pos: int
    text: str
    unit: str
    price: Decimal
    code: str
    rate: Decimal
    #: Noch gutschreibbar: die Menge (nur Gutschriften nach Menge zählen) und das Netto (alle).
    quantity: Decimal
    net: Decimal


def qty_text(value: Decimal) -> str:
    """►► **Eine Menge als Text** – ohne Nullen hinten, nie wissenschaftlich: 2.000 → «2», 100 →
    «100», 0.50 → «0.5». EINE Form für Papiere, Abweisungen und Antworten (Befund B5). ◄◄"""
    return f"{D(value).normalize():f}"


def line_credit_problem(left: LineLeft, quantity: Optional[Decimal], net: Optional[Decimal],
                        currency: str = HOME_CURRENCY) -> Optional[tuple[str, str]]:
    """►►► **Warum diese Gutschrift an einer Position nicht geht** – (Feld, Satz) oder ``None`` (G2,
    G3): genau eins von Menge und Betrag netto, grösser als 0, höchstens der Rest der Position. Der
    Satz nennt den Rest («Position 1 «Kran»: gutschreibbar sind noch 2 Stk, 640.00 netto zu
    8.1 %»). ◄◄◄"""
    head = f"Position {left.pos} «{left.text}»"
    rest = (f"{head}: gutschreibbar sind noch {qty_text(left.quantity)} {left.unit}, "
            f"{cur.shown(left.net, currency)} netto zu {left.rate:.1f} %.")
    if (quantity is None) == (net is None):
        return "lines", f"{head}: entweder eine Menge oder einen Betrag netto – genau eins von beiden."
    if left.net <= 0:
        return "lines", f"{head} ist ganz gutgeschrieben."
    if quantity is not None:
        if D(quantity) <= 0 or D(quantity) != D(quantity).quantize(D("0.001")):
            return "quantity", f"{head}: die Menge ist grösser als 0, höchstens drei Nachkommastellen."
        if D(quantity) > left.quantity:
            return "quantity", rest
        return None
    value = D(net)
    if value <= 0 or value != cur.round_to(value, currency):
        return "net", f"{head}: der Betrag netto ist grösser als 0, auf die Währung gerundet."
    if value > left.net:
        return "net", rest
    return None


def line_credit(left: LineLeft, quantity: Optional[Decimal], net: Optional[Decimal],
                currency: str = HOME_CURRENCY) -> Decimal:
    """Dieselbe Regel als Tor – das Netto, das die Gutschrift an der Position mindert: der Betrag, bzw.
    Menge × Preis (höchstens der Rest; die ganze Restmenge = das ganze Rest-Netto)."""
    why = line_credit_problem(left, quantity, net, currency)
    if why:
        raise Invalid(why[1], field=why[0])
    if quantity is None:
        return D(net)
    if D(quantity) == left.quantity:
        return left.net
    return min(line_net(D(quantity), left.price, currency), left.net)


def keepable(b: Balance, *, cancelled: bool = False) -> Decimal:
    """►►► **Was sich von einer Überzahlung behalten lässt** (Z3) – nur, was über alles Gestellte hinaus
    bezahlt ist: ``max(0, bezahlt − zurückbezahlt − behalten − gestellt)``, höchstens die Überzahlung.
    Was aus einer Gutschrift entsteht, gehört der Partei; an einem stornierten Beleg nichts. **Was ausgebucht ist,
    war noch geschuldet**: kommt danach doch Geld (Konkursdividende), gehört es uns – es zählt nicht als gestellt. ◄◄◄"""
    if cancelled or not b.overpaid:
        return D(0)
    return max(D(0), min(-b.open, b.paid - b.refunded - b.kept - (b.claimed - b.written_off)))


def overpaid_note(b: Balance, *, cancelled: bool = False, currency: str = HOME_CURRENCY) -> Optional[str]:
    """►► **Was mit einer Überzahlung zu tun ist, die sich behalten lässt** – der Satz bei «Als Nächstes»; sonst
    ``None`` (dann ist sie zurückzuzahlen, ``keep_problem`` sagt warum). ◄◄"""
    keep = keepable(b, cancelled=cancelled)
    if keep <= TOLERANCE:
        return None
    if b.written_off > TOLERANCE:
        return (f"{currency} {cur.shown(keep, currency)} kamen nach dem Ausbuchen (z. B. aus einem Konkurs) – das Geld "
                "gehört uns: «Überzahlung behalten».")
    return (f"{currency} {cur.shown(keep, currency)} sind zu viel bezahlt, vielleicht doppelt. Frage nach und zahle sie "
            "zurück – oder behalte sie, wenn es so gemeint war.")


def refundable(b: Balance) -> Decimal:
    """►►► **Was sich zurückzahlen lässt** (Z1) – höchstens die Überzahlung und nie mehr, als wirklich
    eingegangen und noch da ist: ``max(0, min(−offen, bezahlt − zurückbezahlt − behalten))``. Eine
    Minderung (Gutschrift, Ausbuchung) allein bringt nie Geld zurück. ◄◄◄"""
    if not b.overpaid:
        return D(0)
    return max(D(0), min(-b.open, b.paid - b.refunded - b.kept))


def keep_problem(b: Balance, *, cancelled: bool = False, currency: str = HOME_CURRENCY) -> Optional[str]:
    """Warum sich die Überzahlung nicht behalten lässt – oder ``None`` (Z3)."""
    if not b.overpaid:
        return f"Es ist nicht zu viel bezahlt – offen {cur.money(b.open, currency)} ({STATES[b.state]})."
    if keepable(b, cancelled=cancelled) <= TOLERANCE:
        return (f"Die Überzahlung von {currency} {cur.shown(-b.open, currency)} kommt aus einer Gutschrift "
                f"bzw. dem Storno – sie gehört der Partei und wird zurückbezahlt.")
    return None


#: Der Satz zu einem Betrag ≤ 0 an einer Rückzahlung.
REFUND_POSITIVE = "Eine Rückzahlung ist grösser als 0."
#: Der Satz zu einer Kartenzahlung (Z2, E5 Runde 2 E2) – erstattet wird über den Zahlungsdienst («Mit Karte
#: erstatten» an der Zahlung), gebucht erst über seinen Webhook.
ONLINE_REFUND = "an der Zahlung «Mit Karte erstatten»; gebucht wird, sobald der Zahlungsdienst es meldet."


def refund_by_hand(b: Balance, online: Decimal) -> Decimal:
    """►► **Was sich von Hand zurückzahlen lässt** (Z1, Z2) – das Zurückzahlbare (``refundable``) ohne den
    Teil, der online mit Karte kam und nicht erstattet ist (``online``): den erstattet der Zahlungsdienst,
    sein Webhook bucht es; sonst ginge dasselbe Geld zweimal hinaus. ◄◄"""
    return max(D(0), refundable(b) - max(online, D(0)))


def refund_problem(b: Balance, amount: Decimal, currency: str = HOME_CURRENCY, *,
                   online: Decimal = D(0)) -> Optional[str]:
    """►► **Warum diese Rückzahlung (von Hand) nicht geht** – oder ``None`` (Z1, Z2): grösser als 0, nur
    bei «überzahlt», höchstens was wirklich eingegangen ist (``refundable``), und was online kam, erstattet
    der Zahlungsdienst (``refund_by_hand``). ◄◄"""
    if D(amount) <= 0:
        return REFUND_POSITIVE
    if not b.overpaid:
        return (f"Zurückbezahlt wird nur, was zu viel bezahlt ist – offen "
                f"{currency} {cur.shown(b.open, currency)} ({STATES[b.state]}).")
    whole = refundable(b)
    if whole <= TOLERANCE:
        return (f"Die Überzahlung von {currency} {cur.shown(-b.open, currency)} ist nie eingegangen – sie "
                f"kommt aus einer Gutschrift bzw. Ausbuchung; zurückbezahlt wird nur Geld, das da ist.")
    hand = refund_by_hand(b, online)
    if hand <= TOLERANCE:
        return (f"Die Überzahlung von {currency} {cur.shown(whole, currency)} kam online mit Karte – "
                f"{ONLINE_REFUND}")
    if D(amount) > hand:
        if hand < whole:
            return (f"Von Hand zurückbezahlt wird höchstens {currency} {cur.shown(hand, currency)} – den "
                    f"Rest erstattet der Zahlungsdienst (online mit Karte bezahlt).")
        return f"Zurückbezahlt wird höchstens {currency} {cur.shown(hand, currency)} – was zu viel eingegangen ist."
    return None


#: ►► **Die Mahnstufen** (M1, M2) – drei, je ``REMIND_DAYS`` Tage Frist; Wörter und Sätze in ``domain/papers``. ◄◄
REMIND_DAYS = 10
REMIND_LEVELS: tuple[str, ...] = papers.REMIND_LEVELS


@dataclass(frozen=True)
class NextReminder:
    """Die nächste Mahnstufe einer Rechnung: Stufe, Wort, ab welchem Tag."""

    level: int
    word: str
    since: date


def pay_until(day: date) -> date:
    """Die neue Frist einer Mahnung – ihr Tag plus ``REMIND_DAYS``."""
    return day + timedelta(days=REMIND_DAYS)


def next_reminder(due: date, sent: list[date]) -> Optional[NextReminder]:
    """►►► **Die nächste Mahnstufe einer Rechnung, und ab wann** (M2) – oder ``None`` nach Stufe 3.
    ``due`` = «Zahlbar bis», ``sent`` = die Fristen der gestellten Mahnungen in ihrer Reihenfolge. Stufe
    1 am Tag nach «Zahlbar bis», Stufe n am Tag nach der Frist von Stufe n−1. ◄◄◄"""
    if len(sent) >= len(REMIND_LEVELS):
        return None
    after = sent[-1] if sent else due
    return NextReminder(len(sent) + 1, REMIND_LEVELS[len(sent)], after + timedelta(days=1))


def remind_problem(*, number: str, owed: bool, due: date, sent: list[date],
                   today: date) -> Optional[str]:
    """►►► **Warum diese Rechnung (noch) keine Mahnung bekommt** – oder ``None`` (M1, M2, M6): offen
    mehr als die Toleranz, höchstens drei Stufen, die nächste erst ab ihrem Tag. ◄◄◄"""
    if not owed:
        return f"Die Rechnung {number} ist beglichen – gemahnt wird nur, was offen ist."
    found = next_reminder(due, sent)
    if found is None:
        return (f"Die Rechnung {number} ist dreimal gemahnt – danach kommt die Betreibung (der "
                f"Zahlungsbefehl als Dokument im Feld «Betreibung»).")
    if today < found.since:
        if not sent:
            return (f"Die Rechnung {number} ist bis {due:%d.%m.%Y} zahlbar – gemahnt wird ab dem "
                    f"{found.since:%d.%m.%Y}.")
        return (f"Die Frist der {REMIND_LEVELS[len(sent) - 1]} zur Rechnung {number} läuft bis "
                f"{sent[-1]:%d.%m.%Y} – die {found.word} geht ab dem {found.since:%d.%m.%Y}.")
    return None


#: So weit voraus lässt sich eine Rechnung höchstens vom Mahnen ausnehmen – ein Tippfehler soll sie nicht vergessen.
PAUSE_DAYS = 366


def pause_problem(until: Optional[date], reason: Optional[str], *, owed: bool, paused: bool,
                  today: date) -> Optional[tuple[str, str]]:
    """►► **Warum «Nicht mahnen bis» nicht geht** – (Feld, Satz) oder ``None``: nur an einer offenen Rechnung, ein Tag ab
    heute und höchstens ein Jahr voraus, mit Grund; ohne Tag wird wieder gemahnt – nur, wenn gerade nicht gemahnt wird. ◄◄"""
    if until is None:
        return None if paused else ("until", "Bis wann soll nicht gemahnt werden? Gib den Tag an.")
    if not owed:
        return "invoice", "Diese Rechnung ist beglichen – sie wird ohnehin nicht gemahnt."
    if until < today:
        return "until", f"Der Tag liegt in der Vergangenheit ({until:%d.%m.%Y}) – gib einen Tag ab heute an."
    if until > today + timedelta(days=PAUSE_DAYS):
        return "until", "Höchstens ein Jahr voraus – danach entscheidest du neu."
    if not (reason or "").strip():
        return "reason", "Warum wird nicht gemahnt? Der Grund steht an der Rechnung."
    return None


def paused_words(number: str, until: date, reason: str) -> str:
    """Der Satz an einer Rechnung, die gerade nicht gemahnt wird."""
    return f"Die Rechnung {number} wird bis {until:%d.%m.%Y} nicht gemahnt: «{reason}»."


def assert_remind(*, number: str, owed: bool, due: date, sent: list[date], today: date) -> NextReminder:
    """Dieselbe Regel als Tor – die Stufe, sonst 409 ``remind`` mit dem Satz."""
    why = remind_problem(number=number, owed=owed, due=due, sent=sent, today=today)
    if why:
        raise Conflict(why, code="remind")
    found = next_reminder(due, sent)
    assert found is not None
    return found


def open_per_invoice(nets: list[Decimal], open_: Decimal) -> list[Decimal]:
    """►►► **Offen je Rechnung** – der Betrag jeder Rechnung (abzüglich ihrer Gutschriften, ``nets``, in
    ihrer Reihenfolge) minus was ihr **der Reihe nach** angerechnet ist (älteste zuerst, E4): angerechnet
    ist ``Σ nets − offen`` (Zahlungen, Ausbuchungen, abzüglich Rückzahlungen). ◄◄◄"""
    pool = sum(nets, D(0)) - open_
    out = []
    for net in nets:
        take = min(max(pool, D(0)), max(net, D(0)))
        out.append(net - take)
        pool -= take
    return out


def delivery_hint(word: str, number: str) -> str:
    """Der Hinweis «Lieferstopp» (R75, Entscheid 9) – ab der 2. Mahnung an den anderen offenen Aufträgen
    der Partei."""
    return f"{word} offen: Rechnung {number} – vor einer Lieferung klären."


#: ►► **Der Stand einer Rechnung** (E5a, die Zeile im Abschnitt «Geld») – Schlüssel → Wort; generiert nach
#: ``lib/vocab.INVOICE_STATES``. ◄◄
INVOICE_STATES: dict[str, str] = {"overdue": "überfällig", "open": "offen", "settled": "beglichen",
                                  "credited": "gutgeschrieben", "replaced": "ersetzt"}


def invoice_state(*, gross: Decimal, credited: Decimal, open_: Decimal, overdue: bool) -> str:
    """►► **Der Stand einer Rechnung** – EINE Regel: überfällig (fällig und offen) · offen (mehr als die
    Toleranz) · gutgeschrieben (ganz, bis auf die Toleranz) · sonst beglichen. ◄◄"""
    if overdue and open_ > TOLERANCE:
        return "overdue"
    if open_ > TOLERANCE:
        return "open"
    if credited > 0 and D(gross) - D(credited) <= TOLERANCE:
        return "credited"
    return "settled"


def collect_due(*, owed: bool, sent: list[date], today: date) -> bool:
    """►► **Ansteht die Betreibung** (M3) – noch offen, dreimal gemahnt, die Frist der Letzten Mahnung
    vorbei. EINE Regel für die Aufgabe «Betreibung» und den Knopf «Zahlungsbefehl ablegen». ◄◄"""
    return owed and len(sent) >= len(REMIND_LEVELS) and today > sent[-1]


def credit_lead(*, amount: Decimal, invoice: str, after: Balance, currency: str = HOME_CURRENCY) -> str:
    """►► **Der Satz der Mail einer Gutschrift** (Soll «Mail») – ``papers.CREDIT_LEAD`` mit Betrag und Rechnung,
    dazu je nach Saldo danach (``after``): «Sie mindert den offenen Betrag auf …» (noch offen) · «Was Sie zu
    viel bezahlt haben, überweisen wir Ihnen zurück.» (Geld ist zurückzuzahlen) · nichts. ◄◄"""
    if after.owed:
        rest = " " + say("Sie mindert den offenen Betrag auf {amount}.", amount=f"{currency} {cur.shown(after.open, currency)}")
    elif refundable(after) > TOLERANCE:
        rest = " " + say("Was Sie zu viel bezahlt haben, überweisen wir Ihnen zurück.")
    else:
        rest = ""
    return say(
        papers.CREDIT_LEAD, amount=f"{currency} {cur.shown(D(amount), currency)}", invoice=invoice, rest=rest)


def replace_lead(*, invoice: str, day: str, credit: bool, rest: Decimal, currency: str = HOME_CURRENCY) -> str:
    """►► **Der Satz der Mail einer ersetzten Rechnung** – ``papers.REPLACE_LEAD``; ``rest`` = was die neue noch fordert. ◄◄"""
    due = (say("Offen sind {amount}, bitte bezahlen Sie nur noch mit der neuen Rechnung.",
               amount=f"{currency} {cur.shown(rest, currency)}")
           if rest > TOLERANCE else say("Bezahlen müssen Sie nichts mehr."))
    return say(papers.REPLACE_LEAD, invoice=invoice, day=day, rest=" " + due,
               credit=" " + say("Die Gutschrift dazu können Sie online ansehen.") if credit else "")


def storno_lead(*, credits: int, fee: bool) -> str:
    """►► **Der Satz der Mail eines Storno** – ``papers.STORNO_LEAD``; ``{papers}`` nennt, was online steht: die
    Gutschrift(en) und bzw. oder die Rechnung über die Stornogebühr. ◄◄"""
    return say(papers.STORNO_LEAD, papers=say(papers.STORNO_PAPERS[min(credits, 2), fee]))


# ---------------------------------------------------------------------------
# E6-1 «Lieferantenrechnung» (Bau-Soll ``e5b-e6-ausland-ausgaben.md`` §4, L1–L17)
# ---------------------------------------------------------------------------

#: ►►► **Die Steuercodes des Einkaufs** – was auf dem Papier eines Lieferanten stehen kann (B31): die drei Sätze
#: des Inlands und «Ohne MWST» (ein Lieferant unter der Umsatzgrenze, Ware aus dem Ausland); seit E6-2 die
#: **Bezugsteuer** (Dienstleistung aus dem Ausland, D13 – gespeichert mit Steuer 0, die Steuer ist abgeleitet:
#: ``acquisition_tax``) und die **Einfuhrsteuer** (nur an der Einfuhr, D12 – Netto 0, die Zeile ist ganz Steuer). ◄◄◄
NONE = "none"
ACQUISITION = "acquisition"
PURCHASE_CODES: dict[str, str] = DOMESTIC_WORDS | {
    NONE: "Ohne MWST", ACQUISITION: "Bezugsteuer", IMPORT: "Einfuhrsteuer"}
#: Codes, deren Zeile keine Steuer trägt (gespeichert 0.00): «Ohne MWST» und die Bezugsteuer (sie schuldet nicht
#: der Lieferant, sie ist abgeleitet – D13).
UNTAXED: tuple[str, ...] = (NONE, ACQUISITION)
#: Codes, deren Zeile ganz Steuer ist (Netto 0.00): die Einfuhrsteuer.
TAX_ONLY: tuple[str, ...] = (IMPORT,)
#: Der Satz der abgeleiteten Steuern (Bezugsteuer, Einfuhrsteuer): der Normalsatz am Tag (nur Auskunft).
_NORMAL = "normal"


def held_tax(code: str, gross: Decimal, rate: Decimal, currency: str) -> Decimal:
    """►► **Wie viel eines Bruttos Steuer ist** – EINE Stelle für Zahlung, Ausbuchung und Überzahlung je Code:
    ohne Steuer (``UNTAXED``) nichts, ganz Steuer (``TAX_ONLY``) alles, sonst aus dem Brutto heraus (``tax_in``). ◄◄"""
    if code in UNTAXED:
        return cur.round_to(D(0), currency)
    if code in TAX_ONLY:
        return cur.round_to(D(gross), currency)
    return tax_in(gross, rate, currency)


def acquisition_tax(net_chf: Decimal, rate: Decimal) -> Decimal:
    """►►► **Die Bezugsteuer – abgeleitet, nie gespeichert** (L13, D13): Netto in Franken × Satz, kaufmännisch auf
    den Rappen (Ziffer 383) – gleich hoch als Vorsteuer (Ziffer 405). ◄◄◄"""
    return tax_on(D(net_chf), D(rate), HOME_CURRENCY)


#: ►► **Was eine Position einer Lieferantenrechnung ist** (``voucher_lines.kind``): Ware (Material für den
#: Auftrag) · Kosten (alles andere – Fremdarbeit, Miete, Versicherung …) · Bezugskosten (E6-2). An der
#: Gesellschaft nur Kosten. ◄◄
COST = "cost"
#: E6-2: **Bezugskosten** – Fracht, Zoll, Transportversicherung; nur am Auftrag, sie gehen in den Einstand der Ware.
LANDED = "landed"
BILL_KINDS: dict[str, str] = {GOODS: "Ware", COST: "Kosten", LANDED: "Bezugskosten"}

#: Ab wann eine gedruckte Steuer als «weicht ab» gilt (über der Toleranz, L9).
PRINTED_TOLERANCE = TOLERANCE


def purchase_rate(code: str, day: date) -> Decimal:
    """►► **Der Satz eines Einkaufscodes am Tag** – «Ohne MWST» 0, Bezug- und Einfuhrsteuer der Normalsatz (D12,
    D13 – nur Auskunft, die Zeile trägt die Steuer nicht bzw. ganz), sonst der Satz des Verkaufs (``rate_of``). ◄◄"""
    if code == NONE:
        return D("0.00")
    if code in (ACQUISITION, IMPORT):
        return rate_of(_NORMAL, day)
    return rate_of(code, day)


def purchase_choices(supplier_country: Optional[str], kind: str = COST) -> tuple[str, ...]:
    """►► **Welche Codes an einer Position des Lieferanten wählbar sind** (L6) – entscheidet **sein** Sitz und die
    Art: im Inland normal · reduced · lodging · none; im Ausland Ware nur none (die Einfuhrsteuer kommt mit der
    Veranlagungsverfügung), Kosten zuerst die Bezugsteuer, Bezugskosten zuerst none (die Fracht über die Grenze ist
    befreit, MWSTG Art. 23 Abs. 2 Ziff. 5 und 45a). Die Einfuhrsteuer ist nie wählbar – sie ist die Einfuhr (``import_rows``). ◄◄"""
    if vp.inland(supplier_country):
        return (*DOMESTIC_WORDS, NONE)
    if kind == GOODS:
        return (NONE,)
    return (NONE, ACQUISITION) if kind == LANDED else (ACQUISITION, NONE)


def purchase_code_problem(code: Any, choices: Iterable[str]) -> Optional[str]:
    """Warum dieser Code an der Position nicht geht – oder ``None``."""
    allowed = tuple(choices)
    if code not in PURCHASE_CODES:
        return f"«{code}» ist kein Steuercode einer Lieferantenrechnung. Möglich: {either(PURCHASE_CODES)}."
    if code in allowed:
        return None
    possible = either([PURCHASE_CODES[c] for c in allowed])
    if code == IMPORT:
        return (f"Die Einfuhrsteuer bucht «Einfuhr buchen» aus der Veranlagungsverfügung – nie als Position "
                f"(möglich: {possible}).")
    if code == ACQUISITION:
        return (f"Bezugsteuer gilt für eine Leistung eines Lieferanten im Ausland – nicht für Ware (sie kommt über "
                f"die Einfuhr) und nicht im Inland (möglich: {possible}).")
    return (f"«{PURCHASE_CODES[code]}» steht auf der Rechnung dieses Lieferanten nicht – ein Lieferant im "
            f"Ausland stellt keine Schweizer MWST, ausser er hat eine Schweizer MWST-Nummer (CHE-…), dann diese an der "
            f"Firma eintragen (möglich: {possible}).")


def bill_line_problem(line: dict[str, Any], *, at_order: bool, supplier_country: Optional[str]
                      ) -> Optional[tuple[str, str]]:
    """►► **Was an einer Position einer Lieferantenrechnung nicht passt** – (Feld, Satz) oder ``None`` (L7): Art
    Ware, Kosten oder Bezugskosten (an der Gesellschaft nur Kosten), ein Text, Menge ≠ 0, eine Einheit der Liste,
    ein Code des Einkaufs, wählbar nach Sitz des Lieferanten und Art (``purchase_choices``). Der Preis netto darf
    negativ sein (Rabatt, Gutschrift des Lieferanten). ◄◄"""
    kind = line.get("kind")
    if kind not in BILL_KINDS:
        return "kind", f"«{kind}» ist keine Art einer Position. Möglich: {either(BILL_KINDS.values())}."
    if not at_order and kind != COST:
        return "kind", ("An der Gesellschaft ist jede Position «Kosten» – Ware und Bezugskosten gehören an einen "
                        "Auftrag.")
    if not str(line.get("text") or "").strip():
        return "text", "Was ist es? Eine Position braucht ihren Text, wie auf der Rechnung."
    if D(str(line.get("quantity"))) == 0:
        return "quantity", "Eine Menge von 0 ist keine Position."
    why = unit_problem(line.get("unit"))
    if why:
        return "unit", why
    why = purchase_code_problem(line.get("tax_code"), purchase_choices(supplier_country, kind))
    if why:
        return "tax_code", why
    return None


def assert_bill_line(line: dict[str, Any], *, at_order: bool, supplier_country: Optional[str],
                     at: str = "") -> None:
    """Dieselbe Regel als Tor – am Feld ``<at><Feld>`` (``lines.0.tax_code``)."""
    found = bill_line_problem(line, at_order=at_order, supplier_country=supplier_country)
    if found:
        raise Invalid(found[1], field=f"{at}{found[0]}")


def printed_tax_hint(word: str, printed: Decimal, computed: Decimal, currency: str) -> Optional[str]:
    """►► **Weicht die gedruckte Steuer ab?** (L9) – erst über der Toleranz (0.05) ein Hinweis, gebucht wird wie
    gedruckt (die Vorsteuer ist, was auf der Rechnung steht). ◄◄"""
    diff = D(printed) - D(computed)
    if abs(diff) <= PRINTED_TOLERANCE:
        return None
    return (f"MWST {word}: gedruckt {cur.shown(D(printed), currency)}, gerechnet {cur.shown(D(computed), currency)} "
            f"– weicht um {cur.shown(abs(diff), currency)} ab.")


def bill_rows(lines: list[dict[str, Any]], taxes: list[dict[str, Any]], currency: str, day: date
              ) -> tuple[list[dict[str, str]], list[str]]:
    """►►► **Die Zeilen je Satz einer Lieferantenrechnung – wie gedruckt** (L8, L9). ◄◄◄

    Netto je Code = Σ Menge × Preis der Positionen; die Steuer je Code ist die gedruckte (``taxes``: ``code``,
    ``tax``), sonst gerechnet (``tax_on``). «Ohne MWST» und die Bezugsteuer haben keine Steuer (sonst abgewiesen
    am Feld ``taxes.<i>.tax``; die Bezugsteuer trägt den Normalsatz als Auskunft, ``acquisition_tax``); eine Steuer zu einem Code ohne Position am Feld ``taxes.<i>.code``. Zurück die Zeilen
    wie ``split`` (Text) und die Hinweise (``printed_tax_hint``)."""
    nets: dict[str, Decimal] = {}
    for ln in lines:
        code = ln["tax_code"]
        nets[code] = nets.get(code, D(0)) + line_net(D(str(ln["quantity"])), D(str(ln["price"])), currency)
    printed: dict[str, Decimal] = {}
    for i, t in enumerate(taxes):
        code, tax = t.get("code"), D(str(t.get("tax")))
        if code not in nets:
            raise Invalid(f"Zu «{PURCHASE_CODES.get(code, code)}» gibt es keine Position.", field=f"taxes.{i}.code")
        if code in printed:
            raise Invalid(f"Die MWST zu «{PURCHASE_CODES[code]}» steht schon da – je Satz eine Zeile, wie gedruckt.",
                          field=f"taxes.{i}.code")
        if code == NONE and tax != 0:
            raise Invalid("Ohne MWST hat keine Steuer – sonst ist es ein anderer Satz.", field=f"taxes.{i}.tax")
        if code == ACQUISITION and tax != 0:
            raise Invalid("Die Bezugsteuer steht nicht auf der Rechnung – das ERP leitet sie ab (Netto in Franken × "
                          "Satz); hier nur 0.", field=f"taxes.{i}.tax")
        if tax != cur.round_to(tax, currency):
            raise Invalid(f"«{tax}» hat mehr Nachkommastellen, als {currency} kennt.", field=f"taxes.{i}.tax")
        printed[code] = tax
    rows, hints = [], []
    order = list(PURCHASE_CODES)
    for code, net in sorted(nets.items(), key=lambda x: order.index(x[0])):
        rate = purchase_rate(code, day)
        computed = D(0) if code in UNTAXED else tax_on(net, rate, currency)
        tax = printed.get(code, computed)
        if net == 0 and tax == 0:
            continue
        hint = printed_tax_hint(f"{PURCHASE_CODES[code]} {rate:.1f} %", tax, computed, currency) \
            if code in printed else None
        if hint:
            hints.append(hint)
        rows.append({"code": code, "rate": f"{rate:.2f}", "word": PURCHASE_CODES[code], "note": None,
                     "net": cur.money(net, currency), "tax": cur.money(tax, currency),
                     "gross": cur.money(net + tax, currency)})
    return sorted(rows, key=lambda r: (-D(r["rate"]), order.index(r["code"]))), hints


#: Die Tage bis zur Fälligkeit, wenn der Lieferant keine nennt (L12).
BILL_DUE_DAYS = 30

#: ►► **Der Stand einer Lieferantenrechnung bzw. eines Lieferanten** (E6-1, das Etikett im Teil «Ausgaben») –
#: Schlüssel → Wort; generiert nach ``lib/vocab.EXPENSE_STATES``. ◄◄
EXPENSE_STATES: dict[str, str] = {"due": "fällig", "open": "offen", "paid": "bezahlt", "overpaid": "überzahlt",
                                  "credit": "Gutschrift"}


def expense_state(*, gross: Decimal, open_: Decimal, due_on: Optional[date], today: date) -> str:
    """►► **Der Stand einer Lieferantenrechnung** – EINE Regel: eine Gutschrift des Lieferanten (Summe unter 0) ·
    bezahlt (offen höchstens die Toleranz) · fällig (die Fälligkeit ist vorbei) · offen. ◄◄"""
    if D(gross) < 0:
        return "credit"
    if D(open_) <= TOLERANCE:
        return "paid"
    if due_on is not None and today > due_on:
        return "due"
    return "open"


# ---------------------------------------------------------------------------
# E6-2 «Einfuhr, Bezugsteuer, Einstand» (Bau-Soll ``e5b-e6-ausland-ausgaben.md`` §4, L12–L14, D12–D14)
# ---------------------------------------------------------------------------

def import_problem(tax: Optional[Decimal]) -> Optional[str]:
    """►► **Warum das keine Einfuhrsteuer ist** – oder ``None`` (L12): ein Betrag in Franken über 0, auf den Rappen,
    wie auf der Veranlagungsverfügung. ◄◄"""
    if tax is None:
        return "Die Einfuhrsteuer fehlt – der Betrag «Mehrwertsteuer» auf der Veranlagungsverfügung, in Franken."
    if D(tax) <= 0:
        return ("Die Einfuhrsteuer ist grösser als 0 – eine Verfügung ohne Steuer bucht man nicht, und eine falsch "
                "gebuchte Einfuhr wird gegengebucht, nie mit Minus erfasst.")
    if D(tax) != cur.round_to(D(tax), HOME_CURRENCY):
        return f"«{tax}» hat mehr als zwei Nachkommastellen – die Verfügung nennt Franken und Rappen."
    return None


def assert_import(tax: Optional[Decimal]) -> Decimal:
    """Dieselbe Regel als Tor, am Feld ``tax``."""
    why = import_problem(tax)
    if why:
        raise Invalid(why, field="tax")
    return D(tax)


def import_rows(tax: Decimal, day: date) -> list[dict[str, str]]:
    """►►► **Die eine Zeile der Einfuhr** (D12): Code ``import``, Netto 0.00, Steuer = Betrag der Verfügung, Satz =
    Normalsatz am Tag (nur Auskunft – die Bemessungsgrundlage steht auf dem Dokument). Immer in Franken. ◄◄◄"""
    amount = cur.money(assert_import(tax), HOME_CURRENCY)
    return [{"code": IMPORT, "rate": f"{purchase_rate(IMPORT, day):.2f}", "word": PURCHASE_CODES[IMPORT],
             "note": None, "net": "0.00", "tax": amount, "gross": amount}]


#: Was eine Einstand-Zeile ohne Ware sagt (L14).
LANDED_WITHOUT_GOODS = "Bezugskosten ohne Ware – sie gehen in keinen Einstand."


def spread(amount: Decimal, weights: list[Decimal]) -> list[Decimal]:
    """►► **Einen Franken-Betrag nach Gewichten verteilen** – auf den Rappen, der Rest an das grösste Gewicht, bei
    Gleichstand an das erste: Σ Teile = Betrag. Ein Gewicht ≤ 0 trägt nichts; trägt keines etwas, geht alles ans erste. ◄◄"""
    amount, weights = D(amount), [max(D(w), D(0)) for w in weights]
    total = sum(weights, D(0))
    if total == 0:
        return [amount if i == 0 else D(0) for i in range(len(weights))]
    shares = [cur.round_to(amount * w / total, HOME_CURRENCY) for w in weights]
    top = max(range(len(weights)), key=lambda i: (weights[i], -i))
    shares[top] += amount - sum(shares, D(0))
    return shares


def landed(goods: list[Decimal], costs: Decimal) -> list[Decimal]:
    """►►► **Der Einstand je Ware in Franken – rein** (L14, D14): je Ware ihr Netto in Franken plus ihr Anteil an den
    Bezugskosten (``costs``, Netto in Franken), verteilt **nach Wert**, auf den Rappen gerundet; der Rest geht an
    die grösste Ware, bei Gleichstand an die erste – Σ Einstand = Σ Ware + Bezugskosten, kein Rappen geht verloren
    (I37). Eine Ware mit Wert ≤ 0 (Rabatt) trägt keinen Anteil; hat keine Ware einen Wert, trägt die erste alles.
    Ohne Ware: leer. ◄◄◄"""
    if not goods:
        return []
    values = [D(g) for g in goods]
    return [cur.round_to(v + s, HOME_CURRENCY) for v, s in zip(values, spread(costs, values))]


def acquisition_words(net_chf: Decimal, rate: Decimal) -> str:
    """►► **Die Bezugsteuer als Satz** (Abnahme E6-2): «Bezugsteuer 8.1 % CHF 178.20, gleich hoch als Vorsteuer» –
    abgeleitet aus dem Netto in Franken (``acquisition_tax``). ◄◄"""
    return (f"Bezugsteuer {D(rate):.1f} % {HOME_CURRENCY} {cur.shown(acquisition_tax(net_chf, rate), HOME_CURRENCY)}, "
            f"gleich hoch als Vorsteuer")
