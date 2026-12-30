"""►►► **Die Unterlagen einer Artikel-Fassung** (``domain/article.files`` · ``stale``, ``services/articles``,
``article_package``). ◄◄◄ Jeder Test nennt die Form des Fehlers, gegen die er geprüft ist."""

from __future__ import annotations

import io
import uuid
import zipfile

import pytest

from app.domain import article as art
from app.domain import competences
from app.domain.errors import Conflict, Invalid
from app.models import Version
from app.routers import articles as routes
from app.routers import documents as document_routes
from app.schemas.communication import ViewersIn
from app.services import article_package, articles, documents, pieces, step_documents, vat_package

STEP = b"ISO-10303-21;\nHEADER;\nENDSEC;\nDATA;\nENDSEC;\nEND-ISO-10303-21;\n"
PDF, DXF = b"%PDF-1.4 ", b"0\nSECTION\n2\nHEADER\n0\nENDSEC\n999\n"
BASE = {"unit": "Stk", "trace": "none", "safety": False, "asset": False, "maturity": "series", "spec": ["S355"]}
YES = art.Change("yes", "use_up")


@pytest.fixture
def builder(make_person):
    return make_person("employee", competences=[competences.RELEASE])


@pytest.fixture
def konsole(db, builder, own_company):
    return articles.create(db, builder, "Konsole")


def _doc(db, raw, name="Datei", **kw):
    made, _ = documents.file(db, raw=raw + uuid.uuid4().hex.encode(), mime="application/octet-stream",
                             art="Unterlage", name=name, source="file", refs=[], **{"actor": None, "filename": None, **kw})
    return made


def _f(doc, role, note=None):
    return {"doc": doc.object_id, "role": role, "note": note}


def _full(db):
    """Ein Inhalt mit allem: Modell, Zeichnung, zwei Zuschnitte, ein Fräsprogramm."""
    docs = [_doc(db, STEP, filename="k.step"), _doc(db, PDF), _doc(db, DXF), _doc(db, DXF), _doc(db, b"G90 G54 ")]
    return docs, {**BASE, "step": docs[0].object_id, "files": [
        _f(docs[1], "drawing"), _f(docs[2], "cut", "S355, 8 mm, 2 Stk"), _f(docs[3], "cut", "S355, 5 mm"),
        _f(docs[4], "other", "Fräsprogramm Seite 1")]}


def _release(db, who, found, content, change=art.Change()):
    return articles.release(db, who, found, content, "Grund", None, change)


@pytest.mark.model_required
def test_a_piece_needs_a_model_an_hour_does_not(db, builder, konsole):
    """Bug-Form: ein Teil wird ohne 3D-Modell freigegeben · eine Arbeitsstunde verlangt eines."""
    with pytest.raises(Invalid) as e:
        _release(db, builder, konsole, BASE)
    assert e.value.field == "content.step" and "STEP" in e.value.detail
    assert articles.check(db, builder, konsole, BASE, "x", art.Change()).problem_field == "content.step"
    _release(db, builder, konsole, {**BASE, "step": _doc(db, STEP).object_id})
    for unit in ("h", "kg", "m", "Pauschal"):
        _release(db, builder, articles.create(db, builder, "Anderes"), {**BASE, "unit": unit})


def test_only_the_model_is_required(db, builder, konsole):
    """Bug-Form: ohne Zeichnung oder DXF geht nichts."""
    _, v = _release(db, builder, konsole, {**BASE, "step": _doc(db, STEP).object_id})
    assert art.files(v.content) == []


@pytest.mark.parametrize("role, raw, word", [("step", PDF, "keine STEP-Datei"), ("drawing", STEP, "kein PDF"),
                                             ("cut", PDF, "kein DXF")])
def test_a_file_of_the_wrong_kind_is_refused(db, builder, konsole, role, raw, word):
    """Bug-Form: ein PDF steht als 3D-Modell da, und in der Halle öffnet sich nichts."""
    doc = _doc(db, raw)
    content = {**BASE, "step": doc.object_id} if role == "step" else {**BASE, "files": [_f(doc, role)]}
    for go in (lambda: _release(db, builder, konsole, content),):
        with pytest.raises(Invalid) as e:
            go()
        assert word in e.value.detail and e.value.field == ("content.step" if role == "step" else "content.files.0.doc")
    c = articles.check(db, builder, konsole, content, "x", art.Change())
    assert word in c.problem                                                    # prüfen sagt dasselbe wie freigeben


