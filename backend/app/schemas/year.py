"""Der Jahresabschluss einer eigenen Gesellschaft (Buchhaltung 4) – der Block, seine Punkte, die Angaben zum Anhang."""

from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from ..domain import accounts as _ac
from ..domain import year as _dy
from .ledger import LedgerChoiceOut

_AMOUNT = r"^[0-9]+(\.[0-9]{1,6})?$"
_HAND = ", ".join(f"{n} = {_ac.ACCOUNTS[n].name}" for n in _ac.HAND)
_KINDS = ", ".join([*(f"{k} = {r.word}" for k, r in _dy.ROWS.items()), "free = eine Buchung des Treuhänders"])
_STAFF = ", ".join(f"{k} = {w}" for k, w in _dy.STAFF.items())
RowKind = Literal["late", "prepaid", "unbilled", "ahead", "free"]


class YearSourceOut(BaseModel):
    """Eine Zeile hinter einem Vorschlag."""
    text: str
    amount: Optional[Decimal] = None
    object_id: Optional[int] = Field(None, description="Der Datensatz dahinter.")
    kind: Optional[RowKind] = Field(None, description="Nur bei «Rechnungen über Neujahr»: welche Zeile daraus würde.")
    ref: Optional[str] = Field(None, description="Damit wird der Vorschlag übernommen.")
    account: Optional[int] = None


class YearRowOut(BaseModel):
    """Eine erfasste Zeile."""
    id: int
    kind: RowKind
    word: str
    amount: Decimal
    text: str
    back: bool = Field(description="Geht am 1. Januar zurück.")


class YearCardOut(BaseModel):
    """Ein Punkt der Liste."""
    item: str
    word: str
    text: str = Field(description="Ein Satz: worum es geht.")
    state: Literal["open", "again", "done"] = Field(description="again = das ERP rechnet seither anders.")
    amount: Optional[Decimal] = Field(None, description="Was gilt (beim Kurs: CHF je EUR).")
    reason: Optional[str] = None
    proposal: Optional[Decimal] = Field(None, description="Was das ERP heute rechnet; leer = kein Vorschlag.")
    doubt: bool = Field(False, description="Der Vorschlag ist kaum richtig – bitte einen eigenen Betrag angeben.")
    stands: Optional[Decimal] = Field(None, description="Was dazu heute schon in den Büchern steht; leer = kein eigenes Konto.")
    sources: list[YearSourceOut] = Field(description="Woraus der Vorschlag besteht.")
    gaps: list[str] = Field(description="Was darin fehlt.")
    rows: list[YearRowOut] = Field(description="Die erfassten Zeilen (Rechnungen über Neujahr, Treuhänder).")


class YearAnswer(BaseModel):
    """Eine Antwort für den Anhang."""
    model_config = ConfigDict(extra="forbid")
    yes: bool = Field(description="Ja oder nein.")
    text: str = Field("", max_length=500, description="Bei Ja ein Satz, der im Anhang steht; höchstens 500 Zeichen.")


class YearNotes(BaseModel):
    """Die Angaben zum Anhang – immer alle zusammen."""
    model_config = ConfigDict(extra="forbid")
    staff: Literal["10", "50", "250"] = Field(description=f"Vollzeitstellen im Jahresdurchschnitt: {_STAFF}.")
    audit: bool = Field(description="Verzichtet die Firma auf eine Revisionsstelle (so im Handelsregister eingetragen)?")
    answers: dict[str, YearAnswer] = Field(description="Je Frage eine Antwort: " + "; ".join(f"{k} = {q.ask}" for k, q in _dy.QUESTIONS.items()))
    short: dict[str, str] = Field(default_factory=dict, description="Je Darlehenskonto (241, 242, 243) der Teil in CHF, der innert zwölf "
                                                                   "Monaten zurückzuzahlen ist (auch 0), z. B. {\"242\": \"12000\"}.")


class YearLoanOut(BaseModel):
    """Ein Darlehen am Jahresende."""
    account: int
    name: str
    amount: Decimal


class YearReportOut(BaseModel):
    """Die Jahresrechnung auf Papier."""
    state: Literal["none", "waiting", "changed", "signed", "approved"] = Field(
        description="waiting = liegt zum Unterschreiben da, changed = seither ist etwas anders, bitte neu drucken.")
    document: Optional[int] = None
    signed: Optional[int] = Field(None, description="Das von Hand unterschriebene Papier.")
    approved: Optional[date] = Field(None, description="Genehmigt an diesem Tag.")


class YearCheckOut(BaseModel):
    """Der Umsatz der Buchhaltung neben dem der MWST, wo sie nicht gleich sind."""
    books: Decimal
    vat: Decimal


