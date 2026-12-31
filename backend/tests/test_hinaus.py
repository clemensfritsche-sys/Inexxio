"""►►► **Zum Kunden nur ohne Schloss** (Punkt 9) – T2 am Schluss, der Grund beim Umlagern. ◄◄◄

Die Bug-Form: ohne Schritte gab es nichts, was hielt – ein Stück ging gut zum Kunden, ohne Zusage, ohne Anzahlung,
sogar aus einem stornierten Auftrag."""

from __future__ import annotations

import pytest
from sqlalchemy import event as sa_event

from app.core import clock
from app.domain import gates
from app.domain import template as tpl
from app.domain.errors import Conflict, Invalid
from app.models import PieceMove, UserProfile, Withdrawal
from app.schemas.money import CancelIn, PartIn
from app.services import credits, finish, invoices, offers, orders, pieces, steps
from app.services import money as beleg
from tests.factories import party
from tests.test_e13_schluss import _article, _done, _order, db, staff  # noqa: F401
from tests.test_e13_schluss import _today  # noqa: F401
from tests.test_e15_miete import START, rent
from tests.test_geld import line, make_order
from tests.test_offerte_schluss import _accept, _pay

WAITS = "Wartet auf die Zusage."


def _bare(db, staff, *, billing="offer", good="customer", count=1, percent=None, who=None, steps_=(), origin="found"):  # noqa: F811
    """Ein Auftrag mit Stücken und Offerte – ohne Schritte (oder mit)."""
    raw = {"billing": billing, "start": {"pieces": "existing"}, "finish": {"good": good}, "steps": list(steps_)}
    if percent:
        raw["deposit_percent"] = percent
    who = who or party(db, "Kunde")
    order = make_order(db, staff, content=tpl.clean(raw), customer=who)
    kw = {"party": who.object_id} if origin == "customer" else {"reason": "Anfangsbestand"}
    made = pieces.receive(db, staff, _article(db, staff), pieces.Incoming(origin=origin, count=count, **kw))
    for p in made:
        pieces.grip(db, staff, order, p)
    return order, made


def _agree(db, staff, order, *lines):  # noqa: F811
    for ln in lines or (line(),):
        beleg.add_line(db, order.object_id, ln)
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)


def _out(db, staff, order, p, target="customer", **kw):  # noqa: F811
    return finish.finish(db, staff, order, p.object_id, target, scanned=True, **kw)


def _held(db, staff, order, p) -> str:  # noqa: F811
    """Der Satz des Tors – und die Anzeige sagt denselben."""
    with pytest.raises(Conflict) as e:
        _out(db, staff, order, p)
    assert e.value.code == "gate_T2"
    unit = next(u for u in finish.view(db, staff, order).units if u.piece == p.object_id)
    assert unit.problem == e.value.detail and unit.locked
    return e.value.detail


# ── Der Schluss ─────────────────────────────────────────────────────────────────────────────────────

def test_without_steps_the_offer_still_holds_until_the_acceptance(db, staff):  # noqa: F811
    order, (p,) = _bare(db, staff)
    assert _held(db, staff, order, p) == WAITS
    _agree(db, staff, order)
    assert _out(db, staff, order, p).outcome == "good"


def test_counter_check_without_the_gate_it_goes(db, staff):  # noqa: F811
    order, (p,) = _bare(db, staff)
    with gates.off("T2"):
        assert _out(db, staff, order, p).outcome == "good"


def test_an_unpaid_deposit_holds_and_free_work_goes(db, staff):  # noqa: F811
    order, (p,) = _bare(db, staff, billing="deposit", percent=30)
    _agree(db, staff, order)
    invoices.part_release(db, staff, order.object_id, "deposit", PartIn(percent=30))
    assert "Anzahlung" in _held(db, staff, order, p)
    _pay(db, staff, beleg.voucher_of(db, order), "77.82")                    # 30 % von 259.44
    assert _out(db, staff, order, p).outcome == "good"
    free, (q,) = _bare(db, staff, billing="deposit", percent=30)
    _agree(db, staff, free, line(price="0", zero_reason="garantie"))
    assert _out(db, staff, free, q).outcome == "good"


