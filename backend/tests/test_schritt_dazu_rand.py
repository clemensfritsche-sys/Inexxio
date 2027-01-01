"""«Schritt dazu, nur hier» (R86) an den Rändern – was die unabhängige Prüfung fand, und die Wege, auf denen er selten steht: ein
stornierter Auftrag, ein altes Prüfprotokoll, die Frage «Verrechnen?», der Verlauf; zwei Artikel, Wiederholung, Ausschuss, Rückruf.

An einem Auftrag ab Lager (Website, «Versendet») prüft es ``tests/test_verkauf_ab_lager.py``."""

from __future__ import annotations

import time
from datetime import date, timedelta

import pytest
from sqlalchemy.orm import Session

from app.core import clock
from app.domain import steps as ds
from app.domain import template as tpl
from app.domain.errors import Conflict, Rejected
from app.models import Order, StepDate
from app.schemas.money import AcceptIn, CancelIn, LineIn
from app.schemas.step import BillIn, UseIn
from app.services import (checking, credits, documents, finish, finish_papers, handgriff, history, loops, money, offers, pieces, planning,
                          proposal_view, recall, step_documents, steps, tasks, withdrawal)
from tests.test_e11_pruefen import PART, _order, _today, db, ok, staff, welder  # noqa: F401 – Fixtures
from tests.test_geld import make_order
from tests.test_schritt_dazu import GOOD, NEW, _add, _do, _line, _three

BILL = BillIn(text="Verstärkung", price="120")


def _keys(db, order):  # noqa: F811
    """Die Aufgaben dieses Auftrags – je Quelle, ohne Nummer."""
    return sorted(t.key.split(":")[0] for src in tasks.SOURCES for t in src(db, tasks.staff_of(db), clock.utcnow())
                  if t.object_id == order.object_id)


def _dev(db, who, order, kind="added"):  # noqa: F811
    return next(d for d in steps.view(db, who, order).deviations if d.kind == kind)


def _offer(db, staff):  # noqa: F811
    order = make_order(db, staff, content=tpl.clean({"billing": "offer", "start": {"pieces": "none"}, "steps": [
        {"what": "A", "who": ["Schweissen"], "where": "here", "sometimes": False}]}))
    money.add_line(db, order.object_id, LineIn(kind="service", text="Montage", quantity="2", price="120"))
    return order


# ─── Die Aufgaben am Ende eines Auftrags ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("kind", ["other", "added", "skip", "drop"])
def test_a_cancelled_order_asks_nothing(db, staff, kind):  # noqa: F811
    """Bug-Form: die Fragen standen vor dem Schloss, und am stornierten Auftrag blieben sie für immer."""
    order = make_order(db, staff, content=tpl.clean({"billing": "none", "start": {"pieces": "none"}, "steps": [
        {"what": "A", "who": ["Schweissen"], "where": "here", "sometimes": True, "checks": [GOOD]}]}))
    {"other": lambda: checking.other(db, staff, order, 1, None, "Anders", True), "added": lambda: _add(db, staff, order, 1, money=True),
     "skip": lambda: steps.skip(db, staff, order, 1, "Nicht nötig"), "drop": lambda: checking.drop(db, staff, order, 1, 0, "Geht nicht")}[kind]()
    assert any(k.startswith("deviation") for k in _keys(db, order))
    credits.cancel(db, staff, order.object_id, CancelIn(reason="Kunde baut selbst"))
    assert _keys(db, order) == []
    found = _dev(db, staff, order, kind)
    assert (found.may_bill, found.may_confirm, found.needs_confirm) == (False, False, False)


