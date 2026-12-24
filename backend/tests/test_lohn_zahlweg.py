"""►►► **Der Weg des Lohngelds** (Lohn, Befunde Z1, Z3, Z5, Z6, T1, T4, C3). ◄◄◄

* **Die zweite Person** braucht keine Rechte: sie sieht genau den Zahlungsauftrag (volle IBAN) und hat die Aufgabe, sonst nichts
  vom Lohn. Ihre Unterschrift gilt für Name, Konto und Betrag je Zahlung – ein getauschtes Konto verlangt einen neuen Auftrag.
* **Die Bankzeile** findet ihre Zahlungsdatei auch Wochen später, bei gleichem Lohn die nächste.
* **Rechnungen der Sozialversicherungen** gleichen die Schuld aus dem Lohnlauf aus, nie ein zweiter Aufwand, nie MWST.
"""
# ruff: noqa: F811

from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.database import engine
from app.domain import accounts as ac
from app.domain import bank_words as bw
from app.domain import cost_kinds as ck
from app.domain import ledger as lg
from app.domain import vat_return
from app.domain import iban as ib
from app.domain import pay_check as pc
from app.domain.errors import Conflict, Invalid
from app.models import Document, DocumentRef, Log
from app.schemas.expenses import BillLineIn
from app.services import (access, bank_explain, costing, documents, expenses, pay_journal, payroll, payroll_view, signing,
                          staff_facts, task_time, tasks, vat_returns)
from app.services import pay_slips
from tests.factories import new_person
from tests.test_ausgaben import _bill, _paper, _supplier, db, staff  # noqa: F401
from tests.test_bankzeilen import firm, month, one, read, rows, say, wages  # noqa: F401
from tests.test_e7_lohn_journal import _png
from tests.test_lohn_d2a import JAN, _release, clock, office  # noqa: F401
from tests.test_mwst_ansicht import _enter

OTHER_IBAN = "CH6600762011623852958"


@pytest.fixture
def thomas(db, office):
    """Die zweite Person: ein Mitarbeiter ohne Rechte am Lohn; der Lauf ist frei, der Auftrag erstellt."""
    company, admin, _ = office
    who = new_person(db, "employee", first_name="Thomas", last_name="Zweit", email="thomas@inexxio.com", company=company.object_id)
    pay_journal.set_checker(db, admin, company.object_id, who.object_id)
    _release(db, admin, company)
    order = pay_journal.make_order(db, admin, company.object_id, JAN)
    db.flush()
    return who, order


def _seen(db, viewer):
    return set(access.visible(db.query(Document), viewer).with_entities(Document.id).all())


def _order_tasks(db, who):
    return [t for t in tasks.collect(db) if t.key.startswith("pay-order:") and tasks.may(who, t)]


# ── Z6 · Die zweite Person ──────────────────────────────────────────────────────────────────────────

def test_the_second_person_sees_the_order_and_nothing_else_of_the_wages(db, office, thomas):
    company, admin, anna = office
    who, order = thomas
    assert documents.readable(db, order.object_id, who).id == order.id
    stranger = new_person(db, "employee", company=company.object_id)
    slip = db.get(Document, pay_slips.slips(db, company=company.object_id)[0].document_id)
    for viewer, papers in ((who, {order.id}), (stranger, set()), (anna, {slip.id})):
        wage = {i for (i,) in _seen(db, viewer)} & {i for (i,) in db.query(DocumentRef.document_id).filter(
            DocumentRef.part.like("pay:%") | DocumentRef.part.like("staff:%"))}
        assert wage == papers, viewer.first_name
        # Beide Formen der Regel sagen dasselbe.
        for doc in db.query(Document).filter(Document.deleted_at.is_(None)):
            refs = documents.refs_of(db, [doc.id])[doc.id]
            assert access.may(viewer, refs, viewers=doc.viewers) is ((doc.id,) in _seen(db, viewer))
    html = documents.raw_of(db, order).decode()                      # die ganze IBAN: sonst prüft sie ein Konto, das sie nicht kennt
    assert "CH93 0076 2011 6238 5295 7" in html and "••" not in html


