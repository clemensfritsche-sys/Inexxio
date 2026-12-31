"""Geld am Auftrag (Neubau E2): Positionen des Belegs, Vorschau und Freigabe der Rechnung,
Perioden der Gesellschaft (``services/money`` · ``invoices`` · ``periods``)."""

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Literal, Optional

from pydantic import BaseModel, Field

from ..domain import hs as _hs
from ..domain import incoterms as _inco
from ..domain import money as _m
from ..domain import vat_place as _vp
from .common import NamedRef

if TYPE_CHECKING:                      # E6-1: zur Laufzeit setzt ``schemas/expenses`` es ein (``model_rebuild``)
    from .expenses import ExpensesOut

_KINDS = ", ".join(f"'{k}' ({w})" for k, w in _m.LINE_KINDS.items())
_CODES = ", ".join(f"'{c.key}' ({c.word})" for c in _m.CODES.values() if c.taxable)
_FEE_KINDS = ", ".join(f"'{k}' ({w})" for k, w in _m.FEE_KINDS.items())
_REASONS = ", ".join(f"'{k}' ({w})" for k, w in _m.ZERO_REASONS.items())
_METHODS = ", ".join(f"'{k}' ({w})" for k, w in _m.METHODS.items() if k not in (_m.ONLINE, _m.PRIVATE))
_STATES = ", ".join(f"'{k}' ({w})" for k, w in _m.STATES.items())

_UNITS = ", ".join(f"«{u.sign}» ({u.word})" for u in _m.UNITS.values())
ZeroReason = Literal["garantie", "kulanz", "muster", "geschenk"]
LineKind = Literal["goods", "work", "service"]
WorkPlace = Literal["workshop", "site"]
Assembly = Literal["deliver", "attach", "build", "install"]
_PLACES = ", ".join(f"'{k}' ({w})" for k, w in _vp.WORK_PLACES.items())
_ASSEMBLY = ", ".join(f"'{k}' ({w})" for k, w in _vp.ASSEMBLY.items())
_INCOTERMS = ", ".join(f"'{t.key}' ({t.label})" for t in _inco.INCOTERMS)
_KIND_HELP = (f"Was die Position ist: {_KINDS}. Ware = ein Gegenstand wird geliefert; Arbeit = jede Arbeit "
              "(Service, Reparatur, Prüfung, Montage) – im Inland genügt `work` ohne Ort. Mit Bezug zum Ausland "
              "(Lieferadresse oder Sitz ausserhalb CH, LI, Büsingen; `abroad`) braucht eine Arbeit die Antwort auf "
              "«Wo und woran?»: an einem Gegenstand `work` mit `work_place`, nur Planung, Beratung, Schulung "
              "`service`. Spesen, Reise und Transport bekommen die Art der Hauptleistung.")
_PLACE_HELP = (f"Nur bei `work`: der Ort der Arbeit, {_PLACES}. Leer im Inland; mit Bezug zum Ausland Pflicht "
               "(sonst hält das Papier). Beim Kunden heisst: im Land der Lieferadresse.")
_CODE_HELP = (f"Der Steuercode: {_CODES}. Er folgt dem Ort der Leistung (Art der Position, Ort der Arbeit, "
              "Lieferadresse, für die Firma oder privat, Lieferbedingung, Montage): im Inland die Sätze zur "
              "Wahl, sonst steht er fest. Leer = der Vorschlag.")


_HS_HELP = (f"Nur an einer Ware mit Ausfuhr (Code `export`): die Zolltarifnummer – {_hs.RULE}. Leer = noch "
            "keine; ohne sie hält das Papier (Rechnung, Proforma-Rechnung).")
_ORIGIN_HELP = ("Nur an einer Ware mit Ausfuhr: das Ursprungsland, wo die Ware hergestellt ist – ISO-2 in "
                "Grossbuchstaben (CH, DE, AT, IT, FR …). Keine Vorbelegung: ohne Ursprung hält das Papier.")
_WARRANTY_PIECE_HELP = ("E10b, nur bei einer Garantieverlängerung: die Objektnummer des Stücks, dessen Garantie "
                        "diese Position verlängert – es steckt in diesem Auftrag und gehört uns; zusammen mit "
                        "`warranty_months`. Nur an Kunden in CH und LI, Steuercode Normalsatz.")
_WARRANTY_MONTHS_HELP = "E10b, nur bei einer Garantieverlängerung: um wie viele Monate (1–120), zusammen mit `warranty_piece`."
_CLAIM_HELP = ("E13, nur bei einem Garantiefall (Preis 0, Grund «Garantie»): die Nummer des gelieferten Stücks, das "
               "die Garantie oder Gewährleistung deckt – am Tag der Position muss sie noch laufen, sonst «Kulanz».")
_CUSTOMS_HELP = ("Nur an einer Ware mit Ausfuhr und Preis 0: der Wert je Einheit für den Zoll in der Währung des "
                 "Belegs, zwei Nachkommastellen («150.00»). Leer = keiner; bei Preis 0 Pflicht für das Papier.")


#: Das ERP übersetzt keinen freien Text (Mensch und KI lesen es am Feld).
_LANGUAGE_HELP = (", in der Sprache des Belegs (`language` im Abschnitt «Geld»; bei einem neuen Auftrag die Sprache der "
                  "Person) – das ERP übersetzt sie nicht.")


_ARTICLE_HELP = ("Nur an einer Ware, freiwillig: die Nummer des Artikels (9-stellig), der verkauft wird. Auf die Position kommt dann "
                 "nur ein Stück dieses Artikels. Steht auf keinem Papier.")


class LineIn(BaseModel):
    """**Eine Position** am Beleg des Auftrags – Ware oder Arbeit."""

    kind: LineKind = Field(description=_KIND_HELP)
    work_place: Optional[WorkPlace] = Field(None, description=_PLACE_HELP)
    text: str = Field(min_length=1, max_length=500, description="Die Bezeichnung, wie sie auf "
                      "der Rechnung steht (1–500 Zeichen)" + _LANGUAGE_HELP)
    quantity: str = Field("1", max_length=20, description="Die Menge, grösser als 0, höchstens "
                          "drei Nachkommastellen («1», «2.5», «1'000»).")
    unit: Optional[str] = Field(None, max_length=20, description=(
        f"Die Einheit, genau eine aus der Liste: {_UNITS}; leer = «{_m.DEFAULT_UNIT}»."))
    price: str = Field(max_length=20, description="Der Preis je Einheit NETTO in der Währung des Belegs, zwei "
                       "Nachkommastellen («120.00», «1'250.50»); 0 nur mit Grund (`zero_reason`).")
    tax_code: Optional[str] = Field(None, max_length=20, description=_CODE_HELP)
    zero_reason: Optional[ZeroReason] = Field(None, description=f"Nur bei Preis 0, dann Pflicht: "
                                              f"{_REASONS}.")
    hs_code: Optional[str] = Field(None, max_length=20, description=_HS_HELP)
    origin: Optional[str] = Field(None, max_length=2, description=_ORIGIN_HELP)
    customs_value: Optional[str] = Field(None, max_length=20, description=_CUSTOMS_HELP)
    warranty_piece: Optional[int] = Field(None, ge=100_000_001, le=999_999_999, description=_WARRANTY_PIECE_HELP)
    warranty_months: Optional[int] = Field(None, ge=1, le=120, description=_WARRANTY_MONTHS_HELP)
    claim_piece: Optional[int] = Field(None, ge=100_000_001, le=999_999_999, description=_CLAIM_HELP)
    article: Optional[int] = Field(None, ge=100_000_001, le=999_999_999, description=_ARTICLE_HELP)


