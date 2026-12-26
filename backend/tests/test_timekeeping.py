"""►►► **Zeiterfassung – die Regeln über den echten Dienst, gegen echtes PostgreSQL.** ◄◄◄

Jede Prüfung nennt ihr Soll vorher (docs/zeiterfassung-spezifikation.md). «Heute» ist fest:
Freitag, 23.10.2026, 12:33 in Zürich – die Zeit kommt immer vom Server
(``core/clock.utcnow``), darum genügt es, sie hier zu setzen.

**Die Vorgeschichte entsteht «damals»** (``_then``): was älter als sieben Tage ist, ändert die Person
nicht mehr. Ein Vertrag vom 1. Oktober oder ein Stempel vom
12. wird darum mit der Uhr an jenem Tag angelegt, wie im echten Betrieb.
"""

from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from decimal import Decimal

import pytest
from app.domain.errors import Rejected
from sqlalchemy import text

from app.core import clock as uhr
from app.core.clock import ZONE
from app.domain import timekeeping as tk
from app.models import Holiday, TimeEntry, UserProfile
from app.schemas.timekeeping import ContractIn, EntryIn
from app.services import people, staff_facts, tasks, time_view, employment, time_book, time_entries, time_ledger
from tests.factories import new_firm, new_person

NOW = datetime(2026, 10, 23, 12, 33, tzinfo=ZONE)
TODAY = NOW.date()


@pytest.fixture()
def clock(monkeypatch):
    state = {"now": NOW}
    monkeypatch.setattr(uhr, "utcnow", lambda: state["now"].astimezone(ZONE))
    return state


def _company(db) -> int:
    return new_firm(db, own=True).object_id


def _person(db, company, role="employee", born=date(1990, 6, 11)):
    return new_person(db, role, company=company, date_of_birth=born, phone="+41 79 000 00 00")


def _admin(db, company) -> UserProfile:
    return _person(db, company, role="admin")


@contextmanager
def _then(d: date):
    """Die Uhr auf den Abend von ``d`` – nur, wenn ``d`` heute schon abgeschlossen wäre."""
    now = uhr.utcnow
    if tk.closed(d, uhr.today()):
        uhr.utcnow = lambda: datetime.combine(d, time(23, 0), ZONE).astimezone(ZONE)
    try:
        yield
    finally:
        uhr.utcnow = now


def _contract(db, admin, p, start, hours=42, days=(0, 1, 2, 3, 4), weeks=None):
    """Ein Vertrag ab ``start`` – jeder trägt den Lohn (es gibt keinen «nur Zeit»). ``hours=0``
    heisst: die Anstellung endet am Tag davor – eine Befristung als Kündigung (Personalangabe);
    einen Austrittsvertrag gibt es nicht (Runde 15.12.2026). Nach einem Ende beginnt ein Vertrag neu."""
    with _then(start):
        if hours == 0:
            last = start - timedelta(days=1)
            agreed = time_book.load(db, p).contracts[0].valid_from           # befristet seit dem Eintritt
            staff_facts.write(db, admin, p, kind="notice", valid_from=agreed,
                              value={"by": "fixed_end", "requested_exit": last.isoformat()})
            db.flush()
            return
        book = time_book.load(db, p)
        prev = next((c for c in reversed(book.contracts) if c.valid_from < start), None)
        employment.add_contract(db, admin, p, ContractIn(
            valid_from=start, weekly_minutes=hours * 60, workdays=list(days), vacation_weeks=weeks,
            monthly_wage=Decimal("6000.00"), function="Schlosserin",
            service_from=start if time_book.starts_anew(book, prev, start) else None))


def _stamp(db, actor, p, d, hhmm, kind="in"):
    with _then(d):
        time_entries.record(db, actor, p, EntryIn(kind=kind, day=d, time=hhmm))


def _day(db, actor, p, d, pairs):
    for a, b in pairs:
        _stamp(db, actor, p, d, a, "in")
        _stamp(db, actor, p, d, b, "out")


def _view(db, actor, p, month="2026-10"):
    return time_view.view(db, actor, p, month)


def _kinds(book, empty=False):
    """Die Aufgaben der Zeiterfassung (Art) – ohne die leeren Arbeitstage, ausser gefragt (die
    meisten Tests stempeln nur einzelne Tage der Woche)."""
    return [k for k, _, _ in time_ledger.tasks(book, uhr.utcnow()) if empty or k != "empty"]


def _days(v):
    return {d.day: d for d in v.days}


@pytest.fixture()
def world(db, clock):
    co = _company(db)
    admin = _admin(db, co)
    lena = _person(db, co)
    return db, co, admin, lena


# ─── Soll, Ist, Konto ───────────────────────────────────────────────────────────────

def test_soll_is_weekly_hours_divided_by_workdays(world):
    """Soll: 25 h an Mo–Mi = 8:20 h je Tag; Do/Fr kein Arbeitstag."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1), hours=25, days=(0, 1, 2))
    days = _days(_view(db, lena, lena))
    assert days[date(2026, 10, 19)].soll == 500
    assert days[date(2026, 10, 22)].soll == 0 and not days[date(2026, 10, 22)].workday


def test_the_account_counts_whole_minutes_rounded_per_day(world, clock):
    """►► **Das Stundenkonto rechnet in ganzen Minuten, je Tag gerundet** (``tk.whole``). ◄◄ Ein
    Tagessoll, das nicht aufgeht (2501 Minuten an drei Tagen = 833.67), zählt 834; ein laufender
    Block mit Sekunden zählt ganze Minuten. Bug-Form: Konto und Tag tragen Bruchteile."""
    from app.models import TimeContract
    db, co, admin, lena = world
    odd = TimeContract(weekly_minutes=2501, workdays=0b0000111)          # Mo–Mi
    assert time_book.daily_soll(odd) == 834 and tk.whole(833.5) == 834 and tk.whole(-833.5) == -834
    _contract(db, admin, lena, date(2026, 10, 1))
    _stamp(db, lena, lena, TODAY, "07:00")
    clock["now"] = NOW + timedelta(seconds=40)                  # 5:33:40 h gearbeitet
    led = time_ledger.ledger(time_book.load(db, lena), TODAY, uhr.utcnow())
    assert led.days[TODAY].ist == 5 * 60 + 34
    assert all(isinstance(x, int) for x in (led.account, led.vacation, *led.entitled.values()))
    assert all(isinstance(d.saldo, int) and isinstance(d.ist, int) for d in led.days.values())


def test_account_is_until_yesterday_and_today_runs(world):
    """Stundenkonto = Saldo bis gestern; heute zählt erst ab morgen."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 22))
    _day(db, lena, lena, date(2026, 10, 22), [("07:00", "12:00"), ("12:30", "16:00")])
    _stamp(db, lena, lena, TODAY, "07:00")
    v = _view(db, lena, lena)
    assert v.account == 8 * 60 + 30 - 504          # gestern: 8:30 h gegen 8:24 h
    assert v.present_since == "07:00" and v.today_ist == 5 * 60 + 33


def test_holiday_has_no_soll_and_vacation_is_not_taken_on_it(world):
    """Feiertag: Soll 0 – Ferien über den Feiertag ziehen dort nichts ab."""
    db, co, admin, lena = world
    db.add(Holiday(company_object_id=co, day=date(2026, 10, 14), name="Ortsfeiertag"))
    db.flush()
    _contract(db, admin, lena, date(2026, 10, 1))
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="ferien", day=date(2026, 10, 19),
                                     until=date(2026, 10, 23)))
    led = time_ledger.ledger(time_book.load(db, lena), TODAY, uhr.utcnow())
    assert led.days[date(2026, 10, 14)].soll == 0
    used = sum(d.vacation_used for d in led.days.values())
    assert used == 5 * 504
    # Ferien über den Feiertag: nur die Arbeitstage zählen
    with _then(date(2026, 10, 12)):
        time_entries.record(db, admin, lena, EntryIn(kind="absence", art="ferien", day=date(2026, 10, 12),
                                          until=date(2026, 10, 16)))
    led = time_ledger.ledger(time_book.load(db, lena), TODAY, uhr.utcnow())
    assert led.days[date(2026, 10, 14)].vacation_used == 0


def test_sick_during_vacation_gives_the_vacation_back(world):
    """Krank in den Ferien: die neuere Absenz ersetzt an ihren Tagen die ältere."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="ferien", day=date(2026, 11, 16),
                                     until=date(2026, 11, 20)))
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="krank", day=date(2026, 11, 18),
                                     until=date(2026, 11, 19)))
    led = time_ledger.ledger(time_book.load(db, lena), date(2026, 11, 30), uhr.utcnow())
    assert [led.days[date(2026, 11, d)].vacation_used for d in range(16, 21)] == \
        [504, 504, 0, 0, 504]
    days = _days(_view(db, lena, lena, "2026-11"))
    assert days[date(2026, 11, 18)].absence.replaces.startswith("Ersetzt «Ferien")


def test_contract_change_in_the_middle_of_an_absence_counts_per_day(world):
    """Vertragswechsel mitten in den Ferien: jeder Tag mit seinem Vertrag."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    _contract(db, admin, lena, date(2026, 11, 18), hours=21, days=(0, 1, 2))
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="ferien", day=date(2026, 11, 16),
                                     until=date(2026, 11, 20)))
    led = time_ledger.ledger(time_book.load(db, lena), date(2026, 11, 30), uhr.utcnow())
    assert [round(led.days[date(2026, 11, d)].vacation_used) for d in range(16, 21)] == \
        [504, 504, 420, 0, 0]


