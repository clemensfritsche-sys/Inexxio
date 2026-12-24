"""►►► **Der Nachlauf – was nach dem Austritt noch dazukommt** (Soll ``tests/payroll_cases/d3_soll.md`` §1.10). ◄◄◄

Kommt nach dem Austritt etwas dazu – ein Bonus, eine vergessene Buchung, eine Quittung –, ändert sich die
Schlussabrechnung. Steht sie schon in einer Zahlungsdatei, bleibt sie, wie sie ist; gerechnet wird sie noch einmal, wie sie
heute wäre, und freigegeben wird nur der Unterschied: eine Abrechnung ``kind = late`` (``domain/payroll_late.difference``).
Dasselbe gilt, wenn der Austritt erst nach der Datei des Monats bekannt wird (fristlos, spät erfasst).

Der Lohnlauf (``services/payroll``) fragt hier, ob es einen Nachlauf gibt, und behandelt ihn sonst wie jede Abrechnung:
Vorschau, Freigabe mit Prüfsumme, Papier, Zahlungsdatei, «bezahlt».
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import payroll as pr
from ..domain import payroll_late as pl
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import Log, UserProfile, WageSlip
from . import log, pay_slips, payroll, people, time_book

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
        if self.open is not None:
            return self.open.month
        return max(self.month, min(clock.today().replace(day=1), date(self.day.year, 12, 1)))


def rejoined(book: time_book.Book, day: date) -> Optional[date]:
    """Der erste Tag einer neuen Anstellung nach dem Austritt ``day``."""
    return min((c.valid_from for c in book.contracts if c.valid_from > day), default=None)


def slips_of(db: Session, person: UserProfile, day: date, again: Optional[date]) -> list[WageSlip]:
    """►► **Was für den Austritt am ``day`` schon abgerechnet ist** ◄◄ – die Abrechnung des Austrittsmonats, spätere Monate
    (der Austritt kam erst danach) und seine Nachläufe; nichts von nach einem Wiedereintritt (``again``)."""
    month = day.replace(day=1)
    until = month if again is None else max(month, clock.prev_month(again.replace(day=1)))
    return [s for s in pay_slips.slips(db, person=person.object_id)
            if (s.slip["from"][:7] == f"{month:%Y-%m}" if s.kind == LATE
                else s.month >= month and (again is None or s.month <= until))]


def lines_since(db: Session, person: UserProfile, book: time_book.Book, month: date) -> date:
    """►► **Ab welchem Monat eine Abrechnung Zeilen von Hand mitnimmt** ◄◄ – ihr eigener; die erste nach einem
    Wiedereintritt auch die Monate seit dem Austritt: was dort steht und nie abgerechnet wurde, ginge sonst verloren.
    Der Austrittsmonat selbst zählt dazu, sobald seine Abrechnung sich nicht mehr ändert."""
    left = next((e for e in book.ends if e.replace(day=1) < month
                 and (rejoined(book, e) or date.max).replace(day=1) == month), None)
    if left is None:
        return month
    own = [s for s in pay_slips.slips(db, person=person.object_id, month=left.replace(day=1)) if s.kind != LATE]
    done = bool(own) and pay_slips.closed(db, own[-1])
    return left.replace(day=1) if done else clock.next_month(left.replace(day=1))


def exit_of(db: Session, person: UserProfile) -> Optional[Exit]:
    """►► **Der letzte Austritt der Person** – ``None`` ohne Austritt, vor der Übernahme, ohne Abrechnung im
    Austrittsmonat oder nach einem Wiedereintritt (dann gehört alles Weitere in die laufenden Monate). ◄◄ Die
    Gesellschaft ist die, die den Austrittsmonat abrechnete – auch wenn die Person heute anderswo steht."""
    book = time_book.load(db, person)
    ends = time_book.ends(db, book) if book.contracts else []
    if not ends or ends[-1].day < pr.TAKEOVER:
        return None
    day = ends[-1].day
    company = time_book.employer(book, day)
    again = rejoined(book, day)
    if company is None or (again is not None and again <= clock.today()):
        return None
    month = day.replace(day=1)
    mine = [s for s in slips_of(db, person, day, again) if s.company_object_id == company]
    own = next((s for s in mine if s.kind != LATE and s.month == month), None)
    if own is None:
        return Exit(person, company, day, ends[-1].notice.by, [], None, False)
    loose = [s for s in mine if s.kind == LATE and not pay_slips.is_filed(db, s) and Decimal(s.slip["payout"]) > 0]
    open_ = loose[-1] if loose else None
    return Exit(person, company, day, ends[-1].notice.by, [s for s in mine if s is not open_], open_,
                pay_slips.is_filed(db, own))


def reckon(db: Session, x: Exit) -> payroll.PersonMonth:
    """►►► **Der Nachlauf, wie er jetzt wäre** – oder warum er anhält. Schreibt nichts. ◄◄◄ ``slip`` steht auch da, wenn er
    anhält: der Unterschied ist bekannt, nur auszahlen lässt er sich so nicht. Kommt zu einem freigegebenen etwas dazu, das
    das ERP nie auszahlt, bleibt der freigegebene, wie er ist – übrig ist nur das Neue."""
    out = payroll.PersonMonth(x.person, late=True, released=x.open)
    now = payroll.compute(db, x.person, x.company, x.month)
    if now.slip is None:
        out.halts = now.halts
        return out
    out.slip = pl.difference(now.slip, [s.slip for s in x.base], month=x.target, exit_day=x.day,
                             ids=[s.id for s in x.base], used={i for s in x.base for i in pay_slips.used_lines(db, s)})
    qst = now.slip.get("qst") is not None or any(s.slip.get("qst") is not None for s in x.base)
    death = x.by == "death"
    if pl.out_of_reach(out.slip, qst=qst, death=death):
        if x.open is not None:
            return reckon(db, replace(x, base=[*x.base, x.open], open=None))
        out.settle = pl.digest(out.slip)
    out.halts = pl.halts(out.slip, qst=qst, death=death)
    if not out.halts and Decimal(out.slip["payout"]) > 0:
        out.halts = now.halts               # Lohnkonto, Anschrift
    out.checksum = pr.checksum(out.slip) if not out.halts else None
    return out


def _changed(pm: payroll.PersonMonth) -> bool:
    """Weicht der Nachlauf in einem Betrag von dem ab, was freigegeben ist? Ein anderer Text zählt nicht."""
    then = pl.amounts(pm.released.slip) if pm.released is not None else {}
    return pm.slip is None or pl.amounts(pm.slip) != then


def settled(db: Session, person: int, digest: str) -> bool:
    """Ist genau dieser Unterschied von Hand geregelt (Ereignis ``pay.late_settled``)?"""
    return digest in {e.payload["digest"] for e in db.query(Log).filter(
        Log.event == "pay.late_settled", Log.object_id == person)}


def _open(db: Session, pm: payroll.PersonMonth) -> bool:
    """Ist noch etwas zu tun? – ein Unterschied, der nicht von Hand geregelt ist."""
    return _changed(pm) and not (pm.settle and settled(db, pm.person.object_id, pm.settle))


def settle(db: Session, actor: UserProfile, company: int, month: date, person: UserProfile, shown: str,
           reason: str) -> None:
    """►►► **«Von Hand geregelt»** – ein Nachlauf, den das ERP nie auszahlt (Lohn mit Quellensteuer, Todesfall), ist
    ausserhalb erledigt. ◄◄◄ Ein Ereignis an der Person mit Grund und Prüfsumme, ohne Beträge; es meint
    genau diesen Unterschied – ändert er sich, ist der Nachlauf wieder offen. Abrechnungen und Jahressummen bleiben, wie sie
    sind. Nur der Admin. Was sich auszahlen oder mit einer Zeile ausgleichen lässt, geht diesen Weg nicht."""
    payroll.require_company(db, actor, company)
    reason = (reason or "").strip()
    if not reason or len(reason) > payroll.REASON_MAX:
        raise Invalid(f"Der Grund ist Pflicht (höchstens {payroll.REASON_MAX} Zeichen).", field="reason")
    pay_slips.lock_lines(db, person, company)
    pm = current(db, person, company, month)
    if pm is None:
        raise NotFound(f"Im {clock.MONTHS[month.month - 1]} {month.year} ist für «{person.display_name}» kein Nachlauf offen.")
    if pm.settle is None:
        raise Conflict(f"Der Nachlauf von «{person.display_name}» lässt sich im ERP erledigen: "
                       f"{' '.join(pm.halts) or 'freigeben und auszahlen.'}", code="open")
    if pm.settle != shown:
        raise Conflict(f"Der Nachlauf von «{person.display_name}» hat sich inzwischen geändert – bitte die Vorschau neu "
                       f"laden.", code="stale", field="digest")
    log.event(db, "pay.late_settled", person.object_id, {
        "month": f"{month:%Y-%m}", "exit": pm.slip["from"][:7], "company": company, "reason": reason, "digest": shown})


def open_in(db: Session, person: UserProfile, year: int) -> bool:
    """►► **Ist für diese Person und dieses Jahr etwas nachzurechnen?** ◄◄ Der Lohnausweis wartet darauf, die Aufgabe
    «Nachlauf freigeben» steht an der Person. Eine Schlussabrechnung ohne Auszahlung steht in keiner Datei: weicht sie ab,
    wird sie neu freigegeben – auch das hält den Lohnausweis auf."""
    x = exit_of(db, person)
    if x is None or x.day.year != year or not x.base:
        return False
    if x.closed:
        return _open(db, reckon(db, x))
    now = payroll.compute(db, person, x.company, x.month)
    own = next(s for s in x.base if s.month == x.month and s.kind != LATE)
    return now.slip is None or pl.amounts(now.slip) != pl.amounts(own.slip)


def current(db: Session, person: UserProfile, company: int, month: date) -> Optional[payroll.PersonMonth]:
    """►► **Der Nachlauf der Person in diesem Monat** – der offene, oder ``None``: nichts zu tun. ◄◄"""
    x = exit_of(db, person)
    if x is None or not x.closed or x.company != company or x.target != month:
        return None
    pm = reckon(db, x)
    return pm if pm.released is not None or _open(db, pm) else None


def rows(db: Session, company: int, month: date) -> list[payroll.PersonMonth]:
    """►► **Die Nachläufe im Lauf eines Monats** – die abgeschlossenen, wie sie sind, dann der offene je Person. ◄◄"""
    done = [s for s in pay_slips.slips(db, company=company, month=month) if s.kind == LATE]
    out = []
    for oid in sorted(pay_slips.noticed(db) | {s.person_object_id for s in done}):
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
    pm = reckon(db, x) if x is not None and x.open is not None and x.open.id == s.id else None
    # Nach einem Wiedereintritt (und wo das Neue nie ausbezahlt wird): bezahlt wird, was freigegeben ist.
    return pm if pm is not None and pm.released is not None else frozen(person, s)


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


def assert_void(db: Session, person: UserProfile, s: Optional[WageSlip]) -> None:
    """►► **Lässt sich eine Zeile von Hand noch zurücknehmen?** ◄◄ Es entscheidet die Abrechnung ``s``, in der sie steht:
    keine – ja; eine, die sich noch ändert – ja; eine des Austritts, dessen Nachlauf noch geht – ja, er gleicht aus."""
    x = exit_of(db, person)
    if s is None or (x is not None and x.closed and any(b.id == s.id for b in [*x.base, x.open] if b is not None)):
        return
    pay_slips.assert_open(db, s)
    if s.kind == LATE:
        raise Conflict(f"Die Zeile steht im freigegebenen Nachlauf {clock.MONTHS[s.month.month - 1]} {s.month.year}, und "
                       f"«{person.display_name}» ist wieder angestellt – im laufenden Monat mit einer Zeile ausgleichen.",
                       code="later", field="month")