class LinePatch(BaseModel):
    """**Eine Position ändern** – nur, was mitkommt, ändert sich."""

    kind: Optional[LineKind] = Field(None, description=_KIND_HELP)
    work_place: Optional[WorkPlace] = Field(None, description=_PLACE_HELP)
    text: Optional[str] = Field(None, min_length=1, max_length=500,
                                description="Die Bezeichnung (1–500 Zeichen)" + _LANGUAGE_HELP)
    quantity: Optional[str] = Field(None, max_length=20,
                                    description="Die Menge, grösser als 0 («1», «2.5»).")
    unit: Optional[str] = Field(None, max_length=20, description=(
        f"Die Einheit, genau eine aus der Liste: {_UNITS}; leer = «{_m.DEFAULT_UNIT}»."))
    price: Optional[str] = Field(None, max_length=20,
                                 description="Der Preis je Einheit NETTO in CHF («120.00»).")
    tax_code: Optional[str] = Field(None, max_length=20, description=_CODE_HELP)
    zero_reason: Optional[ZeroReason] = Field(None, description=f"Nur bei Preis 0: {_REASONS}.")
    hs_code: Optional[str] = Field(None, max_length=20, description=_HS_HELP + " Leer (\"\") löscht.")
    origin: Optional[str] = Field(None, max_length=2, description=_ORIGIN_HELP + " Leer (\"\") löscht.")
    customs_value: Optional[str] = Field(None, max_length=20, description=_CUSTOMS_HELP + " Leer (\"\") löscht.")
    warranty_piece: Optional[int] = Field(None, ge=100_000_001, le=999_999_999,
                                          description=_WARRANTY_PIECE_HELP + " null nimmt die Verlängerung weg.")
    warranty_months: Optional[int] = Field(None, ge=1, le=120, description=_WARRANTY_MONTHS_HELP + " null nimmt sie weg.")
    claim_piece: Optional[int] = Field(None, ge=100_000_001, le=999_999_999,
                                       description=_CLAIM_HELP + " null nimmt das Stück weg.")
    article: Optional[int] = Field(None, ge=100_000_001, le=999_999_999,
                                   description=_ARTICLE_HELP + " null nimmt ihn weg.")


class AbroadIn(BaseModel):
    """**Lieferbedingung und Montage im Ausland** – woraus der Steuercode von Ware und Arbeit folgt."""

    incoterm: Optional[str] = Field(None, max_length=3, description=(
        f"Die Lieferbedingung (Incoterms 2020): {_INCOTERMS}; leer = keine. Mit Ausfuhr (eine Position mit Code "
        "`export`) Pflicht samt Ort – sonst hält jedes Papier. Mit Ware nach DE/AT hält DDP an (INEXXIO wäre "
        "Einführerin) – DAP statt DDP."))
    incoterm_place: Optional[str] = Field(None, max_length=100, description=(
        "Der benannte Ort der Lieferbedingung («Konstanz», «Rorschach»), höchstens 100 Zeichen; nur mit "
        "`incoterm`, mit Ausfuhr Pflicht."))
    assembly: Optional[Assembly] = Field(None, description=(
        f"Nur mit Ware ins Ausland – montieren wir dort: {_ASSEMBLY}. Mit einer Arbeit beim Kunden Pflicht (leer oder "
        "`deliver` hält jedes Papier); ohne solche Arbeit heisst leer «nur geliefert» – steckt die Montage im "
        "Warenpreis, hier sagen. `build` hält in DE/AT jedes Papier. Gilt für alle Waren und Arbeiten des Auftrags."))


class TermsIn(BaseModel):
    """**Die Konditionen des Belegs.**"""

    due_days: int = Field(ge=0, le=365, description="Die Zahlungsfrist in Tagen ab Rechnungsdatum "
                          "(0–365; 0 = sofort).")


_REFERENCE = ("Die Bestellnummer oder Referenz des Kunden (höchstens 60 Zeichen) – steht als «Ihre Referenz» auf diesem Papier "
              "und nirgends sonst; leer = keine Zeile. Vorschlag: `reference` im Abschnitt «Geld».")


class ServiceIn(BaseModel):
    """**Was eine Rechnung beim Freigeben braucht** – das Leistungsdatum oder den Zeitraum, dazu die Referenz des Kunden."""

    reference: Optional[str] = Field(None, max_length=60, description=_REFERENCE)

    service_from: Optional[date] = Field(None, description="Leistungsdatum (allein) bzw. Beginn "
                                         "des Leistungszeitraums; leer = das Rechnungsdatum.")
    service_to: Optional[date] = Field(None, description="Ende des Leistungszeitraums (nicht vor "
                                       "`service_from`); leer = ein Leistungsdatum.")


_OWN = ", ".join(f"'{k}' ({w})" for k, w in _m.OWNERSHIP.items())
_WAYS = ", ".join(f"'{k}' ({w})" for k, w in _m.ACCEPT_WAYS.items() if k != _m.LINK)
_STAGES = ", ".join(f"'{k}' ({w})" for k, w in _m.STAGES.items())
_INVOICE_STATES = ", ".join(f"'{k}' ({w})" for k, w in _m.INVOICE_STATES.items())
_OFFER_STATES = ", ".join(f"'{k}'" for k in _m.OFFER_STATES)
_REASONS = ", ".join(f"'{k}' ({w})" for k, w in _m.REJECT_REASONS.items())


class OfferIn(BaseModel):
    """**Was eine Offerte beim Freigeben braucht** – bis wann sie gilt und, bei der Verrechnung mit
    Anzahlung, die Anzahlung."""

    valid_until: Optional[date] = Field(None, description=(
        f"Gültig bis (nicht vor heute); leer = heute + {_m.OFFER_DAYS} Tage. Danach lässt sie sich nicht "
        "mehr annehmen, und es entsteht die Aufgabe «Offerte nachfassen»."))
    deposit_percent: Optional[int] = Field(None, ge=1, le=100, description=(
        "Nur bei der Verrechnung «Offerte → Anzahlung → Schlussrechnung»: die Anzahlung als Anteil am Total "
        "in Prozent (ganze Zahl 1–100) – höchstens eins von `deposit_percent` und `deposit_amount`; beide "
        "leer = der Anteil der Fassung. Sonst leer lassen."))
    deposit_amount: Optional[str] = Field(None, max_length=20, description=(
        "Nur bei der Verrechnung mit Anzahlung: die Anzahlung als Betrag BRUTTO in CHF («3000.00», "
        "«3'000.00»), höchstens das Total – statt des Anteils."))


class PartIn(ServiceIn):
    """**Eine Anzahlungs- oder Teilrechnung** – ein Anteil des Totals, brutto, verteilt nach den Sätzen."""

    percent: Optional[int] = Field(None, ge=1, le=100, description=(
        "Der Anteil am Total in Prozent (ganze Zahl 1–100) – genau eins von `percent` und `amount`; "
        "bei einer Anzahlung: beide leer = die Anzahlung der angenommenen Offerte (D4)."))
    amount: Optional[str] = Field(None, max_length=20, description=(
        "Der Betrag BRUTTO in CHF («3000.00», «3'000.00») – genau eins von `percent` und `amount`. "
        "Anzahlung und Teilrechnungen zusammen höchstens das Total."))
    sure: bool = Field(False, description=(
        "Ja, wenn die Rückfrage (409 `ask`: dieselbe Anzahlungs- oder Teilrechnung ist in diesen Tagen schon gestellt) "
        "beantwortet ist und es wirklich eine weitere ist."))


_MODES = ", ".join(f"'{k}' ({w})" for k, w in _m.CREDIT_MODES.items())


class CreditLineIn(BaseModel):
    """**Je Position, was gutgeschrieben wird** – eine Menge ODER ein Betrag netto."""

    line: int = Field(description="Die Position (Id aus `lines` des Abschnitts «Geld»), an der Rechnung "
                      "mit Positionen.")
    quantity: Optional[str] = Field(None, max_length=20, description=(
        "Die Menge, grösser als 0, höchstens die noch gutschreibbare (`lines_left`), höchstens drei "
        "Nachkommastellen («1», «0.5») – genau eins von `quantity` und `net`."))
    net: Optional[str] = Field(None, max_length=20, description=(
        "Der Betrag NETTO in der Währung des Belegs («120.00»), höchstens der noch gutschreibbare – genau "
        "eins von `quantity` und `net`."))


class CreditRateIn(BaseModel):
    """**Je Steuercode, was gutgeschrieben wird** – brutto."""

    code: str = Field(max_length=20, description=f"Der Steuercode der Rechnung: {_CODES}.")
    gross: str = Field(max_length=20, description=(
        "Der Betrag BRUTTO in der Währung des Belegs («345.92»), höchstens der Rest dieses Codes "
        "(`credit_left`)."))