def test_the_lock_alone_opens_no_other_wage_paper(db, office, thomas):
    """Gegenprobe zur Ausnahme: dieselbe Person im Schloss eines anderen Papiers des Lohns sieht es trotzdem nicht."""
    company, admin, anna = office
    who, order = thomas
    ref, = documents.refs_of(db, [order.id])[order.id]
    for part in ("pay:2027-01-file-1", "pay:2027-01-order-1x", "pay:x-order-1", "staff:2027-01-order-1", "qst:2027-Q1"):
        ref.part = part
        db.flush()
        assert not access.may(who, [ref], viewers=order.viewers) and (order.id,) not in _seen(db, who), part
    ref.part = "pay:2027-01-order-1"
    db.flush()
    assert (order.id,) in _seen(db, who)
    order.viewers = [admin.object_id]                                 # nicht mehr im Schloss: weg
    db.flush()
    assert (order.id,) not in _seen(db, who) and not access.may(who, [ref], viewers=order.viewers)


def test_the_payment_file_is_seen_by_the_admin_only(db, office, thomas):
    """T1: der Wächter des Schlosses der Zahlungsdatei – auch die zweite Person sieht sie nicht."""
    company, admin, anna = office
    who, order = thomas
    signing.sign_here(db, order, who, _png())
    doc, _ = payroll.make_file(db, admin, company.object_id, JAN)
    db.flush()
    assert doc.viewers == [admin.object_id] and (doc.id,) in _seen(db, admin)
    for viewer in (who, anna, None):
        assert (doc.id,) not in _seen(db, viewer)
    assert access.may(admin, documents.refs_of(db, [doc.id])[doc.id], viewers=doc.viewers)


def test_the_second_person_has_the_task_until_she_signs(db, office, thomas):
    company, admin, anna = office
    who, order = thomas
    [task] = _order_tasks(db, who)
    assert task.object_id == order.object_id and task.part == "unterschriften" and not _order_tasks(db, admin)
    assert task.name is None and anna.last_name not in str(task)                      # weder Betrag noch Name
    signing.sign_here(db, order, who, _png())
    assert not _order_tasks(db, who)
    payroll.make_file(db, admin, company.object_id, JAN)


def test_no_task_for_an_order_that_no_longer_counts(db, office, thomas):
    company, admin, anna = office
    who, order = thomas
    _iban(db, admin, anna, OTHER_IBAN)
    assert not _order_tasks(db, who)
    pay_journal.set_checker(db, admin, company.object_id, None)
    assert pay_journal.waiting(db) == []


# ── Z5 · Unterschrieben gilt nur, was auf dem Papier steht ──────────────────────────────────────────

def _iban(db, admin, person, iban):
    staff_facts.write(db, admin, person, kind="iban", value={"iban": iban}, valid_from=date(2026, 12, 21))
    db.flush()


def test_another_account_after_the_signature_needs_a_new_order(db, office, thomas):
    """Bug-Form: dieselbe Abrechnung, ein anderes Konto – die Datei ging hinaus, die Unterschrift stand unter dem alten."""
    company, admin, anna = office
    who, order = thomas
    signing.sign_here(db, order, who, _png())
    assert payroll_view.run(db, admin, company.object_id, JAN)["order"]["state"] == "signed"
    _iban(db, admin, anna, OTHER_IBAN)
    seen = payroll_view.run(db, admin, company.object_id, JAN)
    assert seen["order"]["state"] == "changed" and "neuen Auftrag" in seen["file_problem"]
    with pytest.raises(Conflict, match="geändert, was ausbezahlt wird"):
        payroll.make_file(db, admin, company.object_id, JAN)
    second = pay_journal.make_order(db, admin, company.object_id, JAN)
    assert second.id != order.id
    signing.sign_here(db, second, who, _png())
    payroll.make_file(db, admin, company.object_id, JAN)


