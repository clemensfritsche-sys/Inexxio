"""►►► **E14 «Termine, Woche, Fristen, «gehört zu», Ausbau»** – R46, R52–R56, W15. ◄◄◄

Je Regel ein Test, je Wächter die Gegenprobe."""

from __future__ import annotations

import ast
from types import SimpleNamespace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal as D
from pathlib import Path

import pytest

from app.core import clock
from app.domain import deadline as dd
from app.domain import planning as dp
from app.domain import task_order
from app.domain import template as tpl
from app.domain.errors import Conflict, Invalid
from app.models import StepUse, TaskFocus, TaskTake, Version
from app.services import (articles, deadlines, documents, now, orders, pieces, planning, removals, steps, tasks, time_book,
                          uses)
from tests.factories import new_firm, new_person, party
from tests.test_e12_womit import PART, _article, _done, _flow, _order, bar, db, staff  # noqa: F401
from tests.test_geld import make_order

DAY = date(2027, 3, 10)                # ein Mittwoch
APP = Path(__file__).resolve().parents[1] / "app"


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


@pytest.fixture
def worker(db):  # noqa: F811
    who = new_person(db, "employee", first_name="Anna", last_name="Muster")
    who.competences = ["Bauen"]
    db.flush()
    return who


def _keys(db, *start):  # noqa: F811
    return {t.key: t for t in tasks.collect(db, tasks.staff_of(db)) if t.key.startswith(start)}


# ── Termine (R52) ───────────────────────────────────────────────────────────────────────────────────

def test_a_date_orders_the_task_and_never_holds_it(db, staff, bar):  # noqa: F811
    order, made = _order(db, staff, [], count=1)
    planning.set_date(db, staff, order, 1, day=DAY + timedelta(days=9), people_nrs=[staff.object_id])
    key = steps.key_of(order, 1)
    assert clock.local_day(_keys(db, key)[key].since) == DAY + timedelta(days=9)
    steps.done(db, staff, order, 1, made[0].object_id, scanned=True)      # neun Tage vorher – geht
    with pytest.raises(Conflict) as e:
        planning.set_date(db, staff, order, 1, day=DAY)
    assert e.value.field == "day"
    planning.set_date(db, staff, order, 1, day=None)                      # entfernen geht immer
    assert planning.dates_of(db, [order.id])[order.id] == {}


def test_anyone_who_can_takes_a_task_planned_for_another(db, staff, worker):  # noqa: F811
    order, _ = _order(db, staff, [], count=1)
    planning.set_date(db, staff, order, 1, day=DAY, people_nrs=[staff.object_id])
    tasks.take(db, worker, steps.key_of(order, 1))
    assert tasks.view(db, worker)


def test_now_shows_the_step_whose_date_names_me_first(db, staff, worker, monkeypatch):  # noqa: F811
    """Klickprüfung H1: das Zugeteilte verschwand hinter älteren, fremden Aufgaben – und der Auftrag stand zweimal da.
    Seit «Heute nötig zuerst» (22.12.2026) steht es an seinem Tag zuoberst, vorher in der Woche."""
    older = [_order(db, staff, [], count=1)[0] for _ in range(4)]
    mine, _ = _order(db, staff, [], count=1)
    planning.set_date(db, staff, older[0], 1, day=DAY - timedelta(days=5), people_nrs=[staff.object_id])
    planning.set_date(db, staff, mine, 1, day=DAY + timedelta(days=9), until=DAY + timedelta(days=10),
                      people_nrs=[worker.object_id])
    tasks.take(db, worker, steps.key_of(mine, 1))
    tasks.let_go(db, worker)
    assert mine.object_id not in [t.object_id for t in now.both(db, worker).now.next]
    monkeypatch.setattr(clock, "today", lambda: DAY + timedelta(days=9))
    seen = now.both(db, worker).now
    first = seen.next[0]
    assert first.why == "Dein Termin: heute"
    assert (first.key, first.day, first.until) == (steps.key_of(mine, 1), DAY + timedelta(days=9), DAY + timedelta(days=10))
    assert len(seen.next) == now.NEXT and seen.next[1].key != first.key
    assert mine.object_id not in [o.object_id for o in seen.orders]


def test_each_wrong_date_names_its_field(db, staff):  # noqa: F811
    order, _ = _order(db, staff, [], count=1)
    kunde = party(db, "Kunde")
    for kw, field in [({"day": DAY, "until": DAY - timedelta(days=1)}, "until"), ({"day": None, "until": DAY}, "day"),
                      ({"day": DAY, "people_nrs": [kunde.object_id]}, "people"),
                      ({"day": DAY, "until": DAY + timedelta(days=60)}, "until")]:
        with pytest.raises(Invalid) as e:
            planning.set_date(db, staff, order, 1, **kw)
        assert e.value.field == field