class CreditIn(BaseModel):
    """**Eine Gutschrift** zu genau einer gestellten Rechnung des Auftrags (R60)."""

    invoice: str = Field(max_length=20, description="Die Nummer der Rechnung (9 Ziffern, die Objektnummer "
                         "ihres Papiers) – Anzahlungs-, Teil-, Schlussrechnung oder Stornogebühr.")
    mode: Literal["whole", "lines", "rates"] = Field("whole", description=(
        f"Die Form: {_MODES}. 'lines' nur an der Rechnung mit Positionen."))
    lines: list[CreditLineIn] = Field(default_factory=list, description="Nur bei 'lines': je Position Menge "
                                      "oder Betrag netto.")
    rates: list[CreditRateIn] = Field(default_factory=list, description="Nur bei 'rates': je Steuercode der "
                                      "Betrag brutto.")
    reason: str = Field(min_length=1, max_length=_m.REASON_MAX, description=(
        f"Der Grund (Pflicht, höchstens {_m.REASON_MAX} Zeichen), z. B. {', '.join(_m.CREDIT_REASONS)} – er "
        "steht auf dem Papier; frei Geschriebenes in der Sprache des Belegs (`language`), die Beispiele übersetzt das ERP."))


class FeeIn(BaseModel):
    """**Die Rechnung «Stornogebühr»** beim Storno – eine Zeile."""

    text: Optional[str] = Field(None, min_length=1, max_length=500, description=(
        f"Die Bezeichnung auf dem Papier (1–500 Zeichen); leer = «{_m.FEE_TEXT}» bzw. bei der "
        f"Annullierungsentschädigung «{_m.FEE_KINDS[_m.FEE_DAMAGES]}», in der Sprache des Belegs (`language`)."))
    net: str = Field(max_length=20, description="Der Betrag NETTO in der Währung des Belegs, grösser als 0 "
                     "(«500.00»).")
    kind: Optional[str] = Field(None, max_length=20, description=(
        f"Der Rechtsgrund – Pflicht, ohne Vorbelegung: {_FEE_KINDS}. Die Vergütung trägt die MWST der "
        "Leistung; die Annullierungsentschädigung ist kein Entgelt und trägt keine MWST (MWSTG Art. 18 Abs. 2 "
        "Bst. i) – nur, wenn der Kunde vor der Ablieferung zurücktritt und es nicht um geleistete Arbeit geht."))
    tax_code: Optional[str] = Field(None, max_length=20, description=(
        f"Nur bei der Vergütung (`remuneration`) und dort Pflicht – ein Code der Positionen des Auftrags "
        f"(`fee_codes`): {_CODES}. Bei der Annullierungsentschädigung leer."))
    damages: Optional[str] = Field(None, max_length=20, description=(
        "Nur zur Vergütung (`remuneration`), freiwillig: die Annullierungsentschädigung dazu, NETTO in der Währung des Belegs («120.00»). "
        "Sie steht als zweite Zeile ohne MWST auf derselben Rechnung. Leer = nur die Vergütung."))
    reference: Optional[str] = Field(None, max_length=60, description=_REFERENCE)


class ReplaceIn(BaseModel):
    """**Eine Rechnung ersetzen** – Gutschrift über die ganze alte und die neue mit der heutigen Anschrift; Positionen, Preise,
    Steuer, Leistungszeitraum und Kurs bleiben."""

    invoice: str = Field(max_length=20, description="Die Nummer der Rechnung, die ersetzt wird (9 Ziffern) – die Rechnung bzw. "
                         "Schlussrechnung des Auftrags.")
    business: Optional[bool] = Field(None, description="Geht die neue Rechnung an die Firma (true) oder an die Person privat (false)? "
                                     "Leer = wie am Auftrag; nur, wo der Steuercode zur Anschrift passt.")
    reference: Optional[str] = Field(None, max_length=60, description=_REFERENCE)


class CancelIn(BaseModel):
    """**Den Auftrag stornieren** – jede Rechnung mit Rest wird ganz gutgeschrieben, auf Wunsch eine Rechnung
    «Stornogebühr»; nicht zurückzunehmen. Der erste Auftrag einer Wiederholung beendet mit seinem Storno die ganze
    Wiederholung; schon angelegte Aufträge bleiben."""

    reason: str = Field(min_length=1, max_length=200, description="Der Grund (Pflicht, 1–200 Zeichen) – "
                        "intern; auf den Gutschriften steht «Storno».")
    fee: Optional[FeeIn] = Field(None, description="Die Stornogebühr; leer = ohne.")


class ReminderIn(BaseModel):
    """**Eine Mahnung** zu einer überfälligen Rechnung – die Stufe ergibt sich (1–3)."""

    invoice: str = Field(max_length=20, description="Die Nummer der Rechnung (9 Ziffern).")


class PauseIn(BaseModel):
    """**«Nicht mahnen bis»** an einer offenen Rechnung – oder, ohne Tag, wieder mahnen."""

    invoice: str = Field(max_length=20, description="Die Nummer der Rechnung (9 Ziffern).")
    until: Optional[date] = Field(None, description="Bis und mit diesem Tag wird nicht gemahnt (ab heute, höchstens ein "
                                  "Jahr voraus); leer = ab jetzt wieder mahnen.")
    reason: Optional[str] = Field(None, max_length=200, description="Warum nicht gemahnt wird, z. B. "
                                  "«Zahlungsvereinbarung in drei Raten» – mit `until` Pflicht.")


class RefundIn(BaseModel):
    """**Eine Rückzahlung erfassen** – Geld geht an die Partei zurück; nur bei «überzahlt»."""

    amount: str = Field(max_length=20, description="Der Betrag BRUTTO, grösser als 0, höchstens die "
                        "Überzahlung (`refund_amount`, vorbelegt).")
    day: Optional[date] = Field(None, description="Der Tag, an dem das Geld hinausging, nicht in der "
                                "Zukunft; leer = heute.")
    method: str = Field(max_length=10, description=f"Der Weg: {_METHODS}. Eine Kartenzahlung online wird "
                        "mit «Mit Karte erstatten» erstattet – das ERP bucht sie, wenn der Zahlungsdienst meldet.")
    payee: Optional[int] = Field(None, description="Die Objektnummer, wer das Geld bekommt – eine Person "
                                 "oder eine Firma; leer = wer zuletzt bezahlt hat (`refund_payee`).")
    reference: Optional[str] = Field(None, max_length=80, description="Die Referenz der Bank (höchstens 80 "
                                     "Zeichen), eindeutig je Gesellschaft; leer = keine.")
    chf: Optional[str] = Field(None, max_length=20, description="Nur in Fremdwährung (EUR): der Betrag, den die "
                               "Bank in CHF gutschrieb bzw. belastete («838.12») – Pflicht bei einer Überweisung, bei "
                               "bar und Karte am Terminal, wenn bekannt (sonst gilt der Monatskurs); daraus der Kurs der "
                               "Rückzahlung (CHF ÷ Betrag, Quelle «Bank» bzw. «Karte») – geht eine Vorauszahlung mit "
                               "Schweizer MWST zurück, gilt der Kurs ihrer Quittung. In CHF leer.")


class CardRefundIn(BaseModel):
    """**Mit Karte erstatten** (E5 Runde 2, E2) – über den Zahlungsdienst; gebucht wird erst, wenn er es meldet."""

    payment: int = Field(description="Die Kartenzahlung, die erstattet wird: die Id des Geldereignisses "
                         "(`events[].id`, Weg `online`, `can_card_refund`).")
    amount: str = Field(max_length=20, description="Der Betrag BRUTTO, grösser als 0 – Teilbetrag erlaubt; "
                        "höchstens `events[].card_refund_left` dieser Zahlung (vorbelegt).")
    key: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9-]+$",
                     description="Der Schlüssel des Dialogs (8–64 Zeichen, Buchstaben, Ziffern, Bindestrich, z. B. "
                     "eine UUID), gewählt beim Öffnen: derselbe Schlüssel noch einmal erstattet nie ein zweites Mal; nach einer Abweisung "
                     "einen neuen wählen.")


class InvoiceIn(PartIn):
    """**Ein Papier aus dem Geld in einer Mail** – Rechnung, Offerte, Anzahlungs- oder Teilrechnung wird
    mit der Mail freigegeben, ihr Papier hängt daran."""

    order: int = Field(description="Die Objektnummer des Auftrags, der das Papier stellt.")
    paper: Literal["invoice", "offer", "deposit", "partial", "credit", "cancel", "replace", "reminder"] = Field(
        "invoice", description=(
            "Was die Mail freigibt: 'invoice' (Rechnung bzw. Schlussrechnung), 'offer' (Offerte, mit "
            "`valid_until`; bei der Verrechnung mit Anzahlung nennen `percent` oder `amount` deren "
            "Anzahlung, leer = der Anteil der Fassung), 'deposit' (Anzahlungsrechnung; leer = die Anzahlung "
            "der angenommenen Offerte) oder 'partial' (Teilrechnung) – die beiden mit `percent` oder "
            "`amount` –, 'credit' (Gutschrift, mit `credit`), 'cancel' (Storno – alle "
            "seine Papiere, mit `cancel`), 'replace' (Rechnung ersetzen – die neue Rechnung und die Gutschrift, "
            "mit `replace`) oder 'reminder' (Mahnung, mit `reminder`)."))
    valid_until: Optional[date] = Field(None, description="Nur bei 'offer': gültig bis; leer = heute + "
                                        f"{_m.OFFER_DAYS} Tage.")
    credit: Optional[CreditIn] = Field(None, description="Nur bei 'credit': die Gutschrift.")
    cancel: Optional[CancelIn] = Field(None, description="Nur bei 'cancel': der Storno.")
    replace: Optional[ReplaceIn] = Field(None, description="Nur bei 'replace': welche Rechnung ersetzt wird.")
    reminder: Optional[ReminderIn] = Field(None, description="Nur bei 'reminder': die Rechnung.")


