"""►►► **Der Jahresabschluss über den echten Weg** (Buchhaltung 4, Soll ``docs/history/2026-12-22-buchhaltung-4.md``). ◄◄◄

Die Zahlen selbst prüft ``test_jahresabschluss_rechnen`` (rein); hier steht der Weg: abschliessen → entscheiden → unterschreiben →
genehmigen, und dass die Monate davon unberührt bleiben."""

# ruff: noqa: F811
from __future__ import annotations

import io
import zipfile
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm.attributes import set_committed_value

from app.domain import accounts as ac
from app.domain import ledger as lg
from app.domain import payroll_time as rules
from app.domain import year as dy
from app.domain.errors import Conflict, Forbidden, Invalid, NotFound
from app.models import Attachment, Document, Log, OrderFinish, StepFact, VatRelease, Voucher, YearEntry
from app.schemas.expenses import BillLineIn
from app.schemas.money import ServiceIn
from app.schemas.year import YearOut
from app.services import attachments, documents, expenses, invoices, ledger_close, ledger_view, payments, pieces, signing, tasks, vat_package, vat_release, vat_returns, year_close, year_paper
from app.services import money as beleg
from app.services.inventory import Inventory
from app.services.ledger import Book
from tests import invariants
from tests.factories import new_person
from tests.test_ausgaben import _bill, _paper, _supplier
from tests.test_bankauszug import OTHER
from tests.test_buchhaltung_befunde import MAR, bill, firm, on, rate  # noqa: F401
from tests.test_e9_stueck import _bill_line
from tests.test_e12_womit import BAR, PART, _article, _done, _order
from tests.test_geld import line, make_order
from tests.test_lohn_d2a import clock, office  # noqa: F401
from tests.test_zahlungen import db, staff  # noqa: F401

D = Decimal
ANSWERS = {key: {"yes": False, "text": ""} for key in dy.QUESTIONS}
NOTES = {"staff": "10", "audit": True, "answers": ANSWERS, "short": {}}


def book(db, firm):
    return Book(db, firm)


def saldo(db, firm, until):
    return lg.balances(book(db, firm).shown, until)


def ok(db):
    found = invariants.run(db, only={"I41", "I42", "I43"})
    assert {f.check.key: f.violations for f in found} == {"I41": [], "I42": [], "I43": []}


def sell(db, staff, net, currency=None, title="Kran"):
    o = make_order(db, staff)
    beleg.add_line(db, o.object_id, line(quantity="1", price=net))
    if currency:
        beleg.set_currency(db, o.object_id, currency)
    return invoices.release(db, staff, o.object_id, ServiceIn())


def quarters(db, staff, firm, year):
    for n in range(1, 5):
        q = f"{year}-Q{n}"
        vat_release.release(db, staff, firm.object_id, q, vat_returns.view(db, staff, firm.object_id, q)["checksum"])


@pytest.fixture
def year(db, staff, firm, on):
    """2027 mit Stammkapital, Verkauf 20'000, Einkauf 3'000 – die Uhr steht danach am 10. Januar 2028, alles festgeschrieben."""
    firm.time_rules = {**(firm.time_rules or {}), "canton": "SG"}
    ledger_view.rebook(db, staff, firm.object_id, day=MAR, origin=ac.CAPITAL, to=112, amount=D(20000), reason="Einlage")
    sell(db, staff, "20000.00")
    bill(db, staff, firm, _supplier(db, "Büro AG"), "3000.00", number="B-1")
    on(date(2028, 1, 10))
    quarters(db, staff, firm, 2027)
    return firm


def decide(db, staff, firm, year=2027, **own):
    """Jeden Punkt: mein Betrag, sonst der Vorschlag, sonst 0 – die Steuer zuletzt."""
    for item in [*(i for i in dy.NEEDED if i != dy.TAX), dy.TAX]:
        y = year_close.Year(db, firm, year)
        if item in own:
            year_close.decide(db, staff, firm.object_id, year, item, amount=own[item], reason="Laut Liste")
        elif item == dy.CUTOFF or y.proposals.get(item, year_close.Proposal()).amount is not None:
            year_close.decide(db, staff, firm.object_id, year, item)
        else:
            year_close.decide(db, staff, firm.object_id, year, item, amount="0")
    year_close.set_notes(db, staff, firm.object_id, year, NOTES)


def view(db, staff, firm, year=None):
    return YearOut.model_validate(year_close.view(db, staff, firm.object_id, year))


def signed(db, staff, firm, year=2027):
    """Drucken, von Hand unterschreiben, den Scan ablegen."""
    doc = year_close.make_paper(db, staff, firm.object_id, year)
    scan, _ = documents.file(db, raw=f"%PDF-1.4 {doc.object_id}".encode(), filename="s.pdf", mime="application/pdf", art="Jahresrechnung",
                             name="Unterschrieben", source="scan", refs=[], actor=staff)
    documents.replace(db, scan, doc.object_id, staff)
    db.flush()
    return doc


def scan_of(db, staff, raw, art="Jahresrechnung"):
    return documents.file(db, raw=b"%PDF-1.4 " + raw, filename="s.pdf", mime="application/pdf", art=art, name="Scan", source="scan",
                          refs=[], actor=staff)[0]


def written(db, doc):
    return attachments.bytes_of(db.get(Attachment, doc.file_id)).decode()


def card(seen, item):
    return next(c for c in seen.cards if c.item == item)


# ── Der ganze Weg ───────────────────────────────────────────────────────────────────────────

