"""►►► **Zeiterfassung in Betrieb: wo Zeit und Lohn sich berühren** (Änderungsakte U63 bis U66). ◄◄◄

Der Unfall in zwei Absenzen, Sonntag und Feiertag im Lohn, die geplante Kompensation am Austritt, die Zahlungsdatei,
wenn eine Abrechnung anhält, die Sperre der Person und wer für wen stempelt. Die Regeln der Zeiterfassung selbst
prüft ``test_timekeeping``.
"""

from datetime import date
from decimal import Decimal

import pytest

from app.core import locks
from app.domain.errors import Conflict, Forbidden, NotFound, Rejected
from app.models import Holiday
from app.schemas.timekeeping import EntryIn
from app.services import (composing, employment, history, payroll, payroll_final, payroll_time, time_book,
                          time_entries)
from app.schemas.timekeeping import ContractIn
from tests.factories import new_person
from tests.test_lohn_d2a import JAN, _contract, _facts, _home, _release, clock, office  # noqa: F401 – die Fixtures
from tests.test_lohn_d2b import FEB, _entry, _one, at


def _two_part_accident(db, anna, second: date):
    """Montag bis Freitag ganz weg, danach ab ``second`` noch halb (4:15 von 8:30)."""
    _entry(db, anna, anna, kind="absence", art="unfall", day=date(2027, 1, 11), until=date(2027, 1, 15),
           event_day=date(2027, 1, 11))
    _entry(db, anna, anna, kind="absence", art="unfall", day=second, until=date(2027, 1, 29),
           event_day=date(2027, 1, 11), minutes=250)
    return time_book.absences(time_book.load(db, anna))


def test_an_accident_that_continues_at_half_time_is_one_case(db, office, clock):  # noqa: F811
    """Soll: 100 % bis Freitag, 50 % ab Montag, derselbe Unfalltag → EIN Fall: eine Suva-Meldung, kein Rückfall
    im Lohn. Bug-Form: die zweite Absenz begann 7 Tage nach dem Unfall und hielt die Abrechnung an, und die Aufgabe
    «Unfall melden» stand doppelt da."""
    company, admin, anna = office
    clock["t"] = at(2027, 1, 18)
    _two_part_accident(db, anna, date(2027, 1, 20))          # 18. und 19.1. wurde gearbeitet
    b = time_book.load(db, anna)
    late = time_book.absences(b)[-1]
    assert time_book.case_of(b, late) is late, "Arbeit dazwischen: ein Rückfall, ein neuer Fall"
    time_entries.record(db, anna, anna, EntryIn(kind="void", replaces_id=late.id))
    _entry(db, anna, anna, kind="absence", art="unfall", day=date(2027, 1, 18), until=date(2027, 1, 29),
           event_day=date(2027, 1, 11), minutes=250)
    b = time_book.load(db, anna)
    first, second = sorted(time_book.absences(b), key=lambda a: a.day)
    assert time_book.case_of(b, second) is first
    clock["t"] = at(2027, 2, 9)
    pm = _one(db, admin, company, FEB)
    assert not pm.halts, pm.halts
    assert len([r for r in payroll_time.registrations_open(db, anna) if "suva" in str(r)]) == 1


def test_a_relapse_after_work_still_halts(db, office, clock):  # noqa: F811
    """Gegenprobe: zwischen den Absenzen wurde gearbeitet, mehr als 7 Tage nach dem Unfall → Rückfall, hält an."""
    company, admin, anna = office
    clock["t"] = at(2027, 1, 18)
    _two_part_accident(db, anna, date(2027, 1, 20))
    clock["t"] = at(2027, 2, 9)
    assert any("Rückfall" in h for h in _one(db, admin, company, FEB).halts)


def test_sunday_and_holiday_work_is_named_in_the_slip_without_an_amount(db, office, clock):  # noqa: F811
    """Soll: gestempelt am Sonntag 17.1. (3 h), am Feiertag Fr 22.1. (8 h) und Mo 25.1. 22–24 Uhr (1 h Nacht) →
    ein Satz in der Abrechnung Februar, kein Betrag. Ohne solche Arbeit kein Satz. Bug-Form: niemand sah es."""
    company, admin, anna = office
    db.add(Holiday(company_object_id=company.object_id, day=date(2027, 1, 22), name="Betriebsfeiertag"))
    db.flush()

    def day(d, a, b):
        _entry(db, anna, anna, kind="in", day=d, time=a)
        _entry(db, anna, anna, kind="out", day=d, time=b)
    clock["t"] = at(2027, 1, 26)
    day(date(2027, 1, 25), "07:00", "11:00")
    clock["t"] = at(2027, 2, 9)
    before = _one(db, admin, company, FEB)
    assert not any("Zuschlag" in w for w in before.slip["warnings"])
    clock["t"] = at(2027, 1, 23)
    day(date(2027, 1, 17), "09:00", "12:00")
    day(date(2027, 1, 22), "08:00", "16:00")
    clock["t"] = at(2027, 1, 26)
    day(date(2027, 1, 25), "22:00", "23:59")
    clock["t"] = at(2027, 2, 9)
    after = _one(db, admin, company, FEB)
    [said] = [w for w in after.slip["warnings"] if "Zuschlag" in w]
    assert "Sonntag 17.1. 3:00 h (50 %)" in said and "Feiertag 22.1. 8:00 h (50 %)" in said
    assert "Nacht 25.1. 0:59 h (25 %)" in said
    assert after.slip["earnings"] == before.slip["earnings"]