def test_a_withdrawn_order_asks_nothing(db, staff, monkeypatch):  # noqa: F811
    order = _offer(db, staff)
    checking.other(db, staff, order, 1, None, "Anders", True)
    assert "deviation-bill" in _keys(db, order)                                 # vor dem Ja: gerade dann hat die Frage eine Antwort
    offers.release(db, staff, order.object_id, None)
    offers.accept_by_hand(db, staff, order.object_id, AcceptIn(name="Hans", via="phone"))
    assert "deviation-bill" in _keys(db, order)
    monkeypatch.setattr(withdrawal, "of", lambda db, yes: yes)
    assert "deviation-bill" not in _keys(db, order) and not _dev(db, staff, order, "other").may_bill


# ─── Das alte Prüfprotokoll ─────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("then", ["skip", "done"])
def test_an_older_protocol_does_not_count_after_it(db, staff, then):  # noqa: F811
    """Bug-Form: «nicht nötig» trägt kein Stück – das Protokoll von vorher galt wieder, ohne die Abweichung zu nennen."""
    order, [a, b] = _order(db, staff, _three(), count=2)
    for p in (a, b):
        _do(db, staff, order, p, 1, 2, 3)
    finish_papers.make_protocol(db, staff, order, [{"piece": a.object_id}, {"piece": b.object_id}])
    finish.finish(db, staff, order, a.object_id, "stock", scanned=True)

    def count():
        return {p for _, p in finish_papers.protocols_that_count(db, [order.object_id])}
    assert count() == {a.id, b.id}
    n = _add(db, staff, order, 3)
    assert count() == {a.id}                                                    # das abgeschlossene Stück geht er nichts an
    if then == "skip":
        steps.skip(db, staff, order, n, "Doch nicht")
    else:
        _do(db, staff, order, b, n)
    assert count() == {a.id}
    finish_papers.make_protocol(db, staff, order, [{"piece": b.object_id}])
    assert count() == {a.id, b.id}


# ─── «Verrechnen?» ──────────────────────────────────────────────────────────────────────────────────

def test_a_step_that_is_not_needed_costs_nothing(db, staff):  # noqa: F811
    order, _ = _order(db, staff, _three(billing="at_end"))
    n = _add(db, staff, order, 0, money=True)
    assert _dev(db, staff, order).may_bill and "deviation-bill" in _keys(db, order)
    fact = steps.skip(db, staff, order, n, "Doch nicht")
    found = _dev(db, staff, order)
    assert not found.may_bill and "deviation-bill" not in _keys(db, order)
    with pytest.raises(Conflict, match="nicht nötig") as exc:
        checking.bill(db, staff, order, found.id, BILL)
    assert exc.value.code == "bill"
    steps.undo(db, staff, order, fact.id, "Doch")
    assert _dev(db, staff, order).may_bill


def test_done_at_one_piece_it_still_costs(db, staff):  # noqa: F811
    order, [a, _] = _order(db, staff, _three(billing="at_end"), count=2)
    n = _add(db, staff, order, 0, money=True)
    _do(db, staff, order, a, n)
    steps.skip(db, staff, order, n, "Am zweiten nicht")
    found = _dev(db, staff, order)
    assert found.may_bill and "deviation-bill" in _keys(db, order)
    assert checking.bill(db, staff, order, found.id, BILL).voucher_line_id


def test_a_yes_before_the_answer_is_said(db, staff):  # noqa: F811
    """«mit Geld», und die Kundschaft sagte Ja, bevor jemand es verrechnete: es steht nicht in der Offerte, und das steht da."""
    order = _offer(db, staff)
    n = _add(db, staff, order, 1, money=True)
    assert _dev(db, staff, order).unbilled is None
    offers.release(db, staff, order.object_id, None)
    offers.accept_by_hand(db, staff, order.object_id, AcceptIn(name="Hans", via="phone"))
    found = _dev(db, staff, order)
    assert "nicht in der Offerte" in found.unbilled and not found.may_bill
    steps.skip(db, staff, order, n, "Doch nicht")
    assert _dev(db, staff, order).unbilled is None                              # was niemand macht, fehlt auch nicht


