"""Instanz und Einzelinstanz – die API-Form, **nur lesend**.

Die Menge steht überall als **Anzahl** da, nie als Dezimalzahl: eine Einzelinstanz ist
genau ein Stück, also ist die Menge einer Instanz ihre Anzahl Einzelinstanzen. Es gibt
kein Mengen-Feld, das man setzen könnte.

Es gibt auch keine **Eingabe**-Form mehr: eine Einzelinstanz entsteht mit ihrer Instanz
und die mit einem Auftrag; gelöscht wird nie. Und die Gruppe trägt **keinen Zustand** –
den haben nur ihre Stücke (Testnotizen #675/#678/#679).
"""

from datetime import datetime
from typing import Mapping, Optional

from pydantic import BaseModel, ConfigDict

from ..domain import statuses as st
from .place import UnitPlace


class InstanceUnitResponse(BaseModel):
    """Eine Einzelinstanz – das Arbeitsobjekt."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    suffix: int
    number: str          # <Objektnummer der Instanz>-<suffix>, die sichtbare Identität
    status: str
    #: In welchem Auftrag läuft dieses Stück gerade? ``None`` = in keinem.
    order_object_id: Optional[int] = None
    #: **Wie viele Teile stecken darin?** Nur die Zahl – die Liste kommt auf Klick
    #: (``GET …/units/{suffix}/genealogy``).
    parts_count: int = 0
    #: **Rest** eines Stücks mit Inhalt, lesbar («noch 23 m» → «23 m»); ``None`` = gewöhnliches Teil.
    rest: Optional[str] = None
    #: **Wo dieses Stück liegt** – Halter plus Kette (``services/places``). ``None`` heisst
    #: standortlos, ein regulärer Zustand.
    place: Optional[UnitPlace] = None
    created_at: datetime


class StockState(BaseModel):
    """Ein Zustand mit seiner Menge – ein Segment der Bestandsleiste.

    Die Aufstellung ersetzt den Zustand, den eine Gruppe nicht haben kann: nicht «diese
    Instanz ist freigegeben», sondern «3 freigegeben, 1 im Prozess».

    ``stock`` sagt, in welchen Block das Segment gehört – ``live`` (aktueller Bestand),
    ``history`` (nur noch Datensatz) oder ``unknown``. **Die Zuordnung kommt vom
    Server**, weil sie eine Eigenschaft des Status ist (``domain/statuses.Status.stock``)
    und keine Liste, die eine Oberfläche pflegt. Ein neuer Status wird damit an genau
    einer Stelle ergänzt, und die Bestandsansicht folgt ohne Änderung.
    """

    status: str
    quantity: int
    stock: str


def stock_states(counts: Mapping[str, int]) -> list["StockState"]:
    """Gezählte Zustände → **Segmente**: in Anzeige-Reihenfolge, je mit Zugehörigkeit.

    Die eine Umwandlung. Sie stand an vier Stellen fast gleich – und hätte beim
    Hinzufügen der Zugehörigkeit an vier Stellen nachgezogen werden müssen.
    """
    return [
        StockState(status=s, quantity=n, stock=st.stock_kind(s))
        for s, n in st.in_order(dict(counts))
    ]


class InstanceResponse(BaseModel):
    """Instanz – die Gruppe, mit ihrer Menge und ihrer Aufstellung.

    ``quantity`` ist **gezählt**, nicht gespeichert – die Instanz hat keine Mengen-Spalte.

    Einen ``status`` trägt sie nicht: eine Gruppe hat keinen Zustand, nur ihre Stücke
    haben einen (Testnotiz #675). ``states`` zählt darum auf, statt zu behaupten.

    **Die Nummern der Stücke stehen nicht drin.** Sie kommen seitenweise über
    ``GET /erp/instances/{id}/units`` – eine 5000er-Charge hier vollständig mitzuliefern
    hiesse, jedes Öffnen der Instanz so teuer zu machen wie die ganze Charge, und die
    Oberfläche müsste 5000 Zeilen auf einmal zeichnen.
    """

    id: int
    object_id: int
    article_id: int
    article_object_id: Optional[int] = None
    article_name: Optional[str] = None
    kind: str
    quantity: int
    #: **Rest** im Bestand bei einem Artikel mit Inhalt, lesbar («23 m»); sonst ``None``.
    rest: Optional[str] = None
    states: list[StockState] = []
    created_at: datetime
    updated_at: datetime


class InstanceSummary(BaseModel):
    """Feed-Zeile: ohne die Einzelinstanzen, aber mit ihrer Anzahl **und Aufstellung**.

    ``quantity`` ist die Summe über ``states`` – dieselbe Abfrage, zwei Lesarten. Die
    Zeile behauptet damit keinen Zustand (den hat eine Gruppe nicht), sondern zählt auf.
    """

    id: int
    object_id: int
    article_id: int
    article_name: Optional[str] = None
    kind: str
    quantity: int
    #: **Rest** im Bestand bei einem Artikel mit Inhalt, lesbar («23 m»); sonst ``None``.
    rest: Optional[str] = None
    states: list[StockState] = []
    created_at: datetime
    updated_at: datetime


class UnitPage(BaseModel):
    """Eine Seite Einzelinstanz-Nummern – plus wie viele es insgesamt sind."""

    units: list[InstanceUnitResponse]
    total: int


class GenealogyPart(BaseModel):
    """Ein Teil in einer Stückliste – **abgeleitet**, nicht gespeichert.

    ``still_in`` trennt die beiden Fragen, die eine Stückliste beantworten muss: *was
    wurde verbaut* (der Log, unveränderlich) und *was steckt heute noch drin* (der
    Zustand). Ein ausgebautes Teil bleibt in der Liste – die Vergangenheit bekommt eine
    Fortsetzung, sie wird nicht gelöscht.
    """

    unit_id: int
    number: str
    status: str
    article_name: Optional[str] = None
    article_object_id: Optional[int] = None
    #: In welchem Auftrag wurde es verbaut (die genauere Aussage bei mehreren Erzeugnissen).
    order_object_id: Optional[int] = None
    still_in: bool = True
    #: **Entnommene Menge** aus einem Stück mit Inhalt, lesbar («540 mm») – dann ist das Stück
    #: die Rolle und blieb im Lager. ``None`` = ein ganzes verbautes Teil.
    amount: Optional[str] = None


class GenealogyHost(BaseModel):
    """Ein Auftrag, in dem dieses Stück verbaut wurde, samt dem, was dort entstand."""

    order_object_id: Optional[int] = None
    products: list[GenealogyPart] = []


class Genealogy(BaseModel):
    """**Woraus besteht es – und worin steckt es?** Beide Richtungen, eine Antwort."""

    parts: list[GenealogyPart] = []
    built_into: list[GenealogyHost] = []


class ArticleStock(BaseModel):
    """**Der Bestand eines Artikels** – die eine Antwort auf «was habe ich davon».

    Drei Ebenen in einer Antwort, und keine davon ist ein gespeichertes Feld:
    ``states``/``total`` beschreiben **alle** Stücke des Artikels (nicht nur die
    angezeigte Seite), ``instances`` ist eine Seite Instanzen mit je ihrer eigenen
    Aufstellung, und die Nummern der Stücke holt die Ebene darunter
    (``GET /erp/instances/{id}/units``) – erst auf Klick, nie auf Vorrat.
    """

    states: list[StockState]
    total: int
    instance_total: int
    #: **Rest über alle Stücke** bei einem Artikel mit Inhalt, lesbar («73 m»); sonst ``None``.
    rest: Optional[str] = None
    instances: list[InstanceSummary]

