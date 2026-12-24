"""Die MWST-Abrechnung (Buchhaltung 1a) – was ein Quartal zeigt und was von Hand dazukommt."""

from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field

from ..domain import cost_kinds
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


class VatReleaseOut(BaseModel):
    """Eine Freigabe des Quartals – eingefroren, mit ihrer Datei für die ESTV."""
    id: int
    n: int = Field(description="Die wievielte Freigabe dieses Quartals.")
    correction: bool = Field(description="Korrekturabrechnung: ersetzt bei der ESTV die schon eingereichte ganz.")
    payable: Decimal
    day: date = Field(description="Wann freigegeben.")
    document: int = Field(description="Objektnummer der Datei für die ESTV.")
    url: str = Field(description="Die Datei für die ESTV zum Herunterladen.")
    filename: str = Field(description="So heisst sie.")
    submitted: Optional[date] = Field(None, description="Wann eingereicht; leer = noch nicht.")


class VatReturnOut(BaseModel):
    """Die MWST-Abrechnung eines Quartals in Franken – abgeleitet, dazu was davon freigegeben ist. Nur der Admin."""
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
    early: list[VatMissingOut] = Field(description="Geld aus einem früheren Quartal, das erst nach der Rechnung eingelesen wurde: seine Steuer "
                                                   "gehörte schon in jenes Quartal und steht hier.")
    to_pay: Optional[Decimal] = Field(None, description="Eingereicht, aber noch keine Bankzeile «MWST bezahlt oder erhalten»: so viel ist zu "
                                                        "bezahlen; leer = nichts.")
    checksum: str = Field(description="Diese Zahlen – mit ihr gibt man genau das frei, was man sah.")
    problem: Optional[str] = Field(None, description="Warum sich das Quartal jetzt nicht freigeben lässt; leer = es geht.")
    changed: bool = Field(description="Seit der letzten Freigabe rechnet das Quartal anders.")
    correction: bool = Field(description="Die nächste Freigabe ist eine Korrekturabrechnung.")
    closes: Optional[date] = Field(None, description="Bis dahin schliesst die Freigabe die Bücher; leer = sie sind schon zu.")
    releases: list[VatReleaseOut] = Field(description="Die Freigaben, die neuste zuerst.")


_BY_HAND = ", ".join(f"{b} = {vr.BOXES[b].word} ({'erhöht' if s > 0 else 'mindert'} die Vorsteuer)" for b, s in vr.BY_HAND.items())


class VatEntryIn(BaseModel):
    """Ein Betrag, den das ERP nicht aus Belegen ableiten kann."""
    quarter: str = Field(max_length=7, description=vr.QUARTER_FORM)
    box: str = Field(max_length=3, description=f"Die Ziffer: {_BY_HAND}.")
    amount: str = Field(max_length=16, pattern=r"^[0-9]+(\.[0-9]{1,2})?$", description="Die Steuer in CHF, über 0, z. B. 81.00.")
    reason: str = Field(max_length=vr.REASON_MAX, description=f"Warum, höchstens {vr.REASON_MAX} Zeichen.")
    document: int = Field(description="Objektnummer des Dokuments, das den Betrag zeigt.")
    cost_kind: str = Field(max_length=20, description="Wofür die Vorsteuer ist: "
                           + ", ".join(f"{k} = {cost_kinds.KINDS[k].word}" for k in cost_kinds.with_vat()) + ".")


class VatVoidIn(BaseModel):
    """Einen Eintrag von Hand zurücknehmen."""
    quarter: str = Field(max_length=7, description="Das Quartal, das danach gezeigt wird, z. B. 2027-Q1.")
    reason: str = Field(max_length=vr.REASON_MAX, description=f"Warum, höchstens {vr.REASON_MAX} Zeichen.")


class VatReleaseIn(BaseModel):
    """Ein Quartal freigeben: die Zahlen stehen fest, die Datei für die ESTV entsteht, die Bücher sind bis dahin zu."""
    quarter: str = Field(max_length=7, description=vr.QUARTER_FORM)
    checksum: str = Field(max_length=64, description="Die Prüfsumme aus der Ansicht des Quartals (checksum).")


class VatSubmitIn(BaseModel):
    """Eine Freigabe als eingereicht vermerken."""
    day: date = Field(description="Der Tag, an dem sie im Portal der ESTV eingereicht wurde, z. B. 2027-04-20; nicht in der Zukunft.")