def _readers(names: set[str]) -> set[str]:
    """Welche Dateien aus ``app/domain`` und die Tore der Arbeit das Modul der Belegung laden."""
    out = set()
    for path in [*(APP / "domain").glob("*.py"), *(APP / "services" / f for f in names)]:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and any(a.name == "planning" for a in node.names):
                out.add(path.name)
    return out


def test_no_gate_reads_the_booking():
    """R53: eine Belegung ist Auskunft. Gegenprobe: der Sucher findet, wer den Termin wirklich liest."""
    assert _readers({"tasks.py", "checking.py", "finish.py", "uses.py"}) == set()
    assert _readers({"steps.py"}) == {"steps.py"}         # nur das Datum der Aufgabe


# ── Die Woche (R53) ─────────────────────────────────────────────────────────────────────────────────

def test_warnings_double_absent_skill_and_tool():
    a = dp.Slot("1:1", DAY, None, (7,), (50,))
    b = dp.Slot("2:1", DAY, DAY + timedelta(days=1), (7, 8), (50,))
    got = {(w.key, w.kind, w.about) for w in dp.warnings(DAY, [a, b], {8}, {"2:1": {8}}, {50: 1})}
    assert got == {("1:1", "double", 7), ("2:1", "double", 7), ("2:1", "absent", 8), ("2:1", "skill", 8),
                   ("1:1", "asset", 50), ("2:1", "asset", 50)}
    assert dp.warnings(DAY + timedelta(days=1), [a, b], set(), {}, {50: 1}) == []


def test_the_week_shows_what_is_planned_who_is_away_and_never_why(db, staff, worker, monkeypatch):  # noqa: F811
    order, _ = _order(db, staff, [], count=1)
    orders.update(db, order, {"due": DAY})
    planning.set_date(db, staff, order, 1, day=DAY, until=DAY + timedelta(days=1), people_nrs=[worker.object_id])
    monkeypatch.setattr(time_book, "absence_on",
                        lambda book, d: SimpleNamespace(minutes=None) if book.person.id == worker.id and d == DAY else None)
    got = planning.week(db)
    assert got["monday"] == date(2027, 3, 8) and [len(d["items"]) for d in got["days"]] == [0, 0, 1, 1, 0, 0, 0]
    wed = got["days"][2]
    assert wed["absent"] == ["Anna Muster"] and wed["items"][0]["warnings"] == ["Anna Muster: abwesend"]
    assert [x["object_id"] for x in wed["due"]] == [order.object_id]


def test_past_due_is_one_task_until_the_order_ends(db, staff):  # noqa: F811
    order, made = _order(db, staff, [], count=1)
    orders.update(db, order, {"due": DAY})
    assert not _keys(db, "order-due")
    orders.update(db, order, {"due": DAY - timedelta(days=1)})
    assert set(_keys(db, "order-due")) == {f"order-due:{order.object_id}"}
    from app.services import finish
    steps.done(db, staff, order, 1, made[0].object_id, scanned=True)
    assert not planning.closed(db, order)
    finish.finish(db, staff, order, made[0].object_id, "stock", scanned=True)
    assert planning.closed(db, order) and not _keys(db, "order-due")


# ── «Ich muss warten» (U136) ────────────────────────────────────────────────────────────────────────

def test_waiting_is_a_date_with_a_reason_and_lets_the_task_go(db, staff, worker):  # noqa: F811
    order, made = _order(db, staff, [], count=1)
    key = steps.key_of(order, 1)
    tasks.take(db, worker, key)
    planning.set_date(db, worker, order, 1, day=DAY + timedelta(days=2), reason=" Wind ")
    at = planning.dates_of(db, [order.id])[order.id][1]
    assert (at.day, at.reason, at.created_by) == (DAY + timedelta(days=2), "Wind", worker.id)
    assert db.get(TaskFocus, worker.object_id).task_key is None
    planning.set_date(db, worker, order, 1, day=DAY + timedelta(days=2), reason="Regen")   # ein anderer Grund ist neu
    assert planning.dates_of(db, [order.id])[order.id][1].reason == "Regen"
    steps.done(db, worker, order, 1, made[0].object_id, scanned=True)                      # sperrt nichts
    assert _keys(db, key) == {}


def test_waiting_lets_the_task_go_whoever_has_it(db, staff, worker):  # noqa: F811
    """Sagt das Büro «wartet», läuft auch die Zeit der Person nicht weiter, die den Schritt genommen hat."""
    order, _ = _order(db, staff, [], count=1)
    tasks.take(db, worker, steps.key_of(order, 1))
    planning.set_date(db, staff, order, 1, day=DAY + timedelta(days=2), reason="Wind")
    assert db.get(TaskFocus, worker.object_id).task_key is None


