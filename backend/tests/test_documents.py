"""►►► **Dokumente – die Regeln, gegen ihre Fehlerform geprüft.** ◄◄◄

Freigeben (Regel 1–3), Erscheinen (4), Pflichtfeld (6), Löschen (8), Zugriff (9), Suche.
Jeder Wächter steht neben dem Fall, der ihn brechen würde.
"""

import io
import json
import random
from datetime import timedelta
from types import SimpleNamespace

import pytest
from fastapi import FastAPI

from app.domain.errors import Rejected
from fastapi.testclient import TestClient

from app.core import clock
from app.core.auth import require_employee
from app.core.database import get_db
from app.domain import documents as dd
from app.domain import document_states as st
from app.models import Attachment, Document, Log
from app.routers import attachments as att_router
from app.routers import documents as router
from app.services import access, documents as docs, objects, pdf, scan_pdf, signing
from tests.test_pdf import _pdf

PDF = _pdf(1)           # ein echtes: ein beschädigtes liest die KI nicht


def _person(db, role="employee"):
    return new_person(db, role)


def _png(color=(200, 10, 10)) -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (40, 60), color).save(buf, format="PNG")
    return buf.getvalue()


def _file(db, actor, raw=None, refs=(), **kw):
    return docs.file(db, raw=raw or (PDF + str(random.random()).encode()), filename="a.pdf",
                     mime="application/pdf", art=kw.get("art", "Lieferschein"),
                     name=kw.get("name", "Hydro AG LS 1"), source="file",
                     refs=list(refs), actor=actor)


@pytest.fixture
def world(db):
    db.commit = db.flush            # zurückrollbar bleiben
    staff = _person(db)
    app = FastAPI()
    app.include_router(router.router)
    app.include_router(att_router.router)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[require_employee] = lambda: staff
    return SimpleNamespace(db=db, staff=staff, client=TestClient(app), app=app)


# ─── Regel 1–3: Freigeben ──────────────────────────────────────────────────────

def test_release_creates_number_file_refs_and_log(world):
    db, staff = world.db, world.staff
    person = _person(db, "user")
    doc, existed = _file(db, staff, refs=[docs.RefIn(person.object_id)])
    assert not existed and doc.object_id and doc.file_id
    assert objects.resolve_object_type(db, doc.object_id) == "document"
    assert [r.object_id for r in docs.refs_of(db, [doc.id])[doc.id]] == [person.object_id]
    assert db.query(Log).filter(Log.object_id == doc.object_id, Log.table_name == "documents",
                                Log.action == "insert").count() == 1
    assert docs.status_of(doc, []) == st.FREIGEGEBEN


def test_same_file_twice_is_the_same_document(world):
    raw = PDF + b"same"
    first, _ = _file(world.db, world.staff, raw=raw)
    again, existed = _file(world.db, world.staff, raw=raw, art="Anderes")
    assert existed and again.id == first.id
    assert world.db.query(Document).filter(Document.sha256 == first.sha256).count() == 1


def test_release_needs_art_and_name(world):
    with pytest.raises(Rejected) as e:
        _file(world.db, world.staff, art=" ", name="x")
    assert e.value.status == 400


def test_unknown_reference_is_refused(world):
    with pytest.raises(Rejected):
        _file(world.db, world.staff, refs=[docs.RefIn(999_999_998)])


def test_scanned_pages_become_one_pdf(world):
    r = world.client.post("/api/v1/erp/documents", data={
        "art": "Lieferschein", "name": "LS 2", "source": "scan", "refs": "[]"},
        files=[("files", ("1.png", _png(), "image/png")),
               ("files", ("2.png", _png((1, 2, 3)), "image/png"))])
    assert r.status_code == 201, r.text
    d = r.json()["document"]
    assert d["mime"] == "application/pdf" and d["source"] == "scan"
    assert pdf.pages(world.client.get(d["file_url"]).content) == 2


# ─── Regel 4: Erscheinen ───────────────────────────────────────────────────────

def test_document_appears_exactly_where_its_reference_points(world):
    db, staff = world.db, world.staff
    a, b = _person(db, "user"), _person(db, "user")
    doc, _ = _file(db, staff, refs=[docs.RefIn(a.object_id)])
    assert [d.id for d in docs.shown_on(db, a.object_id, staff)] == [doc.id]
    assert docs.shown_on(db, b.object_id, staff) == []
    tiles = world.client.get(f"/api/v1/erp/documents/of/{a.object_id}").json()
    assert [t["object_id"] for t in tiles] == [doc.object_id]


