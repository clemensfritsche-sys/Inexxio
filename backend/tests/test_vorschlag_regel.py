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
    assert _card(db, hid, staff).missing == "Ohne E-Mail braucht es ein Telefon oder eine Anschrift."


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


SAID = "Rolle und Kontonummer ändert ein Mensch direkt am Datensatz."
IBAN = "CH9300762011623852957"


def test_role_and_account_of_an_existing_record_are_changed_by_a_person_only(db, house):  # noqa: F811
    """Bug-Formen: (a) ein Vorschlag ändert Rolle, IBAN oder Lohnkonto eines bestehenden Datensatzes; (b) verschachtelt oder
    als JSON-Text kommt er durch; (c) ein gemeldetes Lohnkonto wird per Vorschlag bestätigt; (d) ein schon offener Vorschlag
    lässt sich noch übernehmen; (e) auch beim Anlegen ginge es nicht mehr."""
    from datetime import date

    from app.models import CompanySettings, StaffFact
    from app.services import log
    boss, staff, firm = house
    person = f"{RECORDS}/{staff.object_id}"
    fact = StaffFact(person_object_id=staff.object_id, kind="iban", valid_from=date(2026, 1, 1), value={"iban": IBAN})
    sex = StaffFact(person_object_id=staff.object_id, kind="sex", valid_from=date(2026, 1, 1), value={"sex": "f"})
    db.add_all([fact, sex])
    db.commit()
    own = f"/api/v1/admin/companies/{firm.object_id}"
    for method, path, body in (
            ("PATCH", person, {"role": "admin"}),
            ("PATCH", person, {"phone": "+41 44 000 00 09", "role": "employee"}),
            ("PATCH", own, {"iban": IBAN}),
            ("POST", f"/api/v1/erp/companies/{firm.object_id}/bank/accounts", {"iban": IBAN}),
            ("POST", f"{person}/staff-facts", {"kind": "iban", "value": {"iban": IBAN}, "valid_from": "2026-01-01"}),
            ("POST", f"{person}/staff-facts/{fact.id}/confirm", {})):
        hid, out = handgriff.prepare(db, boss, method=method, path=path, body=body, line="x", home=staff.object_id, mcp=1)
        assert hid is None and out.detail == SAID, (path, out.detail)
    op = handgriff.operation_for("PATCH", person)
    assert handgriff.by_person(db, op, person, {"x": [{"iban": IBAN}]}) == "iban", "(b)"
    assert handgriff.by_person(db, op, person, {"x": '{"role": "admin"}'}) == "role", "(b)"
    assert handgriff.by_person(db, op, person, {"phone": "1"}) is None
    # (f) 30.12.2026: die Rolle einer Datei (Zeichnung an der Fassung) galt als Rolle einer Person – die einer Person bleibt zu
    files = lambda *f: {"content": {"files": list(f)}}  # noqa: E731
    for role in ("drawing", "cut", "other"):
        assert handgriff.by_person(db, op, person, files({"doc": 100000423, "role": role, "note": "x"})) is None, "(f)"
    for smuggled in ({"doc": 1, "role": "admin"}, {"role": "drawing"}, {"doc": 1, "role": ["admin"]}):
        assert handgriff.by_person(db, op, person, files(smuggled)) == "role", "(f)"
    assert handgriff.by_person(db, op, person, files({"doc": 1, "role": "cut", "iban": IBAN})) == "iban", "(f)"
    confirm = handgriff.operation_for("POST", f"{person}/staff-facts/{sex.id}/confirm")
    assert handgriff.by_person(db, confirm, f"{person}/staff-facts/{sex.id}/confirm", {}) is None

    old = log.event(db, "handgriff", staff.object_id, {"method": "PATCH", "path": person, "body": {"role": "admin"},
                                                       "line": "Rolle", "mcp": 1, "seen": {"role": "employee"}},
                    actor=boss.object_id, kind="person")
    db.commit()
    _h, out = handgriff.run(db, boss, old, handgriff.get(db, old).rev)
    assert not out.ok and out.detail == SAID, f"(d) {out.detail}"
    db.expire_all()
    assert db.query(UserProfile.role).filter_by(id=staff.id).scalar() == "employee"
    assert db.query(CompanySettings.iban).filter_by(id=firm.id).scalar() != IBAN

    mail = f"neu{uuid.uuid4().hex[:8]}@example.ch"
    hid, out = _prepare(db, boss, RECORDS, {"first_name": "Neu", "last_name": "Person", "email": mail, "role": "employee"})
    assert hid, f"(e) {out.detail}"
