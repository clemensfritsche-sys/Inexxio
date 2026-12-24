"""►►► **Was eine Bankzeile ist** – die Wörter, rein, ohne Datenbank (Buchhaltung 2b). ◄◄◄
(Soll ``docs/konzept/buchhaltung-start.md`` §3.4 «Freie Buchung» und Etappe 2b)

Der Mensch wählt ein **Wort**, nie ein Konto; welches Konto dahinter steht, sagt die Übersetzung (Etappe 3a).

* **Verknüpft** (``PAYMENT`` · ``PAYROLL``): das Geld ist schon im Journal – eine Zahlung, der Lohnlauf. Nichts wird noch einmal gebucht.
* **Kartenauszahlung** und **anderes Bankkonto** (``PAYOUT`` · ``TRANSFER``): ein Geldereignis, das mehrere Zahlungen bzw. zwei
  Zeilen zusammennimmt. Die Kartengebühr ist der Unterschied und wird nie eingetippt (``fee_problem``).
* **Zurückgekommen** (``RETURNED``): die Bank schrieb eine Zahlung zurück (IBAN falsch, Konto geschlossen) – beide Zeilen zusammen;
  was die erste bezahlte, ist wieder offen.
* **Freie Buchung** (``WORDS``): alles ohne Rechnung – Stammkapital, Steuern, Bankgebühr …

Dazu die Regel des **Kaufs des Betriebs** (``takeover_problem``: die Aufteilung ergibt genau den Preis) und welcher Kontoauszug
fehlt (``missing_month``); und wie sich ein Betrag auf mehrere Rechnungen verteilt (``fill``).
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Mapping, Optional, Sequence

from ..core import clock
from . import currency as cur
from .errors import Invalid
from .money import TOLERANCE
from .words import either

#: Eine schon gebuchte Zahlung · die Zahlungsdatei der Löhne · eine Rechnung, die diese Zeile bezahlt.
PAYMENT, PAYROLL, INVOICE = "payment", "payroll", "invoice"
#: Die Auszahlung des Kartendienstes · ein Übertrag zwischen zwei eigenen Bankkonten.
PAYOUT, TRANSFER = "payout", "transfer"
#: Eine Zahlung und ihre Rückbuchung auf demselben Konto: der Betrag kam zurück, was damit bezahlt war, ist wieder offen.
RETURNED = "returned"

IN, OUT, BOTH = 1, -1, 0


@dataclass(frozen=True)
class Word:
    """Ein Wort der freien Buchung: wie es heisst, wofür es steht (Hover), in welche Richtung es geht (``IN`` Gutschrift,
    ``OUT`` Belastung) und ob es dazu einen Satz braucht (wer, was)."""

    word: str
    hint: str
    way: int = BOTH
    note: bool = False


#: ►►► **Die Wörter, in der Reihenfolge der Auswahl** (§3.4). ◄◄◄
WORDS: dict[str, Word] = {
    "fee": Word("Bankgebühr, Zins", "Kontogebühr, Sollzins, Spesen der Bank"),
    "social": Word("AHV, Unfall, Pensionskasse, Familienkasse", "Beiträge an die Sozialversicherungen und was sie zurückzahlen"),
    "vat": Word("MWST bezahlt oder erhalten", "Zahlung an die ESTV aus der MWST-Abrechnung, oder ihre Rückzahlung"),
    "withholding": Word("Quellensteuer", "Zahlung an den Kanton für die Quellensteuer der Löhne"),
    "tax": Word("Steuern an Kanton oder Bund", "Gewinn- und Kapitalsteuer, auch provisorisch"),
    "cash": Word("Bargeld (Kasse)", "Am Schalter oder Automaten bezogen oder einbezahlt"),
    "credit_card": Word("Kreditkarte bezahlt", "Die Monatsrechnung der Firmenkarte – die Käufe stehen bei den Lieferanten", OUT),
    "private_back": Word("Privat Bezahltes zurückbezahlt", "Jemand hat privat für die Firma bezahlt und bekommt es zurück", OUT, True),
    "advance": Word("Lohnvorschuss oder Lohn zurück", "Vorschuss an Mitarbeitende – im Lohn wird er mit einer Zeile «Vorschuss» wieder "
                    "abgezogen; oder Lohn, der zurückkam (Konto falsch oder geschlossen, zu viel bezahlt) und seine zweite Zahlung", BOTH, True),
    "private_draw": Word("Privat bezogen", "Geld für Privates, das der Firma geschuldet bleibt – oder dessen Rückzahlung", BOTH, True),
    "capital": Word("Stammkapital", "Das einbezahlte Kapital der GmbH", IN),
    "contribution": Word("Zuschuss", "Geld von Beteiligten, das in der Firma bleibt und nicht geschuldet ist. Darauf kann 1 % Emissionsabgabe fällig sein – ein "
                         "Darlehen von Beteiligten löst keine aus", IN, True),
    "owner_loan": Word("Darlehen von Beteiligten", "Erhalten oder zurückbezahlt (den Zins: «Bankgebühr, Zins»)", BOTH, True),
    "loan": Word("Darlehen von Bank oder Dritten", "Erhalten oder zurückbezahlt (den Zins: «Bankgebühr, Zins»)", BOTH, True),
    "takeover": Word("Kaufpreis des Betriebs", "Zahlung an den Verkäufer; der Kauf selbst steht unter «Kauf des Betriebs»", OUT),
    "taken_claim": Word("Übernommenes Guthaben erhalten", "Was jemand dem gekauften Betrieb noch schuldete", IN, True),
    "taken_debt": Word("Übernommene Schuld bezahlt", "Was der gekaufte Betrieb noch schuldete", OUT, True),
    "accident": Word("Unfalltaggeld erhalten", "Von der Unfallversicherung – im Lohn steht es schon als Guthaben", IN),
    "benefit": Word("Taggeld erhalten (EO, Krankheit)", "Von der EO oder der Krankentaggeldversicherung", IN),
    "deposit": Word("Kaution", "Von uns hinterlegt oder zurückerhalten, zum Beispiel für die Miete", BOTH, True),
    "interest": Word("Zins erhalten", "Zinsertrag auf dem Konto. Hat die Bank 35 % Verrechnungssteuer abgezogen: diese unter «Umbuchen» von "
                                      "«Zinsertrag» auf «Übrige Guthaben» buchen, sonst verfällt die Rückerstattung", IN),
    "income": Word("Übriger Ertrag", "Entschädigung einer Versicherung, Förderbeitrag, Rückvergütung – nie die Zahlung eines Kunden", IN, True),
}

#: Wie die übrigen Erklärungen heissen.
OTHERS: dict[str, str] = {PAYMENT: "Zahlung, schon erfasst", PAYROLL: "Lohnlauf", INVOICE: "Rechnung bezahlt",
                          PAYOUT: "Kartenauszahlung", TRANSFER: "Anderes Bankkonto", RETURNED: "Zurückgekommen"}
#: Die Länge des Satzes.
NOTE_MAX = 200
#: So viele Tage neben der Bankzeile gilt eine Zahlung noch als vielleicht dieselbe – nur ein Vorschlag.
NEAR_DAYS = 7
#: So viele Tage nach dem Tag ihrer Ausführung gehört eine Bankzeile noch zu einer Zahlungsdatei der Löhne (spät hochgeladen,
#: spät freigegeben); davor nur ``NEAR_DAYS`` – eine Datei von später hat sie nicht bezahlt.
PAYROLL_DAYS = 60
#: So viele Tage nach einer Zahlung kann sie noch zurückkommen.
RETURN_DAYS = 90
#: «Wie letztes Mal» nur, wenn der Betrag nicht mehr als so viele Male grösser oder kleiner ist – von derselben Bank kommen Gebühr
#: und Darlehensrate.
LIKE_LAST = 10
#: Ein Vorschlag «Kartenauszahlung» nur mit einer glaubhaften Gebühr: höchstens 5 % und 50 Rappen je Zahlung.
FEE_SHARE, FEE_EACH = Decimal("0.05"), Decimal("0.50")
#: Mehr behält kein Kartendienst – die Auswahl stimmt nicht.
FEE_LIMIT = Decimal("0.10")
#: So viele Tage vor dem Monatsende darf der letzte Auszug enden (Wochenende, Feiertage).
END_SLACK = 4
#: So viele Tage nach dem Monatsende ist der Auszug eine Aufgabe.
STATEMENT_DAYS = 5


def word_of(key: str) -> str:
    """Wie eine Erklärung heisst; ein unbekannter Schlüssel bleibt, wie er ist."""
    return WORDS[key].word if key in WORDS else OTHERS.get(key, key)


def choices(amount: Decimal) -> list[str]:
    """Die Wörter, die zu dieser Richtung passen."""
    return [k for k, w in WORDS.items() if w.way == BOTH or (w.way == IN) == (amount > 0)]


def word_problem(key: str, amount: Decimal, note: Optional[str]) -> Optional[tuple[str, str]]:
    """►► **Warum dieses Wort nicht passt** – (Feld, Satz) oder ``None``: aus der Liste, in der richtigen Richtung, mit einem
    Satz, wo ohne ihn niemand weiss, wer gemeint ist. ◄◄"""
    found = WORDS.get(key)
    if found is None:
        return "word", f"«{key}» ist kein Wort einer freien Buchung. Möglich: {either([w.word for w in WORDS.values()])}."
    if key not in choices(amount):
        return "word", (f"«{found.word}» ist immer eine {'Gutschrift' if found.way == IN else 'Belastung'} – diese Zeile ist "
                        f"eine {'Gutschrift' if amount > 0 else 'Belastung'}.")
    if found.note and not (note or "").strip():
        return "note", f"Bei «{found.word}» braucht es einen Satz: wer, und wofür."
    return None


def assert_word(key: str, amount: Decimal, note: Optional[str]) -> None:
    why = word_problem(key, amount, note)
    if why:
        raise Invalid(why[1], field=why[0])


# ---------------------------------------------------------------------------
# Namen und Gewohnheit – nur für den Vorschlag
# ---------------------------------------------------------------------------

#: Was an einem Firmennamen nichts sagt.
_FORMS = frozenset("ag gmbh sa sarl kg ohg ug llc ltd inc limited co cie und & the herr frau".split())


def _name_words(name: str) -> frozenset[str]:
    """Die Wörter eines Namens, wie sie sich vergleichen lassen: ohne Rechtsform, ohne Akzente, «ü» wie «ue» und «u»."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", name.casefold().replace("ß", "ss")) if not unicodedata.combining(c))
    for pair, one in (("ae", "a"), ("oe", "o"), ("ue", "u")):
        plain = plain.replace(pair, one)
    words = "".join(c if c.isalnum() or c == "&" else " " for c in plain).split()
    return frozenset(w for w in words if w not in _FORMS and len(w) > 1)


