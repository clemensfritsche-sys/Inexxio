"""►►► **Das Schloss** (``services/viewers``) – gegen seine Fehlerform geprüft. ◄◄◄

Offen bleibt offen; abgeschlossen sehen es nur die Personen darin und der Admin; ändern dürfen
nur, wer es angelegt hat, und der Admin; die KI sieht, was ihre Person sieht – wo andere ihre
Antwort sehen, nur Offenes; der Faden erbt.
"""

import random
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.auth import require_employee
from app.core.database import get_db
from app.domain.errors import Rejected
from app.models import Document
from app.routers import communication as comm_router
from app.routers import documents as doc_router
from app.schemas.communication import MessageIn
from app.services import access, communication as comm, documents as docs, memory, record_labels
from app.services import ai, ai_tools, talk, tasks, viewers
from app.services.communication import OpenThread
from tests.factories import new_person

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


def _doc(db, actor, refs=(), lock=None):
    doc, _ = docs.file(db, raw=PDF + str(random.random()).encode(), filename="v.pdf",
                       mime="application/pdf", art="Arbeitsvertrag", name="Vertrag Lea",
                       source="file", refs=list(refs), actor=actor, viewers=lock)
    return doc


@pytest.fixture
def w(db):
    db.commit = db.flush
    me, colleague, admin = new_person(db, "employee"), new_person(db, "employee"), new_person(db, "admin")
    lea = new_person(db, "employee")
    app = FastAPI()
    app.include_router(doc_router.router)
    app.include_router(comm_router.router)
    app.dependency_overrides[get_db] = lambda: db
    from app.main import rejected_handler
    app.add_exception_handler(Rejected, rejected_handler)
    who = {"user": me}
    app.dependency_overrides[require_employee] = lambda: who["user"]
    return SimpleNamespace(db=db, me=me, colleague=colleague, admin=admin, lea=lea,
                           client=TestClient(app), who=who)


def _visible(db, doc, viewer) -> bool:
    return access.visible(db.query(Document).filter(Document.id == doc.id), viewer).count() == 1


# ─── Dokument ──────────────────────────────────────────────────────────────────

def test_an_open_document_stays_open(w):
    doc = _doc(w.db, w.me, [docs.RefIn(w.lea.object_id)])
    assert doc.viewers is None
    assert _visible(w.db, doc, w.colleague)


def test_a_locked_document_is_seen_only_by_its_people_and_the_admin(w):
    db = w.db
    doc = _doc(db, w.me, [docs.RefIn(w.lea.object_id)], lock=[w.lea.object_id])
    assert doc.viewers == sorted([w.me.object_id, w.lea.object_id])   # wer anlegt, ist darin
    for who in (w.me, w.lea, w.admin):
        assert _visible(db, doc, who) and docs.readable(db, doc.object_id, who)
    assert not _visible(db, doc, w.colleague)
    assert docs.shown_on(db, w.lea.object_id, w.colleague) == []
    assert doc not in docs.search(db, w.colleague, "Vertrag")
    assert doc in docs.search(db, w.lea, "Vertrag")
    with pytest.raises(Rejected) as e:
        docs.readable(db, doc.object_id, w.colleague)
    assert e.value.status == 404
    # ein Name erscheint auch dort, wo niemand nach dem Schloss fragt – er verrät nichts
    label = record_labels.labels(db, [doc.object_id])[doc.object_id].label
    assert label.endswith(record_labels.LOCKED) and "Lea" not in label


def test_only_me_is_the_default_and_only_staff_may_stand_behind_it(w):
    doc = _doc(w.db, w.me, lock=[])
    assert doc.viewers == [w.me.object_id]
    customer = new_person(w.db, "user")
    with pytest.raises(Rejected) as e:
        _doc(w.db, w.me, lock=[customer.object_id])
    assert e.value.field == "viewers"


