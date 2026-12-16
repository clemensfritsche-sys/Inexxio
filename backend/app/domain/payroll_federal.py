"""►►► **Die Lohnwerte des Bundes – fest im Code, je Gültigkeitsjahr** (Inhaber 15.12.2026). ◄◄◄

Was überall in der Schweiz gleich gilt (AHV/IV/EO, ALV, Höchstlöhne, Freibetrag, Grenzen), steht
hier – EINE Tabelle, gezeigt in den Sätzen der Gesellschaft (generiert nach ``lib/vocab.ts``,
``FEDERAL_RATES``). Was aus den eigenen Verfügungen kommt (FAK, Suva, Verwaltungskosten, Zulagen
des Kantons, Nummern, Quellensteuer, Spesen, Normalarbeitszeit), trägt der Admin in ``Rates`` ein.

Eine offizielle Schnittstelle (API) für diese Werte gibt es nicht (geprüft 15.12.2026: BSV,
Informationsstelle AHV/IV, seco, opendata.swiss) – die Werte stehen in den Merkblättern und
Mitteilungen; je Wert die Quelle als Kommentar. **Fehlt ein Jahr, rechnet nichts** (``of`` ↔
``missing_problem``): der Lohnlauf hält mit einem Satz an, nie mit einem geratenen Wert.
"""

from __future__ import annotations

from dataclasses import dataclass, fields
from datetime import date
from decimal import Decimal
from typing import Optional

from . import timekeeping as tk

D = Decimal


@dataclass(frozen=True)
class Federal:
    """Die Werte eines Jahres. Prozent je Seite (Person · Firma), Beträge in Franken."""
    #: AHV/IV/EO-Beitrag der Person (die Hälfte von 10.60 %).
    ahv_employee_pct: Decimal
    #: AHV/IV/EO-Beitrag der Firma.
    ahv_employer_pct: Decimal
    #: ALV-Beitrag der Person (die Hälfte von 2.20 %; darüber kein Solidaritätsbeitrag seit 2023).
    alv_employee_pct: Decimal
    #: ALV-Beitrag der Firma.
    alv_employer_pct: Decimal
    #: Höchster ALV-pflichtiger Jahreslohn je Arbeitsverhältnis.
    alv_ceiling_year: Decimal
    #: Höchster versicherter Verdienst UVG je Jahr.
    uvg_ceiling_year: Decimal
    #: Mindestlohn je Monat für Familienzulagen (halbe minimale AHV-Altersrente).
    allowance_min_wage_month: Decimal
    #: AHV-Freibetrag je Monat für Personen über dem Referenzalter.
    retiree_allowance_month: Decimal
    #: Geringfügiger Lohn je Arbeitsverhältnis und Jahr (darunter AHV nur auf Verlangen).
    low_wage_year: Decimal
    #: BVG-Eintrittsschwelle je Jahr (¾ der maximalen AHV-Altersrente × 12).
    bvg_entry_threshold_year: Decimal


