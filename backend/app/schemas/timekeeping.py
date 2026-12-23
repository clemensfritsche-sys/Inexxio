"""Zeiterfassung – was über die API-Grenze geht. Jede Zahl ist in **Minuten**."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field

from ..domain import payroll as _pr
from ..domain import timekeeping as _tk


# ─── Eingaben ───────────────────────────────────────────────────────────────────────

class SwipeIn(BaseModel):
    """Ein Wisch: die Richtung, die der Knopf zeigte, und ein Schlüssel je Wisch – derselbe
    Schlüssel zweimal (Netz wackelt) schreibt nur einmal."""
    direction: Literal["in", "out"] = Field(description="Was der Knopf zeigte: 'in' (Kommen) oder 'out' (Gehen).")
    key: str = Field(min_length=8, max_length=64, description="Ein zufälliger Schlüssel je Wisch – zweimal derselbe schreibt nur einmal.")


class EntryIn(BaseModel):
    """EIN Eingang für alles, was einen Tag füllt oder ein Konto bewegt.

    * ``in``/``out`` – ein Stempel am ``day`` um ``time`` (nachgetragen); mit ``replaces_id``
      die Korrektur eines Stempels.
    * ``pause`` – eine Pause am ``day`` von ``time`` bis ``until_time``, in EINEM Aufruf: wird das
      Paar «Gehen» @ von und «Kommen» @ bis, ganz oder gar nicht. Sie liegt zwischen einem «Kommen»
      und seinem «Gehen» (z. B. Mittag 12:00–12:45 in einem Tag 7:30–17:00).
    * ``absence`` – ``art`` von ``day`` bis ``until``; ``minutes`` je Tag, leer = ganzer Tag.
      Mit ``replaces_id`` (und nur ``until``): **«Ende ändern»** – dieselbe Absenz mit neuem Ende.
    * ``booking`` – nur Admin: ``art`` (Übertrag · Auszahlung · Korrektur), ``minutes``
      (Stundenkonto ±), ``vacation_minutes``, ``note``. Eine Auszahlung kommt in den Lohn des
      Folgemonats: ``minutes`` negativ, keine Ferien, höchstens das Stundenkonto am Vortag.
    * ``void`` – nimmt den Eintrag ``replaces_id`` zurück (festgehalten, nicht gelöscht).
    """
    kind: Literal["in", "out", "pause", "absence", "booking", "void"] = Field(
        description="'in'/'out' = Stempel Kommen/Gehen, 'pause' = Pause von time bis until_time in einen Arbeitsblock einfügen (schreibt «Gehen» und «Kommen» zusammen), 'absence' = Absenz, 'booking' = Buchung (nur Admin), 'void' = Eintrag zurücknehmen. Der Nachweis einer Absenz ist ein Dokument im Pflichtfeld time.proof (POST …/documents/{nummer}/field, Teil time:<Id der Absenz>).")
    day: Optional[date] = Field(None, description="Der Tag (JJJJ-MM-TT) – Stempel und Pause höchstens 7 Tage zurück (die Administration bis zur Lohnabrechnung), eine Buchung höchstens 7 Tage; bei einer Absenz der erste Tag, offen bis zur Lohnabrechnung.")
    time: Optional[str] = Field(None, pattern=_tk.CLOCK_PATTERN, description="Uhrzeit eines Stempels, bei einer Pause ihr Beginn: «13:40», «13.40», «1340» oder «13» (= 13:00).")
    until_time: Optional[str] = Field(None, pattern=_tk.CLOCK_PATTERN, description="Nur Pause (Pflicht): ihr Ende am selben Tag, nach time und vor dem «Gehen» des Blocks, z. B. «12:45» – Pausen unter der Mindestpause muss niemand stempeln, die fehlende wird abgezogen.")
    until: Optional[date] = Field(None, description="Absenz: letzter Tag (leer = nur day).")
    art: Optional[str] = Field(None, max_length=20, description=(
        "Absenz: " + ", ".join(f"'{a.key}' ({a.label})" for a in _tk.ARTS)
        + ". Buchung (Pflicht): " + ", ".join(f"'{k}' ({v})" for k, v in _tk.BOOKING_ARTS.items())
        + " – eine Auszahlung (payout) ist das Stundenkonto in Geld, im Lohn des Folgemonats."))
    event_day: Optional[date] = Field(None, description=(
        "Absenz «Unfall» (Pflicht, nur dort): der Tag des Unfalls (JJJJ-MM-TT), nie nach day – "
        "die Wartetage im Lohn zählen ab ihm, z. B. ein Unfall am Samstag, Absenz ab Montag."))
    minutes: Optional[int] = Field(None, description="Absenz: Minuten je Tag (leer = ganzer Tag); Buchung: Minuten ins Stundenkonto (±), bei einer Auszahlung negativ (z. B. -600 = 10 h ausbezahlt).")
    vacation_minutes: Optional[int] = Field(None, description="Buchung: Minuten ins Ferienkonto (±).")
    note: Optional[str] = Field(None, max_length=500, description="Bemerkung (bei einer Buchung der Grund).")
    replaces_id: Optional[int] = Field(None, description="Id des Eintrags, den dieser ersetzt oder zurücknimmt.")


class ContractIn(BaseModel):
    """►► **Die Anstellung ab Stichtag** – Zeit und Lohn. ◄◄ Jeder Vertrag trägt den Lohn; die
    Anstellung endet nur über die Kündigung (Personalangabe «Kündigung», am Austrittstag A von
    selbst), ein Vertrag mit späterem Stichtag ist ein Wiedereintritt; Kündigungsfristen nach Gesetz (OR 335b/335c), Überstunden mit 125 %, ausser sie sind mit dem Lohn abgegolten (`overtime_included`).
    Mit ``replaces_id`` die Berichtigung eines Vertrags, solange sein Stichtag nicht abgeschlossen ist
    (die Lohnabrechnung, die ihn rechnet, ist noch offen; er gilt dann nie)."""
    valid_from: date = Field(description="Gilt ab diesem Tag (JJJJ-MM-TT) – zurück nur, solange der Lohn dieses Tages nicht abgerechnet ist.")
    weekly_minutes: int = Field(ge=1, description="Sollzeit je Woche in Minuten (mindestens 1), z. B. 2040 (= 34 h; das Pensum folgt aus der Normalarbeitszeit der Gesellschaft). Ein Austritt ist kein Vertrag, sondern die Kündigung.")
    workdays: list[int] = Field([], description="Arbeitstage: 0 = Montag … 6 = Sonntag.")
    vacation_weeks: Optional[Decimal] = Field(None, description="Ferienwochen je Jahr, mindestens gesetzlich (OR 329a: 4, bis zum 20. Geburtstag 5); leer = Gesetz, z. B. 5.")
    monthly_wage: Optional[Decimal] = Field(None, max_digits=8, decimal_places=2, description="Effektiver Monatslohn brutto beim vereinbarten Pensum, ohne 13., auf 5 Rappen, höchstens 100'000.00 – Pflicht, z. B. 5360.00.")
    function: Optional[str] = Field(None, max_length=80, description="Funktion laut Vertrag (1–80 Zeichen), Pflicht mit Lohn, z. B. Fahrzeugschlosser.")
    thirteenth: Optional[bool] = Field(None, description="Vertraglicher 13. Monatslohn (im Dezember, anteilig bei Ein- und Austritt); leer = ja.")
    flat_expenses: Optional[Decimal] = Field(None, max_digits=6, decimal_places=2, description="Pauschalspesen je Monat laut genehmigtem Spesenreglement (0.05–5'000.00, auf 5 Rappen), z. B. 150.00 – nur, wenn die Sätze der Gesellschaft ein genehmigtes Reglement nennen.")
    flat_expenses_kind: Optional[Literal[_pr.FLAT_KINDS]] = Field(None, description="Art der Pauschale für den Lohnausweis, nur mit Betrag: small = Klein- und Repräsentationsspesen (Ziffer 13.2.1, nur für leitende Angestellte und Aussendienst, Wegleitung Rz 56), car = Auto (13.2.2, wer das Privatauto oft geschäftlich fährt, Rz 57), other = übrige (13.2.3, z. B. Homeoffice; eine Pauschale, die alle bekommen, Rz 58).")
    probation_months: Optional[int] = Field(None, ge=0, le=_pr.PROBATION_MAX, description="Probezeit in Monaten (0–3), nur am ersten Vertrag des Arbeitsverhältnisses; leer = 3. Gilt nur mit unterschriebenem Arbeitsvertrag, sonst 1 Monat (OR 335b Abs. 2); Frist darin fest 7 Tage, z. B. 3.")
    service_from: Optional[date] = Field(None, description="Dienstjahre zählen ab (≤ Stichtag) – Pflicht am ersten Vertrag mit Lohn; bei Übernahme der Eintritt bei Steiner, z. B. 2015-06-01.")
    ahv_allowance_waived: Optional[bool] = Field(None, description="Verzicht auf den AHV-Freibetrag nach dem Referenzalter (Beiträge auf dem ganzen Lohn) – zählt erst ab dem Referenzalter; leer = nein.")
    overtime_included: Optional[bool] = Field(None, description="Höhere leitende Tätigkeit: Überstunden sind mit dem Lohn abgegolten, ein Stundenkonto läuft nicht (gestempelt wird weiter, für die Kosten der Aufträge) – nur, wer den Betrieb wirklich führt (ArG Art. 3 lit. d); gilt erst mit unterschriebenem Vertrag (OR 321c Abs. 3); leer = nein.")
    replaces_id: Optional[int] = Field(None, description="Id des Vertrags, den dieser berichtigt – nur solange der Lohn ab seinem Stichtag nicht abgerechnet ist; der berichtigte gilt dann nie.")


class HolidayIn(BaseModel):
    day: date = Field(description="Der Feiertag, JJJJ-MM-TT.")
    name: str = Field(min_length=1, max_length=120, description="Name, z. B. «Auffahrt».")


class HolidaysIn(BaseModel):
    """Mehrere Feiertage auf einmal übernehmen (der bestätigte Vorschlag)."""
    holidays: list[HolidayIn] = Field(description="Die Feiertage, die übernommen werden.")


class TimeRulesIn(BaseModel):
    """Was die Gesellschaft festlegt: der Kanton (für den Vorschlag der Feiertage). Die Frist des
    Nachweises gilt fest je Absenzart."""
    canton: Optional[str] = Field(None, description="Kanton als Kürzel (z. B. ZH) – für den Vorschlag der Feiertage.")


# ─── Ausgaben ───────────────────────────────────────────────────────────────────────

class Mark(BaseModel):
    """Was an einer Zeile vermerkt ist: «geändert», «nachgetragen», «durch …» – Einzelheiten
    im Hover."""
    kind: Literal["changed", "added", "by"]
    label: str
    tip: str


class StampOut(BaseModel):
    id: int
    kind: Literal["in", "out"]
    at: datetime
    time: str
    mark: Optional[Mark] = None
    #: Ein Kommen, zu dem «Gehen» fehlt (nicht das laufende) – die Zeile «Gehen · fehlt»
    #: steht direkt darunter.
    missing_out: bool = False


class AbsenceOut(BaseModel):
    id: int
    art: str
    day: date
    until: date
    #: Absenz «Unfall»: der Unfalltag.
    event_day: Optional[date] = None
    minutes: Optional[int]
    #: Was sie an DIESEM Tag zählt.
    minutes_on_day: int
    note: Optional[str] = None
    proof_url: Optional[str] = None
    #: Ein Nachweis ist nötig (ab Tag …), ``proof_url`` sagt, ob er da ist (der Link der Datei
    #: des Dokuments im Feld ``time.proof``).
    proof_needed: bool = False
    #: …und er ist fällig, aber noch nicht da («fehlt»). Vorher lässt er sich schon hochladen.
    proof_missing: bool = False
    #: Welche ältere Absenz sie an diesem Tag ersetzt – Satz für den Hover.
    replaces: Optional[str] = None
    #: Ganz zurücknehmen – nur, solange schon ihr Beginn offen ist (``time_entries.absence_closed``:
    #: offen, bis der Lohn, der ihn rechnet, bezahlt ist).
    can_void: bool = False
    #: «Ende ändern»: das früheste neue Ende (davor ist abgeschlossen); ``None`` = die Absenz
    #: ist ganz abgeschlossen. Begann sie im abgeschlossenen Teil, ist «den offenen Teil
    #: zurücknehmen» = das Ende auf diesen Tag (``time_entries.end_from``).
    end_from: Optional[date] = None
    #: Der Satz dazu für den Hover – warum das Ende nicht früher sein kann.
    end_note: Optional[str] = None


class WorkIn(BaseModel):
    """►► **Zeit zuordnen** – eine Spanne der eigenen, gestempelten Zeit zu einem Auftrag (``task_time.assign``). ◄◄"""
    day: date = Field(description="Der Tag, JJJJ-MM-TT – der Tag des «Kommens», höchstens 7 Tage zurück.")
    start: str = Field(max_length=5, description="Von, eine Uhrzeit wie «09:10» – in der gestempelten Zeit des Tages.")
    end: str = Field(max_length=5, description="Bis, eine Uhrzeit wie «11:00» – in der gestempelten Zeit des Tages.")
    order: Optional[int] = Field(None, ge=100_000_001, le=999_999_999, description=(
        "Objektnummer des Auftrags, an dem die Person war; leer = ohne Auftrag."))


class WorkOut(BaseModel):
    """Ein Stück der gestempelten Zeit und woran die Person war – ``object_id`` leer: ohne Auftrag."""
    start: str
    end: str
    object_id: Optional[int] = None
    name: Optional[str] = None
    minutes: int
    #: Ohne Auftrag: der Auftrag, an dem die Person in dieser Zeit etwas erledigte – vorbelegt, nie von selbst zugeordnet.
    guess: Optional[int] = None


class DayOut(BaseModel):
    day: date
    workday: bool
    holiday: Optional[str] = None
    soll: int
    #: Gestempelte Arbeit nach dem Pausenabzug.
    ist: int
    #: Die nicht gestempelte Mindestpause, die von ``ist`` abgezogen wurde (ArG Art. 15,
    #: ``timekeeping.pause_deduction``) – «Pause abgezogen» im Tag.
    pause_deducted: int = 0
    credit: int
    today: bool = False
    future: bool = False
    #: Abgeschlossen – weder Stempel noch Absenz, niemand ändert ihn mehr, auch nicht der Admin;
    #: korrigiert wird mit einer Buchung (blass im Kalender). = ``stamps_locked`` und ``absences_locked``.
    locked: bool = False
    #: Stempel abgeschlossen: älter als 7 Tage (``timekeeping.closed``).
    stamps_locked: bool = False
    #: Absenzen abgeschlossen: der Lohn, der den Tag rechnet, ist bezahlt
    #: (``time_entries.absence_closed``).
    absences_locked: bool = False
    open: bool = False
    hints: list[str] = []
    stamps: list[StampOut] = []
    absence: Optional[AbsenceOut] = None
    #: Woran die Person war – die gestempelte Zeit je Auftrag, der Reihe nach; Lücken sind «ohne Auftrag».
    work: list[WorkOut] = []
    #: Die Person selbst darf diesen Tag noch zuordnen (``task_time.assign``).
    may_assign: bool = False


class ContractOut(BaseModel):
    id: int
    valid_from: date
    weekly_minutes: int
    workdays: list[int]
    vacation_weeks: Decimal
    #: ``ended``: die Anstellung endete mit diesem Vertrag am Austrittstag (``closing_day``).
    state: Literal["current", "planned", "replaced", "ended"]
    #: Der Lohn – jeder Vertrag trägt ihn. Sichtbar wie die Zeiterfassung: selbst · Admin.
    monthly_wage: Decimal
    function: Optional[str] = None
    thirteenth: Optional[bool] = None
    flat_expenses: Optional[Decimal] = None
    flat_expenses_kind: Optional[str] = None
    probation_months: Optional[int] = None
    service_from: Optional[date] = None
    ahv_allowance_waived: Optional[bool] = None
    overtime_included: Optional[bool] = None
    #: Abgeleitet (Soll §C.2; ``N`` aus den Sätzen der Gesellschaft am Stichtag, sonst leer).
    pensum: Optional[Decimal] = None
    wage_100: Optional[Decimal] = None
    hourly_rate: Optional[Decimal] = None
    #: Aus dem ersten Vertrag des Arbeitsverhältnisses.
    service_start: Optional[date] = None
    probation_end: Optional[date] = None
    service_year: Optional[int] = None
    #: Die Kündigungsfrist nach Gesetz im heutigen Dienstjahr (OR 335c: 1/2/3 Monate auf Monatsende).
    notice_months: Optional[int] = None
    #: Ferien laut Gesetz für diese Person am Stichtag (OR 329a) – «4 Wochen (Gesetz)».
    vacation_legal: Optional[str] = None
    #: Darf noch berichtigt werden – solange sein Stichtag nicht abgeschlossen ist
    #: (``employment.correction_problem``, dieselbe Regel wie beim Berichtigen).
    can_correct: bool = False
    #: Der Arbeitsvertrag (``staff_facts.contract_papers`` – dieselbe Regel wie die Aufgabe).
    contract_document: Optional[int] = Field(None, description=(
        "Objektnummer des Arbeitsvertrags im Feld staff.contract (das Papier, das verfasst oder "
        "abgelegt wurde) – leer, solange es keinen gibt."))
    contract_signed: Optional[int] = Field(None, description=(
        "Objektnummer des unterschriebenen Scans, der den Arbeitsvertrag abgelöst hat – leer, "
        "solange er nicht unterschrieben ist (die Unterschrift im ERP allein genügt nicht)."))
    warnings: list[str] = []
    #: Endet die Anstellung mit diesem Vertrag: der Austrittstag A (aus der Kündigung) und – sobald
    #: A vorbei ist – Stundenkonto und Ferien am Ende von A.
    closing_day: Optional[date] = None
    closing_account: Optional[int] = None
    closing_vacation: Optional[int] = None


class EmployerOut(BaseModel):
    """Eine Gesellschaft, bei der die Person angestellt ist oder war."""
    object_id: int
    name: str


class BookingOut(BaseModel):
    id: int
    day: date
    #: Übertrag · Auszahlung · Korrektur (``BOOKING_ARTS``) – ältere Buchungen ohne.
    art: Optional[str] = None
    note: str
    minutes: int
    vacation_minutes: int
    by: Optional[str]
    #: Zurücknehmen geht (nur eine Auszahlung, 7-Tage-Regel, ihre Abrechnung in keiner Datei).
    voidable: bool = False


class TaskOut(BaseModel):
    kind: str
    day: date
    label: str
    age: int


class ArtOut(BaseModel):
    key: str
    label: str
    icon: str
    effect: str
    effect_label: str
    effect_tip: str
    proof: Optional[str] = None
    proof_from: Optional[int] = None


class VacationYearOut(BaseModel):
    """Die Ferien eines Jahres in Minuten – frei = Übertrag + Anspruch ± Buchungen − bezogen − geplant."""
    year: int
    carry: int
    entitled: int
    booked: int
    used: int
    planned: int
    free: int


class OvertimeOut(BaseModel):
    """Überzeit nach ArG je Kalenderjahr (Wochen über 45 h, die Woche im Jahr ihres Sonntags)."""
    year: int
    minutes: int
    #: Höchstens im Jahr (ArG Art. 12 Abs. 2): 170 h.
    max_minutes: int


class HintOut(BaseModel):
    key: str
    label: str
    tone: str
    icon: str


class TimeVocab(BaseModel):
    """Die Wörter der Zeiterfassung – EINE Quelle (``domain/timekeeping``)."""
    arts: list[ArtOut]
    hints: list[HintOut]
    texts: dict[str, str]
    correction_days: int
    week_max: int
    #: Die Arten einer Buchung: Schlüssel → Wort.
    booking_arts: dict[str, str] = {}


class TimeView(BaseModel):
    person_object_id: int
    #: Gibt es überhaupt einen Vertrag? Ohne ihn zeigt die Karte nur das Werkzeug «Vertrag».
    has_contract: bool
    now: datetime
    today: date
    #: Ein Satz zur letzten Handlung, wenn sie nichts geschrieben hat (zweiter Wisch).
    notice: Optional[str] = None
    #: Heute: läuft ein Kommen (seit «07:42»), wann zuletzt gegangen – Uhrzeit in Zürich.
    present_since: Optional[str] = None
    last_out: Optional[str] = None
    today_ist: int
    today_soll: int
    account: int
    vacation: int
    #: Ferien in Tagen (Tagessoll des aktuellen Vertrags), eine Nachkommastelle.
    vacation_days: Optional[float] = None
    day_soll: int
    born: bool
    can_stamp: bool
    is_admin: bool
    contracts: list[ContractOut]
    bookings: list[BookingOut]
    month: str
    days: list[DayOut]
    default_day: date
    tasks: list[TaskOut]
    vocab: TimeVocab
    #: Überzeit je Jahr seit 2027 (nur mit Lohnvertrag, nicht für höhere leitende Tätigkeit).
    overtime: list[OvertimeOut] = []
    #: Die Ferien des laufenden Jahres – Anspruch, Übertrag, bezogen, geplant, frei.
    vacation_year: Optional[VacationYearOut] = None
    #: Ferien laut Gesetz heute (OR 329a) – der Platzhalter eines neuen Vertrags, «4 Wochen (Gesetz)».
    vacation_legal: Optional[str] = None
    #: Die Normalarbeitszeit bei 100 % (Minuten) aus den Sätzen der Gesellschaft heute – für «= 80 %
    #: von 42.5 h» unter den Wochenstunden; leer ohne Sätze.
    normal_minutes: Optional[int] = None
    #: ►► **Bei wem** – die Firma der Person (``time_book.company_id``, mit Vertrag), dazu jede
    #: Gesellschaft, bei der sie schon abgerechnet ist (für den Lohnausweis je Gesellschaft). ◄◄
    employers: list[EmployerOut] = []
    #: Zählt der Verzicht auf den AHV-Freibetrag? – die Person erreicht das Referenzalter bis Ende
    #: dieses Jahres oder hat es erreicht (``payroll.ahv_waiver_matters``); sonst steht das Feld nicht da.
    ahv_waiver: bool = False


class EntryPreview(BaseModel):
    """►►► **Was dieser Eintrag bewirken würde** – vor dem Speichern, nach derselben Regel. ◄◄◄
    ``problem`` ist der Satz, warum es nicht geht (dann ist «Erfassen» gesperrt)."""
    problem: Optional[str] = None
    workdays: int = 0
    minutes: int = 0
    #: «Ferien an 2 Tagen» – was die neue Absenz an ihren Tagen ersetzt.
    replaces: Optional[str] = None
    #: Ferienguthaben heute, wenn dieser Eintrag gilt (Minuten).
    vacation_after: Optional[int] = None
    #: Stundenkonto danach (Minuten) – nur bei einer Kompensation: Stand heute − geplante Kompensationen.
    account_after: Optional[int] = None
    proof: Optional[str] = None
    proof_from: Optional[int] = None


class HolidayOut(BaseModel):
    id: Optional[int] = None
    day: date
    name: str
    #: Vorschlag: steht schon in der Liste.
    taken: bool = False
    #: Vorschlag: der Tag ist abgeschlossen (der Lohn, der ihn rechnet, ist bezahlt) – nicht
    #: wählbar, ``closed_note`` sagt
    #: warum.
    closed: bool = False
    closed_note: Optional[str] = None


class CompanyTimeView(BaseModel):
    company_object_id: int
    canton: Optional[str]
    cantons: list[tuple[str, str]]
    year: int
    holidays: list[HolidayOut]
    rules: list[tuple[str, str]]
    #: Fehlen die Feiertage eines Jahres? – die Aufgabe am Symbol.
    tasks: list[TaskOut]
    can_edit: bool
    vocab: TimeVocab