def test_exit_freezes_the_closing_balance(world):
    """Die Anstellung endet am Austrittstag aus der Kündigung: danach kein Soll, keine Ferien; der
    Vertrag nennt den Tag und den Schlussstand (es gibt keinen 0-h-Vertrag)."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    _contract(db, admin, lena, date(2026, 10, 20), hours=0, days=())
    v = _view(db, admin, lena)
    [exit_] = v.contracts
    assert exit_.closing_day == date(2026, 10, 19) and exit_.state == "ended"
    assert exit_.closing_account == -13 * 504         # 13 Arbeitstage ohne Stempel
    assert _days(v)[date(2026, 10, 21)].soll == 0
    with pytest.raises(Rejected) as e:
        _stamp(db, lena, lena, date(2026, 10, 21), "07:00")
    assert "kein Vertrag" in e.value.detail


def test_the_whole_year_is_on_the_account_on_january_first(world, clock):
    """Jahresanspruch statt täglichem Zuwachs (Runde 15.12.2026): am Eintritt steht der Rest des
    Jahres anteilig da, am 1.1. der ganze Anspruch; was übrig ist, geht als Übertrag mit."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 12, 1), weeks=Decimal(5))
    year = 5 * 42 * 60                                               # 5 Wochen × 42 h
    clock["now"] = datetime(2026, 12, 2, 12, 0, tzinfo=ZONE)
    led = time_ledger.ledger(time_book.load(db, lena), date(2026, 12, 2), uhr.utcnow())
    assert round(led.vacation) == round(31 * year / 365)             # Dezember anteilig, ganz
    clock["now"] = datetime(2027, 1, 31, 12, 0, tzinfo=ZONE)
    led = time_ledger.ledger(time_book.load(db, lena), date(2027, 1, 31), uhr.utcnow())
    # Ganze Minuten: der Anspruch eines Jahres wird in der Summe gerundet, nicht je Tag.
    assert led.entitled[2027] == year
    assert led.carry[2027] == round(31 * year / 365)
    assert round(led.vacation) == round(year + 31 * year / 365)
    v = time_ledger.vacation_year(time_book.load(db, lena), led, date(2027, 1, 31))
    assert (round(v.entitled), round(v.free)) == (year, round(year + 31 * year / 365))


def test_a_known_exit_makes_the_year_pro_rata_and_the_closing_counts_to_a(world, clock):
    """Mit bekanntem Austritt (31.3.) steht am 1.1. nur der Anspruch bis dahin; der Schlussstand am
    Austritt ist Übertrag + Anspruch bis A − bezogen (``vacation_until``)."""
    from app.services import payroll_final
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    _contract(db, admin, lena, date(2027, 4, 1), hours=0, days=())
    year = 4 * 42 * 60
    clock["now"] = datetime(2027, 1, 5, 12, 0, tzinfo=ZONE)
    book = time_book.load(db, lena)
    led = time_ledger.ledger(book, date(2027, 1, 5), uhr.utcnow())
    assert led.entitled[2027] == round(90 * year / 365)              # 1.1.–31.3., ganze Minuten
    _, vac = payroll_final.closing(book, date(2027, 3, 31))
    assert vac == round(92 * year / 365 + 90 * year / 365)           # Okt.–Dez. + Jan.–März


def test_legal_minimum_applies_until_the_20th_birthday(world):
    """Mindestferien: bis zum 20. Geburtstag 5 Wochen – weniger weist der Vertrag ab."""
    db, co, admin, _ = world
    young = _person(db, co, born=date(2008, 3, 14))
    with pytest.raises(Rejected) as e:
        _contract(db, admin, young, date(2026, 10, 1), weeks=Decimal(4))
    assert "5 Wochen" in e.value.detail
    _contract(db, admin, young, date(2026, 10, 1))
    led = time_ledger.ledger(time_book.load(db, young), TODAY, uhr.utcnow())
    assert led.days[date(2026, 10, 5)].accrual == pytest.approx(5 * 2520 / 365)


# ─── Stempel ────────────────────────────────────────────────────────────────────────

def test_swipe_is_idempotent_and_a_direction_that_holds_writes_nothing(world, clock):
    """Derselbe Schlüssel ist derselbe Wisch; eine Richtung, die schon gilt, schreibt nichts. Eine
    Sperre von 60 s gibt es nicht mehr (Runde 15.12.2026): wer gleich wieder geht, geht."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    time_entries.swipe(db, lena, lena, "in", "key-0000001")
    time_entries.swipe(db, lena, lena, "in", "key-0000001")            # dasselbe Netzpaket
    assert [s.kind for s in time_book.load(db, lena).live if s.kind in tk.STAMPS] == ["in"]
    clock["now"] = NOW + timedelta(hours=4)
    time_entries.swipe(db, lena, lena, "out", "key-0000003")
    time_entries.swipe(db, lena, lena, "out", "key-0000004")           # zweites Gerät, schon weg
    assert [s.kind for s in time_book.load(db, lena).live if s.kind in tk.STAMPS] == ["in", "out"]


def test_a_forgotten_out_leaves_the_day_open_and_the_next_swipe_is_in(world, clock):
    """Kommen ohne Gehen: nach 14 h ist der Tag offen (Aufgabe), der Knopf zeigt Kommen."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    _stamp(db, lena, lena, date(2026, 10, 22), "07:45")
    b = time_book.load(db, lena)
    assert time_book.running(b, uhr.utcnow()) is None
    assert _kinds(b) == ["open"]
    time_entries.swipe(db, lena, lena, "in", "key-0000010")
    v = _view(db, lena, lena)
    assert v.default_day == date(2026, 10, 22)
    assert _days(v)[date(2026, 10, 22)].open
    # Nachtragen schliesst ihn
    _stamp(db, lena, lena, date(2026, 10, 22), "16:30", "out")
    assert _kinds(time_book.load(db, lena)) == []      # «Gehen» da – die fehlende Pause wird abgezogen


def test_a_workday_without_any_entry_is_a_task_until_it_closes(world):
    """Soll: ein Arbeitstag der letzten 7 Tage ganz ohne Eintrag (kein Stempel, keine Absenz)
    ist eine Aufgabe «Zeit fehlt» – Wochenende, Feiertag und Absenz nicht, ältere Tage auch
    nicht mehr (abgeschlossen, niemand könnte sie erledigen). Heute zählt noch nicht."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    empty = lambda: [d for k, d, _ in time_ledger.tasks(time_book.load(db, lena), uhr.utcnow()) if k == "empty"]
    assert empty() == [date(2026, 10, 16), date(2026, 10, 19), date(2026, 10, 20),
                       date(2026, 10, 21), date(2026, 10, 22)]
    _day(db, lena, lena, date(2026, 10, 22), [("07:00", "12:00"), ("13:00", "16:00")])
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="ferien", day=date(2026, 10, 20),
                                     until=date(2026, 10, 21)))
    db.add(Holiday(company_object_id=co, day=date(2026, 10, 19), name="Testtag"))
    db.flush()
    assert empty() == [date(2026, 10, 16)]


def test_a_missing_pause_is_deducted_never_a_task(world):
    """►► **Die Mindestpause wird abgezogen** (ArG Art. 15, Inhaber 16.12.2026: Pausen sind nicht
    bezahlt). ◄◄ Soll: 7:00–16:00 am Stück (9 h) → 30 min abgezogen, Ist 8:30, keine Aufgabe und
    kein Hinweis; mit 15 min gestempelt nur noch 15 abgezogen; mit der Stunde Mittag nichts.
    Bug-Form: die volle Präsenz zählt als Arbeit, oder «Pause fehlt» bleibt eine Aufgabe."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    d = date(2026, 10, 22)
    _day(db, lena, lena, d, [("07:00", "16:00")])
    day = lambda: time_ledger.ledger(time_book.load(db, lena), TODAY, uhr.utcnow()).days[d]
    assert _kinds(time_book.load(db, lena)) == []
    assert (day().ist, day().pause_deducted, day().hints) == (510, 30, [])
    assert _days(_view(db, lena, lena))[d].pause_deducted == 30
    time_entries.record(db, lena, lena, EntryIn(kind="pause", day=d, time="0900", until_time="0915"))
    assert (day().ist, day().pause_deducted) == (510, 15)
    time_entries.record(db, lena, lena, EntryIn(kind="pause", day=d, time="12", until_time="13"))
    assert (day().ist, day().pause_deducted) == (465, 0)


def test_the_deduction_never_pushes_work_below_its_threshold():
    """Soll (``tk.pause_deduction``): abgezogen wird nur, was die verbleibende Arbeit verlangt –
    5:40 ohne Pause → 5:30 (nicht 5:25: darunter braucht es keine Pause), 7:10 → 6:55, 9:05 mit
    30 gestempelt → 9:00, 5:30 und weniger nichts. ►► Die Stunde gilt nur, wo der Vertrag mehr als 9 h
    am Tag verlangt (ArGV 1 Art. 18 Abs. 4) ◄◄ – sonst höchstens 30 min. Bug-Form: immer die volle Mindestpause der
    gestempelten Präsenz (5:40 → 5:25); eine Stunde Abzug am einzelnen langen Tag bei 8:24 Soll."""
    long_day = lambda work, taken: tk.pause_deduction(work, taken, 600)
    assert [long_day(*x) for x in ((340, 0), (430, 0), (545, 30), (330, 0), (480, 30), (600, 0))] == \
        [10, 15, 5, 0, 0, 60]
    normal = lambda work, taken: tk.pause_deduction(work, taken, 504)
    assert [normal(545, 30), normal(600, 0), normal(600, 30), normal(430, 0)] == [0, 30, 0, 15]
    assert tk.pause_deduction(600, 0, 540) == 30, "genau 9 h Soll ist nicht mehr als 9 h"


