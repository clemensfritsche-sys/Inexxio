"""«Schritt dazu, nur hier» (R86, U138): ein Schritt, der nur in diesem Auftrag gilt – mit fester Nummer, und keiner verrutscht.

Zuletzt eine zufällige Folge: kein «erledigt» steht je an einem anderen Schritt als dort, wo es gemacht wurde, ein abgeschlossenes
Stück ändert sich nicht, und ein Auftrag ohne Zusatz zeigt genau dasselbe wie vorher."""

from __future__ import annotations

import random

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.domain import article as art
from app.domain import steps as ds
from app.domain import template as tpl
from app.domain.errors import Conflict, Invalid, Rejected
from app.models import OrderDeviation, StepFact
from app.schemas.money import AcceptIn, CancelIn, LineIn
from app.schemas.step import AddIn, BillIn
from app.services import (articles, checking, credits, documents, finish, finish_papers, going_out, handgriff, money, offers, order_status,
                          orders, pieces, planning, proposal_view, step_added, step_documents, steps, supply, tasks)
from tests.test_e11_pruefen import _old_order, _order, _today, db, flow, ok, painter, staff, welder  # noqa: F401 – Fixtures
from tests import test_unterlagen_am_schritt as papers
from tests.test_geld import make_order

NEW = {"what": "Verstärkung", "who": ["Schweissen"]}
GOOD = {"ask": "Naht i. O.?", "form": "yesno", "expect": True, "by": "doer", "if_bad": "rework", "rework_max": 1}


def _three(**kw):
    return tpl.clean({"billing": "none", "start": {"pieces": "existing"}, "finish": {"good": "stock"}, "steps": [
        {"what": w, "who": ["Bauen"], "where": "here", "sometimes": False} for w in "ABC"], **kw})


def _add(db, who, order, after, step=NEW, reason="Riss am Träger", money=False):  # noqa: F811
    return step_added.add(db, who, order, AddIn(after=after, step=step, reason=reason, money=money)).step


def _do(db, who, order, p, *ns, **kw):  # noqa: F811
    for n in ns:
        steps.done(db, who, order, n, p.object_id if p else None, scanned=True, **kw)


def _line(db, who, order):  # noqa: F811
    return [(s.n, s.place, s.what) for s in steps.view(db, who, order).steps]


def _places(db, who, order):  # noqa: F811
    return [p.after for p in steps.view(db, who, order).places]


# ─── Platz und Nummer ───────────────────────────────────────────────────────────────────────────────

def test_it_stands_between_two_steps_and_nothing_else_moves(db, staff):  # noqa: F811
    order, [a] = _order(db, staff, _three())
    _do(db, staff, order, a, 1)
    version = dict(steps.load(db, order).version.content)
    assert _add(db, staff, order, 1) == 1001
    assert _add(db, staff, order, 1, {**NEW, "what": "Richten"}) == 1002
    assert _line(db, staff, order) == [(1, 1, "A"), (1002, 2, "Richten"), (1001, 3, "Verstärkung"), (2, 4, "B"), (3, 5, "C")]
    with pytest.raises(Rejected, match="Zuerst «Richten»"):
        _do(db, staff, order, a, 2)
    _do(db, staff, order, a, 1002, 1001, 2, 3)
    got = steps.load(db, order)
    assert got.prog.finished and [f.step for f in got.facts] == [1, 1002, 1001, 2, 3]
    assert got.version.content == version                                       # die Vorlage ändert sich nie
    dev = next(d for d in steps.view(db, staff, order).deviations if d.step == 1001)
    assert (dev.kind, dev.reason, dev.by, dev.what) == ("added", "Riss am Träger", "Rita Beispiel", "Verstärkung")


def test_only_where_nothing_after_it_is_done(db, staff):  # noqa: F811
    order, [a, b] = _order(db, staff, _three(), count=2)
    assert _places(db, staff, order) == [0, 1, 2, 3]
    _do(db, staff, order, a, 1, 2)
    assert _places(db, staff, order) == [2, 3]                                  # Stück b steht noch ganz am Anfang
    with pytest.raises(Conflict, match="«B» ist schon erledigt oder nicht nötig. Ein neuer Schritt geht erst danach.") as exc:
        _add(db, staff, order, 1)
    assert (exc.value.code, exc.value.field) == ("step_place", "after")
    steps.undo(db, staff, order, steps.load(db, order).facts[-1].id, "Vertippt")
    assert _places(db, staff, order) == [1, 2, 3]
    with pytest.raises(Rejected, match="7"):
        _add(db, staff, order, 7)


