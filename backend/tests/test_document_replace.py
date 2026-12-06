"""**Ein Dokument wird ersetzt wie ein Artikel** (``services/documents.replace``).

Die Regeln, je gegen ihre Bug-Form gegengeprüft:

* Das alte wird «Inaktiv» und **behält jede Referenz** – auch ein Pflichtfeld (Bug-Form: die
  Referenzen wandern zum neuen, ein eingefrorener Nachweis zeigt plötzlich etwas anderes).
* Ersetzt wird nur die neueste Fassung, nie sich selbst, kein Kreis, höchstens ein Vorgänger.
* Ein Dokument in einer Reihe wird nicht gelöscht.
"""

import pytest

from app.domain import statuses as st
from app.domain.errors import Invalid
from app.services import documents as docs


def _file(db, staff, raw, refs=(), replaces=None):
    doc, _ = docs.file(db, raw=raw, filename="x.pdf", mime="application/pdf", art="Zeichnung",
                       name=raw.decode(), source="file",
                       refs=[docs.RefIn(object_id=o) for o in refs], actor=staff, replaces=replaces)
    return doc


def _status(db, doc):
    return docs.status_of(doc, docs.signatures_of(db, [doc.id])[doc.id])


def test_the_old_document_turns_inactive_and_keeps_every_reference(db, make_person, own_company):
    staff = make_person(role="admin")
    old = _file(db, staff, b"%PDF alt", refs=[staff.object_id])
    docs.set_field(db, document_object_id=old.object_id, object_id=own_company.object_id,
                   part=None, field="company.agb", actor=staff)
    new = _file(db, staff, b"%PDF neu", replaces=old.object_id)

    assert old.replaced_by_id == new.object_id
    assert _status(db, old) == st.INAKTIV and _status(db, new) == st.FREIGEGEBEN
    assert {(r.object_id, r.field) for r in docs.refs_of(db, [old.id])[old.id]} == {
        (staff.object_id, None), (own_company.object_id, "company.agb")}, "Eine Referenz ist gewandert."
    assert docs.refs_of(db, [new.id])[new.id] == [], "Das neue steht, wo es niemand hinsetzte."
    assert docs.field_document(db, own_company.object_id, "company.agb").object_id == old.object_id
    assert docs.predecessor_of(db, new).object_id == old.object_id
    assert [d.object_id for d in docs.chain_of(db, old)] == [new.object_id]


def test_only_the_newest_is_replaced_never_itself_nor_in_a_circle(db, make_person):
    staff = make_person(role="admin")
    a = _file(db, staff, b"%PDF a")
    b = _file(db, staff, b"%PDF b", replaces=a.object_id)
    with pytest.raises(Invalid, match="bereits ersetzt"):
        _file(db, staff, b"%PDF c", replaces=a.object_id)
    with pytest.raises(Invalid, match="nicht selbst"):
        _file(db, staff, b"%PDF b", replaces=b.object_id)     # dieselbe Datei = dasselbe Dokument
    with pytest.raises(Invalid, match="Kreis|Vorgänger"):
        docs.replace(db, predecessor=b, successor=a)
    other = _file(db, staff, b"%PDF x")
    with pytest.raises(Invalid, match="höchstens einen Vorgänger"):
        docs.replace(db, predecessor=other, successor=b)


def test_a_document_in_a_chain_is_not_deleted(db, make_person):
    staff = make_person(role="admin")
    old = _file(db, staff, b"%PDF alt")
    new = _file(db, staff, b"%PDF neu", replaces=old.object_id)
    lone = _file(db, staff, b"%PDF allein")
    assert docs.delete_problem(db, old) and docs.delete_problem(db, new)
    assert docs.delete_problem(db, lone) is None


def test_taking_the_template_replaces_the_former_terms(db, make_person, own_company):
    """«Aus Vorlage übernehmen» ist eine neue Fassung der AGB: die bisherige wird ersetzt."""
    from app.services import legal
    staff = make_person(role="admin")
    old = _file(db, staff, b"%PDF eigene AGB")
    docs.set_field(db, document_object_id=old.object_id, object_id=own_company.object_id,
                   part=None, field="company.agb", actor=staff)
    legal.from_template(db, own_company, legal.AGB, staff)
    now = docs.field_document(db, own_company.object_id, "company.agb")
    assert now.object_id != old.object_id and old.replaced_by_id == now.object_id