def test_waiting_keeps_the_planned_day_and_person(db, staff, worker, monkeypatch):  # noqa: F811
    """Der Termin bleibt unter dem Warten: «Es geht weiter» bringt ihn zurück, und auch der Wartetag selbst."""
    order, _ = _order(db, staff, [], count=1)
    plan, wait = DAY + timedelta(days=5), DAY + timedelta(days=2)
    planning.set_date(db, staff, order, 1, day=plan, people_nrs=[worker.object_id])

    def ruling():
        r = planning.dates_of(db, [order.id])[order.id].get(1)
        return r and (r.day, list(r.people), r.reason)
    planning.set_date(db, worker, order, 1, day=wait, reason="Wind")
    assert ruling() == (wait, [worker.object_id], "Wind")
    planning.set_date(db, worker, order, 1, day=None)
    assert ruling() == (plan, [worker.object_id], None)
    planning.set_date(db, worker, order, 1, day=wait, reason="Regen")
    monkeypatch.setattr(clock, "today", lambda: wait)
    assert ruling() == (plan, [worker.object_id], None)
    monkeypatch.setattr(clock, "today", lambda: DAY)
    planning.set_date(db, worker, order, 1, day=None)
    planning.set_date(db, staff, order, 1, day=None)                      # ohne Warten entfernt es den Termin
    assert ruling() is None


def test_a_plain_date_keeps_the_task(db, staff, worker):  # noqa: F811
    """Gegenprobe: nur «Ich muss warten» lässt los – ein Termin nicht."""
    order, _ = _order(db, staff, [], count=1)
    tasks.take(db, worker, steps.key_of(order, 1))
    planning.set_date(db, worker, order, 1, day=DAY + timedelta(days=2))
    assert db.get(TaskFocus, worker.object_id).task_key == steps.key_of(order, 1)


def test_waiting_needs_a_reason_and_a_later_day(db, staff):  # noqa: F811
    order, _ = _order(db, staff, [], count=1)
    for kw, field in [({"day": DAY + timedelta(days=1), "reason": "  "}, "reason"), ({"day": None, "reason": "Wind"}, "day"),
                      ({"day": DAY, "reason": "Wind"}, "day"), ({"day": DAY + timedelta(days=1), "reason": "x" * 201}, "reason")]:
        with pytest.raises(Invalid) as e:
            planning.set_date(db, staff, order, 1, **kw)
        assert e.value.field == field


def test_on_its_day_the_step_is_back_on_top(db, staff, worker, monkeypatch):  # noqa: F811
    order, _ = _order(db, staff, [], count=1)
    planning.set_date(db, worker, order, 1, day=DAY + timedelta(days=1), reason="Wind")
    key = steps.key_of(order, 1)
    assert tasks.place_of(_keys(db, key)[key], worker.object_id).group == task_order.LATER
    monkeypatch.setattr(clock, "today", lambda: DAY + timedelta(days=1))
    assert tasks.place_of(_keys(db, key)[key], worker.object_id).group == task_order.TODAY


def test_waiting_past_the_due_day_tells_the_office_at_once(db, staff):  # noqa: F811
    order, made = _order(db, staff, [], count=1)
    orders.update(db, order, {"due": DAY + timedelta(days=3)})
    planning.set_date(db, staff, order, 1, day=DAY + timedelta(days=3), reason="Wind")
    assert not _keys(db, "order-due")                                     # genau auf den Tag geht es noch auf
    planning.set_date(db, staff, order, 1, day=DAY + timedelta(days=4))
    assert not _keys(db, "order-due")                                     # ein Termin ohne Grund ist Planung
    planning.set_date(db, staff, order, 1, day=DAY + timedelta(days=4), reason="Wind")
    [task] = _keys(db, "order-due").values()
    assert (task.part, task.competence) == ("termine", "Büro")
    assert tasks.place_of(task, None).group == task_order.TODAY
    orders.update(db, order, {"due": DAY + timedelta(days=9)})
    assert not _keys(db, "order-due")                                     # verschoben – erledigt
    orders.update(db, order, {"due": DAY + timedelta(days=3)})
    steps.done(db, staff, order, 1, made[0].object_id, scanned=True)
    assert not _keys(db, "order-due")


def test_an_order_without_its_pieces_has_not_begun(db, staff):  # noqa: F811
    assert not planning.closed(db, make_order(db, staff, content=_flow([])))


# ── Fristen (R54–R56) ───────────────────────────────────────────────────────────────────────────────

