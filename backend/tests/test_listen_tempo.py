"""►►► **Die Listen Artikel, Vorlagen und Aufträge rechnen gebündelt** (``core/reading``) – dieselbe Antwort wie einzeln,
und die Zahl der Abfragen wächst nicht mit der Zahl der Zeilen. ◄◄◄

Vorher las jede Zeile für sich: 100 Artikel 1'476 Abfragen, 100 Vorlagen 902, 100 Aufträge 510. Verglichen wird ein
Bestand mit jeder Lage, die eine Antwort anders macht – einmal als Liste, einmal je Datensatz einzeln."""

from __future__ import annotations

import pytest

from app.core import reading
from app.domain import article as art
from app.domain import template as tpl
from app.models import Article, Order, Template
from app.routers import articles as article_routes
from app.routers import orders as order_routes
from app.routers import templates as template_routes
from app.services import articles, log, onshape, orders, pieces, steps, templates
from tests.factories import new_person
from tests.test_aufgaben_tempo import _count, _new
from tests.test_aufgaben_tempo import fill as fill_orders
from tests.test_e11_pruefen import YES
from tests.test_e13_schluss import PART, _article, db, staff  # noqa: F401

SAFE = {**PART, "safety": True}
STEP = {"what": "Schweissen", "who": ["Bauen"], "where": "here", "sometimes": False}


def _next(db, who, found, n, change, base=PART, name=None):  # noqa: F811
    return articles.release(db, who, found, {**base, "spec": [f"{n} mm"]}, f"Fassung {n}", name, change)


def _in_onshape(db, who, monkeypatch):  # noqa: F811
    """Ein Artikel mit STEP-Abzug, dessen Nummer erst nicht und dann doch in Onshape ankam."""
    monkeypatch.setattr(onshape, "configured", lambda: True)
    monkeypatch.setattr(onshape, "step", lambda *a: b"ISO-10303-21;\nX\nEND-ISO-10303-21;")
    found = articles.create(db, who, "Aus Onshape")
    for n, events in ((1, (articles.ONSHAPE_DONE,)), (2, (articles.ONSHAPE_DONE, articles.ONSHAPE_FAILED))):
        doc = articles.fetch_step(db, who, found, "u", f"v{n}", "JHD", "Konsole")
        articles.release(db, who, found, {**PART, "onshape": {"url": "u", "version": f"v{n}", "part": "JHD"},
                                          "step": doc.object_id}, "x", None,
                         art.Change("yes", "blocked") if n > 1 else art.Change())
        for event in events:
            log.event(db, event, found.object_id, {"number": "x", "n": n, "reason": "kein Schreibrecht"})
    return found


def fill_articles(db, who, second, monkeypatch):  # noqa: F811
    """Jede Lage eines Artikels: ohne Fassung · mehrere Fassungen, aufbrauchen (auch bis Auftrag, laufend und fertig) ·
    gesperrt · wartet · bestätigt · ersetzt und Nachfolger · Onshape · mit Vorlage einer Frist."""
    empty = articles.create(db, who, "Ohne Fassung")
    empty.deadline_template_id = templates.create(db, who, "Jährliche Prüfung").object_id
    for change in (art.Change("yes", "use_up"), art.Change("yes", "blocked")):
        found = _article(db, who)
        pieces.receive(db, who, found, pieces.Incoming(origin="found", count=2, reason="Inventur"))
        _next(db, who, found, 2, change)
        _next(db, who, found, 3, art.Change("yes", "blocked"))
        _next(db, who, found, 4, change)
        pieces.receive(db, who, found, pieces.Incoming(origin="found", count=1, reason="Inventur"))
        _next(db, who, found, 5, art.Change("yes", "use_up"))
    for done in (False, True):
        found, (order, _) = _article(db, who), _new(db, who, work=[STEP])
        pieces.receive(db, who, found, pieces.Incoming(origin="found", count=1, reason="Inventur"))
        _next(db, who, found, 2, art.Change("yes", "use_up", None, order.object_id))
        if done:
            steps.done(db, who, order, 1, None, scanned=True)
    for confirmed in (False, True):
        found = _article(db, who, SAFE)
        _next(db, who, found, 2, art.Change("yes", "blocked"), SAFE)
        if confirmed:
            articles.confirm(db, second, found, 2)
    _next(db, who, _article(db, who), 2, art.Change("yes", "use_up"))                     # ohne Bestand: aufgebraucht
    _next(db, who, _article(db, who, name="Abgelöst"), 2, art.Change("no"), name="Nachfolger")
    _in_onshape(db, who, monkeypatch)
    db.flush()


