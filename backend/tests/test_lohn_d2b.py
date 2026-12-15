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
from app.services import documents, fields, payroll, payroll_time, payroll_view, tasks, time_view
from app.services import timekeeping as t
from tests.test_lohn_d2a import JAN, _release, clock, office  # noqa: F401 – die Fixtures

D = Decimal
FEB, MARCH = date(2027, 2, 1), date(2027, 3, 1)


def at(y, m, d, h=9):
    return datetime(y, m, d, h, 0, tzinfo=ZONE)


def _entry(db, actor, person, **kw):
    t.record(db, actor, person, EntryIn(**kw))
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


# ── Unfall über den Monatswechsel (G6, ohne Kinderzulage) ──────────────────────────────

def test_accident_over_the_month_change_pays_each_day_once(db, office, clock):  # noqa: F811
    company, admin, anna = office
    clock["t"] = at(2027, 1, 28, 15)
    _entry(db, anna, anna, kind="absence", art="unfall", day=date(2027, 1, 28),
           until=date(2027, 2, 14), event_day=date(2027, 1, 28))
    clock["t"] = at(2027, 2, 9)
    feb = _one(db, admin, company, FEB)
    assert not feb.halts, feb.halts
    # 6'700 × 13 = 87'100 ÷ 365 × 80 % = 190.90 je Tag; Januar: 1.40 Tage entfallen, 1 Taggeld-Tag
    assert (earned(feb)["no_pay"], earned(feb)["accident_allowance"]) == (D("-302.60"), D("190.90"))
    assert D(feb.slip["sums"]["ahv_due"]) == D("6397.40")
    _release(db, admin, company, FEB)
    clock["t"] = at(2027, 3, 9)
    march = _one(db, admin, company, MARCH)
    assert (earned(march)["no_pay"], earned(march)["accident_allowance"]) == (
        D("-3350.00"), D("2672.60"))
    assert march.slip["time"]["absences"][0]["from"] == "2027-02-01"


def test_the_accident_task_is_done_with_the_registration(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _entry(db, anna, anna, kind="absence", art="unfall", day=date(2027, 1, 18),
           event_day=date(2027, 1, 16))
    root = t.load(db, anna).live[-1].id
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
    root = t.load(db, anna).live[-1].id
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
    old = t.load(db, anna).live[-1]
    _entry(db, anna, anna, kind="absence", replaces_id=old.id, until=date(2027, 1, 22))
    assert t.load(db, anna).live[-1].event_day == date(2027, 1, 16)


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


def test_overtime_arg_from_long_weeks(db, office, clock):  # noqa: F811
    """Zwei Wochen à 49 h (Woche 11.–17.1.: Mo–Fr 9.8 h) → 8 h Überzeit zuerst, mit 125 %."""
    company, admin, anna = office
    _paid_january(db, admin, anna, clock)
    for week in (11, 18):
        clock["t"] = at(2027, 1, week + 4, 20)
        for d in range(week, week + 5):
            day = date(2027, 1, d)
            # ein gestempelter Tag zählt statt der Absenz: zuerst die Absenz auf Stunden ersetzen
            _entry(db, admin, anna, kind="absence", art="bezahlt", day=day, minutes=1)
            _entry(db, admin, anna, kind="in", day=day, time="0600")
            _entry(db, admin, anna, kind="out", day=day, time="1548")
    clock["t"] = at(2027, 1, 29, 16)
    _entry(db, admin, anna, kind="booking", art="payout", day=date(2027, 1, 29), minutes=-20 * 60,
           note="Auszahlung")
    clock["t"] = at(2027, 2, 9)
    pm = _one(db, admin, company, FEB)
    assert D(pm.slip["sums"]["overtime_arg_hours"]) == D(8)
    assert earned(pm)["overtime_arg"] == D("394.10")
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
    assert "86" not in str(event.payload) and event.payload["kind"] == "travel"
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
        t.add_contract(db, admin, anna, ContractIn(
            valid_from=date(2027, 1, 18), pensum=D("100"), workdays=[0, 1, 2, 3, 4],
            company_object_id=company.object_id, monthly_wage=D("6700.00"), function="Schlosser",
            arg_group="industry", flat_expenses=D("200.00"), flat_expenses_kind="small"))