def test_a_pause_is_one_action_in_a_closed_day(world):
    """►►► **«Pause eintragen» ist EINE Handlung** (Inhaber 16.12.2026). ◄◄◄ Soll: in einen
    geschlossenen Tag 7:30–17:00 geht die Pause 12:00–12:45 mit einem Aufruf – zwei Stempel derselben
    Anfrage, die Blöcke 7:30–12:00 und 12:45–17:00. Bug-Form: «Gehen» 12:00 allein wird abgewiesen
    (Gehen ohne Kommen) – so brauchte es drei Schritte in fester Folge."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    d = date(2026, 10, 21)
    _day(db, lena, lena, d, [("07:30", "17:00")])
    with pytest.raises(Rejected):
        time_entries.record(db, lena, lena, EntryIn(kind="out", day=d, time="12:00"))
    written = time_entries.record(db, lena, lena, EntryIn(kind="pause", day=d, time="12:00",
                                                          until_time="12:45"))
    assert [(e.kind, time_book.clock(e.at)) for e in written] == [("out", "12:00"), ("in", "12:45")]
    blocks = [(time_book.clock(b.start.at), time_book.clock(b.end.at))
              for b in time_book.pair([r for r in time_book.load(db, lena).live if r.kind in tk.STAMPS])
              if b.day == d]
    assert blocks == [("07:30", "12:00"), ("12:45", "17:00")]
    assert time_entries.preview(db, lena, lena, EntryIn(kind="pause", day=d, time="15", until_time="1530"))["problem"] is None


@pytest.mark.parametrize("start,end,field,words", [
    ("06:00", "07:00", "time", "keiner Arbeitszeit"),          # vor dem Kommen
    ("16:30", "17:30", "time", "keiner Arbeitszeit"),          # über das Gehen hinaus
    ("12:00", "12:00", "until_time", "nicht nach ihrem Beginn"),
    ("12:00", None, "until_time", "Ende der Pause"),           # Ende fehlt
    ("13:00", "13:30", "time", "keiner Arbeitszeit"),          # in der Lücke 12:00–13:30
])
def test_a_pause_outside_a_block_is_rejected_at_its_field_and_writes_nothing(world, start, end, field, words):
    """Soll: eine Pause ausserhalb eines Blocks «Kommen»–«Gehen» wird mit Feld abgewiesen und
    schreibt nichts – keine halbe Pause (nur «Gehen» ohne «Kommen»). Bug-Form: das erste Stück
    wird geschrieben, das zweite scheitert."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    d = date(2026, 10, 21)
    _day(db, lena, lena, d, [("07:30", "12:00"), ("13:30", "17:00")])
    before = db.query(TimeEntry).count()
    with pytest.raises(Rejected) as err:
        time_entries.record(db, lena, lena, EntryIn(kind="pause", day=d, time=start, until_time=end))
    assert err.value.field == field and words in err.value.detail
    assert db.query(TimeEntry).count() == before
    problem = time_entries.preview(db, lena, lena, EntryIn(kind="pause", day=d, time=start, until_time=end))
    assert problem["problem"] == err.value.detail


def test_a_pause_follows_the_rules_of_a_stamp(world, clock):
    """Soll: dieselben Regeln wie jeder Stempel – nicht in der Zukunft (Feld ``until_time``), nicht
    in einem abgeschlossenen Tag; in einen laufenden Block geht sie, solange sie vorbei ist.
    ``until_time`` gibt es nur an einer Pause (nie still übergangen)."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    _stamp(db, lena, lena, TODAY, "07:00")                                  # läuft (jetzt 12:33)
    with pytest.raises(Rejected) as err:
        time_entries.record(db, lena, lena, EntryIn(kind="pause", day=TODAY, time="12", until_time="13"))
    assert err.value.field == "until_time"
    time_entries.record(db, lena, lena, EntryIn(kind="pause", day=TODAY, time="0900", until_time="0915"))
    assert time_book.running(time_book.load(db, lena), uhr.utcnow()) is not None
    old = date(2026, 10, 12)
    _day(db, lena, lena, old, [("07:00", "17:00")])
    with pytest.raises(Rejected, match="abgeschlossen"):
        time_entries.record(db, lena, lena, EntryIn(kind="pause", day=old, time="12", until_time="13"))
    with pytest.raises(Rejected) as err:
        time_entries.record(db, lena, lena, EntryIn(kind="in", day=TODAY, time="11", until_time="12"))
    assert err.value.field == "until_time"


def test_a_closed_day_is_no_task_and_the_admin_keeps_it_until_the_pay(world):
    """Soll (U63): ein offener Tag älter als 7 Tage ist für die Person keine Aufgabe mehr (sie kann ihn nicht
    ändern). Ab dem 5. Tag sieht ihn auch der Admin – und behält ihn, bis er richtiggestellt oder abgerechnet
    ist – auch über mehrere Monate (Bug-Form: am Monatsersten verschwand der Vorvormonat). Gegenprobe: ein junger Tag geht nur an die Person."""
    from tests.factories import paid_slip
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    db.add(TimeEntry(person_object_id=lena.object_id, kind="in", day=date(2026, 10, 15),
                     at=time_book.instant(date(2026, 10, 15), 7 * 60), source="manual"))
    db.flush()
    assert date(2026, 10, 15) not in [d for _, d, _ in time_ledger.tasks(time_book.load(db, lena), uhr.utcnow())]
    keys = {x.key: x for x in tasks._own_people(db, [lena], uhr.utcnow())}
    oid = lena.object_id
    assert keys[f"time:{oid}:empty:2026-10-16"].only == oid
    assert keys[f"time-admin:{oid}:empty:2026-10-16"].rule == "admin"      # 7 Tage alt
    assert f"time-admin:{oid}:empty:2026-10-19" not in keys                 # 4 Tage alt
    assert f"time:{oid}:empty:2026-10-20" in keys
    assert f"time-admin:{oid}:open:2026-10-15" in keys and f"time:{oid}:open:2026-10-15" not in keys
    assert f"time-admin:{oid}:empty:2026-10-01" in keys                     # der erste Vertragstag
    much_later = {x.key for x in tasks._own_people(db, [lena], time_book.instant(date(2027, 1, 15), 8 * 60))}
    assert f"time-admin:{oid}:empty:2026-10-01" in much_later
    paid_slip(db, oid, co, date(2026, 11, 1))                               # Zeit Oktober ist abgerechnet
    after = {x.key for x in tasks._own_people(db, [lena], uhr.utcnow())}
    assert not [k for k in after if k.endswith("2026-10-15") or k.endswith("2026-10-01")]


def test_the_admin_sees_their_own_late_days_too(world):
    """Soll: der Admin ist auch eine Person – sein vergessener Tag bleibt SEINE Aufgabe, einmal, auch nach
    7 Tagen (er kann ihn noch nachtragen). Bug-Form: nach 7 Tagen verschwand er still."""
    db, co, admin, lena = world
    _contract(db, admin, admin, date(2026, 10, 1))
    keys = [x.key for x in tasks._own_people(db, [admin], uhr.utcnow()) if x.key.endswith("empty:2026-10-06")]
    assert keys == [f"time:{admin.object_id}:empty:2026-10-06"]


def test_the_view_opens_on_the_day_that_lacks_time(world):
    """Soll: der jüngste Tag, an dem Zeit fehlt, ist vorgewählt und orange («Zeit fehlt») – ein leerer
    Arbeitstag wie ein fehlendes «Gehen». Bug-Form: der leere Tag sah aus wie ein freier."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 19))
    for d in (19, 20, 22):
        _day(db, lena, lena, date(2026, 10, d), [("07:00", "12:00"), ("13:00", "16:00")])
    v = _view(db, lena, lena)
    assert v.default_day == date(2026, 10, 21)
    assert _days(v)[date(2026, 10, 21)].hints == ["empty"]
    assert not _days(v)[date(2026, 10, 22)].hints and not _days(v)[date(2026, 10, 24)].hints      # Samstag


# ─── Kompensation und «Überstunden abgegolten» (U64) ───────────────────────────────

