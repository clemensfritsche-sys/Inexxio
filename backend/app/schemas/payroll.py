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


class NoticeIn(BaseModel):
    """Eine Kündigung prüfen, ohne sie zu speichern (dieselbe Rechnung wie beim Speichern)."""
    value: dict[str, Any] = Field(description="Der Wert wie bei der Personalangabe «notice» "
                                              "(siehe StaffFactIn.value, x-value-by-kind.notice).")
    valid_from: date = Field(description="Tag des Zugangs der Kündigung (JJJJ-MM-TT).")


class NoticeStepOut(BaseModel):
    day: Optional[date] = Field(None, description="Der Tag nach diesem Schritt (leer: nichtig)")
    text: str = Field(description="Was dieser Schritt rechnet, in einem Satz")
    source: str = Field("", description="Die Rechtsgrundlage, z. B. «OR 336c Abs. 2»")


class NoticePreviewOut(BaseModel):
    """►► **Was diese Kündigung bewirkt** – der Austrittstag A Schritt für Schritt, Hinweise,
    nichtig, und ob sie so gespeichert werden kann. ◄◄"""
    day: Optional[date] = Field(None, description="Der Austrittstag A (leer: nichtig)")
    steps: list[NoticeStepOut] = Field(default_factory=list)
    hints: list[str] = Field(default_factory=list, description="Hinweise (mündlich, Missbrauch, "
                                                               "Freistellung …) – nie ein Halt")
    void: Optional[str] = Field(None, description="Nichtig (OR 336c Abs. 2): der Satz")
    earliest: Optional[date] = Field(None, description="Nichtig: der erste Tag, an dem neu gekündigt "
                                                       "werden kann")
    too_early: Optional[str] = Field(None, description="Der gewünschte Termin war zu früh: der Satz, "
                                     "auf welchen Tag sie gilt (sonst leer)")
    probation: bool = Field(False, description="Zugang in der Probezeit")
    problem: Optional[str] = Field(None, description="Warum sie so nicht gespeichert wird (sonst leer)")
    field: Optional[str] = Field(None, description="Das Feld des Problems")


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


# ─── Durchlauf 2a: der Lohnlauf ─────────────────────────────────────────────────────────────

_MONTH = r"^20[0-9]{2}-(0[1-9]|1[0-2])$"


class ReleaseIn(BaseModel):
    """►► **Prüfen und freigeben** – je Person die Prüfsumme der Vorschau, die man gesehen hat. ◄◄
    Hat sich eine Abrechnung inzwischen geändert, 409 – die Vorschau neu laden."""
    people: dict[int, str] = Field(
        min_length=1, description="Objektnummer der Person → Prüfsumme (64 Zeichen) aus der Vorschau "
                                  "(``people[].checksum``).")


class PayLineIn(BaseModel):
    """►► **Eine Zeile von Hand** für Person und Monat (nur Admin) – sie übersteht ein Neu-Freigeben. ◄◄"""
    month: str = Field(pattern=_MONTH, description="Der Monat, JJJJ-MM (ab 2027-01).")
    art: Literal[tuple(_pr.BY_HAND)] = Field(description="Die Lohnart: " + "; ".join(
        f"'{k}' = {_pr.WAGE_KINDS[k].word}" for k in _pr.BY_HAND) + ".")
    amount: str = Field(max_length=16, pattern=r"^-?[0-9]+(\.[0-9]{1,2})?$",
                        description="Betrag in CHF, z. B. 500.00 (eine Korrektur auch negativ).")
    reason: str = Field(min_length=1, max_length=300, description="Der Grund – steht auf der Abrechnung nicht, im Log schon.")


class ExpenseConfirmIn(BaseModel):
    """►► **Eine Spesenquittung bestätigen** (nur Admin) – Betrag in CHF (eine Fremdwährung rechnet
    der Admin um), Art und Datum; ausbezahlt mit der nächsten Abrechnung nach Netto. ◄◄"""
    amount: str = Field(max_length=16, pattern=r"^[0-9]+(\.[0-9]{1,2})?$",
                        description="Betrag in CHF, über 0, z. B. 86.40.")
    kind: Literal["travel", "other"] = Field(description=(
        "Art für den Lohnausweis: travel = Reise, Verpflegung, Übernachtung (13.1.1), other = übrige "
        "(13.1.2, mit «word»)."))
    day: date = Field(description="Datum der Quittung (JJJJ-MM-TT), nicht in der Zukunft.")
    word: Optional[str] = Field(None, max_length=80, description="Bei «other» Pflicht: wofür, z. B. Fachbuch.")
    vat: Optional[str] = Field(None, max_length=16, pattern=r"^[0-9]+(\.[0-9]{1,2})?$", description=(
        "Die MWST auf der Quittung in CHF, alle Sätze zusammen, z. B. 6.47 – sie kommt als Vorsteuer zurück; steht "
        "keine darauf, leer."))


