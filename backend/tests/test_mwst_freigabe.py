"""►►► **Die MWST freigeben, einreichen, berichtigen** (Buchhaltung 1b) – über den echten Weg, Soll B-a bis B-e. ◄◄◄"""

import csv
import io
import zipfile
from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy.exc import DBAPIError

from app.core import clock as uhr
from app.domain import task_order
from app.domain import vat_return as vr
from app.domain.errors import Conflict, Forbidden, Invalid, NotFound
from app.models import Document, Log, MoneyEvent, VatRelease
from app.services import attachments, bank_explain, documents, history, periods, sites, tasks, vat_package, vat_release, vat_returns
from tests.ech0217 import problems
from tests.test_ausgaben import _paper
from tests.test_bankauszug import read as bank_file
from tests.test_bankzeilen import month, one, rows, say
from tests.test_mwst_ansicht import _buy, home, on, vat  # noqa: F401 – die Uhr
from tests.test_mwst_datei import read
from tests.test_zahlungen import _invoiced, _pay, as_who, db, line, staff  # noqa: F401


@pytest.fixture
def quarter(db, staff, on):  # noqa: F811
    """Ein Quartal mit einer Rechnung, ihrer Zahlung und einem Einkauf – und die Uhr steht danach im April."""
    _, v = _invoiced(db, staff, line(quantity="1", price="1000.00"))
    _pay(db, staff, v, "1081.00")
    _buy(db, staff)
    on(2027, 4, 12)
    return v


def release(db, staff, checksum=None, q="2027-Q1"):  # noqa: F811
    return vat_release.release(db, staff, home(db), q, checksum or vat(db, staff, q)[0]["checksum"])


def file_of(db, row):  # noqa: F811
    doc = db.get(Document, row.document_id)
    from app.models import Attachment
    return doc, attachments.bytes_of(db.get(Attachment, doc.file_id))


def test_a_release_freezes_files_and_closes(db, staff, quarter):  # noqa: F811
    before, _ = vat(db, staff)
    assert (before["problem"], before["closes"], before["releases"]) == (None, date(2027, 3, 31), [])
    row = release(db, staff)
    doc, raw = file_of(db, row)
    assert problems(raw) == [] and read(raw)["payableTax"] == ["49.00"] == [str(row.payable)]
    assert periods.closed_until(db, home(db)) == date(2027, 3, 31)
    after, _ = vat(db, staff)
    [got] = after["releases"]
    assert (got["document"], got["n"], got["correction"], got["submitted"]) == (doc.object_id, 1, False, None)
    assert (after["changed"], after["closes"]) == (False, None) and "schon freigegeben" in after["problem"]
    assert [ln["box"] for ln in row.data["lines"]] == [ln["box"] for ln in before["lines"]]
    assert next(ln for ln in row.data["lines"] if ln["box"] == "200")["net"] == "1000.00"


def test_bb_what_changed_since_the_preview_is_not_released(db, staff, quarter, on):  # noqa: F811
    seen = vat(db, staff)[0]["checksum"]
    on(2027, 3, 30)
    _buy(db, staff, "R-2")
    on(2027, 4, 12)
    with pytest.raises(Conflict) as e:
        release(db, staff, seen)
    assert e.value.code == "stale" and periods.closed_until(db, home(db)) is None


def test_bc_twice_the_same_is_refused(db, staff, quarter):  # noqa: F811
    release(db, staff)
    with pytest.raises(Conflict) as e:
        release(db, staff)
    assert e.value.code == "released" and db.query(VatRelease).filter(VatRelease.company_object_id == home(db)).count() == 1


def test_bd_a_late_bill_lands_in_the_next_quarter_and_says_so(db, staff, quarter):  # noqa: F811
    row = release(db, staff)
    _buy(db, staff, "R-3", day=date(2027, 3, 28))
    assert vat(db, staff)[0]["checksum"] == row.checksum
    [late] = vat(db, staff, "2027-Q2")[1]["400"]["items"]
    assert late["tax"] == D("32.00") and "Beleg vom 28.03.2027" in late["note"]