def test_the_whole_way_from_open_to_approved(db, staff, year, on):
    seen = view(db, staff, year)
    assert (seen.year, seen.paper.state, seen.profit) == (2027, "none", D("17000.00"))
    assert seen.halts == [] and len(year_close.Year(db, year, 2027).halts) == len(dy.NEEDED) + 1
    with pytest.raises(Conflict, match="noch offen"):
        year_close.make_paper(db, staff, year.object_id, 2027)
    decide(db, staff, year, stock="500", warranty="300")
    seen = view(db, staff, year)
    assert seen.halts == [] and seen.own == D(20000) + seen.profit
    tax = dy.tax_of(D("17200.00"), D(0), "SG")
    assert seen.tax == tax and seen.profit == D("17200.00") - tax
    doc = signed(db, staff, year)
    with pytest.raises(Conflict, match="bleibt, wie sie ist"):
        documents.replace(db, doc, view(db, staff, year).paper.signed, staff)
    seen = view(db, staff, year)
    assert seen.paper.state == "signed" and seen.halts == []
    with pytest.raises(Conflict, match="unterschrieben"):
        year_close.decide(db, staff, year.object_id, 2027, dy.STOCK, amount="0", reason="x")
    with pytest.raises(Invalid) as e:
        year_close.approve(db, staff, year.object_id, 2027, date(2027, 12, 31))
    assert e.value.field == "day"
    on(date(2028, 3, 10))
    year_close.approve(db, staff, year.object_id, 2027, date(2028, 3, 9))
    assert view(db, staff, year, 2027).paper.approved == date(2028, 3, 9)
    kept = saldo(db, year, date(2028, 3, 1))
    assert -kept[ac.RESERVE] == dy.reserve_of(seen.profit, {ac.CAPITAL: D(-20000)}) == (seen.profit * D("0.05")).quantize(D("0.01"))
    with pytest.raises(Conflict, match="schon genehmigt"):
        year_close.approve(db, staff, year.object_id, 2027, date(2028, 3, 9))
    with pytest.raises(Conflict, match="genehmigt"):
        year_close.reopen(db, staff, year.object_id, 2027, "Doch")
    ok(db)


def test_the_paper_and_the_inventory_say_what_was_decided(db, staff, year):
    decide(db, staff, year, stock="500")
    doc = signed(db, staff, year)
    html = written(db, doc)
    for w in ("Total Aktiven", "Total Passiven", "Jahresgewinn", "Anhang", "Vortrag auf neue Rechnung", "Stammkapital"):
        assert w in html, w
    [stock] = [d for d in db.query(Document).filter(Document.art == "Inventar")]
    assert "Unterschied: Laut Liste" in written(db, stock) and stock.viewers == [staff.object_id]


# ── Eine eigene Schicht ─────────────────────────────────────────────────────────────────────

def test_a_closing_in_april_leaves_the_written_months_alone(db, staff, year, on):
    """Pflichttest 1: Januar bis März 2028 stehen fest, dann erst der Abschluss 2027."""
    sell(db, staff, "1000.00")
    on(date(2028, 4, 12))
    q = vat_returns.view(db, staff, year.object_id, "2028-Q1")
    vat_release.release(db, staff, year.object_id, "2028-Q1", q["checksum"])
    before = [(c.month, c.sha256) for c in book(db, year).closings]
    assert before[-1][0] == date(2028, 3, 1)
    decide(db, staff, year, stock="500")
    year_close.add_row(db, staff, year.object_id, 2027, kind="late", amount="400", reason="Strom Dezember", account=704)
    year_close.decide(db, staff, year.object_id, 2027, dy.TAX)
    b = book(db, year)
    assert ledger_close.broken(b) is None and ledger_close.differs(b) is None
    assert [(c.month, c.sha256) for c in b.closings] == before
    signed(db, staff, year)
    now = ledger_view.view(db, staff, year.object_id, "2028-03")
    assert now["profit"] == D("1400.00") and now["from_last_year"] == D("400.00")
    assert now["since"] == date(2028, 1, 1)
    ok(db)


def test_a_row_changes_after_january_is_written(db, staff, year, on):
    """Pflichttest 2: ein Entscheid ändert sich, nachdem der Januar steht – beide Seiten gehen mit."""
    on(date(2028, 2, 10))
    ledger_close.close(db, staff, year.object_id, date(2028, 1, 31))
    year_close.add_row(db, staff, year.object_id, 2027, kind="late", amount="400", reason="Strom", account=704)
    [row] = card(view(db, staff, year), dy.CUTOFF).rows
    year_close.remove_row(db, staff, year.object_id, 2027, row.id)
    assert card(view(db, staff, year), dy.CUTOFF).rows == [] and ac.ACCRUED not in saldo(db, year, date(2028, 1, 1))
    year_close.add_row(db, staff, year.object_id, 2027, kind="late", amount="450", reason="Strom", account=704)
    assert saldo(db, year, date(2027, 12, 1))[ac.ACCRUED] == D(-450) and ac.ACCRUED not in saldo(db, year, date(2028, 1, 1))
    ok(db)
    with pytest.raises(NotFound):
        year_close.remove_row(db, staff, year.object_id, 2027, row.id)


def test_the_stock_over_two_years_books_the_difference(db, staff, year, on):
    """Pflichttest 3: 500, dann 800 – im zweiten Jahr nur 300."""
    decide(db, staff, year, stock="500")
    signed(db, staff, year)
    sell(db, staff, "2000.00")
    on(date(2029, 1, 10))
    quarters(db, staff, year, 2028)
    decide(db, staff, year, 2028, stock="800")
    assert saldo(db, year, date(2028, 12, 1))[ac.STOCK] == D(800)
    y = year_close.Year(db, year, 2028)
    assert y.result[501] == D(-300)
    html = written(db, signed(db, staff, year, 2028))
    assert "31.12.2028" in html and "31.12.2027" in html
    ok(db)


