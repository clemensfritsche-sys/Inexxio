"""Zeiterfassung – der fachliche Kern: KEINE DB, KEINE Services (docs/zeiterfassung-spezifikation.md).

Hier steht, was die Zeiterfassung **weiss**: die Absenzarten mit ihrer einen Wirkung, die
Regeln des Landes (ArG, ArGV 1, OR), die Hinweise mit Ton und Wort und die Sätze des
Reglements, die die Oberfläche als ⓘ an der Stelle zeigt, an der sie gelten. Gerechnet wird
in ``services/time_ledger`` · ``time_entries``; gespeichert wird dort nur, was ein Mensch eingibt.

►►► **Alles in Minuten.** ◄◄◄ Ein Stundenkonto, ein Ferienguthaben, ein Tagessoll – jede
Zahl ist eine Menge Minuten. Ein «Tag» ist nur eine Anzeige: das Tagessoll aus dem Vertrag.
"""

import calendar
import re
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from datetime import date, timedelta
from typing import Optional

from ..core import clock

#: Was ein Eintrag ist. Eine Tabelle für alles, was einen Tag füllt oder ein Konto bewegt:
#: ``in``/``out`` (Stempel) · ``absence`` · ``booking`` (nur Admin) · ``void`` (nimmt einen
#: Eintrag zurück, gelöscht wird nichts). Eine Änderung ist ein neuer Eintrag mit
#: ``replaces_id`` – er ersetzt den alten.
KINDS = ("in", "out", "absence", "booking", "void")
STAMPS = ("in", "out")
#: ►► **Eine Pause ist keine Eintragsart** – sie ist die Lücke zwischen «Gehen» und «Kommen». ◄◄
#: Als Eingabe (``EntryIn.kind``) nimmt die Schreibstelle sie trotzdem als EINE Handlung: von–bis
#: wird das Paar ``out`` @ von, ``in`` @ bis (``time_entries._pause``), ganz oder gar nicht.
PAUSE = "pause"

#: Woher ein Stempel kommt: gewischt (Serverzeit) oder von Hand nachgetragen.
SOURCES = ("swipe", "manual")

# ─── Wirkungen und Absenzarten ─────────────────────────────────────────────────────

#: Jede Absenzart hat **genau eine** Wirkung (Schlüssel → Wort, Satz).
EFFECTS: dict[str, tuple[str, str]] = {
    "fulfilled": ("Erfüllt", "Zählt als Arbeitszeit."),
    "vacation": ("Ferien", "Zählt als Arbeitszeit, wird vom Ferienguthaben abgezogen."),
    "unpaid": ("Entfällt", "Die Sollzeit fällt weg, der Ferienanspruch sinkt anteilig."),
}


@dataclass(frozen=True)
class Art:
    key: str
    label: str
    #: Symbol (Lucide) – generiert nach ``frontend/src/lib/vocab.ts`` (``scripts/dump_vocab``);
    #: ``time-ui.TIME_ICONS`` ist dagegen getippt.
    icon: str
    effect: str
    #: Welcher Nachweis – ``None`` = keiner.
    proof: Optional[str] = None
    #: Ab dem wievielten Arbeitstag der Nachweis nötig ist (1 = immer). Das Gesetz kennt
    #: keine feste Frist; sie gilt fest je Art (Inhaber 15.12.2026).
    proof_from: Optional[int] = None


#: ►►► **Die Absenzarten – nicht zusammengelegt.** ◄◄◄ Krankheit und Unfall zahlen
#: verschiedene Versicherungen (KTG/OR 324a ↔ UVG), Militär und Elternschaft die EO.
ARTS: tuple[Art, ...] = (
    Art("ferien", "Ferien", "sun", "vacation"),
    Art("krank", "Krankheit", "thermometer", "fulfilled", "Arztzeugnis", 3),
    Art("unfall", "Unfall", "activity", "fulfilled", "Arztzeugnis", 3),
    Art("militaer", "Militär/Zivildienst", "shield", "fulfilled", "Dienstbescheinigung", 1),
    Art("mutter", "Mutterschaft", "baby", "fulfilled", "Bescheinigung", 1),
    Art("vater", "Vaterschaft", "baby", "fulfilled", "Bescheinigung", 1),
    Art("bezahlt", "Bezahlte Absenz", "calendar-check", "fulfilled"),
    Art("unbezahlt", "Unbezahlter Urlaub", "calendar-x", "unpaid"),
)
ART_BY_KEY = {a.key: a for a in ARTS}