def same_name(a: Optional[str], b: Optional[str]) -> bool:
    """►► **Meint die Bank dieselbe Partei?** ◄◄ Alle Wörter des kürzeren Namens stehen im längeren («HYDRO AG ZUERICH» = «Hydro
    AG», «Hans Meier» ≠ «Hans Müller»). Nur für einen Vorschlag, nie für eine Buchung."""
    x, y = _name_words(a or ""), _name_words(b or "")
    return bool(x and y) and (x <= y or y <= x)


def like_last(before: Decimal, amount: Decimal) -> bool:
    """Passt der Betrag zu dem vom letzten Mal (``LIKE_LAST``)?"""
    small, big = sorted((abs(before), abs(amount)))
    return big <= small * LIKE_LAST


# ---------------------------------------------------------------------------
# Beträge
# ---------------------------------------------------------------------------

def links_problem(chosen: Decimal, amount: Decimal, currency: str, *, foreign: bool = False) -> Optional[str]:
    """►► **Die gewählten Zahlungen ergeben genau die Bankzeile** – sonst ein Satz. ◄◄ Steht eine in fremder Währung im Journal,
    rechnete das Journal sie zum Kurs: dann höchstens 10 % daneben."""
    if chosen == amount:
        return None
    if foreign and chosen * amount > 0 and abs(chosen - amount) <= abs(amount) / 10:
        return None
    return (f"Die gewählten Zahlungen ergeben {currency} {cur.shown(chosen, currency)}, die Bankzeile ist {currency} "
            f"{cur.shown(amount, currency)}.")


