"""►►► **Eine Kontrolle, bevor etwas hinausgeht** (U131, T5, T6, T10) – jeder Ausgang fragt ``services/going_out``. ◄◄◄

Hinaus ist jeder Halter ausserhalb unserer Gesellschaften, wer immer er ist. Die Bug-Form: nur der Schluss sah auf Sperre und Fassung, und nur am Stück selbst. Ein freies Stück ging mit «Umlagern»
gesperrt zum Kunden, ein gesperrtes Teil im Gerät ging mit, und Tragendes ohne gute Prüfung ging still."""

from __future__ import annotations

import pytest

from app.domain import gates
from app.domain.errors import Conflict, Invalid
from app.models import OrderDeviation, PieceMove, UserProfile
from app.routers import pieces as route
from app.schemas.step import AnswerIn, UseIn
from app.services import articles, finish, going_out, orders, pieces, steps
from tests.factories import party
from tests.test_geld import make_order
from tests.test_linie_stueck import SEAM, _article, _certificate, _do, _flow, _today, db, staff  # noqa: F401

SAFE = {"safety": True}
WHY = ("Hinaus mit Grund: Der Kunde prüft selbst. Dagegen sprach: Es ist sicherheitsrelevant, und es fehlen eine gute Prüfung "
       "und ein Zeugnis.")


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


def _asks(db, staff, p, to):  # noqa: F811
    """Umlagern verlangt einen Grund – sein Satz."""
    with pytest.raises(Invalid) as e:
        pieces.move_by_hand(db, staff, p, to)
    assert e.value.field == "reason"
    return e.value.detail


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
    assert going_out.look(db, [p], None)[p.id].never
    pieces.unblock(db, staff, part, "Doch gut")
    assert not going_out.look(db, [p], None)[p.id].never


def test_the_reason_stands_at_the_order_and_at_the_piece(db, staff):  # noqa: F811
    order, p = _through(db, staff)
    _out(db, staff, order, p, risk="Der Kunde prüft selbst")
    dev = db.query(OrderDeviation).filter(OrderDeviation.order_id == order.id).one()
    assert (dev.kind, dev.piece_id, dev.created_by) == ("other", p.id, staff.id)
    [seen] = steps.view(db, staff, order).deviations
    assert seen.unchecked and "Hinaus mit Grund: " + (seen.reason or "") == WHY
    shown = route.view(db, p, staff).unchecked
    assert shown.startswith("Der Kunde prüft selbst. Dagegen sprach: ") and " | Rita Beispiel | " in shown


def test_a_good_check_or_a_certificate_asks_nothing(db, staff):  # noqa: F811
    order, p = _through(db, staff, checks=[SEAM], good=True)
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
    assert "Danach wurde daran gearbeitet" in _unit(db, staff, repair).risk


def test_a_corrected_check_does_not_count(db, staff):  # noqa: F811
    from app.services import checking
    order, p = _through(db, staff, checks=[SEAM], good=True)
    assert going_out.look(db, [p], None)[p.id].ask is None
    row = steps.load(db, order).answers[0]
    checking.correct(db, staff, order, row.id, AnswerIn(point=0, values=[False]), "Vertippt")
    assert going_out.look(db, [p], None)[p.id].ask


def test_a_part_of_a_checked_lot_is_checked(db, staff):  # noqa: F811
    order = make_order(db, staff, content=_flow(good="stock", checks=[SEAM], n=1))
    found = _article(db, staff, "Bolzen", **SAFE)
    box = _found(db, staff, found, content="100")
    order = make_order(db, staff, content=_flow("existing", good="stock", checks=[SEAM], n=1))
    pieces.grip(db, staff, order, box)
    _do(db, staff, order, box, 1, good=True)
    finish.finish(db, staff, order, box.object_id, "stock", scanned=True)
    part = pieces.split(db, staff, box, "3")
    assert going_out.look(db, [box, part], None)[part.id].ask is None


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
            going_out.look(db, rows, None)
        finally:
            event.remove(conn, "before_cursor_execute", spy)
    assert counts.count(1) == counts.count(6)


# ── Umlagern ────────────────────────────────────────────────────────────────────────────────────────