def _proof(db, staff, p, until, name="Zeugnis"):  # noqa: F811
    doc, _ = documents.file(db, raw=f"%PDF-1.4 {name} {until}".encode(), filename="z.pdf", mime="application/pdf",
                            art="Zeugnis", name=name, source="file", refs=[documents.RefIn(object_id=p.object_id)],
                            actor=staff)
    doc.valid_until = until
    db.flush()
    return doc


def test_at_a_piece_the_newest_paper_replaces_the_deadline_of_the_old():
    old, new = dd.Paper(1, 9, "Zeugnis", DAY), dd.Paper(2, 9, "Zeugnis", DAY + timedelta(days=365))
    other = dd.Paper(3, 9, "Police", DAY)
    assert dd.current([old, new, other], {9}) == [other, new]
    assert dd.current([old, new, other]) == [old, other, new]              # an Person und Firma zählt jedes
    assert dd.current([old, new, other], {9}, {(2, 9)}) == [old, other]    # abgelöst fällt vorher weg


def test_what_may_replace_a_deadline():
    """Gleiche Art zuoberst, länger gültig; ohne Datum nur gleiche Art; nie kürzer, nie an einem anderen Ding."""
    old = dd.Paper(1, 9, "Police", DAY)
    same, other = dd.Paper(2, 9, "Police", DAY + timedelta(days=10)), dd.Paper(3, 9, "Vertrag", DAY + timedelta(days=99))
    papers = [old, other, same, dd.Paper(4, 9, "Police", DAY), dd.Paper(5, 8, "Police", DAY + timedelta(days=9))]
    endless = [dd.Paper(6, 9, "Police", date.max), dd.Paper(7, 9, "Vertrag", date.max)]
    assert [p.document for p in dd.replacements(old, papers, endless)] == [6, 2, 3]


def _doc(db, staff, thing, name, until, art="Police", viewers=None):  # noqa: F811
    doc, _ = documents.file(db, raw=f"%PDF-1.4 {name} {thing.object_id}".encode(), filename="p.pdf", mime="application/pdf",
                            art=art, name=name, source="file", refs=[documents.RefIn(object_id=thing.object_id)],
                            actor=staff, viewers=viewers)
    doc.valid_until = until
    db.flush()
    return doc


def _set_lead(db, staff, doc, **body):  # noqa: F811
    from app.routers.documents import set_valid_until
    from app.schemas.finish import ValidUntilIn
    set_valid_until(doc.object_id, ValidUntilIn(**body), db, staff)


def _open(db, staff, thing):  # noqa: F811
    return [d["document"] for d in deadlines.view(db, staff, thing.object_id)]


def test_at_a_firm_every_paper_counts_until_someone_says_what_replaces_it(db, staff):  # noqa: F811
    """Bug-Form: die längere Haftpflicht verschwieg die Maschinenversicherung derselben Art."""
    firm = new_firm(db, "Kunde")
    a = _doc(db, staff, firm, "Haftpflicht", DAY + timedelta(days=20))
    b = _doc(db, staff, firm, "Maschinen", DAY + timedelta(days=300))
    assert list(_keys(db, "deadline")) == [f"deadline:{a.object_id}:{firm.object_id}"]
    deadlines.drop(db, staff, firm.object_id, a.object_id, by=b.object_id)
    assert not _keys(db, "deadline") and _open(db, staff, firm) == [b.object_id]
    c = _doc(db, staff, firm, "Neu", DAY + timedelta(days=600), art="Vertrag")
    deadlines.drop(db, staff, firm.object_id, b.object_id, by=c.object_id)
    assert _open(db, staff, firm) == [c.object_id]
    assert deadlines.view(db, staff, firm.object_id)[0]["replacements"] == []
    a.valid_until = DAY + timedelta(days=21)                               # ein anderes Datum ist eine neue Frist
    db.flush()
    assert _open(db, staff, firm) == [a.object_id, c.object_id]


@pytest.mark.parametrize("how", ["deleted", "detached", "scan"])
def test_a_replacement_works_only_while_the_new_paper_hangs_there(db, staff, how):  # noqa: F811
    firm = new_firm(db, "Kunde")
    a = _doc(db, staff, firm, "Alt", DAY + timedelta(days=5))
    b = _doc(db, staff, firm, "Neu", DAY + timedelta(days=370))
    deadlines.drop(db, staff, firm.object_id, a.object_id, by=b.object_id)
    if how == "scan":                                                      # der Scan des neuen gilt an seiner Stelle
        scan = _doc(db, staff, staff, "Scan", None)
        documents.replace(db, scan, b.object_id, staff)
        assert a.object_id not in _open(db, staff, firm)
        return
    documents.detach(db, b, documents.refs_of(db, [b.id])[b.id][0].id)
    if how == "deleted":
        documents.delete(db, b, "falsch", staff)
    assert _open(db, staff, firm) == [a.object_id]
    assert _keys(db, f"deadline:{a.object_id}")