#: ►► **Die Art einer Buchung** (Lohn 2b, Soll d2b B9, §1.5) – Pflicht bei jeder neuen Buchung.
#: ``payout`` ist die Auszahlung von Stunden: sie kommt in den Lohn des Folgemonats. ◄◄
BOOKING_ARTS: dict[str, str] = {
    "transfer": "Übertrag bei Einführung",
    "payout": "Auszahlung",
    "correction": "Korrektur",
    "vacation_cut": "Ferienkürzung OR 329b",
}
PAYOUT = "payout"
#: Die Kürzung der Ferien (Lohn 3, Soll d3 B7): nur Ferien, nie mehr, 0 = «nicht gekürzt».
VACATION_CUT = "vacation_cut"
#: Die Absenz, die einen Unfalltag trägt (``time_entries.event_day``).
ACCIDENT = "unfall"

# ─── Regeln des Landes (Schweiz) ───────────────────────────────────────────────────

WEEK_MAX = 45 * 60            # ArG Art. 9: Höchstarbeitszeit (Industrie, Büro)
REST = 11 * 60                # ArG Art. 15a: tägliche Ruhezeit
REST_U18 = 12 * 60            # ArGV 5 Art. 16
DAY_MAX_U18 = 9 * 60          # ArG Art. 31
NIGHT_FROM, NIGHT_TO = 23 * 60, 6 * 60   # ArG Art. 10/16: Nacht 23–06 Uhr
#: Mindestpausen (ArG Art. 15): über so viel Arbeit → so viel Pause. Was davon nicht gestempelt
#: ist, wird abgezogen (``pause_deduction``) – Pausen sind nicht bezahlt.
PAUSES: tuple[tuple[int, int], ...] = ((9 * 60, 60), (7 * 60, 30), (330, 15))
#: Ein «Kommen» läuft am selben Tag, bis «Gehen» kommt; über Mitternacht höchstens so lange
#: (ArG Art. 10 Abs. 3: die Tagesarbeit liegt in 14 Stunden – Nachtschicht). Danach fehlt
#: «Gehen», und der nächste Wisch ist wieder «Kommen» (``services/time_book.reaches``).
RUNNING_MAX = 14 * 60
#: …und nur ein **spätes** Kommen läuft über Mitternacht (Abendarbeit ab 20 Uhr, ArG Art. 10):
#: wer um 18 Uhr kommt und das Gehen vergisst, hat am Morgen einen offenen Tag – keine
#: 13-Stunden-Nachtschicht.
SHIFT_FROM = 20 * 60
#: ►►► **Die 7-Tage-Regel – für Stempel und Buchungen, für alle** (Änderungsakte U17). ◄◄◄ Was länger
#: zurückliegt, ist abgeschlossen: kein Stempel, keine Buchung davor – auch nicht durch den Admin. Die
#: Vergangenheit korrigiert eine Buchung im offenen Zeitraum. **Absenzen, Verträge und Feiertage**
#: schliesst nicht der Kalender, sondern der Lohn (``paid_until``): ein spätes Arztzeugnis zählt noch
#: in Skala, Unfalltaggeld und Sperrfrist, solange die Abrechnung, die den Tag rechnet, sich ändern kann.
CORRECTION_DAYS = 7

#: Bleibt ein unvollständiger Tag so lange liegen, sieht ihn auch der Admin als Aufgabe – er kann
#: ihn bis zum Abschluss noch selbst richtigstellen (danach ändert ihn niemand mehr).
ESCALATE_DAYS = CORRECTION_DAYS - 2


def closed(d: date, today: date) -> bool:
    """Liegt der Tag ausserhalb der 7 Tage? Dann ändert ihn niemand mehr."""
    return d < today - timedelta(days=CORRECTION_DAYS)


