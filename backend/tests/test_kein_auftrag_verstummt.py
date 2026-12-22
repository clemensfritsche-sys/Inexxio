"""►►► **Kein offener Auftrag verstummt** (Runde A, 22.12.2026) – er ist eine Aufgabe, sagt, worauf er wartet, oder ist
zu Ende. ◄◄◄

Vorher gab es am Geld nur zwei Aufgaben («Offerte abgelaufen», «Fertig bis» vorbei mit Zusage): ein fertiger Auftrag
ohne «Fertig bis» wurde nie verrechnet, eine nie gestellte Offerte und eine nie gestellte Anzahlung fielen niemandem
auf. Der Wächter ist ``voice``; seine Gegenprobe nimmt die Quelle weg."""

from __future__ import annotations

from datetime import date, timedelta
from itertools import product

import pytest

from app.core import clock
from app.domain import competences as comp
from app.domain import template as tpl
from app.domain.errors import Conflict
from app.schemas.money import CancelIn, PartIn, ServiceIn
from app.services import credits, finish, invoices, offers, order_next, pieces, planning, steps, tasks
from app.services import money as beleg
from tests.factories import party
from tests.test_e13_schluss import _article, db, staff  # noqa: F401
from tests.test_geld import line, make_order
from tests.test_offerte_schluss import _accept

STEP = [{"what": "Montieren", "who": ["Bauen"], "where": "here", "sometimes": False}]


def _content(billing="at_end", *, work=False, start="none", percent=30):
    raw = {"billing": billing, "start": {"pieces": start}, "steps": STEP if work else []}
    if billing == tpl.DEPOSIT:
        raw["deposit_percent"] = percent
    if start != "none":
        raw["finish"] = {"good": "customer"}
    return tpl.clean(raw)


def _order(db, staff, billing="at_end", **kw):  # noqa: F811
    order = make_order(db, staff, content=_content(billing, **kw), customer=party(db, "Keller"))
    beleg.add_line(db, order.object_id, line())
    return order


def _keys(db, order):  # noqa: F811
    return {t.key.split(":")[0] + ":" + t.key.split(":")[-1] if t.key.startswith("money-next") else t.key.split(":")[0]
            for t in tasks.collect(db) if t.object_id == order.object_id}


def voice(db, order):  # noqa: F811
    """**Der Wächter**: die Aufgaben des Auftrags, sein Wartesatz oder «zu Ende» – ``None``: er ist verstummt."""
    keys = _keys(db, order)
    if keys:
        return keys
    now = order_next.standing(db, order)
    if now.waits:
        return now.waits
    return "zu Ende" if now.ended else None


def _piece(db, staff, count=1):  # noqa: F811
    return pieces.receive(db, staff, _article(db, staff), pieces.Incoming(origin="found", count=count, reason="Inventur"))


@pytest.mark.parametrize("billing, work, start, due", list(product(
    ("at_end", "offer", "deposit", "none"), (False, True), ("none", "existing"), (None, -3, 5))))
def test_every_new_order_speaks(db, staff, billing, work, start, due):  # noqa: F811
    """Jede Verrechnung × Arbeit × Start × «Fertig bis»: gleich nach dem Anlegen."""
    order = _order(db, staff, billing, work=work, start=start)
    order.due = clock.today() + timedelta(days=due) if due else None
    db.flush()
    assert voice(db, order) is not None


def test_the_guard_bites(db, staff, monkeypatch):  # noqa: F811
    """Gegenprobe: ohne die Quelle ist genau der fertige, nie verrechnete Auftrag stumm – so war es."""
    order = _order(db, staff, work=True)
    steps.done(db, staff, order, 1, None, scanned=False)
    assert _keys(db, order) == {"money-next:invoice"}
    # Die Quellen sind Lambdas – die unsere erkennt man an ihrem Modul.
    monkeypatch.setattr(tasks, "SOURCES", [s for s in tasks.SOURCES if s.__module__ != order_next.__name__])
    assert voice(db, order) is None


def test_finished_work_without_a_date_is_billed(db, staff):  # noqa: F811
    """**Die Geld-Lücke**: fertig, kein «Fertig bis» → Aufgabe seit dem letzten «erledigt», bis die Rechnung steht."""
    order = _order(db, staff, work=True)
    assert _keys(db, order) == {"step"}                                    # die Arbeit läuft: nur sie
    steps.done(db, staff, order, 1, None, scanned=False)
    [task] = [t for t in tasks.collect(db) if t.key == f"money-next:{order.object_id}:invoice"]
    assert (task.competence, task.part) == (comp.BUERO, "geld")
    assert task.since == steps.load(db, order).facts[-1].created_at
    invoices.release(db, staff, order.object_id, ServiceIn())
    assert _keys(db, order) == set() and voice(db, order) == "zu Ende"