# ─── Regel 6: Pflichtfeld ──────────────────────────────────────────────────────

def test_mandatory_field_is_changed_never_emptied(world):
    db, staff = world.db, world.staff
    target = _person(db, "user")
    first, _ = _file(db, staff)
    second, _ = _file(db, staff)
    docs.set_field(db, document_object_id=first.object_id, object_id=target.object_id,
                   part=None, field="company.agb")
    (ref,) = docs.refs_of(db, [first.id])[first.id]
    with pytest.raises(Rejected) as e:
        docs.detach(db, first, ref.id)
    assert e.value.status == 409
    docs.set_field(db, document_object_id=second.object_id, object_id=target.object_id,
                   part=None, field="company.agb")
    assert docs.field_document(db, target.object_id, "company.agb").id == second.id
    assert docs.refs_of(db, [first.id])[first.id] == []      # das alte hängt nirgends mehr


# ─── Regel 8: Löschen ──────────────────────────────────────────────────────────

def test_only_what_hangs_nowhere_can_be_deleted(world):
    db, staff = world.db, world.staff
    person = _person(db, "user")
    doc, _ = _file(db, staff, refs=[docs.RefIn(person.object_id)])
    assert docs.delete_problem(db, doc)
    with pytest.raises(Rejected) as e:
        docs.delete(db, doc, "weg", staff)
    assert e.value.status == 409
    (ref,) = docs.refs_of(db, [doc.id])[doc.id]
    docs.detach(db, doc, ref.id)
    file_id = doc.file_id
    docs.delete(db, doc, "Bewerbung abgeschlossen", staff)
    assert doc.file_id is None and doc.sha256 is None and doc.deleted_at
    assert db.query(Attachment).filter(Attachment.id == file_id).first() is None
    assert docs.status_of(doc, []) == st.GELOESCHT
    assert (doc.art, doc.name, doc.delete_reason) == ("Lieferschein", "Hydro AG LS 1",
                                                     "Bewerbung abgeschlossen")


def test_deleted_file_can_be_released_again(world):
    raw = PDF + b"again"
    doc, _ = _file(world.db, world.staff, raw=raw)
    docs.delete(world.db, doc, "falsch", world.staff)
    again, existed = _file(world.db, world.staff, raw=raw)
    assert not existed and again.id != doc.id


# ─── Regel 9: Zugriff ──────────────────────────────────────────────────────────

def test_a_private_part_is_seen_only_by_the_person_and_the_admin(world):
    db = world.db
    owner, colleague, admin = _person(db), _person(db), _person(db, "admin")
    doc, _ = _file(db, owner)
    docs.set_field(db, document_object_id=doc.object_id, object_id=owner.object_id,
                   part="time:42", field="time.proof")
    refs = docs.refs_of(db, [doc.id])[doc.id]
    assert access.may(owner, refs, viewers=None) and access.may(admin, refs, viewers=None)
    assert not access.may(colleague, refs, viewers=None)
    q = db.query(Document).filter(Document.id == doc.id)
    assert access.visible(q, colleague).count() == 0
    assert access.visible(q, owner).count() == 1
    assert access.visible(q, admin).count() == 1
    with pytest.raises(Rejected) as e:
        docs.readable(db, doc.object_id, colleague)
    assert e.value.status == 404


def test_customers_see_no_documents_in_the_erp(world):
    customer = _person(world.db, "user")
    doc, _ = _file(world.db, world.staff)
    assert not access.may(customer, [], viewers=None)
    assert access.visible(world.db.query(Document).filter(Document.id == doc.id),
                          customer).count() == 0


# ─── Suche ────────────────────────────────────────────────────────────────────

def test_search_finds_number_name_and_read_text(world):
    db, staff = world.db, world.staff
    doc, _ = _file(db, staff, name="Stahl Gerlafingen Charge 0921")
    doc.text = "Abnahmeprüfzeugnis 3.1 Zahnradpumpe G2-16"
    doc.keywords = "certificate steel"
    db.flush()
    for q in (str(doc.object_id), "gerlafingen", "zahnradpumpe", "steel"):
        assert doc.id in [d.id for d in docs.search(db, staff, q)], q
    assert docs.snippet(doc, "zahnradpumpe")


# ─── Die Routen ───────────────────────────────────────────────────────────────