def test_answered_in_time_nothing_is_missing(db, staff):  # noqa: F811
    order = _offer(db, staff)
    _add(db, staff, order, 1, money=True)
    checking.bill(db, staff, order, _dev(db, staff, order).id, BILL)
    offers.release(db, staff, order.object_id, None)
    offers.accept_by_hand(db, staff, order.object_id, AcceptIn(name="Hans", via="phone"))
    assert _dev(db, staff, order).unbilled is None


# ─── Was die Oberfläche sagt ────────────────────────────────────────────────────────────────────────

def test_it_may_be_skipped_before_it_is_its_turn(db, staff):  # noqa: F811
    order, _ = _order(db, staff, _three())
    n = _add(db, staff, order, 3)
    shown = next(s for s in steps.view(db, staff, order).steps if s.n == n)
    assert shown.may_skip and [u.state for u in shown.units] == ["later"]
    steps.skip(db, staff, order, n, "Doch nicht")
    assert n in steps.load(db, order).prog.skipped


def test_its_document_speaks_of_this_order_only(db, staff):  # noqa: F811
    doc, _ = documents.file(db, raw=b"%PDF-1.4 Plan", filename=None, mime="application/pdf", art="Unterlage", name="Plan", source="file",
                            refs=[], actor=staff)
    order, _ = _order(db, staff, _three())
    _add(db, staff, order, 0, {**NEW, "documents": [doc.object_id]})
    said = step_documents._frozen(db, doc)
    assert "nur in diesem Auftrag" in said and "Fassung" not in said


def _said(db, staff, order):  # noqa: F811
    """Was der Verlauf des Auftrags zu Schritten sagt – (Tabelle, Feld, Wert)."""
    return {(r.table, c.field, c.new) for e in history.page(db, order.object_id, staff, kind="change").entries
            for r in e.change.rows for c in r.changes or [] if c.field in ("step", "after_step")}


def test_the_history_names_the_step(db, staff):  # noqa: F811
    """Bug-Form: «step: 1001», «after_step: 1» – die feste Nummer sagt niemandem etwas."""
    order, [a] = _order(db, staff, _three())
    first = _add(db, staff, order, 0)
    second = _add(db, staff, order, 1, {**NEW, "what": "Richten"})
    _do(db, staff, order, a, first, 1, second)
    said = _said(db, staff, order)
    assert {("order_deviations", "step", "1. Verstärkung"), ("order_deviations", "after_step", "am Anfang"),
            ("order_deviations", "step", "3. Richten"), ("order_deviations", "after_step", "2. A"),
            ("step_facts", "step", "3. Richten")} <= said
    assert not [v for _, _, v in said if v.isdigit()]


def _card(db, staff, order, path, body, monkeypatch):  # noqa: F811
    monkeypatch.setattr(handgriff, "SessionLocal", lambda: Session(bind=db.connection(), join_transaction_mode="create_savepoint"))
    hid, out = handgriff.prepare(db, staff, method="POST", path=path, body=body, line="Probe", home=order.object_id, mcp=1)
    assert hid, out.detail
    return {v.field: v.after for v in proposal_view.view(db, handgriff.load(db, [hid]), staff)[0].values}


def test_the_card_reads_like_the_step(db, staff, monkeypatch):  # noqa: F811
    """Bug-Formen: «Bezeichnung» für die Anleitung, «plus: 0.1», und alles in einem Fliesstext."""
    order, _ = _order(db, staff, _three())
    step = {**NEW, "text": "Zweilagig schweissen", "checks": [
        {"ask": "Nahtdicke", "form": "number", "nominal": "5", "minus": "0.1", "plus": "0.5", "unit": "mm", "by": "doer", "if_bad": "rework", "rework_max": 2},
        {"ask": "Naht sauber?", "form": "yesno", "expect": True, "by": "other", "if_bad": "block"}]}
    said = _card(db, staff, order, f"/api/v1/erp/orders/{order.object_id}/steps", {"after": 0, "step": step, "reason": "Riss"}, monkeypatch)["step"]
    lines = said.split("\n")
    assert lines[0].startswith("Was: Verstärkung") and "Anleitung: Zweilagig schweissen" in lines[0] and "Bezeichnung" not in said
    assert lines[1].startswith("Prüfpunkt 1: Nahtdicke") and "Soll 5 mm −0.1 +0.5" in lines[1] and "Nacharbeiten höchstens: 2" in lines[1]
    assert lines[2].startswith("Prüfpunkt 2: Naht sauber?") and "Soll Ja" in lines[2] and "Jemand anderes" in lines[2]
    assert len(lines) == 3 and not any(raw in said for raw in ("plus", "minus", "nominal", "true"))