def test_a_free_safety_piece_moves_to_a_customer_only_with_a_reason(db, staff):  # noqa: F811
    p, who = _safe(db, staff), _customer(db, staff)
    with pytest.raises(Invalid) as e:
        pieces.move_by_hand(db, staff, p, who.company_object_id)
    assert e.value.field == "reason" and "sicherheitsrelevant" in e.value.detail
    pieces.move_by_hand(db, staff, p, who.company_object_id, reason="Der Kunde prüft selbst")
    row = db.query(PieceMove).filter(PieceMove.piece_id == p.id).order_by(PieceMove.id.desc()).first()
    assert (row.reason, row.created_by) == (WHY, staff.id)
    assert "Der Kunde prüft selbst" in route.view(db, p, staff).unchecked
    pieces.move_by_hand(db, staff, p, who.object_id)                   # schon bei ihm: es geht nichts mehr hinaus


def test_his_own_piece_always_goes_back(db, staff):  # noqa: F811
    who = _customer(db, staff)
    p, = pieces.receive(db, staff, _article(db, staff, "Traverse", **SAFE), pieces.Incoming(origin="customer", party=who.object_id))
    pieces.block(db, staff, p, "Riss")
    pieces.move_by_hand(db, staff, p, who.object_id)


def test_blocked_goes_out_only_with_a_reason_whoever_it_is(db, staff):  # noqa: F811
    """Kunde, Lieferant, Prüfstelle: eine Regel. Die Sperre bleibt am Stück."""
    sup = party(db, "Verzinker")
    pieces.receive(db, staff, _article(db, staff, "Blech"), pieces.Incoming(origin="supplier", party=sup.object_id))
    for who in (_customer(db, staff), sup, party(db, "Prüfer")):
        p = _found(db, staff, _article(db, staff))
        pieces.block(db, staff, p, "Riss")
        assert "gesperrt" in _asks(db, staff, p, who.object_id)
        pieces.move_by_hand(db, staff, p, who.object_id, reason="Zur Rissprüfung")
        assert pieces.seen(db, p).facts.mark == "blocked"
        assert route.view(db, p, staff).unchecked.startswith("Zur Rissprüfung. Dagegen sprach: Das Stück ")


def test_blocked_never_goes_to_whom_it_belongs_by_order(db, staff):  # noqa: F811
    """An die Partei des laufenden Auftrags: nie, auch mit Grund. An alle anderen: mit Grund."""
    order, p = _through(db, staff, article=_article(db, staff))
    pieces.block(db, staff, p, "Riss")
    firm = party(db, "Prüfer")
    for why in (None, "Er will es trotzdem"):
        with pytest.raises(Conflict) as e:
            pieces.move_by_hand(db, staff, p, order.party_object_id, reason=why)
        assert e.value.code == "gate_T5"
    with gates.off("T5"):                                             # die Gegenprobe
        assert going_out.by_hand(db, p, order.party_object_id)[1].never is None
    pieces.move_by_hand(db, staff, p, firm.object_id, reason="Zur Rissprüfung")


def _sold(db, staff, article):  # noqa: F811
    """Verkauft, geliefert, auf der Position – und zur Reparatur wieder bei uns."""
    from app.services import money as beleg
    from app.services import sites
    from tests.test_geld import line
    order = make_order(db, staff, content=_flow(good="customer", billing="at_end", n=1))
    p, = orders.make(db, staff, order, article.object_id, 1)
    _do(db, staff, order, p, 1)
    _out(db, staff, order, p)
    ware = beleg.add_line(db, order.object_id, line(kind="goods", text="Konsole", quantity="1", price="80.00"))
    beleg.set_ownership(db, order.object_id, "party")
    finish.assign(db, staff, order, ware.id, p.object_id)
    pieces.move_by_hand(db, staff, p, sites.find_operator(db).object_id)
    who = db.query(UserProfile).filter(UserProfile.object_id == order.party_object_id).one()
    repair = make_order(db, staff, content=_flow("existing", good="customer", n=1), customer=who)
    pieces.grip(db, staff, repair, p)
    return repair, p