def test_gone_and_confidential_files_are_refused(db, builder, konsole):
    """Bug-Form: eine gelöschte oder vertrauliche Datei steht in einer Fassung, und die Halle sieht sie nicht."""
    gone, closed = _doc(db, PDF), _doc(db, PDF, viewers=[builder.object_id])
    documents.delete(db, gone, "Falsch", builder)
    for nr, word in ((gone.object_id, "gelöscht"), (closed.object_id, "vertraulich"), (konsole.object_id, "gibt es nicht")):
        with pytest.raises(Invalid) as e:
            _release(db, builder, konsole, {**BASE, "files": [{"doc": nr, "role": "drawing"}]})
        assert word in e.value.detail


def test_the_input_is_refused_at_its_field():
    """Bug-Formen: eine Datei doppelt · Modell und Zeichnung dasselbe Dokument · eine unbekannte Rolle geht still durch."""
    for files, field in (([{"doc": 7, "role": "drawing"}] * 2, "content.files.1.doc"),
                         ([{"doc": 5, "role": "drawing"}], "content.files.0.doc"),
                         ([{"doc": 7, "role": "model"}], "content.files.0.role"),
                         ([{"doc": 7, "role": "cut", "note": "x" * 121}], "content.files.0.note"),
                         ([{"doc": 7, "role": "cut", "file": 1}], "content.files.0"), ("7", "content.files")):
        with pytest.raises(Invalid) as e:
            art.clean({**BASE, "step": 5, "files": files})
        assert e.value.field == field


def test_two_cuts_say_which_is_which():
    """Bug-Form: zwei DXF ohne Angabe – niemand weiss, welches Blech."""
    def fields(*files):
        return [f for f, _ in art.gaps(art.clean({**BASE, "step": 5, "files": list(files)}))]
    one, two = {"doc": 7, "role": "cut"}, {"doc": 8, "role": "cut", "note": "5 mm"}
    assert fields(one) == [] and fields(one, two) == ["content.files.0.note"]
    assert fields({"doc": 9, "role": "other"}) == ["content.files.0.note"]


def test_a_new_model_questions_every_old_file(db, builder, konsole):
    """Bug-Form: neues Modell, alte Zeichnung – gefertigt wird nach dem falschen Stand. Auch bei «Nein» (neue Nummer)."""
    docs, content = _full(db)
    _release(db, builder, konsole, content)
    old = [d.object_id for d in docs[1:]]
    new = {**content, "step": _doc(db, STEP).object_id}
    for change in (YES, art.Change("no"), art.Change("yes", "use_up", kept=tuple(old[:3]))):
        c = articles.check(db, builder, konsole, new, "x", change)
        assert c.stale == old and c.problem_field == "kept" and str(old[3]) in c.problem
        with pytest.raises(Invalid) as e:
            _release(db, builder, konsole, new, change)
        assert e.value.field == "kept"
    # Ersetzt oder bestätigt – beides geht.
    fresh = _doc(db, PDF)
    new["files"] = [_f(fresh, "drawing"), *content["files"][1:]]
    _, v = _release(db, builder, konsole, new, art.Change("yes", "use_up", kept=tuple(old[1:])))
    assert v.n == 2 and v.content["change"]["kept"] == old[1:]


def test_adding_a_file_asks_nothing_about_the_others(db, builder, konsole):
    """Bug-Form: wer später ein DXF nachreicht, muss alles neu bestätigen. Es gibt aber eine neue Fassung."""
    docs, content = _full(db)
    _release(db, builder, konsole, content)
    more = {**content, "files": [*content["files"], _f(_doc(db, DXF), "cut", "S355, 3 mm")]}
    c = articles.check(db, builder, konsole, more, "x", YES)
    assert c.stale == [] and c.problem is None and [d["field"] for d in c.diff] == ["files"]
    assert _release(db, builder, konsole, more, YES)[1].n == 2


