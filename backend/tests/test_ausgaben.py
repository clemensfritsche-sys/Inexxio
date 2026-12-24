"""►►► **Geld geht hinaus – die Lieferantenrechnung (E6-1), Einfuhr, Bezugsteuer und Einstand (E6-2)** – Bau-Soll
``docs/konzept/neubau/e5b-e6-ausland-ausgaben.md`` §4 (L1–L17) und §6 (Runden E6-1, E6-2), R58 · R59, Invarianten
I34 · I35 · I36 · I37 (· I19). ◄◄◄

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
from app.schemas.expenses import BillIn, BillLineIn, BillTaxIn, CompanyBillIn, CompanyImportIn, ImportIn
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
    """Eine Kostenart ausserhalb der Liste wird am Feld ``cost_kind`` abgewiesen; die Liste hat 16 Arten."""
    home = _home(db)
    firm = _supplier(db)
    assert len(cost_kinds.KINDS) == 16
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


# ---------------------------------------------------------------------------
# E6-2 – Einfuhr, Bezugsteuer, Einstand
# ---------------------------------------------------------------------------

def _verfuegung(db, place: int, name: str = "Verfügung") -> Document:
    return _paper(db, place, art=expenses.IMPORT_ART, name=name)


def _import(doc, party, *, number="22DEIM0001", tax="82.42", cost_kind=None, day=DAY):
    data = dict(document=doc.object_id, party=party, number=number, day=day, tax=tax)
    return CompanyImportIn(**data, cost_kind=cost_kind) if cost_kind else ImportIn(**data)


def _hubwerk(db, staff):
    """Der Fall der Abnahme: Hubwerk aus DE (EUR, Ware), Spediteur (Fracht als Bezugskosten), Einfuhr."""
    order = make_order(db, staff)
    fx.enter(db, staff, currency="EUR", month=DAY.replace(day=1), rate="0.94")
    maker = _supplier(db, "Hubwerk GmbH", form="GmbH", country="Deutschland")
    carrier = _supplier(db, "Spedition Rhein")
    ware = BillLineIn(kind="goods", text="Hubwerk 2 t", price="1000.00", tax_code="none")
    expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id, name="H"), maker.object_id,
                                                    lines=[ware], currency="EUR"), at_order=True)
    fracht = BillLineIn(kind="landed", text="Fracht Stuttgart–Neftenbach", price="120.00", tax_code="normal")
    bill = expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id, name="S"), carrier.object_id,
                                                           number="SP-7", lines=[fracht],
                                                           taxes=[("normal", "9.72")]), at_order=True)
    return order, carrier, bill


def test_einfuhr_hubwerk(db, staff):
    """Einfuhr: EINE Zeile ``import`` 0.00 / 82.42 in CHF am Beleg des Spediteurs; er ist offen 120.00 + 9.72 +
    82.42 = 212.14; die Verfügung danach eingefroren im Feld ``money.import``; I19 · I35 · I36."""
    order, carrier, bill = _hubwerk(db, staff)
    doc = _verfuegung(db, order.object_id)
    assert documents.stamp_of(db, doc).startswith("noch nicht gebucht – am Auftrag")
    event = expenses.book_import(db, staff, order.object_id, _import(doc, carrier.object_id), at_order=True)
    assert event.kind == money.IMPORT and event.currency == "CHF" and event.voucher_id == bill.voucher_id
    rows = [(ln.tax_code, ln.net, ln.tax) for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id)]
    assert rows == [("import", D("0.00"), D("82.42"))]
    voucher = db.get(Voucher, event.voucher_id)
    assert payments.balance_of(db, voucher).open == D("212.14")
    assert documents.frozen_problem(db, doc)
    assert documents.stamp_of(db, doc) == f"gebucht{money.SEP}Journal {event.journal_no}"
    view = expenses.voucher_view(db, voucher, staff)
    assert [(b["kind"], b["gross"]) for b in view["bills"]] == [("supplier_invoice", "129.72"), ("import", "82.42")]
    _ok(db, "I19", "I35", "I36")


def test_einfuhr_payment_keeps_tax_as_tax(db, staff):
    """Eine Zahlung über alles verteilt je Code: die Einfuhr bleibt ganz Steuer (Netto 0), nie aufgeteilt nach dem
    Normalsatz – ``money.held_tax``."""
    order, carrier, _ = _hubwerk(db, staff)
    event = expenses.book_import(db, staff, order.object_id,
                                 _import(_verfuegung(db, order.object_id), carrier.object_id), at_order=True)
    voucher = db.get(Voucher, event.voucher_id)
    paid = payments.record(db, staff, voucher, day=DAY, amount=D("212.14"), method="bank")
    rows = {ln.tax_code: (ln.net, ln.tax) for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id == paid.id)}
    assert rows["import"] == (D("0.00"), D("82.42"))
    assert payments.balance_of(db, voucher).open == 0
    _ok(db, "I19", "I36")


def test_einfuhr_rules_at_their_field(db, staff):
    """Nur aus einer Veranlagungsverfügung (Feld ``document``), Steuer über 0 (Feld ``tax``), die Nummer je Partei
    einmal (409 ``duplicate``), an einem Beleg in fremder Währung nie (Feld ``party``)."""
    order, carrier, _ = _hubwerk(db, staff)
    with pytest.raises(Invalid) as err:
        expenses.book_import(db, staff, order.object_id, _import(_paper(db, order.object_id, name="X"),
                                                                 carrier.object_id), at_order=True)
    assert err.value.field == "document"
    doc = _verfuegung(db, order.object_id)
    for tax in ("0", None):
        with pytest.raises(Invalid) as err:
            expenses.book_import(db, staff, order.object_id, _import(doc, carrier.object_id, tax=tax), at_order=True)
        assert err.value.field == "tax"
    maker = db.query(Voucher).filter(Voucher.currency == "EUR").one()
    with pytest.raises(Invalid) as err:
        expenses.book_import(db, staff, order.object_id, _import(doc, maker.party_object_id), at_order=True)
    assert err.value.field == "party"
    expenses.book_import(db, staff, order.object_id, _import(doc, carrier.object_id), at_order=True)
    with pytest.raises(Conflict) as err:
        expenses.book_import(db, staff, order.object_id, _import(_verfuegung(db, order.object_id, "B"),
                                                                 carrier.object_id), at_order=True)
    assert err.value.code == "duplicate" and "Veranlagungsverfügung" in str(err.value)


def test_a_foreign_supplier_with_a_swiss_vat_number(db, staff):
    """Ein Lieferant im Ausland mit Schweizer MWST-Nummer stellt Schweizer MWST (Vorsteuer, keine Bezugsteuer): die
    Abweisung sagt, was fehlt; steht die Nummer an der Firma, geht es."""
    order = make_order(db, staff)
    firm = _supplier(db, "Lichttechnik Ulm", country="Deutschland")
    data = _bill(_paper(db, order.object_id), firm.object_id)
    with pytest.raises(Invalid) as err:
        expenses.preview(db, staff, order.object_id, data, at_order=True)
    assert err.value.field == "lines.0.tax_code" and "Schweizer MWST-Nummer" in str(err.value)
    firm.uid_number = "CHE-116.281.710 MWST"
    db.flush()
    event = expenses.book(db, staff, order.object_id, data, at_order=True)
    assert [ln.tax_code for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id)] == ["normal"]


def _book_import(db, staff, order, doc, party, **kw):
    return expenses.book_import(db, staff, order.object_id, _import(doc, party, **kw), at_order=True)


def test_a_wrong_import_is_reversed_and_booked_again(db, staff):
    """Zahlendreher 82.42 statt 28.42: gegenbuchen mit Grund, dann dasselbe Papier und dieselbe Nummer neu. Der
    Spediteur ist danach 120.00 + 9.72 + 28.42 = 158.14 offen, der Einstand unverändert; das Papier bleibt eingefroren."""
    order, carrier, bill = _hubwerk(db, staff)
    doc = _verfuegung(db, order.object_id)
    voucher = db.get(Voucher, bill.voucher_id)
    before = expenses.landed_of(db, order.object_id)
    wrong = _book_import(db, staff, order, doc, carrier.object_id)
    with pytest.raises(Invalid) as err:
        payments.reverse(db, staff, wrong.id, reason=" ")
    assert err.value.field == "reason"
    row = next(e for e in expenses.voucher_view(db, voucher, staff)["events"] if e["id"] == wrong.id)
    assert row["can_reverse"]
    undo = payments.reverse(db, staff, wrong.id, reason="Zahlendreher")
    lines = [(ln.tax_code, ln.net, ln.tax) for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id == undo.id)]
    assert lines == [("import", D("0.00"), D("-82.42"))]
    assert payments.balance_of(db, voucher).open == D("129.72")
    assert [b["kind"] for b in expenses.voucher_view(db, voucher, staff)["bills"]] == ["supplier_invoice"]
    assert "ist gegengebucht" in documents.frozen_problem(db, doc)
    assert documents.stamp_of(db, doc).startswith("noch nicht gebucht – am Auftrag")
    assert [d["object_id"] for d in expenses.documents_at(db, order.object_id, staff, expenses.IMPORT_ART)] == [
        doc.object_id]
    again = _book_import(db, staff, order, doc, carrier.object_id, tax="28.42")
    assert again.booking_no == 2 and again.document_id == wrong.document_id
    assert payments.balance_of(db, voucher).open == D("158.14")
    assert documents.stamp_of(db, doc) == f"gebucht{money.SEP}Journal {again.journal_no}"
    assert expenses.documents_at(db, order.object_id, staff, expenses.IMPORT_ART) == []
    assert expenses.landed_of(db, order.object_id) == before
    paid = payments.record(db, staff, voucher, day=DAY, amount=D("158.14"), method="bank")
    rows = {ln.tax_code: ln.tax for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id == paid.id)}
    assert rows["import"] == D("28.42")                      # die gegengebuchte zählt beim Verteilen nicht
    with pytest.raises(Conflict) as err:
        payments.reverse(db, staff, wrong.id, reason="nochmals")
    assert "schon gegengebucht" in str(err.value)
    with pytest.raises(Conflict) as err:                     # neu gebucht ist gebucht: ein drittes Mal nicht
        _book_import(db, staff, order, _verfuegung(db, order.object_id, "B"), carrier.object_id, tax="28.42")
    assert err.value.code == "duplicate"
    _ok(db, "I19", "I35", "I36", "I37")


def test_a_paid_import_says_what_comes_first(db, staff):
    """Bezahlt: zuerst die Zahlung gegenbuchen, der Satz nennt sie; danach geht es. Bezahlt nur die Fracht: es geht
    sofort. Gegenprobe: ohne den Halt stünde der Spediteur auf «überzahlt»."""
    order, carrier, bill = _hubwerk(db, staff)
    voucher = db.get(Voucher, bill.voucher_id)
    payments.record(db, staff, voucher, day=DAY, amount=D("129.72"), method="bank")
    event = _book_import(db, staff, order, _verfuegung(db, order.object_id), carrier.object_id)
    assert payments.reverse_problem(db, event) is None       # die Zahlung war nur die Fracht
    paid = payments.record(db, staff, voucher, day=DAY, amount=D("82.42"), method="bank")
    with pytest.raises(Conflict) as err:
        payments.reverse(db, staff, event.id, reason="falsch")
    assert f"Journal Nr. {paid.journal_no}" in str(err.value) and "zuerst die Zahlung" in str(err.value)
    row = next(e for e in expenses.voucher_view(db, voucher, staff)["events"] if e["id"] == event.id)
    assert not row["can_reverse"]
    payments.reverse(db, staff, paid.id, reason="Einfuhr war falsch")
    payments.reverse(db, staff, event.id, reason="falsch")
    assert payments.balance_of(db, voucher).open == 0


def test_a_reversed_import_moves_to_its_right_order(db, staff):
    """Am falschen Auftrag gebucht: nach der Gegenbuchung wartet das Papier dort, wo es neu hängt; ohne gültige
    Rechnung wird an den Lieferanten nichts bezahlt. Eine Lieferantenrechnung wird nie gegengebucht."""
    wrong, right = make_order(db, staff), make_order(db, staff)
    carrier = _supplier(db, "Spedition Rhein")
    doc = _verfuegung(db, wrong.object_id)
    event = _book_import(db, staff, wrong, doc, carrier.object_id)
    payments.reverse(db, staff, event.id, reason="Falscher Auftrag")
    with pytest.raises(Invalid) as err:
        payments.record(db, staff, db.get(Voucher, event.voucher_id), day=DAY, amount=D("82.42"), method="bank")
    assert err.value.field == "amount" and "Zuerst die Lieferantenrechnung" in str(err.value)
    documents.add_refs(db, doc, [documents.RefIn(object_id=right.object_id)])
    assert [d["object_id"] for d in expenses.documents_at(db, right.object_id, staff, expenses.IMPORT_ART)] == [
        doc.object_id]
    assert expenses.documents_at(db, wrong.object_id, staff, expenses.IMPORT_ART) == []
    again = _book_import(db, staff, right, doc, carrier.object_id)
    assert again.voucher_id != event.voucher_id
    bill = expenses.book(db, staff, right.object_id, _bill(_paper(db, right.object_id), carrier.object_id),
                         at_order=True)
    assert "nicht gegengebucht" in payments.reverse_problem(db, bill)
    _ok(db, "I35", "I36")


def test_two_live_bookings_of_one_paper_never_stand(db, staff):
    """I35 und die Datenbank: dieselbe Nummer zweimal gültig ist ein Fehler. Gegenprobe: ohne die Gegenbuchung ist die
    zweite Buchung rot; ohne ``booking_no`` weist schon der Index ab; eine andere Art trägt immer die 1."""
    order, carrier, _ = _hubwerk(db, staff)
    event = _book_import(db, staff, order, _verfuegung(db, order.object_id), carrier.object_id)
    copy = text("INSERT INTO money_events (journal_no, company_object_id, kind, party_object_id, voucher_id, "
                "document_id, doc_date, tax_point, period, currency, supplier_number, due_on, booking_no, created_at, "
                "updated_at) SELECT journal_no + 100, company_object_id, :k, party_object_id, voucher_id, document_id, doc_date, "
                "tax_point, period, currency, supplier_number, due_on, :n, now(), now() FROM money_events WHERE id = :i")
    for kind, n, named in (("import", 1, "uq_money_events_"), ("supplier_invoice", 2, "ck_money_events_booking_no")):
        with pytest.raises(IntegrityError, match=named):
            with db.begin_nested():
                db.execute(copy, {"i": event.id, "n": n, "k": kind})
    _ok(db, "I35")
    db.execute(copy, {"i": event.id, "n": 2, "k": "import"})
    _bad(db, "I35")


def test_einfuhr_at_company_needs_cost_kind(db, staff):
    home = _home(db)
    carrier = _supplier(db, "Spedition Rhein")
    doc = _verfuegung(db, home)
    with pytest.raises(Invalid) as err:
        expenses.book_import(db, staff, home, ImportIn(document=doc.object_id, party=carrier.object_id,
                                                       number="IM-1", day=DAY, tax="10.00"), at_order=False)
    assert err.value.field == "cost_kind"
    kind = next(k for k, c in cost_kinds.KINDS.items() if not c.retired)
    expenses.book_import(db, staff, home, _import(doc, carrier.object_id, cost_kind=kind, tax="10.00"),
                         at_order=False)
    _ok(db, "I19", "I34", "I35", "I36")


def test_einstand_hubwerk(db, staff):
    """Einstand Hubwerk = 1'000 EUR × 0.94 + Fracht 120.00 = CHF 1'060.00; die Einfuhrsteuer nicht darin (I37)."""
    order, carrier, _ = _hubwerk(db, staff)
    expenses.book_import(db, staff, order.object_id, _import(_verfuegung(db, order.object_id), carrier.object_id),
                         at_order=True)
    landed = expenses.landed_of(db, order.object_id)
    assert [(r["text"], r["net_chf"], r["share"], r["landed"]) for r in landed["rows"]] == [
        ("Hubwerk 2 t", "940.00", "120.00", "1060.00")]
    assert landed["total"] == "1060.00" and landed["note"] is None
    assert expenses.place_view(db, order.object_id, staff, at_order=True)["landed"]["total"] == "1060.00"
    _ok(db, "I36", "I37")


def test_landed_cost_sums_exactly(db, staff):
    """I37: drei Waren je 100.00 und Fracht 10.00 – 103.34 · 103.33 · 103.33, Σ 310.00 über zwei Lieferanten.
    Gegenprobe: ohne den Rest an die grösste Ware (``money.landed``) verliert der Einstand einen Rappen → I37 rot."""
    order = make_order(db, staff)
    maker = _supplier(db, "Teile AG", form="AG")
    carrier = _supplier(db, "Spedition Rhein")
    ware = [BillLineIn(kind="goods", text=f"Teil {i}", price="100.00", tax_code="normal") for i in (1, 2, 3)]
    expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id, name="T"), maker.object_id,
                                                    lines=ware), at_order=True)
    fracht = [BillLineIn(kind="landed", text="Fracht", price="10.00", tax_code="normal")]
    expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id, name="F"), carrier.object_id,
                                                    number="F-1", lines=fracht), at_order=True)
    assert [r["landed"] for r in expenses.landed_of(db, order.object_id)["rows"]] == ["103.34", "103.33", "103.33"]
    _ok(db, "I37")
    real = money.landed

    def lossy(goods, costs):
        total = sum(goods, D(0))
        return [g + (D(costs) * g / total).quantize(D("0.01")) for g in goods]

    try:
        money.landed = lossy
        _bad(db, "I37")
    finally:
        money.landed = real
    _ok(db, "I37")


def test_landed_without_goods_says_so(db, staff):
    order = make_order(db, staff)
    carrier = _supplier(db, "Spedition Rhein")
    fracht = [BillLineIn(kind="landed", text="Fracht", price="80.00", tax_code="normal")]
    expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id), carrier.object_id, lines=fracht),
                  at_order=True)
    landed = expenses.landed_of(db, order.object_id)
    assert landed["rows"] == [] and landed["note"] == money.LANDED_WITHOUT_GOODS


def test_landed_only_at_an_order(db, staff):
    """Bezugskosten an der Gesellschaft: abgewiesen am Feld ``lines.0.kind``."""
    home = _home(db)
    carrier = _supplier(db, "Spedition Rhein")
    kind = next(k for k, c in cost_kinds.KINDS.items() if not c.retired)
    fracht = [BillLineIn(kind="landed", text="Fracht", price="80.00", tax_code="normal")]
    with pytest.raises(Invalid) as err:
        expenses.preview(db, staff, home, _bill(_paper(db, home), carrier.object_id, lines=fracht, cost_kind=kind),
                         at_order=False)
    assert err.value.field == "lines.0.kind"


def test_bezugsteuer_onshape(db, staff):
    """Onshape (US) 2'500 USD mit Bezugsteuer: gespeichert 2'500.00 / 0.00, CHF 2'200.00 / 0.00, offen 2'500.00 USD;
    angezeigt «Bezugsteuer 8.1 % CHF 178.20, gleich hoch als Vorsteuer» – abgeleitet, nie gespeichert (I36)."""
    home = _home(db)
    onshape = _supplier(db, "Onshape Inc", form=None, country="USA")
    fx.enter(db, staff, currency="USD", month=DAY.replace(day=1), rate="0.88")
    kind = next(k for k, c in cost_kinds.KINDS.items() if not c.retired)
    line = [BillLineIn(kind="cost", text="Onshape Professional 2027", price="2500.00", tax_code="acquisition")]
    preview = expenses.preview(db, staff, home, _bill(_paper(db, home), onshape.object_id, lines=line,
                                                      currency="USD", cost_kind=kind), at_order=False)
    sentence = "Bezugsteuer 8.1 % CHF 178.20, gleich hoch als Vorsteuer"
    assert preview["acquisition"] == sentence and preview["tax"] == "0.00"
    event = expenses.book(db, staff, home, _bill(_paper(db, home, name="O"), onshape.object_id, lines=line,
                                                 currency="USD", cost_kind=kind), at_order=False)
    rows = [(ln.tax_code, ln.net, ln.tax, ln.net_chf, ln.tax_chf)
            for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id)]
    assert rows == [("acquisition", D("2500.00"), D("0.00"), D("2200.00"), D("0.00"))]
    voucher = db.get(Voucher, event.voucher_id)
    assert payments.balance_of(db, voucher).open == D("2500.00")
    assert expenses.bills_of(db, voucher)[0]["acquisition"] == sentence
    _ok(db, "I19", "I33", "I36")


def test_acquisition_tax_is_derived(db, staff):
    """I36: die Bezugsteuer steht nie als Zahl an der Zeile. Gegenprobe: eine gespeicherte Bezugsteuer (8.1 %) per
    SQL → I36 rot (sie stünde als Schuld im Saldo); eine Einfuhr mit Netto → rot; Bezugskosten an der Gesellschaft →
    rot."""
    order, carrier, bill = _hubwerk(db, staff)
    event = expenses.book_import(db, staff, order.object_id,
                                 _import(_verfuegung(db, order.object_id), carrier.object_id), at_order=True)
    home = _home(db)
    onshape = _supplier(db, "Onshape Inc", form=None, country="USA")
    kind = next(k for k, c in cost_kinds.KINDS.items() if not c.retired)
    line = [BillLineIn(kind="cost", text="Onshape", price="100.00", tax_code="acquisition")]
    taken = expenses.book(db, staff, home, _bill(_paper(db, home, name="O"), onshape.object_id, lines=line,
                                                 cost_kind=kind), at_order=False)
    _ok(db, "I36")
    for sql in ("UPDATE money_lines SET tax = 8.10, tax_chf = 8.10 WHERE money_event_id = :taken",
                "UPDATE money_lines SET net = 1.00, net_chf = 1.00 WHERE money_event_id = :event",
                "UPDATE voucher_lines SET kind = 'landed' WHERE voucher_id = :company"):
        db.execute(text("SAVEPOINT g"))
        db.execute(text("SET LOCAL session_replication_role = replica"))     # Geldzeilen sind append-only
        db.execute(text(sql), {"taken": taken.id, "event": event.id, "company": taken.voucher_id})
        _bad(db, "I36")
        db.execute(text("ROLLBACK TO SAVEPOINT g"))
    _ok(db, "I36")


def test_no_acquisition_on_goods_or_sale(db, staff):
    """Ware aus dem Ausland trägt keine Bezugsteuer (die Einfuhrsteuer kommt mit der Verfügung); ``acquisition`` und
    ``import`` sind keine Codes des Verkaufs; ``import`` nie an einer Position."""
    from app.services import money as beleg
    from tests.test_geld import line
    order = make_order(db, staff)
    for code in ("acquisition", "import"):
        with pytest.raises(Invalid):
            beleg.add_line(db, order.object_id, line(tax_code=code))
    maker = _supplier(db, "Hubwerk GmbH", form="GmbH", country="Deutschland")
    for code in ("acquisition", "import"):
        ware = [BillLineIn(kind="goods", text="Hubwerk", price="1.00", tax_code=code)]
        with pytest.raises(Invalid) as err:
            expenses.preview(db, staff, order.object_id, _bill(_paper(db, order.object_id), maker.object_id,
                                                               lines=ware), at_order=True)
        assert err.value.field == "lines.0.tax_code"



# ---------------------------------------------------------------------------
# Befunde der Prüfung E6-2
# ---------------------------------------------------------------------------

def test_frozen_import_says_how_to_correct_it(db, staff):
    """Das eingefrorene Papier sagt, wie man korrigiert – genau so, wie es geht: eine Einfuhr wird gegengebucht und neu
    gebucht (``payments.reverse_problem``, 22.12.2026; vorher ging es nicht, Befund der Prüfung E6-2)."""
    order, carrier, _ = _hubwerk(db, staff)
    doc = _verfuegung(db, order.object_id)
    event = expenses.book_import(db, staff, order.object_id, _import(doc, carrier.object_id), at_order=True)
    said = documents.frozen_problem(db, doc)
    assert said and "Einfuhr" in said
    assert payments.reverse_problem(db, event) is None
    assert "falsch Gebuchtes wird gegengebucht" in said and "ist gebucht" in said


def test_landed_lines_keep_their_bill(db, staff):
    """I37: jede Position Ware, Kosten oder Bezugskosten eines Ausgabe-Belegs zeigt auf ihre Lieferantenrechnung
    desselben Belegs – sonst fiele sie still aus dem Einstand (und aus der Gegenrechnung in SQL). Gegenprobe: der
    Verweis per SQL geleert bzw. auf ein fremdes Ereignis gesetzt → I37 rot. Befund der Prüfung E6-2."""
    order, carrier, bill = _hubwerk(db, staff)
    _ok(db, "I37")
    other = db.query(MoneyEvent).filter(MoneyEvent.kind == money.SUPPLIER_INVOICE,
                                        MoneyEvent.voucher_id != bill.voucher_id).first()
    for sql in ("UPDATE voucher_lines SET money_event_id = NULL WHERE voucher_id = :v",
                "UPDATE voucher_lines SET money_event_id = :other WHERE voucher_id = :v"):
        db.execute(text("SAVEPOINT g"))
        db.execute(text(sql), {"v": bill.voucher_id, "other": other.id})
        _bad(db, "I37")
        db.execute(text("ROLLBACK TO SAVEPOINT g"))
    _ok(db, "I37")


def test_a_filed_import_assessment_is_a_task_until_booked(db, staff):
    """►► Eine abgelegte Veranlagungsverfügung ist eine Aufgabe «buchen», bis die Einfuhr gebucht ist. ◄◄ Bug-Form:
    sie blieb still liegen, die Vorsteuer fehlte. Gegenprobe: ein Papier von vor dem 1.1.2027 ist keine."""
    order = make_order(db, staff)
    carrier = _supplier(db, "Spedition Säntis")
    old, doc = _verfuegung(db, order.object_id, "alt"), _verfuegung(db, order.object_id, "neu")
    old.created_at = datetime(2026, 12, 1, tzinfo=timezone.utc)
    doc.created_at = datetime(2027, 1, 5, tzinfo=timezone.utc)
    db.flush()
    found = {t.key: t for t in tasks.collect(db, [staff])}
    key = f"money-import:{doc.object_id}"
    assert found[key].object_id == order.object_id and found[key].part == expenses.PART
    assert f"money-import:{old.object_id}" not in found
    expenses.book_import(db, staff, order.object_id, _import(doc, carrier.object_id), at_order=True)
    assert key not in {t.key for t in tasks.collect(db, [staff])}


def test_a_supplier_without_country_gets_a_hint_not_a_lock(db, staff):
    """►► Ohne MWST-Nummer und Land rechnet das ERP wie im Inland – das sagt die Vorschau am Lieferanten. ◄◄ Bug-Form:
    ein Lieferant im Ausland ging still ohne Bezugsteuer durch. Gegenprobe: mit Land kein Hinweis; gebucht wird beides."""
    order = make_order(db, staff)
    bare, known = _supplier(db, "Laser Bodensee"), _supplier(db, "Stahl Uzwil")
    bare.country = ""                                                   # so entsteht eine fremde Firma
    db.flush()
    for n, (firm, hint) in enumerate(((bare, True), (known, False))):
        bill = _bill(_paper(db, order.object_id, name=str(n)), firm.object_id)
        got = expenses.preview(db, staff, order.object_id, bill, at_order=True)["party_hint"]
        assert bool(got) == hint and ("MWST-Nummer" in got if hint else True)
        expenses.book(db, staff, order.object_id, bill, at_order=True)


# ─── Vor der MWST-Pflicht · altes Datum · ähnliche Nummer ─────────────────────────────────────────────

@pytest.mark.real_vat_start
def test_no_tax_on_a_bill_before_the_vat_duty(db, staff):
    """Steuer mit Datum vor dem 1.1.2027 stünde in keiner Abrechnung: abgewiesen am Feld, mit dem Weg. Ab dem 1.1.2027 geht sie."""
    order, firm, abroad = make_order(db, staff), _supplier(db), _supplier(db, "Software GmbH", country="Deutschland")
    early = date(2026, 12, 20)
    for code, who in (("normal", firm), ("acquisition", abroad)):
        lines = [BillLineIn(kind="cost", text="Verzinken", price="100.00", tax_code=code)]
        with pytest.raises(Invalid) as e:
            expenses.preview(db, staff, order.object_id, _bill(_paper(db, order.object_id), who.object_id, day=early, lines=lines),
                             at_order=True)
        assert e.value.field == "lines.0.tax_code" and "Ohne MWST" in e.value.detail and "Ziffer 410" in e.value.detail
    whole = [BillLineIn(kind="cost", text="Verzinken samt MWST", price="108.10", tax_code="none")]
    expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id), firm.object_id, day=early, lines=whole), at_order=True)
    expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id), firm.object_id, number="R-2",
                                                    day=date(2027, 1, 1)), at_order=True)


@pytest.mark.real_vat_start
def test_no_import_tax_before_the_vat_duty(db, staff):
    order, firm = make_order(db, staff), _supplier(db, "Spedition AG")
    old, new = (_paper(db, order.object_id, art=expenses.IMPORT_ART, name=f"Verfügung {d}",
                       facts={"Datum der Veranlagungsverfügung": d}) for d in ("20.12.2026", "05.01.2027"))
    for doc in (old, new):
        db.query(Document).filter(Document.id == doc.id).update({"created_at": datetime(2027, 1, 10, tzinfo=timezone.utc)})
    db.flush()
    asked = {t.key for t in tasks.collect(db) if t.key.startswith("money-import")}
    assert not any(str(old.object_id) in k for k in asked) and any(str(new.object_id) in k for k in asked)
    data = ImportIn(document=old.object_id, party=firm.object_id, number="V-1", day=date(2026, 12, 20), tax="82.42")
    with pytest.raises(Invalid) as e:
        expenses.prepare_import(db, staff, order.object_id, data, at_order=True)
    assert e.value.field == "day" and "Spediteur" in e.value.detail


def test_an_old_date_and_a_number_written_otherwise_are_named(db, staff):
    order, firm = make_order(db, staff), _supplier(db)

    def look(**kw):
        return expenses.preview(db, staff, order.object_id, _bill(_paper(db, order.object_id), firm.object_id, **kw), at_order=True)["hints"]
    assert look(number="2027-0815") == []
    expenses.book(db, staff, order.object_id, _bill(_paper(db, order.object_id), firm.object_id, number="2027-0815"), at_order=True)
    hint, = look(number="2027 0815")
    assert "2027-0815" in hint and "dieselbe" in hint
    assert look(number="2027-0816") == []
    assert "sechs Monate" in look(number="X-1", day=date(2026, 3, 10))[0]
