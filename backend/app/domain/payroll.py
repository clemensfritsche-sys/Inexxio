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
import hashlib
import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..core import clock
from .errors import Invalid
from .timekeeping import CANTON_CODES
from .words import joined

FIVE = Decimal("0.05")
CENT = Decimal("0.01")
#: So genau zählt ein Zwischenwert – was dahinter steht, ist Rechenrest.
EXACT = Decimal("1e-12")


def round5(x: Decimal) -> Decimal:
    """Auf 0.05 gerundet (kaufmännisch) – die eine Rundung des Lohns. Der Rest einer Teilung zählt nicht: eine
    Summe von Tagesteilen ist sonst 3'306.12499… statt 3'306.125 und fiele 5 Rappen zu tief."""
    return ((Decimal(x).quantize(EXACT) / FIVE).quantize(Decimal(1), rounding=ROUND_HALF_UP) * FIVE).quantize(CENT)


def is_multiple_of_5(x: Decimal) -> bool:
    return (Decimal(x) / FIVE) == (Decimal(x) / FIVE).to_integral_value()


# ─── Die Sätze der Gesellschaft (Soll §B) ─────────────────────────────────────────────

def _pct(lo: str, hi: str, why: str, example: str, required: bool = True):
    return Field(... if required else None, ge=Decimal(lo), le=Decimal(hi), decimal_places=3,
                 description=f"{why} In Prozent ({lo}–{hi}), z. B. {example}.")


def _chf(lo: str, hi: str, why: str, example: str):
    return Field(..., ge=Decimal(lo), le=Decimal(hi), decimal_places=2,
                 description=f"{why} In Franken ({lo}–{hi}), z. B. {example}.")


class QstCanton(BaseModel):
    """Die Quellensteuer eines Kantons in den Sätzen der Gesellschaft (Befund B1)."""
    model_config = ConfigDict(extra="forbid")

    canton: str = Field(min_length=2, max_length=2, description=(
        "Kanton, mit dem abgerechnet wird (Kürzel), z. B. SG."))
    debtor_number: Optional[str] = Field(None, min_length=1, max_length=30, description=(
        "Abrechnungsnummer (SG: «Pers.-Nr.» des Arbeitgebers, kommt mit der ersten "
        "Tarifeinstufung; bis dahin leer), z. B. CHE123456789."))
    period: Literal["monthly", "quarterly"] = Field(description=(
        "Abrechnungsperiode laut Kanton – SG: vierteljährlich unter 10 Personen mit "
        "Quellensteuer (Formular 51.2.11), z. B. quarterly."))
    deadline_days: int = Field(ge=1, le=90, description=(
        "Frist in Tagen nach Ende der Periode – SG: 15, z. B. 15."))

    @field_validator("canton")
    @classmethod
    def _known(cls, v: str) -> str:
        if v not in CANTON_CODES:
            raise ValueError(f"«{v}» ist kein Kantonskürzel.")
        return v


class Rates(BaseModel):
    """►►► **Die Sätze einer eigenen Gesellschaft ab Stichtag** – je Stichtag der ganze Satz. ◄◄◄
    Der Admin trägt nur ein, was aus den eigenen Verfügungen kommt (FAK, Suva, Verwaltungskosten,
    Zulagen des Kantons, Nummern, Quellensteuer, Spesen, Normalarbeitszeit); das Feld nennt die
    Quelle. Was überall gleich gilt (AHV/IV/EO, ALV, Höchstlöhne, Grenzen), steht fest im Code
    (``domain/payroll_federal``)."""
    model_config = ConfigDict(extra="forbid")

    normal_weekly_minutes: int = Field(ge=2100, le=2700, description=(
        "Normalarbeitszeit bei 100 % in Minuten je Woche laut Arbeitsverträgen bzw. "
        "Personalreglement (35–45 h; Höchstarbeitszeit ArG 45 h), z. B. 2550 (42.5 h)."))
    admin_cost_pct: Decimal = _pct("0.00", "5.00", (
        "Verwaltungskosten aus der Beitragsverfügung der Ausgleichskasse – in Prozent der gesamten "
        "AHV/IV/EO-Beiträge (Person und Firma), nicht des Lohns."), "1.80")
    fak_pct: Decimal = _pct("0.00", "4.00", (
        "Beitrag an die Familienausgleichskasse (nur Firma, Basis AHV-Lohn) aus deren Verfügung."), "1.60")
    uvg_bu_pct: Decimal = _pct("0.00", "15.00", "Berufsunfall-Prämie (Firma) aus der Prämienverfügung der Suva.", "0.90")
    uvg_nbu_pct: Decimal = _pct("0.00", "5.00", (
        "Nichtberufsunfall-Prämie aus der Prämienverfügung der Suva; zieht der Lohn der Person ab."), "1.25")
    uvg_nbu_pct_female: Optional[Decimal] = _pct("0.00", "5.00", (
        "Nur wenn die Suva für Frauen einen eigenen NBU-Satz verfügt; leer = derselbe Satz."), "1.40",
        required=False)
    allowance_child: Decimal = _chf("200", "500", (
        "Kinderzulage je Monat im Kanton der Gesellschaft – Familienzulagengesetz TG / Merkblatt FAK."), "215")
    allowance_education: Decimal = _chf("250", "600", "Ausbildungszulage je Monat – TG FamZG §1a.", "280")
    ahv_akonto_monthly: bool = Field(description=(
        "Akonto monatlich laut Verfügung der Ausgleichskasse (bei Lohnsumme über 200'000 im "
        "Jahr), sonst vierteljährlich, z. B. true."))
    ahv_account_number: str = Field(min_length=1, max_length=30, description=(
        "Abrechnungsnummer bei der Ausgleichskasse, aus der Anschlussverfügung, z. B. «100.123»."))
    suva_customer_number: str = Field(min_length=1, max_length=30, description=(
        "Kundennummer der Suva, aus der Police, z. B. «1234-56789.0»."))
    pk_contract_number: Optional[str] = Field(None, min_length=1, max_length=30, description=(
        "Vertragsnummer der Pensionskasse (freiwillig), z. B. «PK-4711»."))
    ahv_fund_name: Optional[str] = Field(None, min_length=1, max_length=80, description=(
        "Name der AHV-Ausgleichskasse (freiwillig, für die Abmeldung beim Austritt), z. B. "
        "«Ausgleichskasse Thurgau»."))
    fak_fund_name: Optional[str] = Field(None, min_length=1, max_length=80, description=(
        "Name der Familienausgleichskasse (freiwillig, für die Abmeldung beim Austritt), z. B. "
        "«Familienausgleichskasse Thurgau»."))
    pk_name: Optional[str] = Field(None, min_length=1, max_length=80, description=(
        "Name der Pensionskasse (freiwillig; im Arbeitsvertrag Ziffer 20 und für die Abmeldung), "
        "z. B. «Sammelstiftung BVG der Allianz Suisse»."))
    qst: list[QstCanton] = Field(default_factory=list, max_length=26, description=(
        "Quellensteuer je Kanton, mit dem abgerechnet wird (dem Wohnkanton der Person, Art. 107 "
        "DBG): Abrechnungsnummer, Periode, Frist. Die Bezugsprovision steht in der Tarifdatei. "
        "Pflicht für den Wohnkanton jeder Person mit Quellensteuer, z. B. "
        "[{\"canton\": \"SG\", \"period\": \"quarterly\", \"deadline_days\": 15}]."))
    expense_rules_approved_on: Optional[date] = Field(None, description=(
        "Datum der Genehmigung des Spesenreglements durch die Steuerverwaltung TG – nur dann "
        "sind Pauschalspesen möglich; leer = kein genehmigtes Reglement, z. B. 2026-11-30."))
    expense_rules_document_id: Optional[int] = Field(None, description=(
        "Objektnummer des Dokuments mit der Genehmigung – Pflicht, wenn das Datum gesetzt ist."))

    def qst_of(self, canton: Optional[str]) -> Optional[QstCanton]:
        return next((q for q in self.qst if q.canton == canton), None)

    @field_validator("qst")
    @classmethod
    def _one_per_canton(cls, v: list[QstCanton]) -> list[QstCanton]:
        seen = [q.canton for q in v]
        if len(seen) != len(set(seen)):
            raise ValueError("Je Kanton nur ein Eintrag.")
        return v

    @model_validator(mode="after")
    def _expense_rules(self):
        if self.expense_rules_approved_on is not None and self.expense_rules_document_id is None:
            raise ValueError("Zur Genehmigung des Spesenreglements gehört ihr Dokument "
                             "(expense_rules_document_id).")
        return self


