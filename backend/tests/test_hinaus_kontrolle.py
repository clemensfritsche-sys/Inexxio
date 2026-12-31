"""►►► **Eine Kontrolle, bevor etwas hinausgeht** (U131, T5, T6, T10) – jeder Ausgang fragt ``services/going_out``. ◄◄◄

Die Bug-Form: nur der Schluss sah auf Sperre und Fassung, und nur am Stück selbst. Ein freies Stück ging mit «Umlagern»
gesperrt zum Kunden, ein gesperrtes Teil im Gerät ging mit, und Tragendes ohne gute Prüfung ging still."""

from __future__ import annotations

import pytest

from app.domain import gates
from app.domain.errors import Conflict, Invalid
from app.models import OrderDeviation, PieceMove
from app.routers import pieces as route
from app.schemas.step import AnswerIn, UseIn
from app.services import articles, finish, going_out, orders, pieces, steps
from tests.factories import party
from tests.test_geld import make_order
from tests.test_linie_stueck import SEAM, _article, _certificate, _do, _flow, _today, db, staff  # noqa: F401

SAFE = {"safety": True}


def _found(db, staff, article, **kw):  # noqa: F811
    return pieces.receive(db, staff, article, pieces.Incoming(origin="found", reason="Bestand", **kw))[0]


def _safe(db, staff, name="Traverse"):  # noqa: F811
    return _found(db, staff, _article(db, staff, name, **SAFE))


def _customer(db, staff):  # noqa: F811
    who = party(db, "Kunde")
    make_order(db, staff, customer=who)
    return who


def _through(db, staff, *, checks=(), good=None, article=None, womit=(), used=None, n=1):  # noqa: F811
    """Ein Auftrag zum Kunden mit einem neuen Stück, jeder Schritt erledigt."""
    order = make_order(db, staff, content=_flow(good="customer", checks=checks, womit=womit, n=n))
    p, = orders.make(db, staff, order, (article or _article(db, staff, "Traverse", **SAFE)).object_id, 1)
    steps.done(db, staff, order, 1, p.object_id, scanned=True, used=used,
               answers=[AnswerIn(point=0, values=[good])] if good is not None else None)
    for k in range(2, n + 1):
        _do(db, staff, order, p, k)
    return order, p


def _out(db, staff, order, p, **kw):  # noqa: F811
    return finish.finish(db, staff, order, p.object_id, "customer", scanned=True, **kw)


def _unit(db, staff, order):  # noqa: F811
    return finish.view(db, staff, order).units[0]


def _built(db, staff, part, **kw):  # noqa: F811
    """Ein Gerät, in dem ``part`` steckt – sein Auftrag und es selbst."""
    return _through(db, staff, article=kw.pop("article", None) or _article(db, staff, "Gerät"), womit=[{"article": part.article_object_id, "quantity": "1"}],
                    used=[UseIn(use=0, pieces=[part.object_id], scanned=True)], **kw)


# ── Der Schluss ─────────────────────────────────────────────────────────────────────────────────────

def test_the_finish_asks_for_a_reason_without_a_good_check(db, staff):  # noqa: F811
    order, p = _through(db, staff)
    with pytest.raises(Invalid) as e:
        _out(db, staff, order, p, reason="Etikette fehlt")          # der Grund ohne Scan ist kein Grund ohne Prüfung
    assert e.value.field == "risk"
    assert _unit(db, staff, order).risk and _unit(db, staff, order).risk in e.value.detail


def test_a_blocked_part_inside_never_goes(db, staff):  # noqa: F811
    part = _found(db, staff, _article(db, staff, "Bolzen"), content="10")
    order, p = _built(db, staff, part)
    pieces.block(db, staff, part, "Riss im Los")
    with pytest.raises(Conflict) as e:
        _out(db, staff, order, p)
    assert e.value.code == "gate_T5" and str(part.object_id) in e.value.detail.replace("'", "").replace(" ", "")
    assert _unit(db, staff, order).problem == e.value.detail
    with gates.off("T5"):
        assert _out(db, staff, order, p).outcome == "good"


def test_deep_inside_is_inside_too(db, staff):  # noqa: F811
    part = _found(db, staff, _article(db, staff, "Bolzen"))
    first = make_order(db, staff, content=_flow(good="stock", womit=[{"article": part.article_object_id, "quantity": "1"}], n=1))
    group, = orders.make(db, staff, first, _article(db, staff, "Baugruppe").object_id, 1)
    steps.done(db, staff, first, 1, group.object_id, scanned=True, used=[UseIn(use=0, pieces=[part.object_id], scanned=True)])
    finish.finish(db, staff, first, group.object_id, "stock", scanned=True)
    order, p = _built(db, staff, group)
    pieces.block(db, staff, part, "Riss")
    assert going_out.look(db, [p])[p.id].never
    pieces.unblock(db, staff, part, "Doch gut")
    assert not going_out.look(db, [p])[p.id].never


