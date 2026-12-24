"""«Bilanz und Gewinn» einer eigenen Gesellschaft (Buchhaltung 3a · 3b) – der Stand, ein Konto, die Umbuchung."""

from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from ..domain import accounts as _ac

_HAND = ", ".join(f"{n} = {_ac.ACCOUNTS[n].name}" for n in _ac.HAND)
AMOUNT = r"^[0-9]+(\.[0-9]{1,2})?$"


class LedgerAccountOut(BaseModel):
    """Eine Zeile: ein Konto mit seinem Stand."""
    account: int
    name: str
    hint: Optional[str] = None
    amount: Decimal


class LedgerGroupOut(BaseModel):
    """Eine Gruppe von Konten, wie sie im Abschluss zusammenstehen."""
    key: str
    word: str
    law: str = Field(description="So heisst die Zeile im Gesetz (OR 959a, 959b).")
    amount: Decimal
    lines: list[LedgerAccountOut]


class LedgerPartOut(BaseModel):
    """Ein Teil: Gewinn oder Verlust, was wir haben, was wir schulden, eigenes Geld."""
    key: Literal["profit", "assets", "debts", "equity"]
    amount: Decimal
    groups: list[LedgerGroupOut]


class LedgerMoveOut(BaseModel):
    """Eine Umbuchung, die gilt."""
    id: int
    day: date
    journal_no: int
    origin: str = Field(description="Von diesem Konto.")
    to: str = Field(description="Auf dieses Konto.")
    amount: Decimal
    reason: str


class LedgerChoiceOut(BaseModel):
    """Ein Konto, das eine Umbuchung nehmen darf."""
    account: int
    name: str


class LedgerOut(BaseModel):
    """►► Der Stand am Ende eines Monats, in Franken – abgeleitet; was abgeschlossen und festgeschrieben ist, steht dabei. ◄◄"""
    month: str = Field(description="JJJJ-MM.")
    months: list[str] = Field(description="Die Monate zur Wahl, der neuste zuerst.")
    profit: Decimal = Field(description="Verdient seit dem Anfang des Geschäftsjahrs; mit Minus ein Verlust.")
    bank: Decimal = Field(description="Auf den Bankkonten laut Auszug.")
    own: Decimal = Field(description="Eigenes Geld: was bliebe, wenn alles verkauft und jede Schuld bezahlt wäre.")
    before: Decimal = Field(description="Gewinn oder Verlust aus Vorjahren.")
    parts: list[LedgerPartOut]
    warning: Optional[str] = Field(None, description="Kapitalverlust oder Überschuldung.")
    since: Optional[date] = Field(None, description="Ab hier zählt «verdient» – der Anfang des Geschäftsjahrs.")
    from_last_year: Optional[Decimal] = Field(
        None, description="So viel davon sind Rückbuchungen aus dem Jahresabschluss davor; ihre Rechnungen heben sie auf.")
    final: bool = Field(description="Die Jahresrechnung dieses Dezembers ist unterschrieben – nichts ist mehr vorläufig.")
    left_out: list[str] = Field(description="Was in den Zahlen noch fehlt.")
    unclear: int = Field(description="So viele Bankzeilen bis dahin haben noch keine Erklärung.")
    differences: list[str] = Field(description="Kontrollen, die nicht aufgehen – je ein Satz.")
    moves: list[LedgerMoveOut]
    export_years: list[int] = Field(description="Die Geschäftsjahre fürs Paket an den Treuhänder, zuerst das, das jetzt abzuschliessen ist.")
    accounts: list[LedgerChoiceOut]
    closed: Optional[date] = Field(None, description="Abgeschlossen bis.")
    written: Optional[date] = Field(None, description="Festgeschrieben bis.")
    due: int = Field(description="So viele abgeschlossene Monate sind noch nicht festgeschrieben.")
    halt: Optional[str] = Field(None, description="Was das Festschreiben anhält; leer = nichts.")


class LedgerRowOut(BaseModel):
    """Eine Buchung auf einem Konto."""
    day: date
    text: str
    journal_no: Optional[int] = None
    object_id: Optional[int] = Field(None, description="Der Datensatz dahinter.")
    amount: Decimal


class LedgerSheetOut(BaseModel):
    """Ein Konto in einem Monat."""
    account: int
    name: str
    month: str
    opening: Decimal
    rows: list[LedgerRowOut]
    closing: Decimal


class LedgerMoveIn(BaseModel):
    """Umbuchen: ein Betrag von einem Konto auf ein anderes."""
    model_config = ConfigDict(extra="forbid")
    day: date = Field(description="Der Tag, für den es gilt – nicht in der Zukunft; ist der Monat zu, zählt es im nächsten offenen.")
    origin: int = Field(description=f"Von diesem Konto: hier geht der Betrag weg. Möglich: {_HAND}.")
    to: int = Field(description="Auf dieses Konto: hier kommt er dazu. Dieselben Konten wie bei «origin»; Soll und Haben bestimmt das ERP.")
    amount: str = Field(max_length=16, pattern=AMOUNT, description="Der Betrag in CHF, über 0, z. B. 120.50.")
    reason: str = Field(max_length=200, description="Warum, höchstens 200 Zeichen.")


class LedgerMoveLine(BaseModel):
    """Eine der zwei Zeilen einer Umbuchung, mit dem Vorzeichen, mit dem sie unter «Bilanz und Gewinn» steht."""
    account: int
    name: str
    before: Decimal = Field(description="Der Stand ohne die Umbuchung.")
    after: Decimal = Field(description="Der Stand mit ihr.")


class LedgerMovePreview(BaseModel):
    """Vorher und nachher."""
    month: str = Field(description="Am Ende dieses Monats, JJJJ-MM – dort zählt sie.")
    lines: list[LedgerMoveLine]


class LedgerReasonIn(BaseModel):
    """Eine Umbuchung zurücknehmen."""
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(max_length=200, description="Warum, höchstens 200 Zeichen.")