def test_compensation_takes_the_hours_from_the_account(world):
    """Soll: ein Tag Kompensation bei 8:24 Soll senkt das Konto um 8:24, die Ferien bleiben; er ist keine
    Aufgabe, und die Vorschau nennt das Konto danach. Bug-Form: jede Absenz schrieb das Soll gut."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 22))
    before = _view(db, lena, lena)
    plan = EntryIn(kind="absence", art="kompensation", day=date(2026, 10, 22))
    assert time_entries.preview(db, lena, lena, plan)["account_after"] == before.account
    time_entries.record(db, lena, lena, plan)
    after = _view(db, lena, lena)
    led = time_ledger.ledger(time_book.load(db, lena), TODAY, uhr.utcnow())
    day = led.days[date(2026, 10, 22)]
    assert (day.soll, day.credit) == (504, 0) and after.account == before.account == -504
    assert after.vacation == before.vacation and _kinds(time_book.load(db, lena)) == []


def test_planned_compensation_is_not_paid_out_twice(world):
    """Soll: 10 h auf dem Konto, 8:24 am Montag als Kompensation geplant → auszahlen lassen sich höchstens
    1:36. Bug-Form: dieselbe Stunde wurde ausbezahlt und danach frei bezogen (Konto −8:24)."""
    db, co, admin, lena = world
    _contract(db, admin, lena, TODAY)
    time_entries.record(db, admin, lena, EntryIn(kind="booking", art="correction", day=TODAY, minutes=600, note="x"))
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="kompensation", day=date(2026, 10, 26)))
    pay = lambda m: EntryIn(kind="booking", art="payout", day=TODAY, minutes=-m, note="Auszahlung")
    with pytest.raises(Rejected, match="geplant") as e:
        time_entries.record(db, admin, lena, pay(97))
    assert "1:36" in e.value.detail and e.value.field == "minutes"
    time_entries.record(db, admin, lena, pay(96))


def test_with_overtime_included_no_account_runs(world):
    """Soll (U64, höhere leitende Tätigkeit): es entstehen weder Plus- noch Minusstunden, keine Hinweise und
    keine Aufgabe für einen leeren Tag – gestempelt wird weiter, ein fehlendes «Gehen» bleibt eine Aufgabe; der Stand
    von vorher bleibt stehen (er ist verdient). Kompensation gibt es nicht. Bug-Form: das Konto lief weiter."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 19))
    _day(db, lena, lena, date(2026, 10, 19), [("07:00", "12:00"), ("13:00", "18:24")])           # +2:00
    employment.add_contract(db, admin, lena, ContractIn(
        valid_from=date(2026, 10, 20), weekly_minutes=42 * 60, workdays=[0, 1, 2, 3, 4],
        monthly_wage=Decimal("9000.00"), function="Geschäftsführer", overtime_included=True))
    _day(db, lena, lena, date(2026, 10, 21), [("04:00", "12:00"), ("13:00", "23:30")])
    _stamp(db, lena, lena, date(2026, 10, 22), "08:00")
    b = time_book.load(db, lena)
    led = time_ledger.ledger(b, TODAY, uhr.utcnow())
    assert led.account == 120 and led.days[date(2026, 10, 21)].hints == []
    assert led.days[date(2026, 10, 21)].ist > 900, "gestempelt wird weiter – für die Kosten"
    assert [(k, d.day) for k, d, _ in time_ledger.tasks(b, uhr.utcnow())] == [("open", 22)]
    with pytest.raises(Rejected, match="kein Stundenkonto") as e:
        time_entries.record(db, lena, lena, EntryIn(kind="absence", art="kompensation", day=date(2026, 10, 26)))
    assert e.value.field == "art"


def test_a_time_is_read_with_or_without_the_colon(world):
    """Soll: «1340», «13.40», «940», «13» werden wie «13:40» gelesen – am Server und im Feld
    dieselbe Lesart; Unsinn wird abgewiesen, nicht geraten."""
    assert [tk.clock_minute(s) for s in ("13:40", "13.40", "1340", "940", "13", "0730")] == \
        [820, 820, 820, 580, 780, 450]
    assert [tk.clock_minute(s) for s in ("2400", "1360", "abc", "", "1:2", "12345")] == [None] * 6
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    _day(db, lena, lena, date(2026, 10, 22), [("0700", "1200"), ("13", "16.30")])
    d = time_ledger.ledger(time_book.load(db, lena), TODAY, uhr.utcnow()).days[date(2026, 10, 22)]
    assert d.ist == (5 * 60 + 3 * 60 + 30)


def test_out_after_midnight_belongs_to_the_day_of_in(world):
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1), days=range(7))
    _stamp(db, lena, lena, date(2026, 10, 20), "22:00")
    _stamp(db, lena, lena, date(2026, 10, 20), "02:00", "out")
    d = time_ledger.ledger(time_book.load(db, lena), TODAY, uhr.utcnow()).days[date(2026, 10, 20)]
    assert d.ist == 240 and "night" in d.hints