class CurrencyIn(BaseModel):
    """**Die Währung des Auftrags** (E5b-1) – vorbelegt aus dem Land der Rechnungsanschrift, änderbar bis zum ersten
    Papier."""

    currency: Literal["CHF", "EUR"] = Field(description="CHF oder EUR (der QR-Zahlteil kennt nur sie). Die Preise "
                                            "bleiben Zahlen – sie werden nicht umgerechnet. Fest ab dem ersten Papier "
                                            "(Offerte, Rechnung, Quittung).")


class LanguageIn(BaseModel):
    """**Die Sprache der Papiere eines Auftrags** – vorbelegt mit der Sprache der Person, jederzeit änderbar."""

    language: Literal["de", "fr", "en", "it"] = Field(description=(
        "Die Sprache der nächsten Papiere und ihrer Mails: 'de' Deutsch, 'fr' Französisch, 'en' Englisch, 'it' Italienisch. "
        "Ausgestellte Papiere bleiben. Das ERP übersetzt nur seine eigenen Wörter – die Positionen schreibst du in dieser "
        "Sprache."))


class MailWordsOut(BaseModel):
    """**Womit eine Mail zu einem Papier beginnt** – in der Sprache des Belegs; die Person ändert es in der Eingabe."""

    hello: str = Field(description="Die Anrede mit dem Namen («Bonjour Anne Dupont»).")
    receipt: str = Field(description="Das Wort «Quittung» für den Betreff.")
    leads: dict[str, str] = Field(description="Der erste Satz je Papier; {name} ist der Auftrag, {invoice} die Rechnung.")


class RateIn(BaseModel):
    """**Einen Kurs eintragen** (E5b-1) – das ESTV-Monatsmittel einer Währung für einen Monat; eine Berichtigung ist
    ein neuer Eintrag für denselben Monat (der jüngste gilt)."""

    currency: str = Field(min_length=3, max_length=3, pattern=r"^[A-Z]{3}$",
                          description="Die Währung (ISO 4217, drei Grossbuchstaben, nicht CHF), z. B. «EUR».")
    month: date = Field(description="Der Monat – sein Erster («2027-03-01»), höchstens der nächste.")
    rate: str = Field(max_length=20, description="Der Kurs: Franken für 1 Einheit der Währung, über 0, höchstens "
                      "6 Nachkommastellen («0.94», «0.931400») – das ESTV-Monatsmittel, publiziert um den 25. des "
                      "Vormonats.")


class RateMonthOut(BaseModel):
    month: date
    words: str = Field(description="«März 2027».")
    rate: Optional[str] = Field(None, description="Der geltende Kurs (der jüngste Eintrag) – leer: fehlt.")
    corrected: int = Field(0, description="Wie oft er berichtigt wurde.")
    entered: Optional[datetime] = None


class RateCurrencyOut(BaseModel):
    currency: str
    months: list[RateMonthOut] = []


class RatesOut(BaseModel):
    """**Die Kurse** – je Währung die letzten zwölf Monate und der nächste (nur Admin)."""
    currencies: list[RateCurrencyOut] = []
    next: date = Field(description="Der späteste Monat, für den sich ein Kurs eintragen lässt.")
    source: str
    hint: str


class OwnershipIn(BaseModel):
    """**Die Eigentumswahl am Beleg** (R15) – Pflicht, sobald eine Position Ware ist."""

    ownership: Literal["party", "us"] = Field(description=(
        f"Wohin das Eigentum an der Ware geht: {_OWN}. Änderbar bis zur Zusage; steht nicht auf dem Papier."))


class AcceptIn(BaseModel):
    """**Eine Zusage von Hand erfassen** – die Partei hat die aktuelle Offerte angenommen."""

    name: str = Field(min_length=1, max_length=200, description="Wer zugesagt hat – der Name, wie er "
                      "gesagt oder geschrieben hat (1–200 Zeichen).")
    person: Optional[int] = Field(None, description="Die Objektnummer der Person, die zugesagt hat; "
                                  "leer = die Partei des Auftrags.")
    via: Literal["mail", "phone", "letter", "site"] = Field(description=f"Wie: {_WAYS}.")
    document: Optional[int] = Field(None, description="Die Objektnummer eines Dokuments, das die Zusage "
                                    "belegt (die unterschriebene Bestellung); leer = keins.")


class AcceptLinkIn(BaseModel):
    """**Eine Offerte über ihren Link annehmen.**"""

    name: str = Field(min_length=1, max_length=200, description="Ihr Name (Pflicht, 1–200 Zeichen) – "
                      "mit ihm nehmen Sie die Offerte an.")


class WithdrawLinkIn(BaseModel):
    """**Einen online geschlossenen Vertrag widerrufen** – «Widerruf bestätigen»."""

    name: str = Field(min_length=1, max_length=200, description="Ihr Name (Pflicht, 1–200 Zeichen).")
    lang: Optional[Literal["de", "fr", "en", "it"]] = Field(
        None, description="Die Sprache der Seite – die der Erklärung und der Bestätigung; leer = Deutsch.")


class RejectLinkIn(BaseModel):
    """**Eine Offerte über ihren Link ablehnen** – der Grund ist freiwillig."""

    name: str = Field(min_length=1, max_length=200, description="Ihr Name (Pflicht, 1–200 Zeichen).")
    reason: Optional[Literal["price", "date", "competitor", "postponed", "other"]] = Field(
        None, description=f"Der Grund (freiwillig): {_REASONS}.")
    note: Optional[str] = Field(None, max_length=_m.REJECT_NOTE_MAX, description=(
        f"Ein Satz dazu (freiwillig, höchstens {_m.REJECT_NOTE_MAX} Zeichen)."))


class RejectIn(RejectLinkIn):
    """**Eine Ablehnung von Hand erfassen** – die Partei lehnt die aktuelle Offerte ab (der Auftrag bleibt)."""

    name: str = Field(min_length=1, max_length=200, description="Wer abgelehnt hat – der Name, wie er "
                      "gesagt oder geschrieben hat (1–200 Zeichen).")
    person: Optional[int] = Field(None, description="Die Objektnummer der Person, die abgelehnt hat; "
                                  "leer = die Partei des Auftrags.")
    via: Literal["mail", "phone", "letter", "site"] = Field(description=f"Wie: {_WAYS}.")


class PeriodIn(BaseModel):
    """**Eine Periode schliessen** – nur vorwärts."""

    until: date = Field(description="Abgeschlossen bis zu diesem Tag – das Ende eines Monats "
                        "(«2026-12-31»), später als der bisherige Abschluss.")


class PaymentIn(BaseModel):
    """**Eine Zahlung erfassen** – Geld kam zum Beleg des Auftrags herein (E3)."""

    amount: str = Field(max_length=20, description="Der Betrag BRUTTO in der Währung des Auftrags (`currency`), "
                        "grösser als 0, zwei Nachkommastellen («1037.76», «1'000.00»); vorbelegt ist, was offen ist.")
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
    chf: Optional[str] = Field(None, max_length=20, description="Nur in Fremdwährung (EUR): der Betrag, den die "
                               "Bank in CHF gutschrieb bzw. belastete («838.12») – Pflicht bei einer Überweisung, bei "
                               "bar und Karte am Terminal, wenn bekannt (sonst gilt der Monatskurs); daraus der Kurs der "
                               "Zahlung (CHF ÷ Betrag, Quelle «Bank» bzw. «Karte») – eine Vorauszahlung mit Schweizer "
                               "MWST rechnet immer mit dem Monatskurs der ESTV, der Betrag bleibt festgehalten. In CHF leer.")
    sure: bool = Field(False, description="Ja, wenn die Rückfrage (409 `ask`: derselbe Betrag ist in diesen Tagen schon gebucht) "
                                          "beantwortet ist und es wirklich eine zweite Zahlung ist.")


