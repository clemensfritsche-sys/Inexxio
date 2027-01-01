"""►►► **Rückruf: wer etwas Gesperrtes draussen hat, wird informiert** (R85, U137) – ``services/recall``. ◄◄◄

Die Bug-Form: eine Sperre sagte nur bei uns etwas. Der Kranhaken aus demselben Los hing beim Kunden, und niemand musste es ihm
sagen."""

from __future__ import annotations

import random
import time
from datetime import datetime, timezone

import pytest
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from app.core import clock
from app.domain import article as art
from app.domain.errors import Conflict, Forbidden, Invalid, NotFound, Rejected
from app.models import Order, OrderFinish, PieceMove, RecallNote, StepFact, StepUse, UserProfile
from app.routers import pieces as route
from app.routers import recalls
from app.schemas.piece import BlockIn
from app.schemas.recall import InformedIn, InformedUndoIn, RecallClearIn
from app.schemas.step import UseIn
from app.services import articles, finish, handgriff, orders, piece_owner, pieces, recall, removals, sites, steps, tasks
from tests import test_c9_sperre_zu_zweit as c9
from tests.factories import new_person, party
from tests.test_geld import make_order
from tests.test_hinaus_kontrolle import _found, _out
from tests.test_linie_stueck import _article, _certificate, _do, _flow, _today, db, staff  # noqa: F401

NEVER = datetime(2000, 1, 1, tzinfo=timezone.utc)


def _give(db, staff, who, p):  # noqa: F811
    """Ein vorhandenes Stück, fertig und zum Kunden."""
    order = make_order(db, staff, content=_flow("existing", good="customer", n=1), customer=who)
    pieces.grip(db, staff, order, p)
    _do(db, staff, order, p, 1)
    _out(db, staff, order, p)
    return order


def _into(db, staff, part, name="Gerät", quantity="1"):  # noqa: F811
    """Ein Stück im Lager, in dem ``part`` steckt."""
    order = make_order(db, staff, content=_flow(good="stock", womit=[{"article": part.article_object_id, "quantity": quantity}], n=1))
    p, = orders.make(db, staff, order, _article(db, staff, name).object_id, 1)
    steps.done(db, staff, order, 1, p.object_id, scanned=True, used=[UseIn(use=0, pieces=[part.object_id], scanned=True)])
    finish.finish(db, staff, order, p.object_id, "stock", scanned=True)
    return p


def _firm(db, nr):  # noqa: F811
    return db.query(UserProfile).filter(UserProfile.object_id == nr).one().company_object_id


def _seen(db, p):  # noqa: F811
    """Je Rückruf am Datensatz: (wer, was, informiert)."""
    return [[(c.who, [t.object_id for t in c.things], c.informed) for c in r.customers] for r in recall.at(db, p.object_id)]


def _open(db):  # noqa: F811
    return [t for t in recall._tasks(db)]


def _tell(db, staff, p, who, **kw):  # noqa: F811
    block = kw.pop("block", None)
    r = next(r for r in recall.at(db, p.object_id) if recall.here(r, p.object_id) and block in (None, r.block.key))
    seen = kw.pop("seen", None) or [t.object_id for c in r.customers if c.who == who for t in c.things]
    return recall.inform(db, staff, p.object_id, r.block.key, who, seen, kw.pop("how", "phone"), **kw)


def _home(db):  # noqa: F811
    return sites.find_operator(db).object_id


@pytest.fixture
def who(db):  # noqa: F811
    return party(db, "Hof")


@pytest.fixture
def hook(db, staff):  # noqa: F811
    return _article(db, staff, "Kranhaken 5 t")


# ── Was betroffen ist ───────────────────────────────────────────────────────────────────────────────

def test_a_blocked_piece_at_the_customer_is_one_task_until_he_knows(db, staff, who, hook):  # noqa: F811
    p = _found(db, staff, hook)
    order = _give(db, staff, who, p)
    assert _open(db) == []
    pieces.block(db, staff, p, "Riss")
    [t] = _open(db)
    assert (t.object_id, t.part, t.competence) == (p.object_id, "rueckruf", "Büro")
    assert t.name.endswith("Kranhaken 5 t, 0 von 1 informiert")
    [r] = recall.at(db, p.object_id)
    assert (r.customers[0].who, r.customers[0].things[0].order, r.block.reason) == (who.company_object_id, order.id, "Riss")
    row = _tell(db, staff, p, who.company_object_id, note="Spricht mit dem Fahrer")
    assert _open(db) == [] and _seen(db, p) == [[(who.company_object_id, [p.object_id], True)]]
    recall.undo(db, staff, p.object_id, row.id)                     # vertippt: eine Gegenzeile, die Aufgabe ist wieder da
    assert _open(db)[0].key == t.key and db.query(RecallNote).count() >= 2
    with pytest.raises(NotFound):
        recall.undo(db, staff, p.object_id, row.id)


def test_a_piece_with_us_calls_nobody(db, staff, hook):  # noqa: F811
    p = _found(db, staff, hook)
    pieces.block(db, staff, p, "Riss")
    assert _open(db) == [] and _seen(db, p) == []


def test_a_blocked_version_calls_back_what_is_out(db, staff, who, hook):  # noqa: F811
    sold, stock = _found(db, staff, hook), _found(db, staff, hook)
    _give(db, staff, who, sold)
    articles.release(db, staff, hook, {**articles.draft(db, hook), "spec": ["Neu"]}, "Haken bricht", None, art.Change("yes", "blocked"))
    [t] = _open(db)
    assert (t.object_id, t.name) == (hook.object_id, "Kranhaken 5 t, Fassung 1, 0 von 1 informiert")
    assert _seen(db, hook) == [[(who.company_object_id, [sold.object_id], False)]] == _seen(db, sold) and _seen(db, stock) == []
    _tell(db, staff, hook, who.company_object_id)
    assert _open(db) == []


def test_a_version_that_is_used_up_calls_nobody(db, staff, who, hook):  # noqa: F811
    _give(db, staff, who, _found(db, staff, hook))
    articles.release(db, staff, hook, {**articles.draft(db, hook), "spec": ["Neu"]}, "Schöner", None, art.Change("yes", "use_up"))
    assert _open(db) == []


def test_a_waiting_version_blocks_nothing_yet(db, staff, who):  # noqa: F811
    found = _article(db, staff, "Traverse", safety=True)
    p = pieces.receive(db, staff, found, pieces.Incoming(origin="found", reason="Bestand", certificate=_certificate(db, staff).object_id))[0]
    order = make_order(db, staff, content=_flow("existing", good="customer", n=1), customer=who)
    pieces.grip(db, staff, order, p)
    _do(db, staff, order, p, 1)
    _out(db, staff, order, p, risk="Der Kunde prüft selbst")
    _, v = articles.release(db, staff, found, {**articles.draft(db, found), "spec": ["Neu"]}, "Bricht", None, art.Change("yes", "blocked"))
    assert _open(db) == []
    second = new_person(db, "admin")
    articles.confirm(db, second, found, v.n)
    assert len(_open(db)) == 1