def fee_problem(chosen: Decimal, amount: Decimal, currency: str, *, foreign: bool = False, came: Decimal = Decimal(0)) -> Optional[str]:
    """►► **Die Gebühr des Kartendienstes** ist, was den gewählten Zahlungen zur Auszahlung fehlt – nie unter 0, nie mehr als
    ein Zehntel. ◄◄ ``came``: was die Kundschaft zahlte, ohne die Erstattungen darin – daran misst sich die Gebühr, denn der Dienst
    behält sie auch, wenn die Zahlung danach erstattet ist. Mit einer Zahlung in fremder Währung steckt der Kurs darin; dann darf
    der Unterschied auch andersherum sein."""
    fee, base = chosen - amount, max(abs(chosen), abs(amount), came)
    if fee < 0 and not (foreign and -fee <= base * FEE_LIMIT):
        return (f"Die gewählten Kartenzahlungen ergeben {currency} {cur.shown(chosen, currency)} – weniger als die Auszahlung "
                f"von {cur.shown(amount, currency)}. Es fehlt eine Zahlung.")
    if fee > base * FEE_LIMIT:
        return (f"Zwischen den gewählten Kartenzahlungen ({currency} {cur.shown(chosen, currency)}) und der Auszahlung "
                f"({cur.shown(amount, currency)}) liegen {cur.shown(fee, currency)} – so viel Gebühr behält kein Kartendienst. Es "
                f"ist eine Zahlung zu viel gewählt.")
    return None