class PaymentOutIn(PaymentIn):
    """**Eine Zahlung an einen Lieferanten erfassen** – auf Wunsch an eine bestimmte Lieferantenrechnung."""

    method: str = Field(max_length=10, description=f"Der Weg: {_METHODS}, dazu '{_m.PRIVATE}' ({_m.METHODS[_m.PRIVATE]}): "
                        "jemand hat aus der eigenen Tasche bezahlt – dann nennt `payer`, wer.")

    pays: Optional[int] = Field(None, description="Die Lieferantenrechnung oder Einfuhr, die sie bezahlt – ihr `id` aus den "
                                "`bills` dieses Lieferanten; leer = der Reihe nach, die älteste zuerst.")


class WriteOffIn(BaseModel):
    """**Den Rest ausbuchen** – der offene Rest je Steuersatz (Entgeltsminderung)."""

    reason: str = Field(min_length=1, max_length=_m.REASON_MAX, description="Der Grund (Pflicht, "
                        f"höchstens {_m.REASON_MAX} Zeichen), z. B. {', '.join(_m.WRITEOFF_REASONS)}.")
    day: Optional[date] = Field(None, description="Der Tag der Ausbuchung, nicht in der Zukunft; "
                                "leer = heute.")


class KeepIn(BaseModel):
    """**Die Überzahlung behalten** – das Zuviel wird Entgelt, je Steuersatz."""

    day: Optional[date] = Field(None, description="Der Tag, nicht in der Zukunft; leer = heute.")


class ConfirmIn(BaseModel):
    """**Bestätigung senden** – eine Mail ohne MWST zu einer Zahlung oder Rückzahlung."""

    again: bool = Field(False, description="«Neu senden»: schon bestätigt, noch einmal (sonst 409 `confirmed`).")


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
    minus: bool = Field(False, description="Steht mit Minus da: eine Gutschrift mindert die Forderung, eine "
                        "Rückzahlung geht hinaus (`money.MINUS`; nur die Anzeige, `gross` bleibt, wie er ist).")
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
    #: Die Gutschrift: die Nummer ihrer Rechnung (E5a).
    credits: Optional[str] = None
    can_card_refund: bool = Field(False, description="An einer Kartenzahlung: «Mit Karte erstatten» geht.")
    card_refund_left: Optional[str] = Field(None, description="An einer Kartenzahlung: was sich von ihr höchstens "
                                            "erstatten lässt (bezahlt − ihre gebuchten und ausgelösten Erstattungen, "
                                            "nie mehr als der Beleg) – der vorbelegte Betrag.")
    card_pending: Optional[str] = Field(None, description="An einer Kartenzahlung: ausgelöste Erstattungen, die "
                                        "der Zahlungsdienst noch nicht gemeldet hat (brutto) – «wird gebucht».")
    confirmed_at: Optional[datetime] = Field(None, description="An einer Zahlung oder Rückzahlung: wann zuletzt "
                                             "eine Bestätigung hinausging (`money.confirmed`) – sonst leer.")
    can_confirm: bool = Field(False, description="«Bestätigung senden» geht (bzw. «Neu senden», wenn schon "
                              "bestätigt) – Recht, E-Mail der Partei, Postfach (`payments.confirm_problem`).")
    confirm_why: Optional[str] = Field(None, description="Warum «Bestätigung senden» nicht geht – nur an einer "
                                       "Zahlung oder Rückzahlung, die man bestätigen dürfte.")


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
    currency: str = Field("CHF", description="Die Währung des Postens (E5b-1) – Summen nie gemischt.")


class OpenSumOut(BaseModel):
    currency: str
    open: str
    count: int


class OpenItemsOut(BaseModel):
    """**Offene Posten** einer eigenen Gesellschaft – die ältesten fälligen zuerst, in Seiten; Summen je Währung."""
    company: int
    items: list[OpenItemOut] = []
    sums: list[OpenSumOut] = Field(default_factory=list, description="Was offen ist, je Währung (über alle Seiten).")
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
    work_place: Optional[str] = Field(None, description=f"Der Ort der Arbeit (nur bei `work`): {_PLACES}.")
    text: str
    quantity: str
    unit: str = Field(description="Die Einheit (Zeichen aus `money.UNITS`).")
    price: str
    tax_code: str
    tax_word: str
    zero_reason: Optional[str] = None
    net: str
    #: Der Satz, der an der Position hält (Preis 0 ohne Grund, Code passt nicht, Zollangaben fehlen) – sonst leer.
    problem: Optional[str] = None
    problem_field: Optional[str] = Field(None, description="Das Feld zum Satz, wo es eines gibt (`hs_code`, "
                                         "`origin`, `customs_value` – E5b-2; `warranty_piece`, `warranty_months`, `tax_code` – E10b); sonst leer.")
    customs: bool = Field(False, description="Die Position fragt nach Zollangaben (Ware mit Ausfuhr, `export`).")
    hs_code: Optional[str] = Field(None, description="Die Zolltarifnummer, wie sie auf dem Papier steht (8426.19).")
    origin: Optional[str] = Field(None, description="Das Ursprungsland (ISO-2).")
    customs_value: Optional[str] = Field(None, description="Der Zollwert je Einheit (nur bei Preis 0).")
    warranty_piece: Optional[int] = Field(None, description="Garantieverlängerung (E10b): das Stück.")
    warranty_months: Optional[int] = Field(None, description="Garantieverlängerung (E10b): um wie viele Monate.")
    claim_piece: Optional[int] = Field(None, description="Garantiefall (E13): das gelieferte Stück, das die Position "
                                       "deckt.")
    article: Optional[NamedRef] = Field(None, description="Der Artikel, der verkauft wird.")
    short: Optional[str] = Field(None, description=(
        "Nur, wenn alles abgeschlossen ist, ich Rechnungen stellen darf und die Position mehr zählt, als gut geliefert ist: die gelieferte Menge («18 Stk»; «0 Stk» nur, wenn sonst etwas zu verrechnen bleibt: dann fällt sie weg). "
        "Dann hält die Schlussrechnung an, bis nachgeliefert oder «Nur Geliefertes verrechnen» gewählt ist."))
    pieces: list[int] = Field(default_factory=list, description="Die Stücke auf dieser Position (E13, S3) – ihre "
                              "Nummern.")


class SplitOut(BaseModel):
    code: str
    rate: str
    word: str
    note: Optional[str] = None
    net: str
    tax: str


class LeftOut(BaseModel):
    """Was je Steuercode einer Rechnung noch gutschreibbar ist."""
    code: str
    rate: str
    word: str
    net: str
    tax: str
    gross: str


class LineLeftOut(BaseModel):
    """Was an einer Position der Rechnung noch gutschreibbar ist."""
    line: int = Field(description="Die Id der Position.")
    pos: int
    text: str
    unit: str
    quantity: str = Field(description="Die noch gutschreibbare Menge.")
    net: str = Field(description="Das noch gutschreibbare Netto.")


class ReminderOut(BaseModel):
    """Eine gestellte Mahnung."""
    level: int
    word: str
    pay_until: date
    document_object_id: Optional[int] = None


class NextReminderOut(BaseModel):
    """Die nächste Mahnstufe einer Rechnung und ab wann."""
    level: int
    word: str
    since: date
    lead: str = Field("", description="Der Satz der Stufe – auf dem Papier und als Text der Mail.")