def test_a_euro_invoice_across_the_year(db, staff, firm, on):
    """Pflichttest 4: offen am 31.12. zum Stichtagskurs, zurück am 1. Januar, bezahlt im Februar – über beide Jahre die echte Differenz."""
    rate(db, staff, MAR, "0.95")
    doc = sell(db, staff, "1000.00", "EUR")
    on(date(2028, 1, 10))
    quarters(db, staff, firm, 2027)
    seen = view(db, staff, firm)
    assert card(seen, dy.RATE).state == "open"
    with pytest.raises(Invalid, match="Franken ein Euro"):
        year_close.decide(db, staff, firm.object_id, 2027, dy.RATE, amount="93.1", reason="ESTV")
    with pytest.raises(Invalid) as e:
        year_close.decide(db, staff, firm.object_id, 2027, dy.RATE, amount="0.92")
    assert e.value.field == "reason"
    year_close.decide(db, staff, firm.object_id, 2027, dy.RATE, amount="0.92", reason="Kursliste ESTV")
    dec = saldo(db, firm, date(2027, 12, 1))
    assert dec[ac.CUSTOMERS] == D("994.52") and dec[ac.RATES] == D("32.43")         # 1'081 × 0.03
    on(date(2028, 2, 10))
    voucher = book(db, firm).vouchers[next(iter(book(db, firm).vouchers))]
    payments.record(db, staff, voucher, day=date(2028, 2, 9), amount=D("1081.00"), method="bank", chf=D("1000.00"))
    feb = saldo(db, firm, date(2028, 2, 1))
    assert ac.CUSTOMERS not in feb and feb[ac.RATES] == D("26.95")                  # 1'026.95 − 1'000.00
    assert doc is not None
    ok(db)


# ── Das erste Geschäftsjahr ─────────────────────────────────────────────────────────────────

def test_a_long_first_year(db, staff, firm, on):
    """Pflichttest 5: gegründet im November 2026, das erste Jahr endet am 31.12.2027 – 2026 ist kein eigener Abschluss."""
    nr = firm.object_id
    on(date(2026, 12, 5))
    bill(db, staff, firm, _supplier(db, "Notar"), "800.00", number="N-1")
    with pytest.raises(Invalid) as e:
        year_close.set_first_year(db, staff, nr, date(2026, 11, 12), date(2027, 6, 30))
    assert e.value.field == "end"
    assert view(db, staff, firm).years == [2026]
    year_close.set_first_year(db, staff, nr, date(2026, 11, 12), date(2027, 12, 31))
    assert view(db, staff, firm).years == [] and f"books-year:{nr}:2026" not in {t.key for t in tasks.collect(db)}
    on(date(2027, 12, 22))
    seen = view(db, staff, firm)
    assert (seen.years, seen.year, seen.first, seen.profit) == ([2027], 2027, True, D("-800.00"))
    assert ledger_view.view(db, staff, nr, "2027-12")["profit"] == D("-800.00")
    assert f"books-year:{nr}:2027" in {t.key for t in tasks.collect(db)}


def test_the_second_year_waits_for_the_first(db, staff, year, on):
    """Pflichttest 6."""
    on(date(2029, 1, 10))
    quarters(db, staff, year, 2028)
    assert any("Jahresrechnung 2027 unterschreiben" in h for h in view(db, staff, year, 2028).halts)
    decide(db, staff, year)
    signed(db, staff, year)
    assert not any("2027" in h for h in view(db, staff, year, 2028).halts)
    decide(db, staff, year, 2028)
    signed(db, staff, year, 2028)
    with pytest.raises(Conflict, match="baut darauf auf"):
        year_close.reopen(db, staff, year.object_id, 2027, "Fehler")


# ── Vorschläge ──────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def running(db, staff, firm, on):
    """Zehn Schrauben zu 6.00 gekauft und eingelagert; ein Kundenauftrag (Preis 50) nahm 4 davon und läuft noch."""
    on(date(2027, 12, 10))
    screw = _article(db, staff, PART, "Schraube")
    supplier, row = _bill_line(db, staff)
    made = pieces.receive(db, staff, screw, pieces.Incoming(origin="supplier", party=supplier.object_id, count=10, line=row.id))
    order, carrier = _order(db, staff, [{"article": screw.object_id, "quantity": "4"}], count=1, billing="at_end")
    beleg.add_line(db, order.object_id, line(quantity="1", price="50.00"))
    _done(db, staff, order, carrier[0], *made[:4])
    return firm, order, made


def test_material_is_either_in_stock_or_in_an_order(db, staff, running):
    """10 × 6.00 gekauft: 36.00 im Lager, 24.00 im Auftrag – nie doppelt, nie weg."""
    firm, order, _ = running
    got = year_close.Year(db, firm, 2027).proposals
    assert got[dy.STOCK].amount == D(36)
    assert (got[dy.WIP].amount, [r.object_id for r in got[dy.WIP].rows if r.amount]) == (D(24), [order.object_id])


def test_an_order_is_never_worth_more_than_its_price(db, staff, running):
    firm, order, _ = running
    [ln] = beleg.lines_of(db, beleg.voucher_of(db, order))
    beleg.drop_line(db, order.object_id, ln.id)
    beleg.add_line(db, order.object_id, line(quantity="1", price="20.00"))
    assert year_close.Year(db, firm, 2027).proposals[dy.WIP].amount == D(20)


