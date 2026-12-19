"""Geld am Auftrag (Neubau E2): Positionen des Belegs, Vorschau und Freigabe der Rechnung,
Perioden der Gesellschaft (``services/money`` · ``invoices`` · ``periods``)."""

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field

from ..domain import money as _m

_KINDS = ", ".join(f"'{k}' ({w})" for k, w in _m.LINE_KINDS.items())
_CODES = ", ".join(f"'{c.key}' ({c.word})" for c in _m.CODES.values())
_REASONS = ", ".join(f"'{k}' ({w})" for k, w in _m.ZERO_REASONS.items())
_METHODS = ", ".join(f"'{k}' ({w})" for k, w in _m.METHODS.items() if k != _m.ONLINE)
_STATES = ", ".join(f"'{k}' ({w})" for k, w in _m.STATES.items())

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


class PaymentIn(BaseModel):
    """**Eine Zahlung erfassen** – Geld kam zum Beleg des Auftrags herein (E3)."""

    amount: str = Field(max_length=20, description="Der Betrag BRUTTO in CHF, grösser als 0, zwei "
                        "Nachkommastellen («1037.76», «1'000.00»); vorbelegt ist, was offen ist.")
    day: Optional[date] = Field(None, description="Valuta – der Tag, an dem das Geld einging, nicht "
                                "in der Zukunft; leer = heute. Ist seine Periode abgeschlossen, gilt "
                                "die nächste offene.")
    method: str = Field(max_length=10, description=f"Der Weg: {_METHODS}. Online mit Karte bucht nur "
                        "der Zahlungsdienst selbst – von Hand abgewiesen.")
    payer: Optional[int] = Field(None, description="Die Objektnummer, wer bezahlt hat – eine Person "
                                 "oder eine Firma; leer = die Partei des Auftrags.")
    reference: Optional[str] = Field(None, max_length=80, description="Die Referenz der Bank bzw. "
                                     "der Gutschrift (höchstens 80 Zeichen), eindeutig je "
                                     "Gesellschaft; leer = keine.")


class WriteOffIn(BaseModel):
    """**Den Rest ausbuchen** – der offene Rest je Steuersatz (Entgeltsminderung)."""

    reason: str = Field(min_length=1, max_length=_m.REASON_MAX, description="Der Grund (Pflicht, "
                        f"höchstens {_m.REASON_MAX} Zeichen), z. B. {', '.join(_m.WRITEOFF_REASONS)}.")
    day: Optional[date] = Field(None, description="Der Tag der Ausbuchung, nicht in der Zukunft; "
                                "leer = heute.")


class KeepIn(BaseModel):
    """**Die Überzahlung behalten** – das Zuviel wird Entgelt, je Steuersatz."""

    day: Optional[date] = Field(None, description="Der Tag, nicht in der Zukunft; leer = heute.")


class ReverseIn(BaseModel):
    """**Gegenbuchen** – eine falsch erfasste Zahlung, Ausbuchung oder Überzahlung aufheben."""

    reason: str = Field(min_length=1, max_length=_m.REASON_MAX, description="Was falsch war "
                        f"(Pflicht, höchstens {_m.REASON_MAX} Zeichen).")


class PartyOut(BaseModel):
    object_id: int
    name: Optional[str] = None


class EventOut(BaseModel):
    """Ein Geldereignis am Beleg – Rechnung, Quittung (Zahlung mit Papier), Zahlung, Ausbuchung,
    Überzahlung, Gegenbuchung."""
    id: int
    kind: str
    word: str
    journal_no: int
    doc_date: date
    period: date
    #: Brutto, mit dem Vorzeichen seiner Zeilen (eine Gegenbuchung negativ).
    gross: str
    method: Optional[str] = None
    payer: Optional[PartyOut] = None
    reference: Optional[str] = None
    reason: Optional[str] = None
    #: Das Papier (Rechnung, Quittung).
    document_object_id: Optional[int] = None
    #: Die Gegenbuchung: welches Ereignis sie aufhebt – bzw. von welcher es aufgehoben ist.
    reverses: Optional[int] = None
    reversed_by: Optional[int] = None
    can_reverse: bool = False


