"""►►► **Die Personalangaben – der Katalog** (Soll ``tests/payroll_cases/d1_soll.md`` §A). ◄◄◄

Fachschicht ohne Datenbank. Je Art ein Pydantic-Modell – **das Feld erklärt sich** (Beschreibung
mit Beispiel); ``value`` hat genau diese Felder, ein unbekanntes wird abgewiesen
(``unknown_field``), nie still verworfen. Was eine Art mit anderen Angaben verbindet (Bewilligung
nur ohne Schweizer Pass, Ehegatte nur bei Ehe …), prüft ``clean`` mit dem ``Context``.

Jede Art ist lohnrelevant: eine Meldung der Person gilt erst mit der Bestätigung des Admins
(Entscheid 14). Gespeichert, gelesen und bestätigt wird in ``services/staff_facts``.
"""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Callable, Literal, Optional, get_args, get_origin

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from . import iban as iban_rule
from .countries import ISO2
from .errors import Invalid
from . import leaving as _leaving
from .payroll import MARRIED, is_multiple_of_5
from .timekeeping import CANTON_CODES

PERSON, ADMIN = "person", "admin"


def ahv_problem(raw: str) -> Optional[str]:
    """Die AHV-Nummer (AHVN13): 13 Ziffern, beginnt mit 756, Prüfziffer EAN-13."""
    digits = re.sub(r"[.\s]", "", raw or "")
    if not digits.isdigit() or len(digits) != 13:
        return f"Die AHV-Nummer «{raw}» muss 13 Ziffern haben."
    if not digits.startswith("756"):
        return f"Die AHV-Nummer «{raw}» beginnt nicht mit 756."
    s = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(digits[:12]))
    if (10 - s % 10) % 10 != int(digits[12]):
        return f"Die AHV-Nummer «{raw}» hat eine falsche Prüfziffer."
    return None


def ahv_clean(raw: str) -> str:
    if (why := ahv_problem(raw)) is not None:
        raise ValueError(why)
    d = re.sub(r"[.\s]", "", raw)
    return f"{d[:3]}.{d[3:7]}.{d[7:11]}.{d[11:]}"


def _country(v: str) -> str:
    v = (v or "").strip().upper()
    if v not in ISO2:
        raise ValueError(f"«{v}» ist kein Land (ISO-2, z. B. CH).")
    return v


#: ►► **Woraus ein Feld wählt** (``x-pick`` im Schema): ein Land (ISO-2, ``countries.ISO2``), ein
#:    Kanton (``timekeeping.CANTONS``) oder ein Dokument in einem Pflichtfeld (``x-field``) – die
#:    Oberfläche zeigt die Auswahl statt eines Textfelds. ◄◄
COUNTRY: dict[str, Any] = {"x-pick": "country"}
CANTON: dict[str, Any] = {"x-pick": "canton"}


def _doc(field_name: str) -> dict[str, Any]:
    return {"x-pick": "document", "x-field": field_name}


