"""►►► **Geld geht hinaus – die Lieferantenrechnung (E6-1)** – Bau-Soll ``docs/konzept/neubau/e5b-e6-ausland-
ausgaben.md`` §4 (L1–L17) und §6 (Runde E6-1), R58 · R59, Invarianten I34 · I35 (· I19). ◄◄◄

Je Regel ein Test und eine Gegenprobe: ein Wächter, der nie anschlägt, ist von einem kaputten nicht zu
unterscheiden. Die Zahlen sind die des MWST-Solls («Lieferantenrechnung (E6)»)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core import clock
from app.core.actor import act
from app.domain import cost_kinds, money
from app.domain.errors import Conflict, Invalid
from app.models import Document, MoneyEvent, MoneyLine, Voucher, VoucherLine
from app.schemas.expenses import BillIn, BillLineIn, BillTaxIn, CompanyBillIn
from app.services import documents, expenses, fx, objects, payments, sites, tasks
from tests import invariants
from tests.factories import house, new_firm, new_person
from tests.runner import session
from tests.test_geld import make_order

D = Decimal
DAY = date(2027, 3, 10)


@pytest.fixture
def db():
    s = session()
    house(s)
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture
def staff(db):
    who = new_person(db, "admin", first_name="Clemens", last_name="Fritsche")
    act(db, "person", who.object_id, "test")
    return who


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


def _home(db) -> int:
    return sites.find_operator(db).object_id


def _paper(db, place: int, *, art: str = expenses.ART, name: str = "Rechnung", facts=None) -> Document:
    """Ein abgelegtes Papier am Ort – jedes mit eigenen Bytes (sonst wäre es dasselbe Dokument)."""
    doc, _ = documents.file(db, raw=f"%PDF-1.4 {name} {datetime.now().timestamp()}".encode(),
                            filename="r.pdf", mime="application/pdf", art=art, name=name, source="file",
                            refs=[documents.RefIn(object_id=place)], actor=None, facts=facts)
    return doc


def _bill(doc, party, *, number="R-1", lines=None, taxes=(), currency="CHF", day=DAY, due_on=None,
          reason=None, cost_kind=None):
    data = dict(document=doc.object_id, party=party, number=number, day=day, due_on=due_on, currency=currency,
                lines=lines or [BillLineIn(kind="cost", text="Verzinken", price="395.00", tax_code="normal")],
                taxes=[BillTaxIn(code=c, tax=t) for c, t in taxes], reason=reason)
    if cost_kind is not None:
        return CompanyBillIn(**data, cost_kind=cost_kind)
    return BillIn(**data)


def _ok(db, *keys):
    found = {f.check.key: f for f in invariants.run(db, only=set(keys))}
    for k in keys:
        assert found[k].ok, (k, found[k].violations)


def _bad(db, key):
    found = {f.check.key: f for f in invariants.run(db, only={key})}
    assert not found[key].ok, key


def _supplier(db, name="Verzinkerei Rheintal", **kw):
    return new_firm(db, name, country=kw.pop("country", "Schweiz"), **kw)


# ---------------------------------------------------------------------------
# Das MWST-Soll «Lieferantenrechnung (E6)» am Dienst
# ---------------------------------------------------------------------------

def test_lieferant_inland(db, staff):
    """395.00 Kosten zu 8.1 %, gedruckt 32.00 → offen 427.00; Journal, Dokument eingefroren, I19 · I34 · I35."""
    order = make_order(db, staff)
    firm = _supplier(db)
    doc = _paper(db, order.object_id)
    event = expenses.book(db, staff, order.object_id, _bill(doc, firm.object_id, taxes=[("normal", "32.00")]),
                          at_order=True)
    assert event.kind == money.SUPPLIER_INVOICE and event.journal_no > 0
    voucher = db.get(Voucher, event.voucher_id)
    assert payments.balance_of(db, voucher).open == D("427.00")
    assert documents.frozen_problem(db, doc)
    assert documents.stamp_of(db, doc) == f"gebucht{money.SEP}Journal {event.journal_no}"
    _ok(db, "I19", "I34", "I35")


def test_lieferant_gedruckte_steuer(db, staff):
    """32.05 gedruckt: kein Hinweis (Toleranz 0.05); 32.10: Hinweis «weicht um 0.10 ab» – gebucht wie gedruckt."""
    order = make_order(db, staff)
    firm = _supplier(db)
    doc = _paper(db, order.object_id)
    quiet = expenses.preview(db, staff, order.object_id, _bill(doc, firm.object_id, taxes=[("normal", "32.05")]),
                             at_order=True)
    assert quiet["hints"] == [] and quiet["tax"] == "32.05"
    loud = expenses.preview(db, staff, order.object_id, _bill(doc, firm.object_id, taxes=[("normal", "32.10")]),
                            at_order=True)
    assert loud["tax"] == "32.10" and any("weicht um 0.10 ab" in h for h in loud["hints"])


def test_lieferant_ohne_mwst_und_steuer_bei_none(db, staff):
    order = make_order(db, staff)
    firm = _supplier(db)
    doc = _paper(db, order.object_id)
    line = BillLineIn(kind="cost", text="Kleinbetrieb", price="300.00", tax_code="none")
    out = expenses.preview(db, staff, order.object_id, _bill(doc, firm.object_id, lines=[line]), at_order=True)
    assert (out["net"], out["tax"], out["gross"]) == ("300.00", "0.00", "300.00")
    with pytest.raises(Invalid) as err:
        expenses.preview(db, staff, order.object_id, _bill(doc, firm.object_id, lines=[line],
                                                           taxes=[("none", "5.00")]), at_order=True)
    assert err.value.field == "taxes.0.tax"


def test_lieferant_ausland_ware_eur(db, staff):
    """1'000 EUR Ware aus DE × 0.94 → CHF 940.00 / 0.00; ohne Kurs hält es (409 ``rate``); Inlandsatz abgewiesen."""
    order = make_order(db, staff)
    firm = _supplier(db, "Stahl GmbH", form="GmbH", country="Deutschland")
    doc = _paper(db, order.object_id)
    ware = BillLineIn(kind="goods", text="Stahlprofil", price="1000.00", tax_code="none")
    with pytest.raises(Conflict) as err:
        expenses.preview(db, staff, order.object_id, _bill(doc, firm.object_id, lines=[ware], currency="EUR"),
                         at_order=True)
    assert err.value.code == "rate"
    fx.enter(db, staff, currency="EUR", month=DAY.replace(day=1), rate="0.94")
    bad = BillLineIn(kind="goods", text="Stahlprofil", price="1000.00", tax_code="normal")
    with pytest.raises(Invalid) as err:
        expenses.preview(db, staff, order.object_id, _bill(doc, firm.object_id, lines=[bad], currency="EUR"),
                         at_order=True)
    assert err.value.field == "lines.0.tax_code"
    event = expenses.book(db, staff, order.object_id, _bill(doc, firm.object_id, lines=[ware], currency="EUR"),
                          at_order=True)
    rows = [(ln.net_chf, ln.tax_chf) for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id)]
    assert rows == [(D("940.00"), D("0.00"))] and event.rate == D("0.94")
    _ok(db, "I19", "I29", "I33", "I34", "I35")