def test_goods_billed_in_january_count_only_with_their_bill(db, staff, firm, on):
    """Ware da, Rechnung erst im Januar: zählt erst im Lager, wenn die Rechnung ins alte Jahr genommen ist – sonst stiege der Gewinn
    aus nichts."""
    bill(db, staff, firm, _supplier(db, "Büro AG"), "900.00", number="B-1")
    on(date(2028, 1, 10))
    screw = _article(db, staff, PART, "Schraube")
    supplier, order = _supplier(db, "Schrauben AG"), make_order(db, staff)
    goods = BillLineIn(kind="goods", text="Schraube", quantity="100", unit="Stk", price="6.00", tax_code="normal")
    ev = expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id), supplier.object_id, day=date(2028, 1, 5), lines=[goods]),
                       at_order=True)
    [row] = [ln for ln in beleg.lines_of(db, db.get(Voucher, ev.voucher_id)) if ln.money_event_id == ev.id]
    pieces.receive(db, staff, screw, pieces.Incoming(origin="supplier", party=supplier.object_id, count=100, line=row.id))
    y = year_close.Year(db, firm, 2027)
    assert y.proposals[dy.STOCK].amount == 0
    [late] = [r for r in y.proposals[dy.CUTOFF].rows if r.kind == dy.LATE]
    assert (late.amount, late.account) == (D(600), 501)
    year_close.add_row(db, staff, firm.object_id, 2027, kind="late", amount="600", reason="Schrauben", ref=late.ref)
    y = year_close.Year(db, firm, 2027)
    assert y.proposals[dy.STOCK].amount == D(600) and not [r for r in y.proposals[dy.CUTOFF].rows if r.ref == late.ref]
    year_close.decide(db, staff, firm.object_id, 2027, dy.STOCK)
    assert year_close.Year(db, firm, 2027).profit == D(-900)                  # gekauft und noch da: kein Gewinn, kein Verlust


def test_the_stock_counts_what_was_there_on_the_last_day(db, staff, year):
    """Pflichttest 7: am 1. Januar und im März dieselbe Zahl – was nach dem 31. Dezember kam, zählt nicht."""
    rohr = _article(db, staff, BAR, "Rohr")
    p, = pieces.receive(db, staff, rohr, pieces.Incoming(origin="found", content="6", reason="Anfangsbestand"))
    b, now = book(db, year), p.created_at.year
    assert [i.object_id for i in Inventory(b, now).stock] == [p.object_id] and Inventory(b, now - 1).stock == []
    assert year_close.Year(db, year, max(now, 2027)).proposals[dy.STOCK].gaps


def test_a_changed_proposal_opens_the_card_again(db, staff, year):
    decide(db, staff, year)
    assert view(db, staff, year).halts == []
    year_close.add_row(db, staff, year.object_id, 2027, kind="late", amount="1000", reason="Fremdarbeit", account=502)
    seen = view(db, staff, year)
    assert card(seen, dy.TAX).state == "again" and any("rechnet heute anders" in h for h in year_close.Year(db, year, 2027).halts)


def test_a_printed_paper_is_out_of_date_after_a_change(db, staff, year):
    decide(db, staff, year)
    year_close.make_paper(db, staff, year.object_id, 2027)
    assert view(db, staff, year).paper.state == "waiting"
    with pytest.raises(Conflict, match="liegt schon"):
        year_close.make_paper(db, staff, year.object_id, 2027)
    year_close.decide(db, staff, year.object_id, 2027, dy.WARRANTY, amount="100", reason="Kran Halle 2")
    assert view(db, staff, year).paper.state == "changed"


def test_reopening_needs_a_reason_and_a_new_signature(db, staff, year):
    decide(db, staff, year)
    old = signed(db, staff, year)
    with pytest.raises(Invalid):
        year_close.reopen(db, staff, year.object_id, 2027, "  ")
    year_close.reopen(db, staff, year.object_id, 2027, "Treuhänder: Rückstellung fehlt")
    assert view(db, staff, year).paper.state == "none"
    year_close.decide(db, staff, year.object_id, 2027, dy.WARRANTY, amount="100", reason="Kran")
    year_close.decide(db, staff, year.object_id, 2027, dy.TAX)
    assert signed(db, staff, year).object_id != old.object_id
    assert view(db, staff, year).paper.state == "signed"


def test_a_delivery_counts_on_its_day_not_when_it_was_typed(db, staff, running, on):
    """Geliefert am 30. Dezember, erfasst am 5. Januar: Der Auftrag gehört ins alte Jahr, das Stück ist nicht mehr da."""
    firm, order, _ = running
    carrier = db.query(StepFact.piece_id).filter(StepFact.order_id == order.id, StepFact.piece_id.isnot(None)).first()[0]
    on(date(2028, 1, 10))
    db.add(OrderFinish(order_id=order.id, piece_id=carrier, outcome="good", target="customer", day=date(2027, 12, 30),
                       created_at=datetime(2028, 1, 5, tzinfo=timezone.utc), created_by=staff.id))
    db.flush()
    found = Inventory(book(db, firm), 2027)
    assert carrier in found.delivered and order.id in found._finished
    [row] = [r for r in year_close.Year(db, firm, 2027).proposals[dy.CUTOFF].rows if r.kind == dy.UNBILLED]
    assert row.amount == D(50)


# ── Die Unterschrift gilt nur für genau diese Zahlen (Revisor, 22.12.2026) ─────────────────

