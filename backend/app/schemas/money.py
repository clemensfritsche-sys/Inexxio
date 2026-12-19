"""Geld am Auftrag (Neubau E2): Positionen des Belegs, Vorschau und Freigabe der Rechnung,
Perioden der Gesellschaft (``services/money`` · ``invoices`` · ``periods``)."""

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field

from ..domain import money as _m

_KINDS = ", ".join(f"'{k}' ({w})" for k, w in _m.LINE_KINDS.items())
_CODES = ", ".join(f"'{c.key}' ({c.word})" for c in _m.CODES.values())
_REASONS = ", ".join(f"'{k}' ({w})" for k, w in _m.ZERO_REASONS.items())

ZeroReason = Literal["garantie", "kulanz", "muster", "geschenk"]
LineKind = Literal["service", "goods"]


class LineIn(BaseModel):
    """**Eine Position** am Beleg des Auftrags – Leistung oder Ware."""

    kind: LineKind = Field(description=f"Was die Position ist: {_KINDS}.")
    text: str = Field(min_length=1, max_length=500, description="Die Bezeichnung, wie sie auf "
                      "der Rechnung steht (1–500 Zeichen).")
    quantity: str = Field("1", max_length=20, description="Die Menge, grösser als 0, höchstens "
                          "drei Nachkommastellen («1», «2.5», «1'000»).")
    unit: Optional[str] = Field(None, max_length=20, description="Die Einheit («h», «Stk», "
                                "«Pauschal»), höchstens 20 Zeichen; leer = keine.")
    price: str = Field(max_length=20, description="Der Preis je Einheit NETTO in CHF, zwei "
                       "Nachkommastellen («120.00», «1'250.50»); 0 nur mit Grund (`zero_reason`).")
    tax_code: Optional[str] = Field(None, max_length=20, description=(
        f"Der Steuercode: {_CODES}. Wählbar ist, was zur Anschrift des Kunden passt (Inland die "
        "drei Sätze, Dienstleistung ins Ausland Reverse Charge bzw. nicht im Inland steuerbar); "
        "leer = der Vorschlag nach Anschrift. Ware ins Ausland kommt mit E5."))
    zero_reason: Optional[ZeroReason] = Field(None, description=f"Nur bei Preis 0, dann Pflicht: "
                                              f"{_REASONS}.")


class LinePatch(BaseModel):
    """**Eine Position ändern** – nur, was mitkommt, ändert sich."""

    kind: Optional[LineKind] = Field(None, description=f"Was die Position ist: {_KINDS}.")
    text: Optional[str] = Field(None, min_length=1, max_length=500,
                                description="Die Bezeichnung (1–500 Zeichen).")
    quantity: Optional[str] = Field(None, max_length=20,
                                    description="Die Menge, grösser als 0 («1», «2.5»).")
    unit: Optional[str] = Field(None, max_length=20, description="Die Einheit; leer = keine.")
    price: Optional[str] = Field(None, max_length=20,
                                 description="Der Preis je Einheit NETTO in CHF («120.00»).")
    tax_code: Optional[str] = Field(None, max_length=20, description=f"Der Steuercode: {_CODES}.")
    zero_reason: Optional[ZeroReason] = Field(None, description=f"Nur bei Preis 0: {_REASONS}.")


class TermsIn(BaseModel):
    """**Die Konditionen des Belegs.**"""

    due_days: int = Field(ge=0, le=365, description="Die Zahlungsfrist in Tagen ab Rechnungsdatum "
                          "(0–365; 0 = sofort).")


class ServiceIn(BaseModel):
    """**Was eine Rechnung beim Freigeben braucht** – das Leistungsdatum oder den Zeitraum."""

    service_from: Optional[date] = Field(None, description="Leistungsdatum (allein) bzw. Beginn "
                                         "des Leistungszeitraums; leer = das Rechnungsdatum.")
    service_to: Optional[date] = Field(None, description="Ende des Leistungszeitraums (nicht vor "
                                       "`service_from`); leer = ein Leistungsdatum.")


class InvoiceIn(ServiceIn):
    """**Eine Rechnung in einer Mail** – freigegeben mit der Mail, ihr Papier hängt daran."""

    order: int = Field(description="Die Objektnummer des Auftrags, der die Rechnung stellt.")


class PeriodIn(BaseModel):
    """**Eine Periode schliessen** – nur vorwärts."""

    until: date = Field(description="Abgeschlossen bis zu diesem Tag – das Ende eines Monats "
                        "(«2026-12-31»), später als der bisherige Abschluss.")


class CodeOut(BaseModel):
    code: str
    word: str
    rate: str
    note: Optional[str] = None


class LineOut(BaseModel):
    id: int
    pos: int
    kind: str
    text: str
    quantity: str
    unit: Optional[str] = None
    price: str
    tax_code: str
    tax_word: str
    zero_reason: Optional[str] = None
    net: str
    #: Der Satz, der an der Position hält (Preis 0 ohne Grund, Code passt nicht) – sonst leer.
    problem: Optional[str] = None


class SplitOut(BaseModel):
    code: str
    rate: str
    word: str
    note: Optional[str] = None
    net: str
    tax: str


class IssuedOut(BaseModel):
    """Eine gestellte Rechnung – ihr Papier und ihr Geldereignis."""
    number: str
    document_object_id: int
    journal_no: int
    doc_date: date
    period: date
    gross: str


class MoneyOut(BaseModel):
    """**Der Abschnitt «Geld» am Auftrag.**"""
    order: int
    company: int
    party: int
    currency: str
    due_days: int
    lines: list[LineOut] = []
    #: Je Art einer Position die wählbaren Steuercodes (der erste ist der Vorschlag).
    codes: dict[str, list[CodeOut]] = {}
    split: list[SplitOut] = []
    net: str = "0.00"
    tax: str = "0.00"
    gross: str = "0.00"
    invoices: list[IssuedOut] = []
    #: Lassen sich Positionen noch ändern (nichts gestellt)?
    may_edit: bool = True
    #: «Rechnung stellen» – und, wenn nicht, der Satz, warum (R84).
    may_issue: bool = False
    why: Optional[str] = None


class PaperOut(BaseModel):
    """Das Rechnungspapier – in der Vorschau ohne Nummer."""
    word: str
    number: Optional[str] = None
    html: str
    gross: str
    period: date
    document_object_id: Optional[int] = None
    journal_no: Optional[int] = None


class PeriodOut(BaseModel):
    company: int
    closed_until: Optional[date] = None
