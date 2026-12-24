"""Die Lieferantenrechnung, die Einfuhr und die Ausgaben (Neubau E6-1, E6-2, ``services/expenses``)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field

from ..domain import cost_kinds as _ck
from ..domain import money as _m
from ..domain.words import either as _either
from . import money as _money
from .money import EventOut, OpenSumOut, PartyOut

_KINDS = ", ".join(f"`{k}` ({w})" for k, w in _m.BILL_KINDS.items())
_CODES = ", ".join(f"`{k}` ({w})" for k, w in _m.PURCHASE_CODES.items() if k not in _m.TAX_ONLY)
_COST_KINDS = ", ".join(f"`{k}` ({c.word})" for k, c in _ck.KINDS.items() if not c.retired)


class BillLineIn(BaseModel):
    """Eine Position, wie sie auf der Rechnung des Lieferanten steht."""

    kind: str = Field(max_length=10, description=f"Die Art: {_KINDS}. An der Gesellschaft nur `cost`; Ware ist "
                      "Material für einen Auftrag; Bezugskosten (Fracht, Zoll, Transportversicherung) gehen in den "
                      "Einstand der Ware desselben Auftrags.")
    text: str = Field(max_length=500, description="Was es ist, wie auf der Rechnung (höchstens 500 Zeichen).")
    quantity: str = Field("1", max_length=20, description="Die Menge, nicht 0, höchstens drei Nachkommastellen; "
                          "leer = 1.")
    unit: Optional[str] = Field(None, max_length=20, description=f"Die Einheit: {_either(_m.UNITS)}; leer = "
                                f"{_m.DEFAULT_UNIT}.")
    price: str = Field(max_length=20, description="Der Preis je Einheit NETTO (ohne MWST) in der Währung der "
                       "Rechnung («420.00»); negativ für einen Rabatt oder eine Gutschrift des Lieferanten.")
    tax_code: str = Field(max_length=20, description=f"Der Steuersatz auf der Rechnung: {_CODES}. Ein Lieferant im "
                          "Ausland stellt keine Schweizer MWST (ausser an der Firma steht seine Schweizer "
                          "MWST-Nummer CHE-…, dann gilt sie): Ware `none` (die Einfuhrsteuer kommt mit der "
                          "Veranlagungsverfügung), eine Leistung `acquisition` (Bezugsteuer, abgeleitet, Steuer 0) "
                          "oder `none`, die Fracht über die Grenze `none` (sie ist befreit).")
    order: Optional[int] = Field(None, description="Nur an einem Auftrag: die Objektnummer des Auftrags, zu dem diese Position "
                                 "gehört, wenn die Rechnung mehrere Aufträge betrifft (dieselbe Gesellschaft); leer = der "
                                 "Auftrag, an dem gebucht wird. Bezugskosten ohne Angabe folgen der Ware dieser Rechnung nach "
                                 "Wert.")


class BillTaxIn(BaseModel):
    """Die MWST eines Satzes, wie sie auf der Rechnung gedruckt ist."""

    code: str = Field(max_length=20, description=f"Der Satz: {_CODES} – zu ihm gibt es eine Position.")
    tax: str = Field(max_length=20, description="Die MWST dieses Satzes, wie gedruckt («32.00»). Weicht sie um "
                     "mehr als 0.05 von der gerechneten ab, kommt ein Hinweis – gebucht wird, was gedruckt ist. Zu "
                     "`none` und `acquisition` nur 0.")


class BillIn(BaseModel):
    """**Eine Lieferantenrechnung buchen** – aus dem abgelegten Papier (Art «Lieferantenrechnung»)."""

    document: Optional[int] = Field(None, description="Die Objektnummer des Dokuments «Lieferantenrechnung» – "
                                    "abgelegt, nicht gelöscht, noch nicht gebucht. Liegt es noch nicht ab: zuerst "
                                    "das Dokument ablegen.")
    party: Optional[int] = Field(None, description="Die Objektnummer des Lieferanten – eine fremde Firma (zuerst "
                                 "über ihre MWST-Nummer suchen) oder eine Person; nie eine unserer Gesellschaften.")
    number: str = Field(max_length=60, description="Die Nummer der Rechnung, wie der Lieferant sie druckt "
                        "(höchstens 60 Zeichen) – je Lieferant nur einmal (sonst 409 `duplicate`).")
    day: Optional[date] = Field(None, description="Das Datum der Rechnung (Steuerpunkt), nicht in der Zukunft.")
    due_on: Optional[date] = Field(None, description=f"Fällig am – wie auf der Rechnung; leer = Datum + "
                                   f"{_m.BILL_DUE_DAYS} Tage.")
    currency: str = Field(_m.HOME_CURRENCY, max_length=3, description="Die Währung der Rechnung (ISO, z. B. CHF, "
                          "EUR, USD). In Fremdwährung gilt der Monatskurs des Rechnungsdatums – fehlt er, 409 `rate`.")
    lines: list[BillLineIn] = Field(default_factory=list, description="Die Positionen (mindestens eine).")
    taxes: list[BillTaxIn] = Field(default_factory=list, description="Die gedruckte MWST je Satz; ein Satz ohne "
                                   "Eintrag wird gerechnet.")
    reason: Optional[str] = Field(None, max_length=_m.REASON_MAX, description="Der Grund – Pflicht, wenn die Summe "
                                  "unter 0 ist (Gutschrift des Lieferanten: Rücksendung, Preisnachlass).")
    pay_reference: Optional[str] = Field(None, max_length=40, description="Die Zahlungsreferenz aus dem Zahlteil "
                                         "der Rechnung: eine QR-Referenz (27 Ziffern, die letzte ist die Prüfziffer, "
                                         "z. B. «21 00000 00003 13947 14300 09017») oder eine Creditor Reference "
                                         "(«RF18 5390 0754 7034»); Leerzeichen gleich. Die Prüfziffer wird geprüft. "
                                         "Über sie findet die Belastung der Bankdatei diese Rechnung; leer = keine "
                                         "(dann bezahlt man von Hand). Eine Mitteilung wie «Rechnung 4711» ist "
                                         "keine Referenz.")


class CompanyBillIn(BillIn):
    """**Eine Lieferantenrechnung an der Gesellschaft buchen** – Kosten ohne Auftrag, mit Kostenart."""

    cost_kind: Optional[str] = Field(None, max_length=60, description=f"Wofür das Geld ging: {_COST_KINDS}.")


class ImportIn(BaseModel):
    """**Eine Einfuhr buchen** – aus der Veranlagungsverfügung (Art «Veranlagungsverfügung Einfuhr»): die
    Einfuhrsteuer, die der Spediteur oder das BAZG belastet."""

    document: Optional[int] = Field(None, description="Die Objektnummer des Dokuments «Veranlagungsverfügung "
                                    "Einfuhr» – abgelegt, nicht gelöscht, noch nicht gebucht; sonst zuerst "
                                    "das Dokument ablegen.")
    party: Optional[int] = Field(None, description="Die Objektnummer dessen, der die Einfuhrsteuer belastet – der "
                                 "Spediteur (eine fremde Firma) oder das BAZG; nie eine unserer Gesellschaften.")
    number: str = Field(max_length=60, description="Die Nummer der Veranlagungsverfügung, wie gedruckt (höchstens "
                        "60 Zeichen) – je Partei nur einmal (sonst 409 `duplicate`).")
    day: Optional[date] = Field(None, description="Das Datum der Veranlagungsverfügung (Steuerpunkt), nicht in der "
                                "Zukunft.")
    due_on: Optional[date] = Field(None, description=f"Fällig am – wie auf der Rechnung des Spediteurs bzw. der ZAZ; "
                                   f"leer = Datum + {_m.BILL_DUE_DAYS} Tage.")
    tax: Optional[str] = Field(None, max_length=20, description="Die Einfuhrsteuer in CHF, wie auf der Verfügung "
                               "(«82.42»), über 0, Rappen genau. Immer in Franken.")


class CompanyImportIn(ImportIn):
    """**Eine Einfuhr an der Gesellschaft buchen** – ohne Auftrag, mit Kostenart."""

    cost_kind: Optional[str] = Field(None, max_length=60, description=f"Wofür die Einfuhr war: {_COST_KINDS}.")


class BillRowOut(BaseModel):
    code: str
    rate: str
    word: str
    net: str
    tax: str
    gross: str


class AccountNoteOut(BaseModel):
    """Das Konto auf der Rechnung kennt das ERP bei diesem Lieferanten noch nicht."""

    changed: bool = Field(description="Ja: der Lieferant hatte bisher andere Konten (Warnung, vor dem Zahlen anrufen). Nein: es ist "
                                      "noch keines bekannt.")
    text: str


class BillPreviewOut(BaseModel):
    """Die Vorschau einer Lieferantenrechnung – nichts gespeichert."""

    rows: list[BillRowOut]
    net: str
    tax: str
    gross: str
    currency: str
    hints: list[str] = Field(default_factory=list, description="Hinweise: gedruckte MWST weicht ab, Total weicht "
                             "vom gelesenen Gesamtbetrag ab.")
    party_hint: Optional[str] = Field(None, description="Ein Hinweis zum Lieferanten: sein Sitz ist unbekannt (keine "
                                      "MWST-Nummer bzw. Anschrift) – keine Sperre.")
    account_note: Optional[AccountNoteOut] = Field(None, description="Das gelesene Konto ist bei diesem Lieferanten neu – keine "
                                                   "Sperre; leer = es ist bekannt oder keines gelesen.")
    due_on: date
    rate_line: Optional[str] = None
    chf: Optional[str] = Field(None, description="In Fremdwährung: das Total in Franken.")
    acquisition: Optional[str] = Field(None, description="Mit Bezugsteuer: «Bezugsteuer 8.1 % CHF 178.20, gleich "
                                       "hoch als Vorsteuer» – abgeleitet, nicht gespeichert.")


class LineOrderOut(BaseModel):
    object_id: int
    name: Optional[str] = None


class BillPositionOut(BaseModel):
    """Eine gebuchte Position einer Lieferantenrechnung."""

    line: int
    kind: str
    word: str
    text: str
    net: str = Field(description="Netto in der Währung der Rechnung.")
    order: Optional[LineOrderOut] = Field(None, description="Der Auftrag, zu dem sie gehört – leer: der, an dem die Rechnung "
                                          "gebucht ist.")


class LineOrderIn(BaseModel):
    """**Eine Position gehört zu einem anderen Auftrag** – nur die Kosten wandern, die Rechnung bleibt."""

    order: Optional[int] = Field(None, description="Die Objektnummer des Auftrags derselben Gesellschaft; leer = wieder der "
                                 "Auftrag, an dem die Rechnung gebucht ist.")


class BillOut(BaseModel):
    """Eine gebuchte Lieferantenrechnung (bzw. Einfuhr) am Beleg."""

    id: int
    kind: str = Field(description="`supplier_invoice` (Lieferantenrechnung) oder `import` (Einfuhr).")
    word: str
    acquisition: Optional[str] = Field(None, description="Die abgeleitete Bezugsteuer als Satz, sonst leer.")
    number: Optional[str] = None
    pay_reference: Optional[str] = Field(None, description="Die Zahlungsreferenz, wie gezeigt (in Gruppen) – nur an "
                                         "einer Lieferantenrechnung, sonst leer.")
    journal_no: int
    doc_date: date
    due_on: Optional[date] = None
    gross: str
    open: str
    state: str
    document_object_id: Optional[int] = None
    reason: Optional[str] = None
    rate_line: Optional[str] = None
    lines: list[BillPositionOut] = Field(default_factory=list, description="Die Positionen – nur an einem Auftrag.")


class ExpenseVoucherOut(BaseModel):
    """Ein Lieferant an einem Ort (Auftrag bzw. Gesellschaft und Kostenart)."""

    voucher: int
    party: PartyOut
    cost_kind: Optional[str] = None
    cost_word: Optional[str] = None
    currency: str
    open: str
    paid: str
    state: str
    state_word: str
    due_on: Optional[date] = None
    bills: list[BillOut]
    events: list[EventOut]
    may_pay: bool = False
    pay_amount: Optional[str] = None
    may_write_off: bool = False
    may_keep: bool = False
    may_move: bool = Field(False, description="Darf eine Position zu einem anderen Auftrag.")


class SupplierHintOut(BaseModel):
    """Der vorgeschlagene Lieferant einer gelesenen Rechnung."""

    object_id: int
    name: str
    why: str = Field(description="Woher der Vorschlag kommt, z. B. «gleiche MWST-Nummer CHE-123.456.788».")


class BillReadOut(BaseModel):
    """Was von einem Dokument «Lieferantenrechnung» gelesen ist – die Vorbelegung des Dialogs."""

    reference: Optional[str] = None
    billed_on: Optional[str] = None
    due_on: Optional[str] = None
    amount: Optional[str] = None
    currency: Optional[str] = None
    party_name: Optional[str] = None
    party_uid: Optional[str] = None
    iban: Optional[str] = None
    pay_reference: Optional[str] = Field(None, description="Die Zahlungsreferenz (QRR oder RF…), gelesen und mit "
                                         "geprüfter Prüfziffer – sonst leer.")
    net_normal: Optional[str] = None
    tax_normal: Optional[str] = None
    net_reduced: Optional[str] = None
    tax_reduced: Optional[str] = None
    net_lodging: Optional[str] = None
    tax_lodging: Optional[str] = None
    net_none: Optional[str] = None


class OpenBillDocOut(BaseModel):
    """Ein Dokument «Lieferantenrechnung», das hier auf das Buchen wartet."""

    object_id: int
    name: str
    created_at: datetime
    read: BillReadOut
    doubts: dict[str, str] = Field(default_factory=dict, description="Was zu prüfen ist, je Feld der Maske ein Satz "
                                   "(`lines`: die Beträge gehen nicht auf und sind leer; `currency`). Leer = das "
                                   "Gelesene geht auf.")
    supplier: Optional[SupplierHintOut] = Field(None, description="Der Lieferant, den das ERP aus MWST-Nummer, IBAN "
                                                "oder Name erkennt – nur wenn es genau einer ist.")
    cost_kind: Optional[str] = Field(None, description="An der Gesellschaft: die Kostenart der letzten Rechnung dieses "
                                     "Lieferanten, als Vorschlag.")
    account_note: Optional[AccountNoteOut] = Field(None, description="Das gelesene Konto ist beim vorgeschlagenen Lieferanten neu – "
                                                   "leer = es ist bekannt oder keines gelesen.")


class ImportReadOut(BaseModel):
    """Was von einer Veranlagungsverfügung Einfuhr gelesen ist – die Vorbelegung des Dialogs."""

    reference: Optional[str] = None
    date: Optional[str] = None
    import_tax: Optional[str] = None


class OpenImportDocOut(BaseModel):
    """Ein Dokument «Veranlagungsverfügung Einfuhr», das hier auf das Buchen wartet."""

    object_id: int
    name: str
    created_at: datetime
    read: ImportReadOut


class LandedRowOut(BaseModel):
    """Der Einstand einer Ware in Franken."""

    line: int
    text: str
    quantity: str
    unit: str
    party: PartyOut
    net_chf: str = Field(description="Netto in Franken (Kurs ihrer Rechnung).")
    share: str = Field(description="Ihr Anteil an den Bezugskosten, nach Wert verteilt.")
    landed: str = Field(description="Einstand = Netto in Franken + Anteil.")


class LandedOut(BaseModel):
    """Der Einstand je Ware eines Auftrags – abgeleitet, nie gespeichert."""

    rows: list[LandedRowOut] = Field(default_factory=list)
    costs: str
    total: str
    note: Optional[str] = None


class ElsewhereOut(BaseModel):
    """Eine Position, die zu diesem Auftrag gehört, deren Rechnung aber an einem anderen gebucht ist."""

    line: int
    text: str
    chf: str = Field(description="Was davon zu diesem Auftrag gehört, netto in Franken.")
    order: int = Field(description="Der Auftrag, an dem die Rechnung gebucht ist.")
    number: Optional[str] = None
    document_object_id: Optional[int] = None
    party: PartyOut


class ExpensesOut(BaseModel):
    """Der Teil «Ausgaben» an einem Auftrag."""

    vouchers: list[ExpenseVoucherOut] = Field(default_factory=list)
    documents: list[OpenBillDocOut] = Field(default_factory=list)
    imports: list[OpenImportDocOut] = Field(default_factory=list)
    landed: Optional[LandedOut] = None
    elsewhere: list[ElsewhereOut] = Field(default_factory=list)
    may_book: bool = False


class CostKindOut(BaseModel):
    kind: str
    word: str
    hint: Optional[str] = None
    vouchers: list[ExpenseVoucherOut]


class CompanyExpensesOut(BaseModel):
    """Der Teil «Ausgaben» an der Gesellschaft – je Kostenart."""

    company: int
    kinds: list[CostKindOut]
    documents: list[OpenBillDocOut]
    imports: list[OpenImportDocOut] = Field(default_factory=list)
    may_book: bool = False


class PayableOut(BaseModel):
    voucher: int
    bill: int
    number: Optional[str] = None
    place: int
    party: PartyOut
    doc_date: date
    due_on: date
    overdue: bool
    open: str
    currency: str
    document_object_id: Optional[int] = None


class PayablesOut(BaseModel):
    """Offene Lieferantenrechnungen einer Gesellschaft – fällige zuerst, in Seiten."""

    company: int
    items: list[PayableOut]
    sums: list[OpenSumOut]
    next: Optional[str] = None


class OutReverseIn(BaseModel):
    """**Gegenbuchen** an einem Ausgabe-Beleg – eine falsch erfasste Zahlung, Ausbuchung, Überzahlung oder Einfuhr."""

    event: int = Field(description="Die Nummer des Geldereignisses (aus `events`), das aufgehoben wird – eine "
                       "Zahlung, Ausbuchung, Überzahlung oder Einfuhr; ist die Einfuhr schon bezahlt, zuerst die "
                       "Zahlung. Danach lässt sich dieselbe Veranlagungsverfügung neu buchen.")
    reason: str = Field(min_length=1, max_length=_m.REASON_MAX, description="Was war falsch? (Pflicht)")


_money.MoneyOut.model_rebuild(_types_namespace={"ExpensesOut": ExpensesOut})