def test_the_sold_device_goes_back_blocked_with_a_reason(db, staff):  # noqa: F811
    """Irreparabel: Es gehört dem Käufer – am Schluss und beim Umlagern mit Grund. Bug-Form: nie."""
    for by_hand in (True, False):
        repair, p = _sold(db, staff, _article(db, staff))
        pieces.block(db, staff, p, "Irreparabel")
        unit = _unit(db, staff, repair)
        assert unit.targets == ["stay", "back"] and "ist gesperrt" in unit.risk
        if by_hand:
            assert "ist gesperrt" in _asks(db, staff, p, repair.party_object_id)
            pieces.move_by_hand(db, staff, p, repair.party_object_id, reason="Er will es zurück")
            continue
        with pytest.raises(Invalid) as e:
            finish.finish(db, staff, repair, p.object_id, "back", scanned=True)
        assert e.value.field == "risk"
        finish.finish(db, staff, repair, p.object_id, "back", scanned=True, risk="Er will es zurück")
        assert pieces.seen(db, p).holder == repair.party_object_id and pieces.seen(db, p).facts.mark == "blocked"


def test_the_sold_device_of_a_blocked_version_goes_back_with_a_reason(db, staff):  # noqa: F811
    from app.domain import article as art
    from tests.test_linie_stueck import PART
    found = _article(db, staff)
    repair, p = _sold(db, staff, found)
    fresh, q = _through(db, staff, article=found)
    articles.release(db, staff, found, {**PART, "spec": ["S460"]}, "Riss im Blech", None, art.Change("yes", "blocked"))
    _do(db, staff, repair, p, 1)
    unit = _unit(db, staff, repair)
    assert unit.problem is None and "gesperrten Fassung" in unit.risk
    with pytest.raises(Invalid) as e:
        _out(db, staff, repair, p)
    assert e.value.field == "risk"
    _out(db, staff, repair, p, risk="Er weiss es")
    with pytest.raises(Conflict) as e:                                 # die erste Lieferung: nie
        _out(db, staff, fresh, q, risk="egal")
    assert e.value.code == "gate_T10"


def test_the_way_to_a_step_outside_is_the_work_itself(db, staff):  # noqa: F811
    """«Auswärts» ist dran: zum Verzinker fragt nichts, zur Partei des Auftrags und bei Gesperrtem schon."""
    content = _flow(good="customer", n=2)
    content["steps"][0]["where"] = "away"
    found, zinc = _article(db, staff, "Traverse", **SAFE), party(db, "Verzinker")
    order = make_order(db, staff, content=content)
    p, q, r = orders.make(db, staff, order, found.object_id, 3)
    pieces.move_by_hand(db, staff, p, zinc.object_id)
    assert "«Schritt 1» ist noch dran" in _asks(db, staff, q, order.party_object_id)
    pieces.block(db, staff, q, "Riss")
    assert "ist gesperrt" in _asks(db, staff, q, zinc.object_id)
    _do(db, staff, order, r, 1)
    assert "«Schritt 2» ist noch dran" in _asks(db, staff, r, zinc.object_id)


def test_a_blocked_version_asks_and_inside_it_never_is_delivered(db, staff):  # noqa: F811
    from app.domain import article as art
    from tests.test_linie_stueck import PART
    found, who = _article(db, staff), _customer(db, staff)
    p = _found(db, staff, found)
    order, dev = _built(db, staff, _found(db, staff, found))
    articles.release(db, staff, found, {**PART, "spec": ["S460"]}, "Riss im Blech", None, art.Change("yes", "blocked"))
    assert "gesperrten Fassung" in _asks(db, staff, p, who.object_id)
    with pytest.raises(Conflict) as e:
        _out(db, staff, order, dev, risk="egal")
    assert e.value.code == "gate_T10" and _unit(db, staff, order).problem == e.value.detail


