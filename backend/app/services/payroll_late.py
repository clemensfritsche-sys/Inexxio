"""►►► **Der Nachlauf – was nach dem Austritt noch dazukommt** (Soll ``tests/payroll_cases/d3_soll.md`` §1.10). ◄◄◄

Kommt nach dem Austritt etwas dazu – ein Bonus, eine vergessene Buchung, eine Quittung –, ändert sich die
Schlussabrechnung. Steht sie schon in einer Zahlungsdatei, bleibt sie, wie sie ist; gerechnet wird sie noch einmal, wie sie
heute wäre, und freigegeben wird nur der Unterschied: eine Abrechnung ``kind = late`` (``domain/payroll_late.difference``).
Dasselbe gilt, wenn der Austritt erst nach der Datei des Monats bekannt wird (fristlos, spät erfasst).

Der Lohnlauf (``services/payroll``) fragt hier, ob es einen Nachlauf gibt, und behandelt ihn sonst wie jede Abrechnung:
Vorschau, Freigabe mit Prüfsumme, Papier, Zahlungsdatei, «bezahlt».
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import payroll as pr
from ..domain import payroll_late as pl
from ..domain.errors import Conflict, Invalid
from ..models import StaffFact, UserProfile, WageSlip
from . import pay_slips, payroll, people, time_book

LATE = pay_slips.LATE


@dataclass
class Exit:
    """►► **Der Austritt einer Person und was dafür schon abgerechnet ist.** ◄◄ ``base``: was sich nicht mehr ändert (die
    Abrechnung des Austrittsmonats, spätere Monate, frühere Nachläufe); ``open``: der freigegebene Nachlauf, der noch in
    keiner Datei steht – er wird ersetzt."""
    person: UserProfile
    company: int
    day: date
    by: str
    base: list[WageSlip]
    open: Optional[WageSlip]
    #: Steht die Abrechnung des Austrittsmonats in einer Datei? Erst dann gibt es einen Nachlauf.
    closed: bool

    @property
    def month(self) -> date:
        return self.day.replace(day=1)

    @property
    def target(self) -> date:
        """►► **Der Monat des Nachlaufs**: der laufende, höchstens Dezember des Austrittsjahrs – fällig wurde alles mit
        dem Austritt (OR 339), also gehört es in dieses Jahr. ◄◄ Ein freigegebener behält seinen."""
        if self.open is not None and self.open.kind == LATE:
            return self.open.month
        return max(self.month, min(clock.today().replace(day=1), date(self.day.year, 12, 1)))


def rejoined(book: time_book.Book, day: date) -> Optional[date]:
    """Der erste Tag einer neuen Anstellung nach dem Austritt ``day``."""
    return min((c.valid_from for c in book.contracts if c.valid_from > day), default=None)


def exit_of(db: Session, person: UserProfile) -> Optional[Exit]:
    """►► **Der letzte Austritt der Person** – ``None`` ohne Austritt, vor der Übernahme, ohne Abrechnung im
    Austrittsmonat oder nach einem Wiedereintritt (dann gehört alles Weitere in die laufenden Monate). ◄◄"""
    book = time_book.load(db, person)
    ends = time_book.ends(db, book) if book.contracts else []
    if not ends or ends[-1].day < pr.TAKEOVER:
        return None
    day, company = ends[-1].day, time_book.company_id(person)
    again = rejoined(book, day)
    if company is None or (again is not None and again <= clock.today()):
        return None
    month = day.replace(day=1)
    mine = [s for s in pay_slips.slips(db, company=company, person=person.object_id)
            if s.month >= month or (s.kind == LATE and s.slip["from"][:7] == f"{month:%Y-%m}")]
    own = next((s for s in mine if s.kind != LATE and s.month == month), None)
    if own is None:
        return Exit(person, company, day, ends[-1].notice.by, [], None, False)
    loose = [s for s in mine if s is not own and not pay_slips.is_filed(db, s)
             and (s.kind != LATE or Decimal(s.slip["payout"]) > 0)]
    open_ = loose[-1] if loose else None
    return Exit(person, company, day, ends[-1].notice.by, [s for s in mine if s is not open_], open_,
                pay_slips.is_filed(db, own))


def reckon(db: Session, x: Exit) -> payroll.PersonMonth:
    """►►► **Der Nachlauf, wie er jetzt wäre** – oder warum er anhält. Schreibt nichts. ◄◄◄ ``slip`` steht auch da, wenn er
    anhält: der Unterschied ist bekannt, nur auszahlen lässt er sich so nicht."""
    out = payroll.PersonMonth(x.person, late=True, released=x.open)
    now = payroll.compute(db, x.person, x.company, x.month)
    if now.slip is None:
        out.halts = now.halts
        return out
    out.slip = pl.difference(now.slip, [s.slip for s in x.base], month=x.target, exit_day=x.day,
                             ids=[s.id for s in x.base])
    qst = now.slip.get("qst") is not None or any(s.slip.get("qst") is not None for s in x.base)
    out.halts = pl.halts(out.slip, qst=qst, death=x.by == "death")
    if not out.halts and Decimal(out.slip["payout"]) > 0:
        out.halts = now.halts               # Lohnkonto, Anschrift
    out.checksum = pr.checksum(out.slip) if not out.halts else None
    return out


def _changed(pm: payroll.PersonMonth) -> bool:
    """Weicht der Nachlauf in einem Betrag von dem ab, was freigegeben ist? Ein anderer Text zählt nicht."""
    then = pl.amounts(pm.released.slip) if pm.released is not None else {}
    return pm.slip is None or pl.amounts(pm.slip) != then


def open_in(db: Session, person: UserProfile, year: int) -> bool:
    """►► **Ist für diese Person und dieses Jahr etwas nachzurechnen?** ◄◄ Der Lohnausweis wartet darauf, die Aufgabe
    «Nachlauf freigeben» steht an der Person. Eine Schlussabrechnung ohne Auszahlung steht in keiner Datei: weicht sie ab,
    wird sie neu freigegeben – auch das hält den Lohnausweis auf."""
    x = exit_of(db, person)
    if x is None or x.day.year != year or not x.base:
        return False
    if x.closed:
        return _changed(reckon(db, x))
    now = payroll.compute(db, person, x.company, x.month)
    own = next(s for s in x.base if s.month == x.month and s.kind != LATE)
    return now.slip is None or pl.amounts(now.slip) != pl.amounts(own.slip)


def current(db: Session, person: UserProfile, company: int, month: date) -> Optional[payroll.PersonMonth]:
    """►► **Der Nachlauf der Person in diesem Monat** – der offene, oder ``None``: nichts zu tun. ◄◄"""
    x = exit_of(db, person)
    if x is None or not x.closed or x.company != company or x.target != month:
        return None
    pm = reckon(db, x)
    return pm if x.open is not None or _changed(pm) else None


def with_notice(db: Session) -> set[int]:
    """Wer eine Kündigung hat – auch wer nach dem Austritt nicht mehr Personal ist."""
    return {o for (o,) in db.query(StaffFact.person_object_id).filter(
        StaffFact.kind == "notice").distinct().all()}


def rows(db: Session, company: int, month: date) -> list[payroll.PersonMonth]:
    """►► **Die Nachläufe im Lauf eines Monats** – die abgeschlossenen, wie sie sind, dann der offene je Person. ◄◄"""
    done = [s for s in pay_slips.slips(db, company=company, month=month) if s.kind == LATE]
    out = []
    for oid in sorted(with_notice(db) | {s.person_object_id for s in done}):
        person = people.by_object_id(db, oid)
        if person is None:
            continue
        pm = current(db, person, company, month)
        now = pm.released if pm is not None else None
        out += [frozen(person, s) for s in done if s.person_object_id == oid and s is not now]
        if pm is not None:
            out.append(pm)
    return out


def frozen(person: Optional[UserProfile], s: WageSlip) -> payroll.PersonMonth:
    """Eine Abrechnung, wie sie freigegeben ist – sie ändert sich nicht mehr."""
    return payroll.PersonMonth(person, slip=s.slip, checksum=s.checksum, released=s, late=s.kind == LATE, closed=True)


def again(db: Session, s: WageSlip) -> payroll.PersonMonth:
    """Ein freigegebener Nachlauf, wie er heute wäre – für die Zahlungsdatei (409 ``stale``, wenn er sich änderte)."""
    person = people.by_object_id(db, s.person_object_id)
    x = exit_of(db, person)
    if x is None or x.open is None or x.open.id != s.id:
        return frozen(person, s)            # nach einem Wiedereintritt: bezahlt wird, was freigegeben ist
    return reckon(db, x)


def part_of(db: Session, person: int, slip: dict, replaced: Optional[WageSlip]) -> str:
    """Der Teil des Papiers im Feld ``pay.slip`` – der n-te Nachlauf des Monats, neben der Abrechnung des Monats."""
    month = date.fromisoformat(slip["month"])
    before = [s for s in pay_slips.slips(db, person=person, month=month)
              if s.kind == LATE and (replaced is None or s.id != replaced.id)]
    return f"{payroll.slip_part(month)}-late-{len(before) + 1}"


# ─── Zeilen von Hand und Quittungen nach dem Austritt ───────────────────────────────────────

def line_month(db: Session, person: UserProfile) -> Optional[tuple[date, Exit]]:
    """►► **Wohin nach dem Austritt eine Zeile gehört**: in den Nachlauf, solange die Schlussabrechnung noch in keiner Datei
    steht in sie. ◄◄ ``None``: die Person ist angestellt – es gelten die gewöhnlichen Monate."""
    x = exit_of(db, person)
    if x is None or (not x.closed and clock.today() <= x.day):
        return None
    return (x.target if x.closed else x.month), x


def assert_line(db: Session, person: UserProfile, month: date) -> bool:
    """►► **Gehört die Zeile in diesen Monat?** ◄◄ ``True``: sie gehört in den Nachlauf (der Monat darf dann schon bezahlt
    sein); ``False``: es gilt die gewöhnliche Regel; sonst abgewiesen mit dem richtigen Monat."""
    found = line_month(db, person)
    if found is None or month < found[1].month:
        return False
    target, x = found
    if x.closed and x.by == "death":
        raise Conflict(pl.halts({}, qst=False, death=True)[0], code="halt")
    if month != target:
        paper = "den Nachlauf" if x.closed else "die Schlussabrechnung"
        raise Invalid(f"«{person.display_name}» ist am {clock.day(x.day)} ausgetreten – die Zeile gehört in {paper}: "
                      f"{clock.MONTHS[target.month - 1]} {target.year}.", field="month")
    return x.closed


def may_void(db: Session, person: UserProfile, month: date) -> bool:
    """Lässt sich eine Zeile des Austritts noch zurücknehmen, obwohl ihr Monat bezahlt ist? – der Nachlauf gleicht aus."""
    found = line_month(db, person)
    return found is not None and found[1].closed and month >= found[1].month
