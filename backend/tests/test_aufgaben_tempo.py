"""►►► **«Zu tun» rechnet gebündelt** (Runde A, 22.12.2026) – gleiches Ergebnis, und die Zahl der Abfragen wächst nicht
mit der Zahl der Aufträge. ◄◄◄

Vorher las jede Quelle je Auftrag für sich: 100 laufende Aufträge 4'364 Abfragen, dazu 200 abgeschlossene 8'964 – rund
10 Sekunden bei jedem Laden. Der Vergleich rechnet denselben gefüllten Bestand einmal gebündelt (``reading.once``) und
einmal je Auftrag einzeln (ohne Durchgang)."""

from __future__ import annotations

from contextlib import nullcontext
from datetime import timedelta
from itertools import product

from sqlalchemy import event

from app.core import clock, reading
from app.core.database import engine
from app.domain import template as tpl
from app.schemas.money import CancelIn, PartIn, ServiceIn
from app.services import checking, credits, finish, invoices, now, offers, pieces, steps, tasks
from app.services import money as beleg
from tests.factories import party
from tests.test_e11_pruefen import YES
from tests.test_e13_schluss import _article, db, staff  # noqa: F401
from tests.test_geld import line, make_order
from tests.test_offerte_schluss import _accept

TWO = [{"what": "Zuschneiden", "who": ["Bauen"], "where": "here", "sometimes": False},
       {"what": "Schweissen", "who": ["Schweissen"], "where": "here", "sometimes": False}]
SECOND = [{**TWO[0], "checks": [{**YES, "by": "other"}]}]


def _new(db, staff, billing="at_end", work=TWO, count=0, good=True):  # noqa: F811
    raw = {"billing": billing, "steps": work, "start": {"pieces": "existing" if count else "none"}}
    if billing == tpl.DEPOSIT:
        raw["deposit_percent"] = 30
    if count:
        raw["finish"] = {"good": "customer"}
    order = make_order(db, staff, content=tpl.clean(raw), customer=party(db, "Keller"))
    if good:
        beleg.add_line(db, order.object_id, line())
    found = pieces.receive(db, staff, _article(db, staff), pieces.Incoming(
        origin="found", count=count, reason="Inventur")) if count else []
    for p in found:
        pieces.grip(db, staff, order, p)
    return order, found


def fill(db, staff):  # noqa: F811
    """Ein Bestand mit jeder Lage: Verrechnung × Stücke × Fortschritt, Zusage, Anzahlung, Prüfung, Schluss, Storno."""
    for i, (billing, count, far) in enumerate(product(("at_end", "none", "offer", "deposit"), (0, 2), (0, 1, 2))):
        order, found = _new(db, staff, billing, count=count)
        order.due = clock.today() + timedelta(days=i - 12) if i % 2 else None
        if billing in ("offer", "deposit") and far:
            offers.release(db, staff, order.object_id, None)
            if far == 1:
                continue
            _accept(db, staff, order)
            if billing == "deposit":
                invoices.part_release(db, staff, order.object_id, "deposit", PartIn())
                continue
        for n in range(1, far + 1):
            for p in found or [None]:
                steps.done(db, staff, order, n, p.object_id if p else None, scanned=True)
        if far == 2 and count:
            for p in found[:1 if i % 3 else 2]:
                finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
        if far == 2 and i % 2 and billing != "none" and not count:
            invoices.release(db, staff, order.object_id, ServiceIn())
    order, [p] = _new(db, staff, work=SECOND, count=1)
    steps.done(db, staff, order, 1, p.object_id, scanned=True)
    order, _ = _new(db, staff, good=False)
    checking.other(db, staff, order, 1, None, "Blech war krumm", money=True)
    order, _ = _new(db, staff)
    credits.cancel(db, staff, order.object_id, CancelIn(reason="Irrtum"))
    _new(db, staff, work=[], good=False)
    db.flush()


def _count(db, ask):  # noqa: F811
    """So viele Abfragen stellt ``ask`` – mit leerem Sitzungsspeicher."""
    seen = []
    db.flush()
    db.expire_all()
    event.listen(engine, "before_cursor_execute", spy := lambda *a: seen.append(a[2]))
    try:
        ask()
    finally:
        event.remove(engine, "before_cursor_execute", spy)
    return len(seen)


def test_bundled_is_the_same_as_one_by_one(db, staff, monkeypatch):  # noqa: F811
    """Dieselben Aufgaben, Feld für Feld, und dasselbe «Jetzt»."""
    fill(db, staff)
    bundled, view = tasks.collect(db), now.both(db, staff)
    assert len({t.key.split(":")[0] for t in bundled}) >= 6                 # der Bestand ist wirklich gefüllt
    monkeypatch.setattr(reading, "once", nullcontext)
    db.expire_all()
    assert not reading.active()
    assert {t.key: t for t in tasks.collect(db)} == {t.key: t for t in bundled}
    assert now.both(db, staff) == view


def test_the_queries_do_not_grow_with_the_orders(db, staff, monkeypatch):  # noqa: F811
    """Der Wächter: doppelt so viele Aufträge, gleich viele Abfragen."""
    fill(db, staff)
    few = _count(db, lambda: now.both(db, staff))
    fill(db, staff)
    fill(db, staff)
    many = _count(db, lambda: now.both(db, staff))
    assert many <= few + 3, f"{few} Abfragen, mit dreimal so vielen Aufträgen {many}"
    # Gegenprobe: ohne das Bündeln schlägt der Wächter an.
    monkeypatch.setattr(reading, "expect", lambda *a: None)
    assert _count(db, lambda: now.both(db, staff)) > many + 50