def test_lieferant_gutschrift(db, staff):
    """−100.00 / −8.10 nur mit Grund (am Feld ``reason``)."""
    order = make_order(db, staff)
    firm = _supplier(db)
    expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id, name="R1"), firm.object_id),
                  at_order=True)
    minus = [BillLineIn(kind="cost", text="Rücksendung", price="-100.00", tax_code="normal")]
    doc = _paper(db, order.object_id, name="G1")
    with pytest.raises(Invalid) as err:
        expenses.book(db, staff, order.object_id, _bill(doc, firm.object_id, number="G-1", lines=minus),
                      at_order=True)
    assert err.value.field == "reason"
    out = expenses.preview(db, staff, order.object_id, _bill(doc, firm.object_id, number="G-1", lines=minus,
                                                             reason="Rücksendung"), at_order=True)
    assert (out["net"], out["tax"]) == ("-100.00", "-8.10")
    expenses.book(db, staff, order.object_id, _bill(doc, firm.object_id, number="G-1", lines=minus,
                                                    reason="Rücksendung"), at_order=True)
    _ok(db, "I19", "I34", "I35")


def test_lieferant_zahlung_eur_chf(db, staff):
    """1'000 EUR bezahlt, die Bank belastet CHF 938.50 → Kurs 0.938500 «Bank», Σ Franken 938.50."""
    order = make_order(db, staff)
    firm = _supplier(db, "Stahl GmbH", form="GmbH", country="Deutschland")
    fx.enter(db, staff, currency="EUR", month=DAY.replace(day=1), rate="0.94")
    ware = BillLineIn(kind="goods", text="Stahlprofil", price="1000.00", tax_code="none")
    event = expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id), firm.object_id,
                                                            lines=[ware], currency="EUR"), at_order=True)
    voucher = db.get(Voucher, event.voucher_id)
    paid = payments.record(db, staff, voucher, day=DAY, amount=D("1000.00"), method="bank", chf=D("938.50"))
    assert paid.rate == D("0.938500") and paid.rate_source == "Bank"
    assert abs(sum(ln.net_chf + ln.tax_chf for ln in
                   db.query(MoneyLine).filter(MoneyLine.money_event_id == paid.id))) == D("938.50")
    assert payments.balance_of(db, voucher).open == 0
    _ok(db, "I19", "I29", "I33")