def test_routes_release_reference_and_delete(world):
    db = world.db
    order_person = _person(db, "user")
    r = world.client.post("/api/v1/erp/documents", data={
        "art": "Vertrag", "name": "Wartung HK-12", "source": "file",
        "refs": json.dumps([{"object_id": order_person.object_id}])},
        files=[("files", ("v.pdf", PDF + b"route", "application/pdf"))])
    assert r.status_code == 201, r.text
    d = r.json()["document"]
    assert d["refs"][0]["label"].startswith("Benutzer | ") and d["delete_problem"]
    oid = d["object_id"]
    r = world.client.delete(f"/api/v1/erp/documents/{oid}/refs/{d['refs'][0]['id']}")
    assert r.status_code == 200 and r.json()["delete_problem"] is None
    r = world.client.post(f"/api/v1/erp/documents/{oid}/delete", json={"reason": "falsch"})
    assert r.status_code == 200 and r.json()["status"] == st.GELOESCHT
    assert r.json()["file_url"] is None


@pytest.mark.parametrize("facts, sentence", [
    ('["a", "b"]', "keine Liste"),
    ('"Text"', "keine Liste"),
    (json.dumps({"x": "y" * (dd.FACTS_MAX_BYTES + 1)}), "zu gross"),
])
def test_facts_from_the_browser_are_an_object_of_bounded_size(world, facts, sentence):
    """Bug-Form: ``facts`` als Liste freigegeben – die Dokumentseite scheiterte danach für immer
    (``.get`` an einer Liste); ein riesiges Objekt wurde gespeichert, wie es kam."""
    from app.main import rejected_handler
    world.app.add_exception_handler(Rejected, rejected_handler)
    before = world.db.query(Document).count()
    r = world.client.post("/api/v1/erp/documents", data={
        "art": "Vertrag", "name": "Angaben", "source": "file", "facts": facts},
        files=[("files", ("v.pdf", PDF + str(random.random()).encode(), "application/pdf"))])
    assert r.status_code == 400 and sentence in r.json()["detail"], r.text
    assert r.json()["field"] == "facts"
    assert world.db.query(Document).count() == before
    ok = world.client.post("/api/v1/erp/documents", data={
        "art": "Vertrag", "name": "Angaben", "source": "file", "facts": '{"Nummer": "7"}'},
        files=[("files", ("v.pdf", PDF + str(random.random()).encode(), "application/pdf"))])
    assert ok.status_code == 201, ok.text
    oid = ok.json()["document"]["object_id"]
    assert world.client.get(f"/api/v1/erp/documents/{oid}").status_code == 200


def test_uploaded_html_is_never_served_with_scripts(world):
    doc, _ = docs.file(world.db, raw=b"<script>alert(1)</script>", filename="x.html",
                       mime="text/html", art="Notiz", name="x", source="file", refs=[],
                       actor=world.staff)
    r = world.client.get(docs.file_url(world.db, doc))
    assert r.headers.get("content-security-policy") == "sandbox"


@pytest.mark.parametrize("mime, name, way", [
    ("text/html", "x.html", "inline;"), ("image/svg+xml", "x.svg", "attachment;"), ("image/svg+xml", None, "attachment"),
    ("application/xhtml+xml", "x.xhtml", "attachment;"), ("text/xml", "x.xml", "attachment;"),
    ("application/pdf", "x.pdf", "inline;"), ("image/png", "x.png", "inline;"), ("image/png", None, None)])
def test_only_pictures_pdf_and_papers_open_in_the_browser(mime, name, way):
    """Bug-Formen: alles ging als «inline» hinaus; danach HTML gar nicht mehr – die AGB der Website und die
    Lohnabrechnung im Konto wurden heruntergeladen statt gezeigt."""
    from app.models import Attachment
    from app.services import attachments
    said = attachments.serve_headers(Attachment(mime=mime, filename=name)).get("Content-Disposition")
    assert (said or "").startswith(way or "") and bool(said) is bool(way)


def _saved_as(world, url: str) -> str:
    from urllib.parse import unquote
    r = world.client.get(url)
    assert r.status_code == 200, r.text
    return unquote(r.headers["content-disposition"].split("''", 1)[1])


@pytest.mark.parametrize("art, name, came, said", [
    ("Rechnung", "Hydro AG", "scan0001.PDF", "Rechnung Hydro AG.pdf"),
    ("Prüfbericht", "Kran 5/7: «Süd» | Öl?", "x.pdf", "Prüfbericht Kran 5-7- «Süd» - Öl.pdf"),
    ("Rechnung", "Rechnung 12", "ohne Endung", "Rechnung 12.pdf"),
    ("Notiz", "Wort " * 39, "x.pdf", "Notiz" + " Wort" * 22 + ".pdf")])