def test_dst_change_counts_the_real_hours(world, clock):
    """Zeitumstellung 25.10.2026: 00:00–06:00 sind 7 echte Stunden (davon 15 min Mindestpause)."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1), days=range(7))
    clock["now"] = datetime(2026, 10, 25, 12, 0, tzinfo=ZONE)
    _day(db, lena, lena, date(2026, 10, 25), [("00:00", "06:00")])
    d = time_ledger.ledger(time_book.load(db, lena), date(2026, 10, 31), uhr.utcnow()).days[date(2026, 10, 25)]
    assert (d.ist + d.pause_deducted, d.pause_deducted) == (7 * 60, 15)


def test_sequence_future_and_full_day_absence_are_refused(world):
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    with pytest.raises(Rejected) as e:
        _stamp(db, lena, lena, date(2026, 10, 21), "17:00", "out")
    assert "fehlt «Kommen»" in e.value.detail
    with pytest.raises(Rejected) as e:
        _stamp(db, lena, lena, TODAY, "18:00")
    assert e.value.detail == "Liegt in der Zukunft – jetzt ist es 12:33."
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="krank", day=date(2026, 10, 21)))
    with pytest.raises(Rejected) as e:
        _stamp(db, lena, lena, date(2026, 10, 21), "07:00")
    assert "ganzer Tag" in e.value.detail


def test_an_unchanged_edit_records_nothing_and_a_change_is_marked(world):
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    _day(db, lena, lena, date(2026, 10, 21), [("07:55", "16:30")])
    first = next(r for r in time_book.load(db, lena).live if r.kind == "in")
    n = db.query(TimeEntry).filter(TimeEntry.person_object_id == lena.object_id).count()
    time_entries.record(db, lena, lena, EntryIn(kind="in", replaces_id=first.id, time="07:55"))
    assert db.query(TimeEntry).filter(TimeEntry.person_object_id == lena.object_id).count() == n
    time_entries.record(db, lena, lena, EntryIn(kind="in", replaces_id=first.id, time="07:35"))
    stamp = _days(_view(db, lena, lena))[date(2026, 10, 21)].stamps[0]
    assert stamp.time == "07:35" and stamp.mark.kind == "changed"
    assert stamp.mark.tip.startswith("Vorher 07:55")


def test_after_seven_days_only_the_admin_adds_stamps_until_the_pay(world):
    """Änderungsakte U63 – die Person trägt 7 Tage selbst nach, danach nur noch der Admin, bis der Lohn,
    der den Tag rechnet, bezahlt ist (Zeit Oktober → Lohn November). Buchungen tragen für alle höchstens
    7 Tage alte Daten. Bug-Formen: der Admin änderte still schon bezahlte Monate; ein vergessener Tag war
    nach 7 Tagen für niemanden mehr zu retten."""
    from tests.factories import paid_slip
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    old = date(2026, 10, 15)
    with pytest.raises(Rejected) as e:
        time_entries.record(db, lena, lena, EntryIn(kind="in", day=old, time="07:00"))
    assert e.value.status == 409 and "die Administration" in e.value.detail
    [late] = time_entries.record(db, admin, lena, EntryIn(kind="in", day=old, time="07:00"))
    time_entries.record(db, admin, lena, EntryIn(kind="out", day=old, time="15:00"))
    with pytest.raises(Rejected, match="7 Tage"):                    # die Person nimmt es auch nicht zurück
        time_entries.record(db, lena, lena, EntryIn(kind="void", replaces_id=late.id))
    with pytest.raises(Rejected, match="7 Tage"):
        time_entries.record(db, admin, lena, EntryIn(kind="booking", art="correction", day=old, minutes=60, note="x"))
    time_entries.record(db, admin, lena, EntryIn(kind="booking", art="correction", day=TODAY, minutes=540, note="Nachtrag 15.10."))
    mine, theirs = _days(_view(db, lena, lena)), _days(_view(db, admin, lena))
    assert mine[old].stamps_locked and not mine[date(2026, 10, 16)].stamps_locked
    assert not theirs[old].stamps_locked
    # Die Absenz am selben Tag ist offen: der Lohn, der ihn rechnet, ist nicht bezahlt.
    assert not mine[old].absences_locked and not mine[old].locked
    paid_slip(db, lena.object_id, co, date(2026, 11, 1))
    for data in (EntryIn(kind="in", day=old, time="16:00"), EntryIn(kind="void", replaces_id=late.id)):
        with pytest.raises(Rejected, match="abgerechnet") as e:
            time_entries.record(db, admin, lena, data)
        assert e.value.status == 409
    assert _days(_view(db, admin, lena))[old].stamps_locked


def test_absences_contracts_and_holidays_close_with_the_pay_not_the_calendar(world):
    """►► A1 – ein Arztzeugnis, das nach 7 Tagen kommt, gehört noch in den Lohn (Skala, Taggeld,
    Sperrfrist). Absenzen, Verträge und Feiertage sind offen, bis die Abrechnung, die den Tag
    rechnet, in einer Zahlungsdatei steht: die Zeit des Oktobers rechnet der Lohn November, den Lohn
    aus dem Vertrag der Lohn Oktober. ◄◄ Bug-Form (gegengeprüft): nach 7 Tagen wies alles ab."""
    from app.schemas.timekeeping import HolidayIn
    from app.services import holidays
    from tests.factories import paid_slip
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 9, 1))
    late = date(2026, 10, 5)                                        # 18 Tage her
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="krank", day=late))
    paid_slip(db, lena.object_id, co, date(2026, 10, 1))             # Lohn Oktober bezahlt
    # Die Zeit des Oktobers ist noch offen, der Vertrag (Lohn Oktober) nicht mehr.
    time_entries.record(db, admin, lena, EntryIn(kind="absence", art="krank", day=date(2026, 10, 6)))
    with pytest.raises(Rejected) as e:
        employment.add_contract(db, admin, lena, ContractIn(
            valid_from=date(2026, 10, 12), weekly_minutes=2400, workdays=[0, 1, 2, 3, 4],
            monthly_wage=Decimal("6000.00"), function="Schlosserin"))
    assert e.value.status == 409 and "01.11.2026" in e.value.detail
    with pytest.raises(Rejected, match="abgerechnet"):               # die Zeit des Septembers
        time_entries.record(db, admin, lena, EntryIn(kind="absence", art="krank", day=date(2026, 9, 30)))
    paid_slip(db, lena.object_id, co, date(2026, 11, 1))             # Lohn November: Zeit Oktober
    for who in (lena, admin):
        with pytest.raises(Rejected) as e:
            time_entries.record(db, who, lena, EntryIn(kind="absence", art="krank", day=date(2026, 10, 7)))
        assert e.value.status == 409 and "abgerechnet" in e.value.detail
    with pytest.raises(Rejected, match="abgerechnet"):
        holidays.add(db, admin, co, [HolidayIn(day=date(2026, 10, 9), name="zu spät")])
    days = _days(_view(db, admin, lena))
    assert days[late].locked and days[late].absences_locked and not days[late].absence.can_void


def test_only_self_and_admin_see_the_time(world):
    db, co, admin, lena = world
    other = _person(db, co)
    _contract(db, admin, lena, date(2026, 10, 1))
    assert not time_book.may_see(other, lena) and time_book.may_see(admin, lena) and time_book.may_see(lena, lena)
    with pytest.raises(Rejected) as e:
        _stamp(db, other, lena, date(2026, 10, 22), "07:00")
    assert e.value.status == 403


# ─── Absenzen und Hinweise ──────────────────────────────────────────────────────────

def _proof(db, person, absence_id):
    """**Der Nachweis über den einen Weg** – ein Dokument im Feld ``time.proof``."""
    import uuid
    from app.services import documents, fields
    doc, _ = documents.file(db, raw=b"\xff\xd8\xff" + uuid.uuid4().bytes, filename="z.jpg",
                            mime="image/jpeg", art="Arztzeugnis", name=person.display_name or "x",
                            source="scan", refs=[], actor=person)
    fields.apply(db, actor=person, doc=doc, object_id=person.object_id,
                 part=f"time:{absence_id}", field="time.proof")
    return doc


def test_a_doctors_note_is_only_on_request(world):
    """Soll (U65): das Gesetz kennt keine Frist – ein Arztzeugnis ist nie von selbst eine Aufgabe; ablegen lässt
    es sich trotzdem, und die Ablage erkennt die Absenz. Bug-Form: «fehlt ab dem 3. Tag»."""
    from app.services import requirements
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    [a] = time_entries.record(db, lena, lena, EntryIn(kind="absence", art="krank", day=date(2026, 10, 12),
                                                      until=date(2026, 10, 22)))
    assert _kinds(time_book.load(db, lena)) == []
    asked = lambda: [r.key for r in requirements.open_for(db, lena)]
    assert f"time.proof:{a.id}" in asked()
    _proof(db, lena, a.id)
    assert f"time.proof:{a.id}" not in asked()


def test_a_required_proof_is_a_task_and_goes_with_the_upload(world):
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="militaer", day=date(2026, 10, 19),
                                     until=date(2026, 10, 21)))
    b = time_book.load(db, lena)
    assert _kinds(b) == ["proof"]
    a = next(r for r in b.live if r.kind == "absence")
    rows = len(b.rows)
    doc = _proof(db, lena, a.id)
    after = time_book.load(db, lena)
    assert _kinds(after) == []
    assert len(after.rows) == rows, "Der Nachweis ist nur das Dokument – kein Eintrag daneben."
    from app.services import documents
    assert time_book.proof_url(after, a) == documents.erp_url(db, doc)


def test_the_proof_stays_when_the_end_changes(world):
    """**Der Nachweis hängt an der Wurzel der Ersatzkette.** «Ende ändern» schreibt die Absenz
    neu (neue Id) – der Nachweis bleibt da; ein Nachweis an der neuen Fassung steht ebenso an
    der Wurzel. Bug-Form: die Referenz zeigt auf die Id von damals, nach «Ende ändern» fehlt er
    wieder."""
    from app.services import documents
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="krank", day=date(2026, 10, 19),
                                     until=date(2026, 10, 21)))
    first = next(r for r in time_book.load(db, lena).live if r.kind == "absence")
    _proof(db, lena, first.id)
    [longer] = time_entries.record(db, lena, lena, EntryIn(kind="absence", replaces_id=first.id,
                                                until=date(2026, 10, 22)))
    book = time_book.load(db, lena)
    assert longer.id != first.id and time_book.has_proof(book, longer)
    assert _kinds(book) == []
    # Ein zweiter Nachweis an der neuen Fassung ersetzt den ersten – an derselben Wurzel.
    doc = _proof(db, lena, longer.id)
    assert documents.field_document(db, lena.object_id, "time.proof",
                                    f"time:{first.id}").id == doc.id


def test_absence_rules(world):
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    _day(db, lena, lena, date(2026, 10, 20), [("07:00", "16:00")])
    with pytest.raises(Rejected) as e:          # Stempel am Tag → nur Stunden
        time_entries.record(db, lena, lena, EntryIn(kind="absence", art="bezahlt", day=date(2026, 10, 20)))
    assert "«Stunden» wählen" in e.value.detail
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="bezahlt", day=date(2026, 10, 20),
                                     minutes=90, note="Arzt"))
    with pytest.raises(Rejected) as e:
        time_entries.record(db, lena, lena, EntryIn(kind="absence", art="bezahlt", day=date(2026, 10, 21),
                                         minutes=600))
    assert "Mehr als ein ganzer Tag (8:24 h)" in e.value.detail
    with pytest.raises(Rejected) as e:
        time_entries.record(db, lena, lena, EntryIn(kind="absence", art="ferien", day=date(2026, 10, 24)))
    assert "kein Arbeitstag" in e.value.detail
    # Vor dem Eintritt fehlt der Vertrag – «kein Arbeitstag» schickte einen auf die falsche Spur.
    with pytest.raises(Rejected) as e:
        time_entries.record(db, lena, lena, EntryIn(kind="absence", art="ferien", day=date(2026, 9, 30)))
    assert "besteht kein Vertrag" in e.value.detail
    a = next(r for r in time_book.load(db, lena).live if r.kind == "absence")
    time_entries.record(db, lena, lena, EntryIn(kind="void", replaces_id=a.id))
    assert not [r for r in time_book.load(db, lena).live if r.kind == "absence"]


def test_unpaid_leave_removes_soll_and_accrual(world):
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="unbezahlt", day=date(2026, 10, 19)))
    d = time_ledger.ledger(time_book.load(db, lena), TODAY, uhr.utcnow()).days[date(2026, 10, 19)]
    assert d.soll == 0 and d.accrual == 0 and d.saldo == 0


def test_a_weekend_inside_unpaid_leave_builds_no_vacation(world):
    """Änderungsakte V2 – Bug-Form: Samstag und Sonntag mitten im unbezahlten Urlaub bauten
    weiter Ferien auf (nur Arbeitstage wurden gekürzt)."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="unbezahlt", day=date(2026, 10, 16),
                                     until=date(2026, 10, 19)))
    days = time_ledger.ledger(time_book.load(db, lena), TODAY, uhr.utcnow()).days
    assert days[date(2026, 10, 17)].accrual == 0 and days[date(2026, 10, 18)].accrual == 0
    assert days[date(2026, 10, 10)].accrual > 0                  # ein gewöhnliches Wochenende


def test_hints_rest_week_u18_sunday(world):
    db, co, admin, _ = world
    jonas = _person(db, co, born=date(2009, 3, 14))
    _contract(db, admin, jonas, date(2026, 10, 1), days=(0, 1, 2, 3, 4))
    _day(db, admin, jonas, date(2026, 10, 12), [("07:00", "17:30")])     # ohne Pause: 10:00 nach Abzug
    _day(db, admin, jonas, date(2026, 10, 13), [("04:30", "12:00")])     # Ruhe 12 h fehlt, Nacht
    _day(db, admin, jonas, date(2026, 10, 18), [("09:00", "11:00")])     # Sonntag
    led = time_ledger.ledger(time_book.load(db, jonas), TODAY, uhr.utcnow())
    assert "u18" in led.days[date(2026, 10, 12)].hints and led.days[date(2026, 10, 12)].pause_deducted == 30
    assert {"rest", "night"} <= set(led.days[date(2026, 10, 13)].hints)
    assert "sunday" in led.days[date(2026, 10, 18)].hints


def test_bookings_move_account_and_vacation_and_are_admin_only(world):
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 23))
    with pytest.raises(Rejected):
        time_entries.record(db, lena, lena, EntryIn(kind="booking", art="correction", day=TODAY, minutes=600, note="x"))
    time_entries.record(db, admin, lena, EntryIn(kind="booking", art="correction", day=TODAY, minutes=240,
                                      vacation_minutes=1512, note="Übertrag bei Einführung"))
    v = _view(db, lena, lena)
    assert v.account == 240 and v.vacation >= 1512 and v.bookings[0].by == admin.display_name


# ─── Was die Datenbank selbst festhält ──────────────────────────────────────────────