def test_not_needed_holds_the_place_like_done(db, staff):  # noqa: F811
    content = _three()
    content["steps"][1]["sometimes"] = True
    order, [a] = _order(db, staff, content)
    _do(db, staff, order, a, 1)
    steps.skip(db, staff, order, 2, "Nicht rostig")
    assert _places(db, staff, order) == [2, 3]


# ─── Dieselbe Form wie an der Vorlage ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("step, field, said", [
    ({"who": ["Bauen"]}, "step.what", "«Was» fehlt."),
    ({"what": "X"}, "step.who", "«Wer kann das?» fehlt – mindestens eine Fähigkeit."),
    ({**NEW, "foo": 1}, "step", "unbekannter Teil foo."),
    ({**NEW, "sometimes": False}, "step.sometimes", "«Immer oder manchmal» gibt es hier nicht"),
    ({**NEW, "checks": [{"ask": "Mass", "form": "number", "by": "doer"}]}, "step.checks.0.unit", "Prüfpunkt 1"),
    ({**NEW, "uses": [{"article": 100000001, "quantity": "1"}]}, "step.uses.0.article", ""),
    ({**NEW, "documents": [999999999]}, "step.documents", "gibt es nicht")])
def test_the_form_is_the_one_of_the_template_and_names_its_field(db, staff, step, field, said):  # noqa: F811
    order, _ = _order(db, staff, _three())
    with pytest.raises(Invalid) as exc:
        _add(db, staff, order, 0, step)
    assert exc.value.field == field and said in exc.value.detail and "Schritt 1" not in exc.value.detail


def test_without_a_reason_it_is_not_there(db, staff):  # noqa: F811
    order, _ = _order(db, staff, _three())
    with pytest.raises(Invalid) as exc:
        _add(db, staff, order, 0, reason="   ")
    assert exc.value.field == "reason"
    with pytest.raises(DBAPIError), db.begin_nested():
        db.add(OrderDeviation(order_id=order.id, kind="added", step=1001, after_step=0, content=NEW, created_by=staff.id))
        db.flush()


@pytest.mark.parametrize("row", [dict(step=4, after_step=0, content=NEW), dict(step=1001, content=NEW), dict(step=1001, after_step=0)])
def test_the_database_keeps_the_numbers_apart(db, staff, row):  # noqa: F811
    order, _ = _order(db, staff, _three())
    with pytest.raises(DBAPIError), db.begin_nested():
        db.add(OrderDeviation(order_id=order.id, kind="added", reason="x", created_by=staff.id, **row))
        db.flush()


def test_a_number_is_given_once(db, staff):  # noqa: F811
    order, _ = _order(db, staff, _three())
    _add(db, staff, order, 0)
    with pytest.raises(DBAPIError), db.begin_nested():
        db.add(OrderDeviation(order_id=order.id, kind="added", step=1001, after_step=0, content=NEW, reason="x", created_by=staff.id))
        db.flush()
    with pytest.raises(DBAPIError), db.begin_nested():
        db.execute(text("UPDATE order_deviations SET after_step = 2 WHERE step = 1001"))


def test_its_document_stays_and_stays_open(db, staff):  # noqa: F811
    doc, _ = documents.file(db, raw=b"%PDF-1.4 Plan", filename=None, mime="application/pdf", art="Unterlage", name="Plan", source="file",
                            refs=[], actor=staff)
    order, _ = _order(db, staff, _three())
    assert step_documents.lock_problem(db, doc) is None
    n = _add(db, staff, order, 0, {**NEW, "documents": [doc.object_id]})
    shown = next(s for s in steps.view(db, staff, order).steps if s.n == n)
    assert [d.object_id for d in shown.documents] == [doc.object_id] and shown.documents[0].problem is None
    assert "Verstärkung" in step_documents._frozen(db, doc) and "öffnen" in step_documents.lock_problem(db, doc)


# ─── Für welche Stücke ──────────────────────────────────────────────────────────────────────────────