def closed_sentence(d: date, what: str = "Tag") -> str:
    return (f"Der {clock.day(d)} ist abgeschlossen (älter als {CORRECTION_DAYS} Tage) – {what} lässt sich "
            f"nicht mehr ändern. Korrigiert wird mit einer Buchung.")


# ─── Abgeschlossen mit dem Lohn: Absenzen, Verträge, Feiertage ─────────────────────

def _month_end(month: date) -> date:
    return month.replace(day=calendar.monthrange(month.year, month.month)[1])


def paid_until(filed: Iterable[tuple[date, str]], *, wage: bool = False) -> Optional[date]:
    """►►► **Bis zu welchem Tag ist abgerechnet?** ◄◄◄ ``filed`` = (Monat, Art) jeder Abrechnung, die
    sich nicht mehr ändert: sie steht in einer Zahlungsdatei, oder ein späterer Monat ist freigegeben
    (``pay_slips.settled`` – Neu-Freigeben ginge nicht mehr). Die Abrechnung des Monats M rechnet **die Zeit von
    M−1** (Lohn 2b: Absenzen, Soll, Feiertage), die Schlussabrechnung dazu ihren eigenen Monat bis A;
    den **Lohn** (``wage=True``: der Vertrag) rechnet sie für M selbst. Zurück der letzte Tag, den eine
    solche Abrechnung rechnet – ``None``, solange es keine gibt (dann ist alles offen). Die
    Abrechnungen gehen der Reihe nach (``payroll.order_problem``): was davor liegt, ist es auch."""
    ends = [_month_end(m) if wage or kind == "final" else m - timedelta(days=1) for m, kind in filed]
    return max(ends) if ends else None


def paid(d: date, until: Optional[date]) -> bool:
    """Rechnet eine abgeschlossene Abrechnung diesen Tag? Dann ändert ihn niemand mehr (``paid_until``)."""
    return until is not None and d <= until


def paid_sentence(d: date, what: str = "der Tag") -> str:
    return (f"Der {clock.day(d)} ist abgerechnet – die Lohnabrechnung, die ihn rechnet, steht in einer "
            f"Zahlungsdatei oder ein späterer Monat ist freigegeben; {what} lässt sich nicht mehr ändern. Korrigiert wird mit einer Buchung oder "
            f"einer Zeile von Hand in einem späteren Lohn.")
#: Eine Aufgabe ist ab so vielen Tagen dringend (rot).
URGENT_DAYS = 5
#: Feiertage fürs nächste Jahr: ab diesem Monat fällig, ab jenem dringend.
HOLIDAYS_DUE_MONTH, HOLIDAYS_URGENT_MONTH = 10, 12

#: Die Regeln als Sätze – die Karte «Regeln · Schweiz» an der Gesellschaft.
RULE_FACTS: tuple[tuple[str, str], ...] = (
    ("Arbeitstage", "Mo–Fr (Vorschlag)"),
    ("Höchstens", "45 h pro Woche"),
    ("Ruhezeit", "11 h, unter 18: 12 h"),
    ("Pausen", "15, 30 oder 60 min ab 5½, 7 oder 9 h – fehlende abgezogen"),
    ("Nacht", "23–06 Uhr, gesperrt"),
    ("Sonntag", "gesperrt"),
    ("Mindestferien", "4 Wochen, bis 20: 5"),
    ("Korrektur", f"Stempel {CORRECTION_DAYS} Tage, Absenzen bis zur Lohnzahlung"),
)

#: Die Kantone – der Kanton einer Gesellschaft bestimmt den Vorschlag der Feiertage.
CANTONS: tuple[tuple[str, str], ...] = (
    ("AG", "Aargau"), ("AI", "Appenzell Innerrhoden"), ("AR", "Appenzell Ausserrhoden"),
    ("BE", "Bern"), ("BL", "Basel-Landschaft"), ("BS", "Basel-Stadt"), ("FR", "Freiburg"),
    ("GE", "Genf"), ("GL", "Glarus"), ("GR", "Graubünden"), ("JU", "Jura"),
    ("LU", "Luzern"), ("NE", "Neuenburg"), ("NW", "Nidwalden"), ("OW", "Obwalden"),
    ("SG", "St. Gallen"), ("SH", "Schaffhausen"), ("SO", "Solothurn"), ("SZ", "Schwyz"),
    ("TG", "Thurgau"), ("TI", "Tessin"), ("UR", "Uri"), ("VD", "Waadt"), ("VS", "Wallis"),
    ("ZG", "Zug"), ("ZH", "Zürich"),
)
CANTON_CODES = tuple(c for c, _ in CANTONS)