def test_the_card_says_how_much_of_what(db, staff, monkeypatch):  # noqa: F811
    """Material mit Menge und Einheit, wie am Schritt; ein Betriebsmittel hat keine Menge."""
    from app.domain import article as art
    from app.services import articles
    wire, torch = articles.create(db, staff, "Draht"), articles.create(db, staff, "Brenner")
    articles.release(db, staff, wire, {**PART, "unit": "m"}, "Erste Fassung", None, art.Change())
    articles.release(db, staff, torch, {**PART, "asset": True}, "Erste Fassung", None, art.Change())
    order, _ = _order(db, staff, _three())
    step = {**NEW, "uses": [{"article": wire.object_id, "quantity": "1.5"}, {"article": torch.object_id}]}
    said = _card(db, staff, order, f"/api/v1/erp/orders/{order.object_id}/steps", {"after": 0, "step": step, "reason": "Riss"}, monkeypatch)["step"]
    assert "Draht, Menge: 1.5 m | " in said and said.count("Menge") == 1


# ─── Der Kalender ───────────────────────────────────────────────────────────────────────────────────

def test_the_first_waiting_step_is_the_first_on_the_line(db, staff):  # noqa: F811
    """Bug-Form: nach Nummer geordnet stünde der Schritt dazu (1001) immer zuletzt."""
    order, _ = _order(db, staff, _three())
    n = _add(db, staff, order, 0)
    order.due = clock.today() + timedelta(days=1)
    for step in (1, n):
        db.add(StepDate(order_id=order.id, step=step, day=order.due + timedelta(days=5), reason="Wartet", created_by=staff.id))
    db.flush()
    assert planning._waiting_past(db)[order.id].step == n


# ─── Wo er selten steht ─────────────────────────────────────────────────────────────────────────────

def test_two_positions_and_an_order_below_with_its_own_template(db, staff):  # noqa: F811
    """Ein Auftrag hat eine Vorlage für alle Positionen; was eine andere braucht, ist ein eigener Auftrag darunter – er bleibt, wie er ist."""
    order, [a] = _order(db, staff, _three(billing="at_end"))
    other, [b] = _order(db, staff, tpl.clean({"billing": "none", "start": {"pieces": "existing"}, "finish": {"good": "stock"}, "steps": [
        {"what": "Bohren", "who": ["Bauen"], "where": "here", "sometimes": False}]}))
    other.belongs_to = order.object_id
    for p, text in ((a, "Träger"), (b, "Platte")):
        money.add_line(db, order.object_id, LineIn(kind="goods", text=text, quantity="1", price="100", article=p.article_object_id))
    pieces.let_go(db, staff, other, b)
    pieces.grip(db, staff, order, b)
    c, = pieces.receive(db, staff, _article_of(db, b), pieces.Incoming(origin="found", count=1, reason="Anfangsbestand"))
    pieces.grip(db, staff, other, c)
    n = _add(db, staff, order, 1)
    assert [w for _, _, w in _line(db, staff, other)] == ["Bohren"] and len(_line(db, staff, order)) == 4
    _do(db, staff, other, c, 1)
    assert steps.load(db, other).prog.finished
    _do(db, staff, order, a, 1, n, 2, 3)
    with pytest.raises(Rejected, match="Verstärkung"):                          # er gilt für die Stücke beider Positionen
        _do(db, staff, order, b, 1, 2)
    _do(db, staff, order, b, n, 2, 3)
    assert steps.load(db, order).prog.finished