def test_a_running_quarter_and_a_missing_number_halt(db, staff, quarter, on):  # noqa: F811
    on(2027, 3, 31)
    with pytest.raises(Conflict) as e:
        release(db, staff)
    assert e.value.code == "early" and "01.04.2027" in str(e.value)
    on(2027, 4, 1)
    sites.find_operator(db).vat_number = ""
    db.flush()
    with pytest.raises(Conflict) as e:
        release(db, staff)
    assert e.value.code == "halt" and "MWST-Nummer" in str(e.value)


def _entry(db, staff, amount="81.00"):  # noqa: F811
    return vat_returns.enter(db, staff, home(db), quarter="2027-Q1", box="410", amount=D(amount), reason="Hebezeug", cost_kind="repair",
                             document=_paper(db, home(db), art="Beleg", name="Hebezeug").object_id)


def test_a_change_after_submitting_is_a_full_correction(db, staff, quarter):  # noqa: F811
    first = release(db, staff)
    vat_release.submit(db, staff, home(db), first.id, date(2027, 4, 12))
    _entry(db, staff)
    got, _ = vat(db, staff)
    assert (got["changed"], got["correction"], got["problem"]) == (True, True, None)
    second = release(db, staff)
    el = read(file_of(db, second)[1])
    assert (el["typeOfSubmission"], el["totalConsideration"], el["payableTax"]) == (["2"], ["1000.00"], ["-32.00"])
    assert (second.n, second.correction, first.n) == (2, True, 1)


def test_a_change_before_submitting_is_still_the_first_return(db, staff, quarter):  # noqa: F811
    first = release(db, staff)
    _entry(db, staff)
    second = release(db, staff)
    assert not second.correction and read(file_of(db, second)[1])["typeOfSubmission"] == ["1"]
    with pytest.raises(Conflict) as e:
        vat_release.submit(db, staff, home(db), first.id, date(2027, 4, 12))
    assert e.value.code == "replaced"


def test_submitted_once_and_never_in_the_future(db, staff, quarter):  # noqa: F811
    row = release(db, staff)
    for day in (date(2027, 4, 13), date(2026, 1, 1)):
        with pytest.raises(Invalid) as e:
            vat_release.submit(db, staff, home(db), row.id, day)
        assert e.value.field == "day"
    vat_release.submit(db, staff, home(db), row.id, date(2027, 4, 12))
    assert vat(db, staff)[0]["releases"][0]["submitted"] == "2027-04-12"
    with pytest.raises(Conflict) as e:
        vat_release.submit(db, staff, home(db), row.id, date(2027, 4, 12))
    assert e.value.code == "submitted"


def _due(db):  # noqa: F811
    nr = home(db)
    return [t for t in vat_release._tasks(db) if t.object_id == nr and t.key.startswith("vat-return:")]


def test_the_task_lives_from_the_first_day_after_to_submitted(db, staff, quarter, on):  # noqa: F811
    on(2027, 3, 31)
    assert _due(db) == []
    on(2027, 4, 1)
    [t] = _due(db)
    assert vat(db, staff, None)[0]["quarter"] == "2027-Q1"
    assert (t.key, t.rule, t.part) == (f"vat-return:{home(db)}:2027-Q1", "costs", "mwst")
    # Seit dem ersten Tag, an dem es geht; die Frist ist der Termin, nicht «nicht vor» (Bug-Form: «Erst ab 31.05.»).
    assert (uhr.local_day(t.since), t.timing.due) == (date(2027, 4, 1), date(2027, 5, 31))
    assert tasks.place_of(t, None).why == "Wartet seit heute"
    on(2027, 5, 17)
    at = tasks.place_of(_due(db)[0], None)
    assert (at.group, at.why) == (task_order.TODAY, "Fertig bis 31.05.2027")
    on(2027, 6, 3)
    assert tasks.place_of(_due(db)[0], None).group == task_order.TODAY       # nach der Frist erst recht
    on(2027, 4, 1)
    assert t.key in {x.key for x in tasks.collect(db)}
    row = release(db, staff)
    assert len(_due(db)) == 1
    on(2027, 4, 2)
    vat_release.submit(db, staff, home(db), row.id, date(2027, 4, 2))
    assert _due(db) == [] and vat(db, staff, None)[0]["quarter"] == "2027-Q2"
    entry = _entry(db, staff)
    assert len(_due(db)) == 1
    vat_returns.void(db, staff, home(db), entry.id, "Doppelt")
    assert _due(db) == [] and not vat(db, staff)[0]["changed"]