class IssuedOut(BaseModel):
    """Eine gestellte Rechnung – ihr Papier und ihr Geldereignis; im Abschnitt dazu Gutschrift und Mahnung
    (E5a)."""
    kind: str = Field("invoice", description="Die Art: 'invoice' (Rechnung bzw. Schlussrechnung), "
                      "'deposit' (Anzahlungsrechnung), 'partial' (Teilrechnung), 'fee' (Stornogebühr) – "
                      "bzw. 'credit' (Gutschrift).")
    word: str = Field("Rechnung", description="Wie das Papier heisst.")
    number: str
    document_object_id: int
    journal_no: int
    doc_date: date
    period: date
    gross: str
    open: Optional[str] = Field(None, description="Offen je Rechnung: Betrag − Gutschriften − was ihr der "
                                "Reihe nach angerechnet ist.")
    state: Optional[str] = Field(None, description=f"Der Stand der Rechnung: {_INVOICE_STATES} "
                                 "(`money.invoice_state`); leer bei einer Gutschrift.")
    due: Optional[date] = Field(None, description="Zahlbar bis.")
    overdue: bool = False
    credited: Optional[str] = Field(None, description="Brutto aller Gutschriften zu ihr.")
    credit_left: list[LeftOut] = Field(default_factory=list, description="Gutschreibbar je Steuercode.")
    lines_left: list[LineLeftOut] = Field(default_factory=list, description="Gutschreibbar je Position "
                                          "(nur an der Rechnung mit Positionen).")
    may_credit: bool = False
    credit_why: Optional[str] = Field(None, description="Warum keine Gutschrift geht (leer: sie geht).")
    credit_whole: Optional[str] = Field(None, description="Was eine Gutschrift über den ganzen Rest danach bedeutet "
                                        "(Anzahlungs-, Teil- und Schlussrechnung).")
    credit_whole_why: Optional[str] = Field(None, description="Warum sich diese Anzahlungs- oder Teilrechnung nicht ganz "
                                            "gutschreiben lässt (die Schlussrechnung hat sie abgezogen); leer: es geht.")
    may_replace: bool = Field(False, description="«Ersetzen» geht: ganz gutschreiben und mit der heutigen Anschrift neu stellen.")
    replace_why: Optional[str] = Field(None, description="Warum «Ersetzen» nicht geht (nur an der Rechnung am Schluss).")
    replaced_by: Optional[str] = Field(None, description="Die Nummer der Rechnung, die sie ersetzt; leer = keine.")
    replaces: Optional[str] = Field(None, description="Die Nummer der Rechnung, die sie ersetzt hat; leer = keine.")
    credit_part: Optional[str] = Field(None, description="Nur an einer Anzahlungs- oder Teilrechnung: was eine "
                                       "Gutschrift über einen Teil bedeutet (Nachlass).")
    reminders: list[ReminderOut] = Field(default_factory=list, description="Die gestellten Mahnungen.")
    reminder: Optional[NextReminderOut] = Field(None, description="Die nächste Stufe; leer = keine mehr bzw. "
                                                "nichts offen.")
    may_remind: bool = False
    remind_why: Optional[str] = Field(None, description="Warum (noch) keine Mahnung geht – mit dem Datum.")
    paused_until: Optional[date] = Field(None, description="Bis und mit diesem Tag wird sie nicht gemahnt; leer = "
                                         "sie wird gemahnt.")
    pause_reason: Optional[str] = Field(None, description="Warum sie nicht gemahnt wird.")
    may_pause: bool = Field(False, description="«Nicht mahnen bis» lässt sich setzen (offen, «Büro»).")
    may_collect: bool = Field(False, description="Dreimal gemahnt, Frist vorbei, noch offen und kein "
                              "Zahlungsbefehl abgelegt – «Zahlungsbefehl ablegen» (Feld `money.collection`).")
    collect_part: Optional[str] = Field(None, description="Der Teil des Zahlungsbefehls im Feld "
                                        "`money.collection` («money:collect-<Rechnungsnr>») – nur mit "
                                        "`may_collect`.")


class RejectionOut(BaseModel):
    """Die Ablehnung einer Offerte (D5)."""
    name: str
    recorded_by: Optional[str] = Field(None, description="Wer es im ERP erfasst hat (Name) – leer: es kam über den Link.")
    via: str = Field(description=f"Wie: 'link' (per Link) oder {_WAYS}.")
    via_word: str
    reason: Optional[str] = Field(None, description=f"Der Grund als Schlüssel: {_REASONS}; leer = keiner genannt. "
                                  "Das Wort steht im Vokabular (`REJECT_REASONS`).")
    note: Optional[str] = Field(None, description="Der Satz des Kunden, wie er ihn schrieb (getrennt vom Grund).")
    at: datetime


class OfferOut(BaseModel):
    """Eine Offerte des Belegs."""
    number: str = Field(description="Die Offertnummer (Objektnummer des Papiers).")
    document_object_id: int
    doc_date: Optional[date] = Field(None, description="Der Tag, an dem sie gestellt wurde (Schweizer Tag) – "
                                     "ihr Platz in der Zeitlinie «Papiere und Zahlungen».")
    valid_until: date
    gross: str = Field(description="Das Total brutto (Dezimalzahl, Punkt).")
    state: str = Field(description=f"Ob sie sich annehmen lässt: {_OFFER_STATES} – 'open' = ja.")
    why: Optional[str] = Field(None, description="Der Satz zum Zustand (leer bei 'open').")
    current: bool = Field(description="Die jüngste Offerte des Belegs (nur sie gilt).")
    ask: bool = Field(False, description="Steht die Aufgabe «Nachfragen»? – zehn Tage draussen, noch offen, und seither "
                      "kein Anruf und keine Mail mit der Kundschaft dazu.")
    deposit_percent: Optional[int] = Field(None, description="Die Anzahlung, die sie nennt, als Anteil (%).")
    deposit: Optional[str] = Field(None, description="Die Anzahlung, die sie nennt, brutto – leer = keine.")
    rejection: Optional[RejectionOut] = Field(None, description="Die Ablehnung – leer = nicht abgelehnt.")


class AcceptanceOut(BaseModel):
    """Die Zusage – genau eine je Beleg."""
    offer: str = Field(description="Die Nummer der angenommenen Offerte.")
    name: str
    recorded_by: Optional[str] = Field(None, description="Wer es im ERP erfasst hat (Name) – leer: es kam über den Link.")
    person: Optional[PartyOut] = None
    via: str = Field(description=f"Wie: 'link' (per Link) oder {_WAYS}.")
    via_word: str
    at: datetime
    document_object_id: Optional[int] = None
    agb_object_id: Optional[int] = Field(
        None, description="Die AGB, die die angenommene Offerte nannte – das Dokument der Gesellschaft "
                          "(leer: die Offerte nannte keine).")
    agb_valid_from: Optional[date] = Field(None, description="Ab wann diese Fassung der AGB gilt.")
    withdrawn_at: Optional[datetime] = Field(None, description="Wann die Kundschaft den Vertrag widerrief – leer: nie.")
    withdrawn_by: Optional[str] = Field(None, description="Wer widerrief (Name).")


