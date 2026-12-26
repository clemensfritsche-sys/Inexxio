"""Die Mappe zur Konformität an einem Stück (``services/conformity``)."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

from ..domain import conformity as dk
from .common import NamedRef

_KG = "in kg, z. B. «1000» oder «0.5»"


class CaseIn(BaseModel):
    """Die Einordnung – sie trifft ein Mensch."""
    kind: str = Field(max_length=10, description="Was es ist: " + ", ".join(f"{k} = {w}" for k, w in dk.KINDS.items()) + ".")
    excluded: Optional[bool] = Field(None, description=f"Ist es {dk.EXCLUDED}? Leer = weiss nicht (hält an).")
    before: Optional[bool] = Field(None, description=(
        "Nur gefragt vor dem 20.1.2027: Wird sie vor diesem Tag geliefert? Dann gilt das alte Recht. Leer = weiss nicht (hält an)."))
    unforeseen: Optional[bool] = Field(None, description=f"Nur beim Umbau: {dk.CHANGE['unforeseen']}. Leer = weiss nicht.")
    risk: Optional[bool] = Field(None, description=f"Nur beim Umbau: {dk.CHANGE['risk']}. Leer = weiss nicht.")
    measure: Optional[bool] = Field(None, description=f"Nur beim Umbau: {dk.CHANGE['measure']}. Leer = weiss nicht.")
    reason: Optional[str] = Field(None, max_length=1000, description=(
        "Warum es so eingeordnet ist, ein Satz – Pflicht ausser bei «Selbst gebaut»; bei einem wesentlichen Umbau steht er auf der "
        "Erklärung."))


class DataIn(BaseModel):
    """Die Angaben der Maschine."""
    product: str = Field(max_length=200, description="Die Bezeichnung, wie sie auf der Erklärung steht, z. B. «Säulenschwenkkran».")
    description: str = Field(max_length=2000, description="Was sie tut und wofür sie gedacht ist, ein bis drei Sätze.")
    year: Optional[int] = Field(None, description="Das Baujahr, z. B. 2027.")
    lifts: Optional[bool] = Field(None, description="Hebt sie Lasten? Pflicht.")
    capacity_kg: Optional[str] = Field(None, max_length=20, description=f"Die Tragfähigkeit {_KG}; Pflicht, wenn sie Lasten hebt.")
    moment_nm: Optional[str] = Field(None, max_length=20, description=(
        "Das Kippmoment in Nm (Last mal Ausladung, 1 kg = 9.81 N); Pflicht unter 1000 kg, ausser von Hand betrieben."))
    mass_kg: Optional[str] = Field(None, max_length=20, description=(
        f"Das Eigengewicht {_KG}; es steht auf dem Schild. Pflicht für das Schild eines Greifers."))
    hand: bool = Field(False, description=(
        "Von Hand betrieben (kein Motor), oder ein Greifer, eine Traverse: die statische Prüflast ist dann 1.5 statt 1.25 mal."))
    mobile: bool = Field(False, description="Fährt sie selbst oder wird sie gezogen?")
    fixed: Optional[bool] = Field(None, description="Wird sie fest in ein Gebäude eingebaut und erst dort zusammengebaut? Pflicht.")
    site: Optional[str] = Field(None, max_length=300, description="Nur wenn fest eingebaut: die Anschrift dieses Ortes, dann Pflicht.")
    eu: bool = Field(False, description="Geht sie in die EU oder den EWR? Dann nennt die Erklärung EU-Recht, und das Schild trägt CE.")
    acts: list[str] = Field(default_factory=list, max_length=len(dk.ACTS), description=(
        "Weitere Vorschriften: " + ", ".join(f"{k} = {a[0]}" for k, a in dk.ACTS.items()) + "."))
    more_acts: list[str] = Field(default_factory=list, max_length=dk.LINES_MAX, description=(
        "Seltene weitere Vorschriften, je Zeile eine mit Nummer und Datum, z. B. Richtlinie 2000/14/EG (Lärm im Freien)."))
    norms: list[str] = Field(default_factory=list, max_length=dk.LINES_MAX, description=(
        "Die angewandten Normen, je Zeile eine mit Ausgabe, z. B. «EN 16851:2017+A1:2020». Nur Teile angewandt: dazuschreiben, welche. "
        "Leer = keine Norm."))


class PointIn(BaseModel):
    """Die Antwort zu einem Punkt."""
    documents: list[int] = Field(default_factory=list, max_length=20, description="Objektnummern der Dokumente dazu.")
    note: Optional[str] = Field(None, max_length=1000, description=(
        "Ein Satz dazu; ohne Dokument sagt er, warum es keines braucht."))
    static_kg: Optional[str] = Field(None, max_length=20, description=f"Nur Lastprobe: die statische Prüflast {_KG}.")
    dynamic_kg: Optional[str] = Field(None, max_length=20, description=f"Nur Lastprobe: die dynamische Prüflast {_KG}.")
    capacity_kg: Optional[str] = Field(None, max_length=20, description=f"Nur Typenschild: die Tragfähigkeit auf dem Schild {_KG}.")
    ce: Optional[bool] = Field(None, description="Nur Typenschild: trägt es das CE-Zeichen?")


class TakeOverIn(BaseModel):
    source: int = Field(ge=100_000_001, le=999_999_999, description="Objektnummer des Stücks, von dem übernommen wird.")


class EntryOut(BaseModel):
    """Wer eine Antwort gab, und ob sie für dieses Stück gilt."""
    by: Optional[str] = None
    at: datetime
    confirmed: bool = Field(description="Falsch: von einem anderen Stück übernommen, noch nicht bestätigt.")
    from_piece: Optional[int] = None
    again: bool = Field(False, description="Noch zu bestätigen: übernommen, oder die Angaben haben sich seither geändert.")


class PointOut(BaseModel):
    key: str
    word: str
    hint: str
    must: bool = Field(description="Ein Dokument ist Pflicht; sonst genügt ein Satz.")
    draft: Optional[Literal["risk", "manual"]] = Field(None, description="Dieses Papier kann die KI entwerfen.")
    documents: list[NamedRef] = []
    note: str = ""
    static_kg: Optional[str] = None
    dynamic_kg: Optional[str] = None
    capacity_kg: Optional[str] = None
    ce: Optional[bool] = None
    problem: Optional[str] = Field(None, description="Was fehlt oder nicht zusammenpasst – leer: beantwortet.")
    entry: Optional[EntryOut] = None


class ConformityOut(BaseModel):
    """Die Mappe eines Stücks."""
    paper: Literal["own", "maker", "outside", "none", "open"]
    sentence: str = Field(description="Was die Einordnung ergibt.")
    case: Optional[CaseIn] = None
    case_entry: Optional[EntryOut] = None
    data: Optional[DataIn] = None
    data_entry: Optional[EntryOut] = None
    points: list[PointOut]
    missing: int = Field(description="Wie viele Punkte noch fehlen.")
    state: Literal["none", "waiting", "signed", "declined", "outdated"] = Field(description="Die Erklärung am Stück.")
    paper_doc: Optional[int] = Field(None, description="Die jüngste Erklärung.")
    locked: Optional[str] = Field(None, description="Warum sich die Mappe nicht mehr ändert – leer: offen.")
    alone: bool = Field(description="Nur die Person, die unterschreibt, hat an der Mappe gearbeitet.")
    order: Optional[int] = Field(None, description="Der laufende Auftrag des Stücks: dort entsteht die Erklärung.")
    asks_before: bool = Field(description="Vor dem 20.1.2027: die Einordnung fragt nach dem Tag der Lieferung.")
    norms: list[str] = Field(description="Vorschlag aus dem Artikel, solange die Angaben fehlen.")