# ─── Hinweise: Schlüssel → (Wort, Ton, Symbol) ─────────────────────────────────────

#: Die Ampel warnt nur. ``danger`` = eine gesetzliche Grenze, ``warning`` = ein Hinweis oder etwas
#: fehlt. Eine zu kurze Pause ist kein Hinweis: die Mindestpause wird abgezogen (``pause_deduction``).
HINTS: dict[str, tuple[str, str, str]] = {
    "night": ("Nachtarbeit", "danger", "octagon-alert"),
    "u18": ("Unter 18: über 9 h", "danger", "octagon-alert"),
    "rest": ("Ruhezeit zu kurz", "danger", "octagon-alert"),
    "week": ("Über 45 h/Woche", "danger", "octagon-alert"),
    "sunday": ("Sonntagsarbeit", "danger", "octagon-alert"),
    "open": ("Stempel fehlt", "warning", "alert-triangle"),
    "proof": ("Nachweis fehlt", "warning", "file-warning"),
    "contract": ("Ohne Vertrag – zählt nicht", "warning", "alert-triangle"),
}

# ─── Das Reglement – an der Stelle, an der es gilt ─────────────────────────────────

TEXTS: dict[str, str] = {
    "card": ("Kleinen Knopf wischen: «Kommen» nach rechts, «Gehen» nach links – im Betrieb, "
             "beim Kunden, unterwegs und zu Hause. Mittagspause stempeln: «Gehen», danach «Kommen» – "
             "oder nachträglich «Erfassen» → «Pause». Kürzere Pausen müssen nicht gestempelt werden – "
             "die gesetzliche Mindestpause wird abgezogen. Sie sehen nur Ihre eigenen Daten, die "
             "Administration alle. Gelöscht wird nichts – jede Änderung bleibt sichtbar."),
    "account": ("Stand gestern – heute zählt ab morgen. Mehr- und Minderzeit landen hier; "
                "Ausgleich durch Freizeit, abgesprochen mit dem Team. Ein Tag mit fehlendem "
                "«Gehen» zählt erst, wenn er vollständig ist."),
    "vacation": ("Am 1. Januar steht der ganze Anspruch des Jahres auf dem Konto – bei Ein- oder "
                 "Austritt im Jahr anteilig. Frei = Übertrag aus dem Vorjahr + Anspruch − bezogen − "
                 "geplant; in Tagen (Tagessoll des Vertrags), die Stunden dahinter. Anspruch gemäss "
                 "Vertrag, mindestens 4 Wochen, bis zum 20. Geburtstag 5; unbezahlter Urlaub kürzt "
                 "ihn anteilig. Was übrig bleibt, geht ins nächste Jahr. Eintragen: Tag wählen → "
                 "«Erfassen»."),
    "contract": ("Soll pro Arbeitstag = Wochenstunden ÷ Anzahl Arbeitstage (z. B. 25 h an "
                 "Mo–Mi = 8:20 h); an Feiertagen 0. Eintritt = erster Vertrag, jede Änderung "
                 "= neuer Vertrag ab Stichtag; die Anstellung endet am Austrittstag aus der Kündigung. Die Gesellschaft im Vertrag "
                 "bestimmt Feiertage und Gesetz. Die Verträge pflegt die Administration."),
    "calendar": ("Punkt orange: Hinweis oder es fehlt etwas. Punkt rot: gesetzliche Grenze. "
                 "Grau hinterlegt: ganztägige Absenz. Blass: abgeschlossen – Stempel älter als "
                 f"{CORRECTION_DAYS} Tage und der Lohn, der den Tag rechnet, bezahlt. Tag "
                 "antippen: Stempel, Nachtrag, Absenz."),
    "locked": (f"Stempel und Buchungen lassen sich {CORRECTION_DAYS} Tage lang ändern. Absenzen, "
               "Verträge und Feiertage bleiben offen, bis die Lohnabrechnung, die den Tag rechnet, "
               "in einer Zahlungsdatei steht oder ein späterer Monat freigegeben ist (die Zeit eines Monats "
               "rechnet der Lohn des Folgemonats) – "
               "so zählt ein spätes Arztzeugnis noch. Was eine freigegebene, noch nicht bezahlte "
               "Abrechnung ändert, gibt die Administration neu frei. Danach ist der Tag abgeschlossen, "
               "für alle; korrigiert wird mit einer Buchung. Einen Nachweis kann man jederzeit "
               "nachreichen."),
    "pause": ("Mindestpausen (ArG Art. 15): über 5½ h Arbeit 15 Minuten, über 7 h 30 Minuten, über 9 h "
              "1 Stunde. Ist weniger Pause gestempelt, wird die Differenz von der Arbeitszeit abgezogen "
              "– nie mehr, als die verbleibende Arbeit verlangt. Pausen sind nicht bezahlt."),
    "limits": ("Höchstens 45 h pro Woche, mindestens 11 h Ruhe zwischen zwei Arbeitstagen "
               "(unter 18: 12 h), keine Arbeit am Sonntag und zwischen 23 und 6 Uhr, unter 18 "
               "höchstens 9 h pro Tag. Das System warnt nur."),
    "capture": ("Ein Tag besteht aus Einträgen: Stempel (Kommen/Gehen) oder Absenz – ganzer "
                "Tag oder Stunden. Gerechnet wird immer in Stunden; ein ganzer Tag ist das "
                "Tagessoll aus dem Vertrag. Eine neue Absenz ersetzt an ihren Tagen eine "
                "ältere (krank in den Ferien: die Ferien kommen zurück). Krankheit und Unfall "
                "am selben Tag eintragen."),
    "scope": "Ganzer Tag = Tagessoll aus dem Vertrag. Gerechnet wird immer in Stunden.",
    "until": "Gleiches Datum = nur dieser Tag. Oder den letzten Tag im Kalender anklicken.",
    "bookings": ("Wirken direkt auf Stundenkonto und Ferien: Übertrag bei Einführung, "
                 "ausbezahlte Stunden, Korrektur. Nie geändert, nie gelöscht – ein Fehler "
                 "wird mit einer Gegenbuchung behoben."),
    "proof": ("Das Gesetz kennt keine feste Frist – sie gilt fest je Art, z. B. ein Arztzeugnis "
              "ab dem 3. Arbeitstag."),
    "holidays": ("Feiertage gelten für alle, deren Vertrag auf diese Gesellschaft lautet; an "
                 "einem Feiertag ist das Soll 0. Der Vorschlag kommt aus OpenHolidays "
                 "(openholidaysapi.org, CC BY 4.0) für den gewählten Kanton – es zählt nur, "
                 "was Sie übernehmen. Fällig: ab 1. Oktober fürs nächste Jahr, ab 1. Dezember "
                 "dringend."),
    "rules": ("Aus ArG, ArGV 1 und OR – ein Satz je Land. Bei Widerspruch gilt das Gesetz."),
}