def test_a_finished_piece_stays_as_it_is(db, staff):  # noqa: F811
    order, [a, b] = _order(db, staff, _three(), count=2)
    _do(db, staff, order, a, 1, 2, 3)
    finish.finish(db, staff, order, a.object_id, "stock", scanned=True)
    before = finish_papers._protocol_blocks(db, steps.load(db, order), a)
    n = _add(db, staff, order, 3)
    got = steps.load(db, order)
    assert got.prog.line_of(a.id).numbers == (1, 2, 3) and got.prog.line_of(b.id).numbers == (1, 2, 3, n)
    assert finish_papers._protocol_blocks(db, got, a) == before
    assert [u.piece for u in next(s for s in steps.view(db, staff, order).steps if s.n == n).units] == [b.object_id]
    _do(db, staff, order, b, 1, 2, 3, n)
    finish.finish(db, staff, order, b.object_id, "stock", scanned=True)
    got = steps.load(db, order)
    assert got.prog.finished and order_status.of(db, [order])[order.id] == "abgeschlossen"
    assert any("Schritt dazu, nur hier | Schritt 4 | Riss am Träger" in t for _, t in finish_papers._protocol_blocks(db, got, b))


def test_taking_the_finish_back_opens_the_step_for_it(db, staff):  # noqa: F811
    order, a, row, n = _half(db, staff)
    finish.undo(db, staff, order, row.id, "Nochmals ansehen")
    assert steps.load(db, order).prog.state[(a.id, n)] == "next"
    with pytest.raises(Rejected):
        finish.finish(db, staff, order, a.object_id, "stock", scanned=True)
    _do(db, staff, order, a, n)
    finish.finish(db, staff, order, a.object_id, "stock", scanned=True)
    assert steps.load(db, order).prog.state[(a.id, n)] == ds.DONE


def _half(db, staff):  # noqa: F811
    order, [a, _] = _order(db, staff, _three(), count=2)
    _do(db, staff, order, a, 1, 2, 3)
    row = finish.finish(db, staff, order, a.object_id, "stock", scanned=True)
    return order, a, row, _add(db, staff, order, 3)


def test_split_from_a_batch_both_have_it(db, staff):  # noqa: F811
    lot = {**{"asset": False, "unit": "Stk", "spec": ["Haken"]}, "trace": "lot"}
    found = articles.create(db, staff, "Haken")
    articles.release(db, staff, found, {**_part(), **lot}, "Erste Fassung", None, art.Change())
    [box] = pieces.receive(db, staff, found, pieces.Incoming(origin="found", count=1, content="10", lot="L1", reason="Anfangsbestand"))
    order = make_order(db, staff, content=_three())
    pieces.grip(db, staff, order, box)
    _do(db, staff, order, box, 1)
    n = _add(db, staff, order, 1)
    _do(db, staff, order, box, n)
    part = pieces.split(db, staff, box, "3")
    got = steps.load(db, order)
    assert got.prog.state[(part.id, n)] == got.prog.state[(box.id, n)] == ds.DONE
    assert got.prog.state[(part.id, 2)] == "next"


def _part():
    from tests.test_e11_pruefen import PART
    return dict(PART)


def test_a_scrapped_piece_stands_where_it_was_lost(db, staff):  # noqa: F811
    order, [a, _] = _order(db, staff, _three(), count=2)
    _do(db, staff, order, a, 1)
    pieces.scrap(db, staff, a, "Gebrochen")
    n = _add(db, staff, order, 1)
    assert [(x.step, x.piece) for x in steps.view(db, staff, order).lost] == [(2, a.object_id)]
    assert n in steps.load(db, order).steps


# ─── Doch nicht nötig, prüfen, hinaus ───────────────────────────────────────────────────────────────