def test_built_in_twice_the_customer_has_the_device(db, staff, who, hook):  # noqa: F811
    box = _found(db, staff, hook, content="10")
    group = _into(db, staff, box, "Baugruppe")
    device = _into(db, staff, group)
    _give(db, staff, who, device)
    pieces.block(db, staff, box, "Los schlecht")
    assert _seen(db, box) == [[(who.company_object_id, [device.object_id], False)]]
    assert _seen(db, device) == _seen(db, box)                      # der Hinweis am betroffenen Stück


def test_what_was_taken_out_again_is_not_there(db, staff, who, hook):  # noqa: F811
    part = _found(db, staff, hook)
    device = _into(db, staff, part)
    _give(db, staff, who, device)
    pieces.move_by_hand(db, staff, device, _home(db))
    repair = make_order(db, staff, content=_flow("existing", good="customer", n=1), customer=who)
    [use] = removals.inside(db, device)
    removals.start(db, staff, repair, device.object_id, [{"use": use.use.id}])
    pieces.move(db, staff, device, who.object_id)
    pieces.block(db, staff, part, "Riss")
    assert _seen(db, part) == []


def test_in_a_crate_at_the_customer(db, staff, who, hook):  # noqa: F811
    p, crate = _found(db, staff, hook), _found(db, staff, _article(db, staff, "Kiste", asset=True))
    pieces.move_by_hand(db, staff, p, crate.object_id)
    _give(db, staff, who, crate)
    pieces.block(db, staff, p, "Riss")
    assert _seen(db, p) == [[(who.company_object_id, [p.object_id], False)]]


def test_material_used_on_site_counts_too(db, staff, who, hook):  # noqa: F811
    box = _found(db, staff, hook, content="10")
    order = make_order(db, staff, customer=who, content=_flow("none", good=None, womit=[{"article": hook.object_id, "quantity": "2"}], n=1))
    steps.done(db, staff, order, 1, None, scanned=True, used=[UseIn(use=0, pieces=[box.object_id], scanned=True)])
    pieces.block(db, staff, box, "Los schlecht")
    assert _seen(db, box) == [[(who.company_object_id, [order.object_id], False)]]


def test_a_part_split_from_a_device_batch_carries_what_was_built_in(db, staff, who, hook):  # noqa: F811
    bolt = _found(db, staff, hook)
    batch = _found(db, staff, _article(db, staff, "Konsole"), content="10")
    order = make_order(db, staff, content=_flow("existing", good="stock", womit=[{"article": hook.object_id, "quantity": "0.1"}], n=1))
    pieces.grip(db, staff, order, batch)
    steps.done(db, staff, order, 1, batch.object_id, scanned=True, used=[UseIn(use=0, pieces=[bolt.object_id], scanned=True)])
    finish.finish(db, staff, order, batch.object_id, "stock", scanned=True)
    three = pieces.split(db, staff, batch, "3")
    _give(db, staff, who, three)
    pieces.block(db, staff, bolt, "Riss")
    assert _seen(db, bolt) == [[(who.company_object_id, [three.object_id], False)]]


# ── Wer informiert wird ─────────────────────────────────────────────────────────────────────────────

def test_a_customer_with_two_devices_is_told_once(db, staff, who, hook):  # noqa: F811
    box = _found(db, staff, hook, content="10")
    two = [_into(db, staff, box) for _ in range(2)]
    colleague = new_person(db, company=who.company_object_id)
    for p, person in zip(two, (who, colleague)):
        _give(db, staff, person, p)
    pieces.block(db, staff, box, "Los schlecht")
    assert _seen(db, box) == [[(who.company_object_id, [p.object_id for p in two], False)]]
    _tell(db, staff, box, who.company_object_id)
    assert _open(db) == []
    third = _into(db, staff, _found(db, staff, hook), "Drittes")
    _give(db, staff, who, third)
    assert _open(db) == []                                          # aus einem guten Stück: es betrifft ihn nicht


def test_the_one_who_has_it_is_told_also_after_a_resale(db, staff, who, hook):  # noqa: F811
    """Der Händler kaufte es, der Endkunde hat es; umgelagert nach der Sperre geht es mit."""
    p, end = _found(db, staff, hook), party(db, "Endkunde", firm=False)
    _give(db, staff, who, p)
    pieces.block(db, staff, p, "Riss")
    _tell(db, staff, p, who.company_object_id)
    pieces.move_by_hand(db, staff, p, end.object_id, reason="Weiterverkauft")
    assert _seen(db, p) == [[(end.object_id, [p.object_id], False)]] and len(_open(db)) == 1


def test_one_more_found_later_opens_it_again(db, staff, who, hook):  # noqa: F811
    box = _found(db, staff, hook, content="10")
    first, late = _into(db, staff, box), _into(db, staff, box, "Zweites")
    for p in (first, late):
        _give(db, staff, who, p)
    pieces.scrap(db, staff, late, "Verwechselt")
    pieces.block(db, staff, box, "Los schlecht")
    _tell(db, staff, box, who.company_object_id)
    assert _open(db) == []
    pieces.restore(db, staff, late, "Es gibt es noch")
    [r] = recall.at(db, box.object_id)
    assert [(t.object_id, t.informed) for t in r.customers[0].things] == [(first.object_id, True), (late.object_id, False)]
    assert len(_open(db)) == 1 and r.customers[0].note is not None


def test_rented_out_counts(db, staff, who, hook):  # noqa: F811
    p = _found(db, staff, _article(db, staff, "Funkfernsteuerung", asset=True))
    _give(db, staff, who, p)
    pieces.block(db, staff, p, "Bremse")
    assert len(_open(db)) == 1


def _order(db, staff, who):  # noqa: F811
    return make_order(db, staff, content=_flow("existing", good="customer", n=1), customer=who)


@pytest.mark.parametrize("way", ["painter", "loan", "running", "owned", "tester"])
def test_whoever_has_it_is_told_however_it_got_there(db, staff, who, hook, way):  # noqa: F811
    """Eine Regel, kein Raten: jeder Halter ausserhalb. Bug-Form: nur, wen das ERP für einen Kunden hielt."""
    p = _found(db, staff, hook)
    if way == "running":
        pieces.grip(db, staff, _order(db, staff, who), p)
    if way == "owned":
        piece_owner.write(db, staff, p, who.company_object_id)
    if way == "tester":                                             # verkauft, zur Reparatur bei uns, damit beim Prüfer
        first = party(db, "Käufer")
        _give(db, staff, first, p)
        pieces.move_by_hand(db, staff, p, _home(db))
        pieces.grip(db, staff, _order(db, staff, first), p)
    pieces.move_by_hand(db, staff, p, who.object_id, reason="Braucht es heute")
    pieces.block(db, staff, p, "Riss")
    assert _seen(db, p) == [[(who.company_object_id, [p.object_id], False)]]


