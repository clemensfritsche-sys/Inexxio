"""►►► **Der Nachlauf zur Schlussabrechnung** (Soll ``tests/payroll_cases/d3_soll.md`` §1.10, §6, H11). ◄◄◄

Die eine Regel hinter allem: **bisherige Abrechnungen + Nachläufe = die Schlussabrechnung, wie sie heute wäre** –
je Lohnart, je Beitrag, je Jahressumme, auf den Rappen (``_whole``).
"""

from collections import defaultdict
from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace

import pytest

from app.domain import payroll_late as pl
from app.domain import payroll as pr
from app.domain.errors import Conflict, Invalid
from app.models import Document, PayLine
from app.schemas.timekeeping import ContractIn
from app.services import (address_book, costing, documents, employment, pay_slips, payroll, payroll_late, payroll_time,
                          payroll_view, payroll_year, staff_facts, tasks, time_book)
from tests.test_lohn_d2a import (EARLY, JAN, _contract, _foreign, _release, _tariff, clock, office)  # noqa: F401
from tests.test_lohn_d3 import A, FEB, MARCH, _entry, _h1_filed, _notice, at, leaving_h1  # noqa: F401

APRIL, DEC = date(2027, 4, 1), date(2027, 12, 1)


def _keys(db):
    return {t.key for t in tasks.collect(db)}


def _slips(db, person, year=2027):
    return pay_slips.slips(db, person=person.object_id, year=year)


def _line(db, admin, person, month, amount="500.00", art="bonus"):
    row = payroll.add_line(db, admin, person, month, art, D(amount), "Bonus")
    db.flush()
    return row


def _file(db, admin, company, month):
    doc, msg = payroll.make_file(db, admin, company.object_id, month)
    db.flush()
    return documents.raw_of(db, doc).decode(), msg


def _late(db, admin, company, month):
    """Der offene Nachlauf der Vorschau – genau einer."""
    [pm] = [p for p in payroll.preview(db, admin, company.object_id, month) if p.late and not p.closed]
    return pm


def _run_late(db, admin, company, person, month):
    pm = _late(db, admin, company, month)
    assert not pm.halts, pm.halts
    [row] = payroll.release(db, admin, company.object_id, month, {person.object_id: pm.checksum})
    db.flush()
    return row


def _whole(db, company, person, month):
    """Σ der Abrechnungen seit dem Austrittsmonat = die Schlussabrechnung von heute."""
    now = payroll.compute(db, person, company.object_id, month).slip
    mine = [s.slip for s in _slips(db, person, month.year) if s.slip["from"][:7] >= f"{month:%Y-%m}"]
    total = defaultdict(D)
    for s in mine:
        for k, v in pl.amounts(s).items():
            total[k] += v
    assert {k: v for k, v in total.items() if v} == pl.amounts(now)
    for k in ("gross", "total_deductions", "net", "payout"):
        assert sum(D(s[k]) for s in mine) == D(now[k]), k
    for k in ("ahv_base", "alv_base", "uvg_base", "days", "base_13", "thirteenth"):
        assert sum(D(s["sums"].get(k) or 0) for s in mine) == D(now["sums"].get(k) or 0), k
    return now