def test_planned_compensation_lowers_the_balance_at_the_exit(db, office, clock):  # noqa: F811
    """Soll: +20:00 h, danach ein Tag Kompensation vor dem Austritt → am Austritt bleibt der Rest. Bug-Form:
    die Vorschau zahlte die 20 h aus, und der freie Tag kam obendrauf."""
    company, admin, anna = office
    clock["t"] = at(2027, 1, 4)
    _entry(db, admin, anna, kind="booking", art="transfer", day=date(2027, 1, 4), minutes=20 * 60, note="Übertrag")
    before, _ = payroll_final.closing(time_book.load(db, anna), date(2027, 1, 29))
    _entry(db, anna, anna, kind="absence", art="kompensation", day=date(2027, 1, 11))
    b = time_book.load(db, anna)
    day = time_book.soll(b, date(2027, 1, 11))
    assert day > 0 and payroll_final.closing(b, date(2027, 1, 29))[0] == before - day
    assert payroll_final.closing(b, date(2027, 1, 8))[0] == before, "der freie Tag liegt nach dem Austritt"


def test_no_payment_file_while_a_released_slip_halts(db, office, clock):  # noqa: F811
    """Soll: freigegeben, danach kommt etwas, das den Lohn anhält (Mutterschaft im Januar) → keine Datei, 409
    ``halt`` mit dem Grund. Bug-Form: ohne Prüfsumme galt die Abrechnung als unverändert und wurde bezahlt."""
    company, admin, anna = office
    clock["t"] = at(2027, 2, 9)
    _release(db, admin, company, JAN)
    payroll.make_file(db, admin, company.object_id, JAN)
    _release(db, admin, company, FEB)
    _entry(db, admin, anna, kind="absence", art="mutter", day=date(2027, 1, 18), until=date(2027, 1, 29))
    with pytest.raises(Conflict, match="Mutterschaft") as e:
        payroll.make_file(db, admin, company.object_id, FEB)
    assert e.value.code == "halt" and anna.display_name in e.value.detail


def test_a_halted_slip_never_blocks_the_others(db, office, clock):  # noqa: F811
    """Soll: Annas freigegebene Abrechnung hält inzwischen an → die Datei zahlt die zweite Person, Anna nicht. Bug-Form:
    409 für alle, und weil sich eine Mutterschaft nicht freigeben lässt, bekam niemand mehr Lohn."""
    company, admin, anna = office
    ben = new_person(db, "employee", company=company.object_id, date_of_birth=date(1988, 3, 2))
    _facts(db, admin, ben)
    _home(db, ben)
    _contract(db, admin, ben, company)
    clock["t"] = at(2027, 2, 9)
    _release(db, admin, company, JAN)
    payroll.make_file(db, admin, company.object_id, JAN)
    _release(db, admin, company, FEB)
    _entry(db, admin, anna, kind="absence", art="mutter", day=date(2027, 1, 18), until=date(2027, 1, 29))
    todo = payroll.pending(db, company, FEB)
    assert [s.person_object_id for s in todo.slips] == [ben.object_id]
    payroll.make_file(db, admin, company.object_id, FEB)
    with pytest.raises(Conflict, match="Mutterschaft"):
        payroll.make_file(db, admin, company.object_id, FEB)


def test_release_and_file_hold_every_person_after_the_payroll_lock(db, office, clock, monkeypatch):  # noqa: F811
    """Soll: erst die Sperre des Lohns, dann jede Person (dieselbe Reihenfolge wie ``pay_slips.lock_lines``) –
    sonst käme eine Absenz zwischen Prüfung und Zahlung. Bug-Form: nur der Lohn war gesperrt."""
    company, admin, anna = office
    clock["t"] = at(2027, 2, 9)
    held: list = []
    xact, person = locks.xact, locks.person
    monkeypatch.setattr(locks, "xact", lambda db, space, *a: (held.append(space), xact(db, space, *a))[1])
    monkeypatch.setattr(locks, "person", lambda db, pid: (held.append(pid), person(db, pid))[1])
    _release(db, admin, company, JAN)
    assert anna.id in held and held.index(locks.PAYROLL) < held.index(anna.id)
    held.clear()
    payroll.make_file(db, admin, company.object_id, JAN)
    assert anna.id in held and held.index(locks.PAYROLL) < held.index(anna.id)