def test_lieferant_skonto(db, staff):
    """1'081.00, bezahlt 1'059.38 (Skonto 2 %) → ausgebucht 21.62 = 20.00 / 1.62; danach bezahlt, Aufgabe weg."""
    order = make_order(db, staff)
    firm = _supplier(db)
    line = BillLineIn(kind="cost", text="Fremdarbeit", price="1000.00", tax_code="normal")
    event = expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id), firm.object_id,
                                                            lines=[line], due_on=DAY + timedelta(days=2)),
                          at_order=True)
    voucher = db.get(Voucher, event.voucher_id)
    key = f"money-pay:{event.id}"
    assert key in {t.key for t in tasks.collect(db, [staff])}
    payments.record(db, staff, voucher, day=DAY, amount=D("1059.38"), method="bank")
    off = payments.write_off(db, staff, voucher, day=DAY, reason="Skonto 2 %")
    rows = [(ln.net, ln.tax) for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id == off.id)]
    assert rows == [(D("20.00"), D("1.62"))]
    view = expenses.voucher_view(db, voucher, staff)
    assert view["state"] == "paid" and view["bills"][0]["state"] == "paid"
    assert key not in {t.key for t in tasks.collect(db, [staff])}
    _ok(db, "I19")


def test_lieferant_doppelt(db, staff):
    """Dieselbe Nummer desselben Lieferanten ein zweites Mal: 409 ``duplicate`` am Feld ``number`` – auch an
    einem anderen Ort derselben Gesellschaft."""
    order = make_order(db, staff)
    firm = _supplier(db)
    expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id, name="A"), firm.object_id),
                  at_order=True)
    other = make_order(db, staff)
    with pytest.raises(Conflict) as err:
        expenses.book(db, staff, other.object_id, _bill(_paper(db, other.object_id, name="B"), firm.object_id),
                      at_order=True)
    assert err.value.code == "duplicate" and err.value.field == "number"
    assert "R-1" in str(err.value) and "Journal" in str(err.value)


# ---------------------------------------------------------------------------
# Wächter (§6)
# ---------------------------------------------------------------------------