def test_a_cancelled_order_holds(db, staff):  # noqa: F811
    order, (p,) = _bare(db, staff)
    _agree(db, staff, order)
    credits.cancel(db, staff, order.object_id, CancelIn(reason="Irrtum"))
    assert _held(db, staff, order, p).startswith("Storniert am")


def _withdraw(db, order):  # noqa: F811
    yes = offers.acceptance_of(db, beleg.voucher_of(db, order))
    db.add(Withdrawal(voucher_id=yes.voucher_id, acceptance_id=yes.id, name="Anna", statement="Ich widerrufe.",
                      lang="de", at=clock.utcnow()))
    db.flush()


def test_a_withdrawn_order_holds_steps_and_finish(db, staff):  # noqa: F811
    step = {"what": "Montieren", "who": ["Bauen"], "where": "here", "sometimes": False}
    order, (p, q) = _bare(db, staff, count=2, steps_=[step])
    _agree(db, staff, order)
    steps.done(db, staff, order, 1, p.object_id, scanned=True)
    _withdraw(db, order)
    assert _held(db, staff, order, p) == "Die Kundschaft hat widerrufen, zuerst stornieren."
    with pytest.raises(Conflict) as e:
        steps.done(db, staff, order, 1, q.object_id, scanned=True)
    assert e.value.code == "gate_T2"


def test_without_an_offer_nothing_new_holds(db, staff):  # noqa: F811
    for billing in ("none", "at_end"):
        order, (p,) = _bare(db, staff, billing=billing)
        assert _out(db, staff, order, p).outcome == "good"


def test_a_blocked_piece_may_always_stay_or_go_back(db, staff):  # noqa: F811
    for target in ("stay", "back"):
        order, (p,) = _bare(db, staff, origin="customer")
        pieces.block(db, staff, p, "Riss")
        assert _out(db, staff, order, p, target).outcome == "blocked"


def test_into_the_store_goes_without_acceptance_but_only_to_us(db, staff):  # noqa: F811
    order, (p,) = _bare(db, staff, good="stock")
    for holder in (order.party_object_id, party(db, "Anderer").object_id):
        with pytest.raises(Invalid) as e:
            _out(db, staff, order, p, "stock", holder=holder)
        assert e.value.field == "holder"
    assert _out(db, staff, order, p, "stock").outcome == "good"


def test_a_delivery_under_a_lease_asks_the_lease(db, staff):  # noqa: F811
    from app.services import loops
    who = party(db, "Mieter")
    lease = make_order(db, staff, content=tpl.clean({"billing": "offer", "start": {"pieces": "none"}, "steps": []}), customer=who)
    beleg.add_line(db, lease.object_id, rent())
    loops.start(db, staff, lease, every="month", first=START, until=None)
    order, (p,) = _bare(db, staff, billing="none", who=who)
    orders.update(db, order, {"belongs_to": lease.object_id})
    assert _held(db, staff, order, p) == f"Mietvertrag {lease.object_id:09d}: {WAITS}"
    offers.release(db, staff, lease.object_id, None)
    _accept(db, staff, lease)
    assert _out(db, staff, order, p).outcome == "good"


def test_a_warranty_job_of_a_cancelled_order_goes(db, staff):  # noqa: F811
    old, _ = _bare(db, staff, billing="at_end")
    credits.cancel(db, staff, old.object_id, CancelIn(reason="Irrtum"))
    order, (p,) = _bare(db, staff, billing="none")
    orders.update(db, order, {"belongs_to": old.object_id})
    assert _out(db, staff, order, p).outcome == "good"