def test_not_needed_after_all(db, staff, welder):  # noqa: F811
    order, [a] = _order(db, staff, _three())
    plain = _add(db, staff, order, 0)
    assert next(s for s in steps.view(db, staff, order).steps if s.n == plain).may_skip
    steps.skip(db, staff, order, plain, "War nur Schmutz")
    assert steps.load(db, order).prog.state[(a.id, plain)] == ds.SKIPPED
    checked = _add(db, staff, order, plain, {**NEW, "checks": [GOOD]})
    steps.skip(db, staff, order, checked, "Kein Riss")                          # mit Prüfpunkten zu zweit (T8)
    dev = next(d for d in steps.load(db, order).devs if d.kind == "skip" and d.step == checked)
    assert steps.load(db, order).prog.state[(a.id, checked)] == "confirm"
    with pytest.raises(Rejected):
        checking.confirm(db, staff, order, dev.id)
    checking.confirm(db, welder, order, dev.id)
    assert steps.load(db, order).prog.state[(a.id, checked)] == ds.SKIPPED


def test_work_after_the_check_opens_it_again(db, staff):  # noqa: F811
    content = _three()
    content["steps"][1]["checks"] = [GOOD]
    order, [a] = _order(db, staff, content)
    hints = {p.after: p.hint for p in steps.view(db, staff, order).places}
    assert hints[0] is None and hints[1] is None and "«Neuer Schritt» und «C»" in hints[2] and "«C» und «Neuer Schritt»" in hints[3]
    _do(db, staff, order, a, 1)
    _do(db, staff, order, a, 2, answers=[ok(0, True)])
    assert going_out._read(db, [a]).good[a.id] is not None
    n = _add(db, staff, order, 2)
    assert going_out._read(db, [a]).good[a.id] is not None                     # geplant ist nicht gemacht
    _do(db, staff, order, a, n)
    assert going_out._read(db, [a]).good[a.id] is None


def test_work_before_the_check_keeps_it(db, staff):  # noqa: F811
    """Die Zahl 1001 ist kein Platz: der Schritt steht vor der Prüfung, also zählt sie."""
    content = _three()
    content["steps"][2]["checks"] = [GOOD]
    order, [a] = _order(db, staff, content)
    n = _add(db, staff, order, 1, {**NEW, "checks": [GOOD]})
    _do(db, staff, order, a, 1)
    _do(db, staff, order, a, n, answers=[ok(0, True)])
    _do(db, staff, order, a, 2)
    _do(db, staff, order, a, 3, answers=[ok(0, True)])
    assert going_out._read(db, [a]).good[a.id] is not None


def test_it_waits_only_since_it_is_there(db, staff):  # noqa: F811
    order, [a] = _order(db, staff, _three())
    _do(db, staff, order, a, 1)
    n = _add(db, staff, order, 1)
    got = steps.load(db, order)
    born = next(d for d in got.devs if d.step == n).created_at
    assert got.facts[0].created_at < born == steps._since(order, n, [a.id], got)


def test_the_ai_prepares_it_over_the_real_route_and_the_card_says_it_in_words(db, staff, monkeypatch):  # noqa: F811
    """Bug-Formen: «after: 1001» und «by: other» auf der Karte – die feste Nummer und der Schlüssel sagen einem Menschen nichts."""
    # Die eigene Sitzung des Vorschlags, auf derselben Verbindung: sie sieht den Auftrag, und am Ende ist alles weg.
    monkeypatch.setattr(handgriff, "SessionLocal", lambda: Session(bind=db.connection(), join_transaction_mode="create_savepoint"))
    order, _ = _order(db, staff, _three())
    n = _add(db, staff, order, 1)
    path = f"/api/v1/erp/orders/{order.object_id}/steps"
    step = {**NEW, "what": "Richten", "where": "here", "checks": [{**GOOD, "by": "other"}]}

    def card(path, body):
        hid, out = handgriff.prepare(db, staff, method="POST", path=path, body=body, line="Probe", home=order.object_id, mcp=1)
        assert hid, out.detail
        return hid, {v.field: f"{v.word}: {v.after}" for v in proposal_view.view(db, handgriff.load(db, [hid]), staff)[0].values}
    hid, said = card(path, {"after": n, "step": step, "reason": "Verzogen"})
    assert said["after"] == "Nach Schritt: 2. Verstärkung" and "«" not in said["step"]
    for words in ("Was: Richten", "Wer kann das: Schweissen", "Wo: Bei uns", "Prüfpunkt 1: Naht i. O.?", "Wer prüft: Jemand anderes", "Wenn nicht gut: Nacharbeiten"):
        assert words in said["step"]
    _h, out = handgriff.run(db, staff, hid, 0)
    assert out.ok, out.detail
    assert [w for _, _, w in _line(db, staff, order)] == ["A", "Verstärkung", "Richten", "B", "C"]
    assert card(f"{path}/{n}/skip", {"reason": "Doch nicht"})[1]["path.n"] == "Schritt: 2. Verstärkung"


