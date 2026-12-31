"""►►► **E12 «Womit»** – R11, R16, R18, R39, R40, R72. ◄◄◄

Je Regel ein Test, je Wächter die Gegenprobe – ein Wächter, der nie anschlägt, ist von einem kaputten nicht zu
unterscheiden. Die Invariante: Rest = Inhalt − Σ entnommen."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core import clock
from app.core.actor import act
from app.domain import article as art
from app.domain import template as tpl
from app.domain import uses as du
from app.domain.errors import Conflict, Invalid
from app.models import OrderDeviation, Piece, StepUse, VoucherLine
from app.schemas.step import UseBillIn, UseIn
from app.services import articles, deadlines, documents, invoices, pieces, steps, supply, templates, uses
from app.services import money as beleg
from tests.factories import house, new_person, party
from tests.runner import session
from tests.test_geld import line, make_order

DAY = date(2027, 3, 10)
PART = {"unit": "Stk", "trace": "none", "safety": False, "asset": False, "maturity": "series", "spec": ["Konsole"]}
BAR = {**PART, "unit": "m", "spec": ["Rohr 40x40"]}
PRESS = {**PART, "asset": True, "spec": ["Abkantpresse"]}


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
    who = new_person(db, "admin", first_name="Rita", last_name="Beispiel")
    who.competences = ["Bauen", "Konstruieren", "Büro"]
    act(db, "person", who.object_id, "test")
    return who


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


def _article(db, staff, content, name):
    found = articles.create(db, staff, name)
    articles.release(db, staff, found, content, "Erste Fassung", None, art.Change())
    return found


def _flow(womit, billing="none"):
    return tpl.clean({"billing": billing, "start": {"pieces": "existing"}, "finish": {"good": "stock"}, "steps": [
        {"what": "Zuschneiden", "who": ["Bauen"], "where": "here", "sometimes": False, "uses": womit}]})


@pytest.fixture
def bar(db, staff):
    found = _article(db, staff, BAR, "Rohr 40x40")
    return found, pieces.receive(db, staff, found, pieces.Incoming(origin="found", content="6", lot="L-17",
                                                                   reason="Anfangsbestand"))[0]


def _order(db, staff, womit, *, count=2, billing="none", customer=None, origin="found"):
    """Ein Auftrag mit ``count`` Konsolen als Träger – unsere (gefunden) oder die des Kunden."""
    console = _article(db, staff, PART, "Konsole")
    who = customer or party(db, "Kunde")
    kw = {"party": who.object_id} if origin == "customer" else {"reason": "Anfangsbestand"}
    made = pieces.receive(db, staff, console, pieces.Incoming(origin=origin, count=count, **kw))
    order = make_order(db, staff, content=_flow(womit, billing), customer=who)
    for p in made:
        pieces.grip(db, staff, order, p)
    return order, made


def _rest(db, piece):
    return pieces.seen(db, piece).rest


def _done(db, staff, order, unit, *sources, scanned=True, reason=None, use=0):
    return steps.done(db, staff, order, 1, unit.object_id if unit else None, scanned=False, reason="x",
                      used=[UseIn(use=use, pieces=[s.object_id for s in sources], scanned=scanned, reason=reason)])


# ── «Womit» in der Vorlage ──────────────────────────────────────────────────────────────────────────

def test_womit_is_cleaned_and_each_gap_names_its_field():
    assert du.clean_uses([{"article": 100000123, "quantity": "0.60"}], "x", "S")[0]["quantity"] == "0.6"
    for raw, field in [([{"article": 12}], "x.0.article"), ([{"article": 100000123, "quantity": "0"}], "x.0.quantity"),
                       ([{"article": 100000123, "quantity": "0.0001"}], "x.0.quantity"),
                       ([{"article": 100000123}, {"article": 100000123}], "x.1.article"),
                       ([{"article": 100000123, "what": 1}], "x.0")]:
        with pytest.raises(Invalid) as e:
            du.clean_uses(raw, "x", "S")
        assert e.value.field == field


def test_the_release_checks_the_kind_of_each_article(db, staff, bar):
    found, _ = bar
    press = _article(db, staff, PRESS, "Abkantpresse")
    tpl_ = templates.create(db, staff, "Konsole bauen")
    for womit, field in [([{"article": found.object_id}], "content.steps.0.uses.0.quantity"),
                         ([{"article": press.object_id, "quantity": "1"}], "content.steps.0.uses.0.quantity"),
                         ([{"article": 999999998, "quantity": "1"}], "content.steps.0.uses.0.article")]:
        with pytest.raises(Invalid) as e:
            templates.release(db, staff, tpl_, _flow(womit), "Erste Fassung", "Konsole bauen")
        assert e.value.field == field
    ok = [{"article": found.object_id, "quantity": "0.6"}, {"article": press.object_id}]
    assert templates.release(db, staff, tpl_, _flow(ok), "Erste Fassung", "Konsole bauen").n == 1


# ── Material: Rest im Stück (R11), Zeile statt Zustand (R39), Vorschlag (R40) ───────────────────────

def test_r11_a_console_from_a_6_m_bar_leaves_the_rest_in_the_bar(db, staff, bar):
    found, stange = bar
    order, made = _order(db, staff, [{"article": found.object_id, "quantity": "0.6"}])
    _done(db, staff, order, made[0], stange)
    _done(db, staff, order, made[1], stange)
    assert _rest(db, stange) == Decimal("4.8")
    assert pieces.stock(db, [found.object_id])[found.object_id] == Decimal("4.8")
    assert pieces.seen(db, stange).state == "free"                 # nie neu entstanden, dasselbe Stück
    # Die Invariante, direkt in der Datenbank: Rest = Inhalt − Σ entnommen.
    sql = db.execute(text("SELECT p.content - coalesce(sum(u.quantity), 0) FROM pieces p LEFT JOIN step_uses u "
                          "ON u.piece_id = p.id WHERE p.id = :p GROUP BY p.content"), {"p": stange.id}).scalar()
    assert sql == _rest(db, stange)


def test_r39_missing_material_is_a_line_not_a_state(db, staff, bar):
    found, stange = bar
    order, made = _order(db, staff, [{"article": found.object_id, "quantity": "4"}])
    _done(db, staff, order, made[0], stange)
    with pytest.raises(Invalid) as e:
        _done(db, staff, order, made[1], stange)
    assert e.value.field == "uses.0"
    assert "gebraucht 4 m | frei 2 m | fehlt 2 m" in e.value.detail
    view = steps.view(db, staff, order).steps[0].uses[0]
    assert view.missing and view.line == "gebraucht 4 m | frei 2 m | fehlt 2 m"


def test_r39_more_is_there_then_scan_another_piece(db, staff, bar):
    found, stange = bar
    other = pieces.receive(db, staff, found, pieces.Incoming(origin="found", content="6", reason="Fund"))[0]
    order, made = _order(db, staff, [{"article": found.object_id, "quantity": "8"}], count=1)
    with pytest.raises(Invalid) as e:
        _done(db, staff, order, made[0], stange)
    assert "ein weiteres Stück scannen" in e.value.detail
    _done(db, staff, order, made[0], stange, other)
    assert (_rest(db, stange), _rest(db, other)) == (Decimal(0), Decimal(4))
    assert pieces.seen(db, stange).state == "used"


def test_r40_the_server_suggests_the_oldest_first(db, staff, bar):
    found, stange = bar
    newer = pieces.receive(db, staff, found, pieces.Incoming(origin="found", content="6", reason="Fund"))[0]
    order, _ = _order(db, staff, [{"article": found.object_id, "quantity": "0.6"}])
    plan = steps.view(db, staff, order).steps[0].uses[0]
    assert [s.object_id for s in plan.suggest] == [stange.object_id]
    assert plan.free == Decimal(12) and newer.object_id not in [s.object_id for s in plan.suggest]


def test_the_source_is_scanned_or_has_a_reason(db, staff, bar):
    found, stange = bar
    order, made = _order(db, staff, [{"article": found.object_id, "quantity": "0.6"}])
    with pytest.raises(Invalid) as e:
        _done(db, staff, order, made[0], stange, scanned=False)
    assert e.value.field == "uses.0.reason"
    _done(db, staff, order, made[0], stange, scanned=False, reason="Etikett fehlt")
    with pytest.raises(Invalid) as e:
        steps.done(db, staff, order, 1, made[1].object_id, scanned=False, reason="x", used=[])
    assert e.value.field == "uses.0.pieces"


def test_a_piece_that_is_not_needed_is_refused_never_silently(db, staff, bar):
    found, stange = bar
    other = pieces.receive(db, staff, found, pieces.Incoming(origin="found", content="6", reason="Fund"))[0]
    order, made = _order(db, staff, [{"article": found.object_id, "quantity": "0.6"}])
    with pytest.raises(Invalid) as e:
        _done(db, staff, order, made[0], stange, other)
    assert "wird nicht gebraucht" in e.value.detail and e.value.field == "uses.0.pieces"


def test_undo_gives_the_material_back(db, staff, bar):
    found, stange = bar
    order, made = _order(db, staff, [{"article": found.object_id, "quantity": "0.6"}])
    fact = _done(db, staff, order, made[0], stange)
    assert _rest(db, stange) == Decimal("5.4")
    steps.undo(db, staff, order, fact.id)
    assert _rest(db, stange) == Decimal(6)


def test_step_uses_are_append_only(db, staff, bar):
    found, stange = bar
    order, made = _order(db, staff, [{"article": found.object_id, "quantity": "0.6"}])
    _done(db, staff, order, made[0], stange)
    db.flush()
    with pytest.raises(DBAPIError):
        with db.begin_nested():
            db.execute(text("UPDATE step_uses SET quantity = 0.1"))


def test_missing_material_names_the_open_order_before_found(db, staff, bar):
    """Bestellte Ware kommt sonst doppelt herein: zuerst als «gefunden», später mit der Lieferung. Ohne Bestellung bleibt
    «gefunden» der Weg – beim Scannen eines zu kurzen Stücks und ganz ohne Stück."""
    found, stange = bar
    order, made = _order(db, staff, [{"article": found.object_id, "quantity": "8"}])
    with pytest.raises(Invalid) as e:
        _done(db, staff, order, made[0], stange)
    assert "«gefunden»" in e.value.detail and "Bestellt" not in e.value.detail
    supply.ordered(db, found.object_id, "40")
    with pytest.raises(Invalid) as e:
        _done(db, staff, order, made[0], stange)
    assert "Bestellt sind noch 40 m" in e.value.detail and "«gefunden»" not in e.value.detail
    order, made = _order(db, staff, [{"article": found.object_id, "quantity": "6"}])
    _done(db, staff, order, made[0], stange)
    with pytest.raises(Invalid) as e:
        _done(db, staff, order, made[1])
    assert e.value.field == "uses.0.pieces" and "Bestellt sind noch 40 m" in e.value.detail
    assert "Bestellt sind noch 40 m" in steps.view(db, staff, order).steps[0].uses[0].absent


# ── Betriebsmittel: belegt, nie verbraucht, nie Lager (R18) ─────────────────────────────────────────

def test_r18_the_press_is_occupied_never_used_and_never_stock(db, staff):
    press = _article(db, staff, PRESS, "Abkantpresse")
    machine = pieces.receive(db, staff, press, pieces.Incoming(origin="found", reason="Halle 1"))[0]
    order, made = _order(db, staff, [{"article": press.object_id}])
    plan = steps.view(db, staff, order).steps[0].uses[0]
    assert plan.asset and [s.object_id for s in plan.suggest] == [machine.object_id]
    _done(db, staff, order, made[0], machine)
    # vorbelegt, wenn es nur eines gibt: ohne Scan braucht ein Betriebsmittel keinen Grund (Material schon, oben)
    _done(db, staff, order, made[1], machine, scanned=False)
    rows = db.query(StepUse).filter(StepUse.order_id == order.id).all()
    assert [r.quantity for r in rows] == [None, None]
    assert pieces.seen(db, machine).state != "used" and _rest(db, machine) == Decimal(1)
    assert pieces.stock(db, [press.object_id])[press.object_id] == 0
    contains = uses.contains(db, made[0])
    assert [(x.piece, x.quantity) for x in contains] == [(machine.object_id, None)]


def _paper(db, piece, until, name):
    doc, _ = documents.file(db, raw=f"%PDF-1.4 {name}".encode(), filename="z.pdf", mime="application/pdf", art="Zeugnis", name=name,
                            source="file", refs=[documents.RefIn(object_id=piece.object_id)], actor=None)
    doc.valid_until = until
    db.flush()
    return doc


def test_an_expired_chain_is_not_occupied(db, staff):
    """Ohne Prüfdatum bleibt alles, wie es ist; am letzten Tag gilt die Prüfung noch; das neue Zeugnis gibt die Kette frei."""
    chain = _article(db, staff, PRESS, "Anschlagkette")
    piece = pieces.receive(db, staff, chain, pieces.Incoming(origin="found", reason="Halle 1"))[0]
    order, made = _order(db, staff, [{"article": chain.object_id}], count=4)
    _done(db, staff, order, made[0], piece)
    old = _paper(db, piece, DAY, "alt")
    _done(db, staff, order, made[1], piece)
    old.valid_until = date(2027, 3, 9)
    db.flush()
    with pytest.raises(Invalid) as e:
        _done(db, staff, order, made[2], piece)
    assert e.value.field == "uses.0.pieces" and "seit dem 09.03.2027 abgelaufen (Zeugnis)" in e.value.detail
    plan = steps.view(db, staff, order).steps[0].uses[0]
    assert plan.missing and plan.free == 0 and "abgelaufen seit 09.03.2027" in plan.suggest[0].where
    _paper(db, piece, date(2028, 3, 9), "neu")
    _done(db, staff, order, made[2], piece)


def test_a_deadline_nobody_is_reminded_of_blocks_nothing(db, staff):
    chain = _article(db, staff, PRESS, "Anschlagkette")
    piece = pieces.receive(db, staff, chain, pieces.Incoming(origin="found", reason="Halle 1"))[0]
    old = _paper(db, piece, date(2027, 3, 9), "alt")
    assert list(deadlines.expired(db, [piece.object_id])) == [piece.object_id]
    deadlines.drop(db, staff, piece.object_id, old.object_id, "Garantieschein, keine Prüfung")
    assert deadlines.expired(db, [piece.object_id]) == {}


def test_r18_a_rented_device_is_never_a_candidate(db, staff, monkeypatch):
    """Gegenprobe: ein Mietgerät (Betriebsmittel) – bei uns oder beim Kunden – ist nie eine Quelle für Material;
    wäre es kein Betriebsmittel, stünde es bei uns als Kandidat da."""
    device = _article(db, staff, {**PRESS, "spec": ["Mietgerät"]}, "Mietgerät")
    home, rented = pieces.receive(db, staff, device, pieces.Incoming(origin="found", count=2, reason="Mietpark"))
    pieces.move(db, staff, rented, party(db, "Mieter").object_id)
    order, _ = _order(db, staff, [], count=1)
    assert uses.candidates(db, order, device.object_id) == []
    monkeypatch.setattr(pieces, "_assets", lambda db, ps: {p.id: False for p in ps})
    assert [s.piece.id for s in uses.candidates(db, order, device.object_id)] == [home.id]


# ── Steckt in, enthält, wo steckt das Los ───────────────────────────────────────────────────────────

def test_inside_contains_and_where_the_lot_went(db, staff, bar):
    found, stange = bar
    twin = pieces.receive(db, staff, found, pieces.Incoming(origin="found", content="6", lot="L-17",
                                                            reason="Fund"))[0]
    order, made = _order(db, staff, [{"article": found.object_id, "quantity": "0.6"}])
    _done(db, staff, order, made[0], stange)
    _done(db, staff, order, made[1], twin)
    assert [x.piece for x in uses.inside(db, [stange.id])] == [made[0].object_id]
    assert [x.piece for x in uses.contains(db, made[1])] == [twin.object_id]
    lot = uses.inside(db, [p.id for p in uses.lot_pieces(db, stange)])
    assert sorted(x.piece for x in lot) == sorted(p.object_id for p in made)


# ── Verrechnen (R16, Expertenrunde 21.12.2026) ──────────────────────────────────────────────────────

def _customer_order(db, staff, bar, billing):
    found, stange = bar
    who = party(db, "Kunde Regie")
    order, made = _order(db, staff, [{"article": found.object_id, "quantity": "0.6"}], count=1, billing=billing,
                         customer=who, origin="customer")
    _done(db, staff, order, made[0], stange)
    beleg.add_line(db, order.object_id, line())
    return order


def order_step(db, order) -> str:
    return steps.load(db, order).steps[0]["what"]


def test_r16_at_end_the_final_invoice_holds_until_each_take_is_decided(db, staff, bar):
    order = _customer_order(db, staff, bar, "at_end")
    problem = invoices.issue_problem(db, order, beleg.voucher_of(db, order), DAY)
    assert problem and "Entnahme" in problem
    assert f"«{order_step(db, order)}»" in problem and "Abschnitt" not in problem      # wo sie zu entscheiden ist
    [m] = steps.view(db, staff, order).material
    assert m.way == "to_customer" and m.may_decide and m.decision is None
    uses.include(db, staff, order, [m.id])
    assert "Entnahme" not in (invoices.issue_problem(db, order, beleg.voucher_of(db, order), DAY) or "")
    with pytest.raises(Conflict):
        uses.include(db, staff, order, [m.id])


def test_r16_counter_check_the_halt_bites_only_through_the_open_take(db, staff, bar, monkeypatch):
    order = _customer_order(db, staff, bar, "at_end")
    monkeypatch.setattr(uses, "to_decide", lambda db, order, rows=None: [])
    assert "Entnahme" not in (invoices.issue_problem(db, order, beleg.voucher_of(db, order), DAY) or "")


def test_r16_billing_a_take_makes_one_position(db, staff, bar):
    order = _customer_order(db, staff, bar, "at_end")
    [m] = steps.view(db, staff, order).material
    with pytest.raises(Invalid) as e:
        uses.bill(db, staff, order, m.id, UseBillIn(text="Rohr", quantity="0.6", unit="m", price="-5"))
    assert e.value.field == "price"
    uses.bill(db, staff, order, m.id, UseBillIn(text="Rohr 40x40", quantity="0.6", unit="m", price="18.50"))
    row = db.query(OrderDeviation).filter(OrderDeviation.use_id == m.id).one()
    assert db.get(VoucherLine, row.voucher_line_id).price == Decimal("18.50")
    with pytest.raises(Conflict):
        uses.bill(db, staff, order, m.id, UseBillIn(text="Nochmals", price="5"))
    fact = steps.load(db, order).facts[-1]
    with pytest.raises(Conflict):                                        # entschieden: nicht mehr zurücknehmen
        steps.undo(db, staff, order, fact.id, "Falsch")


def test_r16_with_an_offer_no_question(db, staff, bar, monkeypatch):
    from app.services import offers
    monkeypatch.setattr(offers, "order_lock", lambda db, order: None)   # ohne Zusage arbeitet niemand – hier egal
    order = _customer_order(db, staff, bar, "offer")
    assert steps.view(db, staff, order).material == []


def test_r16_customer_material_in_our_piece_is_always_a_task(db, staff, bar):
    found, _ = bar
    who = party(db, "Kunde mit Material")
    theirs = pieces.receive(db, staff, found, pieces.Incoming(origin="customer", content="3", party=who.object_id))[0]
    order, made = _order(db, staff, [{"article": found.object_id, "quantity": "0.6"}], count=1, customer=who)
    pieces.grip(db, staff, order, theirs)
    _done(db, staff, order, made[0], theirs)
    key = uses.KEY.format(order=order.object_id)
    assert any(t.key == key for t in uses._tasks(db))
    [m] = steps.view(db, staff, order).material
    assert m.way == "from_customer"
    with pytest.raises(Invalid):
        uses.bill(db, staff, order, m.id, UseBillIn(text="Rohr", price="5"))
    uses.bill(db, staff, order, m.id, UseBillIn(text="Rohr des Kunden", quantity="0.6", unit="m", price="-10"))
    assert not any(t.key == key for t in uses._tasks(db))


def test_r72_the_value_of_a_take_is_without_price_when_the_piece_has_none(db, staff, bar):
    order = _customer_order(db, staff, bar, "at_end")
    [m] = steps.view(db, staff, order).material
    assert m.value is None


def test_r72_the_value_of_a_take_is_rounded_commercially(db, staff, bar, monkeypatch):
    """Ein halber Rappen geht auf, wie überall im Haus (``currency.round_to``). Bug-Form (gegengeprüft): ``quantize``
    ohne Rundungsart nimmt die gerade Zahl – 0.125 wird 0.12."""
    order = _customer_order(db, staff, bar, "at_end")
    [m] = steps.view(db, staff, order).material
    use = db.get(StepUse, m.id)
    found = db.get(Piece, use.piece_id)
    # Der Einstand ist so gewählt, dass die Entnahme genau 0.125 wert ist.
    monkeypatch.setattr(pieces, "costs", lambda _db, _rows: {found.id: Decimal("0.125") * found.content / use.quantity})
    assert uses.value_of(db, use) == Decimal("0.13")


def test_a_pack_counts_what_is_still_in_it(db, staff):
    """100 Schrauben, 30 davon abgeteilt: 70 und 30, nie «2 Stück»; was in Metern liegt, ist ein Stück."""
    screws = _article(db, staff, {**PART, "trace": "lot"}, "Schraube")
    pack = pieces.receive(db, staff, screws, pieces.Incoming(origin="found", content="100", lot="L1", reason="Bestand"))[0]
    part = pieces.split(db, staff, pack, "30")
    rod = _article(db, staff, {**BAR, "trace": "lot"}, "Stange")
    metres = pieces.receive(db, staff, rod, pieces.Incoming(origin="found", content="6", lot="L2", reason="Bestand"))[0]
    assert steps.piece_counts(db, [pack, part, metres]) == {pack.id: 70, part.id: 30, metres.id: 1}
