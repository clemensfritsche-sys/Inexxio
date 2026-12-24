"""►►► **Die Kostenarten – eine feste Liste im Code** (E6-1, Bau-Soll ``e5b-e6-ausland-ausgaben.md`` §4.3, D10). ◄◄◄

Eine Kostenart steht an einem **Ausgabe-Beleg der Gesellschaft** (``vouchers.cost_kind``, R58): wofür das Geld ging,
wenn es an keinem Auftrag hängt. Am Auftrag gibt es keine – der Auftrag ist der Kostenträger.

Gespeichert wird nur der **Schlüssel**; Wort und Hover stehen hier und werden nach ``lib/vocab.ts`` generiert
(``COST_KINDS``). Ein Eintrag wird ``retired`` (nicht mehr wählbar, alte Belege bleiben gültig) – nie gelöscht.
**Keine Kontonummer im Code** (R77): die Zuordnung zum KMU-Kontenrahmen steht nur im Bau-Soll §4.3 als Vorschlag für
die Kontierung (B2). **Vorläufig** – der Treuhänder nimmt die Liste ab (TH14, ``docs/backlog.md``).

**Die Sozialversicherungen** (AHV, Unfall, PK) sind kein neuer Aufwand: der Lohnlauf hat sie schon gebucht, die Rechnung
gleicht nur die Schuld aus (Konto 223). Auf ihnen steht nie MWST (MWSTG Art. 21 Abs. 2 Ziff. 18) – ``vat=False``.

Zwei Formen einer Regel: ``cost_kind_problem`` ↔ ``assert_cost_kind`` · ``vat_problem`` ↔ ``assert_vat``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from .errors import Invalid
from .words import either


@dataclass(frozen=True)
class CostKind:
    """Eine Kostenart: das Wort, wofür sie steht (Hover), ob sie noch wählbar ist und ob MWST darauf stehen kann."""

    word: str
    hint: str
    retired: bool = False
    vat: bool = True


#: ►►► **Die Kostenarten, in der Reihenfolge der Auswahl** (vorläufig, §4.3). ◄◄◄
KINDS: dict[str, CostKind] = {
    "material": CostKind("Material und Waren", "Material und Handelsware, die an keinem Auftrag hängt"),
    "subcontract": CostKind("Fremdarbeiten", "Arbeiten Dritter für unsere Leistungen (Verzinken, Laser, Prüfstelle)"),
    "rent": CostKind("Miete und Nebenkosten", "Halle, Büro, Parkplätze, Nebenkosten"),
    "repair": CostKind("Unterhalt und Reparaturen", "Maschinen, Werkzeug, Einrichtung, Gebäude"),
    "leasing": CostKind("Leasing", "Leasing von Maschinen und Geräten"),
    "vehicle": CostKind("Fahrzeuge", "Service, Treibstoff, Abgaben, Leasing der Fahrzeuge"),
    "insurance": CostKind("Versicherungen und Gebühren", "Sachversicherungen, Haftpflicht, Bewilligungen, Gebühren – AHV, "
                          "Unfall (Suva) und Pensionskasse gehören zu «Sozialversicherungen»"),
    "social": CostKind("Sozialversicherungen (AHV, Unfall, PK)", "Rechnungen von Ausgleichskasse, Suva, Pensionskasse, "
                       "Familienkasse – die Kosten stehen schon im Lohnlauf, die Rechnung gleicht die Schuld aus, ohne MWST",
                       vat=False),
    "energy": CostKind("Energie und Entsorgung", "Strom, Gas, Wasser, Entsorgung"),
    "office": CostKind("Büro und Kommunikation", "Büromaterial, Telefon, Internet, Porto"),
    "it": CostKind("Informatik und Software", "Software-Abos (Onshape, Google), Hardware unter CHF 1'000"),
    "advice": CostKind("Treuhand und Beratung", "Treuhand, Prüfung der Jahresrechnung, Recht, Beratung"),
    "marketing": CostKind("Werbung", "Website, Inserate, Messen, Werbegeschenke"),
    "staff_other": CostKind("Weiterbildung und Personal", "Kurse, Personalsuche, Arbeitskleider"),
    "asset": CostKind("Anschaffung (Anlage)", "Maschine, Fahrzeug, Einrichtung ab CHF 1'000 – wird aktiviert"),
    "other": CostKind("Übriges", "Was in keine Art passt – der Treuhänder ordnet zu"),
}


def word_of(key: Optional[str]) -> Optional[str]:
    """Das Wort einer Kostenart – auch einer stillgelegten; ein unbekannter Schlüssel bleibt, wie er ist."""
    if key is None:
        return None
    found = KINDS.get(key)
    return found.word if found is not None else key


def choices() -> list[str]:
    """Die wählbaren Kostenarten (nicht ``retired``), in ihrer Reihenfolge."""
    return [k for k, c in KINDS.items() if not c.retired]


def with_vat() -> list[str]:
    """Die wählbaren Kostenarten, auf denen MWST stehen kann (Vorsteuer von Hand, Einfuhr)."""
    return [k for k in choices() if KINDS[k].vat]


def vat_problem(key: Optional[str]) -> Optional[str]:
    """►► **Warum auf dieser Kostenart keine MWST steht** – oder ``None``: Beiträge an Sozialversicherungen sind von der
    Steuer ausgenommen, eine Vorsteuer darauf gibt es nie. ◄◄"""
    found = KINDS.get(str(key))
    if found is None or found.vat:
        return None
    return (f"Auf «{found.word}» steht nie MWST – steht welche auf der Rechnung, ist es eine andere Kostenart.")


def assert_vat(key: Optional[str], field: str = "cost_kind") -> None:
    """Dieselbe Regel als Tor, am Feld, das die Steuer trägt."""
    why = vat_problem(key)
    if why:
        raise Invalid(why, field=field)


def cost_kind_problem(key: Any) -> Optional[str]:
    """►► **Warum das keine wählbare Kostenart ist** – oder ``None`` (L2): aus der Liste, nicht stillgelegt. ◄◄"""
    if key is None or str(key).strip() == "":
        return "An der Gesellschaft braucht eine Lieferantenrechnung ihre Kostenart (wofür ging das Geld?)."
    found = KINDS.get(str(key))
    if found is None:
        return f"«{key}» ist keine Kostenart. Möglich: {either([KINDS[k].word for k in choices()])}."
    if found.retired:
        return f"Die Kostenart «{found.word}» ist stillgelegt – eine andere wählen."
    return None


def assert_cost_kind(key: Any) -> str:
    """Dieselbe Regel als Tor, am Feld ``cost_kind`` – gibt den Schlüssel zurück."""
    why = cost_kind_problem(key)
    if why:
        raise Invalid(why, field="cost_kind")
    return str(key)