def payout_guess(payments: Sequence[tuple[int, Decimal]], amount: Decimal) -> Optional[list[int]]:
    """Welche Kartenzahlungen eine Auszahlung wahrscheinlich enthält – ``payments`` der Reihe nach, die älteste zuerst: so
    viele, bis die Gebühr glaubhaft ist; sonst ``None`` (dann wählt der Mensch)."""
    total, chosen = Decimal(0), []
    for ident, value in payments:
        total += value
        chosen.append(ident)
        fee = total - amount
        if total > 0 and 0 <= fee <= total * FEE_SHARE + FEE_EACH * len(chosen):
            return chosen
    return None


def payroll_lines(payouts: Sequence[Decimal], entries: Mapping[str, Sequence[tuple[int, Decimal]]]) -> Optional[list[int]]:
    """►► **Welche Zeilen eines Tages die Lohndatei sind** ◄◄ – die eine Sammelbuchung mit ihrem Total; bucht die Bank einzeln,
    die Zeilen mit genau diesen Beträgen (Belastungen, also mit Minus). ``None``: keine."""
    total = -sum(payouts, Decimal(0))
    for rows in entries.values():
        if sum((a for _, a in rows), Decimal(0)) == total:
            return [i for i, _ in rows]
    left = [row for rows in entries.values() for row in rows]
    found: list[int] = []
    for value in payouts:
        hit = next((r for r in left if r[1] == -value), None)
        if hit is None:
            return None
        left.remove(hit)
        found.append(hit[0])
    return found or None


# ---------------------------------------------------------------------------
# Kauf des Betriebs
# ---------------------------------------------------------------------------