def test_a_wrong_replacement_is_refused_at_its_field_without_a_name(db, staff, worker):  # noqa: F811
    firm, elsewhere = new_firm(db, "Kunde"), new_firm(db, "Andere")
    a = _doc(db, staff, firm, "Alt", DAY + timedelta(days=50))
    closed = _doc(db, staff, firm, "Geheim", DAY + timedelta(days=90), viewers=[staff.object_id])
    bad = [_doc(db, staff, firm, "Kurz", DAY), _doc(db, staff, elsewhere, "Fremd", DAY + timedelta(days=90)), a, closed,
           _doc(db, staff, firm, "Offen", None, art="Vertrag")]
    for doc in bad:
        with pytest.raises(Invalid) as e:
            deadlines.drop(db, worker, firm.object_id, a.object_id, by=doc.object_id)
        assert e.value.field == "by" and doc.name not in e.value.detail and str(doc.object_id) not in e.value.detail
    with pytest.raises(Invalid) as e:
        deadlines.drop(db, worker, firm.object_id, a.object_id)
    assert e.value.field == "reason"
    endless = _doc(db, staff, firm, "Unbefristet", None)
    deadlines.drop(db, worker, firm.object_id, a.object_id, by=endless.object_id)
    assert a.object_id not in _open(db, staff, firm)


def test_a_private_paper_of_a_person_is_no_deadline_for_others(db, staff, worker):  # noqa: F811
    """Bug-Form: gefragt wurde nur das Schloss – ein Papier am privaten Teil (Absenz, Anstellung) stand jedem da."""
    who = new_person(db, "employee")
    _doc(db, staff, who, "Offen", DAY + timedelta(days=50))
    for name, until in (("Privat", DAY + timedelta(days=90)), ("Privat ohne Ende", None)):
        doc = _doc(db, staff, who, name, until)
        documents.refs_of(db, [doc.id])[doc.id][0].part = "staff:1"
    db.flush()
    (row,) = deadlines.view(db, worker, who.object_id)
    assert row["name"] == "Offen" and row["replacements"] == []
    assert len(deadlines.view(db, staff, who.object_id)[0]["replacements"]) == 2
    doc = _doc(db, staff, who, "Ausweis", DAY + timedelta(days=5))
    worker.competences = ["Büro"]
    assert any(t.key.startswith("deadline:") for t in tasks.view(db, worker).visible)
    documents.refs_of(db, [doc.id])[doc.id][0].part = "staff:2"
    db.flush()
    assert not any(t.key.startswith("deadline:") for t in tasks.view(db, worker).visible)
    assert any(t.key == f"deadline:{doc.object_id}:{who.object_id}" for t in tasks.view(db, staff).visible)


def test_at_a_piece_a_paper_without_a_date_replaces_nothing_by_itself(db, staff, bar):  # noqa: F811
    a = _doc(db, staff, bar[1], "Zeugnis", DAY, art="Zeugnis")
    _doc(db, staff, bar[1], "Ohne", None, art="Zeugnis")
    assert _open(db, staff, bar[1]) == [a.object_id]


def test_the_migration_keeps_only_the_long_gone_quiet(db, staff, monkeypatch):  # noqa: F811
    """Verdeckt und abgelaufen: still. Verdeckt, aber noch gültig: eine Aufgabe. Ein Papier an zwei Dingen nur dort still,
    wo es verdeckt ist. Ein zweites Mal gerechnet: nichts Neues."""
    from app.models import Log
    monkeypatch.undo()
    today, one, two = clock.today(), new_firm(db, "Eins"), new_firm(db, "Zwei")
    gone = _doc(db, staff, one, "Alt", today - timedelta(days=30))
    documents.attach(db, gone, two.object_id)
    soon = _doc(db, staff, one, "Bald", today + timedelta(days=20))
    new = _doc(db, staff, one, "Neu", today + timedelta(days=400))
    raw = (APP.parent / "alembic/versions/275_frist_abgeloest.py").read_text(encoding="utf-8")
    sql = "DO $do$" + raw.split("DO $do$", 1)[1].split("$do$;", 1)[0] + "$do$;"
    for _ in range(2):
        db.connection().exec_driver_sql(sql)
    said = db.query(Log).filter(Log.event == deadlines.EVENT, Log.object_id.in_([one.object_id, two.object_id])).all()
    assert [(e.object_id, e.payload["document"], e.payload["by"]) for e in said] == [(one.object_id, gone.object_id, new.object_id)]
    assert _open(db, staff, one) == [soon.object_id, new.object_id] and _open(db, staff, two) == [gone.object_id]