def test_an_old_paper_never_signs_new_numbers(db, staff, year):
    decide(db, staff, year)
    old = year_close.make_paper(db, staff, year.object_id, 2027)
    year_close.decide(db, staff, year.object_id, 2027, dy.WARRANTY, amount="100", reason="Kran")
    with pytest.raises(Conflict, match="gilt nicht mehr") as e:
        documents.replace(db, scan_of(db, staff, b"alt"), old.object_id, staff)
    assert e.value.field == "replaces" and view(db, staff, year).paper.state == "changed"


def test_a_bill_after_printing_stops_the_signature(db, staff, year, on):
    """Kommt nach dem Drucken eine Rechnung fürs alte Jahr, sagt der Mensch zuerst etwas dazu; sagt er dasselbe, gilt das Papier."""
    decide(db, staff, year)
    doc = year_close.make_paper(db, staff, year.object_id, 2027)
    bill(db, staff, year, _supplier(db, "Treuhand"), "8000.00", number="T-1")
    with pytest.raises(Conflict, match="offene Punkte"):
        documents.replace(db, scan_of(db, staff, b"a"), doc.object_id, staff)
    year_close.decide(db, staff, year.object_id, 2027, dy.CUTOFF)
    documents.replace(db, scan_of(db, staff, b"a"), doc.object_id, staff)
    assert view(db, staff, year).paper.state == "signed"


def test_a_reference_is_no_signature(db, staff, year):
    """Eine Referenz am Dokument unterschreibt nicht und löst keine Unterschrift; Unterschriebenes bleibt, auch nach dem Öffnen."""
    decide(db, staff, year)
    doc = year_close.make_paper(db, staff, year.object_id, 2027)
    documents.attach(db, doc, scan_of(db, staff, b"einladung", "Einladung").object_id)
    assert view(db, staff, year).paper.state == "waiting"
    for r in documents.refs_of(db, [doc.id])[doc.id]:
        if not r.field:
            documents.detach(db, doc, r.id)
    scan = scan_of(db, staff, b"echt")
    documents.replace(db, scan, doc.object_id, staff)
    [ref] = [r for r in documents.refs_of(db, [doc.id])[doc.id] if not r.field]
    documents.detach(db, doc, ref.id)
    assert view(db, staff, year).paper.signed == scan.object_id
    year_close.reopen(db, staff, year.object_id, 2027, "Fehler")
    for d in (doc, scan):
        assert "bleibt, wie sie ist" in documents.delete_problem(db, d)
    again = year_close.make_paper(db, staff, year.object_id, 2027)
    assert again.id != doc.id and "Fassung 2" in written(db, again) and view(db, staff, year).paper.state == "waiting"
    with pytest.raises(Conflict, match="gehört schon"):
        documents.replace(db, scan, again.object_id, staff)


def test_the_years_are_signed_and_approved_in_order(db, staff, year, on):
    on(date(2029, 1, 10))
    quarters(db, staff, year, 2028)
    assert {f"books-year:{year.object_id}:{y}" for y in (2027, 2028)} <= {t.key for t in tasks.collect(db)}
    decide(db, staff, year)
    signed(db, staff, year)
    decide(db, staff, year, 2028)
    later = year_close.make_paper(db, staff, year.object_id, 2028)
    year_close.reopen(db, staff, year.object_id, 2027, "Fehler")
    with pytest.raises(Conflict):
        documents.replace(db, scan_of(db, staff, b"2028"), later.object_id, staff)
    signed(db, staff, year)
    documents.replace(db, scan_of(db, staff, b"2028"), later.object_id, staff)
    with pytest.raises(Conflict, match="Zuerst die Jahresrechnung 2027 genehmigen"):
        year_close.approve(db, staff, year.object_id, 2028, date(2029, 1, 10))
    year_close.approve(db, staff, year.object_id, 2027, date(2029, 1, 10))
    year_close.approve(db, staff, year.object_id, 2028, date(2029, 1, 10))
    ok(db)


def test_the_reserve_stays_with_the_approval(db, staff, year):
    from app.models import LedgerMove
    decide(db, staff, year)
    doc = signed(db, staff, year)
    with pytest.raises(Invalid) as e:
        year_close.approve(db, staff, year.object_id, 2027, date(2028, 1, 10), doc.object_id)
    assert e.value.field == "review"
    year_close.approve(db, staff, year.object_id, 2027, date(2028, 1, 10))
    move = db.query(LedgerMove).order_by(LedgerMove.id.desc()).first()
    with pytest.raises(Conflict, match="gesetzliche Reserve"):
        ledger_view.take_back(db, staff, year.object_id, move.id, "weg")


# ── Was die Buchhalterin fand ───────────────────────────────────────────────────────────────

def test_zero_never_wipes_a_debt_silently(db, staff, year, on):
    on(date(2027, 12, 20))
    decide(db, staff, year, warranty="5000")
    on(date(2028, 12, 22))
    seen = card(view(db, staff, year, 2028), dy.WARRANTY)
    assert seen.stands == D(5000)
    with pytest.raises(Invalid) as e:
        year_close.decide(db, staff, year.object_id, 2028, dy.WARRANTY, amount="0")
    assert e.value.field == "reason"
    year_close.decide(db, staff, year.object_id, 2028, dy.WARRANTY, amount="5000")
    year_close.decide(db, staff, year.object_id, 2028, dy.SOCIAL, amount="-300", reason="AHV zahlt zurück")
    assert saldo(db, year, date(2028, 12, 1))[ac.SOCIAL] == D(300)
    with pytest.raises(Invalid):
        year_close.decide(db, staff, year.object_id, 2028, dy.WARRANTY, amount="-1", reason="x")


