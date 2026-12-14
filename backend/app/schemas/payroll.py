"""Lohn (Durchlauf 1) – was über die API-Grenze geht: Personalangaben und Sätze."""

from datetime import date, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from ..domain import payroll as _pr
from ..domain import staff_facts as _sf


def _kinds() -> str:
    return "; ".join(f"'{k.key}' = {k.label}" + (" (nur Admin)" if k.by == _sf.ADMIN else "")
                     + (" – mit key" if k.keyed else "") for k in _sf.CATALOG.values())


class StaffFactIn(BaseModel):
    """►► **Eine Personalangabe melden oder (Admin) eintragen** – sie ersetzt die jüngste ihrer
    Art (und ihres ``key``). ◄◄ Was die Person meldet, gilt erst mit der Bestätigung des Admins."""
    kind: Literal[tuple(_sf.CATALOG)] = Field(description="Welche Angabe: " + _kinds() + ".")
    value: Optional[dict[str, Any]] = Field(
        description="Der Wert als Objekt – die Felder je Art stehen in x-value-by-kind (z. B. "
                    "ahv_nr: {\"number\": \"756.1234.5678.97\"}). null = gibt es nicht: ab "
                    "valid_from nicht mehr (Scheidung des Ehegatten …), mit correction=true gar nie "
                    "(ein irrtümlich erfasstes Kind) – nur, wenn es die Angabe schon gibt.",
        json_schema_extra={"x-value-by-kind": _sf.value_schemas()})
    valid_from: Optional[date] = Field(None, description="Gilt ab (JJJJ-MM-TT, höchstens ein Jahr voraus); leer = je Art ein sinnvoller Tag (heute bzw. das Datum im Wert).")
    key: str = Field("", max_length=24, pattern=r"^[0-9A-Za-z\-]*$", description="Nur bei Kind und Familienzulage: welches Kind (1, 2, …); ein neues Kind ohne key bekommt die nächste Nummer.")
    replaces_id: Optional[int] = Field(None, description="Id der Angabe, die diese ersetzt (die jüngste ihrer Art) – ist sie inzwischen ersetzt, 409.")
    correction: bool = Field(False, description="true = Berichtigung: die jüngste Angabe war falsch und galt nie so (Heirat am 1.6. statt am 1.5.: im Mai ledig); leer valid_from = ihr Stichtag. false = ab valid_from geändert, davor gilt die bisherige (Heirat: bis zum Tag davor ledig).")


class StaffFactOut(BaseModel):
    id: int
    kind: str
    label: str
    key: str
    valid_from: date
    value: Optional[dict[str, Any]] = Field(description=(
        "Die Felder der Art (siehe ``StaffFactIn.value``) – ``null``: gibt es nicht (ab dem "
        "Stichtag, bei einer Berichtigung: nie), z. B. ein irrtümlich erfasstes Kind."))
    #: Bestätigt vom Admin (sonst gemeldet: gilt noch nicht).
    confirmed: bool
    confirmed_by: Optional[str] = None
    created_by: Optional[str] = None
    created_at: datetime
    #: Die jüngste ihrer Kette (nur sie lässt sich ersetzen oder bestätigen).
    current: bool
    #: Gilt heute (die bestätigte, die am Tag zählt).
    in_force: bool
    #: Berichtigt die vorige (die galt nie so) – sonst ab dem Stichtag geändert.
    correction: bool = False


class MissingOut(BaseModel):
    key: str
    label: str
    section: str
    by: Literal["person", "admin"]


class StaffFactsView(BaseModel):
    """Die Personalangaben einer Person – je Kette alle Zeilen, die neueste zuerst."""
    person_object_id: int
    facts: list[StaffFactOut]
    missing: list[MissingOut]
    #: Quellensteuer-pflichtig heute (nach Bestätigtem; leer, solange die Staatsangehörigkeit fehlt).
    qst_liable: Optional[bool] = None
    #: Der Wohnkanton aus der privaten Standardanschrift (Soll §D) und der Satz, wenn er fehlt.
    canton: Optional[str] = None
    canton_problem: Optional[str] = None
    #: Darf der Betrachter bestätigen und die Arten des Admins eintragen?
    may_admin: bool = False
    warnings: list[str] = []


class RatesIn(BaseModel):
    """►► **Die Sätze einer eigenen Gesellschaft ab Stichtag** – der ganze Satz, ab dem 1. eines
    Monats; eine Berichtigung ist ein neuer Satz mit demselben Stichtag. ◄◄"""
    valid_from: date = Field(description="Gilt ab dem 1. eines Monats (JJJJ-MM-01).")
    rates: _pr.Rates = Field(description="Die Sätze aus den Verfügungen (je Feld die Quelle).")


class RatesRowOut(BaseModel):
    id: int
    valid_from: date
    rates: dict[str, Any]
    created_by: Optional[str] = None
    created_at: datetime


class RatesView(BaseModel):
    company_object_id: int
    #: Die Sätze heute (sonst leer).
    current: Optional[dict[str, Any]] = None
    rows: list[RatesRowOut]
    warnings: list[str] = []
