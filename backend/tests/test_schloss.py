"""►►► **Das Schloss** (``services/viewers``) – gegen seine Fehlerform geprüft. ◄◄◄

Offen bleibt offen; abgeschlossen sehen es nur die Personen darin und der Admin; ändern dürfen
nur, wer es angelegt hat, und der Admin; die KI liest als die Person, für die sie arbeitet – was
ohne Person für alle gespeichert wird, nur Offenes; der Faden erbt.
"""

import random
from datetime import date
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.auth import require_employee
from app.core.database import get_db
from app.domain.errors import Rejected
from app.models import Document, DocumentRef
from app.routers import attachments as file_router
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
    app.include_router(file_router.router)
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


# ─── Die Datei, der Name, die Nummer ───────────────────────────────────────────

def _private(db, w):
    """Ein Dokument ohne Schloss an einem privaten Teil (eine Personalangabe von Lea)."""
    return _doc(db, w.me, [docs.RefIn(w.lea.object_id, part="staff:permit")])


def test_the_file_of_a_confidential_document_needs_its_sealed_address(w, monkeypatch):
    """Bug-Formen: (a) die feste Adresse genügt; (b) die Adresse gilt ewig; (c) sie gilt nach einer Änderung des Schlosses
    weiter; (d) die Adresse einer anderen Datei öffnet diese; (e) der Browser behält die Datei."""
    from app.core import signed
    from app.services import attachments
    db = w.db
    other = docs.file_url(db, _doc(db, w.me, lock=[]))
    for doc in (_doc(db, w.me, lock=[]), _private(db, w)):
        url = docs.file_url(db, doc)
        plain = url.split("?")[0]
        got = w.client.get(url)
        assert got.status_code == 200 and got.headers["cache-control"] == "private, no-store", "(e)"
        assert w.client.get(plain).status_code == 410, "(a)"
        assert w.client.get(f"{plain}?s=x").status_code == 410
        assert w.client.get(f"{plain}?{other.split('?')[1]}").status_code == 410, "(d)"
        assert docs.file_url(db, doc) == url, "innerhalb eines Abschnitts dieselbe Adresse"
        real = signed.time.time
        with monkeypatch.context() as m:
            m.setattr(signed.time, "time", lambda: real() + attachments.SEAL_STEP - 60)
            assert w.client.get(url).status_code == 200, "ein Arbeitstag mit offener Seite"
            m.setattr(signed.time, "time", lambda: real() + 2 * attachments.SEAL_STEP + 60)
            assert w.client.get(url).status_code == 410, "(b)"
        viewers.change(db, doc, [w.lea.object_id], w.admin)
        db.flush()
        assert w.client.get(url).status_code == 410, "(c)"
        assert w.client.get(docs.file_url(db, doc)).status_code == 200


def test_a_confidential_file_is_named_after_its_number_only(w):
    """Bug-Formen: der Dateiname im Ordner «Downloads» verrät Art und Person; die Nummer in der Adresse bricht die Signatur."""
    for doc in (_doc(w.db, w.me, lock=[]), _private(w.db, w)):
        got = w.client.get(docs.erp_url(w.db, doc))
        assert got.status_code == 200
        said = got.headers["content-disposition"].split("''", 1)[1]
        assert said.split(".")[0] == str(doc.object_id), said
        got = w.client.get(docs.outside_file(w.db, doc)["url"])
        assert got.status_code == 200
        assert got.headers["content-disposition"].split("''", 1)[1].split(".")[0] == "Dokument"


def test_the_file_of_a_confidential_document_is_no_basket_file(w):
    """Bug-Form: Gespräch und Vorschlag nahmen jeden Schlüssel – auch den der Datei eines vertraulichen Dokuments."""
    from app.services import attachments, handgriff
    db = w.db
    basket = attachments.store_raw(db, b"%PDF-1.4 Korb", "korb.pdf", "application/pdf")
    assert handgriff._file_of(db, {"file": basket.token})[0][0] == "korb.pdf"
    for doc in (_doc(db, w.me, lock=[]), _private(db, w)):
        token = docs.file_url(db, doc).split("?")[0].rsplit("/", 1)[1]
        with pytest.raises(Rejected):
            handgriff._file_of(db, {"file": token})


def test_the_file_of_an_open_document_keeps_its_fixed_address(w):
    doc = _doc(w.db, w.me, [docs.RefIn(w.lea.object_id)])
    url = docs.file_url(w.db, doc)
    assert "?" not in url and w.client.get(url).status_code == 200
    viewers.change(w.db, doc, [], w.me)              # wird es vertraulich, gilt die feste Adresse nicht mehr
    w.db.flush()
    assert w.client.get(url).status_code == 410


def test_a_document_at_a_private_part_is_named_only_to_those_who_see_it(w):
    """Bug-Form: nur das Schloss verbarg den Namen – ein Papier an einer Personalangabe stand mit Namen im Log und unter
    «Betrifft»."""
    db = w.db
    doc, public = _private(db, w), _doc(db, w.me)
    names = {r.object_id: r.name for r in record_labels.named(db, [doc.object_id, public.object_id])}
    assert names == {doc.object_id: record_labels.LOCKED, public.object_id: "Arbeitsvertrag | Vertrag Lea"}
    ref = db.query(DocumentRef).filter(DocumentRef.document_id == doc.id).one()
    ref.is_active = False
    db.flush()
    assert record_labels.named(db, [doc.object_id])[0].name != record_labels.LOCKED
    ref.is_active = True
    db.flush()
    # Wer es sieht, findet es in der Suche bei seinem Namen; wer nicht, findet es nicht.
    for who, name in ((w.lea, "Vertrag Lea"), (w.colleague, None)):
        w.who["user"] = who
        rows = [r for r in w.client.get("/api/v1/erp/documents/targets", params={"q": "Vertrag Lea"}).json()
                if r["object_id"] == doc.object_id]
        assert (name in rows[0]["label"]) if name else not rows