def test_mounted_at_the_customer_before_the_end(db, staff, who, hook):  # noqa: F811
    box = _found(db, staff, hook, content="10")
    order = make_order(db, staff, customer=who, content=_flow(good="customer", womit=[{"article": hook.object_id, "quantity": "1"}], n=2))
    p, = orders.make(db, staff, order, _article(db, staff, "Kran").object_id, 1)
    steps.done(db, staff, order, 1, p.object_id, scanned=True, used=[UseIn(use=0, pieces=[box.object_id], scanned=True)])
    pieces.move_by_hand(db, staff, p, who.object_id, reason="Montage")
    pieces.block(db, staff, box, "Los schlecht")
    [r] = recall.at(db, box.object_id)
    assert (r.customers[0].who, r.customers[0].things[0].order) == (who.company_object_id, order.id)


def test_someone_from_the_staff_who_bought_it_is_told_but_not_who_works_with_it(db, staff, hook):  # noqa: F811
    buyer = new_person(db, "employee")
    bought, tool = _found(db, staff, hook), _found(db, staff, hook)
    _give(db, staff, buyer, bought)
    pieces.move_by_hand(db, staff, tool, buyer.object_id)
    for p in (bought, tool):
        pieces.block(db, staff, p, "Riss")
    assert _seen(db, bought) == [[(buyer.object_id, [bought.object_id], False)]] and _seen(db, tool) == []


def test_a_rented_device_back_with_us_and_then_at_the_service(db, staff, who):  # noqa: F811
    p, service = _found(db, staff, _article(db, staff, "Funk", asset=True)), party(db, "Service")
    _give(db, staff, who, p)
    pieces.move_by_hand(db, staff, p, _home(db))
    pieces.block(db, staff, p, "Bremse")
    assert _seen(db, p) == []
    pieces.unblock(db, staff, p, "Gut")
    pieces.move_by_hand(db, staff, p, service.object_id, reason="Service")
    pieces.block(db, staff, p, "Bremse")
    assert _seen(db, p) == [[(service.company_object_id, [p.object_id], False)]]           # nie mehr der Mieter


def test_what_went_out_blocked_and_was_sold_on(db, staff, who, hook):  # noqa: F811
    p, end = _found(db, staff, hook), party(db, "Endkunde")
    _give(db, staff, who, p)
    pieces.move_by_hand(db, staff, p, _home(db))
    pieces.block(db, staff, p, "Irreparabel")
    pieces.move_by_hand(db, staff, p, who.object_id, reason="Will es zurück")
    assert _open(db) == []
    pieces.move_by_hand(db, staff, p, end.object_id, reason="Weiterverkauft")
    assert _seen(db, p) == [[(end.company_object_id, [p.object_id], False)]]


def test_split_there_after_he_knew_and_then_sold_on(db, staff, who, hook):  # noqa: F811
    box, end = _found(db, staff, hook, content="10"), party(db, "Endkunde")
    _give(db, staff, who, box)
    articles.release(db, staff, hook, {**articles.draft(db, hook), "spec": ["Neu"]}, "Bricht", None, art.Change("yes", "blocked"))
    _tell(db, staff, hook, who.company_object_id)
    pieces.grip(db, staff, _order(db, staff, who), box)
    three = pieces.split(db, staff, box, "3")
    assert _open(db) == []                                          # vom Ganzen wusste er
    pieces.move_by_hand(db, staff, three, end.object_id, reason="Weiterverkauft")
    assert len(_open(db)) == 1 and (end.company_object_id, [three.object_id], False) in _seen(db, hook)[0]


def test_split_there_from_what_he_got_blocked_is_known_too(db, staff, who, hook):  # noqa: F811
    box = _found(db, staff, hook, content="10")
    _give(db, staff, who, box)
    pieces.move_by_hand(db, staff, box, _home(db))
    articles.release(db, staff, hook, {**articles.draft(db, hook), "spec": ["Neu"]}, "Bricht", None, art.Change("yes", "blocked"))
    pieces.move_by_hand(db, staff, box, who.object_id, reason="Will sie zurück")
    pieces.grip(db, staff, _order(db, staff, who), box)
    pieces.split(db, staff, box, "3")
    assert _open(db) == []


def test_his_own_blocked_piece_back_without_a_word_is_no_news_given(db, staff, who, hook):  # noqa: F811
    p = _found(db, staff, hook)
    piece_owner.write(db, staff, p, who.company_object_id)
    pieces.block(db, staff, p, "Riss")
    pieces.move_by_hand(db, staff, p, who.object_id)
    assert len(_open(db)) == 1


def test_a_repair_order_written_before_it_comes_back_hides_nothing(db, staff, who, hook):  # noqa: F811
    """Gegriffen, aber noch beim Endkunden: es ist nicht bei der Arbeit auswärts."""
    end = party(db, "Endkunde", firm=False)
    p = _found(db, staff, hook)
    _give(db, staff, who, p)
    pieces.move_by_hand(db, staff, p, end.object_id)
    repair = make_order(db, staff, content=_flow("existing", good="customer", n=1), customer=who)
    pieces.grip(db, staff, repair, p)
    pieces.block(db, staff, p, "Riss")
    assert _seen(db, p) == [[(end.object_id, [p.object_id], False)]]


# ── Wann es zu Ende ist ─────────────────────────────────────────────────────────────────────────────

def test_the_grip_for_the_repair_does_not_end_it(db, staff, who, hook):  # noqa: F811
    p = _found(db, staff, hook)
    _give(db, staff, who, p)
    pieces.block(db, staff, p, "Riss")
    key, repair = _open(db)[0].key, _order(db, staff, who)
    pieces.grip(db, staff, repair, p, "Haken tauschen")
    assert [t.key for t in _open(db)] == [key]
    pieces.move_by_hand(db, staff, p, _home(db))
    assert _open(db) == []
    _do(db, staff, repair, p, 1)
    _out(db, staff, repair, p)
    assert _open(db) == []                                          # repariert und gut hinaus


def test_the_crate_is_gone_but_not_what_lies_in_it(db, staff, who, hook):  # noqa: F811
    p, crate = _found(db, staff, hook), _found(db, staff, _article(db, staff, "Kiste", asset=True))
    pieces.move_by_hand(db, staff, p, crate.object_id)
    _give(db, staff, who, crate)
    pieces.scrap(db, staff, crate, "Kiste entsorgt")
    pieces.block(db, staff, p, "Riss")
    assert _seen(db, p) == [[(who.company_object_id, [p.object_id], False)]]


def test_piece_and_version_blocked_is_said_once(db, staff, who, hook):  # noqa: F811
    p, other = _found(db, staff, hook), _found(db, staff, hook)
    for x in (p, other):
        _give(db, staff, who, x)
    articles.release(db, staff, hook, {**articles.draft(db, hook), "spec": ["Neu"]}, "Bricht", None, art.Change("yes", "blocked"))
    pieces.block(db, staff, p, "Riss")
    assert _seen(db, hook) == [[(who.company_object_id, [other.object_id], False)]]
    assert _seen(db, p) == [[(who.company_object_id, [p.object_id], False)]]


def test_what_came_while_he_was_called_stays_open(db, staff, who, hook):  # noqa: F811
    box = _found(db, staff, hook, content="10")
    a, b = _into(db, staff, box), _into(db, staff, box)
    for p in (a, b):
        _give(db, staff, who, p)
    pieces.block(db, staff, box, "Los")
    _tell(db, staff, box, who.company_object_id, seen=[a.object_id])
    assert len(_open(db)) == 1
    with pytest.raises(Conflict) as e:
        _tell(db, staff, box, who.company_object_id, seen=[a.object_id])
    assert e.value.field == "things"


