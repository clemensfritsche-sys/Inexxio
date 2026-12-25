# ruff: noqa: F811 – die Fixtures kommen aus den Tests der Etappe E13
"""►►► **Unterlagen am Arbeitsschritt** (Punkt 10, ``services/step_documents``). ◄◄◄ Jeder Test nennt die Form des Fehlers,
gegen die er geprüft ist."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import event, text
from sqlalchemy.exc import OperationalError

from app.domain import article as art
from app.domain import file_text as ft
from app.domain import template as tpl
from app.domain.errors import Conflict, Invalid, NotFound
from app.core.actor import act
from app.models import DocumentRef, Log, Version
from app.routers import documents as routes
from app.schemas.communication import ViewersIn
from app.services import access, attachments, articles, checking, documents, finish, orders, pieces, step_documents, steps, tasks, templates
from tests.factories import new_person, party
from tests.runner import session
from tests.test_e13_schluss import PART, _article, _today, db, staff  # noqa: F401 – Fixtures

STEP_FILE = b"ISO-10303-21;\nHEADER;\nENDSEC;\nDATA;\nENDSEC;\nEND-ISO-10303-21;\n"
MP4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom"
YES = {"ask": "Naht i. O.?", "form": "yesno", "expect": True, "by": "doer", "if_bad": "rework", "rework_max": 1}


def _doc(db, raw=b"%PDF-1.4 ", mime="application/pdf", name="Zeichnung", actor=None, **kw):
    made, _ = documents.file(db, raw=raw + uuid.uuid4().hex.encode(), filename=None, mime=mime, art="Unterlage", name=name,
                             source="file", refs=[], actor=actor, **kw)
    return made


def _flow(*docs, checks=(), good="stock"):
    return tpl.clean({"billing": "none", "start": {"pieces": "existing"}, "finish": {"good": good}, "steps": [
        {"what": "Montieren", "who": ["Bauen"], "sometimes": False, "documents": [d.object_id for d in docs],
         "checks": list(checks)}]})


def _template(db, staff, *versions):
    found = templates.create(db, staff, "Kran bauen")
    for i, content in enumerate(versions, start=1):
        templates.release(db, staff, found, content, f"Fassung {i}")
    return found


def _order(db, staff, found, version, *made):
    order = orders.create(db, staff, {"template": found.object_id, "version": version, "party": party(db, "Kunde").object_id})
    for p in made or pieces.receive(db, staff, _article(db, staff), pieces.Incoming(origin="found", count=1, reason="Bestand")):
        pieces.grip(db, staff, order, p)
    return order


def _finish_problem(db, order):
    return finish.units(db, order, steps.load(db, order))[0].problem


# ── Freigeben ───────────────────────────────────────────────────────────────────────────────────────

def test_a_release_takes_only_what_everyone_can_open(db, staff):
    """Bug-Form: jede Zahl liess sich freigeben – eine falsche, gelöschte, vertrauliche oder ein Video, das nirgends läuft."""
    gone, closed = _doc(db), _doc(db, viewers=[staff.object_id])
    documents.delete(db, gone, "Falsch", staff)
    mov, webm = _doc(db, b"\x00\x00\x00\x14ftypqt  ", "video/quicktime"), _doc(db, b"\x1aE\xdf\xa3", "video/webm")
    hidden = _doc(db, viewers=[new_person(db, "admin").object_id])
    found = templates.create(db, staff, "Kran bauen")
    for nr, word in ((found.object_id, "gibt es nicht"), (gone.object_id, "gelöscht"), (closed.object_id, "vertraulich"),
                     (mov.object_id, "MP4 (H.264)"), (webm.object_id, "MP4 (H.264)"), (hidden.object_id, "vertraulich")):
        content = _flow(_doc(db))
        content["steps"][0]["documents"].append(nr)
        with pytest.raises(Invalid) as e:
            templates.release(db, staff, found, content, "Erste Fassung")
        assert e.value.field == "content.steps.0.documents" and word in e.value.detail and "Schritt 1" in e.value.detail
    assert db.query(Version).filter(Version.thing_object_id == found.object_id).count() == 0
    templates.release(db, staff, found, _flow(_doc(db), _doc(db, STEP_FILE, "application/octet-stream"),
                                              _doc(db, MP4, "application/octet-stream")), "Erste Fassung")


def test_a_released_document_stays_and_a_draft_binds_nothing(db, staff, monkeypatch):
    """Bug-Formen: die Zeichnung einer alten Fassung verschwindet · sie wird vertraulich, und niemand sieht sie am Schritt ·
    ein vertrauliches Original vererbt ihr sein Schloss."""
    old, new, drafted = _doc(db), _doc(db), _doc(db)
    found = _template(db, staff, _flow(old), _flow(new))
    for doc, n in ((old, 1), (new, 2)):
        with pytest.raises(Conflict) as e:
            documents.delete(db, doc, "Weg", staff)
        assert f"{found.object_id}-{n}, Schritt 1" in e.value.detail
        with pytest.raises(Conflict):
            documents.replace(db, _doc(db), doc.object_id, staff)
        with pytest.raises(Invalid) as e:
            routes.set_viewers(doc.object_id, ViewersIn(viewers=[staff.object_id]), db, staff)
        assert e.value.field == "viewers" and doc.viewers is None
    with pytest.raises(Conflict):
        documents.replace(db, new, _doc(db, viewers=[staff.object_id]).object_id, staff)
    proof = _doc(db)                                                            # privat durch die Referenz, ohne Schloss
    documents.add_refs(db, proof, [documents.RefIn(object_id=staff.object_id, part="staff:1")])
    with pytest.raises(Conflict):
        documents.replace(db, new, proof.object_id, staff)
    assert new.viewers is None and not access.closed(db, [new])
    routes.set_viewers(drafted.object_id, ViewersIn(viewers=[staff.object_id]), db, staff)
    documents.delete(db, drafted, "Nur im Entwurf", staff)
    # Gegenprobe: ohne die Anmeldung lässt sie sich löschen, sobald sie nirgends mehr hängt.
    monkeypatch.setattr(documents, "FROZEN", [])
    documents.detach(db, old, documents.refs_of(db, [old.id])[old.id][0].id)
    documents.delete(db, old, "Weg", staff)


def test_deleting_waits_for_a_release_that_is_under_way():
    """Bug-Form: eine Person gibt die Fassung frei, eine andere löscht im selben Augenblick das Dokument – beide sahen
    nichts, und die Fassung hängt für immer an einem gelöschten Dokument."""
    one, two = session(), session()
    act(one, "system", None, "test")
    act(two, "system", None, "test")
    doc = _doc(one)
    one.commit()
    nr, file_id = doc.object_id, doc.file_id
    try:
        act(one, "system", None, "test")
        step_documents.assert_release(one, new_person(one, "admin"), _flow(doc))
        two.execute(text("SET LOCAL lock_timeout = '300ms'"))
        with pytest.raises(OperationalError) as e:
            documents.delete(two, documents.by_object_id(two, nr), "Weg", None)
        assert e.value.orig.pgcode == "55P03"                                   # sie wartet auf die Freigabe
    finally:
        one.rollback()
        two.rollback()
        two.execute(text("SET LOCAL session_replication_role = replica"))
        for sql in ("documents WHERE object_id = :nr", "objects WHERE object_id = :nr", "attachments WHERE id = :file"):
            two.execute(text(f"DELETE FROM {sql}"), {"nr": nr, "file": file_id})
        two.commit()
        one.close()
        two.close()


def test_the_release_files_the_document_at_the_template(db, staff):
    """Bug-Form: «Dokument zuordnen» bleibt für immer stehen. Wer die Referenz entfernt, kann sie wieder setzen."""
    def unfiled(doc):
        return f"unfiled:{doc.object_id}" in {t.key for t in tasks.collect(db)}
    doc = _doc(db, actor=staff)
    assert unfiled(doc)
    found = _template(db, staff, _flow(doc))
    [ref] = db.query(DocumentRef).filter(DocumentRef.document_id == doc.id, DocumentRef.is_active.is_(True))
    assert ref.object_id == found.object_id and not unfiled(doc)
    documents.detach(db, doc, ref.id)
    assert unfiled(doc)
    documents.attach(db, doc, found.object_id)
    assert not unfiled(doc)


# ── Am Auftrag ──────────────────────────────────────────────────────────────────────────────────────

def test_the_order_shows_its_own_version_until_it_is_adopted(db, staff):
    """Bug-Form: die neue Zeichnung erscheint still in einem laufenden Auftrag."""
    old, new = _doc(db, name="Alt"), _doc(db, MP4, "video/mp4", name="Film")
    order = _order(db, staff, _template(db, staff, _flow(old), _flow(new)), 1)

    def there():
        return [(d.object_id, d.name, d.mime) for d in steps.view(db, staff, order).steps[0].documents]
    assert there() == [(old.object_id, "Unterlage | Alt", "application/pdf")]
    checking.decide(db, staff, order, True, None)
    assert there() == [(new.object_id, "Unterlage | Film", "video/mp4")]


def test_only_new_documents_never_hold_a_finished_piece(db, staff, monkeypatch):
    """Bug-Formen: ein neues Video hält einen fertigen Kran auf · nach dem ersten «erledigt» bleibt der Auftrag am
    Vorschlag hängen."""
    order = _order(db, staff, _template(db, staff, _flow(), _flow(_doc(db))), 1)
    # Zwei Stücke: eines ist durch, am anderen ist der Schritt noch offen – sonst wäre der Auftrag fertig und fragte nicht.
    [more] = pieces.receive(db, staff, _article(db, staff), pieces.Incoming(origin="found", count=1, reason="Bestand"))
    pieces.grip(db, staff, order, more)
    first = steps.piece_rows(db, [steps.load(db, order).prog.units[0]]).popitem()[1]
    steps.done(db, staff, order, 1, first.object_id, scanned=True)
    seen = steps.view(db, staff, order)
    assert seen.proposal is not None and seen.proposal.may_adopt and seen.proposal.documents_only
    assert _finish_problem(db, order) is None                                   # auch ohne Entscheid
    with monkeypatch.context() as m:                                            # Gegenprobe
        m.setattr(checking, "only_documents", lambda got, found: False)
        assert "neuere Fassung" in _finish_problem(db, order)
        assert not steps.view(db, staff, order).proposal.may_adopt
    checking.decide(db, staff, order, True, None)
    assert steps.load(db, order).prog.state[(first.id, 1)] == "done"
    assert len(steps.view(db, staff, order).steps[0].documents) == 1


def test_a_changed_check_still_holds(db, staff):
    """Bug-Form: mit einer Unterlage zusammen rutscht ein geänderter Prüfpunkt durch."""
    second = new_person(db, "admin")
    found = _template(db, staff, _flow(), _flow(_doc(db), checks=[YES]))
    templates.confirm(db, second, found, 2)
    order = _order(db, staff, found, 1)
    [more] = pieces.receive(db, staff, _article(db, staff), pieces.Incoming(origin="found", count=1, reason="Bestand"))
    pieces.grip(db, staff, order, more)
    first = steps.piece_rows(db, [steps.load(db, order).prog.units[0]]).popitem()[1]
    steps.done(db, staff, order, 1, first.object_id, scanned=True)
    seen = steps.view(db, staff, order).proposal
    assert not seen.may_adopt and not seen.documents_only and "neuere Fassung" in _finish_problem(db, order)
    with pytest.raises(Conflict):
        checking.decide(db, staff, order, True, None)


def test_versions_are_compared_in_todays_form(db, staff):
    """Bug-Form: eine Fassung aus der Zeit vor den Prüfpunkten gilt roh verglichen immer als anders."""
    found = templates.create(db, staff, "Kran bauen")
    old = _flow()
    for key in ("checks", "uses", "documents"):
        old["steps"][0].pop(key)
    db.add(Version(thing_object_id=found.object_id, n=1, name="Kran bauen", content=old, reason="Alt", released_by=staff.id))
    db.flush()
    film = _flow(_doc(db, MP4, "video/mp4"))
    templates.release(db, staff, found, film, "Film")
    order = _order(db, staff, found, 1)
    assert steps.view(db, staff, order).proposal.documents_only
    assert not tpl.only_documents_differ(old, film)                             # Gegenprobe: roh
    other = _flow()
    other["billing"] = "at_end"
    assert not tpl.only_documents_differ(_flow(), other)                        # der ganze Inhalt, nicht nur die Schritte
    assert not tpl.only_documents_differ(_flow(), {**_flow(), "steps": _flow()["steps"] * 2})


def test_the_model_of_the_version_that_is_built(db, staff):
    """Bug-Formen: eine allgemeine Vorlage zeigt das Modell der falschen Fassung · ein Artikel ohne STEP zeigt etwas."""
    one, two = (_doc(db, STEP_FILE, "application/octet-stream", name=n) for n in ("Eins", "Zwei"))
    crane = _article(db, staff, {**PART, "step": one.object_id}, "Kran")
    [a] = pieces.receive(db, staff, crane, pieces.Incoming(origin="found", count=1, reason="Bestand"))
    articles.release(db, staff, crane, {**PART, "step": two.object_id}, "Zweite", None, art.Change("yes", "use_up"))
    [b] = pieces.receive(db, staff, crane, pieces.Incoming(origin="found", count=1, reason="Bestand"))
    [plain] = pieces.receive(db, staff, _article(db, staff), pieces.Incoming(origin="found", count=1, reason="Bestand"))
    order = _order(db, staff, _template(db, staff, _flow()), 1, a, b, plain)
    assert [(m.version_nr, m.object_id, m.mime) for m in steps.view(db, staff, order).models] == [
        (f"{crane.object_id}-1", one.object_id, ft.step.MIME), (f"{crane.object_id}-2", two.object_id, ft.step.MIME)]


def test_a_document_that_became_private_has_no_name(db, staff):
    """Bug-Formen: am Schritt steht der Name eines vertraulichen Dokuments · schon das Lesen der Schritte gilt als Öffnen."""
    doc = _doc(db, name="Vertrag Muster")
    order = _order(db, staff, _template(db, staff, _flow(doc)), 1)
    worker = new_person(db, "employee")

    def opened():
        return db.query(Log).filter(Log.event == "document.read", Log.object_id == doc.object_id).count()
    steps.view(db, worker, order)
    assert opened() == 0
    routes.get_document(doc.object_id, db, worker)
    assert opened() == 1
    documents.add_refs(db, doc, [documents.RefIn(object_id=staff.object_id, part="staff:1")])
    [shown] = steps.view(db, worker, order).steps[0].documents
    assert (shown.object_id, shown.name, shown.mime, shown.problem) == (doc.object_id, None, None, "vertraulich")
    with pytest.raises(NotFound):
        routes.get_document(doc.object_id, db, worker)


def test_the_queries_do_not_grow_with_the_documents(db, staff):
    """Bug-Form: je Unterlage eine Abfrage."""
    def count(order):
        seen = []

        def note(*args):
            seen.append(args[2])
        db.flush()
        db.expire_all()
        event.listen(db.get_bind(), "before_cursor_execute", note)
        try:
            steps.view(db, staff, order)
        finally:
            event.remove(db.get_bind(), "before_cursor_execute", note)
        return len(seen)
    few = _order(db, staff, _template(db, staff, _flow(_doc(db))), 1)
    many = _order(db, staff, _template(db, staff, _flow(*[_doc(db) for _ in range(9)])), 1)
    assert count(few) == count(many)


# ── Video ───────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("brand, said, kind", [
    (b"isom", "application/octet-stream", ft.MP4), (b"mp42", "application/octet-stream", ft.MP4),
    (b"M4V ", "video/x-m4v", ft.MP4), (b"qt  ", "application/octet-stream", ft.MOV), (b"qt  ", "video/mp4", ft.MOV),
    (b"heic", "application/octet-stream", ft.HEIC), (b"avif", "image/avif", "image/avif"),
    (b"M4A ", "audio/mp4", "audio/mp4"), (b"mp42", "audio/mp4", "audio/mp4")])
def test_a_video_is_known_by_its_content(brand, said, kind):
    """Bug-Formen: über MCP kommt ein MP4 als «unbekannt» · eine Tonaufnahme in derselben Hülle wird zum Video."""
    assert documents.sniff(b"\x00\x00\x00\x18ftyp" + brand + b"\x00" * 8, said) == kind


def test_a_step_file_stays_a_step_file():
    assert documents.sniff(STEP_FILE, "application/octet-stream") == ft.step.MIME


def test_a_big_video_gets_its_own_sentence():
    """Bug-Form: «Mit «Dokument scannen» wird sie kleiner» an einem Video."""
    rest = b"\x00" * attachments.MAX_FILE_BYTES
    assert "720p" in attachments.size_problem(MP4 + rest)
    assert "scannen" in attachments.size_problem(b"%PDF-" + rest) and attachments.size_problem(MP4) is None