def test_another_account_of_ours_after_the_signature_needs_a_new_order(db, office, thomas):
    """Auch das Konto der Gesellschaft steht auf dem Auftrag; ein anderer Tag der Ausführung ändert nichts."""
    company, admin, anna = office
    who, order = thomas
    assert ib.grouped(company.iban) in documents.raw_of(db, order).decode()
    signing.sign_here(db, order, who, _png())
    todo = payroll.pending(db, company, JAN)
    todo.execution = date(2027, 1, 29)
    assert pay_journal.order_state(db, company.object_id, JAN, todo.slip_ids, who.object_id, todo.payments)[0].state == "signed"
    company.iban = OTHER_IBAN
    db.flush()
    with pytest.raises(Conflict, match="von welchem Konto"):
        payroll.make_file(db, admin, company.object_id, JAN)
    signing.sign_here(db, pay_journal.make_order(db, admin, company.object_id, JAN), who, _png())
    payroll.make_file(db, admin, company.object_id, JAN)


def test_the_checksum_covers_name_account_and_amount():
    base = [("Anna Muster", "CH93 0076 2011 6238 5295 7", D("5000.00")), ("Bea", "CH6600762011623852958", D("1.00"))]
    ours = "CH4431999123000889012"
    same = pc.payouts(base, ours)
    assert pc.payouts(base[::-1], "ch44 3199 9123 0008 8901 2") == same == pc.payouts(
        [("Anna Muster", "ch9300762011623852957", D(5000)), base[1]], ours)
    for i, value in enumerate(("Anna Meier", "CH6600762011623852958", D("5000.05"))):
        row = list(base[0])
        row[i] = value
        assert pc.payouts([tuple(row), base[1]], ours) != same
    assert pc.payouts([(base[0][0], base[1][1], base[0][2]), (base[1][0], base[0][1], base[1][2])], ours) != same      # Konten vertauscht


def test_an_order_from_before_without_checksum_counts_as_changed(db, office, thomas):
    company, admin, anna = office
    who, order = thomas
    last = pay_journal.orders_of(db, company.object_id, JAN)[-1]
    old = {k: v for k, v in last.payload.items() if k != "payouts"}
    db.expunge(last)
    fake = Log(event="pay.order", object_id=company.object_id, payload=old)
    todo = payroll.pending(db, company, JAN)
    real = pay_journal.orders_of
    pay_journal.orders_of = lambda *a: [fake]
    try:
        state, _ = pay_journal.order_state(db, company.object_id, JAN, todo.slip_ids, who.object_id, todo.payments)
    finally:
        pay_journal.orders_of = real
    assert state.state == "changed"


# ── Z1 · Die Bankzeile findet ihre Datei ────────────────────────────────────────────────────────────

NOVEMBER = date(2026, 11, 25)


@pytest.mark.parametrize("filed,found", [(date(2026, 9, 26), True), (date(2026, 9, 25), False),
                                         (date(2026, 12, 2), True), (date(2026, 12, 3), False)])
def test_the_window_is_sixty_days_back_and_a_week_ahead(db, staff, firm, filed, found):
    event = wages(db, staff, firm, ["4400.00"], day=filed)
    read(db, staff, firm, month("20000", one("-4400.00", "2026-11-25")))
    row, = rows(db, staff, firm)
    assert (bool(row["suggestion"]) and row["suggestion"]["word"] == "payroll") is found
    if found:
        say(db, staff, firm, row, "payroll")
        assert event.id not in {f.event for f in bank_explain.Pool(db, firm.object_id).pay_files}
    else:
        with pytest.raises(Invalid, match="höchstens 60 Tage"):
            say(db, staff, firm, row, "payroll")


