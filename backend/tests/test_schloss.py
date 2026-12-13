"""►►► **Das Schloss** (``services/viewers``) – gegen seine Fehlerform geprüft. ◄◄◄

Offen bleibt offen; abgeschlossen sehen es nur die Personen darin und der Admin; ändern dürfen
nur, wer es angelegt hat, und der Admin; die KI liest als die Person, für die sie arbeitet – was
ohne Person für alle gespeichert wird, nur Offenes; der Faden erbt.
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


def test_only_me_is_the_default_and_only_persons_may_stand_behind_it(w):
    doc = _doc(w.db, w.me, lock=[])
    assert doc.viewers == [w.me.object_id]
    customer = new_person(w.db, "user")             # auch jemand von aussen (Senden U20)
    assert _doc(w.db, w.me, lock=[customer.object_id]).viewers == sorted(
        [w.me.object_id, customer.object_id])
    assert not viewers.sees(customer, [customer.object_id])     # im ERP sieht nur Personal
    with pytest.raises(Rejected) as e:
        _doc(w.db, w.me, lock=[999_999_998])          # keine Person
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

def _reads(tools, doc) -> bool:
    """Liest das Werkzeug «record» dieser Werkzeuge das Dokument?"""
    tool = next(t for t in tools if t.name == "record")
    return "nicht gefunden" not in tool.run({"object_id": doc.object_id})


def _hears(tools, about, subject) -> bool:
    """Steht die Notiz mit diesem Betreff im Verlauf, den das Werkzeug «history» liest?"""
    tool = next(t for t in tools if t.name == "history")
    return subject in tool.run({"object_id": about})


def test_without_a_person_the_ai_reads_only_what_is_open(w):
    """Was ohne Person für alle gespeichert wird («Auf einen Blick», das Wissen) und jedes Werkzeug
    ohne gebundene Person: nur Offenes – auch kein Admin dahinter (Bug-Form: ohne Person «alles»)."""
    db = w.db
    doc = _doc(db, w.me, lock=[])
    note = _note(db, w.me, w.lea.object_id, lock=[], subject="Lohn geheim")
    assert not viewers.sees(None, doc.viewers) and not _visible(db, doc, ai_tools.reader())
    assert note.id not in _ids(db, w.lea.object_id, ai_tools.reader())
    assert not _reads(ai_tools.tools_for(db), doc)
    assert not _hears(ai_tools.tools_for(db), w.lea.object_id, "Lohn geheim")
    for kind in ("note", "document"):
        assert all(r.ref_id not in (note.id, doc.object_id) for r in memory._missing(db, kind, 500))


def test_the_ai_reads_exactly_as_its_person(w):
    """►► EINE Regel (Inhaber 06.12.2026): die Werkzeuge der KI lesen als die Person, für die sie
    arbeitet – deren Rechte, deren Schloss. Leas KI sieht Leas Abgeschlossenes, die KI des Admins
    alles, was der Admin sieht, die KI einer Kollegin nichts davon. Bug-Formen: die Werkzeuge an
    den gemeinsamen Betrachter gebunden (Lea sieht ihr Eigenes nicht, der Admin nicht mehr als
    jedes Personal) oder an niemanden (alle sehen alles). ◄◄"""
    db = w.db
    doc = _doc(db, w.me, lock=[w.lea.object_id])
    _note(db, w.me, w.lea.object_id, lock=[w.lea.object_id], subject="Lohn geheim")
    for person, sees in ((w.lea, True), (w.me, True), (w.admin, True), (w.colleague, False)):
        tools = ai_tools.tools_for(db, person)
        assert _reads(tools, doc) is sees, person
        assert _hears(tools, w.lea.object_id, "Lohn geheim") is sees, person
        fetch = next(t for t in ai_tools.erp_tools(db, person, home=person.object_id,
                                                   source=("talk", 0)) if t.name == "abrufen")
        got = fetch.run({"pfad": f"/api/v1/erp/documents/{doc.object_id}", "abfrage_json": "{}"})
        assert (not got.startswith("Geht nicht")) is sees, (person, got)


def test_every_door_binds_the_person_it_works_for(w, monkeypatch):
    """Die Türen: im «+» die Person, der das Gespräch gehört – auch wenn der Admin hineinschreibt
    (sonst stünde Fremdes in Leas Gespräch); in Claude die angemeldete Person; bei einer Mail
    niemand (den Vorschlag sehen alle, nur Offenes); «Auf einen Blick» niemand, auch wenn der Admin fragt."""
    from app.services import follow, mcp, pins
    db = w.db
    hers = _doc(db, w.me, lock=[w.lea.object_id])
    secret = _doc(db, w.me, lock=[w.colleague.object_id])
    seen = {}

    def fake(_db, **kw):
        seen.update(hers=_reads(kw["tools"], hers), secret=_reads(kw["tools"], secret))
        return None if kw["task"] == "pin" else "Gut."
    monkeypatch.setattr(ai, "converse", fake)
    monkeypatch.setattr(ai, "available", lambda _db: False)
    tid = talk.say(db, w.lea, "Was steht im Vertrag?")
    talk.answer(db, tid, w.lea)
    assert seen == {"hers": True, "secret": False}
    talk.say(db, w.admin, "Und jetzt?", talk=tid)
    talk.answer(db, tid, w.admin)
    assert seen == {"hers": True, "secret": False}, "der Admin darf mehr – das Gespräch gehört Lea"

    assert _reads(mcp.tools(db, w.lea, 1), hers) and not _reads(mcp.tools(db, w.lea, 1), secret)
    assert _reads(mcp.tools(db, w.admin, 1), secret)
    mail = follow._tools(db, SimpleNamespace(id=1), w.me, w.lea)
    assert not _reads(mail, hers) and not _reads(mail, secret), "den Mail-Vorschlag sehen alle"
    fetch = next(t for t in mail if t.name == "abrufen")
    assert fetch.run({"pfad": f"/api/v1/erp/documents/{hers.object_id}",
                      "abfrage_json": "{}"}).startswith("Geht nicht"), "auch abrufen nur Offenes"

    seen.clear()
    pins.refresh(db, w.lea.object_id, w.admin)
    assert seen == {"hers": False, "secret": False}, "das Wissen sehen alle – nur Offenes"


def test_a_locked_thread_is_a_task_only_for_its_people(w):
    t = OpenThread(place=w.lea.object_id, topic="Kündigung", at=w.lea.created_at, only=None,
                   viewers=(w.me.object_id,))
    task = tasks.Task(key="msg:x", object_id=t.place, part="kommunikation", competence=None,
                      since=t.at, viewers=t.viewers)
    assert tasks.may(w.me, task) and not tasks.may(w.colleague, task)