def test_entries_are_append_only_in_the_database(world):
    """Der Trigger verbietet UPDATE und DELETE – Gegenprobe: ohne Trigger ginge es."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    _stamp(db, lena, lena, date(2026, 10, 22), "07:00")
    eid = time_book.load(db, lena).live[0].id
    sp = db.begin_nested()
    with pytest.raises(Exception, match="nie geändert"):
        db.execute(text("UPDATE time_entries SET minutes = 1 WHERE id = :i"), {"i": eid})
    sp.rollback()
    sp = db.begin_nested()
    db.execute(text("ALTER TABLE time_entries DISABLE TRIGGER trg_time_entries_append_only"))
    db.execute(text("UPDATE time_entries SET minutes = 1 WHERE id = :i"), {"i": eid})
    sp.rollback()


# ─── Pflichtfelder und «zu tun» ─────────────────────────────────────────────────────

def test_required_fields_include_birthdate_for_staff_only(world):
    db, co, admin, lena = world
    lena.date_of_birth = None
    assert [m["key"] for m in people.missing_fields(lena)] == ["date_of_birth", "addresses"]
    lena.role = "user"
    assert [m["key"] for m in people.missing_fields(lena)] == ["addresses"]


def test_time_tasks_show_for_the_admin_and_not_for_others(world):
    db, co, admin, lena = world
    other = _person(db, co)
    _contract(db, admin, lena, date(2026, 10, 1))
    _stamp(db, lena, lena, date(2026, 10, 22), "07:45")
    seen = {(m.object_id, m.part) for m in tasks.view(db, admin).visible}
    assert (lena.object_id, "zeiterfassung") in seen
    seen = {(m.object_id, m.part) for m in tasks.view(db, other).visible}
    assert (lena.object_id, "zeiterfassung") not in seen


def test_preview_says_what_an_absence_does_before_it_is_saved(world):
    """Dieselbe Regel wie beim Speichern: Arbeitstage, Stunden, Ersetzt, Ferien danach."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="ferien", day=date(2026, 11, 16),
                                     until=date(2026, 11, 20)))
    before = round(time_ledger.ledger(time_book.load(db, lena), TODAY, uhr.utcnow()).vacation)
    p = time_entries.preview(db, lena, lena, EntryIn(kind="absence", art="krank", day=date(2026, 11, 18),
                                          until=date(2026, 11, 19)))
    assert p["problem"] is None and p["workdays"] == 2 and p["minutes"] == 2 * 504
    # Ferien danach = heute minus alle geplanten: 3 statt 5 Ferientage bleiben geplant.
    assert p["replaces"] == "Ferien an 2 Tagen" and p["vacation_after"] == before - 3 * 504
    p = time_entries.preview(db, lena, lena, EntryIn(kind="absence", art="ferien", day=date(2026, 11, 23),
                                          until=date(2026, 11, 24)))
    assert p["vacation_after"] == before - 7 * 504
    p = time_entries.preview(db, lena, lena, EntryIn(kind="in", day=TODAY, time="18:00"))
    assert p["problem"] == "Liegt in der Zukunft – jetzt ist es 12:33."


def test_preview_never_touches_the_shared_book(world, monkeypatch):
    """►► **Vorschau und Auszahlungsprüfung rechnen auf einer Kopie** (``time_book.trial``). ◄◄ Das
    Buch des Lesedurchgangs (``reading.once``) teilen alle Fragen – während jeder Rechnung steht es
    unverändert da. Bug-Form: ``live`` und ``replaced`` des geteilten Buchs werden für die Rechnung
    umgebogen (und danach zurückgesetzt) – wer es währenddessen liest oder wenn die Rechnung
    scheitert, sieht einen Eintrag, den es nicht gibt."""
    from app.core import reading
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    [first] = time_entries.record(db, lena, lena, EntryIn(kind="absence", art="krank", day=date(2026, 10, 19),
                                                         until=date(2026, 10, 21)))
    real = time_entries.ledger
    with reading.once():
        shared = time_book.load(db, lena)
        live, replaced = shared.live, dict(shared.replaced)

        def watched(book, *a, **k):
            assert shared.live == live and shared.replaced == replaced
            return real(book, *a, **k)
        monkeypatch.setattr(time_entries, "ledger", watched)
        p = time_entries.preview(db, lena, lena, EntryIn(kind="absence", replaces_id=first.id,
                                                       until=date(2026, 10, 23)))
        assert p["problem"] is None and p["workdays"] == 5
        time_entries.payout_problem(shared, date(2026, 10, 30), -60, 0, uhr.utcnow())
        assert time_book.load(db, lena) is shared
        assert shared.live == live and shared.replaced == replaced
        assert all(r.id is not None and r.id < time_book.PENDING for r in shared.live)


def test_editing_a_running_in_back_never_allows_a_second_in(world, clock):
    """►►► Gemeldet 24.10.: Kommen gewischt, die Zeit von Hand weit zurückgesetzt – der Knopf
    sprang auf «Kommen», und ein zweites Kommen ohne Gehen liess sich wischen. ◄◄◄

    Soll: ein Kommen von HEUTE läuft, bis «Gehen» kommt – egal, wie früh es liegt. Der
    Knopf zeigt «Gehen», ein zweites Kommen desselben Tages weist der Server ab."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    clock["now"] = datetime(2026, 10, 23, 21, 45, tzinfo=ZONE)
    time_entries.swipe(db, lena, lena, "in", "key-bug-0001")
    first = next(r for r in time_book.load(db, lena).live if r.kind == "in")
    time_entries.record(db, lena, lena, EntryIn(kind="in", replaces_id=first.id, time="06:00"))
    clock["now"] = datetime(2026, 10, 23, 21, 50, tzinfo=ZONE)
    b = time_book.load(db, lena)
    assert time_book.running(b, uhr.utcnow()) is not None          # anwesend seit 06:00
    assert _view(db, lena, lena).present_since == "06:00"
    time_entries.swipe(db, lena, lena, "in", "key-bug-0002")          # veralteter Knopf: schreibt nichts
    assert [r.kind for r in time_book.load(db, lena).live if r.kind in tk.STAMPS] == ["in"]
    with pytest.raises(Rejected) as e:                # auch nicht von Hand
        _stamp(db, lena, lena, date(2026, 10, 23), "21:00")
    assert "fehlt «Gehen»" in e.value.detail
    time_entries.swipe(db, lena, lena, "out", "key-bug-0003")
    day = _days(_view(db, lena, lena))[date(2026, 10, 23)]
    assert day.ist + day.pause_deducted == 15 * 60 + 50


def test_an_old_broken_day_does_not_block_new_stamps(world):
    """Altdaten mit zwei Kommen an einem Tag (vor der Korrektur der Regel entstanden) sperren
    nicht jede weitere Buchung – geprüft wird das Umfeld des geänderten Tages. Gegenprobe:
    am kaputten Tag selbst sagt der Server, was fehlt."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    for kind, hhmm in (("in", "06:55"), ("in", "21:42"), ("out", "21:45")):  # wie damals
        db.add(TimeEntry(person_object_id=lena.object_id, kind=kind, day=date(2026, 10, 19),
                         at=time_book.instant(date(2026, 10, 19), tk.clock_minute(hhmm)), source="manual"))
    db.flush()
    _day(db, lena, lena, date(2026, 10, 22), [("07:00", "16:00")])
    with pytest.raises(Rejected) as e:
        _stamp(db, lena, lena, date(2026, 10, 19), "23:00")
    assert "fehlt «Gehen»" in e.value.detail
    _stamp(db, lena, lena, date(2026, 10, 19), "12:00", "out")   # der Weg, ihn zu heilen
    assert "open" not in _kinds(time_book.load(db, lena))



# ─── Befunde der Prüfung vom 24.10. – je ein Test ───────────────────────────────────

def test_a_proof_does_not_make_an_absence_newer(world):
    """Nachweis nachgereicht → die Absenz bleibt so alt, wie sie ist: ein später erfasster
    Unfall in der Krankheit bleibt an seinem Tag."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="krank", day=date(2026, 10, 19),
                                     until=date(2026, 10, 23)))
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="unfall", day=date(2026, 10, 21),
                                     event_day=date(2026, 10, 21)))
    sick = next(r for r in time_book.load(db, lena).live if r.art == "krank")
    _proof(db, lena, sick.id)
    assert time_book.absence_on(time_book.load(db, lena), date(2026, 10, 21)).art == "unfall"


def test_the_closing_balance_contains_earlier_bookings(world):
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    with _then(date(2026, 10, 1)):
        time_entries.record(db, admin, lena, EntryIn(kind="booking", art="correction", day=date(2026, 10, 1), minutes=1200,
                                          note="Übertrag"))
    _contract(db, admin, lena, date(2026, 10, 3), hours=0, days=())
    [exit_] = _view(db, admin, lena).contracts
    assert exit_.closing_account == 1200 - 2 * 504          # +20:00 − zwei Tage Soll


def test_a_forgotten_out_in_the_afternoon_is_no_night_shift(world, clock):
    """Kommen um 18:00 vergessen → am Morgen ist der Tag offen, kein 13-h-Block."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    clock["now"] = datetime(2026, 10, 22, 18, 0, tzinfo=ZONE)
    time_entries.swipe(db, lena, lena, "in", "key-late-001")
    clock["now"] = datetime(2026, 10, 23, 7, 30, tzinfo=ZONE)
    assert time_book.running(time_book.load(db, lena), uhr.utcnow()) is None
    clock["now"] = datetime(2026, 10, 22, 22, 0, tzinfo=ZONE)
    # Eine echte Nachtschicht (Kommen ab 20 Uhr) läuft dagegen über Mitternacht.
    jonas = _person(db, co)
    _contract(db, admin, jonas, date(2026, 10, 1))
    time_entries.swipe(db, jonas, jonas, "in", "key-night-01")
    clock["now"] = datetime(2026, 10, 23, 5, 0, tzinfo=ZONE)
    v = _view(db, jonas, jonas)
    assert v.present_since == "gestern 22:00" and v.today_ist == 7 * 60


def test_a_running_night_shift_is_not_in_the_account_yet(world, clock):
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 22))
    clock["now"] = datetime(2026, 10, 22, 22, 0, tzinfo=ZONE)
    time_entries.swipe(db, lena, lena, "in", "key-night-02")
    clock["now"] = datetime(2026, 10, 23, 5, 0, tzinfo=ZONE)
    assert _view(db, lena, lena).account == 0                # erst mit «Gehen»


def test_an_out_after_midnight_can_be_corrected_to_before(world, clock):
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1), days=range(7))
    _stamp(db, lena, lena, date(2026, 10, 21), "22:00")
    _stamp(db, lena, lena, date(2026, 10, 21), "01:00", "out")        # → 22.10. 01:00
    out = next(r for r in time_book.load(db, lena).live if r.kind == "out")
    assert out.day == date(2026, 10, 22)
    time_entries.record(db, lena, lena, EntryIn(kind="out", replaces_id=out.id, time="23:30"))
    out = next(r for r in time_book.load(db, lena).live if r.kind == "out")
    assert out.day == date(2026, 10, 21) and time_book.clock(out.at) == "23:30"