class OpenItemOut(BaseModel):
    voucher: int
    order: Optional[int] = None
    invoice: str
    invoice_object_id: int
    party: PartyOut
    doc_date: date
    due: date
    overdue: bool
    open: str


class OpenItemsOut(BaseModel):
    """**Offene Posten** einer eigenen Gesellschaft – die ältesten fälligen zuerst, in Seiten."""
    company: int
    items: list[OpenItemOut] = []
    #: Die Stelle der nächsten Seite (``after``) – leer: keine weitere.
    next: Optional[str] = None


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
    #: Der Saldo (E3): offen (negativ = überzahlt), Zustand, bezahlt, «Zahlbar bis», fällig.
    open: str = "0.00"
    state: Optional[str] = Field(None, description=f"Der Zustand: {_STATES}; leer = noch nichts zu "
                                 "bezahlen.")
    paid: str = "0.00"
    due: Optional[date] = None
    overdue: bool = False
    events: list[EventOut] = []
    #: Was ich mit dem Geld tun darf: Zahlung erfassen · Rest ausbuchen · Überzahlung behalten.
    may_pay: bool = False
    may_write_off: bool = False
    may_keep: bool = False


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


# ---------------------------------------------------------------------------
# Bankdatei (E3) – camt.054 / camt.053
# ---------------------------------------------------------------------------

BankState = Literal["matched", "known", "unmatched"]


class BankInvoiceOut(BaseModel):
    """Die Rechnung, der eine Gutschrift zugeordnet ist (bzw. die ihre Referenz nennt)."""
    number: str = Field(description="Die Rechnungsnummer (Objektnummer des Rechnungspapiers, 9 Stellen).")
    order_object_id: int = Field(description="Der Auftrag der Rechnung (Objektnummer).")
    party: PartyOut = Field(description="Die Partei der Rechnung.")
    open: str = Field(description="Was vor dieser Gutschrift offen ist, in CHF (Gutschriften davor in "
                                  "derselben Datei abgezogen).")


class BankRow(BaseModel):
    """Eine Gutschrift der Bankdatei und ihre Zuordnung."""
    key: str = Field(description="Die Referenz der Bank – fest je Gutschrift; gebucht wird sie als "
                                 "Referenz der Zahlung.")
    day: date = Field(description="Valuta, sonst Buchungsdatum.")
    amount: str = Field(description="Der Betrag der Gutschrift (Dezimalzahl, Punkt).")
    currency: str = Field(description="Die Währung (ISO 4217), wie in der Datei.")
    reference: Optional[str] = Field(None, description="Die strukturierte Referenz (RF… oder QR-Referenz), "
                                                       "wie in der Datei.")
    debtor: Optional[str] = Field(None, description="Der Name des Zahlers aus der Datei.")
    state: BankState = Field(description="'matched' (zugeordnet – wird gebucht) · 'known' (schon "
                                         "erfasst) · 'unmatched' (ohne Zuordnung, Grund in `reason`).")
    reason: Optional[str] = Field(None, description="Warum ohne Zuordnung – ein Satz.")
    invoice: Optional[BankInvoiceOut] = Field(None, description="Die Rechnung der Referenz, wenn es sie "
                                                                "bei dieser Gesellschaft gibt.")


class BankFileOut(BaseModel):
    """**Die Bankdatei** – je Gutschrift eine Zeile; nach «Übernehmen» wie viele gebucht sind und das
    Dokument «Bankauszug»."""
    rows: list[BankRow] = Field(default_factory=list, description="Die Gutschriften in der Reihenfolge der Datei.")
    booked: int = Field(0, description="Wie viele Gutschriften eben gebucht wurden (Vorschau: 0).")
    document_object_id: Optional[int] = Field(None, description="Das Dokument «Bankauszug» an der "
                                                                "Gesellschaft (Vorschau: leer).")