def test_hours_paid_out_in_january_are_a_debt_in_december(db, staff, office, on, monkeypatch):
    company, _, anna = office
    on(date(2028, 1, 10))
    bill(db, staff, company, _supplier(db, "Büro AG"), "900.00", number="B-9")
    on(date(2028, 12, 22))
    before = year_close.Year(db, company, 2028).proposals[dy.HOLIDAY]
    asked = []

    def payouts(book, nr, month):
        asked.append(month)
        return [rules.PayoutIn(date(2028, 12, 20), D(10), D(6000), 2550, True)]
    monkeypatch.setattr(year_close.payroll_time, "payouts", payouts)
    after = year_close.Year(db, company, 2028).proposals[dy.HOLIDAY]
    assert asked == [date(2028, 12, 1)] and after.rows[-1].object_id == anna.object_id
    assert after.amount - before.amount == rules.payout_lines(payouts(None, 0, None)[0])[0].amount > 0


def test_the_notes_are_checked_against_the_books_of_today(db, staff, year):
    decide(db, staff, year)
    assert year_close.Year(db, year, 2027).halts == []
    year_close.add_row(db, staff, year.object_id, 2027, kind="free", amount="5000", reason="Darlehen Gesellschafter", origin=243, to=112)
    assert "zwölf Monaten" in year_close.Year(db, year, 2027).halts[-1] and not view(db, staff, year).notes_done
    year_close.set_notes(db, staff, year.object_id, 2027, {**NOTES, "short": {"243": "0"}})
    assert year_close.Year(db, year, 2027).halts == []
    year_close.add_row(db, staff, year.object_id, 2027, kind="free", amount="700", reason="Verkauf alter Kran", origin=841, to=112)
    assert any("Einmaliges" in h for h in year_close.Year(db, year, 2027).halts)


def test_a_customer_credit_is_a_debt_not_a_smaller_claim(db, staff, firm, on):
    on(MAR)
    sell(db, staff, "1000.00")
    paid, _ = sell(db, staff, "500.00")
    v = db.get(Voucher, paid.voucher_id)
    payments.record(db, staff, v, amount=D("700.00"), day=MAR, method="bank")
    on(date(2028, 1, 10))
    y = year_close.Year(db, firm, 2027)
    extra = D("700.00") - D("540.50")
    assert y.turned()[ac.CUSTOMERS] == extra
    b = dy.balance_sheet(y.saldo, y.profit, {}, y.turned())
    assert b[dy.CURRENT]["Forderungen aus Lieferungen und Leistungen"] == D("1081.00")
    from app.services import year_paper
    year_paper.balance_of(y)


def test_a_long_deferral_comes_back_as_a_proposal(db, staff, year, on):
    year_close.add_row(db, staff, year.object_id, 2027, kind="ahead", amount="900", reason="Garantie bis 2030")
    on(date(2028, 12, 22))
    [again] = [r for r in card(view(db, staff, year, 2028), dy.CUTOFF).sources if r.kind == "ahead"]
    assert again.text == "Wie im Vorjahr: Garantie bis 2030" and again.amount == D(900)
    year_close.add_row(db, staff, year.object_id, 2028, kind="ahead", amount="600", reason=again.text, ref=again.ref)
    assert not [r for r in card(view(db, staff, year, 2028), dy.CUTOFF).sources if r.kind == "ahead"]


def test_rows_are_plausible(db, staff, year):
    def add(**kw):
        year_close.add_row(db, staff, year.object_id, 2027, **{"amount": "5", "reason": "x", **kw})
    with pytest.raises(Invalid) as e:
        add(kind="prepaid", amount="99999", account=705)
    assert e.value.field == "amount"
    with pytest.raises(Invalid) as e:
        add(kind="ahead", amount="99999")
    assert e.value.field == "amount"
    with pytest.raises(Invalid) as e:
        add(kind="free", origin=841, to=ac.STOCK)
    assert e.value.field == "to"
    add(kind="late", account=704)
    with pytest.raises(Conflict, match="steht schon da"):
        add(kind="late", account=704)


def test_small_bills_are_named(db, staff, year):
    bill(db, staff, year, _supplier(db, "Papier AG"), "490.00", number="P-1")
    seen = card(view(db, staff, year), dy.CUTOFF)
    assert seen.sources == [] and any("490.00" in g for g in seen.gaps)


def test_a_first_year_never_hides_bookings(db, staff, year):
    for start, end in ((date(2028, 6, 1), date(2029, 12, 31)), (date(2026, 1, 1), date(2027, 12, 31))):
        with pytest.raises(Invalid):
            year_close.set_first_year(db, staff, year.object_id, start, end)


# ── Was abgewiesen wird ─────────────────────────────────────────────────────────────────────

