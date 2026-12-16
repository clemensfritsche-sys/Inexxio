"""►►► **Lohn 3 · Der Austritt** (Soll ``tests/payroll_cases/d3_recht.md`` §1–§7, ``d3_soll.md``). ◄◄◄

Die Kündigung ist eine Personalangabe (``notice``, nur Admin) – **jede Art des Austritts** (auch
Aufhebung, Befristung, Tod); der Austrittstag A ist eine Ableitung (``domain/leaving.compute``) aus
ihr, der Anstellung und den Absenzen der Zeiterfassung. **Mit A endet die Anstellung von selbst**
(``ends`` → ``timekeeping.Book.ends`` → ``contract_on``): Zeiterfassung und Lohn lesen das Ende an
EINER Stelle, einen Austrittsvertrag gibt es nicht (Inhaber 15.12.2026). EINE Regel je Frage, je zwei
Formen: ``notice_problem`` ↔ ``assert_notice``.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import leaving as lv
from ..domain import payroll as pr
from ..domain import staff_facts as sf
from ..domain.errors import Invalid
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
    ``None``: keine Anstellung mit Lohn. Die Arbeitstage liest A ohne das Ende, das sie erst
    rechnet (``ends``). ◄◄"""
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
    open_ = dataclasses.replace(book, ends=tuple(e for e in book.ends if e < c.valid_from))
    return lv.Inputs(emp, days, lambda d: timekeeping.is_workday(open_, d), births,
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


def ends(db: Session, book: timekeeping.Book, rows=None,
         today: Optional[date] = None) -> list[Announced]:
    """►►► **Das Ende jeder Anstellung** – je Arbeitsverhältnis die geltende Kündigung mit ihrem A,
    aufsteigend (``timekeeping.Book.ends``). ◄◄◄ Die Kündigungen nach Stichtag (``sf.alive``): eine
    spätere mit Stichtag bis A ersetzt die vorige (dasselbe Arbeitsverhältnis), eine nach A gehört
    zum nächsten (Wiedereintritt); «Beenden» vor A nimmt sie zurück; eine nichtige gibt kein Ende."""
    rows = staff_facts.rows_of(db, book.person.object_id) if rows is None else rows
    today = today or clock.today()
    chain = [r for r in sf.alive([r for r in rows if r.kind == "notice" and r.key == ""])
             if r.valid_from <= today]
    out: list[Announced] = []
    pending: Optional[Announced] = None
    for r in chain:
        if pending is not None and r.valid_from > pending.day:
            out.append(pending)
        pending = None
        if not r.value:
            continue
        part = dataclasses.replace(book, ends=tuple(a.day for a in out))
        inp = inputs(db, part, rows, r.valid_from)
        if inp is None:
            continue
        n = notice_of(r.value, r.valid_from)
        e = lv.compute(inp, n)
        if e.day is not None:
            pending = Announced(r, n, e, r.value)
    return out + ([pending] if pending is not None else [])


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
    if n.by in lv.NOTICES and not value.get("document_id"):
        hints.insert(0, lv.HINTS["proof"])
    if not n.immediate and n.by != "death":
        hints.append(FREE)
    why = notice_problem(db, person, value, received, rows)
    return {"day": e.day, "steps": [{"day": s.day, "text": s.text, "source": s.source}
                                    for s in e.steps],
            "hints": hints, "void": e.void, "earliest": e.earliest, "too_early": e.too_early,
            "probation": e.probation, "problem": why[0] if why else None,
            "field": why[1] if why else None}


def exit_day(db: Session, person: UserProfile, book: Optional[timekeeping.Book] = None
             ) -> Optional[date]:
    """►►► **Der Austrittstag A** – das Ende der letzten Anstellung (``timekeeping.Book.ends``). ◄◄◄
    **Ein Wiedereintritt** – ein Vertrag beginnt nach A – heisst: kein Austritt (``None``); dieselbe
    Regel für Lohn, Aufgaben, Selbstbedienung und Zeugnis."""
    book = book or timekeeping.load(db, person)
    if not book.ends:
        return None
    day = book.ends[-1]
    return None if any(c.valid_from > day for c in book.contracts) else day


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
