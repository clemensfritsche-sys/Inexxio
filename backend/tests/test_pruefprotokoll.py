"""►►► **Das Prüfprotokoll je Stück** (R42, R54, R55) – eines je Stück, eine Lesart, wann es gilt. ◄◄◄

``finish_papers.protocols_that_count`` entscheidet für das Tor T6, für die Fristen und für die Ablösung dasselbe."""

from datetime import date, timedelta
from pathlib import Path

import pytest
from sqlalchemy import event

from app.core import clock
from app.domain import template as tpl
from app.domain.errors import Conflict, Invalid
from app.models import Document, DocumentRef, Version
from app.routers import documents as document_routes
from app.schemas.finish import ValidUntilIn
from app.schemas.step import AnswerIn
from app.services import (articles, checking, deadlines, documents, finish, finish_papers, money, objects, pieces, steps,
                          tasks)
from tests.factories import fill_conformity, new_person, party
from tests.test_e13_schluss import PART, _article, db, staff  # noqa: F401
from tests.test_geld import make_order

TODAY = clock.today()

FIELD = finish_papers.PROTOCOL_FIELD


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: TODAY)


def _inspect(papers=("protocol",), good="customer"):
    return tpl.clean({"billing": "none", "start": {"pieces": "existing"}, "finish": {"good": good, "papers": list(papers)},
                      "steps": [{"what": "Prüfen", "who": ["Bauen"], "where": "here", "sometimes": False,
                                 "checks": [{"ask": "Bremse gut", "form": "yesno", "expect": True}]}]})


def _case(db, staff, count=2, **kw):  # noqa: F811
    """Ein Auftrag mit geprüften Kranen – ohne Frist, ohne Prüfvorlage."""
    crane = _article(db, staff, PART, "Kran")
    articles.update(db, crane, {"check_months": 12})
    made = pieces.receive(db, staff, crane, pieces.Incoming(origin="found", count=count, reason="Bestand"))
    order = make_order(db, staff, content=_inspect(**kw), customer=party(db, "Kunde"))
    for p in made:
        pieces.grip(db, staff, order, p)
    return order, made


def _test(db, staff, order, p, good=True):  # noqa: F811
    return steps.done(db, staff, order, 1, p.object_id, scanned=True, answers=[AnswerIn(point=0, values=[good])])


def _make(db, staff, order, *rows):  # noqa: F811
    return finish_papers.make_protocol(db, staff, order, [{"piece": p.object_id, "valid_until": u} for p, u in rows])


def _paper(db, staff, p, until, art="Prüfprotokoll"):  # noqa: F811
    doc, _ = documents.file(db, raw=f"%PDF-1.4 {art} {until} {p.object_id}".encode(), filename="z.pdf", mime="application/pdf",
                            art=art, name=art, source="file", refs=[documents.RefIn(object_id=p.object_id)], actor=staff)
    doc.valid_until = until
    db.flush()
    return doc


def _open(db, staff, p):  # noqa: F811
    return [d["document"] for d in deadlines.view(db, staff, p.object_id)]


def _states(db, staff, p):  # noqa: F811
    return {d["art"]: d["state"] for d in deadlines.view(db, staff, p.object_id)}


def _due(db):  # noqa: F811
    return {t.key.split(":", 1)[1] for t in tasks.collect(db, tasks.staff_of(db)) if t.key.startswith("deadline:")}


def _counts(db, order):  # noqa: F811
    return {p for _, p in finish_papers.protocols_that_count(db, [order.object_id])}


def _why(db, staff, order, p):  # noqa: F811
    with pytest.raises(Conflict) as e:
        finish.finish(db, staff, order, p.object_id, "customer", scanned=True)
    return e.value.detail


def _correct(db, staff, order, p, good):  # noqa: F811
    got = steps.load(db, order)
    fact = {f.id for f in got.facts if f.piece_id == p.id}
    old = [a for a in got.answers if a.fact_id in fact][-1]
    checking.correct(db, staff, order, old.id, AnswerIn(point=0, values=[good]), "falsch abgelesen")


# ── Je Stück ein Papier ─────────────────────────────────────────────────────────────────────────────

def test_two_cranes_one_click_two_papers(db, staff):  # noqa: F811
    """Bug-Form: ein Sammelpapier am Auftrag, am Stück nichts – oder das zweite heisst «(2)»."""
    order, (a, b) = _case(db, staff)
    for p in (a, b):
        _test(db, staff, order, p)
    docs = _make(db, staff, order, (a, None), (b, None))
    assert [r.n for r in finish_papers.papers_of(db, order.object_id, FIELD)] == [1, 2]
    for p, doc in zip((a, b), docs):
        here = {(r.object_id, r.field) for r in documents.refs_of(db, [doc.id])[doc.id]}
        assert here == {(order.object_id, FIELD), (p.object_id, None)} and doc.facts["valid_until"] is None
        assert "(2)" not in doc.name and "(2)" not in documents.raw_of(db, doc).decode()
        assert objects.obj_nr(p.object_id) in doc.name
    (again,) = _make(db, staff, order, (a, None))
    assert "(2)" in again.name and "(2)" in documents.raw_of(db, again).decode()


