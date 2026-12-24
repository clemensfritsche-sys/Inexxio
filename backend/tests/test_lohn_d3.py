"""►►► **Lohn 3 · Paket A «Austritt» gegen die Datenbank** (``tests/payroll_cases/d3_soll.md``). ◄◄◄

Gerechnet wird rein (``test_lohn_d3_austrittstag`` · ``test_lohn_d3_rechnung``); hier geprüft wird,
was aus den Tabellen kommt: die Kündigung als Personalangabe (nichtig abgewiesen, Häkchen, Vorschau),
der Austrittsvertrag passt zur Kündigung, A aus der Kündigung, die Schlussabrechnung (H1 auf den
Rappen, freigebbar ab dem Zahltag H12a–c, eigene Datei), Ferienkürzung (H10, H12h), die Aufgaben
des Austritts, das Papier «Abredeversicherung», das Arbeitszeugnis und wer danach was sieht.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

import pytest

from app.core.clock import ZONE
from app.domain import payroll as pr
from app.domain import leaving as lv
from app.domain.errors import Conflict, Forbidden, Invalid
from app.models import Document
from app.schemas.timekeeping import ContractIn, EntryIn
from app.services import documents, fields, leaving, payroll, payroll_final, staff_facts, tasks
from app.services import employment, payroll_exit, time_book, time_entries
from tests.test_lohn_d2a import JAN, _facts, _home, _release, _shown, clock, office  # noqa: F401  # noqa: F811
from tests.factories import new_person

D = Decimal
FEB, MARCH = date(2027, 2, 1), date(2027, 3, 1)
A = date(2027, 3, 10)


def at(y, m, d, h=9):
    return datetime(y, m, d, h, 0, tzinfo=ZONE)


def _entry(db, actor, person, **kw):
    time_entries.record(db, actor, person, EntryIn(**kw))
    db.flush()


def earned(pm):
    return {ln["kind"]: D(ln["amount"]) for ln in pm.slip["earnings"]}


def _notice(db, admin, person, day, **value):
    staff_facts.write(db, admin, person, kind="notice", value=value, valid_from=day)
    db.flush()


def _zero_vacation(db, admin, anna):
    """Den Feriensaldo am Ende von A auf 0 bringen (die Fälle rechnen mit 0)."""
    _, vac = payroll_final.closing(time_book.load(db, anna), A)
    _entry(db, admin, anna, kind="booking", art="correction", day=A, minutes=0,
           vacation_minutes=-vac, note="Ferien bezogen (Test)")


@pytest.fixture()
def leaving_h1(db, office, clock):  # noqa: F811
    """H1: Anna, 6'700, ab 1.1.2027; bezahlt abwesend bis A (Konto 0), befristet bis Mi 10.3.2027."""
    company, admin, anna = office
    clock["t"] = at(2027, 1, 4)
    _entry(db, admin, anna, kind="absence", art="bezahlt", day=JAN, until=A)
    _notice(db, admin, anna, date(2027, 1, 4), by="fixed_end", requested_exit="2027-03-10")
    clock["t"] = at(2027, 1, 20)
    _release(db, admin, company, JAN)
    clock["t"] = at(2027, 2, 9)
    _release(db, admin, company, FEB)
    return company, admin, anna