class MoneyOut(BaseModel):
    """**Der Abschnitt «Geld» am Auftrag.**"""
    order: int
    company: int
    party: int
    currency: str
    currencies: list[str] = Field(default_factory=list, description="Die Währungen, in denen verkauft wird (CHF, EUR).")
    currency_why: Optional[str] = Field(None, description="Warum sich die Währung nicht mehr ändern lässt (ein "
                                        "Papier ist freigegeben) – leer: änderbar.")
    currency_note: str = ""
    reference: Optional[str] = Field(None, description="Der Vorschlag für «Ihre Referenz»: wie auf der letzten Rechnung.")
    iban_why: Optional[str] = Field(None, description="Die IBAN der Gesellschaft fehlt – der Satz, warum die Rechnung noch nicht "
                                    "hinausgeht. Leer, wenn sie da ist oder schon alles bezahlt ist.")
    rate_line: Optional[str] = Field(None, description="In Fremdwährung: «Kurs 0.94000 CHF/EUR | März 2027» – oder "
                                     "der Satz, dass er fehlt.")
    rate_hint: Optional[str] = Field(None, description="Woher der Kurs kommt.")
    due_days: int
    language: str = Field("de", description="Die Sprache der Papiere an die Partei (de, fr, en, it) – neue Positionen (`text`) "
                          "in dieser Sprache schreiben; das ERP übersetzt sie nicht.")
    language_hint: Optional[str] = Field(None, description="Der Hinweis dazu – nur, wenn die Sprache nicht Deutsch ist.")
    mail: Optional[MailWordsOut] = Field(None, description="Womit eine Mail zu einem Papier dieses Auftrags beginnt.")
    receipt_mail: Optional[MailWordsOut] = Field(None, description="Dasselbe für die Mail mit der Quittung – in deren Sprache.")
    lines: list[LineOut] = []
    #: Je Art einer Position die wählbaren Steuercodes (der erste ist der Vorschlag) – Schlüssel die Art,
    #: bei der Arbeit «work:workshop» bzw. «work:site».
    codes: dict[str, list[CodeOut]] = {}
    incoterm: Optional[str] = Field(None, description="Die Lieferbedingung (Incoterms 2020).")
    incoterm_place: Optional[str] = Field(None, description="Ihr benannter Ort.")
    incoterm_need: Optional[str] = Field(None, description="Mit Ausfuhr ist die Lieferbedingung Pflicht (A3) – "
                                         "der Satz, solange sie oder ihr Ort fehlt; sonst leer.")
    incoterm_field: Optional[str] = Field(None, description="Das Feld zum Satz: `incoterm` oder `incoterm_place`.")
    assembly: Optional[str] = Field(None, description=f"Die Montage im Ausland: {_ASSEMBLY}.")
    assembly_choices: list[str] = Field(default_factory=list, description="Die Antworten auf «Montieren wir dort?» "
                                        "(Schlüssel der Montage); leer: die Frage gibt es nicht (keine Ware ins "
                                        "Ausland). Ohne Antwort und ohne Arbeit beim Kunden gilt «nur geliefert».")
    needs_assembly: bool = Field(False, description="Die Wahl der Montage gilt (Ware und Arbeit beim Kunden "
                                 "im Ausland) – ohne sie geht kein Papier.")
    abroad: bool = Field(False, description="Lieferadresse oder Sitz liegen ausserhalb des Inlands (CH, LI, "
                         "Büsingen) – dann zeigt der Abschnitt die Lieferbedingung, und eine Arbeit fragt «Wo und woran?».")
    place_hints: list[str] = Field(default_factory=list, description="Was zum Ort der Leistung zu wissen ist "
                                   "(Ausfuhrnachweis, EXW, 48-h-Regel, Unternehmerbescheinigung, fester Einbau, "
                                   "Meldungen vor der Fahrt).")
    place_halt: Optional[str] = Field(None, description="Warum kein Papier geht (Montage wählen, Registrierung "
                                      "DE/AT nötig, UID in AT) – sonst leer.")
    export_proof_open: bool = Field(False, description="Eine Rechnung mit Ausfuhr ist gestellt, der "
                                    "Ausfuhrnachweis (Feld `money.export_proof`) fehlt.")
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
    invoice_word: str = Field(_m.papers.INVOICE_NOUN, description=(
        "Wie die nächste Rechnung heisst: «Rechnung», über 0 mit Ausfuhr «Proforma-Rechnung» (`money.paper_word`)."))
    invoice_lead: Optional[str] = Field(None, description="Der Satz der Mail zur Proforma-Rechnung – sonst leer.")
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
    pay_word: str = Field(_m.PAY_WORDS["before"], description=(
        "Wie der Knopf «Zahlung erfassen» heisst: vor der ersten Rechnung «Vorauszahlung erfassen» "
        "(sie bekommt eine Quittung), danach «Zahlung erfassen» (`money.pay_word`)."))
    may_write_off: bool = False
    may_keep: bool = False
    #: E5a – Gutschrift, Storno, Rückzahlung, Mahnung, Lieferstopp.
    keepable: str = Field("0.00", description="Was sich von der Überzahlung behalten lässt (Z3).")
    keep_why: Optional[str] = Field(None, description="Warum sich die Überzahlung nicht behalten lässt.")
    credited: str = Field("0.00", description="Brutto aller Gutschriften.")
    refunded: str = Field("0.00", description="Brutto aller Rückzahlungen.")
    may_refund: bool = Field(False, description="«Rückzahlung erfassen» geht (überzahlt).")
    refund_amount: Optional[str] = Field(None, description="Die Überzahlung – vorbelegter Betrag.")
    refund_payee: Optional[PartyOut] = Field(None, description="Wer zuletzt bezahlt hat – vorbelegter "
                                             "Empfänger.")
    refund_note: Optional[str] = Field(None, description="Zu viel bezahlt: was zu entscheiden ist (zurückzahlen "
                                       "oder behalten); bei einer Kartenzahlung dazu «Mit Karte erstatten» an der "
                                       "Zahlung, gebucht durch den Zahlungsdienst.")
    may_card_refund: bool = Field(False, description="«Mit Karte erstatten» geht an einer Kartenzahlung (E2).")
    card_refund_amount: Optional[str] = Field(None, description="Was sich mit Karte höchstens erstatten lässt – "
                                              "ohne ausgelöste, noch nicht gebuchte Erstattungen.")
    cancelled: bool = Field(False, description="Der Auftrag ist storniert.")
    cancelled_words: Optional[str] = Field(None, description="«Storniert am 3. März 2027».")
    cancelled_reason: Optional[str] = Field(None, description="Der Grund des Stornos (intern).")
    cancelled_by: Optional[str] = Field(None, description="Wer storniert hat (Name).")
    may_cancel: bool = False
    cancel_why: Optional[str] = Field(None, description="Warum «Auftrag stornieren» nicht geht.")
    cancel_credits: int = Field(0, description="Wie viele Gutschriften ein Storno stellt; 0 = ohne "
                                "Stornogebühr entsteht kein Papier (dann nur «Ohne Mail stornieren»).")
    credits: list[IssuedOut] = Field(default_factory=list, description="Die Gutschriften, älteste zuerst.")
    credit_reasons: list[str] = Field(default_factory=lambda: list(_m.CREDIT_REASONS),
                                      description="Vorschläge für den Grund einer Gutschrift.")
    fee_codes: list[str] = Field(default_factory=list, description="Die Codes einer Stornogebühr als "
                                 "Vergütung erbrachter Leistung – die der Positionen.")
    sample_hint: Optional[str] = Field(None, description="Der Auftrag baut ein Muster, eine Ware hat einen Preis – ein "
                                       "Muster wird nicht verkauft (R27); mit dem Ausweg. Sonst leer.")
    delivery_hint: Optional[str] = Field(None, description="Lieferstopp als Hinweis: eine andere Rechnung "
                                         "der Partei ist ab der 2. Mahnung offen.")
    #: E4 – die Stufe, Offerte, Zusage, Anzahlung, Eigentum, T2.
    stage: str = Field("draft", description=f"Die Stufe des Belegs (abgeleitet): {_STAGES}.")
    ownership: Optional[str] = Field(None, description=f"Die Eigentumswahl: {_OWN}; leer = nicht gewählt.")
    needs_ownership: bool = Field(False, description="Eine Position ist Ware – die Wahl ist Pflicht.")
    may_own: bool = Field(False, description="Die Eigentumswahl lässt sich (noch) ändern.")
    offers: list[OfferOut] = Field(default_factory=list, description="Die Offerten, jüngste zuerst.")
    acceptance: Optional[AcceptanceOut] = None
    work: Optional[str] = Field(None, description="Tor T2: das Schloss mit dem Satz (Wartet auf die "
                                "Zusage · auf die Anzahlung …); leer = die Arbeit kann beginnen.")
    billing: Optional[str] = Field(None, description=(
        "Die Verrechnung aus der Fassung: 'none' · 'at_end' · 'offer' · 'deposit' (`domain/template`)."))
    may_offer: bool = False
    why_offer: Optional[str] = None
    may_accept: bool = False
    why_accept: Optional[str] = None
    may_reject: bool = Field(False, description="«Ablehnung erfassen» geht (die aktuelle Offerte, D5).")
    why_reject: Optional[str] = None
    reject_reasons: dict[str, str] = Field(default_factory=lambda: dict(_m.REJECT_REASONS),
                                           description="Die Gründe einer Ablehnung: Schlüssel → Wort.")
    may_deposit: bool = False
    why_deposit: Optional[str] = None
    deposit_percent: Optional[int] = Field(None, description="Die Anzahlung als Anteil – die der angenommenen "
                                           "Offerte, sonst der Fassung (Vorbelegung der Anzahlungsrechnung).")
    deposit_amount: Optional[str] = Field(None, description="Die Anzahlung als Betrag brutto – nennt die "
                                          "angenommene Offerte einen Betrag (Vorbelegung).")
    offer_deposit_percent: Optional[int] = Field(None, description="Der Anteil der Fassung – Vorbelegung der "
                                                 "Anzahlung in «Offerte stellen».")
    may_partial: bool = False
    why_partial: Optional[str] = None
    billable: str = Field("0.00", description="Was Anzahlung und Teilrechnungen noch stellen dürfen: "
                          "Total − frühere (brutto).")
    next: Optional[str] = Field(None, description="Der Hauptknopf: 'offer' · 'accept' · 'deposit' · "
                                "'invoice' · 'cancel' (die Kundschaft hat widerrufen); leer = keiner.")
    turn: Optional[str] = Field(None, description="Was am Geld oder an den Stücken JETZT dran ist: 'offer' · 'accept' · "
                                "'deposit' · 'invoice' · 'cancel' · 'pieces' (anlegen oder greifen, am stornierten Auftrag "
                                "loslassen) · 'pay' (eine gestellte Rechnung ist offen) · 'refund' (zu viel bezahlt); "
                                "leer = der Ablauf ist dran, oder nichts.")
    waits: Optional[str] = Field(None, description="Worauf die Rechnung wartet, z. B. «Die Rechnung ist ab dem "
                                 "1.5.2027 dran.» – leer: sie ist dran oder die Arbeit läuft noch.")
    expenses: Optional["ExpensesOut"] = Field(None, description="E6-1: der Teil «Ausgaben» – je Lieferant der Saldo, "
                                              "Lieferantenrechnungen, die auf das Buchen warten.")