def test_every_refusal_names_its_field(db, staff, year):
    nr = year.object_id

    def bad(field, call):
        with pytest.raises(Invalid) as e:
            call()
        assert e.value.field == field, e.value.detail

    def row(**kw):
        return lambda: year_close.add_row(db, staff, nr, 2027, **{"kind": "late", "amount": "5", "reason": "x", "account": 704, **kw})
    bad("reason", lambda: year_close.decide(db, staff, nr, 2027, dy.STOCK, amount="99"))
    bad("amount", lambda: year_close.decide(db, staff, nr, 2027, dy.SOCIAL))
    bad("amount", lambda: year_close.decide(db, staff, nr, 2027, dy.SOCIAL, amount="1.234", reason="x"))
    bad("amount", row(amount="0"))
    bad("account", row(account=ac.SALES))
    bad("reason", row(reason=" "))
    bad("to", row(kind="free", origin=ac.WEAR, to=ac.BANK))
    bad("answers.leasing", lambda: year_close.set_notes(db, staff, nr, 2027, {**NOTES, "answers": {
        **ANSWERS, "leasing": {"yes": True, "text": ""}}}))
    bad("short", lambda: year_close.set_notes(db, staff, nr, 2027, {**NOTES, "short": {"242": "1"}}))
    bad("short", lambda: year_close.set_notes(db, staff, nr, 2027, {**NOTES, "short": {"abc": "1"}}))
    with pytest.raises(Conflict):
        row(ref="e999999")()
    with pytest.raises(NotFound):
        year_close.view(db, staff, nr, 2031)
    with pytest.raises(Forbidden):
        year_close.view(db, new_person(db, "employee"), nr)


def test_a_loss_of_capital_needs_the_review(db, staff, year, on):
    ledger_view.rebook(db, staff, year.object_id, day=date(2028, 1, 10), origin=112, to=705, amount=D(1), reason="x")
    decide(db, staff, year, warranty="30000")
    assert view(db, staff, year).capital_loss and view(db, staff, year).reserve == 0
    signed(db, staff, year)
    with pytest.raises(Invalid) as e:
        year_close.approve(db, staff, year.object_id, 2027, date(2028, 1, 10))
    assert e.value.field == "review"
    review, _ = documents.file(db, raw=b"%PDF-1.4 r", filename="r.pdf", mime="application/pdf", art="Bericht", name="Revision", source="file",
                               refs=[], actor=staff)
    year_close.approve(db, staff, year.object_id, 2027, date(2028, 1, 10), review.object_id)
    assert ac.RESERVE not in saldo(db, year, date(2028, 12, 1))


def test_year_entries_are_append_only_and_secret_in_the_log(db, staff, year):
    year_close.decide(db, staff, year.object_id, 2027, dy.STOCK, amount="777.77", reason="Geheimer Grund")
    assert "777.77" not in str(db.query(Log.changes).filter(Log.table_name == "year_entries").all())
    assert "Geheimer" not in str(db.query(Log.changes, Log.payload).all())
    with pytest.raises(DBAPIError), db.begin_nested():
        db.execute(text("update year_entries set amount = 1"))


# ── Zeigen und mitgeben ─────────────────────────────────────────────────────────────────────

def test_the_balance_is_no_longer_provisional_once_signed(db, staff, year):
    seen = ledger_view.view(db, staff, year.object_id, "2027-12")
    assert not seen["final"] and any("Lager" in w for w in seen["left_out"])
    decide(db, staff, year)
    signed(db, staff, year)
    seen = ledger_view.view(db, staff, year.object_id, "2027-12")
    assert seen["final"] and seen["left_out"] == [] and not ledger_view.view(db, staff, year.object_id, "2027-11")["final"]


def test_the_folder_for_the_accountant(db, staff, year):
    decide(db, staff, year, stock="500")
    signed(db, staff, year)
    package = ledger_view.export(db, staff, year.object_id, 2027)
    found = zipfile.ZipFile(io.BytesIO(b"".join(vat_package.stream(package))))
    names = [n.split("/", 1)[1] for n in found.namelist()]
    for want in ("Jahresabschluss.csv", "Offene-Rechnungen.csv", "Anlagen.csv", "Abgleich-MWST.csv", "Anhang.csv"):
        assert want in names, names
    papers = [x.name for x in package.papers if x.file_id]
    for want in ("Inventar 2027", "Jahresrechnung 2027", "Jahresrechnung Unterschrieben", "Lieferantenrechnung"):
        assert any(want in n for n in papers), papers
    assert "500.00" in found.read(next(n for n in found.namelist() if n.endswith("Jahresabschluss.csv"))).decode("utf-8-sig")


def test_the_task_runs_until_the_approval(db, staff, year, on):
    key = f"books-year:{year.object_id}:2027"
    due = lambda: {t.key: t.timing.due for t in tasks.collect(db) if t.timing}.get(key)  # noqa: E731
    first = due()
    decide(db, staff, year)
    assert first == date(2028, 1, 31) and due() == date(2028, 6, 30)
    assert next(t.since for t in tasks.collect(db) if t.key == key) == tasks.start_of(date(2027, 12, 20))
    signed(db, staff, year)
    assert due()
    year_close.approve(db, staff, year.object_id, 2027, date(2028, 1, 10))
    assert due() is None


def test_nothing_booked_no_year(db, staff, firm, on):
    seen = view(db, staff, firm)
    assert seen.year is None and seen.years == [] and OTHER
    with pytest.raises(Conflict):
        year_close.decide(db, staff, firm.object_id, 2027, dy.STOCK)
    assert db.query(YearEntry).filter(YearEntry.company_object_id == firm.object_id).count() == 0


# ── Kundensicht 24.12.2026 ──────────────────────────────────────────────────────────────────