# ─── Kleine Rechnungen ohne Datenbank ──────────────────────────────────────────────

def age(born: date, on: date) -> int:
    """Alter in ganzen Jahren am Tag ``on``."""
    return on.year - born.year - ((on.month, on.day) < (born.month, born.day))


def legal_weeks(born: date, on: date) -> int:
    """Gesetzliche Ferienwochen (OR 329a): bis zum vollendeten 20. Altersjahr 5, sonst 4."""
    return 5 if age(born, on) < 20 else 4


def legal_weeks_label(born: Optional[date], on: date) -> str:
    """►► **Die gesetzlichen Ferien als Wort** – «4 Wochen (Gesetz)» bzw. «5 Wochen (Gesetz, bis 20)»
    (OR 329a, Alter am Tag ``on``; ohne Geburtsdatum das Minimum für Erwachsene). ◄◄"""
    if born is not None and legal_weeks(born, on) == 5:
        return "5 Wochen (Gesetz, bis 20)"
    return "4 Wochen (Gesetz)"


def needed_pause(work: float) -> int:
    """Mindestpause in Minuten für so viel Arbeit (ArG Art. 15)."""
    for threshold, pause in PAUSES:
        if work > threshold:
            return pause
    return 0


def pause_deduction(work: int, taken: int) -> int:
    """►►► **Der Pausenabzug** (Minuten) – ist weniger Pause gestempelt (``taken``) als die
    Mindestpause verlangt, wird die Differenz von der gestempelten Arbeit (``work``) abgezogen. ◄◄◄

    Massgebend ist die Arbeit **nach** dem Abzug: abgezogen wird nur so viel, dass die verbleibende
    Arbeit N zusammen mit der Pause (gestempelt + abgezogen) ihre eigene Mindestpause erfüllt – das
    grösste N mit ``N + max(0, needed_pause(N) − taken) ≤ work``. So drückt der Abzug die Arbeit
    nie unter die Schwelle, die ihn verlangt (5:40 ohne Pause → 5:30, nicht 5:25; 7:10 → 6:55)."""
    best = 0
    lows = [0] + sorted(t for t, _ in PAUSES)
    for i, low in enumerate(lows):
        high = lows[i + 1] if i + 1 < len(lows) else work
        n = min(high, work - max(0, needed_pause(low + 1) - taken))
        if n > low or low == 0:
            best = max(best, n)
    return work - best