# ─── Wo nie, und was hält ───────────────────────────────────────────────────────────────────────────

def test_never_at_a_finished_or_cancelled_order(db, staff):  # noqa: F811
    order, [a] = _order(db, staff, _three())
    _do(db, staff, order, a, 1, 2, 3)
    assert _places(db, staff, order) == [3]                                     # der Schluss fehlt noch
    finish.finish(db, staff, order, a.object_id, "stock", scanned=True)
    assert _places(db, staff, order) == []
    with pytest.raises(Conflict, match="ist fertig"):
        _add(db, staff, order, 3)
    gone, _ = _order(db, staff, _three())
    credits.cancel(db, staff, gone.object_id, CancelIn(reason="Kunde baut selbst"))
    assert _places(db, staff, gone) == []
    with pytest.raises(Conflict, match="ist storniert"):
        _add(db, staff, gone, 3)


def test_money_first_holds_the_work_not_the_plan(db, staff):  # noqa: F811
    order = make_order(db, staff, content=tpl.clean({"billing": "offer", "start": {"pieces": "none"}, "steps": [
        {"what": "A", "who": ["Bauen"], "where": "here", "sometimes": False}]}))
    assert steps.view(db, staff, order).lock
    n = _add(db, staff, order, 1)
    with pytest.raises(Rejected):
        _do(db, staff, order, None, 1)
    assert _line(db, staff, order) == [(1, 1, "A"), (n, 2, "Verstärkung")]


def test_charging_is_asked_only_while_it_can_be_answered(db, staff):  # noqa: F811
    order = make_order(db, staff, content=tpl.clean({"billing": "offer", "start": {"pieces": "none"}, "steps": [
        {"what": "A", "who": ["Bauen"], "where": "here", "sometimes": False}]}))
    money.add_line(db, order.object_id, LineIn(kind="service", text="Monteur", quantity="2", price="120"))
    assert steps.view(db, staff, order).may_charge
    n = _add(db, staff, order, 1, money=True)
    dev = next(d for d in steps.load(db, order).devs if d.step == n)
    assert next(d for d in steps.view(db, staff, order).deviations if d.id == dev.id).may_bill
    checking.bill(db, staff, order, dev.id, BillIn(text="Verstärkung", price="80"))
    assert not any(t.key == f"deviation-bill:{dev.id}" for t in steps._tasks(db, []))
    n = _add(db, staff, order, 1, money=True)
    late = next(d for d in steps.load(db, order).devs if d.step == n)
    assert f"deviation-bill:{late.id}" in {t.key for t in steps._tasks(db, [])}
    offers.release(db, staff, order.object_id, None)
    offers.accept_by_hand(db, staff, order.object_id, AcceptIn(name="Hans Keller", via="phone"))
    got = steps.view(db, staff, order)                                           # keine Frage, auf die es keine Antwort mehr gibt
    assert not got.may_charge and not next(d for d in got.deviations if d.id == late.id).may_bill
    assert f"deviation-bill:{late.id}" not in {t.key for t in steps._tasks(db, [])}
    with pytest.raises(Conflict) as exc:
        _add(db, staff, order, 1, money=True)
    assert exc.value.field == "money"
    assert _add(db, staff, order, 1) == 1003                                    # geplant wird es trotzdem


def test_a_newer_version_never_moves_it(db, staff, welder):  # noqa: F811
    order, _ = _old_order(db, staff, welder)
    n = _add(db, staff, order, 1)
    seen = steps.view(db, staff, order).proposal
    assert not seen.may_adopt and "Schritt dazugekommen" in seen.adopt_problem
    with pytest.raises(Conflict, match="Schritt dazugekommen"):
        checking.decide(db, staff, order, True, None)
    checking.decide(db, staff, order, False, "Läuft schon")
    assert steps.load(db, order).steps.numbers == (1, n, 2)