def test_one_in_rework_the_other_goes(db, staff):  # noqa: F811
    order, (a, b) = _case(db, staff)
    _test(db, staff, order, a)
    with pytest.raises(Invalid) as e:
        _make(db, staff, order, (a, None), (b, None))
    assert e.value.field == "rows.1.piece" and not finish_papers.papers_of(db, order.object_id, FIELD)   # ganz oder gar nicht
    view = finish.view(db, staff, order)
    assert [r.piece for r in view.protocol_rows] == [a.object_id] and view.protocol_rows[0].document is None
    (first,) = _make(db, staff, order, (a, None))
    assert "Prüfprotokoll" not in _why(db, staff, order, b)                  # zuerst der Schritt
    _test(db, staff, order, b)
    assert "Prüfprotokoll" in _why(db, staff, order, b)                      # nur A hat eines
    _make(db, staff, order, (b, None))
    assert _counts(db, order) == {a.id, b.id}
    assert finish.view(db, staff, order).protocol_rows[0].document == first.object_id
    assert finish.finish(db, staff, order, a.object_id, "customer", scanned=True).outcome == "good"


def _collective(db, staff, order, made):  # noqa: F811
    """Ein Papier von früher: eines für alle, ohne Referenz am Stück."""
    return finish_papers._file(db, staff, html="<p>alt</p>", art="Prüfprotokoll", name="Auftrag", at=order.object_id, field=FIELD,
                               n=1, facts={"piece_ids": [p.id for p in made]})


def test_an_old_collective_paper_still_counts_and_the_migration_hangs_it_once(db, staff):  # noqa: F811
    order, made = _case(db, staff)
    for p in made:
        _test(db, staff, order, p)
    doc = _collective(db, staff, order, made)
    assert _counts(db, order) == {p.id for p in made}
    raw = (Path(__file__).resolve().parents[1] / "alembic/versions/278_protokoll_am_stueck.py").read_text(encoding="utf-8")
    sql = raw.split('REFS = """', 1)[1].split('"""', 1)[0]
    for _ in range(2):
        db.connection().exec_driver_sql(sql)
    here = db.query(DocumentRef.object_id).filter(DocumentRef.document_id == doc.id, DocumentRef.field.is_(None)).all()
    assert sorted(i for (i,) in here) == sorted(p.object_id for p in made)


# ── Wann es gilt ────────────────────────────────────────────────────────────────────────────────────

def test_a_corrected_answer_takes_the_protocol_back(db, staff):  # noqa: F811
    order, (a, b) = _case(db, staff)
    for p in (a, b):
        _test(db, staff, order, p)
    _make(db, staff, order, (a, None), (b, None))
    _correct(db, staff, order, a, True)
    assert "Prüfprotokoll" in _why(db, staff, order, a) and _counts(db, order) == {b.id}


def test_a_blocked_finish_brings_the_old_deadline_back_and_the_undo_the_protocol(db, staff):  # noqa: F811
    order, (a,) = _case(db, staff, 1)
    old = _paper(db, staff, a, TODAY + timedelta(days=10))
    _test(db, staff, order, a)
    (new,) = _make(db, staff, order, (a, TODAY + timedelta(days=365)))
    assert _open(db, staff, a) == [new.object_id] and not _due(db)
    pieces.block(db, staff, a, "Riss")
    row = finish.finish(db, staff, order, a.object_id, "stay", scanned=True)
    assert _open(db, staff, a) == [old.object_id] and _due(db) == {f"{old.object_id}:{a.object_id}"}
    finish.undo(db, staff, order, row.id, "doch nicht")
    assert _open(db, staff, a) == [new.object_id]


def test_corrected_to_not_good_and_let_go(db, staff):  # noqa: F811
    order, (a,) = _case(db, staff, 1)
    old = _paper(db, staff, a, TODAY + timedelta(days=10))
    _test(db, staff, order, a)
    _make(db, staff, order, (a, TODAY + timedelta(days=365)))
    _correct(db, staff, order, a, False)
    pieces.let_go(db, staff, order, a)
    assert _open(db, staff, a) == [old.object_id] and _due(db)