def days_of(mask: int) -> list[int]:
    """Arbeitstage als Liste (0 = Mo … 6 = So) aus der Bitmaske des Vertrags."""
    return [i for i in range(7) if mask & (1 << i)]


def mask_of(days: list[int]) -> int:
    return sum(1 << d for d in set(days) if 0 <= d <= 6)


def whole(minutes: float) -> int:
    """►► **Ganze Minuten** – das Stundenkonto rechnet nur damit: je Tag gerundet (Soll, Arbeit,
    Gutschrift), ein halbe Minute vom Nullpunkt weg. ◄◄ Was sich über ein Jahr verteilt (der
    Ferienanspruch, ``time_ledger.accrual``), wird erst in der Summe gerundet – sonst wüchse der
    Rundungsfehler mit jedem Tag."""
    return int(Decimal(str(minutes)).to_integral_value(rounding=ROUND_HALF_UP))


def hm(minutes: float) -> str:
    """Minuten als «8:24» (ohne Vorzeichen-Logik: ein Minus ist ein echtes Minus)."""
    m = round(minutes)
    sign = "−" if m < 0 else ""
    m = abs(m)
    return f"{sign}{m // 60}:{m % 60:02d}"


#: Eine Uhrzeit, wie man sie tippt: «13:40», «13.40», «1340», «940», «13» (= 13:00).
CLOCK_PATTERN = r"^\d{1,2}([:.]?\d{2})?$"


def clock_minute(raw: Optional[str]) -> Optional[int]:
    """►► **Eine getippte Uhrzeit → Minute des Tages** – DIE eine Lesart (auch die Oberfläche
    hält sich daran). Die letzten zwei Ziffern sind die Minuten, davor die Stunde; ohne
    Minuten ist es die volle Stunde. ``None``, wenn es keine Uhrzeit ist. ◄◄"""
    s = (raw or "").strip().replace(".", ":")
    if not re.fullmatch(CLOCK_PATTERN, s):
        return None
    if ":" in s:
        h, m = s.split(":")
    elif len(s) <= 2:
        h, m = s, "0"
    else:
        h, m = s[:-2], s[-2:]
    hour, minute = int(h), int(m)
    return hour * 60 + minute if hour < 24 and minute < 60 else None


def proof_from(art: Art) -> Optional[int]:
    """Ab welchem Arbeitstag diese Art einen Nachweis braucht – fest je Art (``ARTS``)."""
    return art.proof_from if art.proof is not None else None