def test_a_filed_file_is_downloaded_under_its_number(world, art, name, came, said):
    """Im ERP heisst die Datei nach dem Dokument, über den Link einer Mail ebenso, ohne unsere Nummer; die Bytes bleiben.
    Bug-Formen: der Name bleibt «scan0001.pdf»; ein Schrägstrich im Namen; unsere Nummer in der Mail an die Kundschaft;
    wer nur den Schlüssel hat, erfährt oder setzt den Namen."""
    raw = PDF + str(random.random()).encode()
    doc, _ = docs.file(world.db, raw=raw, filename=came, mime="application/pdf", art=art, name=name,
                       source="scan", refs=[], actor=world.staff)
    shown = world.client.get(f"/api/v1/erp/documents/{doc.object_id}").json()
    assert _saved_as(world, shown["file_url"]) == f"{doc.object_id} {said}"
    assert world.client.get(shown["file_url"]).content == raw and shown["filename"] == came
    outside = signing.view(world.db, doc, None)
    assert "nr=" not in outside["url"] and "Rechnung" not in outside["url"] and _saved_as(world, outside["url"]) == outside["filename"] == said
    assert world.client.get(outside["url"]).content == raw
    bare = docs.file_url(world.db, doc)
    assert _saved_as(world, bare) == came
    assert _saved_as(world, f"{bare}?n=1") == came, "die Marke gibt nur die Seite einer Mail aus"
    assert _saved_as(world, f"{bare}?nr=100000001") == came, "die Nummer eines anderen Dokuments ändert nichts"


def test_part_and_field_vocabulary_is_closed():
    assert dd.PART.match("time:12") and dd.PART.match("staff:qst-in")
    assert not dd.PART.match("foo:1") and not dd.PART.match("time:")
    assert not dd.PART.match("unit:100000027-3") and not dd.PART.match("step:1"), (
        "Teile des alten Kerns (seit E1 weg)")
    assert all("." in k for k in dd.FIELDS)


# ─── Das KI-Tor und der Vorschlag ──────────────────────────────────────────────

from app.services import ai, reading  # noqa: E402
from tests.factories import new_person


class _FakeClient:
    """Eine KI, die immer dasselbe abliest – genug, um das Tor zu prüfen."""

    def __init__(self, parsed, stop="end_turn"):
        self.messages = SimpleNamespace(parse=lambda **kw: SimpleNamespace(
            parsed_output=parsed, stop_reason=stop,
            usage=SimpleNamespace(input_tokens=10, output_tokens=5)))


def _reading(**kw):
    base = dict(art="Lieferschein", name="Hydro AG LS 9", text="Bestellung AN-99", keywords_de=["pumpe"],
                keywords_en=["pump"], numbers=[], facts=[], requirement=None, values=[])
    base.update(kw)
    return reading.Read(**base)


def test_without_key_the_proposal_is_empty_but_the_sender_still_counts(world, monkeypatch):
    monkeypatch.setattr(ai, "ready", lambda: False)
    sender = _person(world.db, "user")
    p = reading.propose(world.db, raw=PDF, mime="application/pdf", actor=world.staff,
                        sender_object_id=sender.object_id)
    assert not p.read and p.art == "" and [r.object_id for r in p.refs] == [sender.object_id]


def test_the_gate_logs_every_call_and_respects_the_cap(world, monkeypatch):
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "_client", lambda *a: _FakeClient(_reading()))
    monkeypatch.setattr(ai, "spent_today", lambda db: 0.0)
    p = reading.propose(world.db, raw=PDF, mime="application/pdf", actor=world.staff)
    assert p.read and p.art == "Lieferschein" and "pump" in p.keywords
    rows = world.db.query(Log).filter(Log.event == "ai.call",
                                      Log.actor_id == world.staff.object_id).all()
    assert rows and rows[-1].actor_kind == "ai" and rows[-1].payload["task"]
    monkeypatch.setattr(ai, "spent_today", lambda db: 10_000.0)
    assert not reading.propose(world.db, raw=PDF, mime="application/pdf", actor=world.staff).read