def test_a_confidential_number_is_not_taken_from_someone_who_may_not_see_it(w):
    """Bug-Form: Zeugnis, Unterlage eines Artikels, Antwort beim Prüfen und Frist nahmen jede Nummer, die es gibt. Was schon gesetzt
    war, bleibt gültig."""
    from app.domain import article as art
    from app.models import StepFact
    from app.schemas.step import AnswerIn
    from app.services import articles, checking, expenses, orders, pieces
    from tests.factories import house, new_firm
    from tests.test_geld import make_order
    db = w.db
    house(db)
    doc = _doc(db, w.me, lock=[])
    doc.valid_until = date(2030, 1, 1)                # mit Frist – sonst nimmt der Auftrag es gar nicht
    nr = doc.object_id
    db.flush()
    lot = {"unit": "Stk", "trace": "lot", "safety": False, "asset": False, "maturity": "series", "spec": ["Blech"]}
    found = articles.create(db, w.admin, "Blech")
    articles.release(db, w.admin, found, lot, "Erste", None, art.Change())
    order = make_order(db, w.admin)
    supplier = new_firm(db, "Stahl AG").object_id
    use_up = art.Change(interchangeable="yes", previous="use_up")
    for who in (w.me, w.colleague):
        who.competences = ["Konstruieren"]

    def certificate(who):
        return pieces.receive(db, who, found, pieces.Incoming(origin="supplier", party=supplier, lot="L-1", certificate=nr))

    def answer(who):
        step = {"checks": [{"ask": "Naht", "form": "photo", "by": "doer", "if_bad": "block"}]}
        return checking.prepare(db, who, order, step, None, {0: AnswerIn(point=0, document=nr)}, remote_ok=False)

    takes = {"certificate": certificate,
             "answer": answer,
             "deadline": lambda who: orders._deadline(db, who, nr),
             "bill": lambda who: expenses.assert_document(db, nr, who)}
    for name, take in takes.items():
        with pytest.raises(Rejected) as no:
            take(w.colleague)
        assert "Arbeitsvertrag" not in str(no.value.detail) and "Vertrag Lea" not in str(no.value.detail), name
        if name != "bill":                           # die Art stimmt nicht – das erfährt erst, wer es sehen darf
            assert take(w.me), name
    # Eine Unterlage des Artikels ist nie vertraulich (U128). Warum, erfährt nur, wer das Dokument sehen darf.
    for who, word in ((w.colleague, "gibt es nicht"), (w.me, "vertraulich")):
        with pytest.raises(Rejected) as no:
            articles.release(db, who, found, {**lot, "step": nr}, "Zweite", None, use_up)
        assert word in str(no.value.detail) and "Lea" not in str(no.value.detail)
    # Schon an diesem Auftrag: es bleibt gültig.
    fact = StepFact(order_id=order.id, step=1, kind="done", created_by=w.me.id)
    db.add(fact)
    db.flush()
    checking.write_answers(db, answer(w.me), fact)
    assert answer(w.colleague)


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

def _said(tool, args):
    """Was das Werkzeug sagt – ``None``, wenn es nicht ging (``ToolFailed``)."""
    try:
        got = tool.run(args)
    except ai.ToolFailed:
        return None
    return None if "nicht gefunden" in got else got


def _reads(tools, doc) -> bool:
    """Liest das Werkzeug «record» dieser Werkzeuge das Dokument?"""
    tool = next(t for t in tools if t.name == "record")
    return _said(tool, {"object_id": doc.object_id}) is not None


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
        got = _said(fetch, {"pfad": f"/api/v1/erp/documents/{doc.object_id}", "abfrage_json": "{}"})
        assert (got is not None) is sees, (person, got)


def test_every_door_binds_the_person_it_works_for(w, monkeypatch):
    """Die Türen: im «+» die Person, der das Gespräch gehört – auch wenn der Admin hineinschreibt
    (sonst stünde Fremdes in Leas Gespräch); in Claude die angemeldete Person."""
    from app.services import mcp
    db = w.db
    hers = _doc(db, w.me, lock=[w.lea.object_id])
    secret = _doc(db, w.me, lock=[w.colleague.object_id])
    seen = {}

    def fake(_db, **kw):
        seen.update(hers=_reads(kw["tools"], hers), secret=_reads(kw["tools"], secret))
        return "Gut."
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


def test_a_locked_thread_is_a_task_only_for_its_people(w):
    t = OpenThread(place=w.lea.object_id, topic="Kündigung", at=w.lea.created_at, only=None,
                   viewers=(w.me.object_id,))
    task = tasks.Task(key="msg:x", object_id=t.place, part="kommunikation", competence=None,
                      since=t.at, viewers=t.viewers)
    assert tasks.may(w.me, task) and not tasks.may(w.colleague, task)