def test_an_entry_locks_the_person_before_it_reads(db, office, monkeypatch):  # noqa: F811
    """Soll: gesperrt, dann gelesen – sonst prüfen zwei gleichzeitige Einträge denselben alten Stand."""
    _, _, anna = office
    order: list[str] = []
    person, load = locks.person, time_entries.load
    monkeypatch.setattr(locks, "person", lambda *a: (order.append("lock"), person(*a))[1])
    monkeypatch.setattr(time_entries, "load", lambda *a, **k: (order.append("read"), load(*a, **k))[1])
    time_entries.record(db, anna, anna, EntryIn(kind="absence", art="ferien", day=date(2027, 1, 18)))
    time_entries.swipe(db, anna, anna, "in", "key-order-01")
    assert order[:2] == ["lock", "read"] and order.count("lock") == order.count("read") == 2


def test_nobody_stamps_or_reads_for_a_stranger(db, office):  # noqa: F811
    company, _, anna = office
    ben = new_person(db, "employee", company=company.object_id)
    with pytest.raises(Forbidden):
        time_entries.swipe(db, ben, anna, "in", "key-ben-0001")
    assert not time_book.load(db, anna).live


def test_a_second_void_says_that_it_is_gone(db, office):  # noqa: F811
    """Bug-Form: die zweite Rücknahme (zwei Fenster) gab ein Tupel zurück statt einer Abweisung – Fehler 500."""
    _, _, anna = office
    [a] = time_entries.record(db, anna, anna, EntryIn(kind="absence", art="ferien", day=date(2027, 1, 18)))
    void = EntryIn(kind="void", replaces_id=a.id)
    time_entries.record(db, anna, anna, void)
    with pytest.raises(NotFound, match="gibt es nicht"):
        time_entries.record(db, anna, anna, void)


def test_no_compensation_reaches_into_a_time_without_an_account(db, office):  # noqa: F811
    """Soll: jeder Arbeitstag der Spanne braucht ein Stundenkonto, auch beim Verlängern. Bug-Form: nur der erste Tag."""
    _, admin, anna = office
    [c] = time_book.load(db, anna).contracts
    employment.add_contract(db, admin, anna, ContractIn(
        valid_from=date(2027, 2, 1), weekly_minutes=c.weekly_minutes, workdays=[0, 1, 2, 3, 4],
        monthly_wage=Decimal("6700.00"), function="Betriebsleitung", overtime_included=True))
    free = {"kind": "absence", "art": "kompensation", "day": date(2027, 1, 28)}
    with pytest.raises(Rejected, match="kein Stundenkonto"):
        time_entries.record(db, anna, anna, EntryIn(**free, until=date(2027, 2, 2)))
    [ok] = time_entries.record(db, anna, anna, EntryIn(**free, until=date(2027, 1, 29)))
    with pytest.raises(Rejected, match="kein Stundenkonto"):
        time_entries.record(db, anna, anna, EntryIn(kind="absence", replaces_id=ok.id, until=date(2027, 2, 1)))


def test_an_absence_lasts_at_most_a_year(db, office):  # noqa: F811
    _, _, anna = office
    with pytest.raises(Rejected, match="höchstens ein Jahr"):
        time_entries.record(db, anna, anna, EntryIn(kind="absence", art="krank", day=date(2027, 1, 18),
                                                    until=date(2028, 1, 20)))


def test_stamps_are_not_in_the_history_absences_are(db, office):  # noqa: F811
    """Soll: vier Stempel am Tag schieben die Nachrichten nicht weg; Absenzen und Buchungen bleiben im Verlauf."""
    _, _, anna = office
    time_entries.swipe(db, anna, anna, "in", "key-hist-01")
    time_entries.record(db, anna, anna, EntryIn(kind="absence", art="ferien", day=date(2027, 1, 18)))
    rows = [r for e in history.page(db, anna.object_id, anna, limit=50).entries if e.change for r in e.change.rows
            if r.table == "time_entries"]
    kinds = [c.new for r in rows for c in r.changes if c.field == "kind"]
    assert kinds == ["absence"]


def test_the_contract_facts_say_who_gets_no_overtime(db, office, clock):  # noqa: F811
    """Soll (U64): die KI liest «Höhere leitende Tätigkeit: ja» nur, wenn es am Vertrag steht – davon hängt Ziffer 13 ab."""
    company, admin, anna = office
    [c] = time_book.load(db, anna).contracts
    assert "Höhere leitende Tätigkeit: nein" in composing.employment_facts(db, admin, c.id)
    new = employment.add_contract(db, admin, anna, ContractIn(
        valid_from=FEB, weekly_minutes=c.weekly_minutes, workdays=[0, 1, 2, 3, 4], monthly_wage=Decimal("6700.00"),
        function="Betriebsleitung", overtime_included=True))
    assert "Höhere leitende Tätigkeit: ja" in composing.employment_facts(db, admin, new.id)