def test_a_stamp_does_not_change_its_day(world):
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    _day(db, lena, lena, date(2026, 10, 19), [("08:00", "12:00"), ("13:00", "17:00")])
    second = [r for r in time_book.load(db, lena).live if r.kind == "in"][1]
    with pytest.raises(Rejected) as e:
        time_entries.record(db, lena, lena, EntryIn(kind="in", replaces_id=second.id,
                                         day=date(2026, 10, 22), time="13:00"))
    assert "wechselt den Tag nicht" in e.value.detail


def test_a_replaced_sickness_needs_no_proof(world):
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="krank", day=date(2026, 10, 19),
                                     until=date(2026, 10, 21)))
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="ferien", day=date(2026, 10, 19),
                                     until=date(2026, 10, 21)))
    assert _kinds(time_book.load(db, lena)) == []


def test_a_night_shift_can_end_on_a_full_absence_day(world, clock):
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    time_entries.record(db, lena, lena, EntryIn(kind="absence", art="ferien", day=date(2026, 10, 23)))
    clock["now"] = datetime(2026, 10, 22, 22, 0, tzinfo=ZONE)
    time_entries.swipe(db, lena, lena, "in", "key-night-03")
    clock["now"] = datetime(2026, 10, 23, 1, 0, tzinfo=ZONE)
    time_entries.swipe(db, lena, lena, "out", "key-night-04")
    assert [r.kind for r in time_book.load(db, lena).live if r.kind in tk.STAMPS] == ["in", "out"]
    clock["now"] = datetime(2026, 10, 23, 9, 0, tzinfo=ZONE)
    assert not _view(db, lena, lena).can_stamp              # ganzer Ferientag: kein Knopf


def test_unpaid_leave_lowers_the_entitlement_pro_rata(world):
    """Unbezahlter Urlaub kürzt den Anspruch tageweise (Abrede im Arbeitsvertrag) – «Ferien danach»
    ist frei am Ende des Jahres: 5 Arbeitstage weniger Anspruch (4 Wochen × 42 h ÷ 365 je Tag)."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    book = time_book.load(db, lena)
    before = time_ledger.vacation_until(book, time_ledger.ledger(book, TODAY, uhr.utcnow()), date(2026, 12, 31))
    p = time_entries.preview(db, lena, lena, EntryIn(kind="absence", art="unbezahlt", day=date(2026, 10, 26),
                                          until=date(2026, 10, 30)))
    assert p["vacation_after"] == round(before - 5 * 4 * 2520 / 365)


def test_the_repeated_hour_and_the_missing_hour(world, clock):
    """Herbst: 02:30 gibt es zweimal – ein Gehen um 02:30 nach Kommen 02:45 (Sommerzeit)
    nimmt die zweite Fassung. Frühling: 02:30 gibt es nicht – ein Satz statt 03:30."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 1, 1), days=range(7))
    clock["now"] = datetime(2026, 10, 25, 12, 0, tzinfo=ZONE)
    _stamp(db, admin, lena, date(2026, 10, 25), "02:45")
    _stamp(db, admin, lena, date(2026, 10, 25), "02:30", "out")
    d = time_ledger.ledger(time_book.load(db, lena), date(2026, 10, 31), uhr.utcnow()).days[date(2026, 10, 25)]
    assert d.ist == 45
    with pytest.raises(Rejected) as e:
        _stamp(db, admin, lena, date(2026, 3, 29), "02:30")
    assert "Zeitumstellung" in e.value.detail


def test_a_second_swipe_says_why_it_did_nothing(world, clock):
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    assert time_entries.swipe(db, lena, lena, "in", "key-say-0001") is None
    assert "läuft" in time_entries.swipe(db, lena, lena, "in", "key-say-0002")
    clock["now"] = NOW + timedelta(minutes=1)
    assert time_entries.swipe(db, lena, lena, "out", "key-say-0003") is None     # keine 60-s-Sperre
    assert "Schon gegangen" in time_entries.swipe(db, lena, lena, "out", "key-say-0004")


def test_contracts_only_for_staff(world):
    db, co, admin, _ = world
    customer = _person(db, co, role="user")
    with pytest.raises(Rejected) as e:
        _contract(db, admin, customer, date(2026, 10, 1))
    assert "kein Personal" in e.value.detail


def test_a_proof_has_one_way_only():
    """Der Nachweis einer Absenz kommt nur als Dokument ins Feld ``time.proof``
    (``fields._proof``). Bug-Form: ``kind="proof"`` (oder ein ``proof_url`` an der Absenz)
    über ``POST /time/{id}/entries`` war ein zweiter Weg daneben – den gibt es nicht mehr."""
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        EntryIn(kind="proof", replaces_id=1)
    assert "proof_url" not in EntryIn.model_fields


def test_a_holiday_in_a_closed_day_is_refused_not_skipped(world, monkeypatch):
    """Ein Feiertag davor käme in schon bezahlte Tage. Der Vorschlag nennt je Tag, ob er
    abgeschlossen ist (mit Satz); «Übernehmen» weist einen solchen Tag ab und schreibt nichts.
    Bug-Form: er wurde still übergangen, die Oberfläche zählte ihn in «Übernehmen (n)»."""
    from app.schemas.timekeeping import HolidayIn, TimeRulesIn
    from app.services import holidays
    db, co, admin, lena = world
    holidays.set_rules(db, admin, co, TimeRulesIn(canton="TG"))

    class Answer:
        def raise_for_status(self):
            return None

        def json(self):
            return [{"startDate": "2026-10-02", "name": [{"language": "DE", "text": "zu spät"}]},
                    {"startDate": "2026-12-25", "name": [{"language": "DE", "text": "Weihnachten"}]}]

    from tests.factories import paid_slip
    monkeypatch.setattr(holidays.httpx, "get", lambda *a, **k: Answer())
    _contract(db, admin, lena, date(2026, 10, 1))
    paid_slip(db, lena.object_id, co, date(2026, 11, 1))             # die Zeit des Oktobers bezahlt
    prop = {h.day: h for h in holidays.proposal(db, admin, co, 2026)}
    assert prop[date(2026, 10, 2)].closed and "abgerechnet" in prop[date(2026, 10, 2)].closed_note
    assert not prop[date(2026, 12, 25)].closed and prop[date(2026, 12, 25)].closed_note is None
    with pytest.raises(Rejected) as e:
        holidays.add(db, admin, co, [HolidayIn(day=date(2026, 10, 2), name="zu spät"),
                                     HolidayIn(day=date(2026, 12, 25), name="Weihnachten")])
    assert e.value.status == 409 and "02.10.2026" in e.value.detail
    assert not db.query(Holiday).filter(Holiday.company_object_id == co).count()
    holidays.add(db, admin, co, [HolidayIn(day=date(2026, 12, 25), name="Weihnachten")])
    assert db.query(Holiday).filter(Holiday.company_object_id == co).count() == 1


# ─── «Ende ändern» an einer Absenz ──────────────────────────────────────────────────

def _vacation(db, actor, p, start, end):
    with _then(start):
        time_entries.record(db, actor, p, EntryIn(kind="absence", art="ferien", day=start, until=end))
    return next(r for r in time_book.load(db, p).live if r.kind == "absence" and r.day == start)


def _end(db, actor, p, absence_id, until):
    written = time_entries.record(db, actor, p, EntryIn(kind="absence", replaces_id=absence_id, until=until))
    return written[0] if written else None


def _paid_september(db, co, admin, lena):
    """Vertrag ab 1.9., Ferien 21.9.–9.10.; der Lohn Oktober (er rechnet die Zeit des Septembers)
    steht in einer Zahlungsdatei: bis 30.9. ist abgeschlossen, danach offen."""
    from tests.factories import paid_slip
    _contract(db, admin, lena, date(2026, 9, 1))
    a = _vacation(db, lena, lena, date(2026, 9, 21), date(2026, 10, 9))
    paid_slip(db, lena.object_id, co, date(2026, 10, 1))
    return a


def test_the_end_of_an_absence_changes_where_it_is_open(world):
    """Ferien 21.9.–9.10., abgerechnet bis 30.9.: der Beginn ist abgeschlossen, das Ende nicht.
    «Ende ändern» prüft nur die Tage, die sich ändern – der abgerechnete Teil bleibt. Bug-Form: die
    ganze Absenz war gesperrt, auch für den Admin, und «Kommen» an einem Tag darin sagte «ganzer Tag
    erfasst»."""
    db, co, admin, lena = world
    a = _paid_september(db, co, admin, lena)
    with pytest.raises(Rejected) as e:
        _end(db, admin, lena, a.id, date(2026, 9, 28))              # 29.9. ist abgerechnet
    assert e.value.status == 409 and "29.09.2026" in e.value.detail
    new = _end(db, lena, lena, a.id, date(2026, 10, 2))
    assert (new.day, new.until, new.replaces_id, new.art) == (a.day, date(2026, 10, 2), a.id, "ferien")
    book = time_book.load(db, lena)
    assert time_book.absence_on(book, date(2026, 10, 1)) is not None
    assert time_book.absence_on(book, date(2026, 10, 5)) is None
    _stamp(db, lena, lena, date(2026, 10, 19), "08:00")
    with pytest.raises(Rejected, match="Stempel"):                    # über einen Stempel: nein
        _end(db, admin, lena, new.id, date(2026, 10, 23))
    absence = _days(_view(db, lena, lena))[date(2026, 10, 1)].absence
    assert absence.id == new.id and not absence.can_void
    assert absence.end_from == date(2026, 9, 30) and "30.09.2026" in absence.end_note