def rates_valid_from_problem(d: date) -> Optional[str]:
    """Sätze wechseln nie mitten im Monat."""
    return None if d.day == 1 else f"Sätze gelten ab dem 1. eines Monats – nicht ab dem {d.day}."


# ─── Die Anstellung (Soll §C) ─────────────────────────────────────────────────────────

#: ►► **Die Lohnspalten eines Vertrags** (``time_contracts``) – alles, was nicht reine
#: Zeiterfassung ist. EINE Liste: geheim im Log (``domain/log.SECRET_BY_TABLE``), gezeigt in der
#: Anstellung (``time_view``). ◄◄
CONTRACT_COLUMNS = ("monthly_wage", "function", "thirteenth", "flat_expenses",
                    "flat_expenses_kind", "probation_months", "service_from", "ahv_allowance_waived",
                    "overtime_included")

FLAT_KINDS = ("small", "car", "other")
#: Probezeit: vorbelegt 3 Monate, höchstens 3 (OR 335b Abs. 2, schriftlich); ohne Schriftform gilt
#: das Gesetz – 1 Monat (``probation_in_force``).
PROBATION_DEFAULT, PROBATION_MAX, PROBATION_LEGAL = 3, 3, 1
#: Kündigungsfrist in der Probezeit: fest 7 Tage (OR 335b Abs. 1) – keine Abrede.
PROBATION_NOTICE_DAYS = 7
#: Plausibel bei 100 % – ausserhalb eine Warnung.
WAGE_100_LOW, WAGE_100_HIGH = Decimal("3500"), Decimal("30000")
WAGE_MAX = Decimal("100000")
#: Ab diesem Tag ist alles Sache der neuen Gesellschaft (Übernahme von Steiner).
TAKEOVER = date(2027, 1, 1)


def pensum(weekly_minutes: int, normal: int) -> Decimal:
    """Pensum in % – ``weekly_minutes ÷ N × 100``, ungerundet (gezeigt mit einer Stelle)."""
    return Decimal(weekly_minutes) * 100 / Decimal(normal)


def wage_100(wage: Decimal, weekly_minutes: int, normal: int) -> Decimal:
    """Lohn bei 100 % – nur zur Anzeige, auf 0.05 gerundet."""
    return round5(Decimal(wage) * normal / Decimal(weekly_minutes))


def hourly(wage: Decimal, weekly_minutes: int, thirteenth: bool) -> Decimal:
    """►► **Der Stundensatz** = Monatslohn × (13 oder 12) ÷ (Wochenstunden × 52), ungerundet – damit
    wird gerechnet (Auszahlung, Ferienentschädigung, Stundenkonto am Austritt). ◄◄ Gezeigt wird er
    mit ``hourly_rate``."""
    return Decimal(wage) * (13 if thirteenth else 12) / (Decimal(weekly_minutes) / 60 * 52)


def hourly_rate(wage: Decimal, weekly_minutes: int, thirteenth: bool) -> Decimal:
    """Der Stundensatz (``hourly``) auf 4 Stellen – nur zum Zeigen (Vertrag, Zeile der Abrechnung)."""
    return hourly(wage, weekly_minutes, thirteenth).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def _shift(d: date, years: int = 0, months: int = 0) -> tuple[date, bool]:
    """Dasselbe Datum ``years``/``months`` später – und ob es das Datum im Zielmonat gibt
    (sonst der letzte Tag des Zielmonats)."""
    out = clock.add_months(d, years * 12 + months)
    return out, out.day == d.day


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


def probation_in_force(months: Optional[int], written: bool) -> tuple[Optional[int], Optional[str]]:
    """►► **Die Probezeit, die gilt** (OR 335b Abs. 2) – vereinbart nur mit Schriftform: ohne
    unterschriebenen Arbeitsvertrag gilt 1 Monat, dazu der Satz. ◄◄ EINE Regel für den Austrittstag
    (``domain/leaving``) und die Anzeige der Anstellung (``time_view``)."""
    if written or months == PROBATION_LEGAL:
        return months, None
    return PROBATION_LEGAL, (
        f"Probezeit 1 Monat statt {months or 0}: ohne unterschriebenen Arbeitsvertrag gilt die "
        f"gesetzliche Probezeit – eine andere braucht die Schriftform (OR 335b Abs. 2).")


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



# ═══ Durchlauf 2a – der Rechenkern (Soll ``tests/payroll_cases/d2a_soll.md`` §1) ══════════════

class Halt(Exception):
    """►► **Die Person hält an** – mit einem Satz (Soll §5.2/F17), in 2b auch mit mehreren; die
    übrigen laufen weiter. ◄◄"""

    def __init__(self, sentence: str, *more: str):
        super().__init__(sentence)
        self.sentence = sentence
        self.sentences = [sentence, *more]


@dataclass(frozen=True)
class WageKind:
    """►► **Eine Lohnart** (Soll §1.1) – jede trägt alle Basen; ``None`` nur bei einem Abzug. ◄◄"""
    key: str
    word: str
    #: ``+`` · ``-`` · ``±``.
    sign: str
    ahv: Optional[bool]
    alv: Optional[bool]
    uvg: Optional[bool]
    #: ``P`` periodisch · ``A`` aperiodisch · ``-`` nicht quellensteuerpflichtig.
    qst: Optional[str]
    thirteenth: Optional[bool]
    #: Ziffer Lohnausweis.
    la: str
    #: Vom System auf 0.05 gerundet.
    rounded: bool
    #: In welchem Durchlauf gerechnet: ``2a`` · ``2b`` · ``3``.
    built: str
    after_net: bool = False
    #: Eine Zeile von Hand (``pay_lines``) darf diese Art tragen.
    by_hand: bool = False
    deduction: bool = False


def _k(key, word, sign, ahv, alv, uvg, qst, th, la, r, built, **kw) -> WageKind:
    return WageKind(key, word, sign, ahv, alv, uvg, qst, th, la, r, built, **kw)