@pytest.mark.parametrize("said, days", [("{d}", 400), ("{d}", 0), ("", None), ("unbefristet", None), ("2020-01-31", None)])
def test_the_date_a_paper_ends_is_proposed(world, monkeypatch, said, days):
    """Nur ein Tag, der noch kommt: ein vergangener wäre sofort eine Aufgabe."""
    day = clock.today() + timedelta(days=days) if days is not None else None
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "spent_today", lambda db: 0.0)
    monkeypatch.setattr(ai, "_client", lambda *a: _FakeClient(_reading(valid_until=said.format(d=day))))
    assert reading.propose(world.db, raw=PDF, mime="application/pdf", actor=world.staff).valid_until == day


def test_the_date_is_filed_with_the_document(world):
    """Bug-Form: das Datum ging beim Ablegen verloren, und niemand wurde je erinnert."""
    def post(raw, **data):
        r = world.client.post("/api/v1/erp/documents", data={"art": "Vignette", "name": "2027", "refs": "[]", **data},
                              files=[("files", ("v.pdf", raw, "application/pdf"))])
        return r.status_code, r.json()
    code, out = post(PDF + b"until", valid_until="2028-01-31")
    assert code == 201 and out["document"]["valid_until"] == "2028-01-31"
    assert post(PDF + b"until", valid_until="2029-01-31")[1]["document"]["valid_until"] == "2028-01-31", "das vorhandene behält seines"
    assert post(PDF + b"open")[1]["document"]["valid_until"] is None
    assert post(PDF + b"open", valid_until="2028-01-31")[1]["document"]["valid_until"] == "2028-01-31", "gefüllt wird, was fehlte"
    assert post(PDF + b"bad", valid_until="bald")[0] == 422


def test_a_refusal_or_broken_answer_is_no_proposal(world, monkeypatch):
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "spent_today", lambda db: 0.0)
    monkeypatch.setattr(ai, "_client", lambda *a: _FakeClient(_reading(), stop="refusal"))
    assert not reading.propose(world.db, raw=PDF, mime="application/pdf", actor=world.staff).read

    def boom(*a):
        raise RuntimeError("Netz weg")
    monkeypatch.setattr(ai, "_client", boom)
    assert not reading.propose(world.db, raw=PDF, mime="application/pdf", actor=world.staff).read


def test_our_number_on_the_sheet_points_to_the_record(world, monkeypatch):
    target = _person(world.db, "user")
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "spent_today", lambda db: 0.0)
    monkeypatch.setattr(ai, "_client", lambda *a: _FakeClient(_reading(numbers=[str(target.object_id)])))
    p = reading.propose(world.db, raw=PDF, mime="application/pdf", actor=world.staff)
    assert [r.object_id for r in p.refs] == [target.object_id] and "Nummer" in p.why


def test_the_code_decides_whether_an_amount_fits():
    req = reading.Requirement(key="k", label="Lieferantenrechnung fehlt", sentence="", fields=(
        "Gesamtbetrag",), object_id=1, part=None, field="voucher.original",
        expected={"amount": "4790.00"})
    assert reading.check(req, reading.clean({"Gesamtbetrag": "CHF 4'812.60"}))[0]
    ok, why = reading.check(req, reading.clean({"Gesamtbetrag": "CHF 6'000.00"}))
    assert not ok and "weicht ab" in why
    assert not reading.check(req, {})[0]


def test_each_read_value_takes_the_form_of_its_field():
    """B39 · B41 · UID: Datum, Betrag und MWST-Nummer kommen in der Form der Maske – was der
    Leser nicht versteht, fehlt, statt falsch vorzubelegen."""
    got = reading.clean({"Rechnungsdatum": "2026-12-03", "Gesamtbetrag": "CHF 1'234,50",
                         "MWST-Nummer": "CHE-116.281.710 MWST", "Rechnungsnummer": " RE-4471 ",
                         "Fälligkeit": "zahlbar in 30 Tagen"})
    assert got == {"billed_on": "03.12.2026", "amount": "1234.50",
                   "party_uid": "CHE-116.281.710", "reference": "RE-4471"}
    assert reading.clean({"Rechnungsdatum": "3.12.26"})["billed_on"] == "03.12.2026"
    assert reading.clean({"MWST-Nummer": "CHE-123.456.789"}) == {}   # Prüfziffer falsch
    prompt = reading._prompt([reading.Requirement(
        key="k", label="", sentence="S.", fields=("Rechnungsdatum",), object_id=1, part=None,
        field="voucher.original")], [], hint="k")
    assert "JJJJ-MM-TT" in prompt and "Anforderung 1" in prompt


