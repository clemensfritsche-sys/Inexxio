"""►►► **Der Jahresabschluss – rein, ohne Datenbank** (Buchhaltung 4). ◄◄◄
(Soll ``docs/history/2026-12-22-buchhaltung-4.md``, Zahlenbeispiel in ``tests/test_jahresabschluss_rechnen``)

Was erst am Jahresende feststeht – Lager, angefangene Arbeiten, Ferien, Rechnungen über Neujahr, Steuern –, sagt der Mensch Punkt
für Punkt (``ITEMS``); welche Konten das berührt, steht hier. **Diese Buchungen sind eine eigene Schicht neben den Monaten**: sie
stehen im Dezember, ihre Rückbuchung im Januar, und beide kommen nie in die Kette der festgeschriebenen Monate. Darum lässt sich
2027 im Frühling 2028 abschliessen, obwohl der Januar schon festgeschrieben ist.

* **Ein Stand** (``stand``) bleibt stehen: gebucht wird nur der Unterschied zu dem, was schon auf dem Konto steht.
* **Eine Abgrenzung** (``back``) geht am 1. Januar zurück – die Rechnung des neuen Jahres hebt sie auf.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Mapping, Optional, Sequence

from . import accounts as ac
from . import ledger as lg

ZERO, CENT = Decimal(0), Decimal("0.01")


@dataclass(frozen=True)
class Item:
    """Ein Punkt der Liste: Wort, ein Satz dazu, das Konto, dessen Stand er setzt, und das Gegenkonto."""

    word: str
    text: str
    #: Dieses Konto trägt danach den genannten Betrag (``sign`` = +1 im Soll, −1 im Haben).
    account: int = 0
    sign: int = 1
    against: int = 0


STOCK, WIP, CUTOFF, HOLIDAY, SOCIAL, WARRANTY, DOUBTFUL, RATE, FREE, TAX = (
    "stock", "wip", "cutoff", "holiday", "social", "warranty", "doubtful", "rate", "free", "tax")

#: ►►► **Die Punkte, in der Reihenfolge der Liste.** ◄◄◄ ``cutoff`` und ``free`` tragen Zeilen (``ROWS``); die Steuer ist zuletzt.
ITEMS: dict[str, Item] = {
    STOCK: Item("Lager", "Gekauftes Material, das am Jahresende noch da ist, zum Einkaufspreis. Ist etwas "
                         "weniger wert, mit «Ändern» tiefer ansetzen.", ac.STOCK, 1, ac.GOODS),
    WIP: Item("Angefangene Aufträge", "Was in Aufträgen steckt, die noch nicht abgerechnet sind, und in selbst gemachten Teilen am "
                                      "Lager: Material, Fremdarbeit und Stunden, ohne Gewinn. Kostet einer bis zum "
                                      "Schluss mehr, als er einbringt, gehört dieser Verlust unter «Garantie und Verluste».", ac.WIP, 1, ac.WIP_CHANGE),
    CUTOFF: Item("Rechnungen über Neujahr", "Was ins alte Jahr gehört, aber erst im neuen kommt, und umgekehrt."),
    HOLIDAY: Item("Ferien und Überstunden", "So viel schuldet die Firma an Ferien und Stunden, die noch niemand bezogen hat. Überstunden, die "
                                              "ausbezahlt werden, kosten 125 %: dann mit «Ändern» höher ansetzen.",
                  ac.ACCRUED, -1, ac.WAGE),
    SOCIAL: Item("Sozialversicherungen", "Was AHV, Unfall, Pensionskasse und Familienkasse laut Schlussabrechnung noch zugut haben. "
                                         "Bekommt die Firma Geld zurück: mit Minus.",
                 ac.SOCIAL, -1, ac.WAGE_SOCIAL),
    WARRANTY: Item("Garantie und Verluste", "Was offene Garantiefälle und Aufträge mit Verlust voraussichtlich noch kosten. Ohne "
                                            "Fall: 0.", ac.PROVISION, -1, ac.RISK),
    DOUBTFUL: Item("Unsichere Kunden", "Was von offenen Rechnungen wohl nicht mehr kommt, ohne MWST. Ohne Zweifel: 0.",
                   ac.DOUBTFUL, -1, ac.LOST),
    RATE: Item("EUR-Kurs am 31. Dezember", "Mit diesem Kurs stehen Bank und offene Rechnungen in EUR im Abschluss."),
    FREE: Item("Vom Treuhänder", "Was der Treuhänder sonst noch bucht. Ohne: nichts tun."),
    TAX: Item("Steuern", "Gewinn- und Kapitalsteuer für dieses Jahr, geschätzt.", 0, 0, 0),
}
#: Ohne Entscheid zu diesen Punkten gibt es keine Jahresrechnung (``rate`` nur mit EUR; «Vom Treuhänder» ist freiwillig).
NEEDED = tuple(k for k in ITEMS if k not in (FREE, RATE))


@dataclass(frozen=True)
class Row:
    """Eine Art Zeile über Neujahr – alle gehen am 1. Januar zurück."""

    word: str
    text: str


LATE, PREPAID, UNBILLED, AHEAD = "late", "prepaid", "unbilled", "ahead"
ROWS: dict[str, Row] = {
    LATE: Row("Kosten im alten Jahr, Rechnung kommt im neuen", "Strom Dezember, Treuhand für den Abschluss, Ware da ohne Rechnung"),
    PREPAID: Row("Schon bezahlt, gilt fürs neue Jahr", "Versicherung oder Miete, die ins neue Jahr reicht"),
    UNBILLED: Row("Arbeit geliefert, noch nicht verrechnet", "Im Dezember fertig, die Rechnung geht im Januar hinaus"),
    AHEAD: Row("Schon verrechnet, gilt fürs neue Jahr", "Miete für Januar, Garantieverlängerung"),
}

#: ►► **Die Steuer aus dem Gewinn** – Kanton St. Gallen, Stand 2026: Bund 8.5 % (DBG 68) und einfache Steuer 2.8 % × 292 %, auf dem
#: Gewinn **nach** Steuern. Ein Vorschlag; massgebend ist die Veranlagung. ◄◄
TAX_RATE: dict[str, Decimal] = {"SG": Decimal("0.16676")}


def end_of(year: int) -> date:
    return date(year, 12, 31)


@dataclass(frozen=True)
class Entry:
    """Ein Entscheid, wie er gespeichert ist: zu welchem Punkt oder welcher Zeile, wie viel."""

    id: int
    item: str
    amount: Decimal
    debit: int = 0
    credit: int = 0
    back: bool = False
    #: ``unbilled``: so viel davon war schon als Anzahlung verrechnet · ``rate``: der Kurs.
    extra: Decimal = ZERO


@dataclass
class Before:
    """Was vor den Entscheiden dasteht: die Salden Ende Dezember, der letzte Stand der Ferien, und je Konto, was in EUR offen ist
    (Betrag in EUR, Franken im Buch)."""

    saldo: Mapping[int, Decimal]
    holiday: Decimal = ZERO
    foreign: Mapping[int, tuple[Decimal, Decimal]] = field(default_factory=dict)


def row_moves(e: Entry) -> lg.Moves:
    """Eine Zeile über Neujahr oder eine freie Buchung."""
    if e.item == LATE:
        return [(e.debit, e.amount), (ac.ACCRUED, -e.amount)]
    if e.item == PREPAID:
        return [(ac.AHEAD, e.amount), (e.credit, -e.amount)]
    if e.item == UNBILLED:
        return [(ac.AHEAD, e.amount - e.extra), (ac.DEPOSITS, e.extra), (ac.SALES, -e.amount)]
    if e.item == AHEAD:
        return [(ac.SALES, e.amount), (ac.ACCRUED, -e.amount)]
    return [(e.debit, e.amount), (e.credit, -e.amount)]


def moves_of(e: Entry, b: Before) -> lg.Moves:
    """►►► **Was ein Entscheid bucht** – im Dezember des Jahres. ◄◄◄"""
    if e.item in ROWS or e.item == FREE:
        return row_moves(e)
    if e.item == TAX:
        return [(ac.INCOME_TAX, e.amount), (ac.TAX_DUE, -e.amount)]
    if e.item == RATE:
        out: lg.Moves = []
        for account, (foreign, chf) in b.foreign.items():
            left = (foreign * e.extra).quantize(CENT, ROUND_HALF_UP) - chf
            out += [(account, left), (ac.RATES, -left)]
        return out
    it = ITEMS.get(e.item)
    if it is None or not it.account:                     # «geprüft» ohne Betrag, Angaben zum Anhang
        return []
    has = b.holiday if e.item == HOLIDAY else it.sign * b.saldo.get(it.account, ZERO)
    left = it.sign * (e.amount - has)
    if e.item != HOLIDAY:
        return [(it.account, left), (it.against, -left)]
    # Ferien kosten Lohn und Sozialversicherungen – im Verhältnis, in dem sie im Jahr standen.
    weights = [(a, max(b.saldo.get(a, ZERO), ZERO)) for a in (ac.WAGE, ac.WAGE_SOCIAL)]
    return [(it.account, left), *lg.spread(-left, weights)]


def goes_back(e: Entry) -> bool:
    return e.item in ROWS or e.item == RATE or e.back


def layer(year: int, entries: Sequence[Entry], b: Before) -> list[lg.Posting]:
    """►►► **Die Schicht eines Jahres**: jeder Entscheid im Dezember, jede Abgrenzung am 1. Januar zurück. ◄◄◄"""
    out: list[lg.Posting] = []
    for e in entries:
        moves = moves_of(e, b)
        out += lg.merged(f"y{e.id}", date(year, 12, 1), moves)
        if goes_back(e):
            out += lg.merged(f"y{e.id}:b", date(year + 1, 1, 1), lg.negated(moves))
    return out


def tax_of(profit: Decimal, lost: Decimal, canton: Optional[str]) -> Optional[Decimal]:
    """Die geschätzte Steuer aus dem Gewinn **vor** Steuern, nach Abzug alter Verluste – ``None``, wo kein Satz bekannt ist."""
    if profit - lost <= 0:
        return ZERO
    rate = TAX_RATE.get(canton or "")
    return None if rate is None else ((profit - lost) * rate / (1 + rate)).quantize(CENT, ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# Eigenkapital
# ---------------------------------------------------------------------------

def capital_limit(saldo: Mapping[int, Decimal]) -> Decimal:
    """►► **Unter diesem Eigenkapital ist es ein Kapitalverlust** (OR 725a): die Hälfte von Stammkapital, nicht rückzahlbarer
    Kapitalreserve (höchstens die Hälfte des Stammkapitals) und Gewinnreserve. ◄◄"""
    capital, paid_in, kept = (-saldo.get(a, ZERO) for a in (ac.CAPITAL, ac.PAID_IN_RESERVE, ac.RESERVE))
    return (capital + min(max(paid_in, ZERO), capital / 2) + max(kept, ZERO)) / 2


def reserve_of(profit: Decimal, saldo: Mapping[int, Decimal]) -> Decimal:
    """►► **5 % des Gewinns in die Reserve** (OR 672), zuerst wird ein alter Verlust getilgt – bis die Reserven die Hälfte des
    Stammkapitals erreichen. ◄◄ ``saldo``: die Bilanz mit dem Vortrag der Vorjahre auf 305."""
    lost = max(saldo.get(ac.CARRIED, ZERO), ZERO)
    room = -saldo.get(ac.CAPITAL, ZERO) / 2 + saldo.get(ac.PAID_IN_RESERVE, ZERO) + saldo.get(ac.RESERVE, ZERO)
    due = (max(profit - lost, ZERO) * Decimal("0.05")).quantize(CENT, ROUND_HALF_UP)
    return max(min(due, room), ZERO)


# ---------------------------------------------------------------------------
# Bilanz und Erfolgsrechnung nach OR 959a, 959b
# ---------------------------------------------------------------------------

#: Die Zeilen der Bilanz: Abschnitt → (Wort, Konten).
CURRENT, FIXED, SHORT, LONG, OWN = "Umlaufvermögen", "Anlagevermögen", "Kurzfristiges Fremdkapital", "Langfristiges Fremdkapital", "Eigenkapital"
_OTHER_CLAIMS, _OTHER_DEBTS = "Übrige kurzfristige Forderungen", "Übrige kurzfristige Verbindlichkeiten"
_INTEREST, _LONG_OTHER = "Kurzfristige verzinsliche Verbindlichkeiten", "Übrige langfristige Verbindlichkeiten"
BALANCE: dict[str, dict[str, tuple[int, ...]]] = {
    CURRENT: {"Flüssige Mittel": (101, 102, 103, 105), "Forderungen aus Lieferungen und Leistungen": (111, 119),
              _OTHER_CLAIMS: (112, 121, 122, 125, 190), "Vorräte und angefangene Arbeiten": (131, 132),
              "Aktive Rechnungsabgrenzung": (141,)},
    FIXED: {"Finanzanlagen": (151,), "Sachanlagen": (161,), "Immaterielle Werte": (171,)},
    SHORT: {"Verbindlichkeiten aus Lieferungen und Leistungen": (201, 202), _INTEREST: (),
            _OTHER_DEBTS: (216, 221, 222, 223, 224, 225, 226, 227, 229), "Passive Rechnungsabgrenzung": (231,)},
    LONG: {"Langfristige verzinsliche Verbindlichkeiten": (241, 243), _LONG_OTHER: (242,), "Rückstellungen": (251,)},
    OWN: {"Stammkapital": (301,), "Gesetzliche Kapitalreserve": (302,), "Gesetzliche Gewinnreserve": (303,),
          "Gewinnvortrag oder Verlustvortrag": (305,), "Jahresgewinn oder Jahresverlust": ()},
}
#: Diese Schulden teilt die Bilanz: was innert zwölf Monaten fällig ist, steht kurzfristig – in dieser Zeile.
SPLIT: dict[int, str] = {241: _INTEREST, 243: _INTEREST, 242: _OTHER_DEBTS}
RESULT: tuple[tuple[str, tuple[int, ...]], ...] = (
    ("Nettoerlöse aus Lieferungen und Leistungen", (401, 403, 408, 409)), ("Bestandesänderungen angefangene Arbeiten", (411,)),
    ("Materialaufwand", (501, 502)), ("Personalaufwand", (601, 602, 603, 609)),
    ("Übriger betrieblicher Aufwand", (701, 702, 703, 704, 705, 706, 707, 708, 709)), ("Abschreibungen", (801,)),
    ("Finanzaufwand", (821, 822)), ("Finanzertrag", (823,)), ("Betriebsfremder Aufwand und Ertrag", (831,)),
    ("Einmaliger und periodenfremder Aufwand und Ertrag", (841,)), ("Direkte Steuern", (901,)))
_PLACE = {a: (part, word) for part, rows in BALANCE.items() for word, accounts in rows.items() for a in accounts}
assert set(_PLACE) | {a for _, accounts in RESULT for a in accounts} == set(ac.ACCOUNTS), "Jedes Konto steht im Abschluss."

Statement = dict[str, dict[str, Decimal]]


def balance_sheet(saldo: Mapping[int, Decimal], profit: Decimal, short: Mapping[int, Decimal],
                  turned: Optional[Mapping[int, Decimal]] = None) -> Statement:
    """►►► **Die Bilanz**: je Abschnitt seine Zeilen, jede mit dem Vorzeichen ihrer Seite. ◄◄◄ Ein Konto, das auf die andere Seite
    kippt (ein Guthaben bei der AHV, ein überzogenes Konto), steht dort; ``short``: von einem Darlehen, was innert zwölf Monaten
    fällig ist; ``turned``: was in 111 Kunden gehört und in 201 Lieferanten schulden – verrechnet wird das nicht (OR 958c)."""
    out: Statement = {part: {word: ZERO for word in rows} for part, rows in BALANCE.items()}
    for account, chf in saldo.items():
        part, word = _PLACE.get(account, ("", ""))
        if not part:
            continue
        if part in (CURRENT, FIXED):
            if chf < 0 and account not in (ac.DOUBTFUL, ac.STOCK, ac.WIP, ac.FIXED):
                out[SHORT][_INTEREST if account in (ac.BANK, ac.BANK_EUR) else _OTHER_DEBTS] -= chf
            else:
                out[part][word] += chf
        elif part == OWN:
            out[part][word] -= chf
        elif chf > 0:
            out[CURRENT][_OTHER_CLAIMS] += chf
        else:
            now = min(max(short.get(account, ZERO), ZERO), -chf) if account in SPLIT else ZERO
            out[part][word] += -chf - now
            if now:
                out[SHORT][SPLIT[account]] += now
    for account, chf in (turned or {}).items():
        part, word = _PLACE[account]
        out[part][word] += chf
        out[SHORT if part == CURRENT else CURRENT][_OTHER_DEBTS if part == CURRENT else _OTHER_CLAIMS] += chf
    out[OWN]["Jahresgewinn oder Jahresverlust"] = profit
    return out


def income_statement(year: Mapping[int, Decimal]) -> dict[str, Decimal]:
    """Die Erfolgsrechnung (Gesamtkostenverfahren): Ertrag mit Plus, Aufwand mit Minus."""
    out = {word: -sum((year.get(a, ZERO) for a in accounts), ZERO) for word, accounts in RESULT}
    gain = max(-year.get(ac.RATES, ZERO), ZERO)          # ein Kursgewinn ist ein Ertrag, kein Aufwand mit Plus
    return {**out, "Finanzaufwand": out["Finanzaufwand"] - gain, "Finanzertrag": out["Finanzertrag"] + gain}


# ---------------------------------------------------------------------------
# Der Anhang (OR 959c)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Question:
    """Eine Frage mit Ja oder Nein; bei Ja gehört ein Satz dazu, der im Anhang steht."""

    ask: str
    word: str


QUESTIONS: dict[str, Question] = {
    "leasing": Question("Läuft ein Leasing oder Mietvertrag noch länger als zwölf Monate?", "Langfristige Leasing- und Mietverträge"),
    "pledged": Question("Ist etwas verpfändet oder unter Eigentumsvorbehalt gekauft?", "Verpfändete Aktiven und Eigentumsvorbehalt"),
    "liable": Question("Haftet die Firma für Schulden anderer (Bürgschaft)?", "Sicherheiten für Schulden Dritter"),
    "dispute": Question("Gibt es Streit oder Forderungen gegen die Firma, die noch in keiner Zahl stehen?", "Eventualverbindlichkeiten"),
    "shares": Question("Besitzt die Firma Anteile an anderen Firmen oder eigene Stammanteile?", "Beteiligungen und eigene Anteile"),
    "pension": Question("Schuldet die Firma der Pensionskasse am Jahresende etwas? Wenn ja, wie viel?",
                        "Verbindlichkeiten gegenüber Vorsorgeeinrichtungen"),
    "special": Question("Gab es etwas Einmaliges oder aus Vorjahren?", "Einmaliges und Periodenfremdes"),
    "reserves": Question("Wurden stille Reserven aufgelöst (sagt der Treuhänder)?", "Aufgelöste stille Reserven"),
    "after": Question("Ist seit dem Jahresende etwas Wichtiges geschehen?", "Wesentliche Ereignisse nach dem Bilanzstichtag"),
    "doubt": Question("Ist unsicher, ob es die Firma in zwölf Monaten noch gibt?", "Unsicherheit über die Fortführung der Firma"),
}
#: Vollzeitstellen im Jahresdurchschnitt (OR 959c Abs. 2 Ziff. 2).
STAFF: dict[str, str] = {"10": "nicht über 10", "50": "über 10, nicht über 50", "250": "über 50, nicht über 250"}
#: Die angewandten Grundsätze (OR 959c Abs. 1 Ziff. 1) – fester Text, wie das ERP rechnet.
PRINCIPLES: tuple[str, ...] = (
    "Die Jahresrechnung folgt dem Schweizerischen Obligationenrecht (Art. 957 bis 962).",
    "Lager: zu Einkaufspreisen mit Bezugskosten, höchstens zum Nettoveräusserungswert.",
    "Angefangene Arbeiten und selbst Gemachtes: Material, Fremdarbeit und Stunden zu Herstellkosten, ohne Gewinn, höchstens zum "
    "Verkaufspreis. Erwartete Verluste sind zurückgestellt.",
    "Sachanlagen: linear und direkt abgeschrieben. Goodwill: linear über fünf Jahre.",
    "Fremdwährung: Bankguthaben und offene Rechnungen zum Kurs des Bilanzstichtags.",
)


def digest(*parts: Any) -> str:
    """Die Prüfsumme über alles, worauf eine Jahresrechnung steht."""
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()