#: ►►► **Der Katalog der Lohnarten** – Soll §1.1, Zeile für Zeile. ◄◄◄
WAGE_KINDS: dict[str, WageKind] = {k.key: k for k in (
    _k("wage", "Monatslohn", "+", True, True, True, "P", True, "1", True, "2a"),
    _k("thirteenth", "13. Monatslohn", "+", True, True, True, "A", False, "1", True, "2a"),
    _k("bonus", "Bonus / Gratifikation", "+", True, True, True, "A", False, "3", False, "2a", by_hand=True),
    # Der 13. (Spalte ``th``) ist ein Zwölftel der im Jahr bezahlten Monatslöhne (OR 322d, Vertrag
    # Ziffer 9): eine Nachzahlung im laufenden Jahr und eine Korrektur des Lohns ändern diese Löhne –
    # sie tragen ihn (A2, Inhaber 16.12.2026); ein Vorjahr nicht (dessen 13. ist abgerechnet).
    _k("back_pay", "Nachzahlung laufendes Jahr", "+", True, True, True, "A", True, "1", False, "2a",
       by_hand=True),
    # Ziffer 4 Kapitalleistungen – eine Lohnnachzahlung für ein Vorjahr (Wegleitung Rz 28, d3 B3).
    _k("back_pay_prior", "Nachzahlung Vorjahr", "+", True, True, True, "A", False, "4", False, "2a",
       by_hand=True),
    _k("correction", "Korrektur (Lohn)", "±", True, True, True, "P", True, "1", False, "2a", by_hand=True),
    _k("allowance_child", "Kinderzulage", "+", False, False, False, "P", False, "1", True, "2a"),
    _k("allowance_education", "Ausbildungszulage", "+", False, False, False, "P", False, "1", True, "2a"),
    _k("allowance_difference", "Differenzzahlung Familienzulage", "+", False, False, False, "P", False,
       "1", False, "2a"),
    _k("allowance_back_pay", "Nachzahlung Familienzulage", "+", False, False, False, "A", False, "1",
       False, "2a", by_hand=True),
    # Überzeit, nicht bezogene Ferien und ihr Gegenstück sind unregelmässig: aperiodisch, im Teilmonat nie
    # hochgerechnet (KS 45 Ziffer 6.6, namentlich – die FAQ dazu nennt nur die Regel nach Ziffern des Lohnausweises).
    _k("overtime", "Überstunden und Überzeit", "+", True, True, True, "A", False, "1", True, "2b"),
    _k("no_pay", "Lohn entfällt", "-", True, True, True, "P", True, "1", True, "2b"),
    # Ziffer 7: ein Taggeld, das der Arbeitgeber auszahlt, «stets» dort, wo es möglich ist
    # (Wegleitung 2026 Rz 33 und 64; Rz 14 lässt Ziffer 1 zu) – d3 §3, Gegenrechnung 15.12.2026.
    _k("accident_allowance", "Unfalltaggeld", "±", False, False, False, "P", False, "7", True, "2b",
       by_hand=True),
    # Lohnnachgenuss an die Hinterbliebenen (OR 338 Abs. 2): Ziffer 4 wie eine Lohnnachzahlung
    # (Rz 28 «inkl. Lohnnachgenuss»), keine Lohnbeiträge (lohnähnliche Leistung, d3 §3).
    _k("death_pay", "Lohnnachgenuss (OR 338)", "+", False, False, False, "A", False, "4", False, "3",
       by_hand=True),
    # Ferienentschädigung und Minusstunden tragen den 13. nicht: ihr Stundensatz enthält ihn schon
    # (``hourly`` × 13 ÷ 12) – er zählte sonst doppelt. Ebenso die Überstunden (``payout_lines``).
    _k("holiday_pay", "Ferienentschädigung", "±", True, True, True, "A", False, "1", True, "3"),
    _k("time_debit", "Minusstunden", "-", True, True, True, "A", False, "1", True, "3"),
    _k("benefit_car", "Privatanteil Geschäftsauto", "+", True, True, True, "P", False, "2.2", True, "2b"),
    # Der Privatanteil ist kein Geld: er steht im Bruttolohn (Beiträge, Steuer) und geht nach dem Netto wieder ab.
    _k("benefit_back", "Privatanteil Geschäftsauto, schon bezogen", "-", False, False, False, "-", False, "-", True,
       "2b", after_net=True),
    _k("expenses", "Spesen", "+", False, False, False, "-", False, "13.1", False, "2b", after_net=True),
    _k("flat_expenses", "Pauschalspesen", "±", False, False, False, "-", False, "13.2", True, "2b",
       after_net=True),
    _k("advance", "Vorschuss / Rückzahlung", "±", False, False, False, "-", False, "-", False, "2a",
       after_net=True, by_hand=True),
    _k("ded_ahv", "AHV/IV/EO", "-", None, None, None, None, None, "9", True, "2a", deduction=True),
    _k("ded_alv", "ALV", "-", None, None, None, None, None, "9", True, "2a", deduction=True),
    _k("ded_nbu", "NBU", "-", None, None, None, None, None, "9", True, "2a", deduction=True),
    _k("ded_bvg", "Pensionskasse", "-", None, None, None, None, None, "10.1", False, "2a", deduction=True),
    _k("ded_qst", "Quellensteuer", "-", None, None, None, None, None, "12", True, "2a", deduction=True),
)}
#: Was eine Zeile von Hand tragen darf.
BY_HAND = tuple(k for k, v in WAGE_KINDS.items() if v.by_hand)


def kinds_problem(kinds: dict[str, WageKind]) -> Optional[str]:
    """►► **Keine Lohnart ohne alle Basen** (Wächter, Plan §14) – oder der Satz. ◄◄"""
    for k in kinds.values():
        bases = (k.ahv, k.alv, k.uvg, k.qst, k.thirteenth)
        if k.deduction and any(b is not None for b in bases):
            return f"Lohnart «{k.key}»: ein Abzug hat keine Basen."
        if not k.deduction and any(b is None for b in bases):
            return f"Lohnart «{k.key}»: eine Basis fehlt."
        if not k.deduction and k.qst not in ("P", "A", "-"):
            return f"Lohnart «{k.key}»: Quellensteuer ist P, A oder -."
        if k.after_net and (k.ahv or k.alv or k.uvg or k.qst != "-"):
            return f"Lohnart «{k.key}»: nach Netto zählt zu keiner Basis."
        if k.sign not in ("+", "-", "±") or not k.la or k.built not in ("2a", "2b", "3"):
            return f"Lohnart «{k.key}»: Vorzeichen, Ziffer oder Durchlauf fehlt."
    return None


if (_why := kinds_problem(WAGE_KINDS)) is not None:
    raise RuntimeError(_why)


# ─── Tage und Alter (Soll §1.3, §1.5) ─────────────────────────────────────────────────────

#: Privatanteil Geschäftsauto (Wegleitung zum Lohnausweis Rz 21, MWST-Info 08 Ziff. 1.5.2): Prozent des Kaufpreises
#: ohne MWST je Monat, und mindestens so viel.
CAR_PERCENT, CAR_MIN = Decimal("0.9"), Decimal("150")


def car_benefit(price: Decimal) -> Decimal:
    """►► **Was die private Nutzung im Monat wert ist** – MWST inbegriffen; ein angebrochener Monat zählt ganz. ◄◄"""
    return max(round5(price * CAR_PERCENT / 100), CAR_MIN)


def days_360(start: date, end: date) -> int:
    """►► **Tage nach 30/360 im Monat** – der letzte Tag des Monats zählt als 30 (auch im
    Februar), ein Beginn am 31. als 30. ◄◄"""
    last = 30 if end == clock.month_end(end) else min(end.day, 30)
    return max(0, last - min(start.day, 30) + 1)


def ahv_start(born: date) -> date:
    """AHV/IV/EO ab dem 1.1. des Jahres nach dem 17. Geburtstag (AHVG Art. 3)."""
    return date(born.year + 18, 1, 1)


def reference_day(born: date, sex: Optional[str]) -> date:
    """►► **Der Tag des Referenzalters** (AHVG Art. 21, AHV 21): Männer 65; Frauen Jg. ≤ 1960
    64, 1961 64 J. 3 Mt., 1962 + 6 Mt., 1963 + 9 Mt., ab 1964 65. ◄◄"""
    if sex != "female" or born.year >= 1964:
        return _shift(born, years=65)[0]
    months = {1961: 3, 1962: 6, 1963: 9}.get(born.year, 0)
    return _shift(born, years=64, months=months)[0]


def ahv_waiver_matters(born: date, sex: Optional[str], until: date) -> bool:
    """►► **Zählt der Verzicht auf den AHV-Freibetrag?** – erst ab dem Referenzalter
    (``reference_day``): gefragt wird nur, wer es bis ``until`` erreicht oder erreicht hat. ◄◄
    Ohne bekanntes Geschlecht die frühere Regel (Frauen), damit die Frage nie fehlt."""
    return reference_day(born, sex or "female") <= until


def retired(month: date, born: date, sex: Optional[str]) -> bool:
    """Ab dem Monat **nach** dem Referenzalter: kein ALV, Freibetrag."""
    return month >= clock.next_month(reference_day(born, sex))


# ─── Zahltag (Soll §1.10) ──────────────────────────────────────────────────────────────────

