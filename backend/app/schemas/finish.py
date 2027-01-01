"""Der Schluss eines Auftrags (Neubau E13, ``services/finish`` · ``finish_papers`` · ``proofs``)."""

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field

from ..domain import finish as _f
from .admin import Language
from .common import BY_HUMAN, NamedRef

_NR = "9-stellige Objektnummer"
Target = Literal[tuple(_f.TARGETS)]  # type: ignore[valid-type]
_TARGETS = ", ".join(f"`{k}` «{v}»" for k, v in _f.TARGETS.items())


class FinishIn(BaseModel):
    """«Abschliessen» – ein Stück verlässt den Auftrag."""
    piece: int = Field(ge=100_000_001, le=999_999_999, description=f"{_NR} des Stücks, das abgeschlossen wird.")
    target: Target = Field(description=(
        f"Wohin: {_TARGETS}. Ein gutes Stück geht dorthin, wo die Vorlage es will; ein gesperrtes bleibt oder geht "
        "(nur ein Stück des Kunden) zu ihm zurück."))
    holder: Optional[int] = Field(None, ge=100_000_001, le=999_999_999, description=(
        f"Nur «ins Lager»: {_NR} des Lagerplatzes (ein Stück) – leer = die Gesellschaft des Auftrags."))
    scanned: bool = Field(False, description="Das Stück wurde eben gescannt (true) – sonst braucht ein Stück mit "
                                             "Rückverfolgung einen Grund.")
    reason: Optional[str] = Field(None, max_length=500, description="Warum ohne Scan (höchstens 500 Zeichen).")
    risk: Optional[str] = Field(None, max_length=500, json_schema_extra=BY_HUMAN, description=(
        "Warum es trotzdem zum Kunden geht (höchstens 500 Zeichen), z. B. «Der Kunde prüft selbst». Pflicht, wenn "
        "am Stück unter `risk` steht, was dagegen spricht; sonst leer. Der Grund steht mit dem Namen am Auftrag und am Stück."))


class FinishUndoIn(BaseModel):
    """Einen Schluss zurücknehmen."""
    reason: str = Field(min_length=1, max_length=500, description="Warum zurücknehmen (1–500 Zeichen).")


class ShortIn(BaseModel):
    reason: str = Field(min_length=1, max_length=500, description="Warum weniger geliefert ist, als die Position zählt (1–500 Zeichen).")


class PieceIn(BaseModel):
    """Ein Stück – für ein Papier am Stück oder eine Position."""
    piece: int = Field(ge=100_000_001, le=999_999_999, description=f"{_NR} des Stücks.")


class ProtocolRowIn(PieceIn):
    """Ein Prüfprotokoll: für welches Stück, bis wann es gilt."""
    valid_until: Optional[date] = Field(None, description=(
        "Der letzte Tag, bis zu dem die Prüfung gilt (JJJJ-MM-TT), nie vor dem Prüftag. Leer: die bisherige Frist gilt weiter. "
        "Mit Datum löst das Protokoll die bisherige Frist am Stück ab. Was vorgeschlagen ist, steht am Schluss unter "
        "`protocol_rows` (`proposed`)."))


class ProtocolIn(BaseModel):
    """Prüfprotokolle erstellen – je Stück ein eigenes Papier, alle oder keines."""
    rows: list[ProtocolRowIn] = Field(min_length=1, max_length=200, description=(
        "Je Stück eine Zeile; möglich sind die Stücke aus `protocol_rows` des Schlusses."))


class ConformityIn(PieceIn):
    """Eine Konformitätserklärung: für welches Stück, in welcher Sprache."""
    language: Language = Field("de", description="Die Sprache der Erklärung: 'de' Deutsch, 'fr' Französisch, 'en' Englisch, 'it' "
                                                 "Italienisch. Übersetzt sind die festen Sätze; Angaben und Normen stehen, wie sie sind.")


class ProofConfirmIn(BaseModel):
    """Einen Befund ohne Nachweis bestätigen (R47)."""
    reason: str = Field(min_length=1, max_length=500, description="Warum es trotzdem gut ist (1–500 Zeichen).")


class FinishUnitOut(BaseModel):
    """Ein Stück am Schluss."""
    piece: int = Field(description=f"{_NR} des Stücks.")
    label: str = Field(description="Artikel «Nr-n» und Name.")
    origin: str = Field(description="Woher das Stück kommt (`domain/piece.ORIGINS`, dazu `made`, `split`).")
    blocked: bool = Field(description="Gesperrt – es geht nicht als gut hinaus (T5).")
    targets: list[str] = Field(description="Wohin es gehen kann (Schlüssel aus «Wohin»).")
    problem: Optional[str] = Field(None, description="Warum es (noch) nicht gut hinausgeht (T2, T6, T10) – sonst leer.")
    risk: Optional[str] = Field(None, description="Was dagegen spricht (sicherheitsrelevant ohne gute Prüfung; beim gesperrten "
                                "Stück des Kunden ein gesperrtes Teil darin): es geht nur mit Grund hinaus. Sonst leer.")
    locked: bool = Field(False, description="Dahinter steht das Schloss (Zusage, Anzahlung, storniert, widerrufen).")
    hold: Optional[str] = Field(None, description="Der Befund gilt nicht mehr, und die Sperre wartet auf die zweite "
                                "Person (`piece_release.waits`) – zuerst sie, dann abschliessen. Sonst leer.")
    trace: Optional[str] = Field(None, description="Die Rückverfolgung (`single` · `lot`): ohne Scan mit Grund.")
    finish: Optional[int] = Field(None, description="Der gültige Schluss (Id) – leer: noch nicht abgeschlossen.")
    target: Optional[str] = Field(None, description="Wohin es ging.")
    day: Optional[date] = Field(None, description="Der Tag des Schlusses – beim Kunden das Lieferdatum.")
    by: Optional[str] = Field(None, description="Wer abschloss.")
    undo_problem: Optional[str] = Field(None, description="Warum der Schluss nicht mehr zurückgenommen wird.")
    conformity: Literal["none", "waiting", "signed", "declined", "outdated"] = Field(
        description="Die Konformitätserklärung am Stück.")
    conformity_doc: Optional[int] = Field(None, description="Die jüngste Konformitätserklärung.")
    conformity_needed: bool = Field(description="Der Schluss verlangt sie (Vorlage, Prüfpunkt R48 oder die Mappe).")
    conformity_problem: Optional[str] = Field(None, description="Warum sie (noch) nicht erstellt wird.")


