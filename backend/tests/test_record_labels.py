"""«Was ist diese Nummer, und wie heisst sie?» – der Typ aus der Registry, EINE Typ-Tabelle."""

from sqlalchemy import event

from app.services import objects, record_labels


def _statements(db, fn):
    seen = []
    engine = db.get_bind()
    listener = lambda *a: seen.append(a[2])     # noqa: E731
    event.listen(engine, "before_cursor_execute", listener)
    try:
        result = fn()
    finally:
        event.remove(engine, "before_cursor_execute", listener)
    return result, seen


def test_a_name_asks_the_registry_then_only_its_own_table(db, make_person):
    """Bug-Form: je Aufruf alle sechs Tabellen befragen, auch wenn nur eine Person gesucht ist."""
    person = make_person("user")
    found, sql = _statements(db, lambda: record_labels.labels(db, [person.object_id]))
    assert found[person.object_id].type == "user"
    assert found[person.object_id].label.startswith("Benutzer · ")
    assert len(sql) == 2, sql


def test_every_type_has_a_name_and_a_word():
    assert set(record_labels._NAMES) == set(objects.TYPES)
    assert all(kind.word for kind in objects.TYPES.values())


def test_a_search_names_with_the_one_rule(db, make_person, make_firm):
    """**Die Suche liefert Nummern, ``labels`` benennt** – ein Treffer heisst genau wie dieselbe
    Nummer in einer Referenz. Bug-Form: die Suche baute Namen selbst (eine Firma ohne
    Rechtsform, ein Dokument ohne Art-Wort), und dieselbe Nummer hiess zweimal verschieden."""
    import uuid

    from app.services import documents as docs
    from app.routers.documents import search_targets

    tag = uuid.uuid4().hex[:8]
    firm = make_firm(f"Suchfirma {tag}", "GmbH")
    staff = make_person("employee")
    doc, _ = docs.file(db, raw=uuid.uuid4().bytes, filename="x.pdf", mime="application/pdf",
                       art="Vertrag", name=f"Suchvertrag {tag}", source="file", refs=[],
                       actor=staff)
    for q in (f"Suchfirma {tag}", f"Suchvertrag {tag}", str(firm.object_id)):
        found = search_targets(q=q, db=db, user=staff)
        assert found, q
        want = record_labels.labels(db, [r.object_id for r in found])
        assert all(r.label == want[r.object_id].label for r in found), q
    assert [r.object_id for r in record_labels.search(db, str(firm.object_id))][0] == firm.object_id