def test_nothing_of_it_is_changed_deleted_or_seen_by_others(db, staff, quarter, make_person):  # noqa: F811
    row = release(db, staff)
    doc, _ = file_of(db, row)
    assert "bleibt, wie sie ist" in documents.frozen_problem(db, doc)
    other = make_person("employee")
    for go in (lambda: vat_release.release(db, other, home(db), "2027-Q1", row.checksum),
               lambda: vat_release.submit(db, other, home(db), row.id, date(2027, 4, 12)),
               lambda: vat_package.package(db, other, home(db), row.id)):
        with pytest.raises(Forbidden):
            go()
    with pytest.raises(NotFound):
        documents.readable(db, doc.object_id, other)
    told = ("vat.released", "MWST-Abrechnung", "MWST Q1")
    assert not any(w in str(history.page(db, home(db), other, limit=100)) for w in told)
    assert any(w in str(history.page(db, home(db), staff, limit=100)) for w in told)
    logged = db.query(Log.changes).filter(Log.table_name == "vat_releases", Log.object_id == home(db)).all()
    assert logged and "49.00" not in str(logged) and "1000.00" not in str(logged)
    with pytest.raises(DBAPIError), db.begin_nested():
        db.query(VatRelease).filter(VatRelease.id == row.id).update({"payable": D("1")})


def _unzip(db, staff, row, monkeypatch):  # noqa: F811
    p = vat_package.package(db, staff, home(db), row.id)
    from app.models import Attachment

    def bytes_here(file_id):
        att = db.get(Attachment, file_id) if file_id else None
        return attachments.bytes_of(att) if att is not None else None
    monkeypatch.setattr(vat_package, "_read", bytes_here)
    z = zipfile.ZipFile(io.BytesIO(b"".join(vat_package.stream(p))))
    assert z.testzip() is None
    return p, {n.split("/", 1)[1]: z.read(n) for n in z.namelist()}


def _rows(raw):
    assert raw.startswith(b"\xef\xbb\xbf")
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";"))


def test_the_package_holds_every_paper_and_sums_to_the_return(db, staff, quarter, monkeypatch):  # noqa: F811
    row = release(db, staff)
    p, files = _unzip(db, staff, row, monkeypatch)
    assert files[f"{p.name}.xml"] == file_of(db, row)[1]
    items = _rows(files["Posten.csv"])
    assert sum(D(i["Umsatz CHF"]) for i in items if i["Ziffer"] == "200") == D("1000.00")
    journal = _rows(files["Journal.csv"])
    events = db.query(MoneyEvent).filter(MoneyEvent.company_object_id == home(db), MoneyEvent.period >= date(2027, 1, 1),
                                         MoneyEvent.period <= date(2027, 3, 1)).count()
    assert len({j["Journal"] for j in journal}) == events
    papers = {str(d) for (d,) in db.query(Document.object_id).join(MoneyEvent, MoneyEvent.document_id == Document.id).filter(
        MoneyEvent.company_object_id == home(db), MoneyEvent.period >= date(2027, 1, 1))}
    assert papers and papers <= {n.split("/")[1].split(" ")[0] for n in files if n.startswith("Belege/")}
    sums = {s["Datei"]: s["SHA-256"] for s in _rows(files["Pruefsummen.csv"])}
    assert set(sums) == set(files) - {"Pruefsummen.csv"} and "fehlt" not in sums.values()


def test_a_missing_paper_is_named_and_a_formula_stays_text(db, staff, quarter, monkeypatch):  # noqa: F811
    row = release(db, staff)
    paper = db.query(Document).join(MoneyEvent, MoneyEvent.document_id == Document.id).filter(
        MoneyEvent.kind == "supplier_invoice", MoneyEvent.company_object_id == home(db)).order_by(Document.id.desc()).first()
    paper.file_id = None
    db.flush()
    _, files = _unzip(db, staff, row, monkeypatch)
    [gone] = [s for s in _rows(files["Pruefsummen.csv"]) if s["SHA-256"] == "fehlt"]
    assert str(paper.object_id) in gone["Datei"] and gone["Datei"] not in files
    [cells] = _rows(vat_package.table(["a", "b"], [["=1+1", D("-5.00")]]))
    assert cells == {"a": "'=1+1", "b": "-5.00"}