def test_only_new_documents_are_still_adopted(db, staff):  # noqa: F811
    found = papers._template(db, staff, papers._flow(), papers._flow(papers._doc(db)))
    order = papers._order(db, staff, found, 1)
    n = _add(db, staff, order, 1)
    checking.decide(db, staff, order, True, None)
    after = steps.load(db, order)
    assert after.version.n == 2 and after.steps.numbers == (1, n)


def test_the_next_order_does_not_have_it(db, staff, welder):  # noqa: F811
    order, _ = _old_order(db, staff, welder)
    _add(db, staff, order, 1)
    again = orders.create(db, staff, {"template": order_template(db, order), "version": 1, "party": order.party_object_id})
    assert steps.load(db, again).steps.numbers == (1, 2)


def order_template(db, order):  # noqa: F811
    return steps.load(db, order).version.thing_object_id


# ─── Eine Lesart: jede Stelle sieht ihn ─────────────────────────────────────────────────────────────

def test_material_dates_week_tasks_and_now_see_it(db, staff):  # noqa: F811
    from tests.test_e11_pruefen import DAY
    bar = articles.create(db, staff, "Flachstahl")
    articles.release(db, staff, bar, {**_part(), "trace": "none"}, "Erste Fassung", None, art.Change())
    order, [a] = _order(db, staff, _three())
    n = _add(db, staff, order, 0, {**NEW, "uses": [{"article": bar.object_id, "quantity": "2"}]})
    assert supply._running(db, {bar.object_id}, {})[bar.object_id] == 2
    key = steps.key_of(order, n)
    assert any(t.key == key for t in steps._tasks(db, []))
    tasks.take(db, staff, key)
    planning.set_date(db, staff, order, n, day=DAY)
    item = [i for d in planning.week(db, DAY)["days"] for i in d["items"] if i["order"] == order.object_id]
    assert [(i["step"], i["what"]) for i in item] == [(n, "Verstärkung")]


# ─── Zufällige Folgen ───────────────────────────────────────────────────────────────────────────────