def test_r58_one_place(db, staff):
    """R58: ein Ausgabe-Beleg an der Gesellschaft je Lieferant und Kostenart – die zweite Rechnung derselben
    Kostenart landet am selben Beleg, eine andere Kostenart an einem eigenen; ein zweiter Beleg mit
    derselben Kostenart scheitert am Index. I34 prüft die Kostenart (Gegenprobe: «xyz» per SQL → rot)."""
    home = _home(db)
    firm = _supplier(db, "Versicherung AG")
    one = expenses.book(db, staff, home, _bill(_paper(db, home, name="V1"), firm.object_id, number="V-1",
                                                cost_kind="insurance"), at_order=False)
    two = expenses.book(db, staff, home, _bill(_paper(db, home, name="V2"), firm.object_id, number="V-2",
                                                cost_kind="insurance"), at_order=False)
    three = expenses.book(db, staff, home, _bill(_paper(db, home, name="V3"), firm.object_id, number="V-3",
                                                  cost_kind="other"), at_order=False)
    assert one.voucher_id == two.voucher_id != three.voucher_id
    _ok(db, "I34")
    with pytest.raises(IntegrityError, match="uq_vouchers_company_party_kind"):
        with db.begin_nested():
            db.add(Voucher(company_object_id=home, cost_kind="insurance", party_object_id=firm.object_id,
                           direction="out", currency="CHF", due_days=30))
            db.flush()
    db.execute(text("UPDATE vouchers SET cost_kind = 'xyz' WHERE id = :v"), {"v": three.voucher_id})
    _bad(db, "I34")


def test_cost_kind_is_a_fixed_list(db, staff):
    """Eine Kostenart ausserhalb der Liste wird am Feld ``cost_kind`` abgewiesen; die Liste hat 15 Arten."""
    home = _home(db)
    firm = _supplier(db)
    assert len(cost_kinds.KINDS) == 15
    with pytest.raises(Invalid) as err:
        expenses.preview(db, staff, home, _bill(_paper(db, home), firm.object_id, cost_kind="xyz"), at_order=False)
    assert err.value.field == "cost_kind"
    goods = [BillLineIn(kind="goods", text="Profil", price="10.00", tax_code="normal")]
    with pytest.raises(Invalid) as err:
        expenses.preview(db, staff, home, _bill(_paper(db, home, name="W"), firm.object_id, lines=goods,
                                                cost_kind="material"), at_order=False)
    assert err.value.field == "lines.0.kind"


def test_in_voucher_only_at_order(db, staff):
    """Ein Beleg der Einnahmen hängt immer an einem Auftrag – die Datenbank weist ihn an der Gesellschaft ab."""
    firm = _supplier(db)
    with pytest.raises(IntegrityError, match="ck_vouchers_in_order"):
        with db.begin_nested():
            db.add(Voucher(company_object_id=_home(db), cost_kind="other", party_object_id=firm.object_id,
                           direction="in", currency="CHF", due_days=30))
            db.flush()


def test_bill_needs_its_document_and_freezes_it(db, staff):
    """L4: ohne Dokument, mit einem Dokument anderer Art oder einem schon gebuchten → am Feld ``document``; nach
    dem Buchen steht es im Feld ``money.bill`` am Ort und ist eingefroren (nie gelöscht, nie abgelöst). I35:
    Gegenprobe – das Feld per SQL weg → rot."""
    order = make_order(db, staff)
    firm = _supplier(db)
    for doc in (None, _paper(db, order.object_id, art="Vertrag", name="V")):
        data = _bill(doc or _paper(db, order.object_id, name="x"), firm.object_id)
        if doc is None:
            data.document = None
        with pytest.raises(Invalid) as err:
            expenses.preview(db, staff, order.object_id, data, at_order=True)
        assert err.value.field == "document"
    doc = _paper(db, order.object_id, name="echt")
    expenses.book(db, staff, order.object_id, _bill(doc, firm.object_id), at_order=True)
    why = documents.frozen_problem(db, doc)
    assert why and "Gutschrift des Lieferanten" in why
    assert documents.delete_problem(db, doc) == why
    with pytest.raises(Invalid) as err:
        expenses.preview(db, staff, order.object_id, _bill(doc, firm.object_id, number="R-2"), at_order=True)
    assert err.value.field == "document"
    _ok(db, "I35")
    db.execute(text("UPDATE document_refs SET field = NULL WHERE document_id = :d AND field = 'money.bill'"),
               {"d": doc.id})
    _bad(db, "I35")