def test_the_lead_stands_at_the_paper(db, staff, bar):  # noqa: F811
    """90 Tage an der Police einer Firma; leer sind es 30. Am Stück geht das Papier dem Artikel vor, und ein feststehendes
    Datum (Prüfprotokoll des ERP) hält den Vorlauf nicht fest."""
    firm = new_firm(db, "Versicherer")
    doc = _doc(db, staff, firm, "Haftpflicht", DAY + timedelta(days=80))
    assert not _keys(db, "deadline")
    _set_lead(db, staff, doc, lead_days=90)
    assert _keys(db, "deadline") and doc.valid_until == DAY + timedelta(days=80)
    assert deadlines.view(db, staff, firm.object_id)[0]["since"] == DAY - timedelta(days=10)
    _set_lead(db, staff, doc, valid_until=DAY + timedelta(days=85))
    assert doc.lead_days == 90
    _set_lead(db, staff, doc, lead_days=None)
    assert not _keys(db, "deadline")
    articles.update(db, bar[0], {"deadline_lead_days": 45})
    proof = _proof(db, staff, bar[1], DAY + timedelta(days=40))
    proof.facts = {"valid_until": "2027-04-19"}
    _set_lead(db, staff, proof, lead_days=10)
    assert not _keys(db, "deadline")


def test_a_deadline_becomes_a_task_rests_while_an_order_runs_and_comes_back(db, staff, bar):  # noqa: F811
    p = bar[1]
    doc = _proof(db, staff, p, DAY + timedelta(days=40))
    assert not _keys(db, "deadline")                      # Vorlauf ohne Angabe: 30 Tage
    articles.update(db, bar[0], {"deadline_lead_days": 45})
    key = f"deadline:{doc.object_id}:{p.object_id}"
    assert set(_keys(db, "deadline")) == {key}
    order = make_order(db, staff, content=_flow([]))
    pieces.grip(db, staff, order, p)
    order.deadline_document_id = doc.id
    db.flush()
    assert not _keys(db, "deadline") and deadlines.view(db, staff, p.object_id)[0]["state"] == "running"
    from app.services import finish
    steps.done(db, staff, order, 1, p.object_id, scanned=True)
    finish.finish(db, staff, order, p.object_id, "stock", scanned=True)
    assert set(_keys(db, "deadline")) == {key}            # fertig, aber kein neues Zeugnis: nicht vergessen
    _proof(db, staff, p, DAY + timedelta(days=400), "Neues Zeugnis")
    assert not _keys(db, "deadline")


def test_drop_a_deadline_only_for_this_date(db, staff, bar):  # noqa: F811
    p = bar[1]
    doc = _proof(db, staff, p, DAY)
    with pytest.raises(Invalid) as e:
        deadlines.drop(db, staff, p.object_id, doc.object_id, " ")
    assert e.value.field == "reason"
    deadlines.drop(db, staff, p.object_id, doc.object_id, "Gerät wird ersetzt")
    assert not _keys(db, "deadline")
    with pytest.raises(Conflict):
        deadlines.drop(db, staff, p.object_id, doc.object_id, "noch einmal")
    doc.valid_until = DAY + timedelta(days=5)
    db.flush()
    assert _keys(db, "deadline")


def test_a_scrapped_piece_has_no_deadline(db, staff, bar, monkeypatch):  # noqa: F811
    _proof(db, staff, bar[1], DAY)
    assert _keys(db, "deadline")
    monkeypatch.setattr(deadlines, "_gone", lambda db, held: {p.object_id for p in held})
    assert not _keys(db, "deadline")


def test_r55_the_earlier_of_months_and_meter():
    read = [dd.Reading(DAY - timedelta(days=100), D(1000)), dd.Reading(DAY, D(1500))]        # 5 h je Tag
    got = dd.propose(DAY, 12, 500, read)
    assert (got.until, got.by, got.at_meter) == (DAY + timedelta(days=100), "meter", D(2000))
    assert dd.propose(DAY, 1, 500, read).by == "months"
    assert dd.propose(DAY, 12, 500, read[:1]).by == "months"        # ein Stand allein sagt nichts
    assert dd.propose(DAY, None, 500, read[:1]) is None
    assert dd.propose(date(2027, 1, 31), 1, None, []).until == date(2027, 2, 28)


def test_the_proposal_reads_the_interval_of_the_article(db, staff, bar):  # noqa: F811
    articles.update(db, bar[0], {"check_months": 12})
    assert deadlines.proposal(db, bar[1])["until"] == date(2028, 3, 10)