class _World:
    """Eine zufällige Folge, und getrennt vom Dienst notiert, woran jedes «erledigt» gemacht wurde (der Name des Schritts)."""

    def __init__(self, db, staff, other, seed):  # noqa: F811
        self.db, self.staff, self.other, self.dice = db, staff, other, random.Random(seed)
        content = _three()
        for s in content["steps"]:
            s["sometimes"] = self.dice.random() < .4
            s["checks"] = [GOOD] if self.dice.random() < .4 else []
        self.order, self.pieces = _order(db, staff, content, count=3)
        self.what = {1: "A", 2: "B", 3: "C"}                                    # Nummer → Name, nur hier geführt
        self.line = [1, 2, 3]                                                   # die Reihe, nur hier geführt
        self.made: dict[int, str] = {}                                          # Tatsache → der Schritt, an dem sie gemacht wurde
        self.closed: dict[int, tuple] = {}                                      # Stück → was an ihm stand, als es abgeschlossen wurde
        self.rows: dict[int, int] = {}
        self.log: list[str] = []
        self.added = 0

    def got(self):
        return steps.load(self.db, self.order)

    def note(self, name):
        for (i,) in self.db.query(StepFact.id).filter(StepFact.order_id == self.order.id, StepFact.kind != "undone").all():
            self.made.setdefault(i, name)

    def insert(self):
        free = [p.after for p in step_added_places(self.db, self.order)]
        after = self.dice.choice(free)
        step = {"what": f"Neu {self.added}", "who": ["Bauen"], "checks": [GOOD] if self.dice.random() < .4 else []}
        n = _add(self.db, self.staff, self.order, after, step)
        self.line.insert(self.line.index(after) + 1 if after else 0, n)
        self.what[n], self.added = step["what"], self.added + 1
        return f"insert {n} after {after}"

    def done(self):
        prog = self.got().prog
        ready = [(p, n) for p in self.pieces for n in self.line if prog.state.get((p.id, n)) in ("next", "rework")]
        p, n = self.dice.choice(ready)
        points = self.got().steps.get(n)["checks"]
        good = self.dice.random() < .8
        _do(self.db, self.staff, self.order, p, n, answers=[ok(0, good)] if points else None)
        self.note(self.what[n])
        return f"done {p.id} {n} {good}"

    def skip(self):
        n = self.dice.choice([n for n in self.line if ds.skip_problem(self.got().steps, self.got().prog, n, "x") is None])
        steps.skip(self.db, self.staff, self.order, n, "Nicht nötig")
        self.note(self.what[n])
        return f"skip {n}"

    def confirm(self):
        dev = self.dice.choice([d for d in self.got().devs if checking.open_confirm(self.got(), d)])
        checking.confirm(self.db, self.other, self.order, dev.id)
        return f"confirm {dev.step}"

    def undo(self):
        # Ein «nicht nötig» gilt dem Auftrag: zurückgenommen gilt es (schon vor R86) auch für ein abgeschlossenes Stück nicht mehr.
        row = self.dice.choice([f for f in self.got().facts if f.kind != "undone" and not (f.kind == "skipped" and self.closed)])
        steps.undo(self.db, self.staff, self.order, row.id, "Vertippt")
        return f"undo {row.id}"

    def finish(self):
        prog = self.got().prog
        p = self.dice.choice([p for p in self.pieces if p.id not in self.closed and not prog.blocked(p.id)
                              and all(prog.state.get((p.id, n), ds.DONE) in ds.PASSED for n in self.line)])
        self.rows[p.id] = finish.finish(self.db, self.staff, self.order, p.object_id, "stock", scanned=True).id
        self.closed[p.id] = self.face(p)
        return f"finish {p.id}"

    def reopen(self):
        p = self.dice.choice([p for p in self.pieces if p.id in self.closed])
        finish.undo(self.db, self.staff, self.order, self.rows[p.id], "Nochmals")
        del self.closed[p.id]
        return f"reopen {p.id}"

    def face(self, p):
        got = self.got()
        # «Nicht nötig» gilt dem Auftrag und steht (schon vor R86) auch im Protokoll eines Stücks, das den Schritt gemacht hat.
        paper = [b for b in finish_papers._protocol_blocks(self.db, got, p) if not b[1].startswith("Abweichung: nicht nötig")]
        return [(n, got.prog.state[(p.id, n)]) for n in got.prog.line_of(p.id).numbers], paper

    WAYS = ("insert", "done", "done", "done", "done", "done", "skip", "confirm", "undo", "finish", "finish", "reopen")

    def step(self, ways=WAYS):
        for _ in range(8):                                                      # bis einer gelingt
            try:
                with self.db.begin_nested():
                    self.log.append(getattr(self, self.dice.choice(ways))())
                return
            except (Rejected, IndexError):
                self.db.expire_all()

    def check(self):
        got, seen = self.got(), steps.view(self.db, self.staff, self.order)
        assert [(s.n, s.place, s.what) for s in seen.steps] == [(n, i, self.what[n]) for i, n in enumerate(self.line, start=1)]
        facts = {f.id: f for f in got.facts}
        for i, name in self.made.items():
            assert i not in facts or got.steps.what(facts[i].step) == name
        for (_, n), i in got.prog.done.items():
            assert self.made[i] == self.what[n]
        for f in seen.facts:
            assert f.kind == "undone" or f.what == self.made[f.id]
        for p in self.pieces:
            if p.id in self.closed:
                states, paper = self.face(p)
                assert (states, paper) == self.closed[p.id] and all(s in ds.PASSED for _, s in states)
            else:
                states = [got.prog.state[(p.id, n)] for n in self.line]
                opened = [i for i, s in enumerate(states) if s not in ds.PASSED]
                assert not opened or ds.DONE not in states[opened[0] + 1:] or any(d.kind == "early" for d in got.devs)


def step_added_places(db, order):  # noqa: F811
    from app.schemas.step import PlaceOut
    return [PlaceOut(**p) for p in step_added.shown(db, order, steps.load(db, order)).get("places", [])]


@pytest.mark.parametrize("seed", range(12))
def test_whatever_happens_nothing_moves(db, staff, welder, seed):  # noqa: F811
    w = _World(db, staff, welder, seed)
    welder.competences = ["Schweissen", "Bauen"]
    for _ in range(45):
        w.step()
        try:
            w.check()
        except AssertionError as exc:
            raise AssertionError(f"{exc}\n" + "\n".join(w.log)) from exc
    assert sum(x.startswith(("done", "insert")) for x in w.log) >= 5, w.log
