"""►►► **Lohn 2b – die Zeit im Lohn gegen die Datenbank** (``tests/payroll_cases/d2b_soll.md``). ◄◄◄

Gerechnet wird in ``domain/payroll_time`` (rein, ``test_lohn_d2b_rechnung``); hier geprüft wird,
was aus der Zeiterfassung und den Tabellen kommt: der Unfall über den Monatswechsel ohne
Doppelzahlung, die Auszahlung von Stunden mit ihren Abweisungen, die Spesen mit Bestätigung, die
neuen Felder der Zeiterfassung (Unfalltag, Art der Buchung, Mutter-/Vaterschaft), die Aufgaben
(EO anmelden, Unfall melden, Quittung bestätigen), das Log ohne Beträge und der Block «Zeit».
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

import pytest

from app.core.clock import ZONE
from app.domain.errors import Conflict, Invalid
from app.models import Log, PayLine
from app.schemas.timekeeping import ContractIn, EntryIn
from app.services import (documents, fields, history, leaving, payroll, payroll_time, payroll_view,
                          staff_facts, tasks, time_view)
from app.services import employment, pay_slips, time_book, time_entries
from tests.test_pdf import _pdf
from tests.test_lohn_d2a import JAN, _release, clock, office  # noqa: F401 – die Fixtures

D = Decimal
FEB, MARCH = date(2027, 2, 1), date(2027, 3, 1)


def at(y, m, d, h=9):
    return datetime(y, m, d, h, 0, tzinfo=ZONE)


def _entry(db, actor, person, **kw):
    time_entries.record(db, actor, person, EntryIn(**kw))
    db.flush()


def earned(pm):
    return {ln["kind"]: D(ln["amount"]) for ln in pm.slip["earnings"]}


def _one(db, admin, company, month):
    [pm] = payroll.preview(db, admin, company.object_id, month)
    return pm


def _paid_january(db, admin, anna, clock):  # noqa: F811
    """Januar ohne Lücke: 1.–29.1. bezahlte Absenz (das Konto bleibt bei 0), dazu +14:00 h Übertrag."""
    clock["t"] = at(2027, 1, 4)
    _entry(db, admin, anna, kind="absence", art="bezahlt", day=JAN, until=date(2027, 1, 29))
    _entry(db, admin, anna, kind="booking", art="transfer", day=date(2027, 1, 4), minutes=14 * 60,
           note="Übertrag Steiner")


def _child(db, admin, anna):
    """Lea, Kinderzulage ab Januar (215 – im versicherten Verdienst des Unfalls, UVV 22)."""
    child = {"first_name": "Lea", "last_name": "Muster", "born": "2015-05-04", "country": "CH",
             "relation": "own"}
    key = staff_facts.write(db, admin, anna, kind="child", value=child).row.key
    staff_facts.write(db, admin, anna, kind="allowance", value={"kind": "child"}, key=key,
                      valid_from=JAN)
    db.flush()


# ── Unfall über den Monatswechsel (G6, mit Kinderzulage – die Werte des Solls) ─────────────────

def test_accident_over_the_month_change_pays_each_day_once(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _child(db, admin, anna)
    clock["t"] = at(2027, 1, 28, 15)
    _entry(db, anna, anna, kind="absence", art="unfall", day=date(2027, 1, 28),
           until=date(2027, 2, 14), event_day=date(2027, 1, 28))
    clock["t"] = at(2027, 2, 9)
    _release(db, admin, company, JAN)
    feb = _one(db, admin, company, FEB)
    assert not feb.halts, feb.halts
    # (6'700 × 13 + 215 × 12) = 89'680 ÷ 365 × 80 % = 196.55 je Tag; Januar: 1.40 Tage entfallen
    assert (earned(feb)["no_pay"], earned(feb)["accident_allowance"]) == (D("-302.60"), D("196.55"))
    assert earned(feb)["allowance_child"] == D("215.00")
    assert D(feb.slip["sums"]["ahv_due"]) == D("6397.40")
    _release(db, admin, company, FEB)
    clock["t"] = at(2027, 3, 9)
    march = _one(db, admin, company, MARCH)
    assert (earned(march)["no_pay"], earned(march)["accident_allowance"]) == (
        D("-3350.00"), D("2751.70"))
    assert march.slip["time"]["absences"][0]["from"] == "2027-02-01"


def test_the_accident_task_is_done_with_the_registration(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _entry(db, anna, anna, kind="absence", art="unfall", day=date(2027, 1, 18),
           event_day=date(2027, 1, 16))
    root = time_book.load(db, anna).live[-1].id
    key = f"pay-suva:{anna.object_id}:{root}"
    found = {x.key: x for x in tasks.collect(db)}
    assert key in found and found[key].rule == "pay.admin" and found[key].part == "lohn"
    doc, _ = documents.file(db, raw=b"%PDF-1.4\n" + uuid.uuid4().bytes, filename="suva.pdf",
                            mime="application/pdf", art="Unfallmeldung", name="Suva", source="file",
                            refs=[], actor=admin)
    with pytest.raises(Invalid):                                   # Gegenprobe: falscher Teil
        fields.apply(db, actor=admin, doc=doc, object_id=anna.object_id,
                     part=f"staff:eo-{root}", field="staff.registration")
    fields.apply(db, actor=admin, doc=doc, object_id=anna.object_id,
                 part=f"staff:suva-{root}", field="staff.registration")
    db.flush()
    assert key not in {x.key for x in tasks.collect(db)}
    assert anna.object_id in (doc.viewers or [])


def test_paternity_asks_for_the_eo_registration(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _entry(db, anna, anna, kind="absence", art="vater", day=date(2027, 1, 18),
           until=date(2027, 1, 29))
    root = time_book.load(db, anna).live[-1].id
    assert f"pay-eo:{anna.object_id}:{root}" in {x.key for x in tasks.collect(db)}
    clock["t"] = at(2027, 2, 9)
    pm = _one(db, admin, company, FEB)
    assert "no_pay" not in earned(pm) and pm.slip["time"]["absences"][0]["eo"]


def test_maternity_halts_the_person(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _entry(db, anna, anna, kind="absence", art="mutter", day=date(2027, 1, 18), until=date(2027, 1, 29))
    clock["t"] = at(2027, 2, 9)
    assert _one(db, admin, company, FEB).halts == [
        "Mutterschaft im Januar 2027 ist im Lohn nicht gebaut."]


# ── A1: Absenzen schliesst der Lohn, nicht der Kalender ──────────────────────────────

def test_a1_a_late_absence_makes_the_released_month_stale_until_released_again(db, office, clock):  # noqa: F811
    """Soll d2b §1.0.1 (A1): Januar bezahlt, Februar freigegeben (nicht bezahlt). Am 20.2. kommt ein
    unbezahlter Urlaub vom 18.1. – er gehört in den Lohn Februar (Zeit des Januars): die Abrechnung
    ist «veraltet», die Datei weist ab (409 ``stale``), Neu-Freigeben nimmt ihn mit; danach ist der
    Januar abgeschlossen. Bug-Form (gegengeprüft): nach 7 Tagen wies die Zeiterfassung ab."""
    company, admin, anna = office
    clock["t"] = at(2027, 2, 9)
    _release(db, admin, company, JAN)
    payroll.make_file(db, admin, company.object_id, JAN)
    _release(db, admin, company, FEB)
    clock["t"] = at(2027, 2, 20)
    _entry(db, admin, anna, kind="absence", art="unbezahlt", day=date(2027, 1, 18))
    with pytest.raises(Conflict) as e:
        payroll.make_file(db, admin, company.object_id, FEB)
    assert e.value.code == "stale"
    _release(db, admin, company, FEB)
    assert earned(_one(db, admin, company, FEB))["no_pay"] < 0
    payroll.make_file(db, admin, company.object_id, FEB)
    with pytest.raises(Conflict, match="abgerechnet"):
        _entry(db, admin, anna, kind="absence", art="krank", day=date(2027, 1, 19))
    _entry(db, anna, anna, kind="absence", art="krank", day=date(2027, 2, 1))   # Zeit Februar: offen


def test_a1_a_later_release_closes_the_month_before(db, office, clock):  # noqa: F811
    """Ist März schon freigegeben, gibt man Februar nicht mehr neu frei (409 ``later``) – also ist
    die Zeit des Januars abgeschlossen, auch ohne Zahlungsdatei; die des Februars (Lohn März) nicht.
    Bug-Form: der Nachtrag machte Februar «veraltet» – keine Datei ging mehr."""
    company, admin, anna = office
    clock["t"] = at(2027, 3, 9)
    for month in (JAN, FEB, MARCH):
        _release(db, admin, company, month)
    with pytest.raises(Conflict, match="späterer Monat"):
        _entry(db, admin, anna, kind="absence", art="krank", day=date(2027, 1, 18))
    _entry(db, admin, anna, kind="absence", art="krank", day=date(2027, 2, 15))


# ── Die neuen Felder der Zeiterfassung ────────────────────────────────────────────────

@pytest.mark.parametrize("kw, field", [
    (dict(art="unfall"), "event_day"),
    (dict(art="unfall", event_day=date(2027, 1, 19)), "event_day"),
    (dict(art="krank", event_day=date(2027, 1, 18)), "event_day"),
    (dict(art="eltern"), "art")])
def test_absence_fields_are_checked(db, office, kw, field):  # noqa: F811
    company, admin, anna = office
    with pytest.raises(Invalid) as e:
        _entry(db, anna, anna, kind="absence", day=date(2027, 1, 18), **kw)
    assert e.value.field == field


def test_end_change_keeps_the_accident_day(db, office):  # noqa: F811
    company, admin, anna = office
    _entry(db, anna, anna, kind="absence", art="unfall", day=date(2027, 1, 18),
           event_day=date(2027, 1, 16))
    old = time_book.load(db, anna).live[-1]
    _entry(db, anna, anna, kind="absence", replaces_id=old.id, until=date(2027, 1, 22))
    assert time_book.load(db, anna).live[-1].event_day == date(2027, 1, 16)


def test_a_booking_needs_its_art(db, office):  # noqa: F811
    company, admin, anna = office
    with pytest.raises(Invalid) as e:
        _entry(db, admin, anna, kind="booking", day=date(2027, 1, 18), minutes=60, note="x")
    assert e.value.field == "art"


# ── Auszahlung von Stunden (G8, G17 e/f) ──────────────────────────────────────────────

def test_payout_is_checked_against_the_account_and_never_pays_vacation(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _paid_january(db, admin, anna, clock)
    clock["t"] = at(2027, 1, 29, 16)
    with pytest.raises(Invalid) as e:
        _entry(db, admin, anna, kind="booking", art="payout", day=date(2027, 1, 29),
               minutes=-20 * 60, note="Auszahlung")
    assert e.value.field == "minutes" and "28.01.2027 beträgt nur 14:00 h" in e.value.detail
    with pytest.raises(Invalid) as e:
        _entry(db, admin, anna, kind="booking", art="payout", day=date(2027, 1, 29),
               minutes=-60, vacation_minutes=-60, note="Auszahlung")
    assert e.value.field == "vacation_minutes" and "OR 329d" in e.value.detail
    with pytest.raises(Invalid) as e:
        _entry(db, admin, anna, kind="booking", art="payout", day=date(2027, 1, 29),
               minutes=60, note="Auszahlung")
    assert e.value.field == "minutes"
    _entry(db, admin, anna, kind="booking", art="payout", day=date(2027, 1, 29), minutes=-10 * 60,
           note="Auszahlung")
    clock["t"] = at(2027, 2, 9)
    pm = _one(db, admin, company, FEB)
    assert earned(pm)["overtime"] == D("492.65") and "overtime_arg" not in earned(pm)
    assert pm.slip["time"]["account"] == 4 * 60
    view = time_view.view(db, admin, anna, "2027-01")
    assert {b.art for b in view.bookings} == {"transfer", "payout"}
    assert view.overtime == [] or view.overtime[0].max_minutes == 170 * 60


def test_overtime_by_law_is_paid_like_any_overtime(db, office, clock):  # noqa: F811
    """Zwei Wochen à 49 h → 8 h Überzeit; ausbezahlt in EINER Lohnart mit 125 %, die Überzeit
    steht nur als Anzeige im Jahr (≤ 170 h). Bug-Form: eine zweite Lohnart «Überzeit»."""
    company, admin, anna = office
    _paid_january(db, admin, anna, clock)
    for week in (11, 18):
        clock["t"] = at(2027, 1, week + 4, 20)
        for d in range(week, week + 5):
            day = date(2027, 1, d)
            # ein gestempelter Tag zählt statt der Absenz: zuerst die Absenz auf Stunden ersetzen
            _entry(db, admin, anna, kind="absence", art="bezahlt", day=day, minutes=1)
            # 9:48 Arbeit mit gestempeltem Mittag – sonst zöge die Mindestpause (60 min) ab
            _entry(db, admin, anna, kind="in", day=day, time="0600")
            _entry(db, admin, anna, kind="out", day=day, time="1648")
            _entry(db, admin, anna, kind="pause", day=day, time="1200", until_time="1300")
    clock["t"] = at(2027, 1, 29, 16)
    _entry(db, admin, anna, kind="booking", art="payout", day=date(2027, 1, 29), minutes=-20 * 60,
           note="Auszahlung")
    clock["t"] = at(2027, 2, 9)
    pm = _one(db, admin, company, FEB)
    assert earned(pm)["overtime"] == D("985.30") and "overtime_arg" not in earned(pm)
    assert "overtime_arg_hours" not in pm.slip["sums"]
    assert time_view.view(db, admin, anna, "2027-01").overtime[0].minutes == 8 * 60


# ── Spesen (G15, G17 g) ───────────────────────────────────────────────────────────────

def _receipt(db, actor, anna):
    doc, _ = documents.file(db, raw=b"%PDF-1.4\n" + uuid.uuid4().bytes, filename="quittung.pdf",
                            mime="application/pdf", art="Quittung", name="Bahn", source="file",
                            refs=[], actor=actor)
    fields.apply(db, actor=actor, doc=doc, object_id=anna.object_id,
                 part=f"pay:expense-{uuid.uuid4().hex[:8]}", field="pay.expense")
    db.flush()
    return doc


@pytest.mark.real_vat_start
def test_a_receipt_from_before_the_vat_duty_carries_no_vat(db, office, clock):  # noqa: F811
    _, admin, anna = office
    doc = _receipt(db, anna, anna)
    with pytest.raises(Invalid) as e:
        payroll_time.confirm_expense(db, admin, anna, doc.object_id,
                                     payroll_time.ExpenseIn(D("108.10"), "travel", date(2026, 12, 18), vat=D("8.10")))
    assert e.value.field == "vat" and "auf 0" in e.value.detail
    assert payroll_time.confirm_expense(db, admin, anna, doc.object_id, payroll_time.ExpenseIn(
        D("108.10"), "travel", date(2026, 12, 18)))


def test_expenses_are_confirmed_once_and_paid_after_net(db, office, clock):  # noqa: F811
    company, admin, anna = office
    doc = _receipt(db, anna, anna)
    key = f"pay-expense:{anna.object_id}:{doc.object_id}"
    assert key in {x.key for x in tasks.collect(db)}
    with pytest.raises(Invalid) as e:
        payroll_time.confirm_expense(db, admin, anna, doc.object_id,
                                     payroll_time.ExpenseIn(D(0), "travel", date(2027, 1, 18)))
    assert e.value.field == "amount"
    with pytest.raises(Invalid) as e:
        payroll_time.confirm_expense(db, admin, anna, doc.object_id,
                                     payroll_time.ExpenseIn(D("5"), "other", date(2027, 1, 18)))
    assert e.value.field == "word"
    line = payroll_time.confirm_expense(db, admin, anna, doc.object_id, payroll_time.ExpenseIn(
        D("86.40"), "travel", date(2027, 1, 18)))
    db.flush()
    assert line.month == JAN and key not in {x.key for x in tasks.collect(db)}
    with pytest.raises(Conflict):
        payroll_time.confirm_expense(db, admin, anna, doc.object_id, payroll_time.ExpenseIn(
            D("86.40"), "travel", date(2027, 1, 18)))
    [event] = db.query(Log).filter(Log.event == "pay.expense_ok").all()
    assert "86.4" not in str(event.payload) and "amount" not in event.payload and event.payload["kind"] == "travel"
    pm = _one(db, admin, company, JAN)
    [exp] = [ln for ln in pm.slip["after_net"] if ln["kind"] == "expenses"]
    assert (exp["amount"], exp["la"]) == ("86.40", "13.1.1")
    assert D(pm.slip["payout"]) == D(pm.slip["net"]) + D("86.40")
    view = payroll_view.person(db, admin, anna)
    assert view["expenses"][0]["line_id"] == line.id


def test_a_receipt_after_the_release_goes_into_the_re_release_not_the_next_month(db, office, clock):  # noqa: F811
    """G17 g: Februar freigegeben, noch in keiner Datei → die Quittung kommt in den Februar."""
    company, admin, anna = office
    clock["t"] = at(2027, 2, 9)
    _release(db, admin, company, JAN)
    _release(db, admin, company, FEB)
    clock["t"] = at(2027, 3, 3)
    doc = _receipt(db, anna, anna)
    line = payroll_time.confirm_expense(db, admin, anna, doc.object_id, payroll_time.ExpenseIn(
        D("86.40"), "travel", date(2027, 2, 24)))
    assert line.month == FEB
    assert db.query(PayLine).filter(PayLine.month == MARCH).count() == 0


# ── Pauschale ohne Reglement (G13): schon der Vertrag weist ab ────────────────────────

def test_flat_expenses_without_rules_are_rejected_at_the_contract(db, office, clock):  # noqa: F811
    company, admin, anna = office
    with pytest.raises(Invalid, match="Spesenreglement"):
        employment.add_contract(db, admin, anna, ContractIn(
            valid_from=date(2027, 1, 18), weekly_minutes=2550, workdays=[0, 1, 2, 3, 4],
            monthly_wage=D("6700.00"), function="Schlosser",
            flat_expenses=D("200.00"), flat_expenses_kind="small"))


# ── Prüfung 2b: die Befunde und ihre Wächter ─────────────────────────────────────────────

APRIL = date(2027, 4, 1)


def _bob(db, admin, company, start):
    from tests.factories import new_person
    from tests.test_lohn_d2a import _facts, _home
    bob = new_person(db, "employee", company=company.object_id, date_of_birth=date(1990, 1, 1))
    _facts(db, admin, bob)
    _home(db, bob)
    employment.add_contract(db, admin, bob, ContractIn(
        valid_from=start, weekly_minutes=2550, workdays=[0, 1, 2, 3, 4], service_from=start,
        monthly_wage=D("6700.00"), function="Schlosser"))
    db.flush()
    return bob


def _confirm(db, admin, person, day):
    doc = _receipt(db, person, person)
    return payroll_time.confirm_expense(db, admin, person, doc.object_id,
                                        payroll_time.ExpenseIn(D("50.00"), "travel", day))


def test_k1_an_expense_never_lands_in_a_filed_month(db, office, clock):  # noqa: F811
    """Bug-Form (a): Vormonat UND laufender Monat stehen in einer Datei → der nächste Monat."""
    company, admin, anna = office
    clock["t"] = at(2027, 2, 9)
    _release(db, admin, company, JAN)
    _release(db, admin, company, FEB)
    payroll.make_file(db, admin, company.object_id, FEB)
    clock["t"] = at(2027, 3, 9)
    _release(db, admin, company, MARCH)
    payroll.make_file(db, admin, company.object_id, MARCH)
    clock["t"] = at(2027, 3, 28)
    assert _confirm(db, admin, anna, date(2027, 3, 20)).month == APRIL
    with pytest.raises(Conflict):                                   # das Tor: _not_filed
        pay_slips.not_filed(db, anna, MARCH)


def test_k1_a_new_hire_gets_the_expense_in_the_month_with_a_contract(db, office, clock):  # noqa: F811
    """Bug-Form (b): Eintritt im März, der Vormonat hat keinen Vertrag → März, nicht Februar."""
    company, admin, anna = office
    clock["t"] = at(2027, 3, 1)
    bob = _bob(db, admin, company, MARCH)
    clock["t"] = at(2027, 3, 5)
    assert _confirm(db, admin, bob, date(2027, 3, 4)).month == MARCH
    # Gegenprobe: wer im Vormonat angestellt war, bekommt den Vormonat (noch in keiner Datei).
    assert _confirm(db, admin, anna, date(2027, 2, 26)).month == FEB


def test_a_receipt_is_confirmed_once_even_by_the_database(db, office, clock):  # noqa: F811
    from sqlalchemy.exc import IntegrityError
    company, admin, anna = office
    line = _confirm(db, admin, anna, date(2027, 1, 18))
    db.flush()
    with db.begin_nested():                                         # Gegenprobe: andere Art geht
        db.add(PayLine(person_object_id=anna.object_id, month=JAN, art="correction", amount=D(1),
                       reason="x", document_id=line.document_id))
        db.flush()
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(PayLine(person_object_id=anna.object_id, month=JAN, art="expenses", amount=D(1),
                       reason="x", document_id=line.document_id))
        db.flush()


def test_w1_payouts_on_the_same_day_count_together(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _paid_january(db, admin, anna, clock)
    clock["t"] = at(2027, 1, 29, 16)
    _entry(db, admin, anna, kind="booking", art="payout", day=date(2027, 1, 29), minutes=-14 * 60,
           note="A")
    with pytest.raises(Invalid) as e:
        _entry(db, admin, anna, kind="booking", art="payout", day=date(2027, 1, 29),
               minutes=-14 * 60, note="B")
    assert e.value.field == "minutes" and "beträgt nur 0:00 h" in e.value.detail
    # Gegenprobe: ein Übertrag am selben Tag zählt ebenso mit – danach geht es.
    _entry(db, admin, anna, kind="booking", art="transfer", day=date(2027, 1, 29), minutes=14 * 60,
           note="Nachtrag")
    _entry(db, admin, anna, kind="booking", art="payout", day=date(2027, 1, 29), minutes=-14 * 60,
           note="B")


def test_w1_a_backdated_payout_never_breaks_a_later_one(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _paid_january(db, admin, anna, clock)
    clock["t"] = at(2027, 1, 29, 16)
    _entry(db, admin, anna, kind="booking", art="payout", day=date(2027, 1, 29), minutes=-14 * 60,
           note="A")
    with pytest.raises(Invalid) as e:
        _entry(db, admin, anna, kind="booking", art="payout", day=date(2027, 1, 27),
               minutes=-14 * 60, note="B")
    assert "Auszahlung vom 29.01.2027" in e.value.detail and "höchstens 0:00 h" in e.value.detail
    with pytest.raises(Invalid) as e:                               # ein Tag in der Zukunft
        _entry(db, admin, anna, kind="booking", art="payout", day=date(2027, 1, 30),
               minutes=-60, note="C")
    assert e.value.field == "day"


def test_w2_pay_events_are_in_the_admins_history_only(db, office, clock):  # noqa: F811
    from tests.factories import new_person
    company, admin, anna = office
    other = new_person(db, "employee", company=company.object_id)
    _confirm(db, admin, anna, date(2027, 1, 18))
    db.flush()
    def shown(viewer):
        return str(history.page(db, anna.object_id, viewer).model_dump())
    assert "pay.expense_ok" in shown(admin)                          # Gegenprobe: es steht da
    assert "pay.expense_ok" not in shown(other) and "pay.expense_ok" not in shown(anna)


def test_w2_any_pay_event_is_hidden_by_its_prefix(db, office, clock):  # noqa: F811
    """Ein Ereignis ``pay.*``, das keine Liste kennt, ist trotzdem verborgen."""
    from app.services import log
    from tests.factories import new_person
    company, admin, anna = office
    other = new_person(db, "employee", company=company.object_id)
    log.event(db, "pay.neu_erfunden", anna.object_id, {"x": 1})
    log.event(db, "payroll_like", anna.object_id, {"x": 1})          # kein «pay.» – sichtbar
    db.flush()
    seen = str(history.page(db, anna.object_id, other).model_dump())
    assert "pay.neu_erfunden" not in seen and "payroll_like" in seen


def test_w3_a_payout_is_voided_the_ordinary_way(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _paid_january(db, admin, anna, clock)
    clock["t"] = at(2027, 1, 29, 16)
    _entry(db, admin, anna, kind="booking", art="payout", day=date(2027, 1, 29), minutes=-10 * 60,
           note="Auszahlung")
    view = time_view.view(db, admin, anna, "2027-01")
    payout = next(b for b in view.bookings if b.art == "payout")
    transfer = next(b for b in view.bookings if b.art == "transfer")
    assert payout.voidable and not transfer.voidable
    with pytest.raises(Invalid):                                     # Gegenprobe: kein Übertrag
        _entry(db, admin, anna, kind="void", replaces_id=transfer.id)
    with pytest.raises(Exception):                                   # nur wer bucht
        _entry(db, anna, anna, kind="void", replaces_id=payout.id)
    _entry(db, admin, anna, kind="void", replaces_id=payout.id)
    clock["t"] = at(2027, 2, 9)
    assert "overtime" not in earned(_one(db, admin, company, FEB))


def test_w3_a_payout_in_a_filed_slip_is_not_voided(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _paid_january(db, admin, anna, clock)
    clock["t"] = at(2027, 1, 29, 16)
    _entry(db, admin, anna, kind="booking", art="payout", day=date(2027, 1, 29), minutes=-10 * 60,
           note="Auszahlung")
    book = time_book.load(db, anna)
    row = next(r for r in book.live if r.art == "payout")
    assert time_entries._payout_void_problem(book, admin, row) is None
    book.filed = {FEB}                    # (die 7-Tage-Regel schliesst den Tag sonst vorher)
    assert time_entries._payout_void_problem(book, admin, row).code == "filed"
    assert not time_entries.voidable(book, admin, row, date(2027, 1, 29))


def test_months_are_released_in_order(db, office, clock):  # noqa: F811
    company, admin, anna = office
    clock["t"] = at(2027, 2, 9)
    with pytest.raises(Conflict) as e:
        _release(db, admin, company, FEB)
    assert e.value.code == "order" and "zuerst Januar 2027" in e.value.detail
    _release(db, admin, company, JAN)
    _release(db, admin, company, FEB)


def test_the_first_month_of_a_new_hire_is_free(db, office, clock):  # noqa: F811
    company, admin, anna = office
    clock["t"] = at(2027, 2, 1)
    bob = _bob(db, admin, company, FEB)
    clock["t"] = at(2027, 2, 9)
    shown = {p.person.object_id: p.checksum for p in payroll.preview(db, admin, company.object_id, FEB)}
    payroll.release(db, admin, company.object_id, FEB, {bob.object_id: shown[bob.object_id]})
    assert payroll.order_problem(db, anna, company.object_id, FEB) is not None


def test_sickness_after_an_exit_reads_the_contract_of_the_sick_days(db, office, clock):  # noqa: F811
    """Austritt am 22.2., Wiedereintritt am 1.3.: am letzten Tag von M−1 gilt kein Lohnvertrag –
    die Skala nimmt den Vertrag der kranken Tage (Dienstbeginn 1.1.), keine Lücke."""
    company, admin, anna = office
    clock["t"] = at(2027, 2, 15, 15)
    _entry(db, anna, anna, kind="absence", art="krank", day=date(2027, 2, 15), until=date(2027, 2, 19))
    staff_facts.write(db, admin, anna, kind="notice",
                      value={"by": "fixed_end", "requested_exit": "2027-02-21"},
                      valid_from=date(2027, 2, 15))
    db.flush()
    assert leaving.exit_day(db, anna) == date(2027, 2, 21)
    employment.add_contract(db, admin, anna, ContractIn(
        valid_from=MARCH, weekly_minutes=2550, workdays=[0, 1, 2, 3, 4], service_from=MARCH,
        monthly_wage=D("6700.00"), function="Schlosser"))
    db.flush()
    book = time_book.load(db, anna)
    sick = payroll_time._sick(book, [], FEB)
    assert sick is not None and sick.service_from == JAN


def test_one_reading_of_the_allowance_claim():
    """``allowances_on`` liest denselben Anspruch wie der Monat (``payroll_time.month_claim``)."""
    from tests.test_lohn_d2a_rechnung import _fact_row

    class R:
        allowance_child, allowance_education = D(215), D(268)
    rows = [_fact_row(1, "child", "k1", date(2015, 5, 4), {"first_name": "Lea", "born": "2015-05-04"}),
            _fact_row(2, "allowance", "k1", JAN, {"kind": "child", "until": "2027-02-15"})]
    assert payroll_time.allowances_on(rows, R, date(2027, 1, 28)) == D(215)
    assert payroll_time.allowances_on(rows, R, date(2027, 2, 16)) == D(215)   # der ganze Februar
    assert payroll_time.allowances_on(rows, R, date(2027, 3, 1)) == D(0)
    assert [a.end for a in payroll._allowances(rows, FEB)] == [date(2027, 2, 28)]


def test_the_grade_of_a_day_is_minutes_over_the_daily_soll():
    from types import SimpleNamespace
    c = SimpleNamespace(workdays=0b11111, weekly_minutes=2520)
    assert payroll_time.grade(c, SimpleNamespace(minutes=252)) == D("0.5")
    assert payroll_time.grade(c, SimpleNamespace(minutes=None)) == D(1)
    assert payroll_time.grade(c, SimpleNamespace(minutes=9999)) == D(1)


# ── Was die Oberfläche liest: Anmeldungen, Zeit an der Abrechnung, gelesene Quittung ──────────

def test_the_pay_view_names_each_open_registration_for_the_admin_only(db, office, clock):  # noqa: F811
    company, admin, anna = office
    clock["t"] = at(2027, 1, 12)
    _entry(db, anna, anna, kind="absence", art="militaer", day=date(2027, 1, 11),
           until=date(2027, 1, 15))
    root = time_book.load(db, anna).live[-1].id
    [reg] = payroll_view.person(db, admin, anna)["registrations"]
    assert (reg["kind"], reg["part"], reg["task"]) == ("eo", f"staff:eo-{root}",
                                                       f"pay-eo:{anna.object_id}:{root}")
    assert (reg["day"], reg["until"], reg["art"]) == (date(2027, 1, 11), date(2027, 1, 15), "militaer")
    assert reg["task"] in {x.key for x in tasks.collect(db)}          # dieselbe Lesart wie die Aufgabe
    assert payroll_view.person(db, anna, anna)["registrations"] == []  # die Person sieht sie nicht
    doc, _ = documents.file(db, raw=b"%PDF-1.4\n" + uuid.uuid4().bytes, filename="eo.pdf",
                            mime="application/pdf", art="EO-Anmeldung", name="EO", source="file",
                            refs=[], actor=admin)
    fields.apply(db, actor=admin, doc=doc, object_id=anna.object_id, part=reg["part"],
                 field="staff.registration")
    db.flush()
    assert payroll_view.person(db, admin, anna)["registrations"] == []


def test_a_released_slip_carries_its_time_block_without_amounts(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _paid_january(db, admin, anna, clock)
    clock["t"] = at(2027, 2, 9)
    _release(db, admin, company, JAN)
    _release(db, admin, company, FEB)
    slips = payroll_view.person(db, anna, anna)["slips"]
    feb = next(s for s in slips if s["month"] == "2027-02")
    assert feb["time"]["month"] == "2027-01-01" and feb["time"]["account"] == 14 * 60
    assert not any(k in feb["time"] for k in ("amount", "gross", "net"))


def test_a_receipt_keeps_what_was_read_in_a_fixed_form(db, office, monkeypatch):  # noqa: F811
    from app.services import ai, reading, requirements
    from tests.factories import new_person
    company, admin, anna = office
    got = {}

    def ask(*a, content, **k):
        got["prompt"] = content[-1]["text"]
        return reading.Read(art="Spesenquittung", name="SBB", text="", keywords_de=[], keywords_en=[],
                            numbers=[], facts=[reading.Fact(label="Zug", value="Bern")],
                            requirement=1, values=[reading.Fact(label="Gesamtbetrag", value="CHF 86.40"),
                                                   reading.Fact(label="MWST-Betrag", value="CHF 6.47"),
                                                   reading.Fact(label="Datum", value="18.01.2027")])
    monkeypatch.setattr(ai, "ask", ask)
    p = reading.propose(db, raw=_pdf(1), mime="application/pdf", actor=anna,
                        hint=f"pay.expense:{anna.object_id}")
    assert "Quittung für Auslagen" in got["prompt"] and p.requirement == f"pay.expense:{anna.object_id}"
    assert payroll_time.expense_read(p.facts) == {"amount": "86.40", "vat": "6.47", "day": date(2027, 1, 18)}
    assert p.facts["Zug"] == "Bern"                                   # das Freie bleibt
    # Gegenprobe: ohne Hinweis keine Quittung; wer Annas Zeit nicht sieht, bekommt keine Form
    p = reading.propose(db, raw=_pdf(1), mime="application/pdf", actor=anna, hint=None)
    assert not (p.requirement or "").startswith("pay.expense") and "Gesamtbetrag" not in p.facts
    other = new_person(db, "employee")
    assert requirements.expense(db, other, f"pay.expense:{anna.object_id}") is None
    assert payroll_time.expense_read(None) == {"amount": None, "vat": None, "day": None}
    assert payroll_time.expense_read({"Datum": "kein Tag"}) == {"amount": None, "vat": None, "day": None}


@pytest.mark.parametrize("end, karenz", [("2027-12-31", False), ("2027-04-30", True)])
def test_a5_a_fixed_term_over_three_months_has_no_karenz(db, office, clock, end, karenz):  # noqa: F811
    """OR 324a Abs. 1: «für mehr als drei Monate eingegangen» – die Befristung (Kündigung
    ``fixed_end``) reicht bis in die Skala; bis drei Monate bleibt die Karenz."""
    company, admin, _ = office
    clock["t"] = at(2027, 2, 1)
    bob = _bob(db, admin, company, FEB)
    staff_facts.write(db, admin, bob, kind="notice", value={"by": "fixed_end", "requested_exit": end},
                      valid_from=FEB)
    db.flush()
    sick = payroll_time._sick(time_book.load(db, bob), [], FEB)
    assert sick.fixed_end == date.fromisoformat(end)
    from app.domain import payroll_time as pt
    assert pt.karenz_end(sick.service_from, sick.fixed_end) == (date(2027, 5, 1) if karenz else FEB)