# ── «Gehört zu» (R46) ───────────────────────────────────────────────────────────────────────────────

def test_belongs_to_changes_any_time_but_never_in_a_circle(db, staff):  # noqa: F811
    a, b, c = (make_order(db, staff) for _ in range(3))
    orders.update(db, b, {"belongs_to": a.object_id})
    orders.update(db, c, {"belongs_to": b.object_id})
    assert orders.below(db, a.object_id) == {b.object_id, c.object_id}
    for parent in (a.object_id, c.object_id):
        with pytest.raises(Invalid) as e:
            orders.update(db, a, {"belongs_to": parent})
        assert e.value.field == "belongs_to"
    orders.update(db, c, {"belongs_to": None})
    assert orders.below(db, a.object_id) == {b.object_id}


def test_the_order_answer_names_its_parts(db, staff):  # noqa: F811
    from app.routers.orders import view
    a = make_order(db, staff)
    b, _ = _order(db, staff, [], count=2)
    orders.update(db, b, {"belongs_to": a.object_id})
    [part] = view(db, a).parts
    assert (part.object_id, part.done, part.total, part.state) == (b.object_id, 0, 2, None)


# ── Ausbau (W15) ────────────────────────────────────────────────────────────────────────────────────

FROM = tpl.clean({"billing": "none", "start": {"pieces": "from"}, "finish": {"good": "stock"}, "steps": [
    {"what": "Prüfen", "who": ["Bauen"], "where": "here", "sometimes": False}]})


def _built(db, staff, bar, quantity, origin="found"):  # noqa: F811
    """Ein Gerät, in das ``quantity`` Meter Rohr verbaut sind – die Entnahme dazu."""
    found, stange = bar
    order, (device,) = _order(db, staff, [{"article": found.object_id, "quantity": quantity}], count=1, origin=origin)
    _done(db, staff, order, device, stange)
    return device, db.query(StepUse).filter(StepUse.piece_id == stange.id).one(), order


def _out(db, staff, device, *rows):  # noqa: F811
    order = make_order(db, staff, content=FROM)
    return order, removals.start(db, staff, order, device.object_id, list(rows))


def test_a_whole_piece_comes_back_with_its_number(db, staff, bar):  # noqa: F811
    """R11: ein gescanntes Stück entsteht nie neu – ganz verbaut kommt es mit seiner Nummer zurück."""
    stange = bar[1]
    device, use, _ = _built(db, staff, bar, "6")
    assert pieces.seen(db, stange).rest == 0
    order, (part,) = _out(db, staff, device, {"use": use.id})
    assert part.id == stange.id and pieces.seen(db, part).rest == 6
    assert uses.contains(db, device) == [] and removals.inside(db, device) == []
    assert steps.load(db, order).prog.units == [part.id]


def test_a_part_of_a_quantity_becomes_a_new_piece(db, staff, bar):  # noqa: F811
    device, use, first = _built(db, staff, bar, "2")
    _, (part,) = _out(db, staff, device, {"use": use.id, "quantity": "0.5"})
    assert part.id != bar[1].id and (part.content, part.lot, part.origin) == (D("0.5"), "L-17", "removed")
    assert [x.left for x in removals.inside(db, device)] == [D("1.5")]
    assert pieces.seen(db, bar[1]).rest == 4               # die Stange bekommt nichts zurück
    with pytest.raises(Invalid) as e:
        _out(db, staff, device, {"use": use.id, "quantity": "2"})
    assert e.value.field == "removals.0.quantity"
    with pytest.raises(Conflict):                          # das «erledigt» darunter bleibt
        steps.undo(db, staff, first, db.get(StepUse, use.id).fact_id, "Irrtum")


def test_what_is_taken_out_belongs_to_whom_the_device_belongs(db, staff, bar):  # noqa: F811
    """R16: aus dem Gerät des Kunden bleibt es seins – auch wenn das Teil einmal unseres war."""
    device, use, _ = _built(db, staff, bar, "6", origin="customer")
    _, (part,) = _out(db, staff, device, {"use": use.id})
    assert pieces.ours(db, [part]) == {part.id: False}
    assert pieces.seen(db, part).state != "free"


def test_a_part_never_recorded_becomes_pieces_without_a_price(db, staff, bar):  # noqa: F811
    device, _, _ = _built(db, staff, bar, "1")
    motor = _article(db, staff, PART, "Motor alt")
    _, made = _out(db, staff, device, {"article": motor.object_id, "count": 2})
    assert len(made) == 2 and set(pieces.costs(db, made).values()) == {None}