def easter(year: int) -> date:
    """Ostersonntag (gregorianisch, Gauss/Meeus)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    lv = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * lv) // 451
    mo = (h + lv - 7 * m + 114) // 31
    return date(year, mo, (h + lv - 7 * m + 114) % 31 + 1)


def bank_holidays(year: int) -> set[date]:
    """►► **Bankfeiertage CH** (SIC: kein Zahlungsverkehr) [A]: Neujahr, Berchtoldstag,
    Karfreitag, Ostermontag, Auffahrt, Pfingstmontag, Bundesfeier, Weihnachten, Stephanstag. ◄◄"""
    e = easter(year)
    return {date(year, 1, 1), date(year, 1, 2), e - timedelta(days=2), e + timedelta(days=1),
            e + timedelta(days=39), e + timedelta(days=50), date(year, 8, 1),
            date(year, 12, 25), date(year, 12, 26)}


PAYDAY = 25


def payday(month: date, holidays: set[date] = frozenset()) -> date:
    """Der Zahltag: der 25.; Samstag, Sonntag oder Feiertag der Gesellschaft → der Werktag davor."""
    d = month.replace(day=PAYDAY)
    while d.weekday() >= 5 or d in holidays:
        d -= timedelta(days=1)
    return d


def execution_day(pay: date) -> date:
    """Die Ausführung: der Bankwerktag **vor** dem Zahltag (Bankkalender CH)."""
    d = pay - timedelta(days=1)
    while d.weekday() >= 5 or d in bank_holidays(d.year):
        d -= timedelta(days=1)
    return d


def bank_day(d: date) -> date:
    """Der nächste Bankwerktag ab ``d`` – ``d`` selbst, wenn er einer ist."""
    while d.weekday() >= 5 or d in bank_holidays(d.year):
        d += timedelta(days=1)
    return d


def low_wage(wage: Decimal, thirteenth: bool, months: int, limit: Decimal) -> bool:
    """►► **Geringfügig?** – Monatslohn × (13/12) × Monate der Anstellung im Jahr ≤ Grenze. ◄◄"""
    year = Decimal(wage) * (Decimal(13) / 12 if thirteenth else 1) * months
    return year <= limit


# ─── Eingabe und Ausgabe der Rechnung (Plan §7.1) ──────────────────────────────────────────

@dataclass(frozen=True)
class Section:
    """Ein Vertragsabschnitt im Monat (Tage einschliesslich)."""
    start: date
    end: date
    wage: Decimal
    minutes: int
    thirteenth: bool
    waived: bool = False
    #: Pauschalspesen des Vertrags je Monat (2b, §1.6) und ihre Art (``flat_expenses_kind``).
    flat: Decimal = Decimal(0)
    flat_kind: Optional[str] = None


@dataclass(frozen=True)
class AllowanceIn:
    """Eine Familienzulage im Monat: ``child`` · ``education`` · ``difference`` (Betrag aus der
    Angabe), ihr Anspruch von–bis (im Monat)."""
    kind: str
    name: str
    start: date
    end: date
    amount: Optional[Decimal] = None


@dataclass(frozen=True)
class HandIn:
    """Eine Zeile von Hand (``pay_lines``)."""
    art: str
    amount: Decimal
    reason: str
    #: Die Ziffer des Lohnausweises, wenn die Zeile die Unterziffer kennt (Spesen, 2b B3).
    la: Optional[str] = None


@dataclass(frozen=True)
class QstIn:
    """Die Quellensteuer einer Person im Monat – die Tarifdatei ist ein ``qst_tariff.Tariff``."""
    tariff: Any
    code: str
    canton: str
    #: Weitere Stelle(n) und Ersatzeinkommen in Prozent (``other_employment``).
    other_pct: int = 0


def sums_of(slip: dict) -> dict:
    """►► **Die Jahressummen einer Abrechnung.** ◄◄ Eine ältere sagt noch nicht, für welchen Monat die Pensionskasse
    abgezogen ist – dann ist es ihr eigener (sonst zöge der nächste Monat sie noch einmal ab) – und nicht, wie viel
    13. Monatslohn sie auszahlte: das steht in ihren Zeilen."""
    sums = dict(slip["sums"])
    month = str(slip["from"])[:7]
    if "bvg_ee" not in sums:
        ee = sum((Decimal(ln["amount"]) for ln in slip["deductions"] if ln["kind"] == "ded_bvg"), Decimal(0))
        sums["bvg_ee"] = {month: str(ee)} if ee else {}
    if "bvg_er" not in sums:
        er = Decimal(slip["employer"].get("bvg") or 0)
        sums["bvg_er"] = {month: str(er)} if er else {}
    if "thirteenth" not in sums:
        sums["thirteenth"] = str(sum((Decimal(ln["amount"]) for ln in slip["earnings"] if ln["kind"] == "thirteenth"),
                                     Decimal(0)))
    return sums


@dataclass
class Year:
    """►► **Das Jahr bis zum Vormonat** – summiert aus den gültigen Abrechnungen dieses
    Arbeitsverhältnisses (Plan §6.5, keine zweite Quelle). ◄◄"""
    ahv_due: Decimal = Decimal(0)
    ahv_base: Decimal = Decimal(0)
    allowance: Decimal = Decimal(0)
    alv_base: Decimal = Decimal(0)
    uvg_due: Decimal = Decimal(0)
    uvg_base: Decimal = Decimal(0)
    days: int = 0
    base_13: Decimal = Decimal(0)
    #: Nur die Monate mit Rentner-Freibetrag (AHVV Art. 6quater): AHV-pflichtig und Basis.
    retired_due: Decimal = Decimal(0)
    retired_base: Decimal = Decimal(0)
    #: Der im Jahr schon bezahlte 13. (Schlussabrechnung vor einem Wiedereintritt).
    thirteenth: Decimal = Decimal(0)
    #: Pensionskasse: was für welchen Monat («2027-01») schon abgezogen bzw. von der Firma getragen ist.
    bvg_ee: dict[str, Decimal] = field(default_factory=dict)
    bvg_er: dict[str, Decimal] = field(default_factory=dict)

    def add(self, sums: dict) -> None:
        for k in ("ahv_due", "ahv_base", "allowance", "alv_base", "uvg_due", "uvg_base",
                  "base_13", "retired_due", "retired_base", "thirteenth"):
            setattr(self, k, getattr(self, k) + Decimal(sums.get(k, "0")))
        for k in ("bvg_ee", "bvg_er"):
            mine = getattr(self, k)
            for m, v in (sums.get(k) or {}).items():
                mine[m] = mine.get(m, Decimal(0)) + Decimal(v)
        self.days += int(sums.get("days", 0))


@dataclass(frozen=True)
class BvgMonth:
    """►► **Ein schon abgerechneter Monat des Jahres** – was die Pensionskasse für ihn nach dem Stand von heute
    kostet (``amount``: Person, Firma; ``None``: keine Angabe) und seine Tage 30/360. ◄◄"""
    month: date
    days: int
    amount: Optional[tuple[Decimal, Decimal]]


@dataclass
class MonthIn:
    month: date
    rates: Rates
    sections: list[Section]
    born: date
    sex: Optional[str]
    allowances: list[AllowanceIn] = field(default_factory=list)
    hand: list[HandIn] = field(default_factory=list)
    #: ``bvg`` am letzten Tag des Monats: (Person, Firma) – ``None``: keine Angabe.
    bvg: Optional[tuple[Decimal, Decimal]] = None
    #: Die schon abgerechneten Monate des Jahres mit ihrem Betrag von heute – für den Nachtrag (P1).
    bvg_past: list[BvgMonth] = field(default_factory=list)
    qst: Optional[QstIn] = None
    year: Year = field(default_factory=Year)
    #: Die Zeit aus M−1 (2b, ``domain/payroll_time.TimeIn``) – ``None``: keine (vor 2027).
    time: Any = None
    #: Die Schlussabrechnung (Lohn 3): der Monat des Austritts – ``None``: eine gewöhnliche.
    final: Optional["FinalIn"] = None
    #: Der Kaufpreis des auch privat gefahrenen Geschäftsautos ohne MWST (``staff_facts`` «company_car»).
    car: Optional[Decimal] = None

    @property
    def fed(self):
        """Die Werte des Bundes im Jahr des Monats (``domain/payroll_federal``) – fehlen sie,
        hält die Abrechnung an (nie ein geratener Wert)."""
        from . import payroll_federal
        why = payroll_federal.missing_problem(self.month.year)
        if why is not None:
            raise Halt(why)
        return payroll_federal.YEARS[self.month.year]


@dataclass(frozen=True)
class FinalIn:
    """►► **Was die Schlussabrechnung zusätzlich weiss** (Soll ``d3_soll.md`` §1) – rein. ◄◄
    Der Schlussstand am Ende von A (Minuten), die Art des Austritts und der Vertrag am Tag A."""
    exit_day: date
    by: str
    vacation: int
    account: int
    wage: Decimal
    weekly_minutes: int
    thirteenth: bool
    #: Der erste Tag der Anstellung im Jahr – ab da ist der 13. verdient («anteilig Jan–März», Quellensteuer).
    since: date = date(2027, 1, 1)
    #: Fristlos (``notice.immediate``) – nach einer fristlosen Entlassung darf abgezogen werden.
    immediate: bool = False
    #: Der Admin bestätigte für diese Schlussabrechnung: «Der Vertrag enthält die Klausel, der
    #: Betrag lässt das Existenzminimum» (Gegenrechnung 15.12.2026, Befund 6).
    deduct: bool = False


#: Die Monate im Satz der Zeile des 13. (Soll ``d3_soll.md`` §1.2).
MONTHS = ("Jan", "Feb", "März", "April", "Mai", "Juni", "Juli", "Aug.", "Sept.", "Okt.", "Nov.",
          "Dez.")
#: Wie das Ende im Satz «kein Abzug (…)» heisst.
END_WORDS = {"company": "Beendigung durch die Firma", "mutual": "Aufhebungsvertrag",
             "fixed_end": "Befristung", "death": "Tod", "employee": "Kündigung durch die Person"}
SEIZABLE = "Abzug nur bis zum pfändbaren Betrag (OR 323b Abs. 2) – Existenzminimum prüfen."
#: Der Vorschlag ohne Bestätigung (H3a ↔ H3b): gerechnet wird ohne Abzug.
PROPOSE = ("Vorschlag: {what} abziehen ({amount}) – nur, wenn der Vertrag die Klausel enthält und der "
           "Betrag das Existenzminimum lässt (OR 323b Abs. 2); bestätigen, dann neu rechnen.")


#: Gegenrechnung 15.12.2026, Befund 9 (H4): der Lohn fiel vor A unter die Hälfte.
HALF_LOST = ("Lohnanspruch endete vor dem Austritt: ab {lost} weniger als der halbe Lohn – die "
             "Nichtberufsunfall-Versicherung deckt nur bis {until} (UVG 3 Abs. 2); die "
             "Abredeversicherung muss bis dann abgeschlossen sein.")
NBU_AFTER = 31


def half_lost_from(days: dict, exit_day: date) -> Optional[date]:
    """►► **Ab wann bis A weniger als der halbe Lohn** – der erste Tag einer ununterbrochenen Folge
    bis A, an der «Lohn entfällt» über der Hälfte liegt und kein Taggeld läuft (UVG 3 Abs. 2);
    ``None``: am Tag A gab es noch mindestens den halben Lohn. ◄◄"""
    def lost(d: date) -> bool:
        x = days.get(d)
        return x is not None and x.off > Decimal("0.5") and not x.allowance
    if not lost(exit_day):
        return None
    d = exit_day
    while lost(d - timedelta(days=1)):
        d -= timedelta(days=1)
    return d


def nbu_until(exit_day: date, lost: Optional[date]) -> date:
    """►► **Tag N «Nachdeckung endet»** – der 31. Tag nach dem letzten Tag mit halbem Lohn (A, oder
    der Tag vor ``lost``). ◄◄ EINE Regel für die Schlussabrechnung und das Papier «Abredeversicherung»."""
    last = exit_day if lost is None else lost - timedelta(days=1)
    return last + timedelta(days=NBU_AFTER)


def vacation_cut(months: int, weeks, weekly_minutes: int) -> int:
    """►► **Ferienkürzung OR 329b Abs. 2** – der erste volle Monat ist frei, je weiterer 1/12 des
    Jahresanspruchs (Wochen × Wochenminuten), auf ganze Minuten **abgerundet** (zu Gunsten der
    Person). ◄◄ Soll ``d3_soll.md`` §2."""
    if months < 2:
        return 0
    return int(Decimal(months - 1) / 12 * Decimal(str(weeks)) * weekly_minutes // 1)


def may_deduct(by: str, immediate: bool) -> bool:
    """►► **Darf ein Minus-Saldo abgezogen werden?** (Entscheid 1, Gegenrechnung 15.12.2026) – nur,
    wenn die Person kündigte oder fristlos entlassen wurde; gerechnet erst mit Bestätigung. ◄◄"""
    return by == "employee" or (by == "company" and immediate)


def hm(minutes: int) -> str:
    """Minuten als «34:00 h» bzw. «−17:00 h»."""
    sign = "−" if minutes < 0 else ""
    m = abs(int(minutes))
    return f"{sign}{m // 60}:{m % 60:02d} h"


def final_lines(m: "MonthIn", warnings: list[str]) -> list:
    """►► **Ferien und Stundenkonto am Austritt** (Soll ``d3_soll.md`` §1.3/§1.4, Entscheid 1). ◄◄
    Positiv: Ferienentschädigung bzw. Auszahlung wie 2b (125 %). Negativ: darf abgezogen werden
    (``may_deduct``), wird es erst mit der Bestätigung des Admins (``deduct``) – sonst ein Vorschlag
    und kein Abzug; sonst ein Satz."""
    from . import payroll_time as pt          # die Auszahlung: payroll_time liest diese Schicht
    f = m.final
    rate = hourly(f.wage, f.weekly_minutes, f.thirteenth)
    shown = hourly_rate(f.wage, f.weekly_minutes, f.thirteenth)
    out: list[Line] = []
    if f.vacation > 0:
        out.append(Line("holiday_pay", round5(Decimal(f.vacation) / 60 * rate),
                        f"{hm(f.vacation)} × {shown}"))
    elif f.vacation < 0:
        _minus(f, Line("holiday_pay", round5(Decimal(f.vacation) / 60 * rate),
                       f"{hm(f.vacation)} × {shown}", word="Ferien zu viel bezogen"),
               f"Ferien {hm(-f.vacation)} zu viel bezogen", out, warnings)
    if f.account > 0:
        p = pt.PayoutIn(f.exit_day, Decimal(f.account) / 60, f.wage, f.weekly_minutes, f.thirteenth)
        out += pt.payout_lines(p, f"Stundenkonto am Austritt {hm(f.account)}")
    elif f.account < 0:
        _minus(f, Line("time_debit", round5(Decimal(f.account) / 60 * rate),
                       f"{hm(f.account)} × {shown}"), f"Stundenkonto {hm(f.account)}", out, warnings)
    if any(ln.amount < 0 for ln in out):
        warnings.append(SEIZABLE)
    return out


def _minus(f: "FinalIn", line: "Line", what: str, out: list, warnings: list[str]) -> None:
    if not may_deduct(f.by, f.immediate):
        warnings.append(f"{what} – kein Abzug ({END_WORDS[f.by]}).")
    elif f.deduct:
        out.append(line)
    else:
        warnings.append(PROPOSE.format(what=what, amount=_s(-line.amount)))


def _pct_of(base: Decimal, pct: Decimal) -> Decimal:
    """Satz × Basis ungerundet, dann ``round5`` (Soll §1.7)."""
    return round5(Decimal(base) * Decimal(pct) / 100)


def _cents(x: Decimal) -> Decimal:
    return Decimal(x).quantize(CENT, rounding=ROUND_HALF_UP)


def _s(x: Optional[Decimal]) -> Optional[str]:
    return None if x is None else str(_cents(x))


def _span(a: date, b: date) -> str:
    return f"{a:%d.%m.}–{b:%d.%m.%Y}"


@dataclass
class Line:
    """Eine Zeile der Abrechnung – Lohnart, Zusatz (Zeitraum, Kind), Basis, Satz, Betrag."""
    kind: str
    amount: Decimal
    note: str = ""
    base: Optional[Decimal] = None
    rate: Optional[Decimal] = None
    #: Die Ziffer des Lohnausweises mit Unterziffer (nur, wo sie von der Sache abhängt, B3).
    la: Optional[str] = None
    #: Ein eigenes Wort, wo die Lohnart zwei Gesichter hat («Ferien zu viel bezogen», Lohn 3 B1).
    word: Optional[str] = None
    #: Der Teil, der den 13. trägt, wo er vom Vertrag abhängt (Grundlohn eines Abschnitts ohne 13.,
    #: «Lohn entfällt» an Tagen ohne 13.) – ``None``: die Lohnart sagt es (``_base_13``). Nicht im JSON.
    base13: Optional[Decimal] = None
    #: Der Teil, der zum Vormonat gehört («Lohn entfällt», Unfalltaggeld): im Teilmonat rechnet ihn die
    #: Quellensteuer nicht auf 30 Tage hoch (``_rate_income``). Nicht im JSON.
    earlier: Decimal = Decimal(0)

    def json(self) -> dict:
        out = {"kind": self.kind, "word": self.word or WAGE_KINDS[self.kind].word, "note": self.note,
               "base": _s(self.base), "rate": None if self.rate is None else f"{self.rate:.2f}",
               "amount": _s(self.amount)}
        if self.la is not None:
            out["la"] = self.la
        return out


def _full(m: MonthIn) -> bool:
    """Ein Abschnitt über den ganzen Monat."""
    s = m.sections
    return len(s) == 1 and s[0].start == m.month and s[0].end == clock.month_end(m.month)


def section_wage(s: Section, month: date) -> Decimal:
    """►► **Der Lohn eines Abschnitts** – der ganze Monat genau der Monatslohn, sonst nach Kalendertagen
    (``round5``). ◄◄ EINE Stelle für die Zeile und den Deckel von «Lohn entfällt» (``payroll_time``)."""
    length, n = calendar.monthrange(month.year, month.month)[1], (s.end - s.start).days + 1
    return _cents(Decimal(s.wage) if n == length else round5(Decimal(s.wage) * n / length))


def _wages(m: MonthIn) -> list[Line]:
    """►► **Grundlohn je Abschnitt** nach Kalendertagen (Soll §1.2 Schritt 2); ganzer Monat ohne
    Wechsel genau der Monatslohn. Ein Abschnitt ohne 13. trägt ihn nicht (``Line.base13``). ◄◄"""
    out = []
    for s in m.sections:
        amount = section_wage(s, m.month)
        out.append(Line("wage", amount, "" if _full(m) else _span(s.start, s.end),
                        base13=amount if s.thirteenth else Decimal(0)))
    return out


def _base_13(m: MonthIn, lines: list[Line]) -> Decimal:
    """►►► **Die Basis des 13. im Monat – EINE Quelle**: jede Zeile, deren Lohnart ihn trägt
    (``WageKind.thirteenth``: Grundlohn, Lohn entfällt, Nachzahlung im laufenden Jahr, Korrektur). ◄◄◄
    Wo der Vertrag entscheidet, sagt die Zeile ihren Teil (``Line.base13``); sonst zählt sie, wenn
    der Monat einen Abschnitt mit 13. hat."""
    with13 = any(s.thirteenth for s in m.sections)
    return sum((ln.base13 if ln.base13 is not None else ln.amount if with13 else Decimal(0)
                for ln in lines if WAGE_KINDS[ln.kind].thirteenth), Decimal(0))


def allowance_amount(rates: Rates, kind: str, amount=None) -> Decimal:
    """►► **Die Familienzulage je Monat** – Kinder- bzw. Ausbildungszulage nach den Sätzen der
    Gesellschaft, die Differenzzahlung mit ihrem Betrag. EINE Stelle (Monat und Unfalltag). ◄◄"""
    if kind == "difference":
        return Decimal(amount or 0)
    return rates.allowance_child if kind == "child" else rates.allowance_education


def _allowances(m: MonthIn, warnings: list[str], stop: Optional[str] = None) -> list[Line]:
    """►► **Familienzulagen** (Soll §1.2 Schritt 3): der Anspruch gilt je ganzer Monat
    (``payroll_time.month_claim``, A3); voll, wenn die Anstellung den Monat deckt, sonst bei Ein- oder
    Austritt ``× days_360 ÷ 30``; nur mit Monatslohn ≥ Mindestlohn. Die Sätze sind die der
    Gesellschaft (Arbeitgeberkanton, FamZG Art. 12). ◄◄"""
    if not m.allowances:
        return []
    if max(Decimal(s.wage) for s in m.sections) < m.fed.allowance_min_wage_month:
        warnings.append(f"Monatslohn unter {m.fed.allowance_min_wage_month} – kein Anspruch auf "
                        f"Familienzulagen.")
        return []
    first, last = m.sections[0].start, m.sections[-1].end
    out = []
    for a in m.allowances:
        if stop is not None:
            warnings.append(f"Familienzulage für {a.name}: {stop}")
            continue
        start, end = max(a.start, first), min(a.end, last)
        if end < start:
            continue
        full = start == m.month and end == clock.month_end(m.month)
        amount = allowance_amount(m.rates, a.kind, a.amount)
        if a.kind == "difference":
            value = amount if full else _cents(amount * days_360(start, end) / 30)
        else:
            value = amount if full else round5(amount * days_360(start, end) / 30)
        out.append(Line(f"allowance_{a.kind}", _cents(value),
                        a.name if full else f"{a.name}, {_span(start, end)}".strip(", ")))
    return out


def _thirteenth(m: MonthIn, base13: Decimal) -> list[Line]:
    """►► **Der 13.** – im Dezember und in der Schlussabrechnung (anteilig, Vertrag Ziffer 9): Basis
    des Jahres (``_base_13`` je Monat) ÷ 12, ohne was im Jahr schon bezahlt ist (Soll 2a §1.2 Schritt 5,
    B5; Lohn 3 §1.2 Schritt 5). ◄◄ Es entscheidet die Basis, nicht der Vertrag im Dezember: wer im Jahr
    auf «ohne 13.» wechselte, bekommt den verdienten Teil."""
    total = m.year.base_13 + base13
    if (m.month.month != 12 and m.final is None) or total <= 0:
        return []
    notes = []
    if m.final is not None:
        notes.append(f"anteilig {MONTHS[m.final.since.month - 1]}–{MONTHS[m.month.month - 1]}")
    if m.final is not None or not any(s.thirteenth for s in m.sections):
        notes.append(f"{_s(total)} ÷ 12")
    if m.year.thirteenth:
        notes.append(f"schon bezahlt {_s(m.year.thirteenth)}")
    return [Line("thirteenth", round5(total / 12) - m.year.thirteenth, joined(notes))]


def _employed_days(m: MonthIn) -> int:
    """Die Beschäftigungstage 30/360 – ein ganzer Monat ist 30, auch mit einem Wechsel am 31."""
    return min(30, sum(days_360(s.start, s.end) for s in m.sections))


def _sum(lines: list[Line], flag: str) -> Decimal:
    return sum((ln.amount for ln in lines if getattr(WAGE_KINDS[ln.kind], flag)), Decimal(0))


def _bases(m: MonthIn, lines: list[Line], days: int) -> dict[str, Decimal]:
    """►► **Die Basen des Monats** (Soll §1.3–1.5): Altersregeln, Freibetrag kumuliert nur über die
    Monate mit Freibetrag (AHVV Art. 6quater) – die AHV-Basis ist nie negativ –, Höchstlöhne ALV
    und UVG kumuliert nach 30/360 (dort darf ein Monat negativ werden). ◄◄"""
    y, r = m.year, m.fed
    liable = m.month >= ahv_start(m.born)
    old = retired(m.month, m.born, m.sex)
    waived = any(s.waived for s in m.sections)
    due = _sum(lines, "ahv") if liable else Decimal(0)
    allowance = r.retiree_allowance_month if (old and not waived and liable) else Decimal(0)
    ahv_cum = y.ahv_due + due
    ahv_base, retired_due, retired_base = due, Decimal(0), Decimal(0)
    if allowance:
        cum = max(Decimal(0), y.retired_due + due - (y.allowance + allowance))
        ahv_base = retired_base = max(Decimal(0), cum - y.retired_base)
        retired_due = due
    all_days = y.days + days
    alv_base = Decimal(0)
    if liable and not old:
        alv_cum = min(ahv_cum, _cents(r.alv_ceiling_year * all_days / 360))
        alv_base = alv_cum - y.alv_base
    uvg_due = _sum(lines, "uvg")
    uvg_cum = min(y.uvg_due + uvg_due, _cents(r.uvg_ceiling_year * all_days / 360))
    return {"ahv_due": due, "ahv_base": ahv_base, "allowance": allowance, "alv_base": alv_base,
            "uvg_due": uvg_due, "uvg_base": uvg_cum - y.uvg_base, "days": Decimal(days),
            "liable": Decimal(int(liable)), "retired": Decimal(int(old)),
            "retired_due": retired_due, "retired_base": retired_base}


def period_days(since: date, until: date) -> int:
    """Die Tage 30/360 über mehrere Monate eines Jahres (KS 45 Ziffer 6.6: 1.1.–15.6. = 165)."""
    if (since.year, since.month) == (until.year, until.month):
        return days_360(since, until)
    return (days_360(since, clock.month_end(since)) + 30 * (until.month - since.month - 1)
            + days_360(until.replace(day=1), until))


def _rate_income(periodic: Decimal, aperiodic: Decimal, days: int, own: Decimal, other: int, *,
                 earlier: Decimal = Decimal(0), thirteenth: Decimal = Decimal(0),
                 period: Optional[int] = None) -> Decimal:
    """►►► **Satzbestimmendes Einkommen** (Soll d2a §1.8 Schritt 5, KS 45 Ziffer 6.6). ◄◄◄ Periodisch, im Teilmonat
    auf 30 Tage hochgerechnet – nie, was zum Vormonat gehört (``earlier``). Der 13. am Austritt auf ein Jahr
    (``period``: die Tage, für die er bezahlt ist; Beispiele 2, 6, 7). Beides mit weiterer Stelle auf den Gesamtgrad
    (er darf über 100 liegen, FAQ zu KS 45 Ziffer 7.3.2), dann die aperiodischen Teile unverändert."""
    x = periodic
    if 0 < days < 30:
        x = x * 30 / days
    x += earlier + (thirteenth * 360 / period if period else thirteenth)
    if other > 0 and own > 0:
        x = x * (own + other) / own
    return _cents(x + aperiodic)


def _qst(m: MonthIn, lines: list[Line], days: int) -> Optional[tuple[Line, dict]]:
    """►► **Die Quellensteuer** (Soll §1.8): QST-Lohn = alle Lohnarten P und A (mit Zulagen),
    Satz aus der Tarifdatei des Wohnkantons, nie unter der Mindeststeuer. ◄◄"""
    q = m.qst
    if q is None:
        return None
    periodic = sum((ln.amount for ln in lines if WAGE_KINDS[ln.kind].qst == "P"), Decimal(0))
    aperiodic = sum((ln.amount for ln in lines if WAGE_KINDS[ln.kind].qst == "A"), Decimal(0))
    allowances = sum((ln.amount for ln in lines if ln.kind.startswith("allowance_")), Decimal(0))
    own = pensum(m.sections[-1].minutes, m.rates.normal_weekly_minutes)
    earlier = sum((ln.earlier for ln in lines if WAGE_KINDS[ln.kind].qst == "P"), Decimal(0))
    paid13 = sum((ln.amount for ln in lines if ln.kind == "thirteenth"), Decimal(0))
    income = _rate_income(periodic - earlier, aperiodic - paid13, days, own, q.other_pct, earlier=earlier,
                          thirteenth=paid13, period=period_days(m.final.since, m.final.exit_day) if m.final else None)
    try:
        row, tax = q.tariff.tax(q.code, periodic + aperiodic, income)
    except Invalid as e:
        raise Halt(str(e)) from None
    facts = {"canton": q.canton, "code": q.code, "kids": row.kids, "rate": f"{row.rate:.2f}",
             "income": _s(income), "base": _s(periodic + aperiodic), "aperiodic": _s(aperiodic),
             "allowances": _s(allowances), "tax": _s(tax), "own_pct": f"{own:.1f}",
             "total_pct": f"{own + q.other_pct:.1f}"}
    return Line("ded_qst", tax, f"{q.canton} {q.code}", periodic + aperiodic, row.rate), facts


#: Wochenstunden, ab denen eine Person gegen Nichtberufsunfall versichert ist (UVV Art. 13).
NBU_MINUTES = 480


def _bvg(m: MonthIn, days: int) -> Optional[tuple[Decimal, Decimal]]:
    """``bvg`` der Angabe für den Monat selbst (``_bvg_of``)."""
    return _bvg_of(m.bvg, days)


def _bvg_of(amount: Optional[tuple[Decimal, Decimal]], days: int) -> Optional[tuple[Decimal, Decimal]]:
    """Der Betrag je Monat (Person, Firma); im Teilmonat ``× days_360 ÷ 30`` auf Rappen (Soll §1.6)."""
    if amount is None:
        return None
    ee, er = (Decimal(x) for x in amount)
    if days >= 30:
        return ee, er
    return _cents(ee * days / 30), _cents(er * days / 30)


def _bvg_open(m: MonthIn) -> list[tuple[date, Decimal, Decimal]]:
    """►► **Was die Pensionskasse für schon abgerechnete Monate des Jahres noch offen lässt** (P1) – je Monat: was er
    nach dem Stand von heute kostet, minus was für ihn schon abgezogen ist (Person, Firma); auch negativ. ◄◄"""
    out, zero = [], (Decimal(0), Decimal(0))
    for p in m.bvg_past:
        key, due = f"{p.month:%Y-%m}", _bvg_of(p.amount, p.days) or zero
        ee, er = due[0] - m.year.bvg_ee.get(key, zero[0]), due[1] - m.year.bvg_er.get(key, zero[0])
        if ee or er:
            out.append((p.month, ee, er))
    return out


def _bvg_back(m: MonthIn) -> tuple[Decimal, Decimal, str]:
    """Der Nachtrag dieser Abrechnung: (Person, Firma, «Nachtrag Januar–März») – 0, wenn nichts offen ist."""
    rows = _bvg_open(m)
    if not rows:
        return Decimal(0), Decimal(0), ""
    names = [clock.MONTHS[d.month - 1] for d, _, _ in rows]
    unbroken = rows[-1][0].month - rows[0][0].month == len(rows) - 1
    word = names[0] if len(names) == 1 else f"{names[0]}–{names[-1]}" if unbroken else ", ".join(names)
    return sum(r[1] for r in rows), sum(r[2] for r in rows), f"Nachtrag {word}"


def _bvg_sums(m: MonthIn, days: int) -> dict[str, dict[str, str]]:
    """Für welchen Monat diese Abrechnung wie viel Pensionskasse trägt – der Monat selbst und jeder nachgetragene."""
    own = _bvg(m, days)
    rows = _bvg_open(m) + ([(m.month, *own)] if own is not None else [])
    return {"bvg_ee": {f"{d:%Y-%m}": _s(ee) for d, ee, _ in rows if ee},
            "bvg_er": {f"{d:%Y-%m}": _s(er) for d, _, er in rows if er}}


def _deductions(m: MonthIn, b: dict, days: int, warnings: list[str]) -> list[Line]:
    """►► **Die Abzüge der Person** (Soll §1.6): AHV/IV/EO, ALV, NBU (ab 8 h), Pensionskasse. ◄◄"""
    r, f, out = m.rates, m.fed, []
    out.append(Line("ded_ahv", _pct_of(b["ahv_base"], f.ahv_employee_pct), "",
                    b["ahv_base"], f.ahv_employee_pct))
    out.append(Line("ded_alv", _pct_of(b["alv_base"], f.alv_employee_pct), "",
                    b["alv_base"], f.alv_employee_pct))
    nbu = r.uvg_nbu_pct_female if (m.sex == "female" and r.uvg_nbu_pct_female is not None) \
        else r.uvg_nbu_pct
    if m.sections[-1].minutes >= NBU_MINUTES:
        out.append(Line("ded_nbu", _pct_of(b["uvg_base"], nbu), "", b["uvg_base"], nbu))
    else:
        warnings.append("Unter 8 h je Woche – nicht gegen Nichtberufsunfall versichert.")
    bvg = _bvg(m, days)
    if bvg is not None and bvg[0] > 0:
        out.append(Line("ded_bvg", bvg[0], "" if days >= 30 else f"{days}/30"))
        if b["retired"]:
            warnings.append("Pensionskasse nach dem Referenzalter – bitte prüfen.")
    back = _bvg_back(m)
    if back[0]:
        out.append(Line("ded_bvg", back[0], back[2]))
    last = m.sections[-1]
    yearly = Decimal(last.wage) * (13 if last.thirteenth else 12)
    if bvg is None and b["liable"] and yearly >= f.bvg_entry_threshold_year:
        warnings.append("Der Betrag der Pensionskasse fehlt (Jahreslohn über der Eintrittsschwelle).")
    return out


def _employer(m: MonthIn, b: dict, ded: list[Line], days: int) -> dict[str, str]:
    """►► **Die Beiträge der Firma** (Soll §1.9) – nicht auf dem Papier der Person. ◄◄"""
    r, f = m.rates, m.fed
    ahv_ee = next(ln.amount for ln in ded if ln.kind == "ded_ahv")
    ahv = _pct_of(b["ahv_base"], f.ahv_employer_pct)
    own = _bvg(m, days)
    bvg = (own[1] if own is not None else Decimal(0)) + _bvg_back(m)[1]
    out = {"ahv": ahv, "admin": _pct_of(ahv_ee + ahv, r.admin_cost_pct),
           "alv": _pct_of(b["alv_base"], f.alv_employer_pct),
           "fak": _pct_of(b["ahv_base"], r.fak_pct), "bu": _pct_of(b["uvg_base"], r.uvg_bu_pct),
           "bvg": bvg}
    out["total"] = sum(out.values(), Decimal(0))
    return {k: _s(v) for k, v in out.items()}


def _total(lines: list[Line]) -> Decimal:
    return sum((ln.amount for ln in lines), Decimal(0))


#: ►► **Eine negative Auszahlung hält an – mit dem Ausweg** (L2): der fehlende Betrag als Vorschuss, den die Person
#: der Firma schuldet; ein späterer Monat zieht ihn mit Minus ab, nach dem Austritt zahlt sie ihn zurück. ◄◄
NEGATIVE = ("Die Auszahlung wäre negativ, es fehlen CHF {missing}. Ausweg: eine Zeile von Hand «{art}» mit "
            "+{missing} – die Person schuldet diesen Betrag; ein späterer Monat zieht ihn mit Minus wieder ab.")


def calc(m: MonthIn) -> dict:
    """►►► **Die Abrechnung eines Monats** (Soll §1.2) – rein, deterministisch, als JSON. ◄◄◄
    Hält an (``Halt``) bei einem Tarif ohne Treffer oder einer negativen Auszahlung."""
    from . import payroll_time
    if not m.sections:
        raise Halt("Kein Lohnvertrag im Monat.")
    t = payroll_time.apply(m, m.time)
    if t.halts:
        raise Halt(*t.halts)
    warnings: list[str] = []
    days = _employed_days(m)
    earn = _wages(m)
    earn += _allowances(m, warnings, t.stop_allowances)
    earn += t.earn
    if m.final is not None:
        earn += final_lines(m, warnings)
        lost = half_lost_from(t.days, m.final.exit_day)
        if lost is not None:
            t.sums["nbu_until"] = nbu_until(m.final.exit_day, lost).isoformat()
            warnings.append(HALF_LOST.format(lost=f"{lost:%d.%m.%Y}",
                                             until=f"{nbu_until(m.final.exit_day, lost):%d.%m.%Y}"))
    hand = [Line(h.art, _cents(h.amount), h.reason, la=h.la) for h in m.hand]
    earn += [ln for ln in hand if not WAGE_KINDS[ln.kind].after_net]
    car = _cents(car_benefit(m.car)) if m.car else None
    if car:
        earn.append(Line("benefit_car", car, f"{CAR_PERCENT} % von CHF {m.car:.2f}" if car > CAR_MIN else "Mindestbetrag"))
    base13 = _base_13(m, earn)
    paid13 = _thirteenth(m, base13)
    earn += paid13
    after = [ln for ln in hand if WAGE_KINDS[ln.kind].after_net] + t.after
    if car:
        after.append(Line("benefit_back", -car))
    warnings += t.warnings
    gross = _total(earn)
    b = _bases(m, earn, days)
    ded = _deductions(m, b, days, warnings)
    qst = _qst(m, earn, days)
    if qst is not None:
        ded.append(qst[0])
    net = gross - _total(ded)
    payout = net + _total(after)
    if payout < 0:
        raise Halt(NEGATIVE.format(missing=f"{-payout:.2f}", art=WAGE_KINDS["advance"].word))
    sums = {k: _s(b[k]) for k in ("ahv_due", "ahv_base", "allowance", "alv_base", "uvg_due",
                                  "uvg_base", "retired_due", "retired_base")}
    sums.update(days=int(b["days"]), base_13=_s(base13), thirteenth=_s(_total(paid13)),
                **_bvg_sums(m, days), **t.sums)
    return {"month": m.month.isoformat(), "from": m.sections[0].start.isoformat(),
            "to": m.sections[-1].end.isoformat(), "earnings": [ln.json() for ln in earn],
            "deductions": [ln.json() for ln in ded], "after_net": [ln.json() for ln in after],
            "gross": _s(gross), "total_deductions": _s(_total(ded)), "net": _s(net),
            "payout": _s(payout), "employer": _employer(m, b, ded, days), "sums": sums,
            "cum": _cum(m, b), "qst": qst[1] if qst is not None else None,
            "ahv_from": None if b["liable"] else ahv_start(m.born).isoformat(),
            "warnings": warnings, "time": t.block}


def _cum(m: MonthIn, b: dict) -> dict[str, str]:
    """Kumuliert im Jahr bis und mit diesem Monat – für den Fuss des Papiers."""
    y = m.year
    return {"ahv": _s(y.ahv_base + b["ahv_base"]), "alv": _s(y.alv_base + b["alv_base"]),
            "uvg": _s(y.uvg_base + b["uvg_base"]), "allowance": _s(y.allowance + b["allowance"]),
            "alv_ceiling": _s(m.fed.alv_ceiling_year * (y.days + int(b["days"])) / 360)}


def checksum(slip: dict) -> str:
    """Die Prüfsumme einer Abrechnung – was die Vorschau zeigte, wird freigegeben (sonst 409)."""
    return hashlib.sha256(json.dumps(slip, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode()).hexdigest()