#: Was gekauft ist (Plus) und was an Schulden mitkommt (Minus) – zusammen der Preis.
TAKEOVER_PARTS: dict[str, tuple[str, int]] = {
    "assets": ("Maschinen, Fahrzeuge, Einrichtung", 1), "goods": ("Material und Waren", 1),
    "claims": ("Übernommene Guthaben", 1), "goodwill": ("Goodwill (Kunden, Name)", 1), "debts": ("Übernommene Schulden", -1)}


def takeover_problem(price: Decimal, parts: Mapping[str, Decimal]) -> Optional[tuple[str, str]]:
    """►► **Warum die Aufteilung des Kaufpreises nicht stimmt** – (Feld, Satz) oder ``None``: keine Zahl unter 0, zusammen auf den
    Rappen der Preis. ◄◄"""
    if price <= 0:
        return "price", "Der Kaufpreis ist grösser als 0."
    for key, value in parts.items():
        if value < 0:
            return key, f"«{TAKEOVER_PARTS[key][0]}» ist nicht kleiner als 0."
    total = sum((value * TAKEOVER_PARTS[key][1] for key, value in parts.items()), Decimal(0))
    if total != price:
        return "price", (f"Die Aufteilung ergibt CHF {cur.shown(total, 'CHF')}, der Kaufpreis ist CHF {cur.shown(price, 'CHF')} – "
                         f"Differenz {cur.shown(price - total, 'CHF')}.")
    return None


def assert_takeover(price: Decimal, parts: Mapping[str, Decimal]) -> None:
    why = takeover_problem(price, parts)
    if why:
        raise Invalid(why[1], field=why[0])


# ---------------------------------------------------------------------------
# Welcher Auszug fehlt
# ---------------------------------------------------------------------------

def reaches(until: Optional[date], end: date) -> bool:
    """Reicht der letzte Auszug bis zu diesem Monatsende? Er darf ein paar Tage vorher enden (Wochenende)."""
    return until is not None and until >= end - timedelta(days=END_SLACK)


def missing_month(until: Optional[date], since: date, today: date) -> Optional[date]:
    """►► **Das Ende des ältesten Monats, dessen Auszug fehlt** – oder ``None``. ◄◄ ``until``: bis wann Auszüge da sind (sonst zählt
    ``since``, seit wann es das Konto gibt). Ein Monat zählt ab dem fünften Tag danach."""
    end = clock.month_end(since if until is None else until)
    if reaches(until, end):
        end = clock.month_end(end + timedelta(days=1))
    return end if end + timedelta(days=STATEMENT_DAYS) <= today else None


def fill(amount: Decimal, opens: list[Decimal], numbers: list[Optional[str]], currency: str, *, over: bool
         ) -> tuple[list[Decimal], Optional[tuple[str, str]]]:
    """►►► **Einen Betrag der Reihe nach auf Rechnungen verteilen** – jede bis zu ihrem offenen Betrag, die letzte nimmt den Rest.
    ◄◄◄ Dazu, was nicht geht (Feld, Satz): eine Rechnung, für die nichts mehr übrig ist, oder mehr Geld als offen – ausser der
    Mensch will es so (``over``)."""
    parts, left = [], amount
    for n, (due, number) in enumerate(zip(opens, numbers)):
        if left <= 0:
            return [], ("pays", f"Für Rechnung {number} ist nichts mehr übrig – sie weglassen oder weiter oben wählen.")
        part = left if n == len(opens) - 1 else min(left, due)
        parts.append(part)
        left -= part
    rest = amount - sum(opens, Decimal(0))
    if rest > TOLERANCE and not over:
        return [], ("over", f"Bezahlt sind {currency} {cur.shown(amount, currency)}, offen nur {currency} {cur.shown(amount - rest, currency)}. "
                            f"Fehlt eine Rechnung? Sonst bestätigen, dass {currency} {cur.shown(rest, currency)} als Guthaben stehen bleiben.")
    return parts, None