class PaperOut(BaseModel):
    """Das Rechnungspapier – in der Vorschau ohne Nummer."""
    word: str
    number: Optional[str] = None
    html: str
    gross: str
    period: date
    document_object_id: Optional[int] = None
    journal_no: Optional[int] = None
    lead: str = Field("", description="Der Satz der Mail (Gutschrift: mit dem Saldo danach) – die Oberfläche "
                      "legt ihn in die Eingabe.")


class CancelPreviewOut(BaseModel):
    """Die Papiere eines Storno, wie sie entstünden – ohne Nummer."""
    papers: list[PaperOut] = Field(default_factory=list, description="Gutschriften, dann die Stornogebühr.")
    lead: str = Field("", description="Der Satz der Mail – was beiliegt; leer, wenn kein Papier entsteht.")


class ReplacePreviewOut(BaseModel):
    """Die Papiere einer ersetzten Rechnung, wie sie entstünden – ohne Nummer."""
    papers: list[PaperOut] = Field(description="Die neue Rechnung, dann die Gutschrift (keine, wenn die alte schon ganz "
                                   "gutgeschrieben ist).")
    old_to: list[str] = Field(description="Die Anschrift auf der alten Rechnung, Zeile für Zeile.")
    new_to: list[str] = Field(description="Die Anschrift auf der neuen.")
    lead: str = Field(description="Der Satz der Mail – was beiliegt und was noch zu bezahlen ist.")
    halt: Optional[str] = Field(None, description="Warum sich die neue noch nicht freigeben lässt (die IBAN der Gesellschaft "
                                "fehlt, und sie fordert Geld) – sonst leer.")


class CancelOut(BaseModel):
    """Der Storno bzw. die ersetzte Rechnung – die Papiere und der Abschnitt danach."""
    documents: list[int] = Field(default_factory=list, description="Die Objektnummern der Papiere.")
    money: MoneyOut


class PeriodOut(BaseModel):
    company: int
    closed_until: Optional[date] = None


# ---------------------------------------------------------------------------
# Bankdatei (E3) – camt.054 / camt.053
# ---------------------------------------------------------------------------

BankState = Literal["matched", "maybe", "known", "unmatched"]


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
    instructed: Optional[str] = Field(None, description="Der Betrag, den der Zahler in Auftrag gab, mit Währung "
                                      "(«899.85 EUR», InstdAmt) – eine Rechnung in EUR wird mit ihm bezahlt, "
                                      "gutgeschrieben in CHF ist `amount`.")
    reference: Optional[str] = Field(None, description="Die strukturierte Referenz (RF… oder QR-Referenz), "
                                                       "wie in der Datei.")
    debtor: Optional[str] = Field(None, description="Der Name des Zahlers aus der Datei.")
    state: BankState = Field(description="'matched' (zugeordnet – wird gebucht) · 'maybe' (zugeordnet, aber "
                                         "vielleicht schon von Hand erfasst – gebucht nur, wenn gewählt) · 'known' "
                                         "(schon erfasst) · 'unmatched' (ohne Zuordnung, Grund in `reason`).")
    reason: Optional[str] = Field(None, description="Warum ohne Zuordnung bzw. warum vielleicht schon erfasst – ein Satz.")
    invoice: Optional[BankInvoiceOut] = Field(None, description="Die Rechnung der Referenz, wenn es sie "
                                                                "bei dieser Gesellschaft gibt.")


class BankBillOut(BaseModel):
    """Die Lieferantenrechnung, der eine Belastung zugeordnet ist (über ihre Zahlungsreferenz)."""
    number: str = Field(description="Die Nummer der Lieferantenrechnung, wie der Lieferant sie druckt.")
    place_object_id: int = Field(description="Wo sie gebucht ist: der Auftrag bzw. die Gesellschaft (Objektnummer).")
    party: PartyOut = Field(description="Der Lieferant.")
    open: str = Field(description="Was von dieser Lieferantenrechnung vor dieser Belastung offen ist, in ihrer "
                                  "Währung (Belastungen davor in derselben Datei abgezogen).")
    currency: str = Field(description="Die Währung der Lieferantenrechnung.")


class BankDebitRow(BaseModel):
    """Eine Belastung der Bankdatei (E6-3) und ihre Zuordnung – nur über die Zahlungsreferenz."""
    key: str = Field(description="Die Referenz der Bank – fest je Belastung; gebucht wird sie als Referenz der "
                                 "Zahlung.")
    day: date = Field(description="Valuta, sonst Buchungsdatum.")
    amount: str = Field(description="Der belastete Betrag (Dezimalzahl, Punkt).")
    currency: str = Field(description="Die Währung des Kontos (ISO 4217), wie in der Datei.")
    instructed: Optional[str] = Field(None, description="Der Betrag in der Währung des Auftrags («1000.00 EUR», "
                                      "InstdAmt) – eine Lieferantenrechnung in EUR wird mit ihm bezahlt, belastet "
                                      "in CHF ist `amount`.")
    reference: Optional[str] = Field(None, description="Die Zahlungsreferenz (QRR oder RF…), wie in der Datei.")
    creditor: Optional[str] = Field(None, description="Der Name des Empfängers aus der Datei.")
    state: BankState = Field(description="'matched' (zugeordnet – wird gebucht) · 'maybe' (zugeordnet, aber "
                                         "vielleicht schon von Hand erfasst – gebucht nur, wenn gewählt) · 'known' "
                                         "(schon erfasst) · 'unmatched' (ohne Zuordnung, Grund in `reason`).")
    reason: Optional[str] = Field(None, description="Warum ohne Zuordnung bzw. warum vielleicht schon erfasst – ein Satz.")
    bill: Optional[BankBillOut] = Field(None, description="Die Lieferantenrechnung mit dieser Zahlungsreferenz, "
                                                          "wenn es genau eine gibt.")


class BankStatementOut(BaseModel):
    """Ein Kontoauszug der Datei (camt.053) – was er abdeckt und wie viel davon neu ist."""
    iban: str = Field(description="Das Konto, in Vierergruppen.")
    currency: str
    start: date
    end: date
    opening: Decimal = Field(description="Anfangsstand der Bank.")
    closing: Decimal = Field(description="Schlussstand der Bank.")
    lines: int = Field(description="Wie viele Zeilen der Auszug hat.")
    new: int = Field(description="Wie viele davon noch nicht gespeichert waren.")
    seen: bool = Field(description="Diesen Auszug gibt es schon.")


class BankFileOut(BaseModel):
    """**Die Bankdatei** – je Gutschrift und je Belastung eine Zeile; nach «Übernehmen» wie viele gebucht sind und
    das Dokument «Bankauszug»."""
    rows: list[BankRow] = Field(default_factory=list, description="Die Gutschriften in der Reihenfolge der Datei.")
    debits: list[BankDebitRow] = Field(default_factory=list, description="Die Belastungen in der Reihenfolge der "
                                       "Datei (E6-3).")
    booked: int = Field(0, description="Wie viele Gutschriften und Belastungen eben gebucht wurden (Vorschau: 0).")
    document_object_id: Optional[int] = Field(None, description="Das Dokument «Bankauszug» an der "
                                                                "Gesellschaft (Vorschau: leer).")
    statements: list[BankStatementOut] = Field(default_factory=list, description="Die Kontoauszüge der Datei – leer bei "
                                               "einer Anzeige (camt.054), sie nennt keinen Stand.")
    notes: list[str] = Field(default_factory=list, description="Was ein Mensch wissen muss: ein fehlender Auszug, ein "
                                                               "Storno der Bank – je ein Satz.")


# E6-1, wechselseitig: ``schemas/expenses`` braucht ``EventOut`` und baut ``MoneyOut`` fertig, sobald es
# ``ExpensesOut`` kennt – gleich, welches der beiden zuerst geladen wird.
from . import expenses as _expenses  # noqa: E402,F401