def test_a_closed_start_is_not_voided_but_cut_to_the_open_part(world):
    """Rücknahme einer Absenz, deren Beginn abgeschlossen ist: der Satz bietet «Ende ändern» auf
    den letzten abgeschlossenen Tag an – das ist die Rücknahme des offenen Teils."""
    db, co, admin, lena = world
    a = _paid_september(db, co, admin, lena)
    with pytest.raises(Rejected) as e:
        time_entries.record(db, admin, lena, EntryIn(kind="void", replaces_id=a.id))
    assert e.value.status == 409 and "Ende ändern" in e.value.detail
    assert "30.09.2026" in e.value.detail
    cut = _end(db, admin, lena, a.id, date(2026, 9, 30))
    assert cut.until == date(2026, 9, 30)
    assert time_book.absence_on(time_book.load(db, lena), date(2026, 10, 1)) is None


def test_a_fully_closed_absence_stays_locked(world):
    """Ist auch das Ende abgerechnet, bleibt die Absenz, wie sie ist – kürzer wie länger."""
    from tests.factories import paid_slip
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 9, 1))
    a = _vacation(db, lena, lena, date(2026, 9, 14), date(2026, 9, 18))
    paid_slip(db, lena.object_id, co, date(2026, 10, 1))
    for until in (date(2026, 9, 16), date(2026, 10, 20)):
        with pytest.raises(Rejected, match="abgerechnet"):
            _end(db, admin, lena, a.id, until)
    assert _days(_view(db, admin, lena, "2026-09"))[date(2026, 9, 16)].absence.end_from is None


def test_only_the_end_of_an_absence_can_change(world):
    """«Ende ändern» ändert nur das Ende – eine andere Art oder Dauer ist eine neue Absenz."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    a = _vacation(db, lena, lena, date(2026, 10, 19), date(2026, 10, 23))
    with pytest.raises(Rejected, match="nur das Ende"):
        time_entries.record(db, lena, lena, EntryIn(kind="absence", replaces_id=a.id, art="krank",
                                         until=date(2026, 10, 21)))
    with pytest.raises(Rejected, match="vor dem Beginn"):
        _end(db, lena, lena, a.id, date(2026, 10, 16))
    assert _end(db, lena, lena, a.id, date(2026, 10, 23)) is None     # unverändert
    longer = _end(db, lena, lena, a.id, date(2026, 10, 30))           # verlängern
    assert time_book.absence_on(time_book.load(db, lena), date(2026, 10, 29)).id == longer.id


def test_the_preview_of_a_new_end_counts_the_absence_as_it_will_be(world):
    """Die Vorschau prüft «Ende ändern» mit derselben Regel und rechnet die neue Fassung an
    Stelle der alten (sie ersetzt nicht sich selbst)."""
    db, co, admin, lena = world
    a = _paid_september(db, co, admin, lena)
    p = time_entries.preview(db, lena, lena, EntryIn(kind="absence", replaces_id=a.id,
                                          until=date(2026, 10, 2)))
    assert p["problem"] is None and p["workdays"] == 10 and p["replaces"] is None
    p = time_entries.preview(db, lena, lena, EntryIn(kind="absence", replaces_id=a.id,
                                          until=date(2026, 9, 25)))
    assert "abgerechnet" in p["problem"]


# ─── Austritt, Wisch ────────────────────────────────────────────────────────────────

def test_a_planned_exit_has_no_closing_balance_yet(world):
    """Ein Austritt in der Zukunft hat noch keinen Schlussstand – sonst stünde der Stand von
    gestern unter «Schlussstand per <Vortag des Austritts>»."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    _contract(db, admin, lena, date(2026, 11, 2), hours=0, days=())
    # Der Monat des Austritts: das Konto wird bis zu seinem Ende gerechnet.
    [exit_] = _view(db, admin, lena, "2026-11").contracts
    assert exit_.closing_day == date(2026, 11, 1) and exit_.state != "ended"
    assert exit_.closing_account is None and exit_.closing_vacation is None


def test_a_swipe_key_belongs_to_one_person(world, clock):
    """Derselbe Schlüssel bei zwei Personen sind zwei Wische – keiner fällt still weg."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    _contract(db, admin, admin, date(2026, 10, 1))
    time_entries.swipe(db, lena, lena, "in", "key-same-01")
    time_entries.swipe(db, admin, admin, "in", "key-same-01")
    assert time_book.running(time_book.load(db, admin), uhr.utcnow()) is not None


def test_time_without_a_contract_stays_on_the_day_but_never_on_the_account(world):
    """►► **Ohne Vertrag zählt nichts** (Feedback E10 G, 21.12.2026). ◄◄ Stempel vor dem Eintritt stehen am Tag mit dem
    Hinweis «Ohne Vertrag – zählt nicht»; das Stundenkonto beginnt mit dem Vertrag – sonst ginge die Zeit als Plus bis
    in die Schlussabrechnung (125 %). Bug-Form: der Tag vor dem Eintritt zählt voll aufs Konto."""
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 19))
    _day(db, lena, lena, date(2026, 10, 19), [("07:00", "12:00")])
    first = time_book.load(db, lena).contracts[0]                              # Stichtag berichtigt: erst ab 22.
    employment.add_contract(db, admin, lena, ContractIn(
        valid_from=date(2026, 10, 22), weekly_minutes=42 * 60, workdays=[0, 1, 2, 3, 4],
        monthly_wage=Decimal("6000.00"), function="Schlosserin", replaces_id=first.id,
        service_from=date(2026, 10, 22)))
    _day(db, lena, lena, date(2026, 10, 22), [("07:00", "12:00"), ("12:30", "16:00")])
    led = time_ledger.ledger(time_book.load(db, lena), TODAY, uhr.utcnow())
    before = led.days[date(2026, 10, 19)]
    assert before.ist == 5 * 60 and "contract" in before.hints
    assert led.account == 8 * 60 + 30 - 504                                   # nur der Tag mit Vertrag
    assert "contract" not in led.days[date(2026, 10, 22)].hints


# ─── Das Buch merkt sich seine Absenzen (``time_book.absences``) ─────────────────────

def test_the_preview_sees_the_new_absence_after_the_book_was_read(world):
    """►► **Kein alter Stand.** ◄◄ Das Buch ist gelesen (Absenzen gemerkt), dann rechnet die Vorschau mit einer neuen
    Absenz: die Kopie kennt sie, das geteilte Buch nicht. Bug-Formen (gegengeprüft): der Merker geht mit in die Kopie
    und wird nicht an ``live`` geprüft; er prüft nur, ob es ihn gibt."""
    import dataclasses
    db, co, admin, lena = world
    _contract(db, admin, lena, date(2026, 10, 1))
    d = date(2026, 10, 28)
    book = time_book.load(db, lena)
    assert time_book.absences(book) == () and time_book.absence_on(book, d) is None
    new = TimeEntry(kind="absence", art="ferien", day=d, until=d)
    tried = time_book.trial(book, new)
    assert time_book.absences(tried) == (new,) and time_book.absence_on(tried, d) is new
    assert time_book.absences(book) == ()
    # Dasselbe Buch mit anderen Einträgen: gemerkt gilt nur, was aus genau diesen Einträgen gelesen ist.
    book.live = tried.live
    assert time_book.absences(book) == (new,)
    assert time_book.absences(dataclasses.replace(book, live=())) == ()
    assert time_entries.preview(db, lena, lena, EntryIn(kind="absence", art="ferien", day=d, until=d))["workdays"] == 1


class _Counted(tuple):
    """Einträge, die zählen, wie viele von ihnen gelesen werden."""
    seen = 0

    def __iter__(self):
        for r in super().__iter__():
            _Counted.seen += 1
            yield r


def _read_over(lena, years: int) -> int:
    """So viele Einträge liest ein Konto über ``years`` Jahre: je Werktag Kommen und Gehen, je Monat ein Ferientag."""
    from app.models import TimeContract
    first, last = date(2020, 1, 1), date(2019 + years, 12, 31)
    rows, d = [], first
    while d <= last:
        if d.weekday() < 5 and d.day == 15:
            rows.append(TimeEntry(kind="absence", art="ferien", day=d, until=d))
        elif d.weekday() < 5:
            rows += [TimeEntry(kind=k, day=d, at=datetime.combine(d, time(h), ZONE)) for k, h in (("in", 7), ("out", 15))]
        d += timedelta(days=1)
    for i, r in enumerate(rows, 1):
        r.id = i
    contract = TimeContract(valid_from=first, weekly_minutes=2400, workdays=0b0011111, vacation_weeks=5)
    book = time_book.Book(lena, [contract], rows, _Counted(rows), {}, {}, {})
    _Counted.seen = 0
    now = datetime.combine(last, time(20), ZONE)
    led = time_ledger.ledger(book, last, now)
    time_ledger.tasks(book, now, late=True)
    assert led.days[date(2020, 1, 15)].credit == 480                            # die Absenzen zählen wirklich
    return _Counted.seen


def test_five_years_read_five_times_as_much_as_one(world):
    """►► **Der Aufwand wächst mit der Zeit, nicht mit ihrem Quadrat.** ◄◄ Gezählt, nicht gemessen: über fünf Jahre
    liest das Konto rund fünfmal so viele Einträge wie über eines. Bug-Form (gegengeprüft): ``absences`` geht je Tag
    alle Einträge durch – das Fünfundzwanzigfache."""
    one, five = _read_over(world[3], 1), _read_over(world[3], 5)
    assert five <= 6 * one, f"ein Jahr {one} Einträge, fünf Jahre {five}"
