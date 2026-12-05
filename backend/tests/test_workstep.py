"""►►► **Der Arbeitsschritt – Anleitung, Unterlagen, Hilfsmittel** (Testlauf B4/B23/B50). ◄◄◄

Die Anleitung gibt es nur beim Verbrauch (bei der Datenerfassung SIND die Erfassungspunkte die
Anleitung); Unterlagen und Hilfsmittel bei Verbrauch und Datenerfassung; bei Bewegen, Aussondern
und Zahlung nichts davon. Eine Unterlage hängt mit Pflichtfeld am Datensatz – nicht abzulösen,
nicht zu löschen. Ein Hilfsmittel ist eine Auskunft: der Artikel mit dem Ort seiner Instanzen.
"""

import random

import pytest

from app.domain import modules
from app.domain.errors import Rejected
from app.models import Article, DocumentRef, InstanceUnit
from app.services import documents as docs, order_view, workstep
from app.services.instances import unit_numbers
from tests.factories import new_person
from tests.scenarios import World

LINE = {"lines": [{"article": 100_000_777, "quantity": 1}]}
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


def _doc(db, actor):
    doc, _ = docs.file(db, raw=PDF + str(random.random()).encode(), filename="z.pdf",
                       mime="application/pdf", art="Zeichnung", name="Kopfplatte",
                       source="file", refs=[], actor=actor)
    return doc


def _rejected(module_key, config):
    with pytest.raises(Rejected) as e:
        modules.get(module_key).clean_step(config)
    return e.value


# ─── Die Form – im Kern ─────────────────────────────────────────────────────────

def test_consumption_carries_guide_documents_and_aids():
    out = modules.get("verbrauch").clean_step({
        **LINE, "guide": [" Platte einspannen ", "Gravur starten"],
        "documents": [100_000_123], "aids": [100_000_456]})
    assert out["guide"] == ["Platte einspannen", "Gravur starten"]
    assert out["documents"] == [100_000_123] and out["aids"] == [100_000_456]


def test_empty_lists_are_not_stored():
    out = modules.get("verbrauch").clean_step({**LINE, "guide": [], "documents": []})
    assert "guide" not in (out or {}) and "documents" not in (out or {})


def test_capture_has_documents_and_aids_but_no_guide():
    capture = {"points": World.ONE_POINT}
    out = modules.get("datenerfassung").clean_step(
        {**capture, "documents": [100_000_123], "aids": [100_000_456]})
    assert out["documents"] == [100_000_123]
    assert _rejected("datenerfassung", {**capture, "guide": ["Messen"]}).field == modules.GUIDE


@pytest.mark.parametrize("step", [World.move(), World.dispose()])
def test_move_and_dispose_carry_nothing(step):
    for key in (modules.DOCUMENTS, modules.AIDS):
        assert _rejected(step["module_type"], {**step["config"], key: [100_000_123]}).field == key


def test_a_point_is_never_shortened_nor_empty():
    long = "x" * (modules.POINT_MAX + 1)
    assert _rejected("verbrauch", {**LINE, "guide": [long]}).field == modules.GUIDE
    assert _rejected("verbrauch", {**LINE, "guide": ["ok", "  "]}).field == modules.GUIDE


def test_a_number_stands_once():
    e = _rejected("verbrauch", {**LINE, "documents": [100_000_123, 100_000_123]})
    assert e.field == modules.DOCUMENTS


def test_the_schema_tells_where_each_belongs():
    def props(key):
        return modules.config_schemas()[key].get("properties", {})
    assert {"guide", "documents", "aids"} <= set(props("verbrauch"))
    assert "guide" not in props("datenerfassung")
    assert {"documents", "aids"} <= set(props("datenerfassung"))
    for key in ("bewegen", "aussondern", "beleg"):
        assert not {"guide", "documents", "aids"} & set(props(key))


# ─── In der Datenbank ───────────────────────────────────────────────────────────

def test_a_missing_document_or_a_non_article_aid_is_named(db):
    me = new_person(db, "employee")
    said = workstep.problems(db, [{"config": {"documents": [999_999_998],
                                              "aids": [me.object_id]}}])
    assert len(said) == 2 and "Unterlage" in said[0] and "Hilfsmittel" in said[1]


def test_a_document_of_an_article_step_is_locked_to_the_article(db):
    me = new_person(db, "employee")
    doc = _doc(db, me)
    w = World(db)
    step = {**World.capture(), "config": {"points": World.ONE_POINT,
                                          "documents": [doc.object_id]}}
    art = w.article(template=[step])
    refs = [r for r in docs.refs_of(db, [doc.id])[doc.id]]
    assert [(r.object_id, r.field) for r in refs] == [(art.object_id, workstep.FIELD)]
    assert refs[0].part.startswith("step:")
    assert docs.delete_problem(db, doc) is not None
    with pytest.raises(Rejected) as e:
        docs.detach(db, doc, refs[0].id, me)
    assert e.value.status == 409


def test_an_order_from_the_article_carries_the_document_too(db):
    me = new_person(db, "employee")
    doc = _doc(db, me)
    w = World(db)
    art = w.article(template=[{**World.capture(), "config": {
        "points": World.ONE_POINT, "documents": [doc.object_id]}}])
    order = w.produce(art, 1)
    step = w.steps(order)[0]
    found = db.query(DocumentRef).filter(DocumentRef.document_id == doc.id,
                                         DocumentRef.object_id == order.object_id).one()
    assert found.part == f"step:{step.id}" and found.field == workstep.FIELD
    (shown,) = [s for s in order_view.steps_view(db, order) if s.id == step.id]
    assert [(d.object_id, d.name) for d in shown.documents] == [(doc.object_id, "Zeichnung · Kopfplatte")]
    assert shown.name == "OK"                         # der erste Erfassungspunkt


def test_an_aid_shows_its_instances_with_their_place(db):
    w = World(db)
    laser = w.holder(name="Laser")
    article = db.query(Article).filter(Article.id == laser.article_id).one()
    shelf = w.holder(name="Regal")
    units = db.query(InstanceUnit).filter(InstanceUnit.instance_id == laser.id).all()
    w.put(list(unit_numbers(db, units).values()), shelf.object_id)
    product = w.article(template=[World.capture()])
    order = w.produce(product, 1)
    step = w.steps(order)[0]
    step.config = {**(step.config or {}), "aids": [article.object_id]}
    db.flush()
    (shown,) = [s for s in order_view.steps_view(db, order) if s.id == step.id]
    (aid,) = shown.aids
    assert aid.name == "Laser" and [i.object_id for i in aid.instances] == [laser.object_id]
    assert aid.instances[0].place is not None


def test_a_step_is_named_by_its_first_point():
    assert modules.name_of({**LINE, "guide": ["Platte einspannen", "Gravur"]}) == "Platte einspannen"
    assert modules.name_of({"points": [{"label": "Mass prüfen", "type": "bool"}]}) == "Mass prüfen"
    assert modules.name_of({"mode": "scrap", "reason": "Ausschuss"}) is None