class VoidIn(BaseModel):
    """Eine Zeile von Hand zurücknehmen (append-only: eine Gegenzeile)."""
    reason: str = Field(min_length=1, max_length=300, description="Warum die Zeile falsch war.")


class LateSettleIn(BaseModel):
    """►► **Ein Nachlauf ist von Hand geregelt** – ausserhalb des ERP, genau dieser Unterschied. ◄◄"""
    digest: str = Field(min_length=64, max_length=64, description="Welcher Unterschied: die Prüfsumme aus dem Lauf "
                                                                  "(``people[].settle``).")
    reason: str = Field(min_length=1, max_length=300, description="Wie es geregelt ist, z. B. «mit dem Steueramt geklärt, "
                                                                  "Brief vom 3.3.» – ohne Beträge.")


class PaidIn(BaseModel):
    """►► **Bezahlt** – eine Zahlungsdatei des Monats ist ausgeführt. ◄◄"""
    day: date = Field(description="Ausgeführt am (JJJJ-MM-TT) – nie in der Zukunft und nie vor dem Ausführungstag der "
                                  "Datei (``files[].execution``).")
    msg_id: Optional[str] = Field(None, max_length=60, description="Welche Datei: ihre Nummer aus dem Lauf "
                                  "(``files[].msg_id``); leer = die älteste noch offene des Monats.")


class QstReportIn(BaseModel):
    """►► **Quellensteuer abrechnen** – das Dokument für Kanton und Periode, in die ``month`` fällt;
    erst nach dem Ende der Periode. ◄◄"""
    canton: Literal["SG"] = Field(description="Der Kanton (heute nur SG).")
    month: str = Field(pattern=_MONTH, description="Ein Monat der Periode, JJJJ-MM.")


class AkontoIn(BaseModel):
    """►► **AHV-Akonto bezahlt** für eine Periode mit dem Betrag der Akontorechnung – damit fällt
    die Aufgabe weg; je Periode einmal (sonst 409). ◄◄"""
    period: str = Field(pattern=r"^20[0-9]{2}-(0[1-9]|1[0-2]|Q[1-4])$",
                        description="Die Periode: JJJJ-Qn (vierteljährlich) oder JJJJ-MM (monatlich).")
    amount: str = Field(max_length=16, pattern=r"^[0-9]+(\.[0-9]{1,2})?$", description=(
        "Der bezahlte Betrag der Akontorechnung der Ausgleichskasse in CHF, über 0, z. B. 4500.00 – "
        "Pflicht: daraus rechnet die AHV-Lohnbescheinigung den Ausgleich."))
    correction: bool = Field(False, description=(
        "true = der gemeldete Betrag dieser Periode war falsch: dieser ersetzt ihn (der alte bleibt im Log); false = "
        "erste Meldung, ein zweites Mal 409."))


class CertificateIn(BaseModel):
    """►► **Lohnausweis prüfen und freigeben** – mit der Prüfsumme der Vorschau. ◄◄ Geändert seit
    der Vorschau → 409 ``stale``; schon so freigegeben → 409 ``released``."""
    checksum: str = Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$",
                          description="Die Prüfsumme (64 Zeichen) aus der Vorschau (``checksum``).")


class YearListIn(BaseModel):
    """►► **Eine Jahresliste prüfen und freigeben** – mit der Prüfsumme der Vorschau. ◄◄"""
    checksum: str = Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$",
                          description="Die Prüfsumme (64 Zeichen) aus der Vorschau (``checksum``).")
    expected: Optional[str] = Field(None, max_length=16, pattern=r"^[0-9]+(\.[0-9]{1,2})?$", description=(
        "Nur Suva-Lohnsummen: die erwartete UVG-Lohnsumme des Folgejahres in CHF, z. B. 90000.00 – "
        "leer = der Vorschlag aus den Verträgen am 1.1. (``data.expected.proposal``)."))