def test_what_lies_inside_goes_with_it(db, staff):  # noqa: F811
    """Verbaut oder im Koffer: Gesperrtes darin geht nie als geliefert und umgelagert nur mit Grund – jede Ebene."""
    who = _customer(db, staff)
    crate, box, part = (_found(db, staff, _article(db, staff, n)) for n in ("Kiste", "Koffer", "Bolzen"))
    pieces.move_by_hand(db, staff, part, box.object_id)
    pieces.move_by_hand(db, staff, box, crate.object_id)
    assert not going_out.look(db, [crate], who.object_id, going_out.HAND)[crate.id].ask
    pieces.block(db, staff, part, "Riss")
    assert "Darin ist das gesperrte Stück" in _asks(db, staff, crate, who.object_id)
    order, p = _through(db, staff, article=_article(db, staff, "Gerät"))
    pieces.move_by_hand(db, staff, part, p.object_id)
    with pytest.raises(Conflict) as e:
        _out(db, staff, order, p, risk="egal")
    assert e.value.code == "gate_T5"


def test_half_done_goes_to_anyone_only_with_a_reason(db, staff):  # noqa: F811
    order = make_order(db, staff, content=_flow(good="customer", n=2))
    p, = orders.make(db, staff, order, _article(db, staff).object_id, 1)
    assert "«Schritt 1» ist noch dran" in _asks(db, staff, p, party(db, "Verzinker").object_id)


def test_received_directly_outside_asks_too(db, staff):  # noqa: F811
    who, found = _customer(db, staff), _article(db, staff, "Traverse", **SAFE)
    inc = dict(origin="supplier", party=party(db, "Lieferant").object_id, holder=who.object_id)
    with pytest.raises(Invalid) as e:
        pieces.receive(db, staff, found, pieces.Incoming(**inc))
    assert e.value.field == "risk"
    p, = pieces.receive(db, staff, found, pieces.Incoming(**inc, risk="Der Kunde prüft selbst"))
    assert "Der Kunde prüft selbst" in route.view(db, p, staff).unchecked
    pieces.receive(db, staff, found, pieces.Incoming(**inc, certificate=_certificate(db, staff).object_id))


def test_a_loan_goes_back_to_its_owner_even_blocked(db, staff):  # noqa: F811
    owner = party(db, "Vermieter")
    p = _found(db, staff, _article(db, staff, "Kran", **SAFE), owner=owner.object_id)
    part = _found(db, staff, _article(db, staff, "Haken"))
    pieces.block(db, staff, p, "Riss")
    pieces.block(db, staff, part, "Riss")
    pieces.move_by_hand(db, staff, part, p.object_id)
    said = _asks(db, staff, p, owner.object_id)                        # unser gesperrtes Teil darin: nur mit Grund
    assert str(part.object_id) in said.replace("'", "") and "Das Stück" not in said
    pieces.move_by_hand(db, staff, part, staff.object_id)
    pieces.move_by_hand(db, staff, p, owner.object_id)


def test_back_to_the_customer_with_our_blocked_part_asks(db, staff):  # noqa: F811
    part = _found(db, staff, _article(db, staff, "Haken"))
    order = make_order(db, staff, content=_flow("existing", good="customer", womit=[{"article": part.article_object_id, "quantity": "1"}], n=1))
    crane, = pieces.receive(db, staff, _article(db, staff, "Kran"), pieces.Incoming(origin="customer", party=order.party_object_id))
    pieces.grip(db, staff, order, crane)
    steps.done(db, staff, order, 1, crane.object_id, scanned=True, used=[UseIn(use=0, pieces=[part.object_id], scanned=True)])
    pieces.block(db, staff, crane, "Rahmen verzogen")
    pieces.block(db, staff, part, "Riss")
    assert "Darin ist das gesperrte Stück" in _unit(db, staff, order).risk
    with pytest.raises(Invalid) as e:
        finish.finish(db, staff, order, crane.object_id, "back", scanned=True, reason="Will nicht reparieren")
    assert e.value.field == "risk"
    finish.finish(db, staff, order, crane.object_id, "back", scanned=True, reason="Will nicht reparieren", risk="Er weiss es")
    assert "Er weiss es" in route.view(db, crane, staff).unchecked


# ── Die gute Prüfung steht zuletzt ──────────────────────────────────────────────────────────────────

def test_a_later_step_opens_the_check_again(db, staff):  # noqa: F811
    order, p = _through(db, staff, checks=[SEAM], good=True, n=2)
    assert "Danach wurde daran gearbeitet" in _unit(db, staff, order).risk