def test_equal_wages_go_to_the_nearest_file(db, staff, firm):
    """Bug-Form: jeden Monat derselbe Lohn – die Zeile vom November nahm die erste Datei, die vom Oktober."""
    october = wages(db, staff, firm, ["4400.00"], day=date(2026, 10, 23))
    november = wages(db, staff, firm, ["4400.00"], day=date(2026, 11, 24))
    read(db, staff, firm, month("20000", one("-4400.00", "2026-11-25")))
    pool = bank_explain.Pool(db, firm.object_id)
    line = pool_line(db, pool)
    assert pool.payroll_of(line, [line])[0].event == november.id
    say(db, staff, firm, rows(db, staff, firm)[0], "payroll")
    assert [f.event for f in bank_explain.Pool(db, firm.object_id).pay_files] == [october.id]


def pool_line(db, pool):
    from app.models import BankLine
    return db.get(BankLine, next(iter(pool.open)))


def test_wages_that_come_back_are_a_claim_in_both_directions():
    """Eine zurückgewiesene Lohnzahlung: herein ins Guthaben, die zweite Zahlung wieder hinaus – am Ende 0."""
    for amount in ("4400.00", "-4400.00"):
        assert "advance" in bw.choices(D(amount)) and bw.word_problem("advance", D(amount), "Anna, Konto geschlossen") is None
        assert bw.word_problem("advance", D(amount), "")[0] == "note"
    moves = [*lg.bank_word("advance", D("4400")), *lg.bank_word("advance", D("-4400"))]
    assert {a for a, _ in moves} == {ac.BRIDGE, ac.CLAIMS} and sum(c for a, c in moves if a == ac.CLAIMS) == 0


# ── Z3 · Rechnungen der Sozialversicherungen ────────────────────────────────────────────────────────

NO_VAT = [BillLineIn(kind="cost", text="AHV-Akonto März", price="1250.00", tax_code="none")]


def _social(db, paper, place, **kw):
    return _bill(paper, _supplier(db, "Ausgleichskasse St. Gallen").object_id, lines=kw.pop("lines", NO_VAT), cost_kind="social", day=JAN, **kw)


def _calm(monkeypatch):
    from app.core import clock as uhr
    monkeypatch.setattr(uhr, "today", lambda: date(2027, 3, 10))


def test_a_social_bill_settles_the_debt_of_the_payroll(db, staff, monkeypatch):
    """Von der Rechnung bis ins Buch: Lohnlauf bucht Aufwand und Schuld (223), die Rechnung gleicht nur die Schuld aus."""
    from app.services import sites
    from app.services.ledger import Book
    _calm(monkeypatch)
    home = sites.find_operator(db)
    seen = expenses.preview(db, staff, home.object_id, _social(db, _paper(db, home.object_id), home), at_order=False)
    assert seen["rows"][0]["code"] == "none"
    before = _balances(Book(db, home))
    event = expenses.book(db, staff, home.object_id, _social(db, _paper(db, home.object_id, name="Zwei"), home, number="R-2"), at_order=False)
    db.flush()
    after = _balances(Book(db, home))
    moved = {a: after.get(a, 0) - before.get(a, 0) for a in {*after, *before} if after.get(a, 0) != before.get(a, 0)}
    assert moved == {ac.SOCIAL: D(1250), ac.SUPPLIERS: D(-1250)}
    assert not [a for a in moved if ac.side_of(a) == ac.PROFIT]                          # kein zweiter Aufwand
    assert vat_return.purchase([], "social") == [] and event.id
    wage = lg.balances(lg.merged("x", JAN, lg.wages({"earnings": [{"kind": "wage", "amount": "5000.00"}], "deductions": [
        {"kind": "ded_ahv", "amount": "600.00"}], "after_net": [], "employer": {"total": "650.00"}, "payout": "4400.00"}, JAN)), JAN)
    assert wage[ac.SOCIAL] == D(-1250)                                                    # Lohnlauf und Rechnung heben sich auf


def _balances(book):
    return dict(lg.balances(book.postings, date(2099, 1, 1)))