class YearPaperOut(BaseModel):
    """►► **Lohnausweis oder Jahresliste, wie sie jetzt wären** (nur Admin) – die Rechnung,
    die Prüfsumme für die Freigabe, warum es (noch) nicht geht, das zuletzt freigegebene Papier. ◄◄"""
    year: int
    kind: str = Field(description="certificate · ahv · suva · pk")
    object_id: int = Field(description="Die Person (Lohnausweis) bzw. die Gesellschaft (Liste).")
    data: Optional[dict[str, Any]] = None
    checksum: Optional[str] = None
    problem: Optional[str] = None
    released_document: Optional[int] = None
    #: Freigegeben mit genau diesen Abrechnungen und Stammdaten.
    current: bool = False


class SlipOut(BaseModel):
    id: int
    month: str
    company_object_id: int
    kind: str
    gross: str
    net: str
    payout: str
    document: Optional[int] = None
    url: Optional[str] = Field(None, description="Link der Datei des Papiers – so öffnet die Person es "
                                                 "auch nach dem Austritt im Konto (ohne ERP)")
    #: released (freigegeben) · filed (in einer Zahlungsdatei) · paid (bezahlt).
    state: Literal["released", "filed", "paid"]
    checksum: str
    #: Der Block «Zeit (Vormonat)» der Abrechnung (``slip.time``, ohne Beträge) – leer vor 2b.
    time: Optional[dict[str, Any]] = None


class PayLineOut(BaseModel):
    id: int
    month: str
    art: str
    word: str
    amount: str
    reason: str
    created_at: datetime
    #: Zurückgenommen (eine Gegenzeile) – der Grund der Rücknahme; die Zeile gilt dann nicht.
    voided_reason: Optional[str] = None
    voided_at: Optional[datetime] = None


class RunPersonOut(BaseModel):
    object_id: int
    name: str
    kind: Literal["regular", "final", "late"] = Field("regular", description=(
        "regular = der Monat · final = Schlussabrechnung · late = Nachlauf zur Schlussabrechnung (nur der "
        "Unterschied). Dieselbe Person kann im Monat zweimal dastehen (final bezahlt und late)."))
    #: Die Abrechnung, wie sie jetzt wäre (Rappen als Text) – leer, wenn sie anhält.
    slip: Optional[dict[str, Any]] = None
    checksum: Optional[str] = None
    #: Warum die Person anhält (je ein Satz) – dann kein Freigeben.
    halts: list[str] = []
    released: Optional[SlipOut] = None
    #: Freigegeben, in keiner Zahlungsdatei, und die Rechnung ist heute anders – neu freigeben.
    changed: bool = False
    lines: list[PayLineOut] = []
    early: Optional[str] = Field(None, description="Warum die Person jetzt nicht mit dem Lauf geht: eine "
                                 "Schlussabrechnung vor ihrem Zahltag, der Vormonat ist noch nicht freigegeben – "
                                 "sie wird nicht mitgeschickt, die übrigen gehen")
    drift: Optional[str] = Field(None, description="Abgeschlossen (in einer Zahlungsdatei oder ein späterer Monat "
                                 "ist freigegeben), rechnete heute aber andere Beträge: der Satz mit dem Unterschied "
                                 "und wie man ihn korrigiert – ein Hinweis, kein Halt")
    settle: Optional[str] = Field(None, description="Nur an einem Nachlauf, den das ERP nie auszahlt (Lohn mit "
                                  "Quellensteuer, Todesfall): die Prüfsumme des Unterschieds – mit ihr meldet der Admin "
                                  "ihn als von Hand geregelt")


class RunFileOut(BaseModel):
    msg_id: str
    document: int
    created: str
    paid: Optional[str] = None
    execution: date = Field(description="Der Tag, an dem die Bank zahlen soll – vorher lässt sich die Datei nicht als "
                                        "bezahlt melden")
    url: Optional[str] = Field(None, description="Link zum Herunterladen der Datei (für das E-Banking)")
    final: bool = Field(False, description="Die Datei enthält Schlussabrechnungen oder Nachläufe (eigene Datei, "
                                           "ausgeführt am Tag der Datei)")
    journal_no: Optional[int] = Field(None, description="Die Journalnummer des Geldereignisses «Zahlungsdatei» "
                                      "(E7; ältere Dateien: leer)")