#: ►►► **Die Tabelle – je Gültigkeitsjahr der ganze Satz.** ◄◄◄
YEARS: dict[int, Federal] = {
    2026: Federal(
        # Merkblatt 2.01 «Lohnbeiträge an die AHV, IV und EO» (Stand 1.1.2026), Ziffer 3: 10.6 %,
        # je die Hälfte.
        ahv_employee_pct=D("5.30"), ahv_employer_pct=D("5.30"),
        # Merkblatt 2.08 «Beiträge an die Arbeitslosenversicherung» (Stand 1.1.2026): 2.2 % bis
        # 148'200 Franken, je die Hälfte.
        alv_employee_pct=D("1.10"), alv_employer_pct=D("1.10"), alv_ceiling_year=D("148200"),
        # UVV Art. 22 Abs. 1 (Höchstbetrag des versicherten Verdienstes, seit 1.1.2016).
        uvg_ceiling_year=D("148200"),
        # FamZG Art. 13 Abs. 3: halbe minimale Altersrente – 1'260 ÷ 2 (BSV, Renten 2025/2026).
        allowance_min_wage_month=D("630"),
        # Merkblatt 2.01, Ziffer 15–17: 1'400 Franken je Monat, 16'800 je Jahr.
        retiree_allowance_month=D("1400"),
        # Merkblatt 2.01, Ziffer 19 (AHVV Art. 34d): 2'500 Franken je Jahr und Arbeitgeber.
        low_wage_year=D("2500"),
        # BVG Art. 2 Abs. 1, BVV 2 Art. 5 (Grenzbeträge 2025/2026): 22'680 Franken.
        bvg_entry_threshold_year=D("22680")),
    2027: Federal(
        # Merkblatt 2.01 (Beitragssätze unverändert; Gegenprobe KPMG «Beiträge und Leistungen
        # 2027», Stand 1.1.2027): 10.6 %, je die Hälfte.
        ahv_employee_pct=D("5.30"), ahv_employer_pct=D("5.30"),
        # Merkblatt 2.08 (unverändert; Gegenprobe KPMG 2027): 2.2 % bis 148'200 Franken.
        alv_employee_pct=D("1.10"), alv_employer_pct=D("1.10"), alv_ceiling_year=D("148200"),
        # UVV Art. 22 Abs. 1 (unverändert; Gegenprobe KPMG 2027): 148'200 Franken.
        uvg_ceiling_year=D("148200"),
        # FamZG Art. 13 Abs. 3: 1'280 ÷ 2 – Rentenanpassung per 1.1.2027 (BSV, Mitteilung
        # 2.10.2026: Minimalrente 1'280); 7'680 je Jahr.
        allowance_min_wage_month=D("640"),
        # Merkblatt 2.01, Ziffer 15–17 (unverändert; Gegenprobe KPMG 2027): 16'800 je Jahr.
        retiree_allowance_month=D("1400"),
        # Merkblatt 2.01, Ziffer 19 (unverändert; Gegenprobe KPMG 2027): 2'500 Franken.
        low_wage_year=D("2500"),
        # BVV 2 Art. 5 nach der Rentenanpassung 2027 (¾ × 2'560 × 12; Gegenprobe KPMG 2027).
        bvg_entry_threshold_year=D("23040")),
}

#: Die Wörter je Wert – für die Anzeige in den Sätzen der Gesellschaft (``FEDERAL_RATES``).
WORDS: dict[str, str] = {
    "ahv_employee_pct": "AHV/IV/EO Person %",
    "ahv_employer_pct": "AHV/IV/EO Firma %",
    "alv_employee_pct": "ALV Person %",
    "alv_employer_pct": "ALV Firma %",
    "alv_ceiling_year": "ALV-Höchstlohn je Jahr",
    "uvg_ceiling_year": "UVG-Höchstverdienst je Jahr",
    "allowance_min_wage_month": "Mindestlohn für Familienzulagen je Monat",
    "retiree_allowance_month": "AHV-Freibetrag Rentner je Monat",
    "low_wage_year": "Geringfügiger Lohn je Jahr",
    "bvg_entry_threshold_year": "BVG-Eintrittsschwelle je Jahr",
}
assert set(WORDS) == {f.name for f in fields(Federal)}


def missing_problem(year: int) -> Optional[str]:
    """►► **Fehlen die Werte des Bundes für dieses Jahr?** – der Satz, sonst ``None``. ◄◄ Zweite
    Form: ``of`` hält an."""
    return None if year in YEARS else f"Bundeswerte {year} fehlen im Code (domain/payroll_federal)."


def due(today: date) -> list[tuple[int, date]]:
    """►►► **Welche Bundeswerte sind einzutragen?** ◄◄◄ (Jahr, Datum der Aufgabe) – wie die Feiertage
    (``holidays.holiday_tasks``): fehlt das laufende Jahr, sofort (Datum 1.1., dringend); das nächste ab
    1. Oktober, datiert auf den 1. Dezember (ab dann dringend). Gleiche Regel wie ``missing_problem``."""
    out = [(today.year, date(today.year, 1, 1))] if missing_problem(today.year) else []
    if today.month >= tk.HOLIDAYS_DUE_MONTH and missing_problem(today.year + 1):
        out.append((today.year + 1, date(today.year, tk.HOLIDAYS_URGENT_MONTH, 1)))
    return out


def of(year: int) -> Federal:
    """Die Werte des Jahres – ``KeyError`` mit dem Satz, wenn sie fehlen (``missing_problem``)."""
    why = missing_problem(year)
    if why is not None:
        raise KeyError(why)
    return YEARS[year]


def table() -> dict[str, list[tuple[str, str, str]]]:
    """Je Jahr die Werte als (Schlüssel, Wort, Wert) – generiert nach ``lib/vocab.ts``."""
    return {str(y): [(f.name, WORDS[f.name], str(getattr(v, f.name))) for f in fields(Federal)]
            for y, v in sorted(YEARS.items())}
