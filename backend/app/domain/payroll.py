"""►►► **Lohn – die Fachschicht** (``docs/konzept/lohn-bauplan.md``, Soll ``tests/payroll_cases/d1_soll.md``). ◄◄◄

Ohne Datenbank. Durchlauf 1 bringt:

* ``Rates`` – die Sätze einer eigenen Gesellschaft ab Stichtag (Soll §B). **Kein Wert steht im
  Code**: jedes Feld sagt, woher der Admin ihn nimmt (Verfügung, Merkblatt); der Bereich ist nur
  Plausibilität.
* Die **abgeleiteten Werte der Anstellung** (Soll §C.2): Pensum, Lohn bei 100 %, Stundensatz,
  Dienstjahr, Ende der Probezeit, frühester Austritt – je EINE Funktion, nie gespeichert.
* Die **Quellensteuer-Pflicht** (Soll §0.1) und der **Wohnkanton** (Soll §D).
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .timekeeping import CANTON_CODES

FIVE = Decimal("0.05")
CENT = Decimal("0.01")


def round5(x: Decimal) -> Decimal:
    """Auf 0.05 gerundet (kaufmännisch) – die eine Rundung des Lohns."""
    return ((Decimal(x) / FIVE).quantize(Decimal(1), rounding=ROUND_HALF_UP) * FIVE).quantize(CENT)


def is_multiple_of_5(x: Decimal) -> bool:
    return (Decimal(x) / FIVE) == (Decimal(x) / FIVE).to_integral_value()


# ─── Die Sätze der Gesellschaft (Soll §B) ─────────────────────────────────────────────

def _pct(lo: str, hi: str, why: str, example: str, required: bool = True):
    return Field(... if required else None, ge=Decimal(lo), le=Decimal(hi), decimal_places=3,
                 description=f"{why} In Prozent ({lo}–{hi}), z. B. {example}.")


def _chf(lo: str, hi: str, why: str, example: str):
    return Field(..., ge=Decimal(lo), le=Decimal(hi), decimal_places=2,
                 description=f"{why} In Franken ({lo}–{hi}), z. B. {example}.")


class Rates(BaseModel):
    """►►► **Die Sätze einer eigenen Gesellschaft ab Stichtag** – je Stichtag der ganze Satz. ◄◄◄
    Der Admin trägt alles aus den Verfügungen ein; das Feld nennt die Quelle."""
    model_config = ConfigDict(extra="forbid")

    normal_weekly_minutes: int = Field(ge=2100, le=2700, description=(
        "Normalarbeitszeit bei 100 % in Minuten je Woche laut Arbeitsverträgen bzw. "
        "Personalreglement (35–45 h; Höchstarbeitszeit ArG 45 h), z. B. 2550 (42.5 h)."))
    ahv_employee_pct: Decimal = _pct("4.00", "7.00", "AHV/IV/EO-Anteil der Person – Merkblatt AHV 2.01, Ziffer 3.", "5.30")
    ahv_employer_pct: Decimal = _pct("4.00", "7.00", "AHV/IV/EO-Anteil der Firma – Merkblatt AHV 2.01.", "5.30")
    admin_cost_pct: Decimal = _pct("0.00", "5.00", (
        "Verwaltungskosten aus der Beitragsverfügung der Ausgleichskasse – in Prozent der gesamten "
        "AHV/IV/EO-Beiträge (Person und Firma), nicht des Lohns."), "1.80")
    admin_cost_tiered: bool = Field(description=(
        "Die Kasse staffelt die Verwaltungskosten nach der Lohnsumme (dann hält der Lohnlauf an), "
        "z. B. false."))
    alv_employee_pct: Decimal = _pct("0.50", "2.00", "ALV-Anteil der Person – Merkblatt AHV 2.08.", "1.10")
    alv_employer_pct: Decimal = _pct("0.50", "2.00", "ALV-Anteil der Firma – Merkblatt AHV 2.08.", "1.10")
    alv_ceiling_year: Decimal = _chf("100000", "250000", (
        "Höchster ALV-pflichtiger Jahreslohn je Arbeitsverhältnis – Merkblatt AHV 2.08; darüber "
        "keine ALV."), "148200")
    fak_pct: Decimal = _pct("0.00", "4.00", (
        "Beitrag an die Familienausgleichskasse (nur Firma, Basis AHV-Lohn) aus deren Verfügung."), "1.60")
    uvg_bu_pct: Decimal = _pct("0.00", "15.00", "Berufsunfall-Prämie (Firma) aus der Prämienverfügung der Suva.", "0.90")
    uvg_nbu_pct: Decimal = _pct("0.00", "5.00", (
        "Nichtberufsunfall-Prämie aus der Prämienverfügung der Suva; zieht der Lohn der Person ab."), "1.25")
    uvg_nbu_pct_female: Optional[Decimal] = _pct("0.00", "5.00", (
        "Nur wenn die Suva für Frauen einen eigenen NBU-Satz verfügt; leer = derselbe Satz."), "1.40",
        required=False)
    uvg_ceiling_year: Decimal = _chf("100000", "250000", "Höchster versicherter Verdienst UVG – Suva.", "148200")
    allowance_child: Decimal = _chf("200", "500", (
        "Kinderzulage je Monat im Kanton der Gesellschaft – Familienzulagengesetz TG / Merkblatt FAK."), "215")
    allowance_education: Decimal = _chf("250", "600", "Ausbildungszulage je Monat – TG FamZG §1a.", "280")
    allowance_min_wage_month: Decimal = _chf("500", "1000", (
        "Mindestlohn je Monat für den Anspruch auf Familienzulagen (halbe minimale AHV-Rente) – "
        "BSV/Merkblatt 6.08."), "640")
    retiree_allowance_month: Decimal = _chf("1000", "2000", (
        "AHV-Freibetrag je Monat für Personen über dem Referenzalter – Merkblatt AHV 2.01, Ziffer "
        "15–17."), "1400")
    low_wage_year: Decimal = _chf("1000", "5000", (
        "Grenze geringfügiger Lohn je Arbeitsverhältnis und Jahr – Merkblatt AHV 2.01, Ziffer 19 "
        "(darunter hält die Person im Lohnlauf an)."), "2500")
    bvg_entry_threshold_year: Decimal = _chf("15000", "35000", (
        "BVG-Eintrittsschwelle je Jahr – nur für die Warnung «BVG-Betrag fehlt», BSV."), "23040")
    ahv_akonto_monthly: bool = Field(description=(
        "Akonto monatlich laut Verfügung der Ausgleichskasse (bei Lohnsumme über 200'000 im "
        "Jahr), sonst vierteljährlich, z. B. true."))
    ahv_account_number: str = Field(min_length=1, max_length=30, description=(
        "Abrechnungsnummer bei der Ausgleichskasse, aus der Anschlussverfügung, z. B. «100.123»."))
    suva_customer_number: str = Field(min_length=1, max_length=30, description=(
        "Kundennummer der Suva, aus der Police, z. B. «1234-56789.0»."))
    pk_contract_number: Optional[str] = Field(None, min_length=1, max_length=30, description=(
        "Vertragsnummer der Pensionskasse (freiwillig), z. B. «PK-4711»."))
    qst_debtor_number: Optional[str] = Field(None, pattern=r"^CHE[0-9]{9}$", description=(
        "Abrechnungsnummer Quellensteuer (ID SSL) = UID ohne Satzzeichen, erteilt von der "
        "Steuerverwaltung TG – StP 122 Ziff. 4.2; Pflicht, sobald eine Person Quellensteuer "
        "zahlt, z. B. CHE123456789."))
    qst_commission_pct: Optional[Decimal] = _pct("0.00", "5.00", (
        "Bezugsprovision der Quellensteuer nach Einreichungsart: 2 % elektronisch, 1 % sonst – "
        "StP 122 Ziff. 6.5; Pflicht, sobald eine Person Quellensteuer zahlt."), "2.00",
        required=False)
    expense_rules_approved_on: Optional[date] = Field(None, description=(
        "Datum der Genehmigung des Spesenreglements durch die Steuerverwaltung TG – nur dann "
        "sind Pauschalspesen möglich; leer = kein genehmigtes Reglement, z. B. 2026-11-30."))
    expense_rules_document_id: Optional[int] = Field(None, description=(
        "Objektnummer des Dokuments mit der Genehmigung – Pflicht, wenn das Datum gesetzt ist."))

    @model_validator(mode="after")
    def _expense_rules(self):
        if self.expense_rules_approved_on is not None and self.expense_rules_document_id is None:
            raise ValueError("Zur Genehmigung des Spesenreglements gehört ihr Dokument "
                             "(expense_rules_document_id).")
        return self


#: AHV/IV/EO zusammen – weicht die Summe ab, ist das eine Warnung (kein Fehler).
AHV_TOTAL = Decimal("10.60")


def rates_warnings(r: Rates) -> list[str]:
    out = []
    if r.ahv_employee_pct + r.ahv_employer_pct != AHV_TOTAL:
        out.append(f"AHV/IV/EO zusammen {r.ahv_employee_pct + r.ahv_employer_pct} % – üblich sind "
                   f"{AHV_TOTAL} %; bitte prüfen.")
    return out


def rates_valid_from_problem(d: date) -> Optional[str]:
    """Sätze wechseln nie mitten im Monat."""
    return None if d.day == 1 else f"Sätze gelten ab dem 1. eines Monats – nicht ab dem {d.day}."


# ─── Die Anstellung (Soll §C) ─────────────────────────────────────────────────────────

#: ►► **Die Lohnspalten eines Vertrags** (``time_contracts``) – alles, was nicht reine
#: Zeiterfassung ist. EINE Liste: geheim im Log (``domain/log.SECRET_BY_TABLE``), gezeigt in der
#: Anstellung (``time_view``). ◄◄
CONTRACT_COLUMNS = ("monthly_wage", "function", "thirteenth", "no_overtime_surcharge", "arg_group",
                    "flat_expenses", "flat_expenses_kind", "probation_months", "notice_months",
                    "probation_notice_days", "service_from", "ahv_allowance_waived", "exit_kind",
                    "exit_reason")

ARG_GROUPS = ("industry", "office", "executive")
FLAT_KINDS = ("small", "car", "other")
EXIT_KINDS = ("employee", "company", "mutual", "fixed_end", "death")
#: Probezeit: Gesetz 1 Monat, höchstens 3 (OR 335b).
PROBATION_DEFAULT, PROBATION_MAX = 1, 3
PROBATION_NOTICE_DEFAULT = 7
#: Plausibel bei 100 % – ausserhalb eine Warnung.
WAGE_100_LOW, WAGE_100_HIGH = Decimal("3500"), Decimal("30000")
WAGE_MAX = Decimal("100000")
#: Ab diesem Tag ist alles Sache der neuen Gesellschaft (Übernahme von Steiner).
TAKEOVER = date(2027, 1, 1)


def pensum(weekly_minutes: int, normal: int) -> Decimal:
    """Pensum in % – ``weekly_minutes ÷ N × 100``, ungerundet (gezeigt mit einer Stelle)."""
    return Decimal(weekly_minutes) * 100 / Decimal(normal)


def minutes_of(pct: Decimal, normal: int) -> int:
    """Eingabe in % → ganze Minuten (``round_half_up``); die Minuten sind die Wahrheit."""
    return int((Decimal(pct) * normal / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def wage_100(wage: Decimal, weekly_minutes: int, normal: int) -> Decimal:
    """Lohn bei 100 % – nur zur Anzeige, auf 0.05 gerundet."""
    return round5(Decimal(wage) * normal / Decimal(weekly_minutes))


def hourly_rate(wage: Decimal, weekly_minutes: int, thirteenth: bool) -> Decimal:
    """Stundensatz = Monatslohn × (13 oder 12) ÷ (Wochenstunden × 52) – auf 4 Stellen gezeigt."""
    hours = Decimal(weekly_minutes) / 60 * 52
    return (Decimal(wage) * (13 if thirteenth else 12) / hours).quantize(Decimal("0.0001"),
                                                                        rounding=ROUND_HALF_UP)


def _shift(d: date, years: int = 0, months: int = 0) -> tuple[date, bool]:
    """Dasselbe Datum ``years``/``months`` später – und ob es das Datum im Zielmonat gibt
    (sonst der letzte Tag des Zielmonats)."""
    m = d.month - 1 + months
    y, m = d.year + years + m // 12, m % 12 + 1
    last = calendar.monthrange(y, m)[1]
    return date(y, m, min(d.day, last)), d.day <= last


def anniversary(start: date, years: int) -> date:
    """Der Jahrestag – ``start`` 29.2. ist in Nicht-Schaltjahren der **1.3.** (Soll §C.2)."""
    d, exact = _shift(start, years=years)
    return d if exact else d + timedelta(days=1)


def service_year(start: date, d: date) -> int:
    """►► **Das Dienstjahr am Tag ``d``** = 1 + volle Jahre seit ``start``. ◄◄"""
    years = d.year - start.year
    while years > 0 and anniversary(start, years) > d:
        years -= 1
    return years + 1


def probation_end(start: date, months: Optional[int]) -> Optional[date]:
    """Ende der Probezeit: der Tag vor dem gleichen Datum ``months`` Monate später; gibt es das
    Datum im Zielmonat nicht, sein letzter Tag. 0 Monate: keine Probezeit (``None``)."""
    if not months:
        return None
    d, exact = _shift(start, months=months)
    return d - timedelta(days=1) if exact else d


def legal_notice_months(year: int) -> int:
    """OR 335c: 1. Dienstjahr 1 Monat, 2.–9. 2 Monate, ab dem 10. 3 Monate."""
    return 1 if year <= 1 else 2 if year <= 9 else 3


def earliest_exit(*, start: date, probation_months: Optional[int],
                  probation_notice_days: Optional[int], notice_months: Optional[int],
                  received: date) -> date:
    """►► **Frühester Austritt** bei Zugang der Kündigung am Tag ``received`` (OR 335b/335c). ◄◄
    In der Probezeit: Zugang + Tage (Standard 7), an jedem Wochentag. Danach: n Monate auf das
    Monatsende – vereinbart oder nach dem Dienstjahr am Tag des Zugangs."""
    end = probation_end(start, probation_months)
    if end is not None and received <= end:
        return received + timedelta(days=probation_notice_days
                                    if probation_notice_days is not None else PROBATION_NOTICE_DEFAULT)
    n = notice_months or legal_notice_months(service_year(start, received))
    target, _ = _shift(received.replace(day=1), months=n)
    return target.replace(day=calendar.monthrange(target.year, target.month)[1])


# ─── Quellensteuer und Wohnkanton (Soll §0.1, §D) ───────────────────────────────────────

def is_swiss(nationality: Optional[dict]) -> bool:
    return bool(nationality) and "CH" in (nationality.get("countries") or [])


MARRIED = ("married", "registered")


def qst_liable(*, nationality: Optional[dict], permit: Optional[dict],
               civil_status: Optional[dict], spouse: Optional[dict]) -> bool:
    """►► **Quellensteuer-pflichtig?** (Art. 83 DBG) – ohne Schweizer Pass, ohne C, und nicht
    verheiratet mit jemandem mit Schweizer Pass oder C. ◄◄"""
    if is_swiss(nationality):
        return False
    if permit and permit.get("kind") == "C":
        return False
    married = bool(civil_status) and civil_status.get("status") in MARRIED
    return not (married and spouse and spouse.get("swiss_or_c"))


def canton_of(address: Any) -> tuple[Optional[str], Optional[str]]:
    """►► **Der Wohnkanton** aus der privaten Standardanschrift (``region``, Land CH) – und der
    Satz, wenn es keinen gibt. ◄◄ ``address``: hat ``country`` und ``region`` (oder ``None``)."""
    if address is None:
        return None, "Wohnkanton fehlt – private Anschrift über die Suche wählen."
    country = (getattr(address, "country", None) or "").strip().upper()
    if country and country not in ("CH", "SCHWEIZ"):
        return None, "Der Wohnort liegt im Ausland – Grenzgänger sind nicht gebaut."
    region = (getattr(address, "region", None) or "").strip().upper()
    if region not in CANTON_CODES:
        return None, "Wohnkanton fehlt – private Anschrift über die Suche wählen."
    return region, None