def test_the_start_from_a_piece_wants_device_and_parts(db, staff, bar):  # noqa: F811
    device, use, _ = _built(db, staff, bar, "1")
    order = make_order(db, staff, content=FROM)
    for nr, rows, field in [(None, [{"use": use.id}], "device"), (device.object_id, [], "removals"),
                            (device.object_id, [{}], "removals.0"),
                            (device.object_id, [{"use": use.id}, {"use": use.id}], "removals.1.use")]:
        with pytest.raises(Invalid) as e:
            removals.start(db, staff, order, nr, rows)
        assert e.value.field == field


# ── Mit der Aufgabe endet ihre Zeit ─────────────────────────────────────────────────────────────────

def test_an_order_grips_its_piece_at_the_start(db, staff, bar):  # noqa: F811
    """«Starten» an der Frist eines Stücks: der Auftrag hat es gleich – ganz oder gar nicht."""
    ready = make_order(db, staff, content=_flow([]))
    nr = db.get(Version, ready.version_id).thing_object_id
    data = {"template": nr, "party": staff.object_id, "piece": bar[1].object_id}
    order = orders.create(db, staff, data)
    assert steps.load(db, order).prog.units == [bar[1].id]
    with pytest.raises(Conflict) as e:
        orders.create(db, staff, data)
    assert e.value.field == "piece"
    free = db.get(Version, make_order(db, staff).version_id).thing_object_id
    with pytest.raises(Invalid) as e:
        orders.create(db, staff, {**data, "template": free})
    assert e.value.field == "piece"


def test_the_time_ends_with_the_task(db, staff, worker):  # noqa: F811
    """Ohne ``settle`` liefe die Zeit am fertigen Auftrag weiter, bis jemand die nächste Aufgabe nimmt."""
    order, made = _order(db, staff, [], count=2)
    tasks.take(db, worker, steps.key_of(order, 1))
    last = lambda: (db.query(TaskTake).filter(TaskTake.person_object_id == worker.object_id)  # noqa: E731
                    .order_by(TaskTake.id.desc()).first().object_id)
    steps.done(db, worker, order, 1, made[0].object_id, scanned=True)
    tasks._before_save(db)
    assert last() == order.object_id                      # ein Stück ist noch offen
    steps.done(db, worker, order, 1, made[1].object_id, scanned=True)
    assert last() == order.object_id                      # Gegenprobe: das Beenden selbst räumt nicht auf …
    before = clock.utcnow()
    tasks._before_save(db)                                # … sondern das Speichern, gleich danach
    end = db.query(TaskTake).filter(TaskTake.person_object_id == worker.object_id).order_by(TaskTake.id.desc()).first()
    assert end.object_id is None and before <= end.at <= clock.utcnow()
    assert db.get(TaskFocus, worker.object_id).task_key is None


def test_every_save_tidies_the_taken_tasks(db, staff, worker, monkeypatch):  # noqa: F811
    """EINE Stelle: jedes Speichern einer Sitzung des Dienstes – auch wenn eine ganz andere Handlung die Aufgabe
    erledigt (hier: der Auftrag wird storniert). Ein Lesen und ein Sicherungspunkt räumen nicht auf, und scheitert
    das Aufräumen, gilt die Handlung trotzdem."""
    from sqlalchemy import event
    from app.core.database import SessionLocal
    from app.schemas.money import CancelIn
    from app.services import credits
    assert event.contains(SessionLocal, "before_commit", tasks._before_save)
    order, _ = _order(db, staff, [], count=1)
    tasks.take(db, worker, steps.key_of(order, 1))
    held = lambda: db.get(TaskFocus, worker.object_id).task_key  # noqa: E731
    credits.cancel(db, staff, order.object_id, CancelIn(reason="Irrtum"))
    with db.begin_nested():
        pass
    assert held() is not None
    monkeypatch.setattr(tasks, "settle", lambda _db: 1 / 0)
    tasks._before_save(db)
    assert held() is not None
    monkeypatch.undo()
    tasks._note_write(db, None)
    tasks._before_save(db)
    assert held() is None


def test_spans_split_a_block_at_each_take():
    from app.domain import steps as ds
    at = lambda h: datetime(2027, 3, 10, h, tzinfo=timezone.utc)  # noqa: E731
    got = list(ds.spans([(at(7), at(12))], [(at(8), 1), (at(10), None)]))
    assert [(o, n) for _, o, n in got] == [(None, 60), (1, 120), (None, 120)]


def test_the_article_names_its_deadline_template(db, staff):  # noqa: F811
    """Die Vorlage für «Starten» heisst am Artikel wie sie selbst – nicht leer."""
    from app.routers.articles import _template_ref
    order = make_order(db, staff)
    nr = db.get(Version, order.version_id).thing_object_id
    assert _template_ref(db, nr).name == "Service Regie" and _template_ref(db, None) is None