def test_the_reason_stands_at_the_order_and_at_the_piece(db, staff):  # noqa: F811
    order, p = _through(db, staff)
    _out(db, staff, order, p, risk="Der Kunde prüft selbst")
    dev = db.query(OrderDeviation).filter(OrderDeviation.order_id == order.id).one()
    assert (dev.kind, dev.piece_id, dev.created_by) == ("other", p.id, staff.id)
    [seen] = steps.view(db, staff, order).deviations
    assert (seen.unchecked, seen.reason) == (True, "Der Kunde prüft selbst")
    shown = route.view(db, p, staff).unchecked
    assert shown.startswith("Der Kunde prüft selbst | Rita Beispiel | ")


def test_a_good_check_or_a_certificate_asks_nothing(db, staff):  # noqa: F811
    order, p = _through(db, staff, checks=[SEAM], good=True, n=2)      # Schritt 2 (Verpacken) kommt nach der Prüfung
    assert _unit(db, staff, order).risk is None
    _out(db, staff, order, p, risk="Unnötig")                          # ein Grund, wo keiner nötig ist, steht nirgends
    assert db.query(OrderDeviation).filter(OrderDeviation.order_id == order.id).count() == 0
    who, found = _customer(db, staff), _article(db, staff, "Schäkel", trace="lot", **SAFE)
    box, = pieces.receive(db, staff, found, pieces.Incoming(origin="supplier", content="100", lot="L", party=party(db, "L").object_id,
                                                            certificate=_certificate(db, staff).object_id))
    pieces.move_by_hand(db, staff, pieces.split(db, staff, box, "3"), who.object_id)


def test_a_check_before_the_last_work_does_not_count(db, staff):  # noqa: F811
    order, p = _through(db, staff, checks=[SEAM], good=True)
    _out(db, staff, order, p)
    from app.services import sites
    pieces.move_by_hand(db, staff, p, sites.find_operator(db).object_id)
    repair = make_order(db, staff, content=_flow("existing", good="customer", n=1))
    pieces.grip(db, staff, repair, p)
    _do(db, staff, repair, p, 1)
    assert "danach wurde daran gearbeitet" in _unit(db, staff, repair).risk


def test_a_corrected_check_does_not_count(db, staff):  # noqa: F811
    from app.services import checking
    order, p = _through(db, staff, checks=[SEAM], good=True)
    assert going_out.look(db, [p])[p.id].ask is None
    row = steps.load(db, order).answers[0]
    checking.correct(db, staff, order, row.id, AnswerIn(point=0, values=[False]), "Vertippt")
    assert going_out.look(db, [p])[p.id].ask


def test_a_part_of_a_checked_lot_is_checked(db, staff):  # noqa: F811
    order = make_order(db, staff, content=_flow(good="stock", checks=[SEAM], n=1))
    found = _article(db, staff, "Bolzen", **SAFE)
    box = _found(db, staff, found, content="100")
    order = make_order(db, staff, content=_flow("existing", good="stock", checks=[SEAM], n=1))
    pieces.grip(db, staff, order, box)
    _do(db, staff, order, box, 1, good=True)
    finish.finish(db, staff, order, box.object_id, "stock", scanned=True)
    part = pieces.split(db, staff, box, "3")
    assert going_out.look(db, [box, part])[part.id].ask is None


def test_an_unchecked_part_in_the_machine_of_a_customer_asks_at_the_finish(db, staff):  # noqa: F811
    part = _safe(db, staff, "Haken")
    order = make_order(db, staff, content=_flow("existing", good="customer", womit=[{"article": part.article_object_id, "quantity": "1"}], n=1))
    crane, = pieces.receive(db, staff, _article(db, staff, "Kran"), pieces.Incoming(origin="customer", party=order.party_object_id))
    pieces.grip(db, staff, order, crane)
    assert _unit(db, staff, order).risk is None
    steps.done(db, staff, order, 1, crane.object_id, scanned=True, used=[UseIn(use=0, pieces=[part.object_id], scanned=True)])
    assert "Haken" not in _unit(db, staff, order).risk and "Darin steckt" in _unit(db, staff, order).risk
    _out(db, staff, order, crane, risk="Haken kommt geprüft vom Kunden")


def test_a_reason_is_asked_once_until_the_next_work(db, staff):  # noqa: F811
    order, p = _through(db, staff)
    pieces.move_by_hand(db, staff, p, order.party_object_id, reason="Prüft der Kunde")
    assert _unit(db, staff, order).risk is None
    _out(db, staff, order, p)
    assert db.query(OrderDeviation).filter(OrderDeviation.order_id == order.id).count() == 1