def test_the_task_asks_the_same_however_many_quarters_wait(db, staff, quarter, on):  # noqa: F811
    """Bug-Form: drei Abfragen je Quartal, mit jedem Quartal mehr (CI 22.12.2026)."""
    from sqlalchemy import event
    seen = []
    for year in (2027, 2030):
        on(year, 4, 12)
        n = [0]

        def count(*_a, n=n, **_k):
            n[0] += 1
        event.listen(db.get_bind(), "before_cursor_execute", count)
        try:
            found = len(_due(db))
        finally:
            event.remove(db.get_bind(), "before_cursor_execute", count)
        seen.append((found, n[0]))
    assert [f for f, _ in seen] == [1, 13] and seen[0][1] == seen[1][1], seen


def test_submitted_is_not_paid_until_the_bank_line(db, staff, quarter, on):  # noqa: F811
    """Bug-Form: mit «Eingereicht» war die Aufgabe weg – an die Zahlung bis zur Frist erinnerte nichts."""
    firm, key = sites.find_operator(db), f"vat-pay:{home(db)}:2027-Q1"
    due = lambda: {t.key: t.timing.due for t in tasks.collect(db) if t.timing}.get(key)  # noqa: E731
    row = release(db, staff)
    assert due() is None and vat(db, staff)[0]["to_pay"] is None
    vat_release.submit(db, staff, home(db), row.id, date(2027, 4, 12))
    assert due() == date(2027, 5, 31) and vat(db, staff)[0]["to_pay"] == row.payable == D("49.00")
    got = vat(db, staff)[0]["releases"][0]
    assert got["url"].startswith("/api/v1/attachments/") and got["filename"].endswith(".xml")
    on(2027, 5, 20)
    bank_file(db, staff, firm, month("0", one("-20.00", "2027-05-10", "A"), one("-29.00", "2027-05-12", "B"), start="2027-05-01", end="2027-05-31"))
    first, second = rows(db, staff, firm, when="2027-05")
    say(db, staff, firm, first, "vat")
    assert due() and vat(db, staff)[0]["to_pay"] == D("49.00") + first["amount"]
    say(db, staff, firm, second, "vat")
    assert due() is None and vat(db, staff)[0]["to_pay"] is None
    line_ = next(r for r in rows(db, staff, firm, when="2027-05") if r["id"] == second["id"])
    bank_explain.undo(db, staff, firm.object_id, line_["explained"]["id"], "Falsch")
    assert due()


@pytest.mark.parametrize("owed,paid,want", [
    ([81, -160], 0, {}), ([81, -160], -79, {}),                     # verrechnet, 79 ausbezahlt, Konto 0
    ([81, -50], 0, {0: 31}), ([-50, 100], 0, {1: 50}),              # Schuld und Guthaben, in beiden Reihenfolgen
    ([81, 100], 0, {0: 81, 1: 100}), ([81, 100], 20, {0: 61, 1: 100}), ([81, 100], 81, {1: 100}),
    ([81], 100, {}), ([81, 100], 100, {1: 81}), ([81], "80.50", {}), ([], 5, {}),
])
def test_open_is_at_most_what_all_quarters_leave(owed, paid, want):
    """Bug-Form: Q1 schuldet 81, Q2 bringt 160, die ESTV zahlt 79 aus – die Aufgabe verlangte die 81 weiter."""
    days = [date(2027, 1 + 3 * i, 1) for i in range(len(owed))]
    got = vr.unpaid({d: D(o) for d, o in zip(days, owed)}, D(paid))
    assert got == {days[i]: D(w) for i, w in want.items()}


def test_a_submitted_correction_replaces_what_is_owed(db, staff, quarter):  # noqa: F811
    first = release(db, staff)
    vat_release.submit(db, staff, home(db), first.id, date(2027, 4, 12))
    _entry(db, staff)
    second = release(db, staff)
    assert vat_release.unpaid(db, [home(db)])[home(db)] == {date(2027, 1, 1): D("49.00")}, "erst eingereicht gilt sie"
    vat_release.submit(db, staff, home(db), second.id, date(2027, 4, 12))
    assert second.payable < 0 and vat_release.unpaid(db, [home(db)])[home(db)] == {}