class RunQstOut(BaseModel):
    """Die Quellensteuer eines Kantons im Lauf: Tarifdatei des Jahres, Abrechnung der Periode."""
    canton: str
    year: int
    #: Die Periode, in die der Monat fällt – «2027-Q1» oder «2027-01» – und wie sie heisst.
    period: str
    period_word: str
    #: Objektnummer der Tarifdatei im Pflichtfeld ``company.qst_tariff`` (Teil ``qst:<Kanton>-<Jahr>``).
    tariff: Optional[int] = None
    #: Objektnummer der geltenden Abrechnung der Periode (Feld ``pay.qst``).
    report: Optional[int] = None
    #: Warum die Abrechnung jetzt nicht geht (``payroll_qst.report_problem``) – leer: sie geht.
    report_problem: Optional[str] = None


class RunAkontoOut(BaseModel):
    """Das AHV-Akonto der Periode, in die der Monat fällt."""
    period: str
    period_word: str
    due: date
    #: Wann es als bezahlt gemeldet wurde – leer: noch nicht.
    reported_at: Optional[datetime] = None
    amount: Optional[str] = Field(None, description="Der gemeldete Betrag in CHF (nach einer Berichtigung der neue)")
    #: Warum es sich nicht (mehr) melden lässt (``payroll_qst.akonto_problem``).
    problem: Optional[str] = None


class PersonRefOut(BaseModel):
    object_id: int
    name: str


class RunOrderOut(BaseModel):
    """Der jüngste Zahlungsauftrag des Monats für die zweite Person (Tor T11, E7)."""
    state: str = Field(description="none · waiting · signed · declined · changed")
    document: Optional[int] = Field(None, description="Objektnummer des Papiers «Zahlungsauftrag»")


class CheckerIn(BaseModel):
    person: Optional[int] = Field(None, description="Objektnummer der Person, die jede Zahlungsdatei als zweite "
                                  "Person freigibt (mit E-Mail); leer: die Datei entsteht allein.")


class RunView(BaseModel):
    """Der Lohnlauf eines Monats (nur Admin) – Vorschau, Freigegebenes, Zahlungsdatei."""
    company_object_id: int
    month: str
    release_problem: Optional[str] = None
    payday: date
    execution: date
    people: list[RunPersonOut]
    #: Die älteste noch nicht bezahlte Zahlungsdatei, sonst die jüngste – die, die «Bezahlt» meint.
    file: Optional[RunFileOut] = None
    #: Jede Zahlungsdatei des Monats, älteste zuerst – eine Abrechnung steht in genau einer.
    files: list[RunFileOut] = []
    left_out: list[str] = Field([], description="Wer freigegeben ist, aber nicht in die Zahlungsdatei kommt, und warum "
                                "(Konto oder Anschrift nimmt die Bank nicht, die Abrechnung hält inzwischen an) – je ein "
                                "Satz mit dem Namen; die übrigen werden bezahlt")
    #: Je Kanton der Sätze im Monat: Tarifdatei, Abrechnung, Grund.
    qst: list[RunQstOut] = []
    akonto: Optional[RunAkontoOut] = None
    #: E7 (Tor T11): wer Zahlungsdateien als zweite Person freigibt – leer: allein.
    checker: Optional[PersonRefOut] = None
    #: Der jüngste Zahlungsauftrag des Monats (nur mit zweiter Person und offener Auszahlung).
    order: Optional[RunOrderOut] = None
    file_problem: Optional[str] = Field(None, description="Warum die Zahlungsdatei jetzt nicht entsteht – Lohnkonto "
                                        "oder Anschrift der Gesellschaft fehlt, die zweite Person hat nicht "
                                        "unterschrieben (Tor T11); leer: sie entsteht")
    journal_no: list[int] = Field([], description="Die Journalnummern der Lohnläufe dieses Monats (E7)")


class ExpenseReadOut(BaseModel):
    """Betrag und Tag einer Quittung, wie die KI sie las (``payroll_time.expense_read``)."""
    amount: Optional[str] = Field(None, description="Gesamtbetrag in CHF mit zwei Stellen, z. B. 86.40.")
    vat: Optional[str] = Field(None, description="Die MWST darauf in CHF mit zwei Stellen, z. B. 6.47.")
    day: Optional[date] = Field(None, description="Datum der Quittung.")