def test_files_the_ai_cannot_read_need_no_call():
    assert ai.content_of(b"\x00\x01", "video/mp4") is None
    assert ai.content_of(b"<p>Hallo <b>Welt</b></p>", "text/html")["text"] == "Hallo Welt"
    assert ai.content_of(PDF, "application/pdf")["type"] == "document"


def test_a_failed_reading_names_its_reason(world, monkeypatch):
    """Ein Ausfall der KI ist nie stumm: der Entwurf sagt, warum (Schlüssel, Guthaben, Deckel)."""
    import anthropic
    import httpx
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")

    def failing(status, body):
        class Client:
            class messages:
                @staticmethod
                def parse(**kw):
                    raise anthropic.APIStatusError(body, response=httpx.Response(status, request=req), body=None)
        return lambda *a: Client()

    monkeypatch.setattr(ai, "ready", lambda: False)
    reading.propose(world.db, raw=PDF, mime="application/pdf", actor=world.staff)
    assert "Kein KI-Schlüssel" in ai.problem()
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "spent_today", lambda db: 0.0)
    monkeypatch.setattr(ai, "_client", failing(401, "invalid x-api-key"))
    assert not reading.propose(world.db, raw=PDF, mime="application/pdf", actor=world.staff).read
    assert "Schlüssel wird abgelehnt" in ai.problem()
    monkeypatch.setattr(ai, "_client", failing(400, "Your credit balance is too low"))
    reading.propose(world.db, raw=PDF, mime="application/pdf", actor=world.staff)
    assert "Guthaben" in ai.problem()
    monkeypatch.setattr(ai, "_client", lambda *a: _FakeClient(_reading()))
    assert reading.propose(world.db, raw=PDF, mime="application/pdf", actor=world.staff).read
    assert ai.problem() == ""
    monkeypatch.setattr(ai, "spent_today", lambda db: 10_000.0)
    reading.propose(world.db, raw=PDF, mime="application/pdf", actor=world.staff)
    assert "Tagesdeckel" in ai.problem()


def test_a_drawing_without_text_is_read_once(world, monkeypatch):
    """Eine Zeichnung trägt keinen Text – gelesen ist sie trotzdem: das zweite Öffnen ruft die
    KI nicht noch einmal (Fehlerform: «kein Text» hiess «noch nicht gelesen»)."""
    calls = []
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "spent_today", lambda db: 0.0)
    monkeypatch.setattr(ai, "_client", lambda *a: calls.append(1) or _FakeClient(_reading(text="")))
    doc, _ = _file(world.db, world.staff)
    oid = doc.object_id
    assert world.client.get(f"/api/v1/erp/documents/{oid}").json()["read_later"]
    r = world.client.post(f"/api/v1/erp/documents/{oid}/read")
    assert r.status_code == 200 and not r.json()["read_later"] and len(calls) == 1
    assert "pump" in (doc.keywords or "")
    world.client.post(f"/api/v1/erp/documents/{oid}/read")
    assert len(calls) == 1 and not world.client.get(f"/api/v1/erp/documents/{oid}").json()["read_later"]


def test_an_attachment_filed_from_a_mail_shows_as_its_document(world):
    """►►► Ein Anhang, der aus der Mail als Dokument freigegeben wurde, steht an der Mail als
    das Dokument (Nummer, «Art · Name») – nicht mehr als loser Anhang. Bug-Form (Inhaber
    28.11.2026): die Fahrzeugausweise sahen nach dem Ablegen gleich aus wie vorher;
    man sah nicht, was schon erledigt war. ◄◄◄"""
    from app.models import Message
    from app.services import communication as comm
    db = world.db
    msg = Message(sender_object_id=world.staff.object_id, channel="c1", subject="FZ Ausweis",
                  body="Gruss Hans", attachments=[{"name": "40 HS Trans.pdf"}, {"name": "40 TG.pdf"}])
    db.add(msg)
    db.flush()
    r = world.client.post("/api/v1/erp/documents", data={
        "art": "Fahrzeugausweis", "name": "Sachentransportanhänger", "source": "mail", "refs": "[]",
        "origin": json.dumps({"message": msg.id, "index": 0})},
        files=[("files", ("40 HS Trans.png", _png(), "image/png"))])
    assert r.status_code == 201, r.text
    oid = r.json()["document"]["object_id"]
    (out,) = comm.load(db, [msg.id])
    first, second = out.attachments
    assert (first.document_object_id, first.document_name) == (oid, "Fahrzeugausweis | Sachentransportanhänger")
    assert second.document_object_id is None, "nur der Anhang, aus dem es kam"
    with pytest.raises(Rejected) as e:          # ein Anhang, den es nicht gibt, merkt sich nichts
        world.client.post("/api/v1/erp/documents", data={
            "art": "X", "name": "Y", "source": "mail", "refs": "[]",
            "origin": json.dumps({"message": msg.id, "index": 7})},
            files=[("files", ("z.png", _png((9, 9, 9)), "image/png"))])
    assert e.value.status == 400 and "Anhang" in e.value.detail


