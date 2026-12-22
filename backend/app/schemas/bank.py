"""Die Bank einer eigenen Gesellschaft (Buchhaltung 2a) – Konten mit Stand, die Zeilen eines Monats."""

from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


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
    since: Optional[date] = Field(None, description="Ab wann Auszüge da sind.")
    until: Optional[date] = Field(None, description="Bis wann Auszüge da sind – der Tag des Standes.")
    gaps: list[str] = Field(description="Je fehlendem Auszug ein Satz.")
    months: list[str] = Field(description="Die Monate mit Zeilen (JJJJ-MM), der jüngste zuerst.")


class BankOut(BaseModel):
    """Die Bankkonten der Gesellschaft."""
    accounts: list[BankAccountOut]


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


class BankLinesOut(BaseModel):
    """Die Zeilen eines Kontos in einem Monat, die jüngste zuerst."""
    lines: list[BankLineOut]