def test_a_wrong_date_is_taken_back_with_a_new_protocol_without_one(db, staff):  # noqa: F811
    order, (a,) = _case(db, staff, 1)
    old = _paper(db, staff, a, TODAY + timedelta(days=10))
    _test(db, staff, order, a)
    _make(db, staff, order, (a, TODAY + timedelta(days=3650)))
    (last,) = _make(db, staff, order, (a, None))
    assert _open(db, staff, a) == [old.object_id]
    # Leer heisst «die bisherige Frist gilt weiter» – nie «ohne Ende»: es wird auch nicht zum Ablösen angeboten.
    assert last.object_id not in {r.object_id for r in deadlines.view(db, staff, a.object_id)[0]["replacements"]}


def test_the_declaration_waits_for_the_protocol_that_counts(db, staff, monkeypatch):  # noqa: F811
    monkeypatch.setattr(clock, "today", lambda: date(2027, 3, 10))           # das neue Maschinenrecht gilt
    order, (a,) = _case(db, staff, 1, papers=("protocol", "conformity"))
    finish_papers.set_signer(db, staff, order.company_object_id, staff.object_id, "Geschäftsführung")
    _test(db, staff, order, a)
    fill_conformity(db, staff, a)
    _make(db, staff, order, (a, None))
    assert finish_papers.conformity_problem(db, order, steps.load(db, order), a) is None
    _correct(db, staff, order, a, True)
    assert "Zuerst das Prüfprotokoll" in finish_papers.conformity_problem(db, order, steps.load(db, order), a)


# ── Gültig bis: vorbelegen, ruhen, ablösen ──────────────────────────────────────────────────────────

def test_a_repair_shortly_before_the_deadline_leaves_it(db, staff):  # noqa: F811
    order, (a,) = _case(db, staff, 1)
    old = _paper(db, staff, a, TODAY + timedelta(days=20))
    _test(db, staff, order, a)
    (row,) = finish.view(db, staff, order).protocol_rows
    assert not row.exam and row.proposed == clock.add_months(TODAY, 12) and len(row.replaces) == 1
    assert _states(db, staff, a) == {"Prüfprotokoll": "due"}                 # eine Reparatur lässt nichts ruhen
    _make(db, staff, order, (a, None))
    assert _open(db, staff, a) == [old.object_id]


@pytest.mark.parametrize("how", ["started", "template"])
def test_an_early_yearly_check_is_filled_in_from_the_day_of_the_check(db, staff, how, monkeypatch):  # noqa: F811
    order, (a,) = _case(db, staff, 1)
    old = _paper(db, staff, a, TODAY + timedelta(days=40))
    if how == "started":
        order.deadline_document_id = old.id
    else:
        crane = db.query(articles.Article).filter_by(object_id=a.article_object_id).one()
        crane.deadline_template_id = db.get(Version, order.version_id).thing_object_id
    db.flush()
    _test(db, staff, order, a)
    monkeypatch.setattr(clock, "today", lambda: TODAY + timedelta(days=5))   # das Papier folgt fünf Tage später
    (row,) = finish.view(db, staff, order).protocol_rows
    assert row.exam and row.proposed == clock.add_months(TODAY, 12)
    assert _states(db, staff, a) == {"Prüfprotokoll": "running"}


def test_a_shorter_date_replaces_the_longer_one_and_what_it_hid(db, staff):  # noqa: F811
    order, (a,) = _case(db, staff, 1)
    start = _paper(db, staff, a, TODAY + timedelta(days=5), "Zeugnis")
    _paper(db, staff, a, TODAY + timedelta(days=900), "Zeugnis")
    _paper(db, staff, a, TODAY + timedelta(days=800))
    police = _paper(db, staff, a, TODAY + timedelta(days=3), "Police")
    order.deadline_document_id = start.id
    db.flush()
    _test(db, staff, order, a)
    (new,) = _make(db, staff, order, (a, TODAY + timedelta(days=365)))
    assert _open(db, staff, a) == [police.object_id, new.object_id]


def test_in_another_order_a_date_replaces_only_an_earlier_protocol(db, staff):  # noqa: F811
    order, (a,) = _case(db, staff, 1)
    paper, other = _paper(db, staff, a, TODAY + timedelta(days=5)), _paper(db, staff, a, TODAY + timedelta(days=6), "Zeugnis")
    _test(db, staff, order, a)
    (new,) = _make(db, staff, order, (a, TODAY + timedelta(days=365)))
    assert _open(db, staff, a) == [other.object_id, new.object_id] and paper.object_id != other.object_id