def test_lifted_ends_it_and_a_new_block_asks_anew(db, staff, who, hook):  # noqa: F811
    p = _found(db, staff, hook)
    _give(db, staff, who, p)
    pieces.block(db, staff, p, "Riss")
    first = _open(db)[0].key
    _tell(db, staff, p, who.company_object_id)
    pieces.unblock(db, staff, p, "Doch gut")
    assert _seen(db, p) == []
    pieces.block(db, staff, p, "Doch ein Riss")
    [t] = _open(db)
    assert t.key != first


@pytest.mark.parametrize("way", ["back", "scrapped"])
def test_back_or_scrapped_calls_nobody(db, staff, who, hook, way):  # noqa: F811
    p = _found(db, staff, hook)
    _give(db, staff, who, p)
    pieces.block(db, staff, p, "Riss")
    if way == "scrapped":
        pieces.scrap(db, staff, p, "Kunde hat es entsorgt")
    else:
        pieces.move_by_hand(db, staff, p, _home(db))
    assert _open(db) == [] and _seen(db, p) == []


def test_what_went_out_blocked_is_known(db, staff, who, hook):  # noqa: F811
    p = _found(db, staff, hook)
    _give(db, staff, who, p)
    pieces.move_by_hand(db, staff, p, _home(db))
    pieces.block(db, staff, p, "Irreparabel")
    pieces.move_by_hand(db, staff, p, who.object_id, reason="Will es zurück")
    assert _open(db) == []


# ── Zusammen sperren ────────────────────────────────────────────────────────────────────────────────

def test_split_parts_are_offered_and_blocked_together_as_one(db, staff, who, hook):  # noqa: F811
    box = _found(db, staff, hook, content="100")
    out = pieces.split(db, staff, box, "30")
    deep = pieces.split(db, staff, out, "5")
    left = pieces.split(db, staff, box, "3")
    _give(db, staff, who, out)
    seen = route.view(db, box, staff)
    assert [(r.object_id, r.outside) for r in seen.related] == [(out.object_id, True), (deep.object_id, False), (left.object_id, False)]
    assert seen.related[0].place.object_id == who.company_object_id
    route.block_piece(box.object_id, BlockIn(reason="Los schlecht", also=[out.object_id]), db, staff)
    assert [pieces.seen(db, p).state for p in (box, out, deep, left)] == ["blocked", "blocked", "free", "free"]
    [t] = _open(db)
    assert t.object_id == box.object_id and _seen(db, box) == _seen(db, out) == [[(who.company_object_id, [out.object_id], False)]]
    with pytest.raises(Conflict) as e:
        pieces.block(db, staff, deep, "Auch", also=[out.object_id])
    assert e.value.field == "also" and pieces.seen(db, deep).state == "free"
    pieces.unblock(db, staff, box, "Der Rest ist gut")              # die Sperre des anderen gilt weiter, unter derselben Nummer
    [now] = _open(db)
    assert (now.key, now.object_id) == (t.key, out.object_id)


def test_a_part_taken_out_of_a_device_carries_the_block_of_its_lot(db, staff, who, hook):  # noqa: F811
    """Vor der Sperre ausgebaut steht es zur Wahl, danach ist es gesperrt. Bug-Form: ein freies, verkäufliches Stück."""
    box = _found(db, staff, hook, content="10")
    parts = []
    for blocked in (False, True):
        device = _into(db, staff, box)
        if blocked:
            assert parts[0].id in [p.id for p in pieces.related(db, box)]
            pieces.block(db, staff, box, "Los schlecht")
        order = make_order(db, staff, content=_flow("existing", good="stock", n=1))
        [use] = removals.inside(db, device)
        parts += removals.start(db, staff, order, device.object_id, [{"use": use.use.id}])
    assert pieces.mark_of(db, parts[0]) is None
    assert pieces.mark_of(db, parts[1]).with_id == pieces.mark_of(db, box).id


def test_the_release_says_whom_it_calls_back(db, staff, who, hook):  # noqa: F811
    for _ in range(2):
        _give(db, staff, who, _found(db, staff, hook))
    draft = {**articles.draft(db, hook), "spec": ["Neu"]}
    said = [articles.check(db, staff, hook, draft, "Bricht", art.Change("yes", w)).recall for w in ("blocked", "use_up")]
    assert said == ["2 Stück sind draussen bei einem Empfänger.", None]


def test_the_same_lot_is_offered(db, staff):  # noqa: F811
    found = _article(db, staff, "Bolzen", trace="lot")
    a, b = pieces.receive(db, staff, found, pieces.Incoming(origin="supplier", count=2, lot="L7", party=party(db, "L").object_id,
                                                            certificate=_certificate(db, staff).object_id))
    assert [p.id for p in pieces.related(db, a)] == [b.id]
    pieces.block(db, staff, b, "Riss")
    assert pieces.related(db, a) == []


def test_split_in_an_order_is_the_same_block(db, staff, hook):  # noqa: F811
    box = _found(db, staff, hook, content="10")
    order = make_order(db, staff, content=_flow("existing", n=1))
    pieces.grip(db, staff, order, box)
    pieces.block(db, staff, box, "3 schlecht")
    three = pieces.split(db, staff, box, "3")
    assert pieces.mark_of(db, three).with_id == pieces.mark_of(db, box).id


# ── Reparatur nach dem Rückruf (T10) ────────────────────────────────────────────────────────────────

def test_a_delivered_device_of_a_blocked_version_comes_in_for_repair(db, staff, who, hook):  # noqa: F811
    sold, stock = _found(db, staff, hook), _found(db, staff, hook)
    _give(db, staff, who, sold)
    articles.release(db, staff, hook, {**articles.draft(db, hook), "spec": ["Neu"]}, "Bricht", None, art.Change("yes", "blocked"))
    pieces.move_by_hand(db, staff, sold, _home(db))
    repair = make_order(db, staff, content=_flow("existing", good="customer", n=1), customer=who)
    with pytest.raises(Conflict) as e:
        pieces.grip(db, staff, repair, stock)
    assert e.value.code == "gate_T10"
    pieces.grip(db, staff, repair, sold)
    _do(db, staff, repair, sold, 1)
    _out(db, staff, repair, sold, risk="Haken getauscht")
    assert _open(db) == []


def _shelf(db, staff):  # noqa: F811
    return make_order(db, staff, content=_flow("existing", good="stock", n=1))


