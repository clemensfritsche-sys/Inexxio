"""►►► **Stücke erst nach der Zusage, Schritte erst mit Stücken, Lieferbedingung auf der Offerte** (29.12.2026). ◄◄◄

Vorher entstand ein neues Stück mit dem Auftrag, auch wenn seine Vorlage Geld vorher verlangt: wer nie zusagte, liess
ein Stück im Bestand zurück, das es nie gab. Und ohne Stück lief der Ablauf am Auftrag selbst: die Abnahme war
erledigt, ohne dass etwas gebaut war."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.domain import order_states
from app.domain.errors import Conflict, Invalid
from app.services import offers, order_next, order_status, orders, pieces, planning, steps, templates
from app.services import money as beleg
from app.schemas.money import CancelIn
from app.services import credits
from tests.factories import new_person
from tests.test_e13_schluss import _article, db, staff  # noqa: F401
from tests.test_geld import line, make_order
from tests.test_kein_auftrag_verstummt import _content, _keys, _order, voice
from tests.test_offerte_schluss import _accept


def _new(db, staff, billing="offer", **more):  # noqa: F811
    found = templates.create(db, staff, f"Kran nach Mass {billing}")
    templates.release(db, staff, found, _content(billing, work=True, start="new"), "Erste Fassung")
    customer = new_person(db, "user", first_name="Kundin")
    return orders.create(db, staff, {"template": found.object_id, "party": customer.object_id, **more})


def _state(db, order):  # noqa: F811
    return order_status.of(db, [order])[order.id]


# ── Neue Stücke nach dem Geld (T2) ──────────────────────────────────────────────────────────────────

def test_with_money_before_the_order_needs_no_article_and_makes_no_piece(db, staff):  # noqa: F811
    order = _new(db, staff)
    assert pieces.of_order(db, order) == [] and _state(db, order) == order_states.ANGEFRAGT
    assert not planning.closed(db, order)
    with pytest.raises(Conflict) as e:
        orders.make(db, staff, order, _article(db, staff).object_id, 1)
    assert e.value.code == "gate_T2"


@pytest.mark.parametrize("extra, field", [({"article": 1, "count": 1}, "article"), ({"count": 2}, "count")])
def test_article_or_count_too_early_is_refused_never_ignored(db, staff, extra, field):  # noqa: F811
    if "article" in extra:
        extra = {**extra, "article": _article(db, staff).object_id}
    with pytest.raises(Invalid) as e:
        _new(db, staff, **extra)
    assert e.value.field == field


def test_after_the_yes_the_pieces_are_a_task_then_made_once(db, staff):  # noqa: F811
    order = _new(db, staff)
    beleg.add_line(db, order.object_id, line())
    offers.release(db, staff, order.object_id, None)
    assert _state(db, order) == order_states.ANGEFRAGT
    _accept(db, staff, order)
    assert _state(db, order) is None and _keys(db, order) == {"pieces"}
    found = _article(db, staff)
    made = orders.make(db, staff, order, found.object_id, 2)
    assert len(made) == 2 and {p.id for p in pieces.of_order(db, order)} == {p.id for p in made}
    assert "pieces" not in _keys(db, order) and "step" in _keys(db, order)
    with pytest.raises(Conflict) as e:
        orders.make(db, staff, order, found.object_id, 1)
    assert e.value.code == "pieces"


def test_a_piece_let_go_does_not_open_the_making_again(db, staff):  # noqa: F811
    """Losgelassen ist nicht «nie angelegt» – sonst entstünde dieselbe Bestellung zweimal."""
    order = _new(db, staff)
    beleg.add_line(db, order.object_id, line())
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    [p] = orders.make(db, staff, order, _article(db, staff).object_id, 1)
    pieces.let_go(db, staff, order, p)
    with pytest.raises(Conflict):
        orders.make(db, staff, order, p.article_object_id, 1)


def test_cancelled_before_the_yes_leaves_nothing(db, staff):  # noqa: F811
    order = _new(db, staff)
    beleg.add_line(db, order.object_id, line())
    offers.release(db, staff, order.object_id, None)
    credits.cancel(db, staff, order.object_id, CancelIn(reason="Doch nicht"))
    assert _keys(db, order) == set() and _state(db, order) == order_states.STORNIERT
    assert pieces.of_order(db, order) == []


def test_without_money_before_nothing_changes(db, staff):  # noqa: F811
    order = _new(db, staff, "at_end", article=_article(db, staff).object_id, count=1)
    assert len(pieces.of_order(db, order)) == 1 and _state(db, order) is None


def test_only_an_order_that_begins_with_new_pieces_makes_some(db, staff):  # noqa: F811
    order = _order(db, staff, work=True, start="existing")
    with pytest.raises(Invalid) as e:
        orders.make(db, staff, order, _article(db, staff).object_id, 1)
    assert e.value.field == "article"


# ── Ohne Stück kein Schritt ─────────────────────────────────────────────────────────────────────────

def test_no_step_without_a_piece(db, staff):  # noqa: F811
    order = _order(db, staff, work=True, start="existing")
    got = steps.load(db, order)
    assert got.begin == "Zuerst ein Stück greifen."
    for act in (lambda: steps.done(db, staff, order, 1, None, scanned=False),
                lambda: steps.skip(db, staff, order, 1, None)):
        with pytest.raises(Conflict) as e:
            act()
        assert e.value.code == "pieces"
    seen = steps.view(db, staff, order)
    assert seen.lock == got.begin and not seen.finished and seen.steps[0].units == []
    assert _keys(db, order) == {"pieces"} and _state(db, order) is None
    assert order_next.standing(db, order).stage == "pieces" and voice(db, order)


def test_a_template_without_pieces_works_as_before(db, staff):  # noqa: F811
    order = _order(db, staff, work=True)
    assert steps.load(db, order).begin is None
    steps.done(db, staff, order, 1, None, scanned=False)
    assert _keys(db, order) == {"money-next:invoice"}


# ── Die Lieferbedingung steht auf der Offerte ───────────────────────────────────────────────────────

def _offered(db, staff, term=("DAP", "Wels")):  # noqa: F811
    order = make_order(db, staff, content=_content("offer"))
    beleg.add_line(db, order.object_id, line())
    beleg.set_abroad(db, order.object_id, incoterm=term[0], incoterm_place=term[1], assembly=None)
    offer, _ = offers.release(db, staff, order.object_id, None)
    return order, beleg.voucher_of(db, order), offer


@pytest.mark.parametrize("after", [("FCA", "Tuttwil"), ("DAP", "Linz"), (None, None)])
def test_a_changed_delivery_term_changes_the_offer(db, staff, after):  # noqa: F811
    order, voucher, offer = _offered(db, staff)
    assert offers.same(db, offer, voucher)
    beleg.set_abroad(db, order.object_id, incoterm=after[0], incoterm_place=after[1], assembly=None)
    assert not offers.same(db, offer, voucher)
    beleg.set_abroad(db, order.object_id, incoterm="DAP", incoterm_place="Wels", assembly=None)
    assert offers.same(db, offer, voucher)


def test_a_term_set_after_the_offer_changes_it_too(db, staff):  # noqa: F811
    order, voucher, offer = _offered(db, staff, (None, None))
    beleg.set_abroad(db, order.object_id, incoterm="DAP", incoterm_place="Wels", assembly=None)
    assert not offers.same(db, offer, voucher)


def test_an_offer_from_before_stays_valid(db, staff):  # noqa: F811
    """Die Form bis zum 29.12.2026 kannte die Lieferbedingung nicht – sie gilt weiter, bis sich eine Position ändert."""
    order, voucher, new = _offered(db, staff)
    old = offers.fingerprint_of(db, voucher, offers.deposit_pair(new), delivery=False)
    offer = SimpleNamespace(fingerprint=old, deposit_percent=new.deposit_percent, deposit_amount=new.deposit_amount)
    assert old != new.fingerprint
    assert offers.same(db, offer, voucher)
    beleg.add_line(db, order.object_id, line())
    assert not offers.same(db, offer, voucher)