class _Value(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class AhvNr(_Value):
    number: str = Field(title="AHV-Nummer", description="Die 13-stellige AHV-Nummer von der Krankenkassen- oder "
                                    "AHV-Karte, z. B. 756.9217.0769.85.")
    _n = field_validator("number")(classmethod(lambda cls, v: ahv_clean(v)))


#: ►► **Die Wörter einer Auswahl** – Wert → Wort, je Auswahlfeld EINE Tabelle; die erlaubten
#:    Werte SIND ihre Schlüssel (``Literal``), die Oberfläche bekommt sie generiert
#:    (``scripts/dump_vocab`` → ``STAFF_FACT_CHOICES``). ◄◄
SEXES = {"female": "weiblich", "male": "männlich"}


class Sex(_Value):
    sex: Literal[tuple(SEXES)] = Field(  # type: ignore[valid-type]
        title="Geschlecht", description=(
        "Geschlecht wie im AHV-Register – es bestimmt das Referenzalter (Frauen Jahrgang "
        "1961–1963: 64 Jahre plus 3, 6 oder 9 Monate), z. B. female."))


CIVIL = {"single": "ledig", "married": "verheiratet", "registered": "eingetragene Partnerschaft",
         "separated": "getrennt", "divorced": "geschieden", "dissolved": "aufgelöste Partnerschaft",
         "widowed": "verwitwet"}


class CivilStatus(_Value):
    status: Literal[tuple(CIVIL)] = Field(title="Zivilstand", description=(  # type: ignore[valid-type]
        "Zivilstand ab dem Datum des Ereignisses (Heirat, Scheidung …): single (ledig), married "
        "(verheiratet), registered (eingetragene Partnerschaft), separated (getrennt), divorced "
        "(geschieden), dissolved (aufgelöste Partnerschaft) oder widowed (verwitwet), z. B. married."))


class Nationality(_Value):
    countries: list[str] = Field(title="Staatsangehörigkeiten", json_schema_extra=COUNTRY, min_length=1, max_length=3, description=(
        "Alle Staatsangehörigkeiten (ISO-2), die erste ist die, die im Pass steht – mit Schweizer "
        "Pass ist keine Bewilligung nötig, z. B. [\"CH\", \"IT\"]."))

    @field_validator("countries")
    @classmethod
    def _iso(cls, v: list[str]) -> list[str]:
        out = [_country(x) for x in v]
        if len(set(out)) != len(out):
            raise ValueError("Jedes Land steht nur einmal da.")
        return out


PERMITS = {"B": "B – Aufenthalt", "C": "C – Niederlassung", "Ci": "Ci – Familie von Diplomaten",
           "L": "L – Kurzaufenthalt", "G": "G – Grenzgänger", "F": "F – vorläufig aufgenommen",
           "N": "N – Asylsuchende", "S": "S – Schutzstatus"}


class Permit(_Value):
    kind: Literal[tuple(PERMITS)] = Field(title="Art des Ausweises", description=(  # type: ignore[valid-type]
        "Art des Ausländerausweises, wie auf der Karte: B (Aufenthalt), C (Niederlassung), Ci "
        "(Familie von Diplomaten), L (Kurzaufenthalt), G (Grenzgänger), F (vorläufig "
        "aufgenommen), N (Asylsuchende) oder S (Schutzstatus), z. B. B."))
    valid_until: Optional[date] = Field(None, title="Gültig bis", description=(
        "Gültig bis laut Ausweis (Pflicht ausser bei C, dort die Kontrollfrist), z. B. 2029-06-30."))
    document_id: Optional[int] = Field(None, title="Ausweis (Dokument)", json_schema_extra=_doc("staff.permit"), description=(
        "Objektnummer des Dokuments: Foto oder Scan beider Seiten des Ausweises (Feld staff.permit)."))

    @model_validator(mode="after")
    def _until(self):
        if self.kind != "C" and self.valid_until is None:
            raise ValueError("valid_until: Ohne «gültig bis» ist der Ausweis nicht vollständig "
                             "(nur bei C freiwillig).")
        return self


class Church(_Value):
    member: bool = Field(title="Mitglied einer Landeskirche", description=(
        "Mitglied einer Landeskirche (evangelisch-reformiert, römisch-katholisch, christkatholisch) "
        "– das ergibt bei der Quellensteuer den Buchstaben Y, sonst N, z. B. true."))


class Iban(_Value):
    iban: str = Field(title="IBAN", description="IBAN des eigenen Lohnkontos in der Schweiz oder in "
                                  "Liechtenstein, z. B. CH93 0076 2011 6238 5295 7.")
    holder: Optional[str] = Field(None, title="Kontoinhaber (wenn nicht ich)", min_length=1, max_length=70, description=(
        "Kontoinhaber, wenn es nicht der eigene Name ist, z. B. Anna Muster-Keller."))

    @field_validator("iban")
    @classmethod
    def _iban(cls, v: str) -> str:
        if (why := iban_rule.problem(v, wage=True)) is not None:
            raise ValueError(why)
        return iban_rule.compact(v)


RELATIONS = {"own": "eigenes Kind", "step": "Stiefkind", "foster": "Pflegekind"}


class Child(_Value):
    first_name: str = Field(title="Vorname", min_length=1, max_length=60, description="Vorname des Kindes, z. B. Lea.")
    last_name: str = Field(title="Name", min_length=1, max_length=60, description="Name des Kindes, z. B. Muster.")
    born: date = Field(title="Geburtsdatum", description="Geburtsdatum, z. B. 2015-05-04.")
    country: str = Field(title="Wohnland", json_schema_extra=COUNTRY, description="Land, in dem das Kind wohnt – für die Familienzulagen, z. B. CH.")
    ahv_nr: Optional[str] = Field(None, title="AHV-Nummer des Kindes", description=(
        "AHV-Nummer des Kindes (für den Antrag an die Familienausgleichskasse), z. B. 756.1234.5678.97."))
    relation: Literal[tuple(RELATIONS)] = Field(  # type: ignore[valid-type]
        title="Beziehung", description=(
        "Eigenes Kind, Stiefkind oder Pflegekind, z. B. own."))

    _c = field_validator("country")(classmethod(lambda cls, v: _country(v)))
    _a = field_validator("ahv_nr")(classmethod(lambda cls, v: ahv_clean(v) if v else None))


class Spouse(_Value):
    swiss_or_c: bool = Field(title="Schweizer Pass oder Niederlassung C", description=(
        "Hat der Ehegatte den Schweizer Pass oder die Niederlassung C? Dann entfällt die "
        "Quellensteuer, z. B. false."))
    employed: bool = Field(title="Erwerbstätig", description=(
        "Ist der Ehegatte erwerbstätig (auch Teilzeit, auch im Ausland)? Das unterscheidet Tarif "
        "B und C, z. B. true."))
    work_country: Optional[str] = Field(None, title="Arbeitsland", json_schema_extra=COUNTRY, description="Land der Arbeit des Ehegatten (Pflicht, "
                                                          "wenn erwerbstätig), z. B. CH.")
    work_canton: Optional[str] = Field(None, title="Arbeitskanton", json_schema_extra=CANTON, description="Kanton der Arbeit (Pflicht, wenn in der "
                                                         "Schweiz), z. B. SG.")

    @model_validator(mode="after")
    def _work(self):
        if self.work_country:
            self.work_country = _country(self.work_country)
        if self.employed and not self.work_country:
            raise ValueError("work_country: Bei einem erwerbstätigen Ehegatten fehlt das Land der Arbeit.")
        if self.work_canton:
            self.work_canton = self.work_canton.upper()
            if self.work_canton not in CANTON_CODES:
                raise ValueError(f"work_canton: «{self.work_canton}» ist kein Kanton (z. B. SG).")
        if self.employed and self.work_country == "CH" and not self.work_canton:
            raise ValueError("work_canton: Arbeitet der Ehegatte in der Schweiz, fehlt der Kanton.")
        return self


class OtherEmployment(_Value):
    pensum: int = Field(title="Pensum anderswo (%)", ge=0, le=100, description=(
        "Pensum bei anderen Arbeitgebern zusammen in % – 0, wenn keine weitere Stelle, z. B. 20."))
    replacement_pensum: int = Field(title="Ersatzeinkommen (%)", ge=0, le=100, description=(
        "Anteil eines Ersatzeinkommens (z. B. IV-Rente, Taggeld einer anderen Versicherung) in "
        "Prozent eines Vollpensums – 0, wenn keines, z. B. 0."))


ALLOWANCES = {"child": "Kinderzulage", "education": "Ausbildungszulage",
              "difference": "Differenzzahlung"}


class Allowance(_Value):
    kind: Literal[tuple(ALLOWANCES)] = Field(  # type: ignore[valid-type]
        title="Art", description=(
        "Art laut Verfügung der Familienausgleichskasse: child (Kinderzulage), education "
        "(Ausbildungszulage) oder difference (Differenzzahlung), z. B. child. Endet die Zulage, wird "
        "die Angabe beendet."))
    amount: Optional[Decimal] = Field(None, title="Differenzbetrag je Monat", ge=Decimal("0.05"), le=Decimal("1000"), decimal_places=2,
                                      description="Differenzbetrag je Monat laut Verfügung (nur bei "
                                                  "difference), z. B. 15.00.")
    until: Optional[date] = Field(None, title="Bis", description=(
        "Letzter Tag laut Verfügung, nur wenn sie früher endet als das Gesetz – leer: die Kinderzulage "
        "endet von selbst im Monat des 16. Geburtstags (erwerbsunfähig des 20.), die Ausbildungszulage "
        "spätestens im Monat des 25.; z. B. 2031-05-31."))
    disabled: bool = Field(False, title="Erwerbsunfähig", description="Kind ist erwerbsunfähig (Kinderzulage bis 20), z. B. false.")
    document_id: Optional[int] = Field(None, title="Verfügung (Dokument)", json_schema_extra=_doc("staff.allowance"), description=(
        "Objektnummer des Dokuments mit der Verfügung der FAK (Feld staff.allowance)."))

    @model_validator(mode="after")
    def _shape(self):
        if self.kind == "difference" and self.amount is None:
            raise ValueError("amount: Eine Differenzzahlung braucht ihren Betrag.")
        if self.kind != "difference" and self.amount is not None:
            raise ValueError("amount: Einen Betrag gibt es nur bei einer Differenzzahlung – die "
                             "Zulagen stehen in den Sätzen der Gesellschaft.")
        if self.amount is not None and not is_multiple_of_5(self.amount):
            raise ValueError(f"amount: {self.amount} ist kein Vielfaches von 0.05.")
        if self.disabled and self.kind != "child":
            raise ValueError("disabled: Erwerbsunfähig verlängert nur die Kinderzulage.")
        return self


class Bvg(_Value):
    employee: Decimal = Field(title="Anteil Person je Monat", ge=0, le=Decimal("5000"), decimal_places=2, description=(
        "Anteil der Person je Monat laut Beitragsliste der Pensionskasse (auf den Rappen), z. B. 312.40."))
    employer: Decimal = Field(title="Anteil Firma je Monat", ge=0, le=Decimal("10000"), decimal_places=2, description=(
        "Anteil der Firma je Monat laut Beitragsliste, z. B. 368.15."))
    provisional: bool = Field(title="Vorläufig", description=(
        "Vorläufig (Liste fehlt noch, z. B. Betrag des Vorjahres übernommen) – die Aufgabe bleibt, "
        "bis der echte Betrag eingetragen ist, z. B. true."))


class CompanyCar(_Value):
    price: Decimal = Field(title="Kaufpreis ohne MWST", ge=Decimal("1000"), le=Decimal("500000"), decimal_places=2, description=(
        "Kaufpreis des Geschäftsautos ohne MWST (bei Leasing: der Barkaufpreis im Vertrag), z. B. 43000.00 – die Person "
        "fährt es auch privat, ohne dafür zu bezahlen. Der Lohn rechnet daraus 0.9 % je Monat, mindestens CHF 150 "
        "(Lohnausweis Ziffer 2.2, MWST inbegriffen). Gibt sie das Auto zurück, wird die Angabe beendet."))


#: Tarife, die Durchlauf 1/2 rechnet (Ansässige ohne Sonderfall).
QST_LETTERS = "ABCH"


class QstTariff(_Value):
    code: str = Field(title="Tarifcode", description=(
        "Tarifcode laut Verfügung oder eigener Einstufung: Buchstabe (A, B, C, H), Anzahl Kinder, "
        "Kirche (Y/N), z. B. A0N."))
    canton: str = Field(title="Kanton", json_schema_extra=CANTON, description="Kanton, mit dem abgerechnet wird, z. B. TG.")

    @field_validator("code")
    @classmethod
    def _code(cls, v: str) -> str:
        v = v.upper()
        if v[:1] and v[0] in "LMNOPQ":
            raise ValueError(f"Der Grenzgänger-Tarif «{v}» ist nicht unterstützt.")
        if not re.fullmatch(r"[A-Z][0-9][YN]", v):
            raise ValueError(f"«{v}» ist kein Tarifcode (Buchstabe, Ziffer, Y/N – z. B. A0N).")
        if v[0] not in QST_LETTERS:
            raise ValueError(f"Der Tarif «{v[0]}» ist nicht unterstützt (nur A, B, C, H).")
        return v

    @field_validator("canton")
    @classmethod
    def _canton(cls, v: str) -> str:
        if v.upper() not in CANTON_CODES:
            raise ValueError(f"«{v}» ist kein Kanton (z. B. TG).")
        return v.upper()


#: ►► **Wie das Arbeitsverhältnis endet** – jede Art endet über diese Angabe (auch Aufhebung,
#:    Befristung und Tod), es gibt keinen Austrittsvertrag daneben; Soll ``d3_recht.md`` §1.2. ◄◄
NOTICE_BY = {"employee": "Kündigung durch die Person", "company": "Kündigung durch die Firma",
             "mutual": "Aufhebungsvertrag", "fixed_end": "Befristung endet", "death": "Tod"}
assert set(NOTICE_BY) == set(_leaving.BY), "Jede Art des Austritts braucht ihren Wert der Kündigung."


class Notice(_Value):
    by: Literal[tuple(NOTICE_BY)] = Field(title="Wie es endet", description=(  # type: ignore[valid-type]
        "Wie das Arbeitsverhältnis endet: employee (die Person kündigt), company (die Firma "
        "kündigt), mutual (Aufhebungsvertrag), fixed_end (befristet) oder death (Tod), z. B. company. "
        "Der Stichtag ist der Tag, an dem die Kündigung zuging (bei Einschreiben: erster möglicher "
        "Abholtag), z. B. 2027-06-15 – nie in der Zukunft."))
    immediate: bool = Field(False, title="Fristlos", description=(
        "Fristlos aus wichtigem Grund (OR 337) – nur bei employee oder company, z. B. false."))
    requested_exit: Optional[date] = Field(None, title="Genannter Termin", description=(
        "Termin, den die Kündigung nennt bzw. der vereinbart ist (Aufhebung, Befristung, Todestag); "
        "leer = frühester zulässiger. Pflicht bei mutual, fixed_end oder death, z. B. 2027-08-31."))
    bans_checked: bool = Field(False, title="Übrige Sperrgründe geprüft", description=(
        "Geprüft: keine Schwangerschaft, kein Betreuungsurlaub, kein Einsatz in einer Hilfsaktion "
        "des Bundes (OR 336c Abs. 1 lit. c–d) – das ERP kennt diese Zeiten nicht. Pflicht true bei "
        "company, nicht fristlos, nach der Probezeit; gespeichert wird nur das Häkchen, z. B. true."))
    document_id: Optional[int] = Field(None, title="Schreiben (Dokument)", json_schema_extra=_doc("staff.notice"), description=(
        "Objektnummer des Dokuments: das Kündigungsschreiben bzw. der von Hand unterschriebene "
        "Aufhebungsvertrag (Pflicht bei mutual), Feld staff.notice."))
    deduct_ok: bool = Field(False, title="Abzug bestätigt", description=(
        "Der Admin bestätigt für die Schlussabrechnung: «Der Vertrag enthält die Klausel, der Betrag "
        "lässt das Existenzminimum» (OR 323b Abs. 2) – erst dann werden zu viel bezogene Ferien und "
        "Minusstunden abgezogen; nur bei employee oder fristlos durch company, z. B. false."))

    @model_validator(mode="after")
    def _shape(self):
        if self.deduct_ok and not (self.by == "employee" or (self.by == "company" and self.immediate)):
            raise ValueError("deduct_ok: Abgezogen wird nur, wenn die Person kündigt oder fristlos "
                             "entlassen wurde.")
        if self.by not in ("employee", "company"):
            if self.immediate:
                raise ValueError("immediate: Fristlos gibt es nur bei einer Kündigung.")
            if self.requested_exit is None:
                raise ValueError(f"requested_exit: Bei «{NOTICE_BY[self.by]}» ist der Tag Pflicht.")
        if self.by == "mutual" and self.document_id is None:
            raise ValueError("document_id: Ein Aufhebungsvertrag gilt nur schriftlich – das von Hand "
                             "unterschriebene Papier als Dokument ablegen (OR 341).")
        return self


@dataclass(frozen=True)
class Kind:
    key: str
    label: str
    model: type[_Value]
    #: Wer sie einträgt: die Person (gemeldet, Admin bestätigt) oder nur der Admin.
    by: str
    #: Mehrere je Person (Kinder, Zulagen) – der Schlüssel unterscheidet sie.
    keyed: bool = False
    #: Die Wörter seiner Auswahlfelder: Feld → (Wert → Wort) – jedes ``Literal`` hat sie.
    words: dict[str, dict[str, str]] = field(default_factory=dict)


CATALOG: dict[str, Kind] = {k.key: k for k in (
    Kind("ahv_nr", "AHV-Nummer", AhvNr, PERSON),
    Kind("sex", "Geschlecht", Sex, PERSON, words={"sex": SEXES}),
    Kind("civil_status", "Zivilstand", CivilStatus, PERSON, words={"status": CIVIL}),
    Kind("nationality", "Staatsangehörigkeit", Nationality, PERSON),
    Kind("permit", "Ausländerausweis", Permit, PERSON, words={"kind": PERMITS}),
    Kind("church", "Kirchensteuer", Church, PERSON),
    Kind("iban", "Lohnkonto", Iban, PERSON),
    Kind("child", "Kind", Child, PERSON, keyed=True, words={"relation": RELATIONS}),
    Kind("spouse", "Ehegatte", Spouse, PERSON),
    Kind("other_employment", "Weitere Erwerbstätigkeit", OtherEmployment, PERSON),
    Kind("allowance", "Familienzulage", Allowance, ADMIN, keyed=True,
         words={"kind": ALLOWANCES}),
    Kind("bvg", "Beitrag Pensionskasse", Bvg, ADMIN),
    Kind("company_car", "Geschäftsauto, auch privat", CompanyCar, ADMIN),
    Kind("qst_tariff", "Quellensteuer-Tarif", QstTariff, ADMIN),
    Kind("notice", "Kündigung", Notice, ADMIN, words={"by": NOTICE_BY}),
)}
KINDS = tuple(CATALOG)

#: Art → Pflichtfeld ihres Dokuments (``document_id`` mit ``x-pick: document``) – aus dem Schema.
DOCUMENT_FIELDS: dict[str, str] = {
    k: f.json_schema_extra["x-field"] for k, c in CATALOG.items()
    for f in c.model.model_fields.values()
    if isinstance(f.json_schema_extra, dict) and f.json_schema_extra.get("x-pick") == "document"}


def literal_values(annotation: Any) -> Optional[tuple]:
    """Die Werte einer Auswahl – auch einer freiwilligen (``Optional[Literal[…]]``)."""
    if get_origin(annotation) is Literal:
        return get_args(annotation)
    inner = [a for a in get_args(annotation) if get_origin(a) is Literal]
    return get_args(inner[0]) if inner else None


def words_problem(kinds: dict[str, Kind]) -> Optional[str]:
    """►► **Jede Auswahl hat ihre Wörter** – jedes Feld ein Titel, jedes ``Literal`` genau seine
    Werte als Wörter (nicht mehr, nicht weniger); sonst der Satz. Die App startet nicht ohne
    (unten), die Oberfläche bekommt sie generiert. ◄◄"""
    for k in kinds.values():
        for name, f in k.model.model_fields.items():
            if not f.title:
                return f"«{k.label}», Feld «{name}»: der Titel fehlt."
            allowed = literal_values(f.annotation)
            have = k.words.get(name)
            if allowed is None and have is not None:
                return f"«{k.label}», Feld «{name}»: Wörter ohne Auswahl."
            if allowed is not None and set(allowed) != set(have or ()):
                return f"«{k.label}», Feld «{name}»: die Wörter passen nicht zu den Werten {', '.join(allowed)}."
        if extra := set(k.words) - set(k.model.model_fields):
            return f"«{k.label}»: Wörter für unbekannte Felder {', '.join(sorted(extra))}."
    return None


if (_why := words_problem(CATALOG)) is not None:
    raise RuntimeError(_why)

#: Pflicht für jede Anstellung mit Lohn (Soll §0.1) – ``permit`` nur ohne Schweizer Pass.
REQUIRED = ("ahv_nr", "sex", "civil_status", "nationality", "iban")
#: Zusätzlich bei Quellensteuer – ``spouse`` nur bei Ehe.
REQUIRED_QST = ("church", "other_employment", "qst_tariff")


@dataclass
class Context:
    """Was eine Angabe von der Person wissen muss – ohne Datenbank."""
    today: date
    born: Optional[date] = None
    #: Was die Person schon angegeben hat (gemeldet oder bestätigt): ``(kind, key, day) → value``.
    known: Callable[[str, str, date], Optional[dict]] = lambda kind, key, day: None
    #: Alle Werte einer Art (je Schlüssel der jüngste).
    keys: Callable[[str], dict[str, dict]] = lambda kind: {}
    #: Wohnkanton (für den Tarif, Befund B2 – abgerechnet wird mit ihm).
    residence_canton: Optional[str] = None
    warnings: list[str] = field(default_factory=list)


_TEXTS = {
    "missing": "fehlt",
    "literal_error": "ist keiner der erlaubten Werte",
    "bool_parsing": "ist weder true noch false",
    "bool_type": "ist weder true noch false",
    "int_parsing": "ist keine ganze Zahl",
    "int_from_float": "ist keine ganze Zahl",
    "decimal_parsing": "ist keine Zahl",
    "decimal_max_places": "hat zu viele Nachkommastellen",
    "greater_than_equal": "ist zu klein",
    "less_than_equal": "ist zu gross",
    "date_from_datetime_parsing": "ist kein Datum (JJJJ-MM-TT)",
    "date_parsing": "ist kein Datum (JJJJ-MM-TT)",
    "too_short": "ist zu kurz",
    "too_long": "ist zu lang",
    "string_type": "ist kein Text",
    "list_type": "ist keine Liste",
}


def _rejected(kind: Kind, e: ValidationError) -> Invalid:
    """Der erste Fehler als Satz, am Feld ``value.<feld>``."""
    err = e.errors()[0]
    loc = [str(x) for x in err.get("loc") or () if not isinstance(x, int)]
    msg = str(err.get("msg") or "").removeprefix("Value error, ")
    if not loc and ": " in msg and msg.split(": ", 1)[0].isidentifier():
        head, msg = msg.split(": ", 1)
        loc = [head]
    where = "value." + loc[0] if loc else "value"
    if err.get("type") == "extra_forbidden":
        return Invalid(f"Ein Feld «{loc[-1]}» gibt es bei «{kind.label}» nicht – erlaubt: "
                       f"{', '.join(kind.model.model_fields)}.", field=where, code="unknown_field")
    if err.get("type") in _TEXTS:
        shown = err.get("input")
        what = f"«{shown}» " if shown is not None and not isinstance(shown, dict) else ""
        msg = f"{kind.label}, {loc[-1] if loc else 'Wert'}: {what}{_TEXTS[err['type']]}."
        if err["type"] == "literal_error":
            allowed = str(err.get("ctx", {}).get("expected", "")).replace("' or '", "', '")
            msg = msg[:-1] + f" (erlaubt: {allowed})."
    return Invalid(msg, field=where)


def _end_of_month(d: date) -> date:
    return d.replace(day=calendar.monthrange(d.year, d.month)[1])


def _birthday(born: date, years: int) -> date:
    try:
        return born.replace(year=born.year + years)
    except ValueError:              # 29.2.
        return date(born.year + years, 3, 1)


def default_from(kind: str, value: dict, today: date) -> date:
    """Ohne Stichtag: das eigene Kind gilt ab der Geburt, sonst heute."""
    if kind == "child" and value.get("relation") == "own" and value.get("born"):
        return date.fromisoformat(str(value["born"]))
    return today


def _context_problem(kind: str, v: dict, valid_from: date, key: str, ctx: Context
                     ) -> Optional[tuple[str, str]]:
    """Was eine Angabe mit den anderen verbindet – ``(Feld, Satz)`` oder ``None``."""
    known = ctx.known
    if kind == "civil_status" and v["status"] == "separated":
        before = known("civil_status", "", valid_from - timedelta(days=1))
        if not before or before.get("status") not in MARRIED:
            return "value.status", "Getrennt setzt eine Ehe oder eingetragene Partnerschaft voraus."
    if kind == "permit":
        nat = known("nationality", "", valid_from)
        if nat and "CH" in (nat.get("countries") or []):
            return "value.kind", "Schweizer brauchen keine Bewilligung."
        if v.get("valid_until") and date.fromisoformat(v["valid_until"]) < valid_from:
            return "value.valid_until", "«Gültig bis» liegt vor «gilt ab»."
    if kind == "spouse":
        civil = known("civil_status", "", valid_from)
        if not civil or civil.get("status") not in MARRIED:
            return "value", "Angaben zum Ehegatten gibt es nur bei Ehe oder eingetragener Partnerschaft."
    if kind == "child":
        return _child_problem(v, valid_from, ctx)
    if kind == "allowance":
        return _allowance_problem(v, valid_from, key, ctx)
    if kind == "notice" and valid_from > ctx.today:
        return "valid_from", (f"Der Zugang {valid_from:%d.%m.%Y} liegt in der Zukunft – erfasst wird "
                              f"eine Kündigung, die zugegangen ist.")
    return None


def _child_problem(v: dict, valid_from: date, ctx: Context) -> Optional[tuple[str, str]]:
    born = date.fromisoformat(v["born"])
    if born > ctx.today:
        return "value.born", f"Das Geburtsdatum {born:%d.%m.%Y} liegt in der Zukunft."
    if ctx.born is not None and born < _birthday(ctx.born, 12):
        return "value.born", "Das Kind ist weniger als 12 Jahre jünger als die Person – bitte prüfen."
    if v["relation"] == "own" and valid_from != born:
        return "valid_from", "Ein eigenes Kind gilt ab seiner Geburt."
    return None


def allowance_end(kind: str, born: date, disabled: bool = False) -> Optional[date]:
    """►►► **Das gesetzliche Ende einer Familienzulage** (FamZG Art. 3 Abs. 1, FamZV Art. 1) – aus dem
    Geburtsdatum des Kindes, nie von Hand: die Kinderzulage bis Ende des Monats des 16. Geburtstags
    (erwerbsunfähig: des 20.), die Ausbildungszulage längstens bis Ende des Monats des 25. ◄◄◄
    ``None``: kein Ende aus dem Alter (Differenzzahlung – sie endet mit der Verfügung). EINE Regel für
    die Prüfung der Angabe und den Anspruch im Lohn (``payroll_time.claim_on``)."""
    if kind == "child":
        return _end_of_month(_birthday(born, 20 if disabled else 16))
    if kind == "education":
        return _end_of_month(_birthday(born, 25))
    return None


def _allowance_problem(v: dict, valid_from: date, key: str, ctx: Context) -> Optional[tuple[str, str]]:
    child = ctx.keys("child").get(key)
    if child is None:
        return "key", f"Ein Kind «{key}» gibt es bei dieser Person nicht – zuerst das Kind erfassen."
    born = date.fromisoformat(child["born"])
    until = date.fromisoformat(v["until"]) if v.get("until") else None
    if until is not None and until < valid_from:
        return "value.until", "«Bis» liegt vor «gilt ab»."
    limit = allowance_end(v["kind"], born, bool(v.get("disabled")))
    if v["kind"] == "child" and until is not None and until > limit:
        return "value.until", (f"Die Kinderzulage endet spätestens am {limit:%d.%m.%Y} (Ende des "
                               f"Monats des {'20.' if v.get('disabled') else '16.'} Geburtstags).")
    if v["kind"] == "education":
        if _birthday(born, 15) > valid_from:
            return "valid_from", "Die Ausbildungszulage gibt es ab 15 Jahren – das Kind ist jünger."
        if until is not None and until > limit:
            return "value.until", f"Die Ausbildungszulage endet spätestens am {limit:%d.%m.%Y}."
    return None


def _warnings(kind: str, v: dict, ctx: Context, day: date) -> list[str]:
    """Was gespeichert wird, aber geprüft sein will (kein Fehler)."""
    out = []
    if kind == "bvg" and Decimal(v["employer"]) < Decimal(v["employee"]):
        out.append("Die Firma trägt mindestens die Hälfte (Art. 66 BVG) – gilt für alle zusammen, "
                   "bitte prüfen.")
    if kind == "qst_tariff":
        out += tariff_warnings(v, ctx, day)
    return out


def canton_mismatch(tariff: str, residence: str) -> str:
    """Der Satz, wenn der Tarif einen anderen Kanton nennt als den Wohnkanton (Soll 2a F17) –
    Warnung beim Speichern, Halt im Lohnlauf."""
    return f"Der Tarif nennt {tariff}, die Person wohnt in {residence}."


def tariff_warnings(v: dict, ctx: Context, day: date) -> list[str]:
    """►► **Stimmt der Tarif mit den Angaben?** (KS 45) – Warnungen beim Speichern; der Kanton
    ist der **Wohnkanton** (Befund B2), im Lohnlauf ein Halt. ◄◄"""
    code, out = v["code"], []
    civil = (ctx.known("civil_status", "", day) or {}).get("status")
    spouse = ctx.known("spouse", "", day) or {}
    church = (ctx.known("church", "", day) or {}).get("member")
    children = len(ctx.keys("child"))
    married = civil in MARRIED
    letter, n, y = code[0], int(code[1]), code[2]
    expect = ("C" if spouse.get("employed") else "B") if married else ("H" if n >= 1 else "A")
    if civil is not None and letter != expect:
        out.append(f"Tarif {letter} passt nicht zu den Angaben (erwartet {expect}).")
    if church is not None and (y == "Y") != bool(church):
        out.append(f"Kirche «{y}» passt nicht zur Angabe Kirchensteuer.")
    if n > children:
        out.append(f"Der Tarif nennt {n} Kinder, erfasst sind {children}.")
    if ctx.residence_canton and v["canton"] != ctx.residence_canton:
        out.append(f"{canton_mismatch(v['canton'], ctx.residence_canton)} Der Lohnlauf hält für "
                   f"diese Person an.")
    return out


def clean(kind: str, raw: Any, *, valid_from: Optional[date], key: str, ctx: Context
          ) -> tuple[dict, date, list[str]]:
    """►►► **Eine Angabe, wie sie gespeichert wird** – Wert (genau die Felder der Art, normiert),
    Stichtag und Warnungen; sonst abgewiesen mit Satz am Feld (``value.<feld>``). ◄◄◄"""
    k = CATALOG.get(kind)
    if k is None:
        raise Invalid(f"Eine Personalangabe «{kind}» gibt es nicht.", field="kind")
    if raw is None:                 # «gibt es nicht» (ab dem Stichtag, oder berichtigt: nie)
        value: dict = {}
    elif not isinstance(raw, dict):
        raise Invalid(f"«{k.label}» ist ein Objekt mit {', '.join(k.model.model_fields)}.", field="value")
    else:
        try:
            value = k.model.model_validate(raw).model_dump(mode="json", exclude_none=True)
        except ValidationError as e:
            raise _rejected(k, e) from None
    day = valid_from or (default_from(kind, value, ctx.today) if value else ctx.today)
    if day > ctx.today + timedelta(days=366):
        raise Invalid(f"Der Stichtag {day:%d.%m.%Y} liegt mehr als ein Jahr in der Zukunft.",
                      field="valid_from")
    if ctx.born is not None and day < ctx.born:
        raise Invalid(f"Der Stichtag {day:%d.%m.%Y} liegt vor dem Geburtsdatum der Person.",
                      field="valid_from")
    if k.keyed and not key:
        raise Invalid(f"«{k.label}» braucht den Schlüssel (welches Kind).", field="key")
    if not k.keyed and key:
        raise Invalid(f"«{k.label}» hat keinen Schlüssel.", field="key")
    if not value:
        return value, day, []
    problem = _context_problem(kind, value, day, key, ctx)
    if problem is not None:
        raise Invalid(f"{problem[1]}", field=problem[0])
    return value, day, _warnings(kind, value, ctx, day)


def value_schemas() -> dict[str, Any]:
    """Je Art das JSON-Schema von ``value`` – für die Beschreibung der Route (KI, Oberfläche)."""
    return {k: c.model.model_json_schema() for k, c in CATALOG.items()}


# ─── Lesen: die eine Regel über eine Kette (ohne Datenbank) ─────────────────────────────

def head(rows: list[Any]) -> Optional[Any]:
    """Die jüngste Zeile einer Kette (``kind`` + ``key``) – die, die keine andere ersetzt hat."""
    gone = {r.replaces_id for r in rows if r.replaces_id}
    live = [r for r in rows if r.id not in gone]
    return max(live, key=lambda r: r.id) if live else None


def pick(rows: list[Any], day: date, *, confirmed: bool = True) -> Optional[Any]:
    """►►► **Was am Tag ``day`` gilt** – die Zeilen EINER Kette (``kind`` + ``key``). ◄◄◄

    Gezählt werden nur bestätigte Zeilen (``confirmed``; sonst auch gemeldete – «was die Person
    angegeben hat»). Eine **Berichtigung** (``correction``) streicht ihre Vorgängerin ganz – die
    galt nie so (über gemeldete, nicht gezählte Zwischenzeilen hinweg bis zur gezählten). Sonst
    verdrängt eine jüngere Zeile mit einem Stichtag **gleich oder früher** eine ältere ganz; eine
    mit späterem Stichtag gilt **ab dann**, davor die ältere (Heirat: ledig bis zum Tag davor). Am
    Tag gilt die verbleibende Zeile mit dem spätesten Stichtag ≤ ``day``; ihr Wert leer (``{}``)
    heisst «gibt es nicht» → ``None``. Eine gemeldete, noch nicht bestätigte Zeile ändert also
    nichts – bis dahin gilt die vorige bestätigte (Entscheid 14)."""
    due = [r for r in alive(rows, confirmed=confirmed) if r.valid_from <= day]
    found = due[-1] if due else None
    return found if found is not None and found.value else None


def alive(rows: list[Any], *, confirmed: bool = True) -> list[Any]:
    """►► **Die Zeilen einer Kette, die je gelten** – nach Stichtag, die erste ab ihrem Stichtag bis
    zur nächsten (``pick`` liest daraus den Tag; die Kündigung liest daraus jedes Arbeitsverhältnis,
    ``services/time_book.ends``). ◄◄ Berichtigt ist gestrichen, eine jüngere Zeile mit gleichem oder
    früherem Stichtag verdrängt eine ältere ganz."""
    counts = (lambda r: r.confirmed_by is not None or not confirmed)
    by_id = {r.id: r for r in rows}
    counted = sorted((r for r in rows if counts(r)), key=lambda r: r.id)
    dead: set[int] = set()
    for r in counted:
        if getattr(r, "correction", False):
            before = by_id.get(r.replaces_id)
            while before is not None and not counts(before):
                before = by_id.get(before.replaces_id)
            if before is not None:
                dead.add(before.id)
    live = [r for r in counted if r.id not in dead]
    return sorted((r for i, r in enumerate(live)
                   if not any(s.valid_from <= r.valid_from for s in live[i + 1:])),
                  key=lambda r: (r.valid_from, r.id))