def test_the_files_of_every_version_stay(db, builder, konsole):
    """Bug-Formen: die Zeichnung einer alten Fassung verschwindet, wird abgelöst oder vertraulich · der neue Artikel nach
    «Nein» verliert seine Dateien."""
    docs, content = _full(db)
    _release(db, builder, konsole, content)
    _release(db, builder, konsole, {**BASE, "step": docs[0].object_id}, YES)
    for doc in docs[1:]:
        with pytest.raises(Conflict) as e:
            documents.delete(db, doc, "Weg", builder)
        assert f"{konsole.object_id}-1" in e.value.detail
        with pytest.raises(Conflict):
            documents.replace(db, _doc(db, PDF), doc.object_id, builder)
        with pytest.raises(Invalid) as e:
            document_routes.set_viewers(doc.object_id, ViewersIn(viewers=[builder.object_id]), db, builder)
        assert e.value.field == "viewers"
    with pytest.raises(Conflict):                                               # erbt sonst das Schloss
        documents.replace(db, docs[1], _doc(db, PDF, viewers=[builder.object_id]).object_id, builder)
    heir, v = _release(db, builder, konsole, content, art.Change("no"))
    assert heir.object_id != konsole.object_id and art.files(v.content) == content["files"]
    [seen] = routes.view(db, heir, builder).versions
    assert [(f.document.object_id, f.role) for f in seen.files] == [(f["doc"], f["role"]) for f in content["files"]]


def test_a_version_from_before_reads_the_same(db, builder, konsole):
    """Bug-Formen: eine Fassung ohne ``files`` gilt als geändert · ihr altes Modell, das heute abgewiesen würde, sperrt
    jede weitere Fassung."""
    odd = _doc(db, PDF, viewers=[])                                             # vertraulich und kein STEP
    before = {**art.clean(BASE), "step": odd.object_id}
    before.pop("files")
    db.add(Version(thing_object_id=konsole.object_id, n=1, name="Konsole", content=before, reason="Alt", released_by=builder.id))
    db.flush()
    assert "Nichts geändert" in art.same_problem(art.clean(articles.draft(db, konsole)), "Konsole", before, "Konsole", 1)
    assert _release(db, builder, konsole, {**articles.draft(db, konsole), "spec": ["S460"]}, YES)[1].n == 2


def test_the_shop_floor_sees_everything_but_the_source(db, builder, konsole):
    """Bug-Form: in der Halle steht die CAD-Quelldatei oder ein loses Fräsprogramm neben der Zeichnung."""
    docs, content = _full(db)
    _release(db, builder, konsole, content)
    made = pieces.receive(db, builder, konsole, pieces.Incoming(origin="found", count=1, reason="Bestand"))
    _, models = step_documents.shown(db, [], made)
    assert [m.object_id for m in models] == [d.object_id for d in docs[:4]]
    assert {m.version_nr for m in models} == {f"{konsole.object_id}-1"}


def test_the_package_for_the_supplier(db, builder, konsole, monkeypatch):
    """Bug-Formen: das Fräsprogramm geht mit hinaus · zwei Zuschnitte heissen gleich · bestellt wird nach einer gesperrten
    Fassung."""
    docs, content = _full(db)
    _release(db, builder, konsole, content)
    p = article_package.package(db, konsole, 1)
    nr = f"{konsole.object_id}-1"
    assert [x.name for x in p.papers] == [f"{nr} 3D-Modell.step", f"{nr} Zeichnung 1.pdf",
                                          f"{nr} Zuschnitt 1 S355, 8 mm, 2 Stk.dxf", f"{nr} Zuschnitt 2 S355, 5 mm.dxf"]
    monkeypatch.setattr(vat_package, "_read", lambda file_id: b"x")
    z = zipfile.ZipFile(io.BytesIO(b"".join(vat_package.stream(p))))
    assert z.testzip() is None and len(z.namelist()) == 5                       # vier Dateien und die Prüfsummen
    _release(db, builder, konsole, {**BASE, "step": docs[0].object_id}, art.Change("yes", "blocked"))
    with pytest.raises(Conflict) as e:
        article_package.package(db, konsole, 1)
    assert "gesperrt" in e.value.detail
    assert [v.may_package for v in routes.view(db, konsole, builder).versions] == [False, True]


@pytest.mark.model_required
def test_a_proposal_carries_a_drawing(db, konsole, make_person):
    """Bug-Form (30.12.2026): die «Rolle» der Datei galt als Rolle einer Person – ein Vorschlag mit Zeichnung, Zuschnitt oder
    Fräsprogramm wurde abgewiesen, die Person musste jede Datei von Hand wählen."""
    from app.services import handgriff
    admin = make_person("admin")
    _, content = _full(db)
    db.commit()
    hid, out = handgriff.prepare(db, admin, method="POST", path=f"/api/v1/erp/articles/{konsole.object_id}/versions",
                                 body={"reason": "Erste Fassung", "content": content}, line="x", home=konsole.object_id, mcp=1)
    assert hid is not None and out.status < 400, (out.status, out.detail)
