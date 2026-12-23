"""►►► **«Fehlen darf etwas, falsch sein nichts.»** ◄◄◄ (Inhaber 23.12.2026)

Ein Vorschlag, den die Person nicht erledigen kann, entsteht gar nicht erst – die KI korrigiert ihn sofort. Jeder Test trägt
seine Bug-Form: so blieb vorher einer hängen."""

import json
import uuid

import pytest

from app.models import Document, UserProfile
from app.services import ai, ai_tools, attachments, documents, handgriff, proposal_view, talk
from tests.test_assistant import house  # noqa: F401 – die Fixture
from tests.test_datei_lesen import SHEET, _xlsx

DOCS, RECORDS = "/api/v1/erp/documents", "/api/v1/erp/records"
GONE = 999_999_998


def _file(db, name="Meldung.xlsx") -> str:
    raw = _xlsx(SHEET, extra=uuid.uuid4().hex)
    att = attachments.store_raw(db, raw, name, "application/octet-stream")
    db.commit()             # der Probelauf liest in eigener Sitzung
    return att.token


def _prepare(db, person, path, body, **more):
    return handgriff.prepare(db, person, method="POST", path=path, body=body, line="Probe", home=person.object_id, **more)


def _card(db, hid, person):
    return proposal_view.view(db, [handgriff.get(db, hid)], person)[0]


def test_a_document_is_tried_like_everything_else(db, house):  # noqa: F811
    """Bug-Form: eine Handlung mit Datei wurde nie geprüft – jeder Wert galt als gut."""
    _boss, staff, firm = house
    key, before = _file(db), db.query(Document).count()
    good = {"file": key, "art": "Formular", "name": "Meldung", "refs": [{"object_id": firm.object_id}]}
    hid, out = _prepare(db, staff, DOCS, good)
    assert hid and out.ok, out.detail
    db.expire_all()
    assert db.query(Document).count() == before, "der Probelauf legt nichts an"
    card = _card(db, hid, staff)
    assert card.object_id == firm.object_id, "er steht am Datensatz, an dem das Dokument hängen soll"
    assert next(v.after for v in card.values if v.field == "file") == "Meldung.xlsx" and not card.missing


@pytest.mark.parametrize("wrong,said", [
    ({"file": "gibt-es-nicht"}, "gibt es nicht"), ({"refs": [{"object_id": GONE}]}, str(GONE)),
    ({"refs": json.dumps([{"object_id": GONE}])}, str(GONE)), ({"viewers": "nur ich"}, "viewers"),
    ({"facts": "abc"}, "facts"), ({"target": {"object_id": 1, "field": "quatsch"}}, "quatsch")])
def test_a_wrong_file_or_record_never_becomes_one(db, house, wrong, said):  # noqa: F811
    _boss, staff, _firm = house
    hid, out = _prepare(db, staff, DOCS, {"file": _file(db), "art": "Formular", "name": "M", **wrong})
    assert hid is None and out.wrong and said in out.detail, out


def test_what_is_missing_stays_one_and_says_it_in_words(db, house):  # noqa: F811
    """Bug-Form: «art: fehlt.» – oder gar nichts."""
    _boss, staff, _firm = house
    hid, out = _prepare(db, staff, DOCS, {"file": _file(db)})
    assert hid and handgriff.incomplete(out)
    assert _card(db, hid, staff).missing == "Art, Name"
    hid, _ = _prepare(db, staff, RECORDS, {"first_name": "Pia", "last_name": "Muster"})
    assert _card(db, hid, staff).missing == "E-Mail"


def test_a_file_that_is_already_a_document_never_hangs(db, house):  # noqa: F811
    _boss, staff, _firm = house
    key = _file(db)
    raw = attachments.bytes_of(attachments.get_by_token(db, key))
    doc, _ = documents.file(db, raw=raw, filename="a.xlsx", mime="", art="Formular", name="Schon da", source="file",
                            refs=[], actor=staff)
    db.commit()
    hid, out = _prepare(db, staff, DOCS, {"file": key, "art": "Formular", "name": "Nochmals"})
    assert hid is None and out.status == 409 and str(doc.object_id) in out.detail and "/refs" in out.detail