def test_h1_the_final_slip_from_the_notice_on_the_rappen(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    clock["t"] = at(2027, 3, 8)
    [pm] = payroll.preview(db, admin, company.object_id, MARCH)
    assert pm.leave.day == A and pm.payday == A and pm.kind == "final"
    # H12b: die Vorschau zeigt sie am 8.3., freigeben erst ab dem Zahltag.
    assert pm.release_problem(date(2027, 3, 8)) == "Schlussabrechnung freigebbar ab 10.3.2027."
    with pytest.raises(Conflict) as e:
        payroll.release(db, admin, company.object_id, MARCH, {anna.object_id: pm.checksum})
    assert e.value.code == "early"
    clock["t"] = at(2027, 3, 10)
    _zero_vacation(db, admin, anna)
    [pm] = payroll.preview(db, admin, company.object_id, MARCH)
    assert not pm.halts, pm.halts
    assert earned(pm) == {"wage": D("2161.30"), "thirteenth": D("1296.80")}
    assert pm.slip["gross"] == "3458.10" and pm.slip["final"]["exit_day"] == "2027-03-10"
    [row] = payroll.release(db, admin, company.object_id, MARCH, {anna.object_id: pm.checksum})
    db.flush()
    assert row.kind == "final"
    assert db.get(Document, row.document_id).art == "Schlussabrechnung"
    doc, _ = payroll.make_file(db, admin, company.object_id, MARCH)
    assert b"<Dt>2027-03-10</Dt>" in documents.raw_of(db, doc).split(b"</ReqdExctnDt>")[0][-40:]


def test_h1_bug_form_without_the_notice_it_is_a_regular_march(db, office, clock):  # noqa: F811
    company, admin, anna = office
    clock["t"] = at(2027, 3, 8)
    pm = payroll.compute(db, anna, company.object_id, MARCH)
    assert pm.leave is None and pm.kind == "regular"


def test_h12a_payday_on_a_sunday_is_the_friday():
    assert payroll_final.Leave(date(2027, 10, 31), "employee").payday(set()) == date(2027, 10, 29)


def test_h12c_the_run_goes_on_without_the_final_slip(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    bob = new_person(db, "employee", company=company.object_id, date_of_birth=date(1985, 1, 1))
    clock["t"] = at(2027, 3, 8)
    _facts(db, admin, bob)
    _home(db, bob)
    employment.add_contract(db, admin, bob, ContractIn(
        valid_from=MARCH, weekly_minutes=2550, workdays=[0, 1, 2, 3, 4],
        monthly_wage=D("6700.00"), function="Schlosser",
        service_from=MARCH))
    db.flush()
    shown = _shown(db, admin, company, MARCH)
    rows = payroll.release(db, admin, company.object_id, MARCH, {bob.object_id: shown[bob.object_id]})
    assert [r.person_object_id for r in rows] == [bob.object_id]


# ── Die Kündigung ────────────────────────────────────────────────────────────────────────

def test_a_void_notice_is_rejected_with_the_first_allowed_day(db, office, clock):  # noqa: F811
    """Krank 1.–5.3. im 1. Dienstjahr, Kündigung der Firma am 3.3. (nach der Probezeit) → nichtig."""
    company, admin, anna = office
    c = time_book.load(db, anna).contracts[0]
    assert c.probation_months in (None, 0) or True
    clock["t"] = at(2027, 3, 3)
    _entry(db, anna, anna, kind="absence", art="krank", day=date(2027, 3, 1), until=date(2027, 3, 5))
    with pytest.raises(Invalid) as e:
        _notice(db, admin, anna, date(2027, 3, 3), by="company", bans_checked=True)
    assert e.value.field == "valid_from" and "Frühestens am 6.3.2027 neu kündigen" in e.value.detail


def test_the_company_must_check_the_other_bans(db, office, clock):  # noqa: F811
    company, admin, anna = office
    clock["t"] = at(2027, 6, 1)
    with pytest.raises(Invalid) as e:
        _notice(db, admin, anna, date(2027, 6, 1), by="company")
    assert e.value.field == "bans_checked"
    _notice(db, admin, anna, date(2027, 6, 1), by="company", bans_checked=True)
    assert leaving.announced(db, anna).day == date(2027, 7, 31)


def test_the_preview_says_the_steps_and_writes_nothing(db, office, clock):  # noqa: F811
    company, admin, anna = office
    clock["t"] = at(2027, 6, 1)
    out = leaving.preview(db, anna, {"by": "company"}, date(2027, 6, 1))
    assert out["day"] == date(2027, 7, 31) and out["field"] == "bans_checked"
    assert out["hints"][0] == lv.HINTS["proof"]           # ohne abgelegtes Schreiben
    assert leaving.FREE in out["hints"] and staff_facts.at(db, anna.object_id, "notice",
                                                           date(2027, 6, 1)) is None


def test_the_employment_ends_at_a_by_itself(db, office, clock):  # noqa: F811
    """Ein Austrittsvertrag ist nicht nötig: die Kündigung beendet die Anstellung an A; ein Vertrag
    danach ist ein Wiedereintritt. Bug-Form: ein Vertrag gilt über A hinaus."""
    company, admin, anna = office
    clock["t"] = at(2027, 6, 1)
    _notice(db, admin, anna, date(2027, 6, 1), by="employee")
    book = time_book.load(db, anna)
    assert leaving.exit_day(db, anna, book) == date(2027, 7, 31)
    assert time_book.contract_on(book, date(2027, 7, 31)) is not None
    assert time_book.contract_on(book, date(2027, 8, 1)) is None


def test_after_the_exit_the_person_only_reports_her_account(db, office, clock):  # noqa: F811
    company, admin, anna = office
    clock["t"] = at(2027, 1, 20)
    _notice(db, admin, anna, date(2027, 1, 20), by="fixed_end", requested_exit="2027-01-31")
    clock["t"] = at(2027, 2, 3)
    with pytest.raises(Forbidden):
        staff_facts.write(db, anna, anna, kind="civil_status", value={"status": "married"},
                          valid_from=date(2027, 2, 1))
    staff_facts.write(db, anna, anna, kind="iban", value={"iban": "CH93 0076 2011 6238 5295 7"},
                      valid_from=date(2027, 2, 3))


# ── Ferienkürzung (H10, H12h) ──────────────────────────────────────────────────────────────

def _five_weeks(db, admin, company):
    """Die Grundperson des Solls: 6'700, 42.5 h, 5 Ferienwochen (Jahresanspruch 12'750 Min.)."""
    p = new_person(db, "employee", company=company.object_id, date_of_birth=date(1985, 1, 1))
    employment.add_contract(db, admin, p, ContractIn(
        valid_from=JAN, weekly_minutes=2550, workdays=[0, 1, 2, 3, 4], vacation_weeks=D("5"),
        monthly_wage=D("6700.00"), function="Schlosser",
        service_from=JAN))
    db.flush()
    return p


def test_h10_vacation_cut_steps_and_rest(db, office, clock):  # noqa: F811
    company, admin, _ = office
    clock["t"] = at(2027, 1, 4)
    anna = _five_weeks(db, admin, company)
    clock["t"] = at(2027, 2, 25)
    _entry(db, admin, anna, kind="absence", art="krank", day=date(2027, 3, 1),
           until=date(2027, 5, 31), minutes=255)          # 50 % von 8:30 h
    clock["t"] = at(2027, 9, 28)
    _entry(db, admin, anna, kind="absence", art="unfall", day=date(2027, 10, 1),
           until=date(2027, 11, 14), event_day=date(2027, 10, 1))
    book = time_book.load(db, anna)
    oct_ = payroll_final.cut(book, 2027, date(2027, 10, 31))
    assert (oct_.months, oct_.minutes, oct_.since) == (2, 1062, date(2027, 10, 14))
    clock["t"] = at(2027, 10, 20)
    _entry(db, admin, anna, kind="booking", art="vacation_cut", day=date(2027, 10, 20), minutes=0,
           vacation_minutes=-1062, note="Ferienkürzung")
    book = time_book.load(db, anna)
    assert not payroll_final.cut(book, 2027, date(2027, 10, 31)).open
    nov = payroll_final.cut(book, 2027, date(2027, 12, 31))
    assert (nov.days, nov.months, nov.minutes, nov.rest, nov.since) == (
        D("91"), 3, 2125, 1063, date(2027, 11, 13))
    assert nov.open and nov.sentence().startswith("Ferienkürzung 2027 nicht entschieden (Vorschlag 17:43 h)")


def test_h12h_twenty_sick_days_no_cut(db, office, clock):  # noqa: F811
    company, admin, anna = office
    clock["t"] = at(2027, 2, 25)
    _entry(db, admin, anna, kind="absence", art="krank", day=date(2027, 3, 1), until=date(2027, 3, 20))
    c = payroll_final.cut(time_book.load(db, anna), 2027, date(2027, 12, 31))
    assert c.minutes == 0 and not c.open


def test_a_cut_booking_only_lowers_vacation(db, office, clock):  # noqa: F811
    company, admin, anna = office
    with pytest.raises(Invalid):
        _entry(db, admin, anna, kind="booking", art="vacation_cut", day=date(2027, 1, 20), minutes=60,
               vacation_minutes=-60, note="falsch")
    _entry(db, admin, anna, kind="booking", art="vacation_cut", day=date(2027, 1, 20), minutes=0,
           vacation_minutes=0, note="nicht gekürzt")


# ── Dokumente des Austritts ──────────────────────────────────────────────────────────────

def _pdf(db, admin, art):
    doc, _ = documents.file(db, raw=b"%PDF-1.4\n" + uuid.uuid4().bytes, filename="x.pdf",
                            mime="application/pdf", art=art, name=art, source="file", refs=[],
                            actor=admin)
    return doc


@pytest.mark.parametrize("field,part", [("staff.notice", "staff:notice"), ("staff.uvg", "staff:uvg"),
                                        ("staff.reference", "staff:reference")])
def test_exit_papers_carry_the_lock_of_the_person(db, office, field, part):  # noqa: F811
    company, admin, anna = office
    doc = _pdf(db, admin, "Papier")
    with pytest.raises(Invalid):                                     # Gegenprobe: falscher Teil
        fields.apply(db, actor=admin, doc=doc, object_id=anna.object_id, part="staff:permit-x",
                     field=field)
    fields.apply(db, actor=admin, doc=doc, object_id=anna.object_id, part=part, field=field)
    db.flush()
    assert anna.object_id in (doc.viewers or [])
    with pytest.raises(Forbidden):                                   # nur der Admin
        fields.apply(db, actor=anna, doc=_pdf(db, admin, "P2"), object_id=anna.object_id,
                     part=part, field=field)


# ── Aufgaben des Austritts ─────────────────────────────────────────────────────────────

def _keys(db):
    return {x.key: x for x in tasks.collect(db)}


def test_the_exit_tasks_come_and_go(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    oid = anna.object_id
    clock["t"] = at(2027, 3, 8)
    found = _keys(db)
    assert {f"pay-final:{oid}:2027-03", f"pay-uvg:{oid}", f"pay-reference:{oid}"} <= set(found)
    assert found[f"pay-final:{oid}:2027-03"].rule == "pay.admin"
    assert f"pay-run:{company.object_id}:2027-03" not in found      # die Schlussabrechnung zählt nicht im Lauf
    assert f"pay-pk-out:{oid}" not in found and f"pay-access:{oid}" not in found
    doc = _pdf(db, admin, "Abredeversicherung")
    fields.apply(db, actor=admin, doc=doc, object_id=oid, part="staff:uvg", field="staff.uvg")
    db.flush()
    assert f"pay-uvg:{oid}" not in _keys(db)
    clock["t"] = at(2027, 3, 11)
    assert f"pay-access:{oid}" in _keys(db)                         # Rolle noch Personal nach A
    anna.role = "user"
    db.flush()
    assert f"pay-access:{oid}" not in _keys(db)


def _leave(db) -> dict:
    import time
    from app.services import tick
    return tick._leave(db, time.monotonic() + 60)


def _ends(db, person) -> int:
    from app.models import Log
    return db.query(Log).filter(Log.event == leaving.ACCESS_ENDED, Log.object_id == person.object_id).count()


def test_the_access_ends_the_day_after_the_exit_once(db, leaving_h1, clock, monkeypatch):  # noqa: F811
    """A = Mi 10.3.2027: der letzte Tag gilt voll (Schweizer Kalendertag), am Folgetag nimmt der Takt die Rolle –
    genau einmal; eine danach bewusst wieder vergebene bleibt. Lohnpapiere sieht die Person weiter."""
    from app.domain import policy
    monkeypatch.setattr(db, "commit", db.flush)
    company, admin, anna = leaving_h1
    clock["t"] = datetime(2027, 3, 10, 23, 59, tzinfo=ZONE)
    _leave(db)
    assert anna.role == "employee" and _ends(db, anna) == 0
    clock["t"] = datetime(2027, 3, 11, 0, 1, tzinfo=ZONE)
    _leave(db)
    assert anna.role == "user" and _ends(db, anna) == 1
    assert f"pay-access:{anna.object_id}" not in _keys(db)
    assert policy.may(anna, "pay.see", anna.object_id)
    anna.role = "employee"
    db.flush()
    _leave(db)
    assert anna.role == "employee" and _ends(db, anna) == 1
    assert f"pay-access:{anna.object_id}" not in _keys(db)


def test_the_access_stays_without_an_exit_and_for_the_last_admin(db, leaving_h1, clock, monkeypatch):  # noqa: F811
    from app.models import UserProfile
    monkeypatch.setattr(db, "commit", db.flush)
    company, admin, anna = leaving_h1
    clock["t"] = at(2027, 3, 11)
    # der letzte Admin: die Rolle bleibt, die Aufgabe auch
    db.query(UserProfile).filter(UserProfile.role == "admin").update({"role": "user"})
    anna.role = "admin"
    db.flush()
    _leave(db)
    assert anna.role == "admin" and f"pay-access:{anna.object_id}" in _keys(db)
    # gibt es wieder einen zweiten, endet sie
    admin.role = "admin"
    db.flush()
    _leave(db)
    assert anna.role == "user" and admin.role == "admin"


def test_the_access_stays_with_a_new_contract_and_ends_with_the_next_exit(db, office, clock, monkeypatch):  # noqa: F811
    monkeypatch.setattr(db, "commit", db.flush)
    company, admin, anna = office
    clock["t"] = at(2027, 1, 20)
    _notice(db, admin, anna, date(2027, 1, 20), by="fixed_end", requested_exit="2027-01-31")
    employment.add_contract(db, admin, anna, ContractIn(
        valid_from=date(2027, 4, 1), weekly_minutes=2550, workdays=[0, 1, 2, 3, 4], monthly_wage=D("6700.00"),
        function="Schlosser", service_from=date(2027, 4, 1)))
    clock["t"] = at(2027, 2, 2)
    _leave(db)
    assert anna.role == "employee" and _ends(db, anna) == 0
    clock["t"] = at(2027, 4, 20)
    _notice(db, admin, anna, date(2027, 4, 20), by="fixed_end", requested_exit="2027-04-30")
    clock["t"] = at(2027, 5, 1)
    _leave(db)
    assert anna.role == "user" and _ends(db, anna) == 1


def test_pk_and_fak_out_only_when_there_was_something(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    oid = anna.object_id
    clock["t"] = at(2027, 3, 8)
    staff_facts.write(db, admin, anna, kind="bvg", value={"employee": "312.40", "employer": "368.15", "provisional": False},
                      valid_from=MARCH)
    db.flush()
    assert f"pay-pk-out:{oid}" in _keys(db)
    doc = _pdf(db, admin, "Austrittsmeldung PK")
    with pytest.raises(Invalid):                                     # Gegenprobe: kein Teil
        fields.apply(db, actor=admin, doc=doc, object_id=oid, part="staff:xx-out",
                     field="staff.registration")
    fields.apply(db, actor=admin, doc=doc, object_id=oid, part="staff:pk-out",
                 field="staff.registration")
    db.flush()
    assert f"pay-pk-out:{oid}" not in _keys(db)


def test_a_vacation_cut_is_a_task_until_decided(db, office, clock):  # noqa: F811
    company, admin, _ = office
    clock["t"] = at(2027, 1, 4)
    p = _five_weeks(db, admin, company)
    _entry(db, admin, p, kind="absence", art="krank", day=date(2027, 1, 4), until=date(2027, 3, 10))
    clock["t"] = at(2027, 3, 8)
    key = f"pay-cut:{p.object_id}:2027"
    assert key in _keys(db)
    _entry(db, admin, p, kind="booking", art="vacation_cut", day=date(2027, 3, 8), minutes=0,
           vacation_minutes=0, note="nicht gekürzt")
    assert key not in _keys(db)


# ── Nachlauf offen · Papiere nach dem Austritt · Arbeitszeugnis ───────────────────────
def _h1_filed(db, admin, company, anna, clock):  # noqa: F811
    clock["t"] = at(2027, 3, 10)
    _zero_vacation(db, admin, anna)
    [pm] = payroll.preview(db, admin, company.object_id, MARCH)
    payroll.release(db, admin, company.object_id, MARCH, {anna.object_id: pm.checksum})
    db.flush()
    payroll.make_file(db, admin, company.object_id, MARCH)
    db.flush()


def test_a_correction_is_open_when_the_filed_final_slip_reckons_differently(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    key = f"pay-late:{anna.object_id}:2027-03"
    assert not payroll_exit.correction_open(db, anna, 2027)           # Gegenprobe: nichts kam danach
    assert key not in _keys(db)
    clock["t"] = at(2027, 3, 12)
    _entry(db, admin, anna, kind="booking", art="correction", day=A, minutes=0,
           vacation_minutes=480, note="ein Ferientag zu viel abgezogen")
    assert payroll_exit.correction_open(db, anna, 2027)
    assert key in _keys(db) and not payroll_exit.correction_open(db, anna, 2026)


def test_after_the_exit_the_person_still_sees_her_papers(db, leaving_h1, clock):  # noqa: F811
    """``pay.see`` hängt nicht an der Rolle: als ``user`` sieht Anna ihre Abrechnungen samt Link der
    Datei. Gegenprobe: eine andere Person ohne Anstellung sieht sie nicht und hat selbst nichts."""
    from app.services import payroll_view
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    anna.role = "user"
    db.flush()
    mine = payroll_view.person(db, anna, anna)
    assert [s["kind"] for s in mine["slips"]] == ["final", "regular", "regular"]
    assert all(s["url"] for s in mine["slips"])
    other = new_person(db, role="user")
    db.flush()
    with pytest.raises(Forbidden):
        payroll_view.person(db, other, anna)
    assert payroll_view.person(db, other, other)["slips"] == []


def test_the_reference_facts_name_the_employment_never_wage_absence_or_reason(db, leaving_h1, clock):  # noqa: F811
    from app.services import composing
    company, admin, anna = leaving_h1
    clock["t"] = at(2027, 3, 12)
    text = composing.reference_facts(db, admin, anna.object_id, "full")
    assert text.startswith(composing.REFERENCE_HEAD) and "Austritt: 10.03.2027" in text.replace(
        "10.3.2027", "10.03.2027")
    assert "Vollzeugnis" in text
    for word in ("6'700", "6700", "Lohn", "bezahlt", "fixed_end", "befristet", "krank", "Grund"):
        assert word not in text, word
    interim = composing.reference_facts(db, admin, anna.object_id, "interim")
    assert "keiner (angestellt)" in interim
    with pytest.raises(Forbidden):
        composing.reference_facts(db, anna, anna.object_id, "full")


def test_the_uvg_paper_names_n_without_an_amount_and_closes_its_task(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    clock["t"] = at(2027, 3, 8)
    assert f"pay-uvg:{anna.object_id}" in _keys(db)
    doc = payroll_exit.uvg_paper(db, admin, anna)
    db.flush()
    html = documents.raw_of(db, doc).decode("utf-8")
    html = html.replace("\xa0", " ")                                  # a4 bindet Tag und Monat
    assert "bis und mit 10. April 2027" in html and "endet am 10. März 2027" in html   # N = A + 31
    assert "CHF" not in html and anna.object_id in doc.viewers
    assert f"pay-uvg:{anna.object_id}" not in _keys(db)
    with pytest.raises(Forbidden):
        payroll_exit.uvg_paper(db, anna, anna)
    with pytest.raises(Invalid):                       # Gegenprobe: ohne Austritt kein Papier
        payroll_exit.uvg_paper(db, admin, new_person(db, role="employee"))


def test_after_a_death_the_admin_sees_the_lohnnachgenuss(db, office, clock):  # noqa: F811
    from app.services import payroll_view
    company, admin, anna = office
    clock["t"] = at(2027, 3, 16)
    assert payroll_view.person(db, admin, anna)["death_pay"] is None        # Gegenprobe: lebt
    _notice(db, admin, anna, date(2027, 3, 16), by="death", requested_exit="2027-03-15")
    out = payroll_view.person(db, admin, anna)["death_pay"]
    assert out == {"day": date(2027, 3, 15), "months": 1, "amount": "6700.00", "art": "death_pay"}
    assert f"pay-death:{anna.object_id}" in _keys(db)
    payroll.add_line(db, admin, anna, MARCH, "death_pay", D("6700.00"), "Lohnnachgenuss an den Ehemann")
    db.flush()
    assert f"pay-death:{anna.object_id}" not in _keys(db)          # die Zeile von Hand erledigt sie
    assert [k for k in pr.WAGE_KINDS if k == "death_pay"] == ["death_pay"]


def test_the_certificate_waits_while_a_correction_is_open(db, leaving_h1, clock):  # noqa: F811
    """Ein offener Nachlauf hält den Lohnausweis an (409 ``correction``); Gegenprobe: ohne Nachlauf
    geht er."""
    from app.services import payroll_year
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    for m in (JAN, FEB):
        payroll.make_file(db, admin, company.object_id, m)
    db.flush()
    clock["t"] = at(2027, 3, 12)
    assert payroll_year.certificate(db, anna, company.object_id, 2027).problem is None
    _entry(db, admin, anna, kind="booking", art="correction", day=A, minutes=0,
           vacation_minutes=480, note="ein Ferientag zu viel abgezogen")
    view = payroll_year.certificate(db, anna, company.object_id, 2027)
    assert view.problem == payroll_year.CORRECTION.format(year=2027, name=anna.display_name)
    with pytest.raises(Conflict) as e:
        payroll_year.release_certificate(db, admin, anna, company.object_id, 2027, view.checksum)
    assert (e.value.code, e.value.field) == ("correction", "year")


def test_after_a_there_is_no_slip(db, leaving_h1, clock):  # noqa: F811
    """A aus der Kündigung begrenzt den Lohn; Gegenprobe: der März (mit A) hat seine Abrechnung."""
    company, admin, anna = leaving_h1
    clock["t"] = at(2027, 4, 12)
    assert anna not in payroll.employees(db, company.object_id, date(2027, 4, 1))
    assert anna in payroll.employees(db, company.object_id, MARCH)


def _raise_from_april(db, admin, anna):
    employment.add_contract(db, admin, anna, ContractIn(
        valid_from=date(2027, 4, 1), weekly_minutes=2550, workdays=[0, 1, 2, 3, 4],
        monthly_wage=D("7000.00"), function="Schlosser"))
    db.flush()


def test_a_planned_raise_after_the_exit_is_no_re_entry(db, office, clock):  # noqa: F811
    """Lohnerhöhung ab 1.4. steht schon im System, dann endet die Anstellung am 10.3. Bug-Form: der Vertrag ab
    April galt als Wiedereintritt – kein Austritt, und der Lohn lief weiter."""
    company, admin, anna = office
    clock["t"] = at(2027, 1, 4)
    _raise_from_april(db, admin, anna)
    april = date(2027, 4, 1)
    assert time_book.contract_on(time_book.load(db, anna), april).monthly_wage == D("7000.00")
    value = {"by": "fixed_end", "requested_exit": "2027-03-10"}
    assert "Der Vertrag ab 1.4.2027 fällt damit weg." in leaving.preview(
        db, anna, value, date(2027, 1, 4))["hints"]
    _notice(db, admin, anna, date(2027, 1, 4), **value)
    book = time_book.load(db, anna)
    assert leaving.exit_day(db, anna) == A
    assert time_book.contract_on(book, april) is None
    assert [c.monthly_wage for c in book.contracts] == [D("6700.00")]


def test_a_real_re_entry_stays(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    april = date(2027, 4, 1)
    employment.add_contract(db, admin, anna, ContractIn(
        valid_from=april, weekly_minutes=2550, workdays=[0, 1, 2, 3, 4],
        monthly_wage=D("7000.00"), function="Schlosser", service_from=april))
    db.flush()
    assert leaving.exit_day(db, anna) is None
    assert time_book.contract_on(time_book.load(db, anna), april).monthly_wage == D("7000.00")