def test_what_came_back_is_not_checked_any_more(db, staff):  # noqa: F811
    from app.services import sites
    order, p = _through(db, staff, checks=[SEAM], good=True)
    _out(db, staff, order, p)
    pieces.move_by_hand(db, staff, p, sites.find_operator(db).object_id)
    assert "Seither war es ausser Haus" in _asks(db, staff, p, _customer(db, staff).object_id)


def test_the_check_is_last_pure():
    """Nacharbeit vor der Prüfung, Arbeit danach, ein Zeugnis: die Regel ohne Datenbank."""
    from datetime import datetime

    from app.domain.going_out import Work, checked
    t = [datetime(2027, 1, d) for d in range(1, 9)]
    assert checked([Work(1, 1, t[0]), Work(1, 2, t[1], True)], None) == t[1]
    assert checked([Work(1, 2, t[1], True), Work(1, 3, t[2])], None) is None
    assert checked([Work(1, 2, t[1], True), Work(1, 1, t[2])], None) is None
    assert checked([Work(1, 2, t[1], True), Work(1, 1, t[2], True)], None) is None      # Nahtprüfung vor der Rissprüfung neu
    assert checked([Work(1, 2, t[1], True), Work(2, 0, t[2])], None) is None            # ein Ausbau
    assert checked([Work(1, 2, t[1], False)], None) is None
    assert checked([Work(1, 1, t[1])], t[2]) == t[2] and checked([Work(1, 1, t[2])], t[1]) is None
    assert checked([], None) is None


def test_a_certificate_handed_in_counts_from_that_day(db, staff):  # noqa: F811
    """Altbestand: ein Zeugnis am Stück nachgereicht, und niemand fragt mehr – bis wieder daran gearbeitet wird."""
    from app.services import documents
    p, who, paper = _safe(db, staff), _customer(db, staff), _certificate(db, staff)
    order = make_order(db, staff, content=_flow("existing", good="stock", n=1))
    pieces.grip(db, staff, order, p)
    _do(db, staff, order, p, 1)
    finish.finish(db, staff, order, p.object_id, "stock", scanned=True)
    assert _asks(db, staff, p, who.object_id)                          # das Papier ist älter als die Arbeit
    documents.set_field(db, document_object_id=paper.object_id, object_id=p.object_id, part=None, field=pieces.CERTIFICATE_FIELD)
    assert going_out.look(db, [p], who.object_id)[p.id].ask is None
    pieces.move_by_hand(db, staff, p, who.object_id)


def test_the_template_says_what_comes_after_the_last_check():
    from app.domain.going_out import after_check
    step = lambda what, checks=(): {"what": what, "checks": list(checks)}  # noqa: E731
    assert after_check([step("Bauen"), step("Prüfen", [SEAM])]) is None and after_check([step("Bauen")]) is None
    assert after_check([step("Prüfen", [SEAM]), step("Verpacken")]) == (
        "Nach der letzten Prüfung kommt noch «Verpacken»: Sicherheitsrelevantes geht dann nur mit Grund hinaus.")
    assert "kommen noch «Lackieren» und «Verpacken»" in after_check([step("Prüfen", [SEAM]), step("Lackieren"), step("Verpacken")])


# ── Die KI ──────────────────────────────────────────────────────────────────────────────────────────

def test_the_ai_never_names_the_reason():
    """Kein Feld einer Handlung, das nur ein Mensch nennt – es fehlt im Katalog und ist als Vorschlag unbekannt."""
    from app.services import handgriff
    wanted = {"/api/v1/erp/pieces/{object_id}/move": {"reason": "x"}, "/api/v1/erp/orders/{object_id}/finish": {"risk": "x"},
              "/api/v1/erp/orders/{object_id}/steps/{n}/done": {"risk": "x"}, "/api/v1/erp/articles/{object_id}/pieces": {"risk": "x"},
              "/api/v1/erp/orders/{object_id}/shipping": {"pieces": [{"risk": "x"}]}}
    ops = {o.path: o for o in handgriff.operations() if o.method == "POST"}
    for path, body in wanted.items():
        assert path in ops and "gibt es hier nicht" in handgriff.unknown(ops[path], body), path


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
    assert dev.piece_id == part.id and dev.reason.startswith("Hinaus mit Grund: Der Kunde prüft den Kran danach.")