@pytest.mark.parametrize("way", ["scrapped", "gripped"])
def test_the_bad_lot_stays_bad_until_someone_lifts_it(db, staff, who, hook, way):  # noqa: F811
    """Der Rest im Schrott oder zum Aussortieren gegriffen: der Rückruf bleibt, und der ausgebaute Haken ist gesperrt."""
    box = _found(db, staff, hook, content="10")
    device = _into(db, staff, box)
    _give(db, staff, who, device)
    pieces.block(db, staff, box, "Los schlecht")
    if way == "scrapped":
        pieces.scrap(db, staff, box, "Rest entsorgt")
    else:
        pieces.grip(db, staff, _shelf(db, staff), box, "Aussortieren")
    assert len(_open(db)) == 1
    pieces.move_by_hand(db, staff, device, _home(db))
    [use] = removals.inside(db, device)
    [out] = removals.start(db, staff, _shelf(db, staff), device.object_id, [{"use": use.use.id}])
    assert pieces.seen(db, out).facts.mark == "blocked"


def test_sorted_and_good_again_only_what_was_taken_before_counts(db, staff, who, hook):  # noqa: F811
    box = _found(db, staff, hook, content="10")
    old, late = _into(db, staff, box), _into(db, staff, box, "Später")
    _give(db, staff, who, old)
    pieces.block(db, staff, box, "Los")
    order = _shelf(db, staff)
    pieces.grip(db, staff, order, box, "Aussortieren")
    _do(db, staff, order, box, 1)
    finish.finish(db, staff, order, box.object_id, "stock", scanned=True)
    new = _into(db, staff, box, "Neues")
    [use] = removals.inside(db, new)
    [out] = removals.start(db, staff, _shelf(db, staff), new.object_id, [{"use": use.use.id}])
    assert pieces.seen(db, out).facts.mark != "blocked"              # aus dem Guten
    _give(db, staff, party(db, "Zweiter"), _into(db, staff, box, "Zweites"))
    assert _seen(db, box) == [[(who.company_object_id, [old.object_id], False)]]
    third = party(db, "Dritter")
    _give(db, staff, third, late)                                   # vorher gebaut, nachher geliefert: der Haken ist aus dem Schlechten
    assert {(c, *n) for c, n, _ in _seen(db, box)[0]} == {(who.company_object_id, old.object_id), (third.company_object_id, late.object_id)}


def test_a_false_alarm_is_lifted_after_the_grip_by_a_second_person(db, staff, who):  # noqa: F811
    found = _article(db, staff, "Traverse", safety=True)
    p, = pieces.receive(db, staff, found, pieces.Incoming(origin="found", reason="Bestand", certificate=_certificate(db, staff).object_id))
    order = _order(db, staff, who)
    pieces.grip(db, staff, order, p)
    _do(db, staff, order, p, 1)
    _out(db, staff, order, p, risk="Der Kunde prüft selbst")
    second = new_person(db, "admin")
    pieces.block(db, staff, p, "Riss")
    [r] = recalls.get_recalls(p.object_id, db, second)
    assert not r.may_clear                                          # gesperrt: dort hebt man die Sperre auf
    with pytest.raises(Conflict):
        pieces.clear(db, second, p, "Fehlalarm")
    pieces.grip(db, second, _order(db, staff, who), p, "Ansehen")
    state = pieces.seen(db, p).state
    assert [recalls.get_recalls(p.object_id, db, x)[0].clear_problem is None for x in (staff, second)] == [False, True]
    with pytest.raises(Rejected):
        pieces.clear(db, staff, p, "Fehlalarm")
    assert recalls.clear(p.object_id, RecallClearIn(block=r.block, reason="Fehlalarm"), db, second) == []
    assert _open(db) == [] and pieces.seen(db, p).state == state


def test_someone_from_the_staff_with_our_firm_is_told(db, staff, hook):  # noqa: F811
    buyer = new_person(db, "employee", company=_home(db))
    p = _found(db, staff, hook)
    _give(db, staff, buyer, p)
    pieces.block(db, staff, p, "Riss")
    _tell(db, staff, p, buyer.object_id)
    assert _open(db) == []


def test_each_block_is_its_own(db, staff, who, hook):  # noqa: F811
    """Die neue Sperre aufgehoben: der ältere Rückruf bleibt, mit seinem eigenen Grund – und lässt sich für sich aufheben."""
    box = _found(db, staff, hook, content="10")
    _give(db, staff, who, _into(db, staff, box))
    pieces.block(db, staff, box, "Los schlecht")
    order = _shelf(db, staff)
    pieces.grip(db, staff, order, box, "Aussortieren")
    _do(db, staff, order, box, 1)
    finish.finish(db, staff, order, box.object_id, "stock", scanned=True)
    pieces.block(db, staff, box, "Etikette falsch")
    pieces.unblock(db, staff, box, "Etikette ersetzt")
    [r] = recalls.get_recalls(box.object_id, db, staff)
    assert r.reason == "Los schlecht" and r.may_clear and pieces.seen(db, box).free
    pieces.clear(db, staff, box, "Fehlalarm", int(r.block))
    assert _open(db) == []


def test_only_the_office_lifts_a_recall(db, staff, who, hook):  # noqa: F811
    smith = new_person(db, "employee")
    smith.competences = ["Bauen"]
    box = _found(db, staff, hook, content="10")
    _give(db, staff, who, _into(db, staff, box))
    pieces.block(db, staff, box, "Los")
    pieces.scrap(db, staff, box, "Weg")
    assert [recalls.get_recalls(box.object_id, db, x)[0].may_clear for x in (staff, smith)] == [True, False]
    with pytest.raises(Forbidden):
        pieces.clear(db, smith, box, "Stört")


def test_let_go_is_blocked_again_with_the_same_reason(db, staff, hook):  # noqa: F811
    box = _found(db, staff, hook, content="10")
    pieces.block(db, staff, box, "Los")
    order = _shelf(db, staff)
    pieces.grip(db, staff, order, box, "Falsch gegriffen")
    pieces.let_go(db, staff, order, box)
    assert pieces.mark_reason(db, box) == "Los" and len(pieces.standing(db, box.id)) == 1


def _sorted(db, staff, box):  # noqa: F811
    order = _shelf(db, staff)
    pieces.grip(db, staff, order, box, "Aussortieren")
    _do(db, staff, order, box, 1)
    return order, finish.finish(db, staff, order, box.object_id, "stock", scanned=True)


def test_lifting_one_block_shows_the_one_below_and_clearing_ends_only_one(db, staff, hook):  # noqa: F811
    box = _found(db, staff, hook, content="10")
    pieces.block(db, staff, box, "Los")
    order = _shelf(db, staff)
    pieces.grip(db, staff, order, box, "Ansehen")
    pieces.block(db, staff, box, "Etikette")
    pieces.let_go(db, staff, order, box)
    pieces.unblock(db, staff, box, "Etikette ersetzt")
    assert pieces.mark_reason(db, box) == "Los"
    _sorted(db, staff, box)
    pieces.block(db, staff, box, "Rost")
    _sorted(db, staff, box)
    pieces.clear(db, staff, box, "Fehlalarm", pieces.standing(db, box.id)[0].mark_id)
    assert [b.reason for b in pieces.standing(db, box.id)] == ["Rost"]