def test_an_overdue_order_with_open_work_has_one_reminder_not_two(db, staff):  # noqa: F811
    """«Fertig bis» vorbei, Arbeit offen: ``order-due`` und der Schritt – nie zusätzlich «Rechnung stellen»."""
    order = _order(db, staff, work=True)
    order.due = clock.today() - timedelta(days=2)
    db.flush()
    assert _keys(db, order) == {"step", "order-due"}


def test_offer_then_yes_then_deposit_then_work_then_invoice(db, staff):  # noqa: F811
    """Der ganze Weg einer Offerte mit Anzahlung – an jeder Stelle spricht er."""
    order = _order(db, staff, "deposit", work=True)
    assert "money-next:offer" in voice(db, order)
    offers.release(db, staff, order.object_id, None)
    assert voice(db, order) == "Wartet auf die Zusage."
    _accept(db, staff, order)
    assert _keys(db, order) == {"money-next:deposit"}                      # die Arbeit hält das Tor T2
    invoices.part_release(db, staff, order.object_id, "deposit", PartIn())
    assert voice(db, order) == offers.order_lock(db, order)                # wartet auf die Anzahlung
    assert offers.view(db, order, beleg.voucher_of(db, order), staff)["next"] == "invoice"


def test_the_button_and_the_task_are_the_same_stage(db, staff):  # noqa: F811
    """Hauptknopf (``next``) und Aufgabe nennen dieselbe Stufe – Offerte, Anzahlung, Rechnung."""
    for billing in ("at_end", "offer", "deposit"):
        order = _order(db, staff, billing)
        for _ in range(3):
            shown = offers.view(db, order, beleg.voucher_of(db, order), staff)["next"]
            assert _keys(db, order) == {f"money-next:{shown}"}
            if shown == "offer":
                offers.release(db, staff, order.object_id, None)
                _accept(db, staff, order)
            else:
                break


def test_pieces_first_when_nothing_else_would_ask(db, staff):  # noqa: F811
    """Ohne Schritte, mit Stücken (Handel): zuerst «Stücke» (Lager), dann der Schluss, dann die Rechnung."""
    order = _order(db, staff, start="existing")
    [task] = [t for t in tasks.collect(db) if t.object_id == order.object_id]
    assert (task.key, task.competence, task.part) == (f"pieces:{order.object_id}", comp.LAGER, "stuecke")
    [p] = _piece(db, staff)
    pieces.grip(db, staff, order, p)
    assert _keys(db, order) == {"finish"}
    finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    assert _keys(db, order) == {"money-next:invoice"}


def test_no_invoice_and_no_work_is_over(db, staff):  # noqa: F811
    """«keine Rechnung» ohne Arbeit: nichts zu tun, nie «überfällig» – vorher blieb ``order-due`` für immer."""
    order = make_order(db, staff, content=_content("none"), customer=party(db, "Keller"))
    order.due = date(2027, 1, 5)
    db.flush()
    assert _keys(db, order) == set() and planning.closed(db, order) and voice(db, order) == "zu Ende"


def test_a_cancelled_order_asks_only_for_its_pieces(db, staff):  # noqa: F811
    """Storniert: keine Aufgabe am Geld; ein Stück, das er festhält, geht erst zurück."""
    order = _order(db, staff, start="existing", work=True)
    [p] = _piece(db, staff)
    pieces.grip(db, staff, order, p)
    credits.cancel(db, staff, order.object_id, CancelIn(reason="Irrtum"))
    assert "pieces" in _keys(db, order) and not any(k.startswith("money-next") for k in _keys(db, order))
    pieces.let_go(db, staff, order, p)
    assert _keys(db, order) == set() and voice(db, order) == "zu Ende"


def test_an_empty_order_can_always_be_ended(db, staff):  # noqa: F811
    """Alte, leere Aufträge: jede Aufgabe lässt sich beenden – auch ohne Position (Storno legt den Beleg an)."""
    order = make_order(db, staff, content=_content("offer"), customer=party(db, "Keller"))
    assert beleg.voucher_of(db, order) is None and _keys(db, order) == {"money-next:offer"}
    credits.cancel(db, staff, order.object_id, CancelIn(reason="Doppelt angelegt"))
    assert voice(db, order) == "zu Ende"
    with pytest.raises(Conflict):
        credits.cancel(db, staff, order.object_id, CancelIn(reason="Doppelt angelegt"))


def test_the_next_date_of_a_loop_waits_with_a_sentence(db, staff, monkeypatch):  # noqa: F811
    """Ein Lieferabo ohne Arbeit: der Auftrag des nächsten Termins sagt den Tag, ab dem Tag ist er eine Aufgabe."""
    order = _order(db, staff)
    order.not_before = clock.today() + timedelta(days=10)
    db.flush()
    said = voice(db, order)
    assert said == f"Die Rechnung ist ab dem {clock.day(order.not_before)} dran."
    assert offers.view(db, order, beleg.voucher_of(db, order), staff)["waits"] == said
    day = order.not_before
    monkeypatch.setattr(clock, "today", lambda: day)
    assert _keys(db, order) == {"money-next:invoice"}