def test_no_purchase_code_on_a_sale_line(db, staff):
    """Die Codes des Einkaufs sind keine des Verkaufs: «none» an einer Position des Auftrags wird abgewiesen;
    umgekehrt kein Code des Verkaufs (Export) an einer Lieferantenrechnung."""
    from app.services import money as beleg
    from tests.test_geld import line
    order = make_order(db, staff)
    with pytest.raises(Invalid):
        beleg.add_line(db, order.object_id, line(tax_code="none"))
    firm = _supplier(db)
    export = [BillLineIn(kind="goods", text="x", price="1.00", tax_code="export")]
    with pytest.raises(Invalid) as err:
        expenses.preview(db, staff, order.object_id, _bill(_paper(db, order.object_id), firm.object_id,
                                                           lines=export), at_order=True)
    assert err.value.field == "lines.0.tax_code"


def test_bill_task_until_booked(db, staff):
    """Aufgabe «buchen» an einem Dokument ab 1.1.2027 – am Ort, ohne Altersfilter (nach 200 Tagen noch da); weg mit
    dem Buchen. Ein älteres Dokument ist keine Aufgabe (Gegenprobe)."""
    order = make_order(db, staff)
    firm = _supplier(db)
    old = _paper(db, order.object_id, name="alt")
    doc = _paper(db, order.object_id, name="neu")
    old.created_at = datetime(2026, 12, 1, tzinfo=timezone.utc)
    doc.created_at = datetime(2027, 1, 5, tzinfo=timezone.utc)
    db.flush()
    later = DAY + timedelta(days=200)
    clock_today = clock.today
    try:
        clock.today = lambda: later                                     # noqa: E731
        found = {t.key: t for t in tasks.collect(db, [staff])}
    finally:
        clock.today = clock_today
    key = f"money-bill:{doc.object_id}"
    assert key in found and found[key].object_id == order.object_id
    assert f"money-bill:{old.object_id}" not in found
    assert [d["object_id"] for d in expenses.documents_at(db, order.object_id, staff)] == [old.object_id,
                                                                                           doc.object_id]
    expenses.book(db, staff, order.object_id, _bill(doc, firm.object_id), at_order=True)
    assert key not in {t.key for t in tasks.collect(db, [staff])}
    assert documents.stamp_of(db, old).startswith("noch nicht gebucht – am Auftrag")


def test_party_never_our_company(db, staff):
    order = make_order(db, staff)
    with pytest.raises(Invalid) as err:
        expenses.preview(db, staff, order.object_id, _bill(_paper(db, order.object_id), _home(db)), at_order=True)
    assert err.value.field == "party"


def test_no_payment_before_the_bill_and_never_online(db, staff):
    order = make_order(db, staff)
    firm = _supplier(db)
    event = expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id), firm.object_id),
                          at_order=True)
    voucher = db.get(Voucher, event.voucher_id)
    with pytest.raises(Invalid) as err:
        payments.record(db, staff, voucher, day=DAY, amount=D("10.00"), method="online")
    assert err.value.field == "method"
    with pytest.raises(Conflict) as err:
        expenses.assert_sale(voucher)
    assert err.value.code == "expense"


def test_payables_due_first(db, staff):
    """Offene Lieferantenrechnungen: die fälligen zuerst, Summen je Währung."""
    home = _home(db)
    order = make_order(db, staff)
    firm = _supplier(db)
    expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id, name="A"), firm.object_id,
                                                    number="A", due_on=DAY + timedelta(days=20)), at_order=True)
    expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id, name="B"), firm.object_id,
                                                    number="B", due_on=DAY), at_order=True)
    out = expenses.payables(db, home)
    assert [i["number"] for i in out["items"]] == ["B", "A"]
    assert out["sums"] == [{"currency": "CHF", "open": "854.00", "count": 2}]