def test_stock_in_the_books_but_none_in_the_erp_asks_to_count(db, staff, firm, on):
    """Bug-Form: «Stimmt» stand schwarz neben 0 und schrieb das ganze Lager zu Aufwand."""
    on(MAR)
    ledger_view.rebook(db, staff, firm.object_id, day=MAR, origin=ac.CAPITAL, to=112, amount=D(20000), reason="Einlage")
    of = lambda: next(c for c in view(db, staff, firm).cards if c.item == dy.STOCK)  # noqa: E731
    on(date(2028, 1, 10))
    assert not of().doubt
    on(MAR)
    ledger_view.rebook(db, staff, firm.object_id, day=MAR, origin=112, to=ac.STOCK, amount=D(8000), reason="Ware aus Übernahme")
    on(date(2028, 1, 10))
    assert of().doubt and of().proposal == 0 and "8'000.00" in of().gaps[-1] and "Ändern" in of().gaps[-1]


def test_machines_nobody_wears_off_are_asked_before_the_accounts(db, staff, firm, on):
    on(MAR)
    ledger_view.rebook(db, staff, firm.object_id, day=MAR, origin=ac.CAPITAL, to=112, amount=D(20000), reason="Einlage")
    bill(db, staff, firm, _supplier(db, "Maschinen AG"), "12000.00", number="M-1", kind="asset")
    on(date(2028, 1, 10))
    quarters(db, staff, firm, 2027)
    decide(db, staff, firm)
    seen = view(db, staff, firm)
    assert "12'000.00" in seen.ask and "abgeschrieben" in seen.ask
    with pytest.raises(Conflict) as no:
        year_close.make_paper(db, staff, firm.object_id, 2027)
    assert (no.value.code, no.value.field) == ("ask", "sure")
    assert year_close.make_paper(db, staff, firm.object_id, 2027, True).object_id


def test_the_accounts_are_signed_by_hand_only_and_the_scan_is_filed(db, staff, year):
    """Bug-Form: «Unterschreiben» im ERP stand am Papier und zählte nicht (OR 958 Abs. 3); der Scan hiess «zuordnen»."""
    decide(db, staff, year)
    doc = signed(db, staff, year)
    assert all(b["actions"] == [] for b in signing.signers(db, doc, [], [staff.object_id], None, staff.object_id))
    signing.ask(db, doc, [staff.object_id])
    assert documents.signatures_of(db, [doc.id])[doc.id] == []
    scan = db.query(Document).filter(Document.source == "scan").order_by(Document.id.desc()).first()
    assert f"unfiled:{scan.object_id}" not in {t.key for t in tasks.collect(db)}
    lost = scan_of(db, staff, b"lose", art="Bericht")
    assert f"unfiled:{lost.object_id}" in {t.key for t in tasks.collect(db)}


def test_a_credit_counts_against_the_turnover_and_a_rappen_is_no_alarm(db, staff, year, monkeypatch):
    """Bug-Form: die Umsatzabstimmung zählte jede Zeile ohne Vorzeichen – ein Quartal mit mehr Gutschriften als Rechnungen schlug an."""
    real = year_close.Year.vat_check
    monkeypatch.setattr(year_close.Year, "vat_check", lambda self: (D("100.00"), D("100.99")))
    assert view(db, staff, year).vat_check is None
    monkeypatch.setattr(year_close.Year, "vat_check", lambda self: (D("100.00"), D("101.00")))
    assert view(db, staff, year).vat_check
    monkeypatch.setattr(year_close.Year, "vat_check", real)
    before = year_close.Year(db, year, 2027).vat_check()[1]
    release = db.query(VatRelease).order_by(VatRelease.id).first()
    lines = [{**ln, "net": str(-D(str(ln["net"])))} if ln["box"] == "200" and ln["net"] else ln for ln in release.data["lines"]]
    turned = sum(D(str(ln["net"] or 0)) for ln in lines if ln["box"] == "200")
    set_committed_value(release, "data", {**release.data, "lines": lines})
    assert turned < 0 and year_close.Year(db, year, 2027).vat_check()[1] == before + 2 * turned


def test_the_accountant_package_offers_the_year_to_close(db, staff, year):
    years = lambda: ledger_view.view(db, staff, year.object_id, None)["export_years"]  # noqa: E731
    assert years()[0] == 2027 and 2028 in years()
    decide(db, staff, year)
    signed(db, staff, year)
    year_close.approve(db, staff, year.object_id, 2027, date(2028, 1, 10))
    assert years()[0] == 2028


def test_the_accountant_moves_from_and_to(db, staff, year):
    """Eine freie Zeile: von 401 auf 841 – 401 sinkt, 841 steigt, und die Karte sagt es so."""
    before = year_close.Year(db, year, 2027).saldo
    year_close.add_row(db, staff, year.object_id, 2027, kind="free", amount="100", reason="Verkauf Anlage", origin=401, to=841)
    after = year_close.Year(db, year, 2027).saldo
    grown = lambda n: before.get(n, D(0)) - after.get(n, D(0))  # noqa: E731 – Ertrag steht im Haben
    assert (grown(401), grown(841)) == (-100, 100)


def test_the_price_owed_to_a_stranger_is_not_owed_to_the_owners(db, staff, year, monkeypatch):
    """Bug-Form: der Restkaufpreis stand im Anhang unter «gegenüber Beteiligten und Organen» – der Verkäufer ist fremd (OR 959a Abs. 4)."""
    decide(db, staff, year)
    y = year_close.Year(db, year, 2027)
    monkeypatch.setitem(y.saldo, 242, D(-5000))
    monkeypatch.setitem(y.saldo, 243, D(-700))
    texts = [t for _, t in year_paper._notes(y, None)[1].blocks]
    head = next(i for i, t in enumerate(texts) if "Beteiligten und Organen" in t)
    price = next(i for i, t in enumerate(texts) if "Kaufpreis" in t)
    assert price < head and "5'000.00" in texts[price]