def test_a_wrong_value_is_the_ais_to_correct(db, house):  # noqa: F811
    """Bug-Form: «kein» als E-Mail wurde «unvollständig», die Person sollte es richten; eine Firma, die es nicht gibt,
    stellte den Vorschlag an eine Nummer, die niemand öffnen kann."""
    _boss, staff, _firm = house
    who = {"first_name": "Pia", "last_name": "Muster", "email": f"{uuid.uuid4().hex[:8]}@example.test"}
    for bad in ({"email": "kein"}, {"company_object_id": GONE}, {"company_object_id": staff.object_id}):
        hid, out = _prepare(db, staff, RECORDS, {**who, **bad})
        assert hid is None and out.wrong, (bad, out)
    tools = {t.name: t for t in ai_tools.erp_tools(db, staff, home=staff.object_id, source=("mcp", 1))}
    with pytest.raises(ai.ToolFailed, match="Ein Wert ist falsch.*Korrigiere"):
        tools["vorbereiten"].run({"handlung": f"POST {RECORDS}", "pfad": RECORDS, "zeile": "x",
                                  "werte_json": json.dumps({**who, "email": "kein"})})
    assert handgriff.target_of(db, "/x", {"party": GONE}, staff.object_id) == staff.object_id


def test_the_same_twice_is_one(db, house):  # noqa: F811
    """Bug-Form: die Antwort kam nicht an, die KI bereitete noch einmal vor – zwei Karten, zwei Notizen."""
    boss, staff, firm = house
    note = {"channel": "note", "body": "Schlüssel beim Nachbarn", "about": [firm.object_id]}
    path = "/api/v1/erp/messages"
    first, _ = _prepare(db, staff, path, note, mcp=1)
    assert _prepare(db, staff, path, note, mcp=2)[0] == first
    assert _prepare(db, staff, path, {**note, "body": "Anders"}, mcp=1)[0] != first
    assert _prepare(db, boss, path, note, mcp=1)[0] != first, "jede Person hat ihren eigenen"
    handgriff.drop(db, staff, first)
    assert _prepare(db, staff, path, note, mcp=1)[0] != first, "weggelegt ist weg – neu ist neu"


def test_a_stale_twin_is_renewed(db, house):  # noqa: F811
    """Bug-Form: wer denselben Vorschlag nach einer Änderung noch einmal bekam, bekam den veralteten – «Übernehmen» wies ihn
    ewig ab."""
    boss, _staff, _firm = house
    path = f"/api/v1/erp/records/{boss.object_id}"

    def again():
        return handgriff.prepare(db, boss, method="PATCH", path=path, body={"phone": "+41 44 000 00 09"}, line="Telefon",
                                 home=boss.object_id, mcp=1)
    first, out = again()
    assert first, out.detail
    seen = handgriff.get(db, first).payload["seen"]
    db.query(UserProfile).filter_by(id=boss.id).one().phone = "+41 44 000 00 01"
    db.commit()             # der Probelauf liest in eigener Sitzung
    assert again()[0] == first and handgriff.get(db, first).payload["seen"] != seen
    before = handgriff.get(db, first).payload
    assert again()[0] == first and handgriff.get(db, first).payload == before


def test_a_dead_file_in_the_talk_is_a_sentence(db, house):  # noqa: F811
    _boss, staff, _firm = house
    bad = attachments.store_raw(db, b"%PDF-1.4 kaputt", "geheim.pdf", "application/pdf")
    good = attachments.store_raw(db, _xlsx(SHEET), "liste.xlsx", "application/octet-stream")
    from app.schemas.assistant import FileRef
    tid = talk.say(db, staff, "Was ist das?", files=[
        FileRef(token=a.token, name=a.filename, mime=a.mime) for a in (bad, good)])
    blocks = talk._transcript(db, tid, staff, staff)
    said = "\n".join(b.get("text", "") for b in blocks)
    assert {b["type"] for b in blocks} == {"text"} and "Passwort" in said and "Kranhaken" in said


def test_search_reads_across_name_art_and_file_name(db, house):  # noqa: F811
    """Bug-Form: «Meldung 2026» fand «Meldung | Kanton TG 2026» nicht, den Dateinamen fand man nie."""
    _boss, staff, _firm = house
    word = uuid.uuid4().hex[:10]
    doc, _ = documents.file(db, raw=_xlsx(SHEET, extra=word), filename=f"GmbH_Sammel{word}_V1.xlsx", mime="", art="Meldung",
                            name=f"Kanton TG {word}", source="file", refs=[], actor=staff)
    for q in (f"Meldung {word}", f"sammel{word}", f"v1 {word} kanton"):
        assert [d.object_id for d in documents.search(db, staff, q)] == [doc.object_id], q