# ── Der Fall H11 und der Bonus nach dem Austritt ───────────────────────────────────
def test_h11_a_booking_after_the_exit_on_the_rappen(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    clock["t"] = at(2027, 3, 15)
    _entry(db, admin, anna, kind="booking", art="correction", day=A, minutes=120, vacation_minutes=0,
           note="Stempel vom 10.3. vergessen")
    clock["t"] = at(2027, 4, 2)
    pm = _late(db, admin, company, APRIL)
    assert {ln["kind"]: ln["amount"] for ln in pm.slip["earnings"]} == {"overtime": "98.55"}
    assert {ln["kind"]: ln["amount"] for ln in pm.slip["deductions"]} == {
        "ded_ahv": "5.20", "ded_alv": "1.05", "ded_nbu": "1.20"}
    assert (pm.slip["gross"], pm.slip["payout"], pm.slip["sums"]["days"]) == ("98.55", "91.10", 0)
    firm = pm.slip["employer"]
    assert [firm[k] for k in ("ahv", "admin", "alv", "fak", "bu", "total")] == [
        "5.20", "0.20", "1.05", "1.55", "0.90", "8.90"]
    row = _run_late(db, admin, company, anna, APRIL)
    assert (row.kind, row.month) == ("late", APRIL)
    _whole(db, company, anna, MARCH)


def test_a_bonus_after_the_exit_is_paid_once(db, leaving_h1, clock):  # noqa: F811
    """Vom Tag nach der Datei bis «bezahlt» – eigene Datei am selben Tag, eigenes Papier, nichts doppelt."""
    company, admin, anna = leaving_h1
    c, o = company.object_id, anna.object_id
    _h1_filed(db, admin, company, anna, clock)
    assert f"pay-late:{o}:2027-03" not in _keys(db)
    clock["t"] = at(2027, 4, 3)                                    # Samstag, vor dem 8.
    _line(db, admin, anna, APRIL)
    assert f"pay-late:{o}:2027-03" in _keys(db)
    [look] = payroll_view.run(db, admin, c, APRIL)["people"]
    assert (look["kind"], look["early"], look["released"]) == ("late", None, None)
    final = next(s for s in _slips(db, anna) if s.kind == "final")
    row = _run_late(db, admin, company, anna, APRIL)
    doc = db.get(Document, row.document_id)
    assert doc.art == "Nachlauf zur Schlussabrechnung" and o in doc.viewers
    html = documents.raw_of(db, doc).decode()
    assert "Nachlauf zur Schlussabrechnung" in html and "500.00" in html and "Austritt" in html
    assert documents.field_document(db, o, "pay.slip", "pay:2027-03").id == final.document_id
    assert documents.field_document(db, o, "pay.slip", "pay:2027-04-late-1").id == doc.id
    keys = _keys(db)
    assert f"pay-late:{o}:2027-03" not in keys and f"pay-file:{c}:2027-04" in keys
    xml, msg = _file(db, admin, company, APRIL)
    assert "<Dt>2027-04-05</Dt>" in xml and f"LOHN-2027-04-{o}-N{row.id}" in xml
    assert f"<CtrlSum>{row.slip['payout']}</CtrlSum>" in xml
    with pytest.raises(Invalid):
        payroll.make_file(db, admin, c, APRIL)                     # steht schon in einer Datei
    [f] = payroll_view.run(db, admin, c, APRIL)["files"]
    assert f["final"] is True
    # Eine Datei von früher (ohne ``execution``): eine Schlussabrechnung ging am Tag der Datei.
    [e] = pay_slips.events(db, c, "pay.file", APRIL)
    old = SimpleNamespace(payload={k: v for k, v in e.payload.items() if k != "execution"})
    assert payroll.execution_of(db, c, old) == date(2027, 4, 3)
    clock["t"] = at(2027, 4, 6)
    payroll.paid(db, admin, c, APRIL, date(2027, 4, 5), msg)
    db.flush()
    assert payroll_view.state_of(db, row) == "paid"
    assert not [k for k in _keys(db) if k.endswith("2027-04")]
    _whole(db, company, anna, MARCH)


def test_two_late_runs_in_one_month(db, leaving_h1, clock):  # noqa: F811
    """Bug-Form: der Index «eine erste Abrechnung je Monat und Art» wies den zweiten ab (Migration 264)."""
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    clock["t"] = at(2027, 4, 5)
    _line(db, admin, anna, APRIL)
    one = _run_late(db, admin, company, anna, APRIL)
    # Noch in keiner Datei: eine weitere Zeile ersetzt ihn – und die Datei wartet darauf.
    _line(db, admin, anna, APRIL, "100.00")
    with pytest.raises(Conflict) as stale:
        payroll.make_file(db, admin, company.object_id, APRIL)
    assert stale.value.code == "stale"
    two = _run_late(db, admin, company, anna, APRIL)
    assert two.replaces_id == one.id and two.slip["gross"] == "600.00"
    first, _ = _file(db, admin, company, APRIL)
    _line(db, admin, anna, APRIL, "50.00")
    three = _run_late(db, admin, company, anna, APRIL)
    # Zwei Papiere, eine Person – Bug-Form: «2 Personen».
    assert payroll_view.payments(db, admin, company.object_id)["months"][0]["count"] == 1
    assert three.replaces_id is None and three.slip["gross"] == "50.00"
    second, _ = _file(db, admin, company, APRIL)
    assert f"-N{two.id}" in first and f"-N{three.id}" in second and f"-N{two.id}" not in second
    assert [p.kind for p in payroll.preview(db, admin, company.object_id, APRIL)] == ["late", "late"]
    _whole(db, company, anna, MARCH)
    assert documents.field_document(db, anna.object_id, "pay.slip", "pay:2027-04-late-2").id == three.document_id


def test_a_late_run_taken_back_before_its_file(db, leaving_h1, clock):  # noqa: F811
    """Die Zeile wird zurückgenommen: der freigegebene Nachlauf bleibt stehen, bis er mit 0 ersetzt ist."""
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    clock["t"] = at(2027, 4, 5)
    line = _line(db, admin, anna, APRIL)
    _run_late(db, admin, company, anna, APRIL)
    payroll.void_line(db, admin, anna, line.id, "doch kein Bonus")
    db.flush()
    with pytest.raises(Conflict):
        payroll.make_file(db, admin, company.object_id, APRIL)
    row = _run_late(db, admin, company, anna, APRIL)
    assert row.slip["payout"] == "0.00" and not payroll_late.open_in(db, anna, 2027)
    with pytest.raises(Invalid):
        payroll.make_file(db, admin, company.object_id, APRIL)
    _whole(db, company, anna, MARCH)


# ── Der Austritt kam nach der Datei des Monats (fristlos, spät erfasst) ────────────
@pytest.fixture()
def march_paid(db, office, clock):  # noqa: F811
    """Anna ist angestellt, Januar bis März stehen in Dateien – erst danach kommt der Austritt."""
    company, admin, anna = office
    for m, day in ((JAN, 20), (FEB, 9), (MARCH, 9)):
        clock["t"] = at(2027, m.month, day)
        _release(db, admin, company, m)
        payroll.make_file(db, admin, company.object_id, m)
        db.flush()
    return company, admin, anna


def test_an_exit_after_the_file_with_a_claim_against_the_person(db, march_paid, clock):  # noqa: F811
    """Bug-Form (L5): «steht schon in einer Zahlungsdatei – nicht gebaut» und kein Ausweg. Der volle März ist bezahlt, die
    Person ging am 5.: es ergibt eine Rückforderung – mit einer Vorschuss-Zeile ist sie gebucht."""
    company, admin, anna = march_paid
    clock["t"] = at(2027, 3, 12)
    _notice(db, admin, anna, date(2027, 3, 5), by="company", immediate=True, bans_checked=True)
    assert time_book.ends(db, time_book.load(db, anna))[-1].day == date(2027, 3, 5)
    pm = _late(db, admin, company, MARCH)
    owed = -D(pm.slip["payout"])
    assert owed > 0 and "Rückforderung" in pm.halts[0] and pm.checksum is None
    [march] = [p for p in payroll.preview(db, admin, company.object_id, MARCH) if not p.late]
    assert march.closed and march.drift is None and march.released.kind == "regular"
    assert f"pay-late:{anna.object_id}:2027-03" in _keys(db)
    _line(db, admin, anna, MARCH, str(owed), "advance")
    row = _run_late(db, admin, company, anna, MARCH)
    assert row.slip["payout"] == "0.00" and int(row.slip["sums"]["days"]) == 5 - 30
    keys = _keys(db)
    assert not {k for k in keys if k.startswith(("pay-late", "pay-final")) and str(anna.object_id) in k}
    now = _whole(db, company, anna, MARCH)
    assert now["sums"]["days"] == 5
    # Der Lohn endet am Austritt, nicht am Ende des schon bezahlten Monats.
    view = payroll_year.certificate(db, anna, company.object_id, 2027)
    assert (view.data["to"], view.problem) == ("2027-03-05", None)
    assert payroll_year.year_list(db, company.object_id, 2027, "ahv").data["rows"][0]["to"] == "2027-03-05"


def test_an_exit_after_the_file_with_money_for_the_person(db, march_paid, clock):  # noqa: F811
    company, admin, anna = march_paid
    clock["t"] = at(2027, 3, 12)
    _notice(db, admin, anna, date(2027, 3, 1), by="fixed_end", requested_exit="2027-03-31")
    clock["t"] = at(2027, 3, 31)
    pm = _late(db, admin, company, MARCH)                          # 13. und Ferien, der Lohn ist schon bezahlt
    assert "thirteenth" in {ln["kind"] for ln in pm.slip["earnings"]}
    assert "wage" not in {ln["kind"] for ln in pm.slip["earnings"]} and pm.slip["sums"]["days"] == 0
    _run_late(db, admin, company, anna, MARCH)
    xml, _ = _file(db, admin, company, MARCH)
    assert f"<CtrlSum>{pm.slip['payout']}</CtrlSum>" in xml
    _whole(db, company, anna, MARCH)


# ── Dezember, Januar, das Jahr ─────────────────────────────────────────────────────
def test_a_december_exit_is_corrected_in_january_in_the_old_year(db, office, clock):  # noqa: F811
    """OR 339: fällig mit dem Austritt – der Bonus im Januar gehört zu 2027, in den Lohnausweis 2027."""
    company, admin, anna = office
    c = company.object_id
    _notice(db, admin, anna, JAN, by="fixed_end", requested_exit="2027-12-31")
    for m in range(1, 12):
        clock["t"] = at(2027, m, 25)
        _release(db, admin, company, date(2027, m, 1))
        payroll.make_file(db, admin, c, date(2027, m, 1))
        db.flush()
    clock["t"] = at(2027, 12, 31)
    _release(db, admin, company, DEC)
    payroll.make_file(db, admin, c, DEC)
    db.flush()
    before = payroll_year.certificate(db, anna, c, 2027)
    assert before.problem is None
    clock["t"] = at(2028, 1, 12)
    with pytest.raises(Invalid) as no:
        payroll.add_line(db, admin, anna, date(2028, 1, 1), "bonus", D("500.00"), "Bonus")
    assert no.value.field == "month" and "Dezember 2027" in str(no.value)
    _line(db, admin, anna, DEC)
    assert "Nachlauf" in payroll_year.certificate(db, anna, c, 2027).problem
    _run_late(db, admin, company, anna, DEC)
    assert "Dezember 2027" in payroll_year.certificate(db, anna, c, 2027).problem      # noch keine Datei
    _file(db, admin, company, DEC)
    after = payroll_year.certificate(db, anna, c, 2027)
    assert after.problem is None
    assert D(after.data["exact"]["3"]) - D(before.data["exact"].get("3") or 0) == D("500.00")
    slips = [s.slip for s in _slips(db, anna)]
    assert D(after.data["exact"]["1"]) + D("500.00") == sum(D(s["gross"]) for s in slips)
    assert D(after.data["exact"]["9"]) == sum(
        D(ln["amount"]) for s in slips for ln in s["deductions"] if ln["kind"] in ("ded_ahv", "ded_alv", "ded_nbu"))
    ahv = payroll_year.year_list(db, c, 2027, "ahv").data
    assert D(ahv["totals"]["ahv_base"]) == sum(D(s["sums"]["ahv_base"]) for s in slips)
    suva = payroll_year.year_list(db, c, 2027, "suva").data
    assert suva["bu"] == suva["nbu"]
    _whole(db, company, anna, DEC)


# ── Was anhält ─────────────────────────────────────────────────────────────────────
def test_withholding_tax_halts_wages_but_never_expenses(db, leaving_h1, clock, monkeypatch):  # noqa: F811
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    clock["t"] = at(2027, 4, 5)
    real = payroll.compute

    def with_tax(*a, **kw):
        pm = real(*a, **kw)
        if pm.slip is not None:
            pm.slip["qst"] = {"canton": "SG"}
        return pm
    monkeypatch.setattr(payroll, "compute", with_tax)
    db.add(PayLine(person_object_id=anna.object_id, month=APRIL, art="expenses", amount=D("80.00"),
                   reason="Reise", created_by=admin.id))
    db.flush()
    pm = _late(db, admin, company, APRIL)
    assert pm.halts == [] and pm.slip["payout"] == "80.00" and pm.slip["qst"] is None
    _line(db, admin, anna, APRIL)
    assert "Quellensteuer" in _late(db, admin, company, APRIL).halts[0]
    with pytest.raises(Conflict) as halt:
        payroll.release(db, admin, company.object_id, APRIL, {anna.object_id: "x"})
    assert halt.value.code == "halt"


def test_a_move_after_the_exit_is_no_correction(db, office, clock):  # noqa: F811
    """Wer mit Quellensteuer austritt und danach in einen anderen Kanton zieht: der bezahlte Monat bleibt, wo er war.
    Bug-Form: die Neuberechnung hielt an (Kanton nicht gebaut) und der Lohnausweis wartete für immer."""
    company, admin, _ = office
    clock["t"] = EARLY
    ivo = _foreign(db, admin, company)
    _contract(db, admin, ivo, company, wage="7050.00")
    _tariff(db, admin, company)
    _notice(db, admin, ivo, JAN, by="fixed_end", requested_exit="2027-01-29")
    clock["t"] = at(2027, 1, 29)
    [pm] = [p for p in payroll.preview(db, admin, company.object_id, JAN) if p.person.id == ivo.id]
    assert pm.slip["qst"]["canton"] == "SG", pm.halts
    payroll.release(db, admin, company.object_id, JAN, {ivo.object_id: pm.checksum})
    db.flush()
    payroll.make_file(db, admin, company.object_id, JAN)
    db.flush()
    clock["t"] = at(2027, 2, 9)
    a = address_book.default(db, ivo.id, "delivery", address_book.PRIVATE)
    address_book.change(db, ivo, a.id, {"city": "Frauenfeld", "zip": "8500", "region": "TG"})
    db.flush()
    assert not payroll_late.open_in(db, ivo, 2027)
    _line(db, admin, ivo, FEB)
    assert "Quellensteuer" in _late(db, admin, company, FEB).halts[0]


def test_after_a_death_there_is_no_late_run(db, office, clock):  # noqa: F811
    company, admin, anna = office
    _release(db, admin, company)
    clock["t"] = at(2027, 2, 9)
    _release(db, admin, company, FEB)
    clock["t"] = at(2027, 3, 16)
    _notice(db, admin, anna, date(2027, 3, 16), by="death", requested_exit="2027-03-15")
    _release(db, admin, company, MARCH)
    payroll.make_file(db, admin, company.object_id, MARCH)
    db.flush()
    clock["t"] = at(2027, 4, 5)
    with pytest.raises(Conflict) as halt:
        payroll.add_line(db, admin, anna, APRIL, "bonus", D("500.00"), "Bonus")
    assert halt.value.code == "halt" and "Todesfall" in str(halt.value)
    assert not payroll_late.open_in(db, anna, 2027)


def test_after_a_new_start_corrections_go_into_the_running_month(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    clock["t"] = at(2027, 4, 5)
    _line(db, admin, anna, APRIL, "10.00")
    _run_late(db, admin, company, anna, APRIL)
    _file(db, admin, company, APRIL)
    employment.add_contract(db, admin, anna, ContractIn(
        valid_from=date(2027, 5, 1), weekly_minutes=2550, workdays=[0, 1, 2, 3, 4], monthly_wage=D("6700.00"),
        function="Schlosser", service_from=date(2027, 5, 1)))
    db.flush()
    clock["t"] = at(2027, 5, 10)
    assert payroll_late.exit_of(db, anna) is None and not payroll_late.open_in(db, anna, 2027)
    may = date(2027, 5, 1)
    _line(db, admin, anna, may)
    [pm] = payroll.preview(db, admin, company.object_id, may)
    # Der Nachlauf schliesst den April nicht und zählt zum Jahr: März + Nachlauf stehen in den Summen.
    assert not pm.halts and pm.gap is None and pm.kind == "regular"
    year = payroll.year_of(db, anna.object_id, company.object_id, may)
    assert year.ahv_base == sum(D(s.slip["sums"]["ahv_base"]) for s in _slips(db, anna))
    book = time_book.load(db, anna)
    assert (book.paid, book.wage_paid) == (date(2027, 3, 31), date(2027, 3, 31))


# ── Zeilen und Quittungen nach dem Austritt ────────────────────────────────────────
def test_a_line_after_the_exit_names_its_month(db, leaving_h1, clock):  # noqa: F811
    company, admin, anna = leaving_h1
    clock["t"] = at(2027, 3, 12)                                   # ausgetreten, noch nicht abgerechnet
    with pytest.raises(Invalid) as no:
        payroll.add_line(db, admin, anna, APRIL, "bonus", D("500.00"), "Bonus")
    assert "die Schlussabrechnung: März 2027" in str(no.value) and no.value.field == "month"
    _line(db, admin, anna, MARCH)
    [pm] = payroll.preview(db, admin, company.object_id, MARCH)
    assert "bonus" in {ln["kind"] for ln in pm.slip["earnings"]}
    _release(db, admin, company, MARCH)
    payroll.make_file(db, admin, company.object_id, MARCH)
    db.flush()
    clock["t"] = at(2027, 5, 3)
    for wrong in (MARCH, APRIL, date(2027, 6, 1)):
        with pytest.raises(Invalid) as no:
            payroll.add_line(db, admin, anna, wrong, "bonus", D("500.00"), "Bonus")
        assert "den Nachlauf: Mai 2027" in str(no.value)
    assert payroll_time._expense_month(db, anna, date(2027, 5, 3)) == date(2027, 5, 1)


def test_a_line_planned_for_a_month_after_the_exit_is_not_lost(db, office, clock):  # noqa: F811
    """Bug-Form: ein Bonus für Mai, dann der Austritt im März – die Zeile stand da und wurde nie bezahlt."""
    company, admin, anna = office
    _line(db, admin, anna, date(2027, 5, 1))
    _release(db, admin, company)
    clock["t"] = at(2027, 2, 9)
    _release(db, admin, company, FEB)
    _notice(db, admin, anna, date(2027, 2, 9), by="fixed_end", requested_exit="2027-03-10")
    clock["t"] = at(2027, 3, 10)
    [pm] = payroll.preview(db, admin, company.object_id, MARCH)
    assert "bonus" in {ln["kind"] for ln in pm.slip["earnings"]}


# ── Nur Beträge zählen, nichts schliesst ───────────────────────────────────────────
def test_another_text_is_no_correction(db, leaving_h1, clock, monkeypatch):  # noqa: F811
    """Bug-Form (C5, T3): die Prüfsumme – ein anderer Satz auf dem Papier hielt den Lohnausweis auf."""
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    real = payroll.compute

    def other_words(*a, **kw):
        pm = real(*a, **kw)
        pm.slip["earnings"][0]["note"] = "anders gesagt"
        pm.checksum = pr.checksum(pm.slip)
        return pm
    monkeypatch.setattr(payroll, "compute", other_words)
    assert not payroll_late.open_in(db, anna, 2027)
    assert payroll_late.current(db, anna, company.object_id, MARCH) is None


def test_a_final_slip_without_money_is_done_with_its_release(db, leaving_h1, clock):  # noqa: F811
    """Bug-Form: ohne Auszahlung gibt es keine Datei – die Aufgabe «Schlussabrechnung» blieb für immer."""
    company, admin, anna = leaving_h1
    clock["t"] = at(2027, 3, 10)
    [pm] = payroll.preview(db, admin, company.object_id, MARCH)
    _line(db, admin, anna, MARCH, f"-{pm.slip['payout']}", "advance")
    key = f"pay-final:{anna.object_id}:2027-03"
    assert key in _keys(db)
    _release(db, admin, company, MARCH)
    assert key not in _keys(db)
    _line(db, admin, anna, MARCH, "100.00")                        # noch in keiner Datei: neu freigeben
    assert key in _keys(db) and f"pay-late:{anna.object_id}:2027-03" not in _keys(db)


def test_the_cost_of_a_late_run_belongs_to_the_month_of_the_exit(db, leaving_h1, clock, monkeypatch):  # noqa: F811
    company, admin, anna = leaving_h1
    _h1_filed(db, admin, company, anna, clock)
    clock["t"] = at(2027, 4, 5)
    _line(db, admin, anna, APRIL)
    _run_late(db, admin, company, anna, APRIL)
    seen = {}
    # Anna stempelt seit Januar – wer nie stempelt, zählt im Arbeitssatz nicht.
    monkeypatch.setattr(costing.task_time, "by_month", lambda db, p: {(JAN, None): 6000})
    monkeypatch.setattr(costing.costing, "rate_of", lambda costs, minutes: seen.update(costs))
    costing.rate(db, company.object_id, date(2027, 5, 1))
    assert set(seen) == {JAN, FEB, MARCH}


# ── Pensionskasse einer Abrechnung von früher (Zuruf von A) ───────────────────────
def test_an_older_slip_without_the_fund_per_month_is_not_charged_twice(db, office, clock):  # noqa: F811
    """Vor dieser Fassung stand in den Summen nicht, für welchen Monat die Pensionskasse abgezogen ist – Bug-Form: der
    Februar zog den Januar noch einmal ab."""
    company, admin, anna = office
    staff_facts.write(db, admin, anna, kind="bvg", valid_from=JAN,
                      value={"employee": "312.40", "employer": "368.15", "provisional": False})
    db.flush()
    pm = payroll.compute(db, anna, company.object_id, JAN)
    for k in ("bvg_ee", "bvg_er"):
        assert pm.slip["sums"].pop(k)
    payroll._write(db, admin, pm, company, JAN)
    clock["t"] = at(2027, 2, 9)
    slip = payroll.compute(db, anna, company.object_id, FEB).slip
    assert [ln["amount"] for ln in slip["deductions"] if ln["kind"] == "ded_bvg"] == ["312.40"]
    assert slip["employer"]["bvg"] == "368.15"
