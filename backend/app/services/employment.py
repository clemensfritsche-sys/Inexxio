"""►►► **Die Anstellung schreiben** – ein Vertrag ab Stichtag (Zeit und Lohn, Soll D1 §C) oder die
Berichtigung eines eben erfassten. ◄◄◄

Jeder Vertrag trägt den Lohn; das Ende ist die Kündigung (``time_book.ends``), nie ein Vertrag. EINE
Regel je Frage, je zwei Formen: ``contract_problem`` ↔ ``add_contract``, ``correction_problem`` (Knopf)
↔ ``_correction_problem`` (Tor). Gelesen wird die Anstellung im Buch (``time_book.contract_on``,
``first_of``, ``starts_anew``).
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core import clock as _clock
from ..core import locks
from ..domain import payroll as pr
from ..domain import policy
from ..domain import timekeeping as tk
from ..domain.errors import Conflict, Forbidden, Invalid, Rejected
from ..models import TimeContract, UserProfile
from . import pay_rates, people
from .time_book import Book, company_id, employment_end, load, starts_anew


# ─── Vertrag (Anstellung: Zeit und Lohn, Soll D1 §C) ───────────────────────────────

#: Nur am ersten Vertrag eines Arbeitsverhältnisses (dem mit ``service_from``).
FIRST_FIELDS = ("service_from", "probation_months")


def normal_minutes(db: Session, company: Optional[int], d: date) -> Optional[int]:
    """``N`` – die Normalarbeitszeit bei 100 % aus den Sätzen der Gesellschaft am Tag."""
    r = pay_rates.at(db, company, d)
    return r.normal_weekly_minutes if r is not None else None


def _before(book: Book, data) -> Optional[TimeContract]:
    """Der Vertrag, der vor dem neuen gilt (ohne den, den er berichtigt)."""
    prior = [c for c in book.contracts
             if c.valid_from < data.valid_from and c.id != data.replaces_id]
    return prior[-1] if prior else None


def closed(book: Book, d: date) -> bool:
    """►►► **Ist ein Vertrag ab diesem Tag abgeschlossen?** ◄◄◄ Nicht nach 7 Tagen, sondern wenn die
    Abrechnung des Monats (sie rechnet den Lohn aus dem Vertrag) sich nicht mehr ändert – in einer
    Zahlungsdatei oder ein späterer Monat freigegeben (``timekeeping.paid_until`` mit ``wage``). EINE Regel für Berichtigen (``correction_problem``) und
    einen neuen Stichtag (``_day_problem``)."""
    return tk.paid(d, book.wage_paid)


def correction_problem(book: Book, c: TimeContract) -> Optional[str]:
    """►► **Lässt sich dieser Vertrag noch berichtigen?** – solange sein Stichtag nicht
    abgeschlossen ist (``closed``). ◄◄ ``None`` = ja; sonst der Satz. Zweite Form:
    ``_correction_problem`` weist ab, ``time_view`` zeigt ``can_correct``."""
    if closed(book, c.valid_from):
        return (f"Der Vertrag ab {_clock.day(c.valid_from)} ist abgerechnet – die Lohnabrechnung "
                f"steht in einer Zahlungsdatei oder ein späterer Monat ist freigegeben; geändert wird "
                f"er durch einen neuen Vertrag.")
    return None


def _correction_problem(book: Book, data) -> Optional[Rejected]:
    """Eine Berichtigung: nur der geltende Vertrag, solange ``correction_problem`` es erlaubt."""
    old = next((c for c in book.contracts if c.id == data.replaces_id), None)
    if old is None:
        return Conflict(f"Vertrag «{data.replaces_id}» gibt es nicht (mehr) – er ist schon "
                        f"berichtigt oder gehört einer anderen Person.", code="stale",
                        field="replaces_id")
    why = correction_problem(book, old)
    return Conflict(why, field="replaces_id") if why else None


def _person_problem(actor: UserProfile, book: Book) -> Optional[Rejected]:
    if not policy.may(actor, "time.contract"):
        return Forbidden(policy.RULES["time.contract"].why)
    if not policy.is_staff(book.person):
        return Invalid(f"«{book.person.display_name}» ist kein Personal – zuerst die Rolle "
                       f"Mitarbeiter geben.")
    if book.person.date_of_birth is None:
        return Invalid("Geburtsdatum fehlt in den Stammdaten – es bestimmt Jugendschutz und "
                       "gesetzliche Ferien.")
    return None


def _day_problem(book: Book, data) -> Optional[Rejected]:
    if closed(book, data.valid_from):
        return Conflict(tk.paid_sentence(data.valid_from, "ein Vertrag ab diesem Tag") + (
            " Ein neuer Vertrag gilt frühestens ab "
            f"{_clock.day(book.wage_paid + timedelta(days=1))}."), field="valid_from")
    if any(c.valid_from == data.valid_from and c.id != data.replaces_id for c in book.contracts):
        return Conflict(f"Für den {_clock.day(data.valid_from)} gibt es schon einen Vertrag.",
                        field="valid_from")
    return None


def _reentry_problem(book: Book, data) -> Optional[Rejected]:
    """►► **Ein Wiedereintritt beginnt frühestens am 1. des Folgemonats** – der Monat des Austritts gehört der
    Schlussabrechnung, und einen Monat rechnet der Lohn einmal: die Tage danach würden nie bezahlt. ◄◄"""
    prev = _before(book, data)
    end = employment_end(book, prev) if prev is not None else None
    if end is None or not end < data.valid_from <= _clock.month_end(end):
        return None
    return Conflict(f"Die Anstellung endete am {_clock.day(end)}; dieser Monat ist mit der Schlussabrechnung erledigt. "
                    f"Ein Wiedereintritt geht frühestens ab dem {_clock.day(_clock.next_month(end.replace(day=1)))}.",
                    field="valid_from")


def _money_problem(db: Session, data, company: int) -> Optional[Rejected]:
    w = data.monthly_wage
    if w is None:
        return Invalid("Der Monatslohn fehlt – jeder Vertrag trägt den Lohn.", field="monthly_wage")
    if w <= 0 or w > pr.WAGE_MAX or not pr.is_multiple_of_5(w):
        return Invalid(f"Monatslohn zwischen 0.05 und {pr.WAGE_MAX:,.2f} CHF, auf 5 Rappen.",
                       field="monthly_wage")
    if not (data.function or "").strip():
        return Invalid("Die Funktion laut Vertrag fehlt.", field="function")
    flat, kind = data.flat_expenses, data.flat_expenses_kind
    if (flat is None) != (kind is None):
        return Invalid("Pauschalspesen: Betrag und Art gehören zusammen.",
                       field="flat_expenses_kind" if kind is None else "flat_expenses")
    if flat is not None:
        if flat < pr.FIVE or flat > 5000 or not pr.is_multiple_of_5(flat):
            return Invalid("Pauschalspesen zwischen 0.05 und 5'000.00 CHF, auf 5 Rappen.",
                           field="flat_expenses")
        rates = pay_rates.at(db, company, data.valid_from)
        if rates is None or rates.expense_rules_approved_on is None:
            return Invalid("Pauschalspesen nur mit genehmigtem Spesenreglement.",
                           field="flat_expenses")
    return None


def _first_problem(book: Book, data) -> Optional[Rejected]:
    """Service-Beginn und Probezeit nur am ersten Vertrag mit Lohn, dort ``service_from`` Pflicht."""
    first = starts_anew(book, _before(book, data), data.valid_from)
    if not first:
        for f in FIRST_FIELDS:
            if getattr(data, f) is not None:
                return Invalid(f"«{f}» steht nur am ersten Vertrag des Arbeitsverhältnisses.",
                               field=f)
        return None
    if data.service_from is None:
        return Invalid("Ab wann zählen die Dienstjahre? (service_from) – am ersten Vertrag Pflicht.",
                       field="service_from")
    if data.service_from > data.valid_from:
        return Invalid("Die Dienstjahre zählen spätestens ab dem Stichtag des Vertrags.",
                       field="service_from")
    return None


def _wage_problem(db: Session, book: Book, data, company: int) -> Optional[Rejected]:
    return _money_problem(db, data, company) or _first_problem(book, data)


def _time_problem(book: Book, data, weekly: int) -> Optional[Rejected]:
    if weekly > tk.WEEK_MAX:
        return Invalid("Mehr als die gesetzliche Höchstarbeitszeit (45 h pro Woche).",
                       field="weekly_minutes")
    if not tk.mask_of(data.workdays):
        return Invalid("Mindestens einen Arbeitstag wählen.", field="workdays")
    legal = tk.legal_weeks(book.person.date_of_birth, data.valid_from)
    weeks = data.vacation_weeks if data.vacation_weeks is not None else legal
    if weeks < legal:
        return Invalid(f"Weniger Ferien als gesetzlich ({legal} Wochen am Stichtag).",
                       field="vacation_weeks")
    if weeks > 12:
        return Invalid("Mehr als 12 Ferienwochen – bitte prüfen.", field="vacation_weeks")
    return None


def contract_problem(db: Session, actor: UserProfile, book: Book, data
                     ) -> tuple[Optional[TimeContract], Optional[Rejected]]:
    """►► **Darf dieser Vertrag angelegt werden?** ◄◄ Zurück der Vertrag, wie er gespeichert
    würde, oder der Grund (zweite Form: ``add_contract`` weist ab)."""
    problem = _person_problem(actor, book) or (
        _correction_problem(book, data) if data.replaces_id else None) or \
        _day_problem(book, data) or _reentry_problem(book, data)
    if problem is not None:
        return None, problem
    problem = people.employment_problem(db, book.person, book.person.role,
                                        company_id(book.person), contract=True)
    if problem is not None:
        return None, problem
    company = company_id(book.person)
    weekly = data.weekly_minutes
    problem = _time_problem(book, data, weekly) or _wage_problem(db, book, data, company)
    if problem is not None:
        return None, problem
    c = _built(book, data, weekly)
    problem = _sequence_problem(book, c)
    return (None, problem) if problem is not None else (c, None)


def _link_problem(book: Book, prev: Optional[TimeContract], c: TimeContract) -> Optional[str]:
    """Passt ``c`` hinter ``prev``? – dieselben Regeln wie beim Anlegen, als Satz."""
    if starts_anew(book, prev, c.valid_from):
        return None if c.service_from is not None else (
            "als erster Vertrag mit Lohn fehlt ihm der Beginn der Dienstjahre (service_from)")
    extra = [f for f in FIRST_FIELDS if getattr(c, f) is not None]
    return f"«{extra[0]}» steht nur am ersten Vertrag des Arbeitsverhältnisses" if extra else None


def _sequence_problem(book: Book, new: TimeContract) -> Optional[Rejected]:
    """►► **Die ganze Folge bleibt gültig** – ein neuer oder berichtigter Vertrag ändert, was
    vor den späteren steht (ein Ende der Anstellung dazwischen macht den nächsten Vertrag zum ersten). Geprüft wird jeder Vertrag danach mit seinem neuen Vorgänger. ◄◄"""
    old = next((c for c in book.contracts if c.id == new.replaces_id), None)
    since = min(new.valid_from, old.valid_from) if old is not None else new.valid_from
    chain = sorted([c for c in book.contracts if c is not old] + [new], key=lambda c: c.valid_from)
    for prev, c in zip([None, *chain], chain):
        if c is new or c.valid_from <= since:
            continue
        why = _link_problem(book, prev, c)
        if why is not None:
            return Conflict(f"Danach passt der Vertrag ab {_clock.day(c.valid_from)} nicht mehr: "
                            f"{why}.", field="replaces_id" if old is not None else "valid_from")
    return None


def _built(book: Book, data, weekly: int) -> TimeContract:
    c = TimeContract(person_object_id=book.person.object_id, valid_from=data.valid_from,
                     weekly_minutes=weekly, replaces_id=data.replaces_id)
    c.workdays = tk.mask_of(data.workdays)
    # Leer = **gesetzlich**, gespeichert als 0: das Gesetz folgt dem Alter Tag für Tag
    # (bis zum 20. Geburtstag 5, danach 4 Wochen) – ein eingefrorener Wert täte es nicht.
    c.vacation_weeks = data.vacation_weeks if data.vacation_weeks is not None else 0
    first = starts_anew(book, _before(book, data), data.valid_from)
    c.monthly_wage, c.function = data.monthly_wage, data.function.strip()
    c.thirteenth = data.thirteenth if data.thirteenth is not None else True
    c.ahv_allowance_waived = bool(data.ahv_allowance_waived)
    c.overtime_included = bool(data.overtime_included)
    c.flat_expenses, c.flat_expenses_kind = data.flat_expenses, data.flat_expenses_kind
    if first:
        c.service_from = data.service_from
        c.probation_months = (data.probation_months if data.probation_months is not None
                              else pr.PROBATION_DEFAULT)
    return c


def add_contract(db: Session, actor: UserProfile, person: UserProfile, data) -> TimeContract:
    """Ein neuer Vertrag ab Stichtag – oder die Berichtigung eines eben erfassten
    (``replaces_id``). Sperren, prüfen, schreiben; committet nicht."""
    locks.person(db, person.id)
    book = load(db, person)
    c, problem = contract_problem(db, actor, book, data)
    if problem is not None:
        raise problem
    c.created_by = actor.id
    db.add(c)
    try:
        with db.begin_nested():
            db.flush()
    except IntegrityError:
        raise Conflict("Dieser Vertrag ist schon berichtigt.", code="stale",
                       field="replaces_id") from None
    return c


def contract_warnings(c: TimeContract, normal: Optional[int]) -> list[str]:
    """Was auffällt, aber gilt: ein Lohn bei 100 % ausserhalb des Üblichen."""
    if not normal:
        return []
    full = pr.wage_100(c.monthly_wage, c.weekly_minutes, normal)
    if pr.WAGE_100_LOW <= full <= pr.WAGE_100_HIGH:
        return []
    return [f"Lohn bei 100 % {full:,.2f} CHF – ausserhalb von {pr.WAGE_100_LOW:,.0f} bis "
            f"{pr.WAGE_100_HIGH:,.0f}; bitte prüfen."]