def test_a_good_end_taken_back_blocks_what_came_from_it(db, staff, hook):  # noqa: F811
    box = _found(db, staff, hook, content="10")
    pieces.block(db, staff, box, "Los")
    order, row = _sorted(db, staff, box)
    child = pieces.split(db, staff, box, "3")
    assert pieces.seen(db, child).free
    with db.begin_nested() as sp:
        pieces.scrap(db, staff, child, "Weg")
        with pytest.raises(Conflict, match="Zuerst dort zurücknehmen"):         # an ihm liesse sich nichts mehr sperren
            finish.undo(db, staff, order, row.id, "Vertippt")
        sp.rollback()
    finish.undo(db, staff, order, row.id, "Vertippt")
    assert pieces.mark_reason(db, child) == "Los"


def test_a_part_scrapped_inside_its_device_is_refused_with_a_sentence(db, staff, hook):  # noqa: F811
    part = _found(db, staff, hook)
    device = _into(db, staff, part)
    pieces.scrap(db, staff, part, "Weg")
    [use] = removals.inside(db, device)
    with pytest.raises(Conflict, match="verschrottet"):
        removals.start(db, staff, _shelf(db, staff), device.object_id, [{"use": use.use.id}])


def _smith(db):  # noqa: F811
    smith = new_person(db, "employee")
    smith.competences = ["Bauen"]
    return smith


def test_lifting_a_block_that_ends_an_open_recall_is_for_the_office(db, staff, who, hook):  # noqa: F811
    """Auskunft und Tor aus einer Regel; sind alle informiert oder ist nichts draussen, hebt sie jeder mit Grund auf."""
    smith, home = _smith(db), _found(db, staff, hook)
    pieces.block(db, staff, home, "Kratzer")
    assert route.get_piece(home.object_id, db, smith).may_unblock          # nichts draussen
    pieces.unblock(db, smith, home, "Poliert")
    box = _found(db, staff, hook, content="10")
    _give(db, staff, who, _into(db, staff, box))
    pieces.block(db, staff, box, "Los")
    seen = route.get_piece(box.object_id, db, smith)
    assert not seen.may_unblock and "Büro" in seen.unblock_problem
    with pytest.raises(Forbidden, match="Büro"):
        pieces.unblock(db, smith, box, "Gut")
    assert pieces.mark_reason(db, box) == "Los" and route.get_piece(box.object_id, db, staff).may_unblock
    _tell(db, staff, box, who.company_object_id)
    assert route.get_piece(box.object_id, db, smith).may_unblock
    pieces.unblock(db, smith, box, "Gut")


def test_gripping_for_work_does_not_need_the_office(db, staff, who, hook):  # noqa: F811
    p = _found(db, staff, hook)
    _give(db, staff, who, p)
    pieces.block(db, staff, p, "Riss")
    pieces.grip(db, _smith(db), _order(db, staff, who), p, "Reparieren")
    assert len(_open(db)) == 1


def test_a_corrected_finding_does_not_end_an_open_recall(db, staff, who):  # noqa: F811
    """Berichtigen hebt die Sperre mit auf – ausser es ist noch jemand zu informieren: dann ist es eine Aufgabe fürs Büro."""
    smith = _smith(db)
    order, (p,) = c9._order(db, staff, c9.flow(first_checks=(c9.STOP,)), article=c9.PART)
    pieces.move_by_hand(db, staff, p, who.object_id, reason="Montage")
    steps.done(db, smith, order, 1, p.object_id, scanned=True, answers=[c9.ok(0, False)])
    assert len(_open(db)) == 1
    c9._correct(db, smith, order)
    assert pieces.seen(db, p).facts.mark == "blocked"
    task = c9._task(db, p)
    assert tasks.may(staff, task) and not tasks.may(smith, task)
    [row] = [x for x in steps.view(db, smith, order).pieces if x.object_id == p.object_id]
    assert row.release_waits and "Büro" in row.release_problem
    pieces.unblock(db, staff, p, "Nachgemessen")
    assert _open(db) == [] and c9._task(db, p) is None


def test_taking_a_good_end_back_concerns_only_what_it_made_good(db, staff, who, hook):  # noqa: F811
    """Eine früher gut abgeschlossene Sperre hält das Zurücknehmen nicht auf; eine spätere trifft nicht, was vorher sauber abging."""
    box = _found(db, staff, hook, content="10")
    pieces.block(db, staff, box, "Los")
    _sorted(db, staff, box)
    order, row = _sorted(db, staff, box)
    pieces.scrap(db, staff, pieces.split(db, staff, box, "3"), "Weg")
    clean = pieces.split(db, staff, box, "2")
    _give(db, staff, who, clean)
    pieces.block(db, staff, box, "Kiste nass")
    finish.undo(db, staff, order, row.id, "Vertippt")
    assert pieces.seen(db, clean).facts.mark != "blocked" and _open(db) == []