class RegistrationOut(BaseModel):
    """Eine offene Anmeldung – EO (Militär, Vaterschaft), Suva (Unfall) oder Quellensteuer (Beginn
    der Pflicht, fällig nach 8 Tagen), nur für den Admin."""
    task: str = Field(description="Schlüssel der Aufgabe, z. B. pay-eo:100000006:12 · pay-qst:100000006.")
    kind: Literal["eo", "suva", "qst"]
    part: str = Field(description="Teil des Dokuments im Feld staff.registration, z. B. staff:eo-12 · staff:qst-in.")
    art: str = Field(description="Absenzart (Schlüssel der Zeiterfassung), bei der Quellensteuer «qst».")
    label: str = Field(description="Wort der Absenzart, z. B. Militär/Zivildienst; bei der Quellensteuer «Quellensteuer».")
    day: date
    until: date
    since: datetime
    due: Optional[date] = Field(None, description="Bis wann anzumelden ist (Quellensteuer: 8 Tage) – sonst leer.")


class ExpenseOut(BaseModel):
    """Eine Spesenquittung im Feld ``pay.expense`` – offen, bis der Admin sie bestätigt."""
    document: int = Field(description="Objektnummer des Dokuments.")
    name: str
    created_at: datetime
    #: Die Angaben, die das Lesen vorschlug (frei, wie gelesen).
    facts: Optional[dict[str, Any]] = None
    #: Was gelesen ist, in fester Form – belegt «Bestätigen» vor; ``None``, was niemand las.
    read: ExpenseReadOut = Field(default_factory=lambda: ExpenseReadOut())
    #: Bestätigt: die Zeile ``expenses`` (und damit der Monat der Abrechnung).
    line_id: Optional[int] = None


class DeathPayOut(BaseModel):
    day: date = Field(description="Todestag (= Austrittstag)")
    months: int = Field(description="Ein Monat, nach fünf Dienstjahren zwei")
    amount: str = Field(description="Monatslohn am Todestag × Monate, CHF")
    art: str = Field("death_pay", description="Die Lohnart, mit der er als Zeile von Hand ausbezahlt "
                                              "wird (Lohnausweis Ziffer 4) – damit ist die Aufgabe erledigt")


class VacationCutOut(BaseModel):
    """Der Vorschlag der Ferienkürzung (OR 329b) – zum Vorbelegen der Buchung ``vacation_cut``."""
    year: int = Field(description="Das Kalenderjahr der Kürzung")
    months: int = Field(description="Volle Monate Verhinderung (Σ Grad ÷ 30, abgerundet)")
    minutes: int = Field(description="Noch zu kürzen, Minuten Ferien (Vorschlag − schon gebucht)")
    day: date = Field(description="Bis zu diesem Tag zu buchen (31.12. bzw. der Austrittstag)")


class CertificateOut(BaseModel):
    """Ein gültiger Lohnausweis (ein Rektifikat ersetzt den alten – der steht nicht da)."""
    year: int
    company: int = Field(description="Die Gesellschaft, die ihn ausstellt (Objektnummer)")
    document: int = Field(description="Das Dokument im Feld pay.certificate")
    url: Optional[str] = Field(None, description="Link der Datei – auch nach dem Austritt im Konto")


class PersonPayView(BaseModel):
    """Die Abrechnungen und Zeilen von Hand einer Person – sie selbst und der Admin."""
    object_id: int
    slips: list[SlipOut]
    lines: list[PayLineOut]
    #: Die Spesenquittungen (2b), neueste zuerst.
    expenses: list[ExpenseOut] = []
    #: Offene Anmeldungen EO/Suva (nur der Admin sieht sie).
    registrations: list[RegistrationOut] = []
    death_pay: Optional[DeathPayOut] = Field(None, description=(
        "Nur der Admin, nach dem Tod: Lohnnachgenuss (OR 338 Abs. 2) – Monate und Betrag"))
    vacation_cut: list[VacationCutOut] = Field([], description=(
        "Nur der Admin: offene Ferienkürzungen (OR 329b) mit Vorschlag – leer, wenn keine offen ist"))
    certificates: list[CertificateOut] = Field([], description="Die gültigen Lohnausweise, neueste zuerst")


class PayMonthOut(BaseModel):
    month: str
    count: int
    payout: str
    state: Literal["released", "filed", "paid"]
    payday: date


class PayPaymentsView(BaseModel):
    company_object_id: int
    months: list[PayMonthOut]


class DocumentOut(BaseModel):
    object_id: int
    name: str