def test_the_number_of_queries_does_not_grow_with_the_pieces(db, staff):  # noqa: F811
    from sqlalchemy import event
    found, counts, conn = _article(db, staff, "Traverse", **SAFE), [], db.connection()
    for n in (1, 6):
        rows = pieces.receive(db, staff, found, pieces.Incoming(origin="found", reason="Bestand", count=n))
        event.listen(conn, "before_cursor_execute", spy := lambda *a: counts.append(n))
        try:
            going_out.look(db, rows)
        finally:
            event.remove(conn, "before_cursor_execute", spy)
    assert counts.count(1) == counts.count(6)


# ── Umlagern ────────────────────────────────────────────────────────────────────────────────────────

def test_a_free_blocked_piece_never_moves_to_a_customer(db, staff):  # noqa: F811
    p, who = _found(db, staff, _article(db, staff)), _customer(db, staff)
    pieces.block(db, staff, p, "Riss")
    for why in (None, "Er will es trotzdem"):
        with pytest.raises(Conflict) as e:
            pieces.move_by_hand(db, staff, p, who.object_id, reason=why)
        assert e.value.code == "gate_T5"
    with gates.off("T5"):                                             # die Gegenprobe
        pieces.move_by_hand(db, staff, p, who.object_id)


def test_a_free_safety_piece_moves_to_a_customer_only_with_a_reason(db, staff):  # noqa: F811
    p, who = _safe(db, staff), _customer(db, staff)
    with pytest.raises(Invalid) as e:
        pieces.move_by_hand(db, staff, p, who.company_object_id)
    assert e.value.field == "reason" and "sicherheitsrelevant" in e.value.detail
    pieces.move_by_hand(db, staff, p, who.company_object_id, reason="Der Kunde prüft selbst")
    row = db.query(PieceMove).filter(PieceMove.piece_id == p.id).order_by(PieceMove.id.desc()).first()
    assert (row.reason, row.created_by) == ("Ohne gute Prüfung hinaus: Der Kunde prüft selbst", staff.id)
    assert "Der Kunde prüft selbst" in route.view(db, p, staff).unchecked
    pieces.move_by_hand(db, staff, p, who.object_id)                   # schon bei ihm: es geht nichts mehr hinaus


def test_to_a_supplier_all_goes_to_a_stranger_with_a_reason(db, staff):  # noqa: F811
    from app.services import sites
    p, sup, stranger = _safe(db, staff), party(db, "Verzinker"), party(db, "Prüfer")
    pieces.receive(db, staff, _article(db, staff, "Blech"), pieces.Incoming(origin="supplier", party=sup.object_id))
    pieces.block(db, staff, p, "Riss")
    pieces.move_by_hand(db, staff, p, sup.object_id)
    pieces.move_by_hand(db, staff, p, sites.find_operator(db).object_id)
    with pytest.raises(Invalid) as e:
        pieces.move_by_hand(db, staff, p, stranger.object_id)
    assert e.value.field == "reason" and "gesperrt" in e.value.detail
    pieces.move_by_hand(db, staff, p, stranger.object_id, reason="Zur Rissprüfung")


def test_his_own_piece_always_goes_back(db, staff):  # noqa: F811
    who = _customer(db, staff)
    p, = pieces.receive(db, staff, _article(db, staff, "Traverse", **SAFE), pieces.Incoming(origin="customer", party=who.object_id))
    pieces.block(db, staff, p, "Riss")
    pieces.move_by_hand(db, staff, p, who.object_id)


def test_a_blocked_version_never_moves_to_a_customer(db, staff):  # noqa: F811
    from app.domain import article as art
    from tests.test_linie_stueck import PART
    found, who = _article(db, staff), _customer(db, staff)
    p = _found(db, staff, found)
    articles.release(db, staff, found, {**PART, "spec": ["S460"]}, "Riss im Blech", None, art.Change("yes", "blocked"))
    with pytest.raises(Conflict) as e:
        pieces.move_by_hand(db, staff, p, who.object_id, reason="egal")
    assert e.value.code == "gate_T10"


# ── Einbau beim Kunden, ohne Stück im Auftrag ───────────────────────────────────────────────────────

def test_a_safety_part_used_at_the_customer_asks(db, staff):  # noqa: F811
    part = _safe(db, staff, "Schäkel")
    order = make_order(db, staff, content=_flow("none", womit=[{"article": part.article_object_id, "quantity": "1"}], n=1))
    with pytest.raises(Invalid) as e:
        steps.done(db, staff, order, 1, None, scanned=False, used=[UseIn(use=0, pieces=[part.object_id], scanned=True)])
    assert e.value.field == "risk"
    steps.done(db, staff, order, 1, None, scanned=False, risk="Der Kunde prüft den Kran danach",
               used=[UseIn(use=0, pieces=[part.object_id], scanned=True)])
    dev = db.query(OrderDeviation).filter(OrderDeviation.order_id == order.id).one()
    assert dev.piece_id == part.id and dev.reason.endswith("Der Kunde prüft den Kran danach")