class _World:
    """Eine zufällige Folge und, getrennt vom Dienst gerechnet, welches Stück gesperrt ist und wer davon wissen müsste."""

    STEPS = ("block", "block", "grip", "grip", "let_go", "finish", "finish", "undo", "undo", "build", "scrap", "restore", "move", "move", "move",
             "remove", "split", "split", "unblock", "clear")

    def __init__(self, db, staff, hook, seed):  # noqa: F811
        self.db, self.staff, self.dice, self.n, self.now = db, staff, random.Random(seed), 0, 0
        self.box = _found(db, staff, hook, content="20")
        self.holders = [party(db, n) for n in ("Hof", "Seil")]
        self.made: dict[int, tuple[object, int, int]] = {}          # Gerät → (Gerät, woraus, wann)
        self.loose = {self.box.id: self.box}                        # Dose, Abgeteiltes, Ausgebautes
        self.bad: dict[int, dict[int, int | None]] = {}             # Stück → Sperre (die Nummer) → seit wann gut abgeschlossen
        self.top: dict[int, int] = {}                               # Stück → die Sperre, die es jetzt sperrt
        self.heirs: list[tuple[int, int, int]] = []                 # (woraus, Stück, wann genommen)
        self.done: dict[int, tuple] = {}                            # Stück → der letzte gute Schluss
        self.known: set[tuple[int, int, int]] = set()               # (Sperre, Empfänger, Ding)
        self.gone: set[int] = set()
        self.log: list[str] = []
        for _ in range(2):
            self.build(self.box)

    def at(self, p):
        nr = pieces._latest_holders(self.db, [p.id])[p.id]
        return next((h for h in self.holders if h.object_id == nr), None)

    def causes(self, p):
        """Welche Sperren an diesem Ding hängen: die eigenen, solange es nicht gut ist, und die dessen, woraus es kam, bevor das gut war."""
        own = {c for c, good in self.bad.get(p.id, {}).items() if good is None}
        _, src, taken = self.made.get(p.id, (None, 0, 0))
        return own | {c for c, good in self.bad.get(src, {}).items() if good is None or taken < good}

    def there(self, p):
        """Ist davon noch etwas da – nicht verschrottet, nicht verbaut?"""
        return p.id not in self.gone and p.content > pieces.taken(self.db, [p.id]).get(p.id, 0)

    def things(self):
        return [*self.loose.values(), *(d for d, *_ in self.made.values())]

    def order(self, p):
        nr = pieces.running_order(self.db, p.object_id)
        return self.db.query(Order).filter(Order.object_id == nr).one() if nr else None

    def again(self, p):
        """Nicht in Arbeit und nicht gut: es ist gesperrt."""
        rest = [c for c, good in self.bad.get(p.id, {}).items() if good is None]
        if rest and p.id not in self.top and p.id not in self.gone and self.order(p) is None:
            self.top[p.id] = max(rest)

    def fits(self, what, p):
        """Kommt der Schritt an diesem Stück in Frage? – sonst wäre fast jeder eine Abweisung."""
        if what == "restore" or p.id in self.gone:
            return what == "restore" and p.id in self.gone
        if what in ("undo", "finish", "let_go"):
            return p.id in self.done if what == "undo" else self.order(p) is not None and (what == "let_go" or p.id not in self.top)
        if what in ("block", "unblock"):
            return (p.id in self.top) == (what == "unblock")
        return True

    def step(self):
        self.now += 1
        for _ in range(8):                                          # bis einer gelingt
            what = self.dice.choice(self.STEPS)
            if not (rows := [p for p in [*self.things(), *[self.box] * 3] if self.fits(what, p)]):     # an der Dose hängt das meiste
                continue
            p = self.dice.choice(rows)
            try:
                with self.db.begin_nested():
                    done = getattr(self, what)(p)
            except Rejected:
                continue
            if done is not False:
                self.log.append(f"{what} {p.object_id}")
                return

    def block(self, p):
        pieces.block(self.db, self.staff, p, f"Grund {self.n + 1}")
        self.n += 1
        self.bad.setdefault(p.id, {})[self.n] = None
        self.top[p.id] = self.n

    def grip(self, p):
        pieces.grip(self.db, self.staff, _shelf(self.db, self.staff), p, "Ansehen")
        self.top.pop(p.id, None)

    def let_go(self, p):
        if (order := self.order(p)) is None:
            return False
        pieces.let_go(self.db, self.staff, order, p)
        self.again(p)

    def finish(self, p):
        if (order := self.order(p)) is None:
            return False
        try:
            with self.db.begin_nested():
                _do(self.db, self.staff, order, p, 1)
        except Rejected:                                            # schon erledigt: der Schluss war zurückgenommen
            pass
        row = finish.finish(self.db, self.staff, order, p.object_id, "stock", scanned=True)
        new = [c for c, good in self.bad.get(p.id, {}).items() if good is None]
        self.bad.setdefault(p.id, {}).update(dict.fromkeys(new, self.now))
        self.done[p.id] = (order, row.id, new, self.now)
        self.known = {k for k in self.known if k[2] != p.object_id}

    def undo(self, p):
        if p.id not in self.done:
            return False
        order, row, was, when = self.done[p.id]
        try:
            finish.undo(self.db, self.staff, order, row, "Vertippt")
        except Rejected as e:                                       # nie grundlos: nur, was DIESER Schluss gut machte, wäre wieder gesperrt
            assert "seither davon" not in str(e.detail) or was and self.gone & self._offspring(p.id, when), (self.log, p.object_id, e.detail)
            raise
        del self.done[p.id]
        self.bad[p.id].update({c: None for c in was if c in self.bad[p.id]})
        todo = [(p.id, when)]
        while todo:                                                 # was seither davon kam, kam doch aus dem Schlechten
            whole, since = todo.pop()
            for src, part, taken in list(self.heirs):
                if src == whole and taken > since:
                    self._inherit(whole, part, taken, was)
                    todo.append((part, since))

    def _offspring(self, whole, since):
        new = {part for src, part, taken in self.heirs if src == whole and taken > since}
        return new.union(*(self._offspring(i, since) for i in new))

    def _inherit(self, whole, part, taken, only=None):
        new = {c: None for c, good in self.bad.get(whole, {}).items()
               if (good is None or taken < good) and c not in self.bad.get(part, {}) and (only is None or c in only)}
        self.bad.setdefault(part, {}).update(new)
        if new:
            self.top[part] = max(new)

    def build(self, p):
        if p.id not in self.loose or len(self.made) > 5:
            return False
        d = _into(self.db, self.staff, p)
        self.made[d.id] = (d, p.id, self.now)

    def scrap(self, p):
        pieces.scrap(self.db, self.staff, p, "Weg")
        self.gone.add(p.id)

    def restore(self, p):
        pieces.restore(self.db, self.staff, p, "Doch da")
        self.gone.discard(p.id)
        self.again(p)

    def move(self, p):
        to = self.dice.choice([None, *self.holders])
        before = self.at(p)
        pieces.move_by_hand(self.db, self.staff, p, to.object_id if to else _home(self.db), reason="Braucht es")
        self.known = {k for k in self.known if k[2] != p.object_id}
        if to is not None and before is None:                       # von uns, gesperrt, mit Grund: von DIESER Sperre weiss er
            src = self.made.get(p.id, (None, 0))[1]
            told = {self.top[i] for i in (p.id, src) if i in self.top and i not in self.gone} & self.causes(p)
            self.known |= {(c, to.company_object_id, p.object_id) for c in told}

    def remove(self, p):
        _, src, taken = self.made.get(p.id, (None, 0, 0))
        if not src:
            return False
        [use] = removals.inside(self.db, p)
        [out] = removals.start(self.db, self.staff, _shelf(self.db, self.staff), p.object_id, [{"use": use.use.id}])
        self.made[p.id] = (p, 0, 0)
        if out.id == src:                                           # es steckte ganz darin
            if any(good is None for good in self.bad.get(src, {}).values()) and src not in self.top:
                self.top[src] = max(c for c, good in self.bad[src].items() if good is None)
            return None
        self.loose[out.id] = out
        self.heirs.append((src, out.id, taken))
        self._inherit(src, out.id, taken)

    def split(self, p):
        if p.id not in self.loose:
            return False
        child = pieces.split(self.db, self.staff, p, "1")
        self.loose[child.id] = child
        self.heirs.append((p.id, child.id, self.now))
        self._inherit(p.id, child.id, self.now)
        self.known |= {(c, who, child.object_id) for c, who, nr in self.known if nr == p.object_id}     # er ging als Teil des Ganzen hinaus

    def unblock(self, p):
        pieces.unblock(self.db, self.staff, p, "Gut")
        self.bad[p.id].pop(self.top.pop(p.id))
        self.again(p)

    def clear(self, p):
        pieces.clear(self.db, self.staff, p, "Fehlalarm")           # die jüngste, die es nicht eben sperrt
        now = self.top.get(p.id) if p.id not in self.gone else None
        self.bad[p.id].pop(c := max(c for c in self.bad[p.id] if c != now))
        if self.top.get(p.id) == c:                                 # im Schrott: käme es zurück, wäre es davon frei
            del self.top[p.id]

    def check(self):
        for p in self.things():
            if p.id not in self.gone:
                assert (pieces.seen(self.db, p).facts.mark == "blocked") == (p.id in self.top), (self.log, p.object_id, self.bad.get(p.id))
                if p.id in self.top:
                    assert pieces.mark_reason(self.db, p) == f"Grund {self.top[p.id]}", (self.log, p.object_id)
        want = {(f"Grund {c}", self.at(p).company_object_id, p.object_id) for p in self.things() if self.at(p) is not None and self.there(p)
                for c in self.causes(p) if (c, self.at(p).company_object_id, p.object_id) not in self.known}
        got = {(r.block.reason, c.who, t.object_id) for r in recall.every(self.db) for c in r.customers for t in c.things if not t.informed}
        assert want == got, (" ".join(self.log), "fehlt", want - got, "zu viel", got - want)


