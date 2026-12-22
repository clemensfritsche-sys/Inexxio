"""Die MWST-Abrechnung (Buchhaltung 1a) – was ein Quartal zeigt und was von Hand dazukommt."""

from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field

from ..domain import vat_return as vr


class VatItemOut(BaseModel):
    """Ein Posten einer Ziffer – ein Papier, eine Quittung, ein Monat."""
    word: str
    day: date
    object_id: Optional[int] = Field(None, description="Der Datensatz dahinter: das Papier, sonst Auftrag, Gesellschaft oder Person.")
    entry: Optional[int] = Field(None, description="Nur bei einem Eintrag von Hand: seine Id, zum Zurücknehmen.")
    net: Decimal
    tax: Decimal
    note: Optional[str] = Field(None, description="Z. B. «Vorauszahlung schon abgerechnet» oder «Beleg vom …» aus einem früheren Quartal.")


class VatLineOut(BaseModel):
    """Eine Ziffer des Formulars der ESTV."""
    box: str
    word: str
    hint: Optional[str] = None
    shows: Literal["net", "tax", "both"]
    net: Decimal
    tax: Decimal
    rate: Optional[Decimal] = None
    items: list[VatItemOut]


class VatMissingOut(BaseModel):
    """Was für das Quartal noch fehlt – und wo man es erledigt."""
    word: str
    name: str
    object_id: int
    day: Optional[date] = None


class VatReturnOut(BaseModel):
    """Die MWST-Abrechnung eines Quartals in Franken – abgeleitet, noch nicht eingereicht. Nur der Admin."""
    quarter: str
    quarters: list[str] = Field(description="Die Quartale zur Wahl, das neuste zuerst.")
    due: date = Field(description="Bis dann einreichen und bezahlen.")
    provisional: bool = Field(description="Das Quartal läuft noch.")
    lines: list[VatLineOut]
    payable: Decimal = Field(description="Zu bezahlen; mit Minus ein Guthaben.")
    booked: Decimal = Field(description="Dasselbe aus unseren Papieren, je Rechnung gerundet.")
    difference: Decimal = Field(description="Papiere minus Formular – nur Runden, solange «too_far» nicht gilt.")
    too_far: bool = Field(description=f"Der Unterschied ist grösser als CHF {vr.DIFFERENCE_MAX} – dann stimmt etwas nicht.")
    missing: list[VatMissingOut]


_BY_HAND = ", ".join(f"{b} = {vr.BOXES[b].word} ({'erhöht' if s > 0 else 'mindert'} die Vorsteuer)" for b, s in vr.BY_HAND.items())


class VatEntryIn(BaseModel):
    """Ein Betrag, den das ERP nicht aus Belegen ableiten kann."""
    quarter: str = Field(max_length=7, description=vr.QUARTER_FORM)
    box: str = Field(max_length=3, description=f"Die Ziffer: {_BY_HAND}.")
    amount: str = Field(max_length=16, pattern=r"^[0-9]+(\.[0-9]{1,2})?$", description="Die Steuer in CHF, über 0, z. B. 81.00.")
    reason: str = Field(max_length=vr.REASON_MAX, description=f"Warum, höchstens {vr.REASON_MAX} Zeichen.")
    document: int = Field(description="Objektnummer des Dokuments, das den Betrag zeigt.")


class VatVoidIn(BaseModel):
    """Einen Eintrag von Hand zurücknehmen."""
    quarter: str = Field(max_length=7, description="Das Quartal, das danach gezeigt wird, z. B. 2027-Q1.")
    reason: str = Field(max_length=vr.REASON_MAX, description=f"Warum, höchstens {vr.REASON_MAX} Zeichen.")
