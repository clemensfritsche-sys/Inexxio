"""►►► **Lohn 3 · Der Austritt** (Soll ``tests/payroll_cases/d3_recht.md`` §1–§7, ``d3_soll.md``). ◄◄◄

Die Kündigung ist eine Personalangabe (``notice``, nur Admin) – **jede Art des Austritts** (auch
Aufhebung, Befristung, Tod); der Austrittstag A ist eine Ableitung (``domain/leaving.compute``) aus
ihr, der Anstellung und den Absenzen der Zeiterfassung. **Mit A endet die Anstellung von selbst**
(``time_book.ends`` → ``Book.ends`` → ``contract_on``): Zeiterfassung und Lohn lesen das Ende an
EINER Stelle, einen Austrittsvertrag gibt es nicht (Inhaber 15.12.2026). EINE Regel je Frage, je zwei
Formen: ``notice_problem`` ↔ ``assert_notice``.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import leaving as lv
from ..domain import payroll as pr
from ..domain import policy
from ..domain.errors import Invalid
from ..models import Log, UserProfile
from . import log, people, staff_facts, time_book

#: Die Lohnart des Lohnnachgenusses (OR 338 Abs. 2, Lohnausweis Ziffer 4) – die Aufgabe nennt sie.
DEATH_ART = "death_pay"
FREE = ("Freistellung: Ferien gelten nur als bezogen, soweit es zumutbar ist – höchstens etwa ¼–⅓ der "
        "Freistellung, im Einzelfall (BGE 128 III 271). Überstunden gelten nie als bezogen ohne "
        "Einverständnis der Person (OR 321c Abs. 2, BGE 123 III 84).")


def announced(db: Session, person: UserProfile, *, book: Optional[time_book.Book] = None,
              rows=None, today: Optional[date] = None) -> Optional[time_book.Announced]:
    """►► **Die angekündigte Kündigung** – die bestätigte Angabe ``notice`` heute, mit A. ◄◄
    ``None``: keine (oder zurückgenommen)."""
    rows = staff_facts.rows_of(db, person.object_id) if rows is None else rows
    today = today or clock.today()
    fact = staff_facts.at(None, 0, "notice", today, rows=rows)
    if fact is None or fact.value is None:
        return None
    book = book or time_book.load(db, person)
    n = time_book.notice_of(fact.value, fact.valid_from)
    inp = time_book.inputs(db, book, rows, fact.valid_from)
    if inp is None:
        return None
    return time_book.Announced(fact, n, lv.compute(inp, n), fact.value)


def notice_problem(db: Session, person: UserProfile, value: dict, received: date,
                   rows=None) -> Optional[tuple[str, str]]:
    """►► **Darf diese Kündigung gespeichert werden?** – (Satz, Feld) oder ``None``. ◄◄ Am Tag des
    Zugangs eine Anstellung mit Lohn; bei einer ordentlichen Kündigung der Firma nach der Probezeit
    das Häkchen «übrige Sperrgründe geprüft»; eine nichtige Kündigung (OR 336c Abs. 2) nennt den
    ersten Tag, an dem neu gekündigt werden kann. Zweite Form: ``assert_notice``."""
    book = time_book.load(db, person)
    rows = staff_facts.rows_of(db, person.object_id) if rows is None else rows
    n = time_book.notice_of(value, received)
    on = min(received, n.requested) if n.by == "death" and n.requested else received
    if time_book.contract_on(book, on) is None:
        return (f"Am {lv.short(on)} hat «{person.display_name}» keine Anstellung mit Lohn.",
                "valid_from")
    e = lv.compute(time_book.inputs(db, book, rows, received), n)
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
    book = time_book.load(db, person)
    rows = staff_facts.rows_of(db, person.object_id)
    inp = time_book.inputs(db, book, rows, received)
    if inp is None:
        raise Invalid(f"Am {lv.short(received)} hat «{person.display_name}» keine Anstellung mit Lohn.",
                      field="valid_from")
    n = time_book.notice_of(value, received)
    e = lv.compute(inp, n)
    hints = list(e.hints)
    if n.by in lv.NOTICES and not value.get("document_id"):
        hints.insert(0, lv.HINTS["proof"])
    if not n.immediate and n.by != "death":
        hints.append(FREE)
    if e.day is not None:
        hints += [f"Der Vertrag ab {lv.short(c.valid_from)} fällt damit weg."
                  for c in time_book.lapsed(book.contracts, (*book.ends, e.day))]
    why = notice_problem(db, person, value, received, rows)
    return {"day": e.day, "steps": [{"day": s.day, "text": s.text, "source": s.source}
                                    for s in e.steps],
            "hints": hints, "void": e.void, "earliest": e.earliest, "too_early": e.too_early,
            "probation": e.probation, "problem": why[0] if why else None,
            "field": why[1] if why else None}


def exit_day(db: Session, person: UserProfile, book: Optional[time_book.Book] = None
             ) -> Optional[date]:
    """►►► **Der Austrittstag A** – das Ende der letzten Anstellung (``time_book.Book.ends``). ◄◄◄
    **Ein Wiedereintritt** – ein Vertrag beginnt nach A – heisst: kein Austritt (``None``); dieselbe
    Regel für Lohn, Aufgaben, Selbstbedienung und Zeugnis."""
    book = book or time_book.load(db, person)
    if not book.ends:
        return None
    day = book.ends[-1]
    return None if any(c.valid_from > day for c in book.contracts) else day


def has_left(db: Session, person: UserProfile, today: Optional[date] = None) -> bool:
    """Ist der Austrittstag vorbei? (für die Selbstbedienung nach dem Austritt)."""
    a = exit_day(db, person)
    return a is not None and a < (today or clock.today())


#: Der Zugang endete mit dem Austritt: ``day`` = der Austrittstag. Unter ``pay.`` – nur der Admin sieht es im Verlauf.
ACCESS_ENDED = "pay.access_ended"


def access_ended(db: Session, person: UserProfile, day: date) -> bool:
    """Ist der Zugang für diesen Austritt schon beendet worden? Ein früher gelegter Austrittstag ist derselbe
    Austritt, ein späterer ein neuer."""
    return db.query(Log.id).filter(Log.event == ACCESS_ENDED, Log.object_id == person.object_id,
                                   Log.payload["day"].astext >= day.isoformat()).first() is not None


def end_access(db: Session, person: UserProfile) -> bool:
    """►►► **Nach dem Austritt endet der Zugang zum ERP** – die Rolle wird ``user``, genau einmal je Austritt. ◄◄◄
    Der letzte Tag gilt voll (``has_left``). Eine danach bewusst wieder vergebene Rolle bleibt; der letzte Admin
    behält seine (dann bleibt die Aufgabe «Zugang beenden»). Lohnpapiere sieht die Person weiter (``policy.OWN``)."""
    day = exit_day(db, person)
    if day is None or day >= clock.today() or access_ended(db, person, day):
        return False
    if policy.is_admin(person) and not people.has_admin(db, besides=person):
        return False
    log.event(db, ACCESS_ENDED, person.object_id, {"day": day.isoformat(), "role": person.role})
    ended = policy.is_staff(person)
    person.role = policy.USER_ROLE
    db.flush()
    return ended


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
    book = time_book.load(db, person)
    a = announced(db, person, book=book)
    if a is None or a.notice.by != "death" or a.day is None:
        return None
    c = time_book.contract_on(book, a.day)
    if c is None:
        return None
    first = time_book.first_of(book, c) or c
    months, amount = death_pay(first.service_from or first.valid_from, a.day, c.monthly_wage)
    return {"day": a.day, "months": months, "amount": f"{amount:.2f}", "art": DEATH_ART}
