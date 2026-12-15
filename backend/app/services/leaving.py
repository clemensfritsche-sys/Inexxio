"""►►► **Lohn 3 · Der Austritt** (Soll ``tests/payroll_cases/d3_recht.md`` §1–§7, ``d3_soll.md``). ◄◄◄

Die Kündigung ist eine Personalangabe (``notice``, nur Admin); der Austrittstag A ist eine Ableitung
(``domain/leaving.compute``) aus ihr, der Anstellung und den Absenzen der Zeiterfassung – **der Lohn
liest A aus der Kündigung** (Gegenrechnung 15.12.2026, Befund 5), der Austrittsvertrag (0 h) muss zu
ihr passen. EINE Regel je Frage, je zwei Formen: ``notice_problem`` ↔ ``assert_notice``,
``exit_contract_problem`` (das Tor des Vertrags, ``timekeeping.contract_problem``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import leaving as lv
from ..domain import payroll as pr
from ..domain.errors import Invalid, Rejected
from ..models import TimeContract, UserProfile
from . import staff_facts, timekeeping

#: Absenzarten, die den Austrittstag berühren (Probezeit, Sperrfristen, Vaterschaft).
ARTS = lv.SICK + lv.SERVICE + lv.MOTHER + (lv.FATHER,)
FREE = ("Freistellung: Ferien gelten nur als bezogen, soweit es zumutbar ist – höchstens etwa ¼–⅓ der "
        "Freistellung, im Einzelfall (BGE 128 III 271). Überstunden gelten nie als bezogen ohne "
        "Einverständnis der Person (OR 321c Abs. 2, BGE 123 III 84).")


def _wages(book: timekeeping.Book) -> list[TimeContract]:
    return [c for c in book.contracts if timekeeping.has_wage(c)]


def inputs(db: Session, book: timekeeping.Book, rows, day: date) -> Optional[lv.Inputs]:
    """►► **Was der Austrittstag braucht** – Anstellung (am Tag ``day`` bzw. die letzte mit Lohn
    davor) samt der Frage, ob ihr Arbeitsvertrag unterschrieben ist (``staff_facts.contract_papers``
    – sonst gilt 1 Monat Probezeit), die Absenz-Tage je Wurzel, Arbeitstage, Kinder, Geschlecht.
    ``None``: keine Anstellung mit Lohn. ◄◄"""
    wages = [c for c in _wages(book) if c.valid_from <= day]
    if not wages:
        return None
    c = wages[-1]
    first = timekeeping.first_of(book, c) or c
    paper = staff_facts.contract_papers(db, book.person.object_id, [first.id]).get(first.id)
    emp = lv.Employment(first.service_from or first.valid_from, first.probation_months,
                        bin(c.workdays).count("1") or 5,
                        written=paper is not None and paper.signed is not None)
    days: dict[date, lv.Day] = {}
    for a in timekeeping.absences(book):
        if a.art not in ARTS:
            continue
        d = a.day
        while d <= (a.until or a.day):
            if timekeeping.covering(book, d) is a:
                days[d] = lv.Day(a.art, a.minutes is None, book.root(a))
            d += timedelta(days=1)
    births = tuple(date.fromisoformat(r.value["born"]) for r in rows
                   if r.kind == "child" and r.value and r.value.get("born")
                   and r.confirmed_by is not None)
    sex = staff_facts.at(None, 0, "sex", day, rows=rows)
    return lv.Inputs(emp, days, lambda d: timekeeping.is_workday(book, d), births,
                     bool(sex and sex.value and sex.value.get("sex") == "male"))


def notice_of(value: dict, received: date) -> lv.Notice:
    req = value.get("requested_exit")
    return lv.Notice(value["by"], received, bool(value.get("immediate")),
                     date.fromisoformat(req) if isinstance(req, str) else req)


@dataclass
class Announced:
    """Die geltende Kündigung einer Person und ihr Austrittstag."""
    fact: Any
    notice: lv.Notice
    exit: lv.Exit
    value: dict

    @property
    def day(self) -> Optional[date]:
        return self.exit.day


def announced(db: Session, person: UserProfile, *, book: Optional[timekeeping.Book] = None,
              rows=None, today: Optional[date] = None) -> Optional[Announced]:
    """►► **Die angekündigte Kündigung** – die bestätigte Angabe ``notice`` heute, mit A. ◄◄
    ``None``: keine (oder zurückgenommen)."""
    rows = staff_facts.rows_of(db, person.object_id) if rows is None else rows
    today = today or clock.today()
    fact = staff_facts.at(None, 0, "notice", today, rows=rows)
    if fact is None or fact.value is None:
        return None
    book = book or timekeeping.load(db, person)
    n = notice_of(fact.value, fact.valid_from)
    inp = inputs(db, book, rows, fact.valid_from)
    if inp is None:
        return None
    return Announced(fact, n, lv.compute(inp, n), fact.value)


def notice_problem(db: Session, person: UserProfile, value: dict, received: date,
                   rows=None) -> Optional[tuple[str, str]]:
    """►► **Darf diese Kündigung gespeichert werden?** – (Satz, Feld) oder ``None``. ◄◄ Am Tag des
    Zugangs eine Anstellung mit Lohn; bei einer ordentlichen Kündigung der Firma nach der Probezeit
    das Häkchen «übrige Sperrgründe geprüft»; eine nichtige Kündigung (OR 336c Abs. 2) nennt den
    ersten Tag, an dem neu gekündigt werden kann. Zweite Form: ``assert_notice``."""
    book = timekeeping.load(db, person)
    rows = staff_facts.rows_of(db, person.object_id) if rows is None else rows
    n = notice_of(value, received)
    on = min(received, n.requested) if n.by == "death" and n.requested else received
    if not timekeeping.has_wage(timekeeping.contract_on(book, on)):
        return (f"Am {lv.short(on)} hat «{person.display_name}» keine Anstellung mit Lohn.",
                "valid_from")
    e = lv.compute(inputs(db, book, rows, received), n)
    if e.void:
        return e.void, "valid_from"
    if n.by == "company" and not n.immediate and not e.probation and not value.get("bans_checked"):
        return ("Vor einer Kündigung der Firma prüfen: keine Schwangerschaft, kein Betreuungsurlaub, "
                "keine Hilfsaktion des Bundes (OR 336c Abs. 1 lit. c–d) – dann «geprüft» ankreuzen.",
                "bans_checked")
    if e.day is not None and e.day < received and n.by != "death":   # der Tod wird danach erfasst
        return f"Der Austritt am {lv.short(e.day)} läge vor dem Zugang.", "requested_exit"
    return None


def assert_notice(db: Session, person: UserProfile, value: dict, received: date, rows=None) -> None:
    why = notice_problem(db, person, value, received, rows)
    if why is not None:
        raise Invalid(why[0], field=why[1])


def preview(db: Session, person: UserProfile, value: dict, received: date) -> dict:
    """►► **Was diese Kündigung bewirkt** – A Schritt für Schritt, Hinweise, nichtig, ohne zu
    schreiben (dieselbe Rechnung wie beim Speichern). ◄◄"""
    book = timekeeping.load(db, person)
    rows = staff_facts.rows_of(db, person.object_id)
    inp = inputs(db, book, rows, received)
    if inp is None:
        raise Invalid(f"Am {lv.short(received)} hat «{person.display_name}» keine Anstellung mit Lohn.",
                      field="valid_from")
    n = notice_of(value, received)
    e = lv.compute(inp, n)
    hints = list(e.hints)
    if not n.immediate and n.by != "death":
        hints.append(FREE)
    why = notice_problem(db, person, value, received, rows)
    return {"day": e.day, "steps": [{"day": s.day, "text": s.text, "source": s.source}
                                    for s in e.steps],
            "hints": hints, "void": e.void, "earliest": e.earliest, "too_early": e.too_early,
            "probation": e.probation, "problem": why[0] if why else None,
            "field": why[1] if why else None}


def exit_contract_problem(db: Session, book: timekeeping.Book, data) -> Optional[Rejected]:
    """►► **Passt der Austrittsvertrag (0 h) zur Kündigung?** ◄◄ Nach einer Anstellung mit Lohn
    braucht er die Kündigung (``notice``), dieselbe Art, und sein Stichtag ist A + 1 – sonst ein
    Grund (``exit_reason``). Er darf vor A erfasst werden; verschiebt danach eine Absenz oder eine
    berichtigte Kündigung A, ist das eine Aufgabe (``contract_mismatch``) – A kommt nie aus ihm."""
    a = announced(db, book.person, book=book)
    if a is None:
        return Invalid("Zuerst die Kündigung erfassen (Personalangabe «Kündigung») – aus ihr folgt "
                       "der Austrittstag.", field="exit_kind")
    if data.exit_kind != a.notice.by:
        from ..domain import staff_facts as sf
        return Invalid(f"Die Art des Austritts passt nicht zur Kündigung («{sf.NOTICE_BY[a.notice.by]}»).",
                       field="exit_kind")
    if a.day is None:
        return Invalid(a.exit.void or "Die Kündigung hat keinen Austrittstag.", field="valid_from")
    last = data.valid_from - timedelta(days=1)
    if last != a.day and not (data.exit_reason or "").strip():
        return Invalid(f"Austritt am {lv.short(last)} statt am {lv.short(a.day)} – Grund? "
                       f"(exit_reason)", field="exit_reason")
    return None


def _exit_contract(book: timekeeping.Book):
    """Der Austrittsvertrag (0 h) gleich nach der letzten Anstellung mit Lohn – oder ``None``."""
    wages = _wages(book)
    after = [c for c in book.contracts if wages and c.valid_from > wages[-1].valid_from]
    return after[0] if after and after[0].weekly_minutes == 0 else None


def exit_day(db: Session, person: UserProfile, book: Optional[timekeeping.Book] = None,
             rows=None) -> Optional[date]:
    """►►► **Der Austrittstag A – EINE Quelle** (Prüfung 15.12.2026, K2). ◄◄◄ Gilt eine Kündigung,
    ihr heute gerechneter Tag (``None``, wenn sie nichtig ist) – nie still der Austrittsvertrag;
    ohne Kündigung der Austrittsvertrag (0 h) nach der letzten Anstellung mit Lohn (vor Lohn 3
    erfasst). **Ein Wiedereintritt** – eine Anstellung mit Lohn beginnt nach A – heisst: kein
    Austritt (``None``); dieselbe Regel für Lohn, Aufgaben, Selbstbedienung und Zeugnis."""
    book = book or timekeeping.load(db, person)
    a = announced(db, person, book=book, rows=rows)
    if a is not None:
        day = a.day
    else:
        c = _exit_contract(book)
        day = c.valid_from - timedelta(days=1) if c is not None else None
    if day is not None and any(c.valid_from > day for c in _wages(book)):
        return None
    return day


def contract_mismatch(db: Session, person: UserProfile, book: timekeeping.Book,
                      rows=None) -> Optional[date]:
    """►► **Passt der Austrittsvertrag nicht mehr zur Kündigung?** – sein Stichtag, wenn nicht. ◄◄
    Eine Absenz oder eine berichtigte Kündigung verschob A, die Kündigung ist nichtig oder
    zurückgenommen. Ein späterer Tag mit Grund (``exit_reason``) passt: der Lohn endet ohnehin an A.
    Die Aufgabe «Austrittsvertrag berichtigen» (``payroll_final.due``)."""
    c = _exit_contract(book)
    if c is None:
        return None
    rows = staff_facts.rows_of(db, person.object_id) if rows is None else rows
    if not any(r.kind == "notice" for r in rows):
        return None                        # vor Lohn 3: der Vertrag ist der Austritt
    a = announced(db, person, book=book, rows=rows)
    last = c.valid_from - timedelta(days=1)
    if a is None or a.day is None or last < a.day or (last > a.day and not c.exit_reason):
        return c.valid_from
    return None


def has_left(db: Session, person: UserProfile, today: Optional[date] = None) -> bool:
    """Ist der Austrittstag vorbei? (für die Selbstbedienung nach dem Austritt)."""
    a = exit_day(db, person)
    return a is not None and a < (today or clock.today())


def death_pay(service_from: date, died: date, wage) -> tuple[int, Any]:
    """►► **Lohnnachgenuss** (OR 338 Abs. 2): ein Monatslohn, nach 5 Dienstjahren zwei – (Monate,
    Betrag). ◄◄"""
    months = 2 if pr.service_year(service_from, died) > 5 else 1
    return months, wage * months


def death_due(db: Session, person: UserProfile) -> Optional[dict]:
    """►► **Lohnnachgenuss nach dem Tod** – Monate und Betrag (vom Monatslohn am Todestag), nur wenn die
    Kündigung «Tod» lautet. ◄◄ Gezahlt an Ehegatten, eingetragene Partner, minderjährige Kinder oder
    unterstützte Personen (OR 338 Abs. 2) – wer, sagt der Admin; ausbezahlt als Zeile von Hand der
    Lohnart ``death_pay`` (Lohnausweis Ziffer 4), oder erledigt mit dem Beleg im Feld
    ``staff.registration`` (Teil ``staff:death-pay``, auch «kein Anspruch»)."""
    book = timekeeping.load(db, person)
    a = announced(db, person, book=book)
    if a is None or a.notice.by != "death" or a.day is None:
        return None
    c = timekeeping.contract_on(book, a.day)
    if not timekeeping.has_wage(c):
        return None
    first = timekeeping.first_of(book, c) or c
    months, amount = death_pay(first.service_from or first.valid_from, a.day, c.monthly_wage)
    from . import payroll_final
    return {"day": a.day, "months": months, "amount": f"{amount:.2f}", "art": payroll_final.DEATH_ART}