def test_an_attachment_of_a_personal_mail_keeps_its_lock(world):
    """Aus einer persönlichen Mail abgelegt, ist das Dokument abgeschlossen für ihre Personen – ausser jemand sagt
    ausdrücklich «für alle» (``null``)."""
    from app.models import Document, Message
    db, me = world.db, world.staff.object_id
    msg = Message(sender_object_id=me, channel=f"u{me}", subject="Lohnausweis", body="", personal=[me],
                  attachments=[{"name": "a.pdf"}, {"name": "b.pdf"}])
    db.add(msg)
    db.flush()
    for index, (said, lock) in enumerate(((None, [me]), ("null", None))):
        data = {"art": "Brief", "name": f"Persönlich {index}", "source": "mail", "refs": "[]",
                "origin": json.dumps({"message": msg.id, "index": index})}
        r = world.client.post("/api/v1/erp/documents", data=data | ({"viewers": said} if said else {}),
                              files=[("files", ("a.png", _png((index, 40, 90)), "image/png"))])
        assert r.status_code == 201, r.text
        doc = db.query(Document).filter(Document.object_id == r.json()["document"]["object_id"]).one()
        assert doc.viewers == lock


def test_a_chosen_document_brings_its_values_like_a_new_one(world, monkeypatch):
    """B44: wer eine schon freigegebene Rechnung ins Feld wählt, bekommt dieselben Werte wie aus
    dem Entwurf – und den Satz, wenn der Betrag nicht passt. Ohne offene Anforderung kein Lesen."""
    doc, _ = _file(world.db, world.staff)
    req = reading.Requirement(key="voucher.original:7", label="Lieferantenrechnung fehlt",
                              sentence="Die Rechnung", fields=("Rechnungsnummer", "Gesamtbetrag"),
                              object_id=world.staff.object_id, part="step:7",
                              field="voucher.original", expected={"amount": "100.00"})
    monkeypatch.setattr(reading, "open_for", lambda db, actor: [req])
    calls = []
    read = _reading(requirement=1, values=[reading.Fact(label="Rechnungsnummer", value="RE-1"),
                                           reading.Fact(label="Gesamtbetrag", value="250.00")])
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "spent_today", lambda db: 0.0)
    monkeypatch.setattr(ai, "_client", lambda *a: calls.append(1) or _FakeClient(read))
    values, why = reading.values_for(world.db, doc, field="voucher.original", part="step:7",
                                     actor=world.staff)
    assert values == {"reference": "RE-1", "amount": "250.00"} and "weicht ab" in why
    assert reading.values_for(world.db, doc, field="voucher.export", part="step:7",
                              actor=world.staff) == ({}, "")
    assert len(calls) == 1


def test_reading_filing_and_the_plus_share_one_size_limit(monkeypatch):
    """Eine Datei, die nicht freigegeben werden kann, wird auch nicht gelesen (27-MB-Scan, 06.12.2026):
    ``one_file`` – der eine Eingang für Lesen, Freigeben und das «+» – weist mit demselben Satz ab
    wie ``store_raw``."""
    import pytest
    from app.domain.errors import TooLarge
    from app.services import attachments, documents as docs
    monkeypatch.setattr(attachments, "MAX_FILE_BYTES", 10)
    assert docs.one_file([(b"x" * 10, "application/pdf", "a.pdf")])[0] == b"x" * 10
    with pytest.raises(TooLarge) as big:
        docs.one_file([(b"x" * 11, "application/pdf", "a.pdf")])
    assert big.value.field == "files"
    assert big.value.detail == attachments.size_problem(b"x" * 11)