def test_only_the_creator_and_the_admin_change_the_lock(w):
    db = w.db
    doc = _doc(db, w.me, lock=[w.lea.object_id])
    with pytest.raises(Rejected) as e:
        viewers.change(db, doc, None, w.lea)          # sie sieht es, ändern darf sie es nicht
    assert e.value.status == 403
    w.who["user"] = w.lea
    assert w.client.post(f"/api/v1/erp/documents/{doc.object_id}/viewers",
                         json={"viewers": None}).status_code == 403
    w.who["user"] = w.colleague                     # wer es nicht sieht, erfährt nichts davon
    assert w.client.post(f"/api/v1/erp/documents/{doc.object_id}/viewers",
                         json={"viewers": None}).status_code == 404
    w.who["user"] = w.me
    out = w.client.post(f"/api/v1/erp/documents/{doc.object_id}/viewers",
                        json={"viewers": [w.colleague.object_id]}).json()
    assert {v["object_id"] for v in out["viewers"]} == {w.me.object_id, w.colleague.object_id}
    assert out["may_lock"] is True
    viewers.change(db, doc, None, w.admin)           # der Admin öffnet
    db.flush()
    assert doc.viewers is None and _visible(db, doc, w.lea)


# ─── Nachricht ─────────────────────────────────────────────────────────────────

def _note(db, actor, about, lock=None, subject="Gespräch Lohn"):
    return comm.create(db, MessageIn(channel="note", about=[about], subject=subject,
                                     body="vertraulich", viewers=lock), actor)


def _ids(db, oid, viewer) -> set[int]:
    found, _ = comm.page(db, [oid], None, 50, viewer)
    return {i for i, _ in found}


def test_a_locked_note_is_missing_from_the_history_of_everyone_else(w):
    db = w.db
    open_note = _note(db, w.me, w.lea.object_id, subject="Offen")
    locked = _note(db, w.me, w.lea.object_id, lock=[])
    assert _ids(db, w.lea.object_id, w.me) >= {open_note.id, locked.id}
    assert _ids(db, w.lea.object_id, w.admin) >= {open_note.id, locked.id}
    seen = _ids(db, w.lea.object_id, w.colleague)
    assert open_note.id in seen and locked.id not in seen
    with pytest.raises(Rejected):
        comm.readable(db, locked.id, w.colleague)
    out = comm.load(db, [locked.id], w.me)[0]
    assert [v.object_id for v in out.viewers] == [w.me.object_id] and out.may_lock


def test_a_reply_in_the_thread_inherits_the_lock(w):
    db = w.db
    first = comm.create(db, MessageIn(channel="intern", to=[w.lea.object_id], subject="Kündigung",
                                      body="Bitte vertraulich", viewers=[w.lea.object_id]), w.me)
    reply = comm.create(db, MessageIn(channel="intern", to=[w.me.object_id], subject="Re: Kündigung",
                                      body="Verstanden"), w.lea)
    assert reply.viewers == first.viewers
    other = comm.create(db, MessageIn(channel="intern", to=[w.lea.object_id], subject="Ferien",
                                      body="Plan"), w.me)
    assert other.viewers is None                      # ein anderes Anliegen bleibt offen


def test_a_document_from_a_locked_mail_inherits_its_lock(w):
    db = w.db
    msg = _note(db, w.me, w.lea.object_id, lock=[w.lea.object_id])
    msg.attachments = [{"name": "z.pdf", "size": 10}]
    r = w.client.post("/api/v1/erp/documents", data={
        "art": "Zeugnis", "name": "Arztzeugnis", "origin": f'{{"message": {msg.id}, "index": 0}}'},
        files={"files": ("z.pdf", PDF + b"z", "application/pdf")})
    assert r.status_code == 201, r.text
    assert {v["object_id"] for v in r.json()["document"]["viewers"]} == set(msg.viewers)


# ─── Die KI und die Aufgaben ───────────────────────────────────────────────────

