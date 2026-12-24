"""Die Bank einer eigenen Gesellschaft (Buchhaltung 2a) – Konten mit Stand, die Zeilen eines Monats."""

from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from ..domain import bank_words as _w

_WORDS = ", ".join(f"'{k}' ({w.word})" for k, w in _w.WORDS.items())
_LINKED = ", ".join(f"'{k}' ({w})" for k, w in _w.OTHERS.items())


class BankAccountIn(BaseModel):
    """Ein Bankkonto hinterlegen."""
    model_config = ConfigDict(extra="forbid")
    iban: str = Field(max_length=50, description="Die IBAN des Kontos, wie sie im Kontoauszug steht – nicht die QR-IBAN. Mit "
                                                 "oder ohne Leerzeichen.")
    currency: Literal["CHF", "EUR"] = Field(description="Die Währung, in der die Bank das Konto führt.")


class BankAccountOut(BaseModel):
    """Ein Konto mit dem Stand, den die Bank zuletzt nannte."""
    id: int
    name: str
    iban: str = Field(description="In Vierergruppen.")
    currency: str
    balance: Optional[Decimal] = Field(None, description="Schlussstand des jüngsten Auszugs; leer = noch keiner gelesen.")
    closed_on: Optional[date] = Field(None, description="Bei der Bank aufgelöst: der letzte Tag – danach wird kein Auszug mehr erwartet.")
    kept: bool = Field(False, description="Zeilen sind festgeschrieben: «Entfernen» löst das Konto nur auf (letzter Auszug mit Stand 0).")
    since: Optional[date] = Field(None, description="Ab wann Auszüge da sind.")
    until: Optional[date] = Field(None, description="Bis wann Auszüge da sind – der Tag des Standes.")
    gaps: list[str] = Field(description="Je fehlendem Auszug ein Satz.")
    months: list["BankMonthOut"] = Field(description="Die Monate mit Zeilen, der jüngste zuerst.")


class BankMonthOut(BaseModel):
    """Ein Monat eines Kontos."""
    month: str = Field(description="JJJJ-MM.")
    open: int = Field(description="So viele Zeilen sind noch nicht erklärt.")


class PocketOut(BaseModel):
    """Was neben der Bank liegt, in Franken – abgeleitet."""
    key: str = Field(description="cash, cards, credit_card, private oder takeover.")
    word: str
    amount: Decimal
    warning: Optional[str] = Field(None, description="Ein Satz, wenn der Betrag so nicht stimmen kann (Minus).")


class UnseenOut(BaseModel):
    """Eine erfasste Überweisung, die auf dem Kontoauszug stehen müsste und dort nicht steht."""
    id: int
    day: date
    about: str
    journal_no: int
    amount: Decimal = Field(description="In Franken; Minus = bezahlt.")


class TakeoverPartOut(BaseModel):
    key: str
    word: str
    amount: Decimal = Field(description="In CHF; übernommene Schulden mit Minus.")


class TakeoverOut(BaseModel):
    """Der erfasste Kauf des Betriebs."""
    day: date
    journal_no: int
    seller: str
    price: Decimal
    document: int = Field(description="Der Vertrag (Objektnummer).")
    parts: list[TakeoverPartOut]


class TakeoverIn(BaseModel):
    """**Den Kauf des Betriebs erfassen** (Meldeverfahren, ohne MWST) – die Teile ergeben auf den Rappen den Preis:
    Maschinen + Waren + Guthaben + Goodwill − Schulden."""
    model_config = ConfigDict(extra="forbid")
    day: date = Field(description="Der Tag der Übergabe laut Vertrag, nicht in der Zukunft.")
    seller: str = Field(max_length=200, description="Von wem gekauft ist – Name der Person oder Firma.")
    price: str = Field(max_length=20, description="Der ganze Kaufpreis in CHF («90000.00»), ob schon bezahlt oder nicht.")
    assets: str = Field("0", max_length=20, description="Davon Maschinen, Fahrzeuge, Einrichtung, in CHF.")
    goods: str = Field("0", max_length=20, description="Davon Material und Waren, in CHF.")
    claims: str = Field("0", max_length=20, description="Davon übernommene Guthaben, zum Beispiel offene Rechnungen an Kunden, in CHF.")
    goodwill: str = Field("0", max_length=20, description="Davon Goodwill (Kunden, Name), in CHF.")
    debts: str = Field("0", max_length=20, description="Übernommene Schulden in CHF, ohne Minus – sie gehen vom Preis ab.")
    document: int = Field(description="Der Kaufvertrag: die Objektnummer eines abgelegten Dokuments.")


class ReasonIn(BaseModel):
    """Zurücknehmen."""
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(max_length=_w.NOTE_MAX, description=f"Der Grund (Pflicht, höchstens {_w.NOTE_MAX} Zeichen).")


class BankOut(BaseModel):
    """Die Bankkonten der Gesellschaft und was daneben liegt."""
    accounts: list[BankAccountOut]
    pockets: list[PocketOut]
    unseen: list[UnseenOut]
    takeover: Optional[TakeoverOut] = None


class PaysIn(BaseModel):
    """Eine offene Rechnung, die eine Bankzeile bezahlt."""
    model_config = ConfigDict(extra="forbid")
    voucher: int = Field(description="`voucher` der Rechnung aus `invoices` der Auswahl.")
    bill: Optional[int] = Field(None, description="Bei einem Lieferanten: `bill` aus derselben Zeile.")