def test_what_a_protocol_replaces_names_no_confidential_paper(db, staff):  # noqa: F811
    """Bug-Form: der Kasten nannte Art und Datum eines Papiers mit Schloss jedem. Abgelöst wird es trotzdem."""
    order, (a,) = _case(db, staff, 1)
    old = _paper(db, staff, a, TODAY + timedelta(days=5))
    old.viewers = [staff.object_id]
    _test(db, staff, order, a)
    other = new_person(db, "employee")
    assert len(finish.view(db, staff, order).protocol_rows[0].replaces) == 1
    assert finish.view(db, other, order).protocol_rows[0].replaces == []
    (new,) = _make(db, other, order, (a, TODAY + timedelta(days=365)))
    assert _open(db, staff, a) == [new.object_id]


def test_the_deadlines_rest_only_while_the_piece_is_in_its_check(db, staff):  # noqa: F811
    order, (a, b) = _case(db, staff)
    start = _paper(db, staff, a, TODAY + timedelta(days=5), "Zeugnis")
    _paper(db, staff, a, TODAY + timedelta(days=5), "Police")
    of_b = _paper(db, staff, b, TODAY + timedelta(days=5))
    order.deadline_document_id = start.id
    db.flush()
    assert _states(db, staff, a) == {"Zeugnis": "running", "Police": "due"}
    assert _states(db, staff, b) == {"Prüfprotokoll": "running"}
    assert f"{of_b.object_id}:{b.object_id}" not in _due(db)
    pieces.block(db, staff, a, "Riss")
    finish.finish(db, staff, order, a.object_id, "stay", scanned=True)
    assert _states(db, staff, a)["Zeugnis"] == "due" and _states(db, staff, b) == {"Prüfprotokoll": "running"}


def test_started_but_not_gripped_rests_too(db, staff):  # noqa: F811
    order, (a,) = _case(db, staff, 1)
    start = _paper(db, staff, a, TODAY + timedelta(days=5), "Zeugnis")
    later = make_order(db, staff, content=_inspect())
    later.deadline_document_id = start.id
    db.flush()
    assert _states(db, staff, a) == {"Zeugnis": "running"}
    pieces.let_go(db, staff, order, a)
    pieces.grip(db, staff, later, a)
    pieces.let_go(db, staff, later, a)
    assert _states(db, staff, a) == {"Zeugnis": "due"}                       # losgelassen: ruht nicht mehr


# ── Es steht auf dem Papier ─────────────────────────────────────────────────────────────────────────

def test_a_protocol_stays_as_it_is_and_a_scan_inherits_the_date(db, staff):  # noqa: F811
    order, (a,) = _case(db, staff, 1)
    _test(db, staff, order, a)
    with pytest.raises(Invalid) as e:
        _make(db, staff, order, (a, TODAY - timedelta(days=1)))
    assert e.value.field == "rows.0.valid_until"
    (doc,) = _make(db, staff, order, (a, TODAY + timedelta(days=365)))
    scan = _paper(db, staff, a, None, "Scan")
    for bad in (lambda: documents.replace(db, scan, doc.object_id, staff), lambda: documents.delete(db, doc, "x", staff),
                lambda: document_routes.set_valid_until(doc.object_id, ValidUntilIn(valid_until=None), db, staff)):
        with pytest.raises(Conflict):
            bad()
    proof = _paper(db, staff, a, TODAY + timedelta(days=50), "Zeugnis")
    document_routes.set_valid_until(proof.object_id, ValidUntilIn(valid_until=TODAY + timedelta(days=60)), db, staff)
    documents.replace(db, scan, proof.object_id, staff)
    assert scan.valid_until == TODAY + timedelta(days=60)


def test_the_paper_speaks_the_language_and_carries_the_date(db, staff):  # noqa: F811
    order, (a,) = _case(db, staff, 1)
    money.voucher_of(db, order, create=True).language = "fr"
    db.flush()
    _test(db, staff, order, a)
    (doc,) = _make(db, staff, order, (a, date(TODAY.year + 1, 3, 1)))
    text = documents.raw_of(db, doc).decode()
    assert f"01.03.{TODAY.year + 1}" in text and "Gültig bis" not in text and "Prüfprotokoll" not in text


def test_the_number_of_queries_does_not_follow_the_number_of_protocols(db, staff):  # noqa: F811
    def queries() -> int:
        hits = []
        note = lambda *a: hits.append(1)  # noqa: E731
        event.listen(db.bind, "before_cursor_execute", note)
        try:
            db.expire_all()
            deadlines._tasks(db)
        finally:
            event.remove(db.bind, "before_cursor_execute", note)
        return len(hits)

    def one() -> None:
        order, (a,) = _case(db, staff, 1)
        _test(db, staff, order, a)
        _make(db, staff, order, (a, TODAY + timedelta(days=10)))
        pieces.let_go(db, staff, order, a)

    one()
    few = queries()
    one(), one(), one()
    assert db.query(Document).filter(Document.art == "Prüfprotokoll", Document.valid_until.isnot(None)).count() >= 4
    assert queries() == few