def test_for_nobody_the_ai_sees_nothing_locked_not_even_as_admin(w):
    """Vorschläge aus Mails, «Auf einen Blick», das Wissen: andere sehen die Antwort – nur Offenes."""
    db = w.db
    doc = _doc(db, w.me, lock=[])
    note = _note(db, w.me, w.lea.object_id, lock=[])
    with viewers.blind():
        assert not _visible(db, doc, w.admin) and not viewers.sees(w.me, doc.viewers)
        assert note.id not in _ids(db, w.lea.object_id, w.admin)
    assert _visible(db, doc, w.admin)                 # draussen wieder wie immer
    for kind in ("note", "document"):
        assert all(r.ref_id not in (note.id, doc.object_id) for r in memory._missing(db, kind, 500))


def test_for_a_person_the_ai_sees_what_she_sees(w):
    """Inhaber 06.12.2026: die KI der Person sieht hinter dem Schloss genau, was die Person sieht –
    die KI einer anderen Person nicht. Die Leserin der KI hat keine eigene Nummer."""
    db = w.db
    doc = _doc(db, w.me, lock=[w.lea.object_id])
    note = _note(db, w.me, w.lea.object_id, lock=[w.lea.object_id])
    reader = ai_tools.reader()
    assert not _visible(db, doc, reader)              # ungebunden: die Leserin allein sieht nichts
    for person, sees in ((w.lea, True), (w.me, True), (w.admin, True), (w.colleague, False)):
        with viewers.on_behalf(person):
            assert _visible(db, doc, reader) is sees, person
            assert (note.id in _ids(db, w.lea.object_id, reader)) is sees, person
    with viewers.on_behalf(None):
        assert not _visible(db, doc, reader)


def test_an_ai_tool_reads_for_its_person_and_otherwise_for_nobody(w):
    """``ai._use``: im Gespräch (``on_behalf``) für die Person; ohne sie (Mails, Pins) nur Offenes."""
    db = w.db
    doc = _doc(db, w.me, lock=[w.lea.object_id])
    tool = ai.Tool(name="lies", description="x", properties={},
                   run=lambda _a: "ja" if _visible(db, doc, ai_tools.reader()) else "nein")
    block = SimpleNamespace(name="lies", input={}, id="t1")
    assert ai._use({"lies": tool}, block)["content"] == "nein"
    with viewers.on_behalf(w.lea):
        assert ai._use({"lies": tool}, block)["content"] == "ja"
    with viewers.on_behalf(w.colleague):
        assert ai._use({"lies": tool}, block)["content"] == "nein"


def test_in_a_talk_the_ai_reads_for_the_owner_even_when_the_admin_writes(w, monkeypatch):
    """Schreibt der Admin in Leas Gespräch, liest die KI trotzdem nur, was Lea sieht – sonst
    stünde Fremdes in Leas Gespräch."""
    db = w.db
    hers = _doc(db, w.me, lock=[w.lea.object_id])
    secret = _doc(db, w.me, lock=[w.colleague.object_id])
    seen = {}

    def fake(_db, **_kw):
        r = ai_tools.reader()
        seen.update(hers=_visible(db, hers, r), secret=_visible(db, secret, r))
        return "Gut."
    monkeypatch.setattr(ai, "converse", fake)
    monkeypatch.setattr(ai, "available", lambda _db: False)
    tid = talk.say(db, w.lea, "Was steht im Vertrag?")
    talk.answer(db, tid, w.lea)
    assert seen == {"hers": True, "secret": False}
    talk.say(db, w.admin, "Und jetzt?", talk=tid)
    talk.answer(db, tid, w.admin)
    assert seen == {"hers": True, "secret": False}, "der Admin darf mehr – das Gespräch gehört Lea"


def test_a_locked_thread_is_a_task_only_for_its_people(w):
    t = OpenThread(place=w.lea.object_id, topic="Kündigung", at=w.lea.created_at, only=None,
                   viewers=(w.me.object_id,))
    task = tasks.Task(key="msg:x", object_id=t.place, part="kommunikation", competence=None,
                      since=t.at, viewers=t.viewers)
    assert tasks.may(w.me, task) and not tasks.may(w.colleague, task)