class YearOut(BaseModel):
    """►► Der Jahresabschluss einer Gesellschaft – ``year`` leer: es gibt noch keinen. ◄◄"""
    year: Optional[int] = None
    years: list[int] = Field(description="Die Geschäftsjahre zur Wahl, das neuste zuerst.")
    end: Optional[date] = None
    over: bool = Field(False, description="Das Geschäftsjahr ist vorbei.")
    first: bool = Field(False, description="Es ist das erste Geschäftsjahr.")
    first_start: Optional[date] = Field(None, description="Beginn des ersten Geschäftsjahrs, wenn es kein Kalenderjahr ist.")
    first_end: Optional[date] = None
    due: Optional[date] = Field(None, description="Bis dann genehmigt die Gesellschafterversammlung die Jahresrechnung.")
    cards: list[YearCardOut]
    halts: list[str] = Field(description="Was ausser der Liste noch fehlt, bevor sich die Jahresrechnung erstellen lässt.")
    profit: Optional[Decimal] = None
    own: Optional[Decimal] = None
    tax: Optional[Decimal] = None
    capital_loss: bool = Field(False, description="Mehr als die Hälfte des Kapitals ist weg (OR 725a).")
    reserve: Optional[Decimal] = Field(None, description="Geht mit der Genehmigung in die gesetzliche Reserve.")
    notes: Optional[YearNotes] = None
    notes_done: bool = False
    loans: list[YearLoanOut]
    vat_check: Optional[YearCheckOut] = Field(None, description="Nur, wenn sie um CHF 1 oder mehr auseinanderliegen.")
    ask: Optional[str] = Field(None, description="Eine Rückfrage vor der Jahresrechnung: Maschinen, die niemand abschreibt.")
    paper: Optional[YearReportOut] = None
    accounts: list[LedgerChoiceOut] = Field(description="Die Konten für eine Buchung des Treuhänders.")
    costs: list[LedgerChoiceOut] = Field(description="Die Kosten zur Wahl bei Rechnungen über Neujahr.")


class YearDecideIn(BaseModel):
    """Einen Punkt entscheiden."""
    model_config = ConfigDict(extra="forbid")
    amount: Optional[str] = Field(None, max_length=17, pattern="^-?" + _AMOUNT[1:], description=(
        "Der Betrag in CHF (beim Kurs: CHF je EUR); leer = der Vorschlag des ERP stimmt. Ein Minus nur bei den Sozialversicherungen "
        "(die Firma bekommt Geld zurück)."))
    reason: Optional[str] = Field(None, max_length=200, description="Woher der Betrag ist – Pflicht, wenn er nicht der Vorschlag ist; "
                                                                    "höchstens 200 Zeichen.")


class YearRowIn(BaseModel):
    """Eine Zeile über Neujahr oder eine Buchung des Treuhänders."""
    model_config = ConfigDict(extra="forbid")
    kind: RowKind = Field(description=f"Was es ist: {_KINDS}.")
    amount: str = Field(max_length=16, pattern=r"^[0-9]+(\.[0-9]{1,2})?$", description="Der Betrag in CHF ohne MWST, über 0.")
    reason: str = Field(max_length=200, description="Was es ist, höchstens 200 Zeichen, z. B. «Strom Dezember».")
    account: Optional[int] = Field(None, description="Bei «late» und «prepaid»: welche Kosten (aus der Liste «costs»).")
    origin: Optional[int] = Field(None, description=f"Nur bei «free»: von diesem Konto, hier geht der Betrag weg. Möglich: {_HAND}.")
    to: Optional[int] = Field(None, description="Nur bei «free»: auf dieses Konto, hier kommt er dazu. Soll und Haben bestimmt das ERP.")
    back: bool = Field(False, description="Nur bei «free»: am 1. Januar zurückbuchen (eine Abgrenzung).")
    ref: Optional[str] = Field(None, max_length=40, description="Der Vorschlag, den diese Zeile übernimmt (aus «sources»).")


class YearPaperIn(BaseModel):
    """Die Jahresrechnung erstellen."""
    model_config = ConfigDict(extra="forbid")
    sure: bool = Field(False, description="Ja, wenn die Rückfrage aus «ask» beantwortet ist und so stimmt.")


class YearReasonIn(BaseModel):
    """Eine unterschriebene Jahresrechnung neu öffnen."""
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(max_length=200, description="Warum, höchstens 200 Zeichen.")


class YearApproveIn(BaseModel):
    """Die Genehmigung an der Gesellschafterversammlung."""
    model_config = ConfigDict(extra="forbid")
    day: date = Field(description="Der Tag der Versammlung, nach dem Jahresende und nicht in der Zukunft.")
    review: Optional[int] = Field(None, description="Objektnummer des Berichts des zugelassenen Revisors – Pflicht bei Kapitalverlust.")


class YearFirstIn(BaseModel):
    """Das erste Geschäftsjahr, wenn es kein Kalenderjahr ist – beides leer: jedes Jahr ist ein Kalenderjahr."""
    model_config = ConfigDict(extra="forbid")
    start: Optional[date] = Field(None, description="Der Eintrag im Handelsregister.")
    end: Optional[date] = Field(None, description="Ein 31. Dezember, im Jahr der Gründung oder im Jahr danach.")
