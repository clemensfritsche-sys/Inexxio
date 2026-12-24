"""►►► **Die Abrechnungen lesen** – welche gelten, welche in einer Zahlungsdatei stehen, die Zeilen von
Hand. ◄◄◄

Die untere Schicht des Lohns: nur Lesen und die eine Frage «steht der Monat schon in einer Datei?»
(``filed_months`` · ``not_filed``; was sich nicht mehr ändert: ``settled``). Die Zeiterfassung liest sie (eine Auszahlung, deren Monat
bezahlt ist, nimmt man nicht mehr zurück, ``time_book.Book.filed``; Absenzen, Verträge und Feiertage
schliesst der bezahlte Lohn, ``Book.paid``), ohne den Lohnlauf zu importieren.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from ..core import clock, locks, reading
from ..domain.errors import Conflict
from ..models import Holiday, Log, PayLine, StaffFact, UserProfile, WageSlip


#: Der Nachlauf nach dem Austritt (``services/payroll_late``): er zählt zu den Summen des Jahres, schliesst aber keinen
#: Monat – weder die Zeit noch die Reihenfolge der Freigaben hängen an ihm.
LATE = "late"


def slips(db: Session, *, company: Optional[int] = None, person: Optional[int] = None,
          month: Optional[date] = None, year: Optional[int] = None) -> list[WageSlip]:
    """►► **Die gültigen Abrechnungen** – keine ersetzte (``replaces_id``). ◄◄ Im Lesedurchgang
    (``core/reading``) je Frage einmal."""
    return reading.cached(("slips", company, person, month, year),
                          lambda: _living(db, _standing(db, company, person, month, year)))


def _living(db: Session, rows: list[WageSlip]) -> list[WageSlip]:
    """►►► **Ohne die Abrechnungen von Monaten nach dem Austritt**, die noch in keiner Zahlungsdatei stehen. ◄◄◄ Wird ein
    Austritt erst erfasst, wenn spätere Monate schon freigegeben sind, gibt es für sie keinen Lohn mehr: sie werden nie
    bezahlt und zählen nirgends. Gelesen, nicht gelöscht – fällt die Kündigung weg, gelten sie wieder. Was schon in einer
    Datei steht, bleibt und wird im Nachlauf verrechnet."""
    left = noticed(db)
    after = [r for r in rows if r.kind != LATE and r.person_object_id in left]
    filed = _filed_ids(db, after) if after else set()
    after = [r for r in after if r.id not in filed]
    if not after:
        return rows
    from . import people, time_book
    gone = {r.id for r in after if (who := people.by_object_id(db, r.person_object_id)) is not None
            and time_book.ended(db, who, r.month)}
    return [r for r in rows if r.id not in gone]


def noticed(db: Session) -> set[int]:
    """Wer eine Kündigung hat – auch wer nicht mehr Personal ist."""
    return reading.cached(("noticed",), lambda: {o for (o,) in db.query(StaffFact.person_object_id).filter(
        StaffFact.kind == "notice").distinct().all()})


def firms_of(db: Session, person: int) -> dict[date, int]:
    """Monat → die Gesellschaft, die ihn abrechnete."""
    return {s.month: s.company_object_id for s in _standing(db, None, person, None, None) if s.kind != LATE}


def _standing(db: Session, company: Optional[int], person: Optional[int], month: Optional[date],
           year: Optional[int]) -> list[WageSlip]:
    q = db.query(WageSlip)
    if company is not None:
        q = q.filter(WageSlip.company_object_id == company)
    if person is not None:
        q = q.filter(WageSlip.person_object_id == person)
    if month is not None:
        q = q.filter(WageSlip.month == month)
    if year is not None:
        q = q.filter(WageSlip.month >= date(year, 1, 1), WageSlip.month <= date(year, 12, 1))
    rows = q.order_by(WageSlip.month, WageSlip.id).all()
    gone = {r.replaces_id for r in db.query(WageSlip.replaces_id).filter(
        WageSlip.replaces_id.in_([r.id for r in rows])).all()} if rows else set()
    return [r for r in rows if r.id not in gone]


def hand_lines(db: Session, person: int, month: date, until: Optional[date] = None) -> list[PayLine]:
    """Die Zeilen von Hand des Monats (oder bis und mit ``until``), die gelten (nicht zurückgenommen, keine Rücknahme)."""
    rows = (db.query(PayLine).filter(PayLine.person_object_id == person, PayLine.month >= month,
                                     PayLine.month <= (until or month)).order_by(PayLine.id).all())
    voided = {r.voids_id for r in rows if r.voids_id}
    return [r for r in rows if r.voids_id is None and r.id not in voided]


def used_lines(db: Session, s: WageSlip) -> set[int]:
    """►►► **Welche Zeilen von Hand in dieser Abrechnung stehen** – in ihr eingefroren (``slip["lines"]``). ◄◄◄ Eine
    ältere nennt sie nicht: es sind die ihres Monats (nach dem Austritt auch die späteren), die es bei der Freigabe
    schon gab."""
    if "lines" in s.slip:
        return {int(i) for i in s.slip["lines"]}
    q = db.query(PayLine.id).filter(PayLine.person_object_id == s.person_object_id, PayLine.voids_id.is_(None),
                                    PayLine.created_at <= s.created_at)
    if s.kind == "regular":
        q = q.filter(PayLine.month == s.month)
    else:
        q = q.filter(PayLine.month >= date.fromisoformat(s.slip["from"]).replace(day=1))
    return {i for (i,) in q.all()}


def open_lines(db: Session, person: int, since: date, until: date, own: list[WageSlip]) -> list[PayLine]:
    """►►► **Die Zeilen von Hand für eine Abrechnung** – die der Monate ``since`` bis ``until``, die noch in keiner anderen
    gültigen stehen. ◄◄◄ Jede Zeile wird genau einmal abgerechnet. ``own``: die Abrechnungen, die gerade neu gerechnet
    werden – was in ihnen steht, bleibt dabei."""
    mine = {s.id for s in own}
    keep = {i for s in own for i in used_lines(db, s)}
    gone = {i for s in slips(db, person=person) if s.id not in mine for i in used_lines(db, s)}
    return [x for x in hand_lines(db, person, date.min, date.max)
            if x.id in keep or (since <= x.month <= until and x.id not in gone)]


def holder(db: Session, line: PayLine) -> Optional[WageSlip]:
    """Die gültige Abrechnung, in der diese Zeile steht – ``None``: noch in keiner."""
    return next((s for s in slips(db, person=line.person_object_id) if line.id in used_lines(db, s)), None)


def lines_with_voids(db: Session, person: int) -> list[tuple[PayLine, Optional[PayLine]]]:
    """►► **Jede Zeile von Hand einer Person mit ihrer Rücknahme** – (Zeile, Gegenzeile oder
    ``None``). ◄◄ Was gilt, sagt ``hand_lines``; hier bleibt eine zurückgenommene Zeile sichtbar,
    mit dem Grund der Rücknahme (append-only: nichts verschwindet)."""
    rows = (db.query(PayLine).filter(PayLine.person_object_id == person)
            .order_by(PayLine.month, PayLine.id).all())
    voids = {r.voids_id: r for r in rows if r.voids_id}
    return [(r, voids.get(r.id)) for r in rows if r.voids_id is None]


def events(db: Session, company: int, name: str, month: Optional[date] = None) -> list[Log]:
    """Die Ereignisse ``pay.*`` einer Gesellschaft (je Monat) – im Lesedurchgang eine Abfrage für alle Monate."""
    if month is not None and reading.active():
        return [e for e in events(db, company, name) if e.payload.get("month") == f"{month:%Y-%m}"]
    return reading.cached(("events", company, name, month),
                          lambda: _events(db, company, name, month))


def _events(db: Session, company: int, name: str, month: Optional[date]) -> list[Log]:
    q = db.query(Log).filter(Log.event == name, Log.object_id == company)
    if month is not None:
        q = q.filter(Log.payload["month"].astext == f"{month:%Y-%m}")
    return q.order_by(Log.id).all()


def filed_slips(db: Session, company: int, month: date) -> set[int]:
    """Die Abrechnungen, die in einer Zahlungsdatei stehen – sie gibt man nicht neu frei."""
    return {int(i) for e in events(db, company, "pay.file", month) for i in e.payload["slips"]}


def is_filed(db: Session, s: WageSlip) -> bool:
    return s.id in filed_slips(db, s.company_object_id, s.month)


def _filed_ids(db: Session, valid: list[WageSlip]) -> set[int]:
    return {int(i) for e in db.query(Log).filter(
        Log.event == "pay.file", Log.object_id.in_({s.company_object_id for s in valid}))
        for i in e.payload["slips"]}                   # EINE Abfrage, nicht je Monat


def settled(db: Session, *, person: Optional[int] = None, company: Optional[int] = None
            ) -> list[tuple[date, str]]:
    """►►► **Die Abrechnungen, die sich nicht mehr ändern** – (Monat, Art) einer Person oder einer
    Gesellschaft. ◄◄◄ Eine Abrechnung ändert sich nicht mehr, sobald sie in einer Zahlungsdatei steht
    oder die Person für einen späteren Monat schon freigegeben ist (Neu-Freigeben wiese dann ab, 409
    ``later`` – sie bliebe sonst «veraltet» und keine Datei ginge mehr). Daraus schliesst die
    Zeiterfassung Absenzen, Verträge und Feiertage (``timekeeping.paid_until``)."""
    valid = [s for s in slips(db, person=person, company=company) if s.kind != LATE]
    if not valid:
        return []
    filed = _filed_ids(db, valid)
    last: dict[int, date] = {}
    for s in valid:
        last[s.person_object_id] = max(last.get(s.person_object_id, s.month), s.month)
    return [(s.month, s.kind) for s in valid
            if s.id in filed or s.month < last[s.person_object_id]]


def filed_months(db: Session, person: int) -> set[date]:
    """►► **Die Monate einer Person, deren Abrechnung in einer Zahlungsdatei steht.** ◄◄"""
    valid = [s for s in slips(db, person=person) if s.kind != LATE]
    filed = _filed_ids(db, valid) if valid else set()
    return {s.month for s in valid if s.id in filed}


def later_released(db: Session, person: int, company: int, month: date) -> Optional[date]:
    """►► **Der erste spätere Monat, der bei dieser Gesellschaft schon freigegeben ist** – dann ändert sich
    ``month`` nicht mehr (Neu-Freigeben ginge an dessen Jahressummen vorbei). ◄◄"""
    return min((s.month for s in slips(db, company=company, person=person) if s.month > month and s.kind != LATE),
               default=None)


def closed(db: Session, s: WageSlip) -> bool:
    """►► **Ändert sich diese Abrechnung nicht mehr?** – sie steht in einer Zahlungsdatei, oder ein späterer
    Monat der Person ist freigegeben. ◄◄ Bezahlt wird sie so, wie sie freigegeben ist. Ein Nachlauf ohne Auszahlung ist
    mit der Freigabe erledigt."""
    if s.kind == LATE:
        return Decimal(s.slip["payout"]) <= 0 or is_filed(db, s)
    return (is_filed(db, s)
            or later_released(db, s.person_object_id, s.company_object_id, s.month) is not None)


def paid_slips(db: Session, company: int, month: date) -> set[int]:
    """Die Abrechnungen einer Datei, die als bezahlt gemeldet ist."""
    files = {e.payload["msg_id"]: e.payload["slips"] for e in events(db, company, "pay.file", month)}
    return {int(i) for e in events(db, company, "pay.paid", month)
            for i in files.get(e.payload["msg_id"], [])}


def holidays_of(db: Session, company: int, year: int) -> set[date]:
    return reading.cached(("holidays", company, year), lambda: {h.day for h in db.query(Holiday).filter(
        Holiday.company_object_id == company, Holiday.is_active.is_(True),
        Holiday.day >= date(year, 1, 1), Holiday.day <= date(year, 12, 31)).all()})


def lock_lines(db: Session, person: UserProfile, company: Optional[int]) -> None:
    """►► **Eine Zeile von Hand ändert die Rechnung** – sie läuft unter ``locks.PAYROLL`` der
    Gesellschaft der Person (``company``) und jeder, bei der sie schon abgerechnet ist (wie Freigeben
    und Zahlungsdatei), und unter der Sperre der Person (``locks.person``, auch ohne Vertrag:
    Spesen einer Person ohne Lohn). ◄◄"""
    firms = {c for (c,) in db.query(WageSlip.company_object_id).filter(
        WageSlip.person_object_id == person.object_id).distinct().all()}
    if company is not None:
        firms.add(company)
    for c in sorted(firms):
        locks.xact(db, locks.PAYROLL, c)
    locks.person(db, person.id)


def not_filed(db: Session, person: UserProfile, month: date) -> None:
    """Weist ab, wenn sich die Abrechnung des Monats der Person nicht mehr ändert (``closed``) – eine
    Zeile von Hand gehört dann in einen späteren Monat; hier würde sie nie ausbezahlt. Ein Nachlauf schliesst keinen
    Monat."""
    for s in slips(db, person=person.object_id, month=month):
        if s.kind != LATE:
            assert_open(db, s)


def assert_open(db: Session, s: WageSlip) -> None:
    """Weist ab, wenn sich diese Abrechnung nicht mehr ändert (``closed``)."""
    word = f"{clock.MONTHS[s.month.month - 1]} {s.month.year}"
    if is_filed(db, s) or (s.kind == LATE and closed(db, s)):
        raise Conflict(f"{word} steht schon in einer Zahlungsdatei – die Zeile gehört in einen "
                       f"späteren Monat.", code="filed", field="month")
    after = later_released(db, s.person_object_id, s.company_object_id, s.month) if s.kind != LATE else None
    if after is not None:
        raise Conflict(f"{word} ist abgeschlossen: {clock.MONTHS[after.month - 1]} {after.year} ist schon "
                       f"freigegeben – die Zeile gehört in einen späteren Monat.", code="later", field="month")
