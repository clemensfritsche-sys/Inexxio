"""►►► **Der Kontenplan und die Übersetzung – feste Tabellen im Code** (Buchhaltung 3a). ◄◄◄
(Soll ``docs/konzept/buchhaltung-start.md`` §3)

Eigene dreistellige Nummern, eigene Namen, Reihenfolge aus dem Gesetz (OR 959a, 959b). Es gibt keine Maske zum Pflegen: wer
etwas ändert, ändert den Code – dann stimmt die Prüfsumme (``domain/ledger_plan.checksum``) nicht mehr, und
der nächste Monat wird nach dem neuen Plan festgeschrieben. Festgeschriebenes bleibt, wie es war.

Der Mensch wählt sonst nie ein Konto. **Eine Ausnahme ist die Umbuchung** (``HAND``): zwischen zwei Konten, an denen keine
Kontrolle hängt – Bank, offene Posten und MWST nie.

Ein unbekannter Steuercode, Weg, eine neue Kostenart oder Lohnart **hält an** (``of``), nie still auf «Übriges».
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from . import bank_words as bw
from . import money as m
from .errors import Conflict

ASSETS, DEBTS, EQUITY, PROFIT = "assets", "debts", "equity", "profit"


@dataclass(frozen=True)
class Group:
    """Eine Zeile auf dem Bildschirm: einfaches Wort, Seite, Zeile im Gesetz."""

    word: str
    side: str
    law: str


GROUPS: dict[str, Group] = {
    "money": Group("Bank, Kasse, Karte", ASSETS, "Flüssige Mittel"),
    "customers": Group("Kunden schulden uns", ASSETS, "Forderungen aus Lieferungen und Leistungen"),
    "vat_in": Group("Vorsteuer (vom Bund zurück)", ASSETS, "Übrige kurzfristige Forderungen"),
    "claims": Group("Übrige Guthaben", ASSETS, "Übrige kurzfristige Forderungen"),
    "stock": Group("Lager und angefangene Arbeiten", ASSETS, "Vorräte"),
    "ahead": Group("Im Voraus bezahlt", ASSETS, "Aktive Rechnungsabgrenzung"),
    "kept": Group("Kautionen und Ausgeliehenes", ASSETS, "Finanzanlagen"),
    "assets": Group("Maschinen, Fahrzeuge, Einrichtung", ASSETS, "Sachanlagen"),
    "goodwill": Group("Goodwill", ASSETS, "Immaterielle Werte"),
    "suppliers": Group("Lieferanten", DEBTS, "Verbindlichkeiten aus Lieferungen und Leistungen"),
    "deposits": Group("Anzahlungen von Kunden", DEBTS, "Verbindlichkeiten aus Lieferungen und Leistungen"),
    "vat_out": Group("MWST an den Bund", DEBTS, "Übrige kurzfristige Verbindlichkeiten"),
    "social": Group("Sozialversicherungen und Quellensteuer", DEBTS, "Übrige kurzfristige Verbindlichkeiten"),
    "wages": Group("Löhne und Spesen auszuzahlen", DEBTS, "Übrige kurzfristige Verbindlichkeiten"),
    "owners": Group("Schuld an Beteiligte und privat Bezahltes", DEBTS, "Übrige Verbindlichkeiten gegenüber Beteiligten"),
    "owed": Group("Kreditkarte und übrige Schulden", DEBTS, "Übrige kurzfristige Verbindlichkeiten"),
    "loans": Group("Darlehen", DEBTS, "Verzinsliche Verbindlichkeiten"),
    "takeover": Group("Kauf des Betriebs, noch zu bezahlen", DEBTS, "Langfristige Verbindlichkeiten"),
    "taxes": Group("Gewinn- und Kapitalsteuer", DEBTS, "Übrige kurzfristige Verbindlichkeiten"),
    "later": Group("Noch nicht bezahlt, gehört ins alte Jahr", DEBTS, "Passive Rechnungsabgrenzung"),
    "risk": Group("Rückstellungen", DEBTS, "Rückstellungen"),
    "capital": Group("Stammkapital und Reserven", EQUITY, "Stammkapital und Reserven"),
    "before": Group("Gewinn oder Verlust aus Vorjahren", EQUITY, "Gewinn- oder Verlustvortrag"),
    "sales": Group("Verkauf und Arbeit", PROFIT, "Nettoerlöse"),
    "change": Group("Angefangene Arbeiten", PROFIT, "Bestandesänderungen"),
    "material": Group("Material und Arbeiten Dritter", PROFIT, "Materialaufwand"),
    "staff": Group("Löhne und Sozialversicherungen", PROFIT, "Personalaufwand"),
    "running": Group("Betrieb", PROFIT, "Übriger betrieblicher Aufwand"),
    "wear": Group("Abschreibungen", PROFIT, "Abschreibungen"),
    "finance": Group("Zinsen, Gebühren, Kurse", PROFIT, "Finanzaufwand und Finanzertrag"),
    "special": Group("Betriebsfremd und einmalig", PROFIT, "Betriebsfremd, ausserordentlich, einmalig"),
    "income_tax": Group("Steuern auf Gewinn und Kapital", PROFIT, "Direkte Steuern"),
}


@dataclass(frozen=True)
class Account:
    """Ein Konto: wie es heisst, wozu es da ist (Hover), in welcher Zeile es steht."""

    name: str
    group: str
    hint: str = ""


BANK, BANK_EUR, CASH, CARDS, BRIDGE = 101, 102, 103, 105, 190
CUSTOMERS, SUPPLIERS, DEPOSITS, VAT_OUT, VAT = 111, 201, 202, 221, 222
VAT_ORDERS, VAT_FIRM, CLAIMS, SOCIAL, WITHHELD, PAYABLE = 121, 122, 125, 223, 224, 225
SALES, OTHER_INCOME, DISCOUNT, LOST = 401, 403, 408, 409
STOCK, WIP, AHEAD, DOUBTFUL, ACCRUED, PROVISION, TAX_DUE = 131, 132, 141, 119, 231, 251, 227
CAPITAL, PAID_IN_RESERVE, RESERVE, CARRIED = 301, 302, 303, 305
WIP_CHANGE, WAGE, WAGE_SOCIAL, RISK, INCOME_TAX = 411, 601, 602, 708, 901
GOODS, WORK, STAFF_OTHER, FIXED, WEAR, FEES, RATES, SOLD = 501, 502, 603, 161, 801, 821, 822, 841

#: ►►► **Die Konten** – Reihenfolge aus dem Gesetz. ◄◄◄
ACCOUNTS: dict[int, Account] = {
    BANK: Account("Bank CHF", "money", "Immer gleich dem Bankauszug"),
    BANK_EUR: Account("Bank EUR", "money", "Zum Monatskurs der ESTV"),
    CASH: Account("Kasse", "money", "Bargeld"),
    CARDS: Account("Kartengeld unterwegs", "money", "Mit Karte bezahlt, noch nicht auf der Bank"),
    BRIDGE: Account("Unterwegs zur Bank oder zu klären", "money",
                    "Erfasst, aber noch nicht auf dem Auszug – oder auf dem Auszug, aber noch ohne Erklärung"),
    CUSTOMERS: Account("Kunden schulden uns", "customers", "Gleich den offenen Rechnungen"),
    112: Account("Beteiligte schulden uns", "claims", "Privat bezogen"),
    DOUBTFUL: Account("Wohl nicht mehr bezahlt", "customers", "Wertberichtigung, nur im Jahresabschluss"),
    VAT_ORDERS: Account("Vorsteuer Material und Aufträge", "vat_in", "Ziffer 400"),
    VAT_FIRM: Account("Vorsteuer Betrieb und Anschaffungen", "vat_in", "Ziffer 405"),
    CLAIMS: Account("Übrige Guthaben", "claims", "Taggeld ausstehend, Vorschuss, übernommene Guthaben"),
    STOCK: Account("Lager", "stock", "Material und Waren, gezählt"),
    WIP: Account("Angefangene Arbeiten und selbst Gemachtes", "stock", "Nur im Jahresabschluss"),
    AHEAD: Account("Im Voraus bezahlt", "ahead", "Gehört ins nächste Jahr"),
    151: Account("Kautionen und Ausgeliehenes", "kept"),
    FIXED: Account("Maschinen, Fahrzeuge, Einrichtung", "assets", "Gleich der Anlagenliste"),
    171: Account("Goodwill", "goodwill", "Der Rest des Kaufpreises"),
    SUPPLIERS: Account("Lieferanten", "suppliers", "Gleich den offenen Lieferantenrechnungen"),
    DEPOSITS: Account("Anzahlungen von Kunden", "deposits", "Verrechnet oder bezahlt, die Arbeit ist noch nicht abgerechnet"),
    216: Account("Kreditkarte", "owed", "Käufe bis zur Monatsrechnung"),
    VAT_OUT: Account("Umsatzsteuer", "vat_out", "Steuer auf Verkäufen und Bezugsteuer, noch nicht abgerechnet"),
    VAT: Account("MWST-Abrechnung", "vat_out", "Freigegeben, noch nicht bezahlt"),
    SOCIAL: Account("Sozialversicherungen", "social", "AHV, Unfall, Pensionskasse, Familienkasse"),
    WITHHELD: Account("Quellensteuer", "social"),
    PAYABLE: Account("Löhne und Spesen auszuzahlen", "wages"),
    226: Account("Privat Bezahltes, noch zurückzuzahlen", "owners"),
    TAX_DUE: Account("Gewinn- und Kapitalsteuer geschuldet", "taxes"),
    229: Account("Übernommene Schulden", "takeover", "Mit dem Betrieb übernommen"),
    ACCRUED: Account("Noch nicht bezahlt, gehört ins alte Jahr", "later", "Ferien, Rechnungen, die erst im neuen Jahr kommen"),
    241: Account("Darlehen von Bank und Dritten", "loans"),
    242: Account("Restkaufpreis des Betriebs", "takeover"),
    243: Account("Darlehen von Beteiligten", "owners"),
    PROVISION: Account("Rückstellungen", "risk", "Garantie und drohende Verluste, nur im Jahresabschluss"),
    CAPITAL: Account("Stammkapital", "capital"),
    PAID_IN_RESERVE: Account("Kapitalreserve", "capital", "Zuschuss von Beteiligten"),
    RESERVE: Account("Gewinnreserve", "capital"),
    CARRIED: Account("Gewinn oder Verlust aus Vorjahren", "before"),
    SALES: Account("Verkauf und Arbeit", "sales"),
    OTHER_INCOME: Account("Übrige Erträge", "sales", "Stornogebühr, Entschädigung, behaltene Überzahlung"),
    DISCOUNT: Account("Skonto, Kulanz, Rappen", "sales"),
    LOST: Account("Verlorene Forderungen", "sales"),
    WIP_CHANGE: Account("Veränderung angefangene Arbeiten", "change", "Nur im Jahresabschluss"),
    GOODS: Account("Material, Waren, Fracht", "material"),
    WORK: Account("Arbeiten von Dritten", "material"),
    WAGE: Account("Löhne", "staff"),
    WAGE_SOCIAL: Account("Sozialversicherungen der Firma", "staff"),
    STAFF_OTHER: Account("Spesen, Kurse, übriges Personal", "staff"),
    609: Account("Taggelder von Versicherungen", "staff"),
    701: Account("Räume und Energie", "running"),
    702: Account("Unterhalt und Leasing von Maschinen", "running"),
    703: Account("Fahrzeuge", "running"),
    704: Account("Versicherungen und Gebühren", "running"),
    705: Account("Büro und Informatik", "running"),
    706: Account("Treuhand und Beratung", "running"),
    707: Account("Werbung", "running"),
    RISK: Account("Garantie und Rückstellungen", "running", "Nur im Jahresabschluss"),
    709: Account("Übriges", "running"),
    WEAR: Account("Abschreibungen", "wear", "Maschinen, Fahrzeuge, Einrichtung, Goodwill"),
    FEES: Account("Zinsen, Bank- und Kartengebühren", "finance"),
    RATES: Account("Kursdifferenzen", "finance"),
    823: Account("Zinsertrag", "finance"),
    831: Account("Betriebsfremd", "special"),
    SOLD: Account("Einmalig oder aus Vorjahren", "special", "Auch der Verkauf einer Anlage"),
    INCOME_TAX: Account("Gewinn- und Kapitalsteuer", "income_tax"),
}

#: An diesen Konten hängt eine Kontrolle (Auszug, offene Posten, MWST) – die Umbuchung lässt sie in Ruhe.
CONTROLLED = frozenset({BANK, BANK_EUR, CARDS, BRIDGE, CUSTOMERS, SUPPLIERS, DEPOSITS, VAT_ORDERS, VAT_FIRM, VAT_OUT, VAT, PAYABLE})
#: ►► **Zwischen diesen Konten darf eine Umbuchung schieben.** ◄◄
HAND: tuple[int, ...] = tuple(n for n in ACCOUNTS if n not in CONTROLLED)


def side_of(account: int) -> str:
    return GROUPS[ACCOUNTS[account].group].side


# ---------------------------------------------------------------------------
# Die Übersetzung – je Schlüssel ein Konto
# ---------------------------------------------------------------------------

#: Steuercode einer Rechnung → Ertrag.
INCOME: dict[str, int] = {code: OTHER_INCOME if code == m.DAMAGES else SALES for code in m.CODES}
#: Weg einer Zahlung → wo das Geld ist. Die Überweisung trifft ihre Bankzeile auf der Brücke (``BRIDGE``).
PAID_IN: dict[str, int] = {"bank": BRIDGE, "cash": CASH, "card": CARDS, m.ONLINE: CARDS}
PAID_OUT: dict[str, int] = {"bank": BRIDGE, "cash": CASH, "card": 216, m.PRIVATE: 226}
#: Kostenart einer Lieferantenrechnung an der Gesellschaft → Aufwand; die Sozialversicherungen gegen ihre Schuld: den Aufwand
#: hat der Lohnlauf schon gebucht (``ledger.wages``), sonst stünde er zweimal da.
COSTS: dict[str, int] = {
    "material": GOODS, "subcontract": WORK, "rent": 701, "energy": 701, "repair": 702, "leasing": 702, "vehicle": 703,
    "insurance": 704, "social": SOCIAL, "office": 705, "it": 705, "advice": 706, "marketing": 707, "staff_other": STAFF_OTHER, "asset": FIXED,
    "other": 709}
#: Art einer Position einer Lieferantenrechnung am Auftrag → Aufwand.
BILL_LINES: dict[str, int] = {m.GOODS: GOODS, m.LANDED: GOODS, m.COST: WORK}
#: Das Wort einer freien Bankbuchung → Gegenkonto.
WORDS: dict[str, int] = {
    "fee": FEES, "social": SOCIAL, "vat": VAT, "withholding": WITHHELD, "tax": 227, "cash": CASH, "credit_card": 216,
    "private_back": 226, "private_draw": 112, "capital": 301, "contribution": 302, "owner_loan": 243, "loan": 241,
    "takeover": 242, "taken_claim": CLAIMS, "taken_debt": 229, "accident": CLAIMS, "advance": CLAIMS, "benefit": 609, "deposit": 151,
    "interest": 823, "income": OTHER_INCOME}
#: Lohnart → Konto im Soll (ein Abzug: im Haben). ``None``: steht schon anderswo oder ist kein Geld.
WAGES: dict[str, int | None] = {
    **{k: 601 for k in ("wage", "thirteenth", "bonus", "back_pay", "back_pay_prior", "correction", "overtime", "no_pay",
                        "death_pay", "holiday_pay", "time_debit", "benefit_car", "benefit_back")},
    **{k: SOCIAL for k in ("allowance_child", "allowance_education", "allowance_difference", "allowance_back_pay",
                           "ded_ahv", "ded_alv", "ded_nbu", "ded_bvg")},
    "accident_allowance": CLAIMS, "advance": CLAIMS, "flat_expenses": STAFF_OTHER, "ded_qst": WITHHELD,
    "expenses": None}                                  # die Quittung bucht sich bei der Bestätigung selbst
#: Teil des Kaufs des Betriebs → Konto.
TAKEOVER: dict[str, int] = {"assets": FIXED, "goods": 131, "claims": CLAIMS, "goodwill": 171, "debts": 229}

assert set(WORDS) == set(bw.WORDS), "Jedes Wort einer freien Bankbuchung hat ein Konto."


def of(table: Mapping[str, int | None], key: object, what: str) -> int:
    """►► **Das Konto zu einem Schlüssel** – ein unbekannter hält an (D4), nie still auf «Übriges». ◄◄"""
    found = table.get(str(key))
    if found is None:
        raise Conflict(f"{what} «{key}» hat kein Konto – die Übersetzung im Kontenplan fehlt.", code="untranslated")
    return found


def discount_account(reason: str | None) -> int:
    """Skonto, Kulanz und Rundung – oder eine verlorene Forderung: das sagt der Grund («Uneinbringlich …»)."""
    return LOST if (reason or "").strip().lower().startswith("uneinbringlich") else DISCOUNT


#: Diese Zeilen folgen beim Umbuchen der anderen: sie nehmen Ertrag und Aufwand.
FOLLOWS = frozenset({WIP_CHANGE, RATES, 831, SOLD})
#: Was ins Haben gehört: Ertrag, dazu jede Schuld und das eigene Geld.
_EARNED = frozenset({SALES, OTHER_INCOME, 609, 823})


def _credit(account: int) -> bool:
    return account in _EARNED or side_of(account) in (DEBTS, EQUITY)


def hand_sides(origin: int, to: int) -> tuple[int, int]:
    """►►► **Von → Auf in (Soll, Haben)** ◄◄◄ – die EINE Stelle. Zwischen gleichen Zeilen geht der Betrag bei «Von» weg und kommt bei
    «Auf» dazu: bei Ertrag, Schuld und eigenem Geld geht er im Soll weg, sonst im Haben. Gehört nur eine der beiden ins Haben, wächst oder
    sinkt beides (Darlehen → Guthaben: beide grösser) – das zeigt die Vorschau (``ledger_view.preview_move``)."""
    both = [a for a in (origin, to) if a not in FOLLOWS]
    return (origin, to) if both and all(_credit(a) for a in both) else (to, origin)


def hand_path(debit: int, credit: int) -> tuple[int, int]:
    """Der Weg zurück: aus (Soll, Haben) wieder (Von, Auf) – so steht eine Umbuchung überall gleich da."""
    return (debit, credit) if hand_sides(debit, credit) == (debit, credit) else (credit, debit)


def hand_problem(origin: int, to: int) -> tuple[str, str] | None:
    """►► **Warum diese Umbuchung nicht geht** – (Feld, Satz) oder ``None``. ◄◄"""
    for field, nr in (("origin", origin), ("to", to)):
        if nr not in ACCOUNTS:
            return field, f"Ein Konto {nr} gibt es nicht."
        if nr in CONTROLLED:
            return field, (f"«{ACCOUNTS[nr].name}» wird nie umgebucht – es muss mit Auszug, offenen Rechnungen oder MWST "
                           f"übereinstimmen. Dort korrigiert die Buchung selbst.")
    if origin == to:
        return "to", "Von einem Konto auf dasselbe bewegt nichts."
    return None