@pytest.mark.parametrize("seed", range(12))
def test_whatever_happens_nobody_is_forgotten_and_every_task_can_end(db, staff, hook, seed):  # noqa: F811
    """Die Invariante über zufällige Folgen; danach endet jede Aufgabe, bald durch «Informiert», bald durch Aufheben."""
    w = _World(db, staff, hook, seed)
    for _ in range(40):
        w.step()
        w.check()
    for _ in range(40):
        if not (open_ := [r for r in recall.every(db) if r.open]):
            break
        r = open_[0]
        p = pieces.get(db, r.block.object_id)
        if seed % 2:
            _tell(db, staff, p, next(c.who for c in r.customers if not c.informed), block=r.block.key)
            continue
        for p in [pieces.get(db, nr) for nr in r.block.places]:
            if pieces.mark_reason(db, p) == r.block.reason:
                pieces.unblock(db, staff, p, "Gut")
            else:
                pieces.clear(db, staff, p, "Fehlalarm", r.block.mark_id)
    assert _open(db) == [], w.log


# ── Was die Seite zeigt ─────────────────────────────────────────────────────────────────────────────

def test_the_list_names_the_customer_his_devices_and_whom_to_call(db, staff, who, hook):  # noqa: F811
    who.phone = "+41 79 000 00 00"
    box, other = _found(db, staff, hook, content="10"), party(db, "Seilbahn")
    device, second = _into(db, staff, box), _into(db, staff, box)
    order = _give(db, staff, who, device)
    _give(db, staff, other, second)
    pieces.block(db, staff, box, "Los schlecht")
    [r] = recalls.get_recalls(box.object_id, db, staff)
    c = next(c for c in r.customers if c.customer.object_id == who.company_object_id)
    assert (r.here, r.sentence, r.stand) == (True, "2 Stück sind draussen bei 2 Empfängern.", "0 von 2 informiert")
    assert (c.contact.object_id, c.phone, c.things[0].order.object_id) == (who.object_id, who.phone, order.object_id)
    [r] = recalls.inform(box.object_id, InformedIn(block=r.block, customer=c.customer.object_id, things=[t.object_id for t in c.things], how="phone"), db, staff)
    c = next(c for c in r.customers if c.informed)
    assert (r.stand, c.note.by.object_id, r.inform_problem) == ("1 von 2 informiert", staff.object_id, None)
    [seen] = recalls.get_recalls(device.object_id, db, staff)       # am Gerät: nur sein Kunde und es selbst
    assert (seen.here, [x.customer.object_id for x in seen.customers]) == (False, [who.company_object_id])
    [r] = recalls.undo(box.object_id, InformedUndoIn(id=c.note.id), db, staff)
    assert r.stand == "0 von 2 informiert"


# ── Rechte, Verlauf, Tempo ──────────────────────────────────────────────────────────────────────────

def test_only_the_office_sets_it_and_never_the_ai(db, staff, who, hook):  # noqa: F811
    p = _found(db, staff, hook)
    _give(db, staff, who, p)
    pieces.block(db, staff, p, "Riss")
    smith = new_person(db, "employee")
    smith.competences = ["Bauen"]
    [t] = _open(db)
    assert not tasks.may(smith, t) and tasks.may(staff, t)
    with pytest.raises(Forbidden):
        _tell(db, smith, p, who.company_object_id)
    with pytest.raises(Invalid) as e:
        _tell(db, staff, p, who.company_object_id, how="fax")
    assert e.value.field == "how"
    _tell(db, staff, p, who.company_object_id)
    with pytest.raises(Conflict):
        _tell(db, staff, p, who.company_object_id)
    assert not any("/recalls/" in o.path for o in handgriff.operations())


def test_the_task_can_be_taken_and_stays_while_the_count_grows(db, staff, hook):  # noqa: F811
    box = _found(db, staff, hook, content="10")
    firms = [party(db, n) for n in ("Hof", "Seilbahn")]
    for f in firms:
        _give(db, staff, f, _into(db, staff, box))
    pieces.block(db, staff, box, "Los schlecht")
    db.flush()
    [t] = _open(db)
    tasks.take(db, staff, t.key)
    _tell(db, staff, box, firms[0].company_object_id)
    mine = tasks.view(db, staff).mine
    assert mine.key == t.key and mine.what == "Rückruf | Kranhaken 5 t, 1 von 2 informiert"


def test_it_stands_in_the_history_and_never_changes(db, staff, who, hook):  # noqa: F811
    p = _found(db, staff, hook)
    _give(db, staff, who, p)
    pieces.block(db, staff, p, "Riss")
    row = _tell(db, staff, p, who.company_object_id, note="Weiss es")
    assert db.execute(text("SELECT object_id FROM log WHERE table_name = 'recall_notes' ORDER BY id DESC LIMIT 1")).scalar() == p.object_id
    with pytest.raises(DBAPIError):
        row.note = "Anders"
        db.flush()


def test_two_hundred_pieces_out_stay_quick(db, staff, hook, monkeypatch):  # noqa: F811
    """Je Ebene eine Handvoll Abfragen, nie je Stück."""
    conn, box = db.connection(), _found(db, staff, hook, content="500")
    carrier, counts, who = _article(db, staff, "Gerät"), [], None
    pieces.block(db, staff, box, "Los schlecht")
    monkeypatch.setattr(recall.dr, "trip", lambda stays, real=recall.dr.trip: (t := real(stays)) and (NEVER, t[1]))
    for n in (1, 199):
        order = make_order(db, staff, content=_flow(good="customer", n=1), customer=who)
        who = db.query(UserProfile).filter(UserProfile.object_id == order.party_object_id).one()
        for p in orders.make(db, staff, order, carrier.object_id, n):         # wie der Schluss es schreibt, ohne ihn 200-mal zu rechnen
            f = StepFact(order_id=order.id, step=1, piece_id=p.id, kind="done", scanned=True, created_by=staff.id)
            db.add(f)
            db.flush()
            db.add_all([StepUse(fact_id=f.id, order_id=order.id, use=0, piece_id=box.id, quantity=1, scanned=True),
                        PieceMove(piece_id=p.id, holder_object_id=who.object_id, created_by=staff.id),
                        OrderFinish(order_id=order.id, piece_id=p.id, outcome="good", target="customer", day=clock.today(), scanned=True)])
        db.flush()
        seen: list[int] = []
        event.listen(conn, "before_cursor_execute", spy := lambda *a, seen=seen: seen.append(1))
        start = time.perf_counter()
        [r] = recall.at(db, box.object_id)
        took = time.perf_counter() - start
        event.remove(conn, "before_cursor_execute", spy)
        counts.append(len(seen))
    assert r.count == 200 and counts[0] == counts[1] and took < 1, (r.count, counts, took)