class FinishPaperOut(BaseModel):
    """Ein Papier des Schlusses am Auftrag."""
    number: int = Field(description="Die Nummer des Dokuments.")
    n: int = Field(description="Die laufende Nummer am Auftrag.")
    pieces: list[int] = Field(description="Die Stücke darauf.")


class ProtocolRowOut(BaseModel):
    """Ein Stück, für das ein Prüfprotokoll erstellt werden kann."""
    piece: int = Field(description=f"{_NR} des Stücks.")
    label: str = Field(description="Bezeichnung und Artikel des Stücks.")
    document: Optional[int] = Field(None, description="Das Protokoll, das gilt (Nummer) – leer: es fehlt eines.")
    exam: bool = Field(description="Der Auftrag ist die Prüfung dieses Stücks – dann ist `proposed` vorbelegt.")
    proposed: Optional[date] = Field(None, description="Was das Prüfintervall ab dem Prüftag als «gültig bis» vorschlägt.")
    replaces: list[str] = Field(description="Welche Fristen ein Protokoll mit Datum ablöst (Art und «gültig bis»).")


class FindingOut(BaseModel):
    """Ein Befund ohne Nachweis (R47)."""
    fact: int
    step: int = Field(description="Die feste Nummer des Schritts.")
    place: int = Field(description="Der wievielte er ist: die Nummer, die man sieht.")
    what: str
    piece: Optional[int] = Field(None, description="Das Stück.")
    by: str = Field(description="Wer es ohne gültigen Nachweis machte.")


class FinishOut(BaseModel):
    """►► **Der Schluss eines Auftrags** – je Stück der Stand, die Papiere, die Befunde. ◄◄"""
    applies: bool = Field(description="Der Auftrag hat Stücke – sonst keinen Schluss je Stück.")
    good: Optional[str] = Field(None, description="Wohin die Vorlage gute Stücke schickt (`stock` · `customer`).")
    papers: list[str] = Field(description="Welche Papiere die Vorlage wählt (`protocol` · `conformity`).")
    units: list[FinishUnitOut]
    deliveries: list[FinishPaperOut]
    protocols: list[FinishPaperOut]
    delivery_due: list[int] = Field(description="Geliefert, auf keinem Lieferschein.")
    protocol_rows: list[ProtocolRowOut] = Field(default_factory=list, description="Je Stück, das durch ist, sein Prüfprotokoll.")
    protocol_problem: Optional[str] = Field(None, description="Warum kein Prüfprotokoll erstellt wird.")
    findings: list[FindingOut]
    unbilled: list[int] = Field(description="Geliefert, unser, auf keiner Position – der Vorschlag für Positionen.")


class ProofRuleIn(BaseModel):
    """Eine Fähigkeit mit Nachweis."""
    skill: str = Field(max_length=40, description="Die Fähigkeit (`domain/competences`).")
    art: str = Field(max_length=80, description="Die Art des Dokuments, das sie nachweist («Schweisszeugnis»).")


class ProofRulesIn(BaseModel):
    """Welche Fähigkeit einen Nachweis braucht (R47) – die ganze Liste."""
    rules: list[ProofRuleIn] = Field(max_length=20, description="Je Fähigkeit höchstens ein Eintrag.")


class SignerIn(BaseModel):
    """Wer Konformitätserklärungen unterschreibt."""
    person: Optional[int] = Field(None, ge=100_000_001, le=999_999_999, description=(
        f"{_NR} einer Person des Personals – leer = der Admin."))
    function: Optional[str] = Field(None, max_length=80, description=(
        "Ihre Funktion, wie sie auf der Erklärung steht (Pflichtangabe), z. B. «Geschäftsführung»."))


class CompanyFinishOut(BaseModel):
    """Die Einstellungen des Schlusses an einer eigenen Gesellschaft."""
    rules: list[ProofRuleIn]
    signer: Optional[int] = Field(None, description="Wer die KE unterschreibt – leer = der Admin.")
    signer_name: Optional[str] = None
    signer_default: Optional[NamedRef] = Field(None, description="Wer unterschreibt, solange niemand hinterlegt ist – der Admin.")
    signer_function: Optional[str] = Field(None, description="Ihre Funktion auf der Erklärung – ohne sie entsteht keine.")


class ValidUntilIn(BaseModel):
    """«Gültig bis» eines Dokuments und wie lange vorher daran erinnert wird – was nicht genannt ist, bleibt."""
    valid_until: Optional[date] = Field(None, description="Der letzte Tag, an dem es gilt – leer = ohne Ende.")
    lead_days: Optional[int] = Field(None, ge=0, le=365, description=(
        "So viele Tage vorher erinnert das ERP, 0 bis 365 – leer = der Vorlauf des Artikels, sonst 30."))


class ClaimOut(BaseModel):
    """Ein Garantiefall eines Jahres."""
    order: int
    piece: int
    label: str
    day: date
    minutes: int = Field(description="Die Minuten des Auftrags.")