def _article_of(db, piece):  # noqa: F811
    from app.services import articles
    return articles.by_object_id(db, piece.article_object_id)


def test_the_next_repetition_does_not_have_it(db, staff, monkeypatch):  # noqa: F811
    monkeypatch.setattr(db, "commit", db.flush)                                 # der Takt speichert je Eintrag
    monkeypatch.setattr(clock, "today", lambda: date(2027, 3, 1))
    order = make_order(db, staff, content=tpl.clean({"billing": "none", "start": {"pieces": "none"}, "steps": [
        {"what": "Warten", "who": ["Bauen"], "where": "here", "sometimes": False}]}))
    _add(db, staff, order, 0)
    chain = loops.start(db, staff, order, every="month", first=date(2027, 3, 1), until=None)
    for day in (date(2027, 3, 31), date(2027, 4, 28), date(2027, 5, 31)):
        monkeypatch.setattr(clock, "today", lambda day=day: day)
        loops.run_due(db, time.monotonic() + 60)
    later = [o for o in db.query(Order).filter(Order.version_id == order.version_id) if o.id != order.id]
    assert chain and later
    assert all([w for _, _, w in _line(db, staff, o)] == ["Warten"] for o in later)
    assert [w for _, _, w in _line(db, staff, order)] == ["Verstärkung", "Warten"]


def test_scrapped_and_replaced_the_new_piece_does_it_too(db, staff):  # noqa: F811
    order, [a, spare] = _order(db, staff, _three(), count=2)
    pieces.let_go(db, staff, order, spare)
    n = _add(db, staff, order, 1)
    _do(db, staff, order, a, 1, n)
    pieces.scrap(db, staff, a, "Gebrochen")
    pieces.grip(db, staff, order, spare)
    assert steps.load(db, order).prog.next_of(spare.id) == 1
    _do(db, staff, order, spare, 1)
    with pytest.raises(Rejected, match="Verstärkung"):
        _do(db, staff, order, spare, 2)
    _do(db, staff, order, spare, n, 2, 3)
    finish.finish(db, staff, order, spare.object_id, "stock", scanned=True)
    assert [(x.step, x.piece) for x in steps.view(db, staff, order).lost] == [(2, a.object_id)]   # verloren nach dem Schritt dazu


def test_material_of_an_added_step_is_recalled(db, staff, welder):  # noqa: F811
    """Was ein Schritt dazu verbaut, steckt im Stück wie jedes andere Material: gesperrt, erfährt es der Kunde."""
    from app.domain import article as art
    from app.services import articles
    hook = articles.create(db, staff, "Kranhaken")
    articles.release(db, staff, hook, PART, "Erste Fassung", None, art.Change())
    [h] = pieces.receive(db, staff, hook, pieces.Incoming(origin="found", count=1, reason="Anfangsbestand"))
    order, [a] = _order(db, staff, _three(billing="at_end", finish={"good": "customer"}))
    n = _add(db, staff, order, 3, {**NEW, "uses": [{"article": hook.object_id, "quantity": "1"}]})
    _do(db, staff, order, a, 1, 2, 3)
    steps.done(db, staff, order, n, a.object_id, scanned=True, used=[UseIn(use=0, pieces=[h.object_id], scanned=True)])
    finish.finish(db, staff, order, a.object_id, "customer", scanned=True)
    assert recall.at(db, h.object_id) == []
    pieces.block(db, staff, h, "Riss")
    [r] = recall.at(db, h.object_id)
    assert [[t.object_id for t in c.things] for c in r.customers] == [[a.object_id]]
    assert ds.ADDED <= n