class SuggestionOut(BaseModel):
    """Was diese Zeile wahrscheinlich ist – gebucht wird erst, wenn ein Mensch es bestätigt."""
    word: str = Field(description="So wie bei `ExplainIn.word`.")
    label: str
    about: str = Field(description="Welche Zahlung oder Rechnung, oder «wie letztes Mal».")
    events: list[int]
    pays: list[PaysIn]
    line: Optional[int] = None
    note: Optional[str] = None
    other_name: bool = Field(False, description="Die Bank nennt einen anderen Namen als die Zahlung oder Rechnung – genau hinsehen.")


class ExplainedOut(BaseModel):
    """Was ein Mensch zu dieser Zeile gesagt hat."""
    id: int
    word: str
    label: str
    note: Optional[str] = None
    document: Optional[int] = Field(None, description="Der Beleg (Objektnummer).")
    fee: Optional[Decimal] = Field(None, description="Nur bei der Kartenauszahlung: was der Kartendienst behielt.")
    journal: list[int] = Field(description="Die Journalnummern dahinter.")


class BankLineOut(BaseModel):
    """Eine Zeile des Kontoauszugs."""
    id: int
    day: date = Field(description="Buchungsdatum.")
    value_day: date = Field(description="Valuta.")
    amount: Decimal = Field(description="In der Währung des Kontos; Minus = Belastung.")
    party: Optional[str] = Field(None, description="Wer bezahlt hat bzw. wer das Geld bekam, wie in der Datei.")
    reference: Optional[str] = Field(None, description="Die Zahlungsreferenz, wie in der Datei.")
    text: Optional[str] = Field(None, description="Mitteilung oder Text der Bank.")
    reversal: bool = Field(description="Ein Storno der Bank.")
    journal_no: Optional[int] = Field(None, description="Die Journalnummer der Zahlung, die daraus gebucht ist.")
    document: int = Field(description="Objektnummer der Bankdatei.")
    open: bool = Field(description="Noch nicht erklärt.")
    suggestion: Optional[SuggestionOut] = None
    explained: Optional[ExplainedOut] = None


class BankLinesOut(BaseModel):
    """Die Zeilen eines Kontos in einem Monat, die jüngste zuerst."""
    lines: list[BankLineOut]


class ExplainIn(BaseModel):
    """**Sagen, was diese Bankzeile ist** – ein Wort, dazu je nach Wort die Zahlungen, die Rechnung oder die Gegenzeile."""
    model_config = ConfigDict(extra="forbid")
    word: str = Field(max_length=20, description=f"Was es ist. Schon im Journal bzw. mit Rechnung: {_LINKED}. Ohne Rechnung: "
                                                 f"{_WORDS}.")
    events: list[int] = Field(default_factory=list, max_length=200, description="Bei 'payment' die schon erfassten Zahlungen (`id` "
                              "aus `payments` der Auswahl), zusammen genau der Betrag der Zeile; bei 'payout' die Kartenzahlungen, die "
                              "darin stecken (`id` aus `cards`) – die Gebühr ist der Unterschied.")
    pays: list[PaysIn] = Field(default_factory=list, max_length=100, description="Bei 'invoice': die Rechnungen, die diese Zeile "
                               "bezahlt, eine oder mehrere. Sie werden in dieser Reihenfolge gefüllt; reicht das Geld nicht, "
                               "bleibt der Rest an der letzten offen.")
    over: bool = Field(False, description="Bei 'invoice', wenn mehr bezahlt ist, als offen ist: 'true' = der Rest bleibt als "
                       "Guthaben an der letzten Rechnung stehen. Sonst wird abgewiesen – vielleicht fehlt eine Rechnung.")
    line: Optional[int] = Field(None, description="Bei 'transfer': die Zeile auf dem anderen Konto (`id` aus `lines` der Auswahl). Bei "
                                "'returned': die frühere Zeile, deren Betrag zurückkam (`id` aus `returns`) – was sie bezahlte, ist danach "
                                "wieder offen.")
    amount: Optional[str] = Field(None, max_length=20, description="Nur wenn eine Rechnung in EUR vom CHF-Konto bezahlt ist: wie viel EUR.")
    note: Optional[str] = Field(None, max_length=_w.NOTE_MAX, description="Ein Satz dazu: wer, und wofür. Pflicht bei "
                                + ", ".join(f"«{w.word}»" for w in _w.WORDS.values() if w.note) + ".")
    document: Optional[int] = Field(None, description="Der Beleg: die Objektnummer eines abgelegten Dokuments; freiwillig.")


class WordOut(BaseModel):
    key: str
    word: str
    hint: str
    note: bool = Field(description="Braucht einen Satz.")


class ChoiceOut(BaseModel):
    """Eine Zahlung oder eine Gegenzeile zur Auswahl."""
    id: int
    day: date
    about: str
    amount: Decimal = Field(description="In der Währung des Kontos (Gegenzeile: `currency`); Minus = hinaus.")
    currency: Optional[str] = None


class InvoiceChoiceOut(BaseModel):
    voucher: int
    bill: Optional[int] = None
    about: str
    day: date
    open: Decimal
    currency: str


class BankChoicesOut(BaseModel):
    """Was zu einer Bankzeile zur Wahl steht."""
    words: list[WordOut]
    payments: list[ChoiceOut]
    cards: list[ChoiceOut]
    payroll: bool = Field(description="Es passt eine Zahlungsdatei der Löhne.")
    invoices: list[InvoiceChoiceOut]
    lines: list[ChoiceOut]
    returns: list[ChoiceOut] = Field(description="Frühere Zeilen mit demselben Betrag in der Gegenrichtung, die hier zurückkommen können.")