@pytest.mark.parametrize("code", ["normal", "reduced", "lodging"])
def test_a_social_bill_never_carries_vat(db, staff, monkeypatch, code):
    from app.services import sites
    _calm(monkeypatch)
    place = sites.find_operator(db).object_id
    lines = [*NO_VAT, BillLineIn(kind="cost", text="Gebühr", price="10.00", tax_code=code)]
    with pytest.raises(Invalid, match="nie MWST") as err:
        expenses.preview(db, staff, place, _social(db, _paper(db, place), place, lines=lines), at_order=False)
    assert err.value.field == "lines.1.tax_code"


def test_vat_by_hand_and_import_refuse_the_social_kind(db, staff, monkeypatch):
    from app.schemas.expenses import CompanyImportIn
    from app.schemas.vat import VatEntryIn
    from app.services import sites
    _calm(monkeypatch)
    with pytest.raises(Invalid, match="nie MWST") as err:
        _enter(db, staff, cost_kind="social")
    assert err.value.field == "cost_kind"
    assert vat_returns.cost_kinds is ck and "social =" not in VatEntryIn.model_fields["cost_kind"].description
    place = sites.find_operator(db).object_id
    paper = _paper(db, place, art=expenses.IMPORT_ART)
    data = CompanyImportIn(document=paper.object_id, party=_supplier(db).object_id, number="V-1", day=JAN, tax="81.00", cost_kind="social")
    with pytest.raises(Invalid, match="nie MWST") as err:
        expenses.prepare_import(db, staff, place, data, at_order=False)
    assert err.value.field == "cost_kind"


def test_the_social_kind_in_the_tables():
    assert ac.COSTS["social"] == ac.SOCIAL == 223 and "Sozialversicherungen" in ck.KINDS["insurance"].hint
    assert [k for k, c in ck.KINDS.items() if not c.vat] == ["social"] and "social" not in ck.with_vat()
    assert ck.vat_problem(None) is None and ck.vat_problem("insurance") is None
    # Was früher unter «Versicherungen und Gebühren» stand, lässt sich umbuchen.
    assert ac.hand_problem(ac.SOCIAL, 704) is None


# ── C3 · Der Arbeitssatz ────────────────────────────────────────────────────────────────────────────

def test_the_rate_counts_only_people_who_stamp(db, office, monkeypatch):
    """Anna stempelt 100 h im Januar und hat im Februar Ferien; der Chef stempelt nie. Bug-Form: sein Lohn machte jede Stunde teurer."""
    company, admin, anna = office
    slip = type("Slip", (), {})
    feb = date(2027, 2, 1)
    found = []
    for who, when in ((anna, JAN), (anna, feb), (admin, JAN), (admin, feb)):
        s = slip()
        s.person_object_id, s.month, s.slip = who.object_id, when, {"from": when.isoformat()}
        found.append(s)
    monkeypatch.setattr(pay_slips, "slips", lambda db, company: found)
    monkeypatch.setattr(costing.costing, "wage_cost", lambda s: D(5000))
    stamped = {anna.object_id: {(JAN, None): 6000}, admin.object_id: {(JAN, None): 0}}
    monkeypatch.setattr(task_time, "by_month", lambda db, p: stamped[p.object_id])
    assert costing.rate(db, company.object_id, date(2027, 2, 10)).value == D("50.00")
    stamped[admin.object_id] = {(JAN, None): 6000}                      # Gegenprobe: stempelt er, zählt er
    assert costing.rate(db, company.object_id, date(2027, 2, 10)).value == D("50.00")
    stamped[anna.object_id][(feb, None)] = 3000                         # Februar: 5000 für 50 h, der Chef hat dort Ferien
    stamped[admin.object_id] = {}
    assert costing.rate(db, company.object_id, date(2027, 3, 10)).value == D("66.67")


# ── T4 · Ein Fehler der Datenbank nennt keine Werte ─────────────────────────────────────────────────

def test_a_database_error_never_shows_its_values():
    with engine.connect() as con, pytest.raises(DBAPIError) as err:
        con.execute(text("SELECT CAST(:ahv AS integer) / 0, :lohn"), {"ahv": 7569217, "lohn": "6700.00"})
    assert "6700.00" not in str(err.value) and "7569217" not in str(err.value) and "hidden" in str(err.value)