def fill_templates(db, who, second):  # noqa: F811
    """Jede Lage einer Vorlage: ohne Fassung · eine · zwei · die zweite wartet · bestätigt."""
    def flow(*checks):
        return tpl.clean({"billing": "none", "steps": [{**STEP, "checks": list(checks)}]})
    templates.create(db, who, "Ohne Fassung")
    for later in ((), ("text",), ("check",), ("check", "confirm")):
        found = templates.create(db, who, "Schweissen")
        templates.release(db, who, found, flow(), "Erste")
        if later:
            templates.release(db, who, found, flow(YES) if "check" in later else {**flow(), "billing": "at_end"}, "Zweite")
        if "confirm" in later:
            templates.confirm(db, second, found, 2)
    db.flush()


@pytest.fixture
def lists(db, staff, monkeypatch):  # noqa: F811
    """Je Art: der Bestand · die Liste · dieselben Datensätze einzeln, jeder frisch gelesen."""
    second = new_person(db, "admin", first_name="Zoe", last_name="Zweit")
    second.competences = ["Konstruieren"]

    def one_order(o):
        [state] = order_routes.order_status.of(db, [o]).values()
        return order_routes.view(db, o, detail=False, state=state)
    return {
        "articles": (lambda: fill_articles(db, staff, second, monkeypatch),
                     lambda n: article_routes.list_articles("", n, 0, db, staff),
                     lambda n: [article_routes.get_article(a.object_id, db, staff) for a in articles.listing(db, "", n)]),
        "templates": (lambda: fill_templates(db, staff, second),
                      lambda n: template_routes.list_templates("", n, 0, db, staff),
                      lambda n: [template_routes.get_template(t.object_id, db, staff)
                                 for t in templates.listing(db, "", n)]),
        "orders": (lambda: fill_orders(db, staff),
                   lambda n: order_routes.list_orders("", n, 0, db, staff),
                   lambda n: [one_order(o) for o in orders.listing(db, "", n)])}


@pytest.mark.parametrize("kind", ["articles", "templates", "orders"])
def test_the_list_says_what_each_record_says(db, lists, kind):  # noqa: F811
    """Feld für Feld gleich. Bug-Form (gegengeprüft): eine Zeile bekommt, was zu einer anderen gehört."""
    fill, listed, single = lists[kind]
    fill()
    db.expire_all()
    found = listed(100)
    assert not reading.active()
    db.expire_all()
    assert [x.model_dump() for x in found] == [x.model_dump() for x in single(100)]
    if kind == "orders":
        assert len({x.state for x in found}) >= 3
        return
    versions = [v for x in found for v in x.versions]
    seen = {v.state for v in versions}
    assert any(v.confirmed_by for v in versions) and any(v.may_confirm or v.confirm_problem for v in versions)
    if kind == "templates":
        assert seen >= {"valid", "waiting"}
        return
    assert seen >= {"valid", "waiting", "use_up", "used_up", "blocked"}, seen
    assert {v.onshape for v in versions} == {None, "written", "failed"} and any(v.step for v in versions)
    assert any(v.until_order for v in versions) and any(x.replaces for x in found) and any(x.replaced_by for x in found)
    assert any(x.deadline_template for x in found) and any(not x.versions for x in found)


def test_a_successor_outside_the_list_costs_no_query_per_row(db, lists, staff):  # noqa: F811
    """Gesucht sind nur die ersetzten Artikel – ihre Nachfolger heissen anders und stehen nicht in der Liste."""
    fill = lists["articles"][0]
    counts = []
    for wanted in (1, 3):
        while len(article_routes.list_articles("Abgelöst", 100, 0, db, staff)) < wanted:
            fill()
        counts.append(_count(db, lambda: article_routes.list_articles("Abgelöst", 100, 0, db, staff)))
    assert counts[1] <= counts[0], counts
    assert all(x.replaced_by.name == "Nachfolger" for x in article_routes.list_articles("Abgelöst", 100, 0, db, staff))


@pytest.mark.parametrize("kind", ["articles", "templates", "orders"])
def test_the_queries_do_not_grow_with_the_rows(db, lists, kind, monkeypatch):  # noqa: F811
    """Der Wächter: dieselben Lagen einmal und fünfmal – gleich viele Abfragen."""
    fill, listed, _ = lists[kind]
    model = {"articles": Article, "templates": Template, "orders": Order}[kind]
    before = db.query(model).count()                    # was andere Tests gespeichert haben, zählt nicht
    fill()
    rows = db.query(model).count() - before
    few = _count(db, lambda: listed(rows))
    for _ in range(4):
        fill()
    many = _count(db, lambda: listed(5 * rows))
    assert len(listed(5 * rows)) == 5 * rows and many <= few, f"{rows} Zeilen {few} Abfragen, {5 * rows} Zeilen {many}"
    # Gegenprobe: ohne das Bündeln schlägt der Wächter an.
    monkeypatch.setattr(reading, "expect", lambda *a: None)
    assert _count(db, lambda: listed(5 * rows)) > many + rows