def test_the_lock_is_read_once_not_per_piece(db, staff):  # noqa: F811
    counts, conn = [], db.connection()
    for n in (1, 6):
        order, _ = _bare(db, staff, count=n)
        got, calls = steps.load(db, order), []
        before = offers.order_lock
        offers.order_lock = lambda *a: calls.append(1) or before(*a)
        sa_event.listen(conn, "before_cursor_execute", spy := lambda *a: counts.append(n))
        try:
            finish.units(db, order, got)
        finally:
            sa_event.remove(conn, "before_cursor_execute", spy)
            offers.order_lock = before
        assert len(calls) == 1
    assert counts.count(6) == counts.count(1)


# ── Umlagern ────────────────────────────────────────────────────────────────────────────────────────

def test_moving_to_the_customer_with_something_open_needs_a_reason(db, staff):  # noqa: F811
    for how in ("lock", "step"):
        order, (p, q) = _bare(db, staff, count=2) if how == "lock" else _order(db, staff, count=2)
        who = db.query(UserProfile).filter(UserProfile.object_id == order.party_object_id).one()
        for found, to in ((p, who.object_id), (q, who.company_object_id)):
            with pytest.raises(Invalid) as e:
                pieces.move_by_hand(db, staff, found, to)
            assert e.value.field == "reason" and e.value.detail.endswith("Warum trotzdem? Ein Satz genügt.")
            assert (WAITS if how == "lock" else "«Montieren»") in e.value.detail
            pieces.move_by_hand(db, staff, found, to, reason="Zum Messen vor Ort")
            row = db.query(PieceMove).filter(PieceMove.piece_id == found.id).order_by(PieceMove.id.desc()).first()
            assert (row.holder_object_id, row.created_by) == (to, staff.id)
            assert row.reason.startswith("Hinaus mit Grund: Zum Messen vor Ort. Dagegen sprach: ")


def test_into_a_machine_of_the_customer_is_to_the_customer(db, staff):  # noqa: F811
    order, (p,) = _bare(db, staff)
    machine = pieces.receive(db, staff, _article(db, staff), pieces.Incoming(origin="found", reason="alt"))[0]
    pieces.move_by_hand(db, staff, machine, order.party_object_id)            # in keinem Auftrag: frei
    with pytest.raises(Invalid):
        pieces.move_by_hand(db, staff, p, machine.object_id)


def test_everything_else_never_asks(db, staff):  # noqa: F811
    order, (p,) = _bare(db, staff)
    firm = order.company_object_id
    for to in (staff.object_id, firm):                                           # Personal, Lager
        pieces.move_by_hand(db, staff, p, to)
    with pytest.raises(Invalid):                                                 # auswärts ist hinaus, bei jedem Empfänger
        pieces.move_by_hand(db, staff, p, party(db, "Verzinker").object_id)
    done, (q,) = _order(db, staff)
    _done(db, staff, done, q)
    pieces.move_by_hand(db, staff, q, done.party_object_id)                      # nichts mehr offen
    mine, (r,) = _bare(db, staff, who=staff)
    pieces.move_by_hand(db, staff, r, staff.object_id)                           # ein Auftrag für uns geht nicht hinaus


def test_the_order_shows_what_went_out_by_hand_with_a_reason(db, staff):  # noqa: F811
    order, (p,) = _bare(db, staff)
    pieces.move_by_hand(db, staff, p, party(db, "Verzinker").object_id, reason="Zum Verzinken")
    [seen] = steps.view(db, staff, order).outs
    assert (seen.piece, seen.kind) == (p.object_id, "out") and seen.reason.startswith("Zum Verzinken. Dagegen sprach: ")
    pieces.move_by_hand(db, staff, p, order.company_object_id, reason="Egal")
    assert len(steps.view(db, staff, order).outs) == 1                           # zurück ist kein Hinaus


def test_undoing_a_finish_never_asks(db, staff):  # noqa: F811
    order, (p,) = _bare(db, staff, billing="at_end")
    pieces.move_by_hand(db, staff, p, order.party_object_id)
    pieces.move_by_hand(db, staff, p, order.company_object_id)
    row = _out(db, staff, order, p)
    finish.undo(db, staff, order, row.id, "falsch")
    assert pieces.seen(db, p).order is not None