def test_lines_land_at_the_voucher(db, staff):
    order = make_order(db, staff)
    firm = _supplier(db)
    event = expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id), firm.object_id),
                          at_order=True)
    lines = db.query(VoucherLine).filter(VoucherLine.voucher_id == event.voucher_id).all()
    assert [(ln.kind, ln.tax_code, ln.price) for ln in lines] == [("cost", "normal", D("395.00"))]
    assert db.query(MoneyEvent).filter(MoneyEvent.voucher_id == event.voucher_id).count() == 1


# ---------------------------------------------------------------------------
# Befunde der Prüfung (E6-1)
# ---------------------------------------------------------------------------

def test_supplier_credit_lowers_what_is_open_per_bill(db, staff):
    """Befund 1: eine Gutschrift des Lieferanten mindert das Offene seiner Rechnung – offen je Rechnung und die
    offenen Lieferantenrechnungen summieren auf den Saldo (900.00), nicht auf die Rechnung allein (1'000.00)."""
    home = _home(db)
    order = make_order(db, staff)
    firm = _supplier(db)
    plus = [BillLineIn(kind="cost", text="Fremdarbeit", price="1000.00", tax_code="none")]
    minus = [BillLineIn(kind="cost", text="Rücksendung", price="-100.00", tax_code="none")]
    event = expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id, name="R"), firm.object_id,
                                                            lines=plus), at_order=True)
    expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id, name="G"), firm.object_id,
                                                    number="G-1", lines=minus, reason="Rücksendung"), at_order=True)
    voucher = db.get(Voucher, event.voucher_id)
    assert payments.balance_of(db, voucher).open == D("900.00")
    assert [b["open"] for b in expenses.bills_of(db, voucher)] == ["900.00", "0.00"]
    out = expenses.payables(db, home)
    assert out["sums"] == [{"currency": "CHF", "open": "900.00", "count": 1}]
    payments.record(db, staff, voucher, day=DAY, amount=D("400.00"), method="bank")
    assert [b["open"] for b in expenses.bills_of(db, voucher)] == ["500.00", "0.00"]


def test_replaced_bill_is_no_second_task(db, staff):
    """Befund 2: löst ein Scan ein noch nicht gebuchtes Papier «Lieferantenrechnung» ab, hängt das Original am
    Scan – es ist keine zweite Aufgabe «buchen» (am Betreiber) und wartet nirgends."""
    order = make_order(db, staff)
    old = _paper(db, order.object_id, name="alt")
    new = _paper(db, order.object_id, name="neu")
    old.created_at = new.created_at = datetime(2027, 1, 5, tzinfo=timezone.utc)
    documents.replace(db, new, old.object_id, staff)
    db.flush()
    keys = {t.key for t in tasks.collect(db, [staff])}
    assert f"money-bill:{new.object_id}" in keys
    assert f"money-bill:{old.object_id}" not in keys
    assert [d["object_id"] for d in expenses.documents_at(db, _home(db), staff)] == []
    assert documents.stamp_of(db, old) == f"nicht zu buchen – hängt an {objects.obj_nr(new.object_id)}"


def test_a_tax_code_is_printed_once(db, staff):
    """Befund 3: zweimal dieselbe gedruckte MWST zu einem Satz wird abgewiesen (am Feld der zweiten) – nie still
    die letzte genommen."""
    order = make_order(db, staff)
    firm = _supplier(db)
    with pytest.raises(Invalid) as err:
        expenses.preview(db, staff, order.object_id, _bill(_paper(db, order.object_id), firm.object_id,
                                                           taxes=[("normal", "32.00"), ("normal", "30.00")]),
                         at_order=True)
    assert err.value.field == "taxes.1.code"