def test_every_page_of_a_scan_is_read_and_the_ai_reads_any_page(world, monkeypatch):
    """Befund 06.12.2026 (100000147, 15 Seiten): beim Einlesen blieb nur Seite 1. (a) Der Takt
    schreibt jede Seite ab, je Seite mit Marke; (b) was nicht kam (Deckel), bleibt «noch nicht
    gelesen» und wird nachgeholt – nie still weg; (c) die Route gibt jede Seite, auch eine, die
    noch fehlt; eine Seite, die es nicht gibt, ist 400 mit Feld."""
    import time
    from contextlib import contextmanager
    from app.services import ai, pages
    db, staff = world.db, world.staff
    scan = scan_pdf.build([_png(c) for c in ("red", "green", "blue")])
    scan += f"%{random.random()}".encode()
    doc, _ = docs.file(db, raw=scan, filename="cv.pdf", mime="application/pdf", art="Lebenslauf",
                       name="Muster", source="file", refs=[], actor=staff,
                       text="Lebenslauf Lea Muster")
    calls = []

    def fake(db, *, task, content, **kw):
        calls.append(content[1]["text"])
        n = content[1]["text"].split()[1]
        return None if n == "3" and len(calls) <= 3 else f"Zeugnis Seite {n}"
    monkeypatch.setattr(ai, "converse", fake)
    monkeypatch.setattr(ai, "available", lambda db: True)
    monkeypatch.setattr(pages, "_own", contextmanager(lambda: (yield db)))
    pages.catch_up(db, time.monotonic() + 30, limit=10_000)
    db.refresh(doc)
    got = pages.split(doc.text)
    assert got[1] == ("", "Zeugnis Seite 1") and got[2] == ("", "Zeugnis Seite 2"), "(a)"
    assert got[3][0] == pages.MISSING, "(b)"
    r = world.client.get(f"/api/v1/erp/documents/{doc.object_id}/pages/3")
    assert r.status_code == 200 and r.json() == {"page": 3, "pages": 3, "note": "",
                                                 "text": "Zeugnis Seite 3"}, "(c)"
    pages.catch_up(db, time.monotonic() + 30, limit=10_000)
    db.refresh(doc)
    assert pages.split(doc.text)[3] == ("", "Zeugnis Seite 3"), "(b) nachgeholt"
    n = len(calls)
    pages.catch_up(db, time.monotonic() + 30, limit=10_000)
    assert len(calls) == n, "fertig ist fertig"
    with pytest.raises(Rejected) as bad:
        pages.page_text(db, doc, 4)
    assert bad.value.status == 400 and bad.value.field == "page"


def test_the_ai_reads_a_missing_page_through_its_door(world, monkeypatch):
    """Befund 06.12.2026 (100000148): über «abrufen» kam für jede fehlende Seite nur «noch nicht
    gelesen» – die KI liest im Probelauf, und dort geht nichts nach aussen. Eine fehlende Seite
    wird jetzt gelesen, gespeichert (einmal bezahlt) und zurückgegeben; geht es nicht, sagt der
    Vermerk warum."""
    from contextlib import contextmanager
    from app.core import outside
    from app.services import ai, pages
    db, staff = world.db, world.staff
    scan = scan_pdf.build([_png(c) for c in ("red", "green")]) + f"%{random.random()}".encode()
    doc, _ = docs.file(db, raw=scan, filename="cv.pdf", mime="application/pdf", art="Lebenslauf",
                       name="Muster", source="file", refs=[], actor=staff, text="Lebenslauf")

    def fake(db, *, task, content, **kw):
        try:
            outside.now("die KI")                  # wie ai._client
        except outside.NeedsHand:
            return None                            # wie ai.converse: nie eine Ausnahme
        return f"Zeugnis {content[1]['text']}"

    @contextmanager
    def same():
        yield db
    monkeypatch.setattr(ai, "converse", fake)
    monkeypatch.setattr(ai, "available", lambda db: True)
    monkeypatch.setattr(pages, "_own", same)
    with outside.probe():
        of, note, text = pages.page_text(db, doc, 2)
    assert (of, note, text) == (2, "", "Zeugnis Seite 2 von 2."), note
    assert pages.split(doc.text)[2] == ("", "Zeugnis Seite 2 von 2."), "gespeichert"
    monkeypatch.setattr(ai, "converse", lambda *a, **k: None)
    monkeypatch.setattr(ai, "problem", lambda: "Der Tagesdeckel der KI ist erreicht – morgen wieder.")
    _, note, text = pages.page_text(db, doc, 1)
    assert text == "" and "Tagesdeckel" in note and "Takt" in note
