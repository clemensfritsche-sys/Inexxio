"""►►► **Ein Stück auf seiner Linie** – loslassen, zurücknehmen, nacharbeiten, teilen, verrechnen (Migration 298). ◄◄◄

R6, R7, R8, R11, R32, R39, Tore T6, T7, T12. Je Lücke der Fall, der sie zeigte, und seine Gegenprobe."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal as D

import pytest
from sqlalchemy.exc import DBAPIError

from app.core import clock, reading
from app.core.actor import act
from app.domain import article as art
from app.domain import order_states
from app.domain import template as tpl
from app.domain.errors import Conflict, Invalid, Rejected
from app.models import AssetBooking, MoneyLine, OrderDeviation, PieceMark, PieceMove
from app.routers import pieces as route
from app.schemas.money import CreditIn, PartIn, ServiceIn
from app.schemas.piece import LetGoIn
from app.schemas.step import AnswerIn, UseIn
from app.services import (articles, assets, checking, credits, documents, finish, history, invoices, offers, order_next, order_status,
                          orders, payments, periods, pieces, planning, signing, steps, uses)
from app.services import money as beleg
from tests.factories import house, new_person, party
from tests.runner import session
from tests.test_e7_lohn_journal import _png
from tests.test_e9_stueck import _checker, _found
from tests.test_geld import line, make_order
from tests.test_kein_auftrag_verstummt import voice
from tests.test_offerte_schluss import _accept

DAY = date(2027, 3, 10)
NOW = datetime(2027, 1, 12, 9, tzinfo=timezone.utc).timestamp()
PART = {"unit": "Stk", "trace": "none", "safety": False, "asset": False, "maturity": "series", "spec": ["Konsole"]}
LOT = {**PART, "trace": "lot"}
SEAM = {"ask": "Naht i. O.?", "form": "yesno", "expect": True, "by": "doer", "if_bad": "rework", "rework_max": 2}
STOP = {k: v for k, v in {**SEAM, "if_bad": "block"}.items() if k != "rework_max"}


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
    who.competences = ["Bauen", "Konstruieren", "Büro", "Lager"]
    act(db, "person", who.object_id, "test")
    return who


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)
    # Die Marken tragen eine wirkliche Zeit: im Januar 2027, damit ein Monat danach festgeschrieben werden kann.
    tick = iter(range(10 ** 9))
    monkeypatch.setattr(clock, "utcnow", lambda: datetime.fromtimestamp(NOW + next(tick) / 1000, timezone.utc))


def _article(db, staff, name="Konsole", **kw):
    found = articles.create(db, staff, name)
    articles.release(db, staff, found, {**PART, **kw}, "Erste Fassung", None, art.Change())
    return found


def _flow(start="new", good="stock", billing="none", checks=(), n=2, womit=()):
    return tpl.clean({"billing": billing, "start": {"pieces": start}, "finish": {"good": good}, "steps": [
        {"what": f"Schritt {i + 1}", "who": ["Bauen"], "where": "here", "sometimes": False,
         "checks": list(checks) if i == 0 else [], "uses": list(womit) if i == 0 else []} for i in range(n)]})


def _new(db, staff, count=2, **kw):
    order, found = make_order(db, staff, content=_flow(**kw)), _article(db, staff)
    return order, found, orders.make(db, staff, order, found.object_id, count)


def _do(db, staff, order, p, *ns, good=None, **kw):
    for n in ns:
        answers = [AnswerIn(point=0, values=[good])] if good is not None and n == 1 else None
        steps.done(db, staff, order, n, p.object_id, scanned=True, answers=answers, **kw)


def _state(db, order):
    return order_states.word(order_status.of(db, [order])[order.id])


def _free(db, found):
    return pieces.stock(db, [found.object_id])[found.object_id]


def _loose(db, staff, order, *rows, reason=None):
    return route.let_go(order.object_id, rows[0].object_id, LetGoIn(reason=reason, also=[p.object_id for p in rows[1:]]), db, staff)


# ── 1. Loslassen ────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("good", [None, False], ids=["halb gebaut", "nicht gut"])
def test_begun_work_is_never_let_go_and_never_sellable(db, staff, good):
    order, found, (p, _) = _new(db, staff, checks=[SEAM] if good is False else ())
    _do(db, staff, order, p, 1, good=good)
    with pytest.raises(Conflict) as e:
        _loose(db, staff, order, p, reason="weg damit")
    assert "schon gearbeitet" in e.value.detail and "Bleibt bei uns" in e.value.detail
    assert pieces.seen(db, p).state == "in_order" and _free(db, found) == 0
    # Der Weg, den der Satz nennt, geht: sperren und «Bleibt bei uns».
    pieces.block(db, staff, p, "Riss")
    finish.finish(db, staff, order, p.object_id, "stay", scanned=True)
    assert pieces.seen(db, p).state == "blocked"


def test_a_wrongly_gripped_piece_is_let_go_as_before(db, staff):
    order, found = make_order(db, staff, content=_flow("existing")), _article(db, staff)
    p, = _found(db, staff, found)
    pieces.grip(db, staff, order, p)
    assert [(r.may_let_go, r.never_was) for r in route.order_pieces(order.object_id, db, staff)] == [(True, False)]
    assert _loose(db, staff, order, p) == [] and _free(db, found) == 1
    # Zurückgenommen ist nicht angefangen.
    pieces.grip(db, staff, order, p)
    steps.undo(db, staff, order, steps.done(db, staff, order, 1, p.object_id, scanned=True).id)
    assert _loose(db, staff, order, p) == [] and _free(db, found) == 1


def test_too_many_made_pieces_never_were(db, staff):
    """20 statt 2 getippt: ein Grund, alle zusammen; kein Bestand, kein Ausschuss, sichtbar im Verlauf."""
    order, found, made = _new(db, staff, 20)
    _do(db, staff, order, made[0], 1, 2)
    with pytest.raises(Invalid) as e:
        _loose(db, staff, order, *made[2:])
    assert e.value.field == "reason" and pieces.seen(db, made[2]).state == "in_order"
    left = _loose(db, staff, order, *made[2:], reason="20 statt 2 getippt")
    assert [r.object_id for r in left] == [p.object_id for p in made[:2]] and _free(db, found) == 0
    assert {pieces.seen(db, p).state for p in made[2:]} == {"void"}
    assert route.view(db, made[5], staff).mark_reason == "20 statt 2 getippt"
    _do(db, staff, order, made[1], 1, 2)
    for p in made[:2]:
        finish.finish(db, staff, order, p.object_id, "stock", scanned=True)
    assert _state(db, order) == "Abgeschlossen" and _free(db, found) == 2
    with pytest.raises(Conflict):
        pieces.move(db, staff, made[5], order.party_object_id)


def test_all_or_none_and_a_begun_one_among_them_stops_all(db, staff):
    order, _, made = _new(db, staff, 3)
    _do(db, staff, order, made[1], 1)
    with pytest.raises(Conflict):
        _loose(db, staff, order, *made, reason="alles falsch")


def test_if_none_ever_was_the_order_begins_again(db, staff):
    order, found, made = _new(db, staff, 2)
    _loose(db, staff, order, *made, reason="falscher Artikel")
    assert steps.view(db, staff, order).may_make
    again = orders.make(db, staff, order, found.object_id, 1)
    assert [r.object_id for r in route.order_pieces(order.object_id, db, staff)] == [again[0].object_id]
    with pytest.raises(Conflict):
        orders.make(db, staff, order, found.object_id, 1)


def test_a_good_finished_piece_of_a_cancelled_order_is_free_again(db, staff):
    from types import SimpleNamespace

    from app.services import credits
    order, found, (p, q) = _new(db, staff, good="customer", billing="at_end")
    beleg.add_line(db, order.object_id, line())
    _do(db, staff, order, p, 1, 2)
    _do(db, staff, order, q, 1)
    credits.cancel(db, staff, order.object_id, SimpleNamespace(reason="Kunde will nicht mehr", fee=None))
    _loose(db, staff, order, p)
    assert pieces.seen(db, p).state == "free" and _free(db, found) == 1
    with pytest.raises(Conflict):
        _loose(db, staff, order, q, reason="x")


# ── 5. Zurücknehmen ─────────────────────────────────────────────────────────────────────────────────

def test_a_piece_scrapped_by_mistake_comes_back_where_it_was(db, staff):
    """Der Vertipper: das angefangene Stück steckt wieder in seinem Auftrag, nicht frei; beide Zeilen bleiben."""
    order, found, (p, q) = _new(db, staff)
    _do(db, staff, order, p, 1)
    pieces.scrap(db, staff, p, "Ausschuss")
    with pytest.raises(Invalid):
        pieces.restore(db, staff, p, "  ")
    pieces.restore(db, staff, p, "falsches Stück angetippt")
    assert pieces.seen(db, p).state == "in_order" and steps.load(db, order).prog.state[(p.id, 2)] == "next"
    assert [m.kind for m in db.query(PieceMark).filter_by(piece_id=p.id).order_by(PieceMark.id)] == ["scrapped", "restored"]
    shown = str(history.page(db, p.object_id, staff).model_dump())
    assert "falsches Stück angetippt" in shown and "Ausschuss" in shown
    with pytest.raises(Conflict):
        pieces.restore(db, staff, p, "noch einmal")
    _do(db, staff, order, p, 2)
    finish.finish(db, staff, order, p.object_id, "stock", scanned=True)
    assert _free(db, found) == 1
    # Und es lässt sich wieder verschrotten.
    pieces.scrap(db, staff, p, "jetzt wirklich")
    assert pieces.seen(db, p).state == "scrapped" and _free(db, found) == 0
    pieces.restore(db, staff, p, "doch nicht")
    assert pieces.seen(db, p).state == "free"                # es lag im Lager, in keinem Auftrag


def test_a_block_holds_again_after_restoring(db, staff):
    p, = _found(db, staff, _article(db, staff))
    pieces.block(db, staff, p, "Riss")
    pieces.scrap(db, staff, p, "Riss")
    pieces.restore(db, staff, p, "Verwechselt")
    assert pieces.seen(db, p).state == "blocked" and pieces.mark_reason(db, p) == "Riss"


def test_never_was_can_be_taken_back_too(db, staff):
    order, _, (p, q) = _new(db, staff)
    _loose(db, staff, order, p, reason="zu viel")
    pieces.restore(db, staff, p, "es braucht doch zwei")
    assert pieces.seen(db, p).state == "in_order"


def _scrapped_by_two(db, staff):
    boss = _checker(db, staff)
    p, = _found(db, staff, _article(db, staff))
    doc = pieces.scrap_paper(db, staff, p, "Rost")
    signing.ask(db, doc, [boss.object_id])
    signing.sign(db, doc, boss.object_id, _png())
    pieces.scrap(db, staff, p, "Rost")
    return boss, p


def test_t12_what_took_two_to_scrap_takes_the_second_to_restore(db, staff):
    boss, p = _scrapped_by_two(db, staff)
    seen = route.view(db, p, staff)
    assert not seen.may_restore and boss.display_name in seen.restore_problem
    with pytest.raises(Conflict) as e:
        pieces.restore(db, staff, p, "Versehen")
    assert e.value.code == "restore"
    assert route.view(db, p, boss).may_restore
    pieces.restore(db, boss, p, "falsches Stück")
    assert pieces.seen(db, p).state == "free"
    # Der alte Auftrag ist verbraucht: noch einmal verschrotten braucht wieder die zweite Person.
    with pytest.raises(Conflict):
        pieces.scrap(db, staff, p, "Rost")
    assert route.view(db, p, staff).may_paper


def test_the_database_keeps_scrapped_final_except_for_restored(db, staff):
    p, = _found(db, staff, _article(db, staff))
    for kind, scrapped in (("restored", False), ("blocked", True)):
        if scrapped:
            pieces.scrap(db, staff, p, "Rost")
        with pytest.raises(DBAPIError):
            with db.begin_nested():
                db.add(PieceMark(piece_id=p.id, kind=kind, reason="x"))
                db.flush()
    with pytest.raises(DBAPIError):
        with db.begin_nested():
            db.add(PieceMove(piece_id=p.id, holder_object_id=staff.object_id))
            db.flush()


def test_a_restored_machine_is_in_the_books_again_across_a_closed_month(db, staff):
    """Verschrottet und festgeschrieben im Januar: der Februar bucht den Buchwert zurück – gebucht ist zusammen, was
    ohne den Vertipper gebucht wäre."""
    from tests.test_ausgaben import _home
    home = _home(db)
    press = _article(db, staff, "Presse", asset=True)
    p, twin = _found(db, staff, press, 2)
    for x in (p, twin):
        assets.enter(db, staff, x, {"asset_class": "machine", "day": date(2027, 1, 1), "value": "48000"})
    pieces.scrap(db, staff, p, "Ausschuss")
    assert assets.read(db, [p])[p.id].end is not None
    periods.close(db, staff, home, date(2027, 1, 31))

    def booked(x):
        rows = db.query(AssetBooking).filter_by(piece_id=x.id).all()
        return sum((r.depreciation for r in rows), D(0)), sum((r.retired for r in rows), D(0))
    assert booked(p)[1] > 0 and booked(twin)[1] == 0
    pieces.restore(db, staff, p, "falsche Maschine")
    assert assets.read(db, [p])[p.id].end is None
    periods.close(db, staff, home, date(2027, 2, 28))
    assert booked(p) == booked(twin) and booked(twin)[0] > 0


# ── 2. 18 von 20 ────────────────────────────────────────────────────────────────────────────────────

def _eighteen(db, staff):
    order, found, made = _new(db, staff, 20, good="customer", billing="at_end")
    ware = beleg.add_line(db, order.object_id, line(kind="goods", text="Konsole", quantity="20", price="80.00", unit="Stk"))
    beleg.set_ownership(db, order.object_id, "party")
    for p in made[:18]:
        _do(db, staff, order, p, 1, 2)
        finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
        finish.assign(db, staff, order, ware.id, p.object_id)
    return order, ware, made


def test_t7_a_position_never_bills_more_than_went_out_good(db, staff):
    order, ware, made = _eighteen(db, staff)
    assert beleg.view(db, order.object_id, staff)["lines"][0]["short"] is None      # zwei sind noch in Arbeit
    for p in made[18:]:
        pieces.scrap(db, staff, p, "Riss")
    voucher = beleg.voucher_of(db, order)
    said = finish.halt_problem(db, order, voucher)
    assert "zählt 20 Stk, zugeordnet sind 18 Stk" in said and "nachliefern" in said and "«Nur Geliefertes verrechnen»" in said
    assert invoices.issue_problem(db, order, voucher, DAY) == said
    assert beleg.view(db, order.object_id, staff)["lines"][0]["short"] == "18 Stk"


def test_delivering_the_rest_or_billing_the_delivered_lifts_the_halt(db, staff):
    order, ware, made = _eighteen(db, staff)
    with pytest.raises(Conflict) as e:                       # solange etwas in Arbeit ist, wird nichts gekürzt
        finish.bill_delivered(db, staff, order, ware.id, "zwei fehlen")
    assert "nicht abgeschlossen" in e.value.detail
    for p in made[18:]:
        pieces.scrap(db, staff, p, "Riss")
    extra, = _found(db, staff, articles.get(db, made[0].article_object_id))
    pieces.grip(db, staff, order, extra)
    _do(db, staff, order, extra, 1, 2)
    finish.finish(db, staff, order, extra.object_id, "customer", scanned=True)
    finish.assign(db, staff, order, ware.id, extra.object_id)
    voucher = beleg.voucher_of(db, order)
    assert "19 Stk" in finish.halt_problem(db, order, voucher)
    with pytest.raises(Invalid):
        finish.bill_delivered(db, staff, order, ware.id, " ")
    finish.bill_delivered(db, staff, order, ware.id, "eines hatte einen Riss")
    assert ware.quantity == 19 and finish.halt_problem(db, order, voucher) is None
    said = db.query(OrderDeviation).filter_by(order_id=order.id, kind="other").one().reason
    assert said == "Position 1: 19 Stk statt 20 Stk geliefert und verrechnet. eines hatte einen Riss"
    with pytest.raises(Conflict):
        finish.bill_delivered(db, staff, order, ware.id, "noch einmal")


def test_billing_the_delivered_also_works_after_the_acceptance(db, staff):
    order, _, made = _new(db, staff, 2, good="customer", billing="at_end")
    ware = beleg.add_line(db, order.object_id, line(kind="goods", text="Konsole", quantity="2", price="80.00", unit="Stk"))
    beleg.set_ownership(db, order.object_id, "party")
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    _do(db, staff, order, made[0], 1, 2)
    finish.finish(db, staff, order, made[0].object_id, "customer", scanned=True)
    finish.assign(db, staff, order, ware.id, made[0].object_id)
    pieces.scrap(db, staff, made[1], "Riss")
    voucher = beleg.voucher_of(db, order)
    assert "zählt 2 Stk" in invoices.issue_problem(db, order, voucher, DAY)
    finish.bill_delivered(db, staff, order, ware.id, "der Kunde nimmt eines")
    assert invoices.issue_problem(db, order, voucher, DAY) is None and offers.acceptance_of(db, voucher) is not None


def test_another_unit_or_no_piece_never_halts(db, staff):
    """Pauschal verkauft oder nichts zugeordnet: das ERP weiss es nicht und hält nicht an."""
    order, _, (p,) = _new(db, staff, 1, good="customer", billing="at_end")
    ware = beleg.add_line(db, order.object_id, line(kind="goods", text="Gewicht", quantity="12", price="8.00", unit="kg"))
    beleg.add_line(db, order.object_id, line(quantity="5"))
    _do(db, staff, order, p, 1, 2)
    finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    finish.assign(db, staff, order, ware.id, p.object_id)
    assert finish.halt_problem(db, order, beleg.voucher_of(db, order)) is None


# ── 3. Nacharbeit ───────────────────────────────────────────────────────────────────────────────────

def _with_material(db, staff):
    plate = _article(db, staff, "Blech")
    stock_, = _found(db, staff, plate, content="100")
    order = make_order(db, staff, content=_flow(checks=[SEAM], womit=[{"article": plate.object_id, "quantity": "4"}]))
    found = _article(db, staff)
    p, = orders.make(db, staff, order, found.object_id, 1)
    take = UseIn(use=0, pieces=[stock_.object_id], scanned=True)
    _do(db, staff, order, p, 1, good=False, used=[take])
    assert pieces.seen(db, stock_).rest == 96
    return order, p, stock_, take


def test_rework_takes_no_material_a_second_time(db, staff):
    order, p, plate, _ = _with_material(db, staff)
    plan = steps.view(db, staff, order).steps[0].uses[0]
    assert plan.line == "" and not plan.missing
    _do(db, staff, order, p, 1, good=True)
    assert pieces.seen(db, plate).rest == 96
    assert [u.quantity for u in uses.live(db, [order.id])[order.id]] == [4]


def test_rework_takes_only_what_is_added(db, staff):
    order, p, plate, take = _with_material(db, staff)
    with pytest.raises(Invalid) as e:
        _do(db, staff, order, p, 1, good=True, used=[take])
    assert e.value.field == "uses.0.quantity" and "schon verbaut" in e.value.detail
    with pytest.raises(Invalid) as e:                        # eine Menge ohne Stück: aus welchem?
        _do(db, staff, order, p, 1, good=True, used=[UseIn(use=0, quantity="1.5")])
    assert e.value.field == "uses.0.pieces"
    _do(db, staff, order, p, 1, good=True, used=[take.model_copy(update={"quantity": "1.5"})])
    assert pieces.seen(db, plate).rest == D("94.5")


def test_the_first_time_the_amount_stands_in_the_template(db, staff):
    plate = _article(db, staff, "Blech")
    src, = _found(db, staff, plate, content="100")
    order = make_order(db, staff, content=_flow(womit=[{"article": plate.object_id, "quantity": "4"}]))
    p, = orders.make(db, staff, order, _article(db, staff).object_id, 1)
    with pytest.raises(Invalid) as e:
        _do(db, staff, order, p, 1, used=[UseIn(use=0, pieces=[src.object_id], scanned=True, quantity="1")])
    assert e.value.field == "uses.0.quantity"
    with pytest.raises(Invalid):                             # und Material bleibt beim ersten Mal Pflicht
        _do(db, staff, order, p, 1)


# ── 4. 97 gut, 3 nicht ──────────────────────────────────────────────────────────────────────────────

def _lot(db, staff, check=STOP, **kw):
    found = _article(db, staff, "Bolzen", trace="lot")
    order = make_order(db, staff, content=_flow("existing", checks=[check], **kw))
    cert = _certificate(db, staff)
    box, = pieces.receive(db, staff, found, pieces.Incoming(origin="supplier", content="100", lot="L-7",
                                                            party=party(db, "Lieferant").object_id, certificate=cert.object_id))
    pieces.grip(db, staff, order, box)
    return order, found, box, cert


def _certificate(db, staff):
    doc, _ = documents.file(db, raw=b"%PDF-1.4 zeugnis", filename="z.pdf", mime="application/pdf", art="Zeugnis", name="3.1",
                            source="file", refs=[], actor=staff)
    return doc


def test_a_lot_in_a_running_order_splits_into_good_and_bad(db, staff):
    """100 geprüft, 3 nicht gut: 3 abteilen, am Rest berichtigen – 97 gehen weiter, 3 bleiben gesperrt."""
    order, found, box, cert = _lot(db, staff)
    _do(db, staff, order, box, 1, good=False)
    assert pieces.seen(db, box).state == "blocked"
    bad = pieces.split(db, staff, box, "3")
    assert (bad.lot, bad.party_object_id) == ("L-7", box.party_object_id)
    assert documents.field_document(db, bad.object_id, pieces.CERTIFICATE_FIELD).id == cert.id
    assert pieces.seen(db, bad).state == "blocked" and steps.load(db, order).prog.state[(bad.id, 1)] == "blocked"
    [answer] = [a for a in steps.load(db, order).answers if a.fact_id in steps.load(db, order).prog.passes[(box.id, 1)]]
    checking.correct(db, staff, order, answer.id, AnswerIn(point=0, values=[True]), "nur 3 waren schlecht, sie sind abgeteilt")
    assert pieces.seen(db, box).state == "in_order" and pieces.seen(db, bad).state == "blocked"
    _do(db, staff, order, box, 2)
    finish.finish(db, staff, order, box.object_id, "stock", scanned=True)
    finish.finish(db, staff, order, bad.object_id, "stay", scanned=True)
    assert _free(db, found) == 97 and _state(db, order) == "Abgeschlossen"


def test_split_before_the_check_judges_each_for_itself(db, staff):
    order, _, box, _ = _lot(db, staff, check=SEAM)
    bad = pieces.split(db, staff, box, "3")
    _do(db, staff, order, box, 1, good=True)
    _do(db, staff, order, bad, 1, good=False)
    state = steps.load(db, order).prog.state
    assert (state[(box.id, 1)], state[(bad.id, 1)]) == ("done", "rework")
    assert steps.load(db, order).prog.doers[(bad.id, 1)] == {staff.id}


def test_the_part_was_done_by_who_did_the_whole(db, staff):
    """Die zweite Prüfung am Teil macht nie, wer das Ganze machte – auch nicht über das Abteilen."""
    order, _, box, _ = _lot(db, staff, check={**SEAM, "by": "other"})
    _do(db, staff, order, box, 1)
    lea = new_person(db, "employee", first_name="Lea", last_name="Muster")
    lea.competences = ["Bauen"]
    part = pieces.split(db, lea, box, "3")
    got = steps.load(db, order)
    assert got.prog.state[(part.id, 1)] == "check" and got.prog.doers[(part.id, 1)] == {staff.id}
    with pytest.raises(Rejected):
        checking.second(db, staff, order, 1, part.object_id, [AnswerIn(point=0, values=[True])])
    checking.second(db, lea, order, 1, part.object_id, [AnswerIn(point=0, values=[True])])


def test_a_begun_part_is_not_let_go_either(db, staff):
    order, _, box, _ = _lot(db, staff)
    _do(db, staff, order, box, 1, good=True)
    part = pieces.split(db, staff, box, "3")
    with pytest.raises(Conflict):
        _loose(db, staff, order, part)


def test_ninety_seven_are_delivered_and_billed_as_ninety_seven(db, staff):
    order, _, box, _ = _lot(db, staff, good="customer", billing="at_end")
    ware = beleg.add_line(db, order.object_id, line(kind="goods", text="Bolzen", quantity="97", price="2.00", unit="Stk"))
    beleg.set_ownership(db, order.object_id, "party")
    _do(db, staff, order, box, 1, good=True)
    _do(db, staff, order, box, 2)
    part = pieces.split(db, staff, box, "3")
    pieces.scrap(db, staff, part, "krumm")
    finish.finish(db, staff, order, box.object_id, "customer", scanned=True)
    finish.assign(db, staff, order, ware.id, box.object_id)
    assert finish.halt_problem(db, order, beleg.voucher_of(db, order)) is None


def test_a_part_of_a_customers_piece_stays_his(db, staff):
    found, kunde = _article(db, staff, "Rohling"), party(db, "Kunde")
    order = make_order(db, staff, content=_flow("existing"), customer=kunde)
    box, = pieces.receive(db, staff, found, pieces.Incoming(origin="customer", content="10", party=kunde.object_id))
    pieces.grip(db, staff, order, box)
    part = pieces.split(db, staff, box, "2")
    assert not pieces.ours(db, [part])[part.id] and pieces.costs(db, [part])[part.id] is None
    pieces.let_go(db, staff, order, part)
    assert _free(db, found) == 0


def test_nothing_is_split_off_what_is_built_in_or_gone(db, staff):
    order, _, box, _ = _lot(db, staff)
    pieces.scrap(db, staff, box, "weg")
    with pytest.raises(Conflict):
        pieces.split(db, staff, box, "3")


# ── 2b. 0 von 20, und der Auftrag bleibt offen ──────────────────────────────────────────────────────

def _twenty(db, staff, **kw):
    order, found, made = _new(db, staff, 20, good="customer", billing="at_end")
    ware = beleg.add_line(db, order.object_id, line(kind="goods", text="Konsole", quantity="20", price="80.00", unit="Stk", **kw))
    beleg.set_ownership(db, order.object_id, "party")
    return order, found, ware, made


@pytest.mark.parametrize("how", ["scrap", "stay"])
def test_t7_nothing_delivered_is_never_billed(db, staff, how):
    """0 von 20: alle Ausschuss, oder alle gesperrt bei uns geblieben."""
    order, _, ware, made = _twenty(db, staff)
    for p in made:
        if how == "scrap":
            pieces.scrap(db, staff, p, "Riss")
        else:
            pieces.block(db, staff, p, "Riss")
            finish.finish(db, staff, order, p.object_id, "stay", scanned=True)
    voucher = beleg.voucher_of(db, order)
    said = invoices.issue_problem(db, order, voucher, DAY)
    assert "zählt 20 Stk, gut geliefert ist nichts" in said and "nachliefern" in said and "stornieren" in said
    assert beleg.view(db, order.object_id, staff)["lines"][0]["short"] is None      # keine Rechnung über 0
    with pytest.raises(Conflict):
        finish.bill_delivered(db, staff, order, ware.id, "nichts geliefert")
    assert _state(db, order) == "Läuft"


def _crane(db, staff, crane="1000.00", billing="at_end", before=None):
    """1 Kran und 2 Traversen, zugesagt; der Kran ist geliefert, die Traversen sind Ausschuss."""
    content = _flow(good="customer", billing=billing) if not before else {
        **_flow(good="customer", billing=billing), "deposit_percent": before}
    order, kran, bar = make_order(db, staff, content=content), _article(db, staff, "Kran"), _article(db, staff, "Traverse")
    goods = [beleg.add_line(db, order.object_id, line(kind="goods", text=t, quantity=q, price=p, unit="Stk", article=a.object_id))
             for t, q, p, a in (("Kran", "1", crane, kran), ("Traverse", "2", "500.00", bar))]
    beleg.set_ownership(db, order.object_id, "party")
    return order, kran, bar, goods


def _crane_gone(db, staff, order, kran, bar, goods):
    p, = orders.make(db, staff, order, kran.object_id, 1)
    for x in _found(db, staff, bar, 2):
        pieces.grip(db, staff, order, x)
        pieces.scrap(db, staff, x, "Riss")
    _do(db, staff, order, p, 1, 2)
    finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    finish.assign(db, staff, order, goods[0].id, p.object_id)


def test_a_position_that_falls_away_whole_is_dropped_while_the_rest_is_billed(db, staff):
    """1 Kran + 2 Traversen: die Traversen entfallen im Einvernehmen, verrechnet wird der Kran."""
    order, kran, bar, goods = _crane(db, staff)
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    _crane_gone(db, staff, order, kran, bar, goods)
    voucher = beleg.voucher_of(db, order)
    said = finish.halt_problem(db, order, voucher)
    assert "Position 2 zählt 2 Stk, gut geliefert ist nichts" in said and "«Nur Geliefertes verrechnen»" in said
    assert [ln["short"] for ln in beleg.view(db, order.object_id, staff)["lines"]] == [None, "0 Stk"]
    finish.bill_delivered(db, staff, order, goods[1].id, "die Kundschaft verzichtet")
    assert [ln.text for ln in beleg.lines_of(db, voucher)] == ["Kran"]
    said = db.query(OrderDeviation).filter_by(order_id=order.id, kind="other").one().reason
    assert said == "Position 2 «Traverse»: 0 Stk statt 2 Stk geliefert, sie fällt weg. die Kundschaft verzichtet"
    event, doc = invoices.release(db, staff, order.object_id, ServiceIn())
    assert _gross(db, event) == D("1081.00") and "Traverse" not in documents.raw_of(db, doc).decode()
    assert _state(db, order) == "Fertig, Zahlung offen"


def test_more_invoiced_before_than_is_left_halts_with_the_way(db, staff):
    """Angezahlt ist mehr als der Kran: nie eine Rechnung unter 0. Die Anzahlungsrechnung wird zuerst gutgeschrieben."""
    order, kran, bar, goods = _crane(db, staff, crane="300.00", billing="deposit", before=50)
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    voucher = beleg.voucher_of(db, order)
    deposit, paper = invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=50))
    paid = _gross(db, deposit)
    payments.record(db, staff, voucher, day=clock.today(), amount=paid, method="bank")
    _crane_gone(db, staff, order, kran, bar, goods)
    with pytest.raises(Conflict) as e:
        finish.bill_delivered(db, staff, order, goods[1].id, "die Kundschaft verzichtet")
    assert e.value.code == "invoiced" and f"{paper.object_id:09d}" in e.value.detail and "gutschreiben" in e.value.detail
    assert len(beleg.lines_of(db, voucher)) == 2 and not db.query(OrderDeviation).filter_by(order_id=order.id, kind="other").count()
    # Der Weg, den der Satz nennt, geht bis zur Rechnung – und das zu viel Bezahlte steht als Guthaben da.
    credits.release(db, staff, order.object_id, CreditIn(invoice=f"{paper.object_id:09d}", mode="whole", reason="Lieferung gekürzt"))
    finish.bill_delivered(db, staff, order, goods[1].id, "die Kundschaft verzichtet")
    again, _ = invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=50))      # T2 will eine; bezahlt ist sie
    event, _ = invoices.release(db, staff, order.object_id, ServiceIn())
    assert _gross(db, again) + _gross(db, event) == D("324.30")
    assert payments.balance_of(db, voucher).open == D("324.30") - paid


def _gross(db, event):
    return sum((ln.net + ln.tax for ln in db.query(MoneyLine).filter_by(money_event_id=event.id)), D(0))


def test_what_never_was_does_not_halt(db, staff):
    order, _, _, made = _twenty(db, staff)
    _loose(db, staff, order, *made, reason="falscher Artikel")
    assert finish.halt_problem(db, order, beleg.voucher_of(db, order)) is None


def test_a_second_position_without_pieces_is_not_taken_for_scrap(db, staff):
    """Geliefert ist alles, zwei waren Ausschuss und sind ersetzt; die Kiste steht ohne Stück auf dem Beleg."""
    order, found, made = _new(db, staff, 3, good="customer", billing="at_end")
    ware = beleg.add_line(db, order.object_id, line(kind="goods", text="Konsole", quantity="1", price="80.00", unit="Stk"))
    beleg.add_line(db, order.object_id, line(kind="goods", text="Kiste", quantity="1", price="20.00", unit="Stk"))
    beleg.set_ownership(db, order.object_id, "party")
    _do(db, staff, order, made[0], 1, 2)
    finish.finish(db, staff, order, made[0].object_id, "customer", scanned=True)
    finish.assign(db, staff, order, ware.id, made[0].object_id)
    for p in made[1:]:
        pieces.scrap(db, staff, p, "Riss")
    assert finish.halt_problem(db, order, beleg.voucher_of(db, order)) is None
    assert _state(db, order) == "Fertig, Rechnung offen"


def test_an_article_that_never_went_out_halts_beside_another_that_did(db, staff):
    order, found, made = _new(db, staff, 1, good="customer", billing="at_end")
    other = _article(db, staff, "Deckel")
    lid, = _found(db, staff, other)
    pieces.grip(db, staff, order, lid)
    a = beleg.add_line(db, order.object_id, line(kind="goods", text="Konsole", quantity="1", price="80.00", unit="Stk", article=found.object_id))
    beleg.add_line(db, order.object_id, line(kind="goods", text="Deckel", quantity="1", price="20.00", unit="Stk", article=other.object_id))
    beleg.set_ownership(db, order.object_id, "party")
    _do(db, staff, order, made[0], 1, 2)
    finish.finish(db, staff, order, made[0].object_id, "customer", scanned=True)
    finish.assign(db, staff, order, a.id, made[0].object_id)
    pieces.scrap(db, staff, lid, "Riss")
    assert finish.halt_problem(db, order, beleg.voucher_of(db, order)).startswith("Position 2 zählt 1 Stk, gut geliefert ist nichts")


def test_the_order_runs_on_until_the_gap_is_decided(db, staff):
    """EINE Lücke für Rechnung und Zustand: entschieden oder nachgeliefert ist er fertig."""
    order, ware, made = _eighteen(db, staff)
    for p in made[18:]:
        pieces.scrap(db, staff, p, "Riss")
    assert _state(db, order) == "Läuft" and not planning.closed(db, order)
    now = order_next.standing(db, order)
    assert now.stage == "invoice" and not now.ended            # die Aufgabe des Büros steht, er verstummt nicht
    finish.bill_delivered(db, staff, order, ware.id, "zwei hatten einen Riss")
    assert _state(db, order) == "Fertig, Rechnung offen" and planning.closed(db, order)


def test_a_free_order_with_a_gap_is_not_closed_either(db, staff):
    order, found, made = _new(db, staff, 2, good="customer", billing="at_end")
    ware = beleg.add_line(db, order.object_id, line(kind="goods", text="Muster", quantity="2", price="0", unit="Stk", zero_reason="muster"))
    beleg.set_ownership(db, order.object_id, "party")
    _do(db, staff, order, made[0], 1, 2)
    finish.finish(db, staff, order, made[0].object_id, "customer", scanned=True)
    finish.assign(db, staff, order, ware.id, made[0].object_id)
    pieces.scrap(db, staff, made[1], "Riss")
    assert _state(db, order) == "Läuft"
    finish.bill_delivered(db, staff, order, ware.id, "eines genügt")
    assert _state(db, order) == "Abgeschlossen"


def test_internal_work_with_scrap_ends_as_before(db, staff):
    order, _, (p, q) = _new(db, staff)
    _do(db, staff, order, p, 1, 2)
    finish.finish(db, staff, order, p.object_id, "stock", scanned=True)
    pieces.scrap(db, staff, q, "Riss")
    assert _state(db, order) == "Abgeschlossen"


def test_the_gap_costs_a_list_a_fixed_number_of_questions(db, staff):
    from tests.test_aufgaben_tempo import _count
    orders_ = []
    for _ in range(5):
        order, _, made = _new(db, staff, 2, good="customer", billing="at_end")
        ware = beleg.add_line(db, order.object_id, line(kind="goods", text="K", quantity="2", price="80.00", unit="Stk"))
        beleg.set_ownership(db, order.object_id, "party")
        _do(db, staff, order, made[0], 1, 2)
        finish.finish(db, staff, order, made[0].object_id, "customer", scanned=True)
        finish.assign(db, staff, order, ware.id, made[0].object_id)
        pieces.scrap(db, staff, made[1], "Riss")
        orders_.append(order)

    def asked(n):
        db.expire_all()
        with reading.once():
            assert all(finish.short_many(db, vouchers[:n]).values())
    vouchers = [beleg.voucher_of(db, o) for o in orders_]
    few, many = (_count(db, lambda n=n: asked(n)) for n in (2, 5))
    assert many - few == 3, (few, many)                      # nur die drei Belege selbst, neu geladen


# ── 6. Aus der Nachprüfung (31.12.2026) ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("named", [True, False], ids=["mit Artikel", "ohne Artikel"])
def test_the_office_decides_once_for_the_positions_without_article(db, staff, named):
    """Die Konsole ist Ausschuss und fällt weg: die Kiste, ohne Artikel und Stück, gilt danach nicht als ungeliefert, und
    verrechnet ist der Auftrag zu Ende – auch wenn sein einziges Stück danach doch gut war."""
    order, found, (p,) = _new(db, staff, 1, good="customer", billing="at_end")
    ware = beleg.add_line(db, order.object_id, line(kind="goods", text="Konsole", quantity="1", price="80.00", unit="Stk",
                                                    article=found.object_id if named else None))
    beleg.add_line(db, order.object_id, line(kind="goods", text="Kiste", quantity="1", price="20.00", unit="Stk"))
    beleg.add_line(db, order.object_id, line())
    beleg.set_ownership(db, order.object_id, "party")
    pieces.scrap(db, staff, p, "Riss")
    voucher = beleg.voucher_of(db, order)
    assert [ln["short"] for ln in beleg.view(db, order.object_id, staff)["lines"]] == ["0 Stk", "0 Stk", None]
    finish.bill_delivered(db, staff, order, ware.id, "die Kundschaft verzichtet")
    assert finish.halt_problem(db, order, voucher) is None and _state(db, order) == "Läuft"      # noch lässt sich eines greifen
    event, _ = invoices.release(db, staff, order.object_id, ServiceIn())
    assert _state(db, order) == "Fertig, Zahlung offen" and voice(db, order) == "zu Ende"
    pieces.restore(db, staff, p, "war doch gut")
    assert voice(db, order) == "zu Ende"
    payments.record(db, staff, voucher, day=clock.today(), amount=_gross(db, event), method="bank")
    assert _state(db, order) == "Abgeschlossen"


def test_only_a_billed_order_whose_piece_was_scrapped_ends_without_one(db, staff):
    """Gegenprobe: ohne Schlussrechnung, oder wenn nie ein Stück Ausschuss war, ist nichts zu Ende."""
    order, _, (p,) = _new(db, staff, 1, good="customer", billing="at_end")
    beleg.add_line(db, order.object_id, line())
    pieces.scrap(db, staff, p, "Riss")
    assert _state(db, order) == "Läuft" and voice(db, order) == {"pieces"}
    order = make_order(db, staff, content=_flow("existing", good="customer", billing="at_end"))
    beleg.add_line(db, order.object_id, line())
    invoices.release(db, staff, order.object_id, ServiceIn())
    assert _state(db, order) == "Läuft"


def test_a_sold_lot_is_not_split_in_its_repair(db, staff):
    """Verkauft und verrechnet: der Teil gehörte sonst dem Lieferanten, und der Verkauf kostete nachträglich weniger."""
    sale, _, box, _ = _lot(db, staff, good="customer", billing="at_end")
    ware = beleg.add_line(db, sale.object_id, line(kind="goods", text="Bolzen", quantity="100", price="2.00", unit="Stk"))
    beleg.set_ownership(db, sale.object_id, "party")
    _do(db, staff, sale, box, 1, good=True)
    _do(db, staff, sale, box, 2)
    finish.finish(db, staff, sale, box.object_id, "customer", scanned=True)
    finish.assign(db, staff, sale, ware.id, box.object_id)
    invoices.release(db, staff, sale.object_id, ServiceIn())
    repair = make_order(db, staff, content=_flow("existing", good="customer"))
    pieces.grip(db, staff, repair, box)
    assert not pieces.may_split(pieces.seen(db, box))
    with pytest.raises(Conflict) as e:
        pieces.split(db, staff, box, "3")
    assert "gehört nicht mehr uns" in e.value.detail and pieces.left_whole(db, [box])[box.id] == 100


def test_t12_taking_everything_back_never_makes_it_never_was(db, staff):
    _checker(db, staff)
    order, p, _, _ = _with_material(db, staff)
    for f in sorted(steps.load(db, order).facts, key=lambda f: -f.id):
        steps.undo(db, staff, order, f.id, "vertippt")
    [row] = route.order_pieces(order.object_id, db, staff)
    assert not row.may_let_go and not row.never_was
    with pytest.raises(Conflict) as e:
        _loose(db, staff, order, p, reason="gab es nie")
    assert "schon etwas erledigt" in e.value.detail and pieces.seen(db, p).state == "in_order"


def test_checked_alone_is_said_only_of_who_did_the_work(db, staff):
    """Lea prüft als zweite Person und berichtigt sich: am abgeteilten Teil steht darum nicht «allein geprüft»."""
    order, _, box, _ = _lot(db, staff, check={**SEAM, "by": "other"})
    _do(db, staff, order, box, 1)
    lea = new_person(db, "employee", first_name="Lea", last_name="Muster")
    lea.competences = ["Bauen"]
    [a] = checking.second(db, lea, order, 1, box.object_id, [AnswerIn(point=0, values=[True])])
    checking.correct(db, lea, order, a.id, AnswerIn(point=0, values=[True]), "Foto ergänzt")
    pieces.split(db, staff, box, "3")
    assert [x.alone for x in steps.view(db, staff, order).answers] == [False] * 3
    # Gegenprobe: wer es machte, prüft allein – am Ganzen und am Teil danach.
    order, _, box, _ = _lot(db, staff, check={**SEAM, "by": "other"})
    _do(db, staff, order, box, 1)
    checking.second(db, staff, order, 1, box.object_id, [AnswerIn(point=0, values=[True])], "niemand sonst da")
    pieces.split(db, staff, box, "3")
    assert [x.alone for x in steps.view(db, staff, order).answers] == [True] * 2


@pytest.mark.parametrize("blocked", [False, True])
def test_restored_after_the_invoice_it_never_goes_out_with_the_billed_order(db, staff, blocked):
    order, ware, made = _eighteen(db, staff)
    p = made[19]
    _do(db, staff, order, p, 1)
    if blocked:
        pieces.block(db, staff, p, "Riss")
    for x in made[18:]:
        pieces.scrap(db, staff, x, "Riss")
    finish.bill_delivered(db, staff, order, ware.id, "zwei Riss")
    invoices.release(db, staff, order.object_id, ServiceIn())
    before = _state(db, order)
    pieces.restore(db, staff, p, "doch gut")
    seen = pieces.seen(db, p)
    assert _state(db, order) == before and seen.state == "blocked" and seen.order is None
    assert "Riss" in pieces.mark_reason(db, p) if blocked else "Schlussrechnung" in pieces.mark_reason(db, p)
    with pytest.raises(Rejected):
        finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    # Weiter geht es mit einem eigenen Auftrag, der die Sperre mit Grund aufhebt.
    pieces.grip(db, staff, make_order(db, staff, content=_flow("existing")), p, "fertig bauen")
    assert pieces.seen(db, p).state == "in_order"


def _lot_with_material(db, staff):
    """Eine Kiste mit 100 im Auftrag, dessen erster Schritt 4 Bleche nimmt."""
    plate = _article(db, staff, "Blech")
    src, = _found(db, staff, plate, content="100")
    order = make_order(db, staff, content=_flow("existing", checks=[SEAM], womit=[{"article": plate.object_id, "quantity": "4"}]))
    box, = _found(db, staff, _article(db, staff, "Rohling"), content="100")
    pieces.grip(db, staff, order, box)
    return order, box, src, UseIn(use=0, pieces=[src.object_id], scanned=True)


def _undo(db, staff, order, p):
    """Alle «erledigt» dieses Stücks zurück, das jüngste zuerst."""
    for f in sorted((f for f in steps.load(db, order).facts if f.piece_id == p.id and f.kind == "done"), key=lambda f: -f.id):
        steps.undo(db, staff, order, f.id, "vertippt")


@pytest.mark.parametrize("scrapped", [False, True], ids=["", "das Ganze ist Ausschuss"])
def test_the_material_of_a_split_piece_is_never_taken_twice(db, staff, scrapped):
    order, p, plate, take = _lot_with_material(db, staff)
    _do(db, staff, order, p, 1, good=False, used=[take])
    _do(db, staff, order, p, 1, good=True)
    part = pieces.split(db, staff, p, "3")
    if scrapped:
        pieces.scrap(db, staff, p, "Riss")
    with pytest.raises(Conflict) as e:                       # die Nacharbeit geht zurück, das erste Mal nicht
        _undo(db, staff, order, part)
    assert "Material" in e.value.detail and pieces.seen(db, plate).rest == 96
    if not scrapped:
        with pytest.raises(Conflict):
            _undo(db, staff, order, p)
    first = {x.id: min(f.id for f in steps.load(db, order).facts if f.piece_id == x.id and f.kind == "done") for x in (p, part)}
    shown = {f.id: f.may_undo for f in steps.view(db, staff, order).facts}
    assert [shown[i] for i in first.values()] == [False, False]


def test_split_before_the_material_each_takes_and_returns_its_own(db, staff):
    order, p, src, take = _lot_with_material(db, staff)
    part = pieces.split(db, staff, p, "3")
    for x in (p, part):
        _do(db, staff, order, x, 1, good=True, used=[take])
    assert pieces.seen(db, src).rest == 92
    for x in (p, part):
        _undo(db, staff, order, x)
    assert pieces.seen(db, src).rest == 100


def test_only_what_there_is_more_than_one_of_is_split(db, staff):
    order, _, (p, _) = _new(db, staff)
    assert not pieces.may_split(pieces.seen(db, p))
    with pytest.raises(Conflict) as e:
        pieces.split(db, staff, p, "0.5")
    assert "nur eines" in e.value.detail
    order, _, box, _ = _lot(db, staff)
    pieces.split(db, staff, box, "99")
    assert not pieces.may_split(pieces.seen(db, box))


def test_a_part_let_go_is_free_and_never_goes_back_into_the_whole(db, staff):
    """Geteilt wird nie, was hier entstand (Inhalt 1): so gab es weder einen Teil noch ein geteiltes Ganzes «nie»."""
    order, found, box, _ = _lot(db, staff)
    part = pieces.split(db, staff, box, "3")
    assert not any(r.never_was for r in route.order_pieces(order.object_id, db, staff))
    _loose(db, staff, order, part, reason="weg")
    assert pieces.seen(db, part).state == "free" and pieces.left_whole(db, [box])[box.id] == 97


def test_a_prepaid_order_with_money_left_reminds_to_pay_back(db, staff):
    """100 % voraus, 1 von 2 geliefert, gutgeschrieben: am Auftrag steht die Aufgabe «Zu viel bezahlt klären»."""
    order = make_order(db, staff, content={**_flow(good="customer", billing="deposit"), "deposit_percent": 100})
    found = _article(db, staff)
    ware = beleg.add_line(db, order.object_id, line(kind="goods", text="K", quantity="2", price="100.00", unit="Stk"))
    beleg.set_ownership(db, order.object_id, "party")
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    voucher = beleg.voucher_of(db, order)
    event, paper = invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=100))
    payments.record(db, staff, voucher, day=clock.today(), amount=_gross(db, event), method="bank")
    made = orders.make(db, staff, order, found.object_id, 2)
    _do(db, staff, order, made[0], 1, 2)
    finish.finish(db, staff, order, made[0].object_id, "customer", scanned=True)
    finish.assign(db, staff, order, ware.id, made[0].object_id)
    pieces.scrap(db, staff, made[1], "Riss")
    credits.release(db, staff, order.object_id, CreditIn(invoice=f"{paper.object_id:09d}", mode="whole", reason="gekürzt"))
    finish.bill_delivered(db, staff, order, ware.id, "eines entfällt")
    invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=100))
    invoices.release(db, staff, order.object_id, ServiceIn())
    assert payments.balance_of(db, voucher).open == D("-108.10")
    assert [t.key for t in payments._refund_tasks(db) if t.object_id == order.object_id] == [f"money-refund:{voucher.id}"]
