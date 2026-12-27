"""►►► **Der Assistent: Gespräch und Handgriff** (Projektakte, Phase 5 §7). ◄◄◄

Die KI wird nachgebildet (``_Script`` wie in ``tests/test_ai_core.py``) – nie ein echter Aufruf.
Ein Handgriff läuft in eigener Sitzung durch die echte Route; darum sind Personen und Firmen hier
**festgeschrieben**, das Gespräch selbst bleibt in der zurückrollbaren Sitzung.

Bug-Formen, gegen die diese Wächter stehen:
(a) die KI führt aus, ohne dass jemand es sagt; (b) ein Handgriff läuft zweimal;
(c) er überschreibt, was sich seit der Vorbereitung änderte; (d) er kann mehr als die Person;
(e) ein Gespräch ist für andere sichtbar; (f) was aufeinander aufbaut, bekommt die Nummer nicht;
(g) fällt die KI aus, ist die Eingabe weg; (h) ein Handgriff aus einer Mail zählt nirgends;
(i) das Angeheftete fragt die KI bei jedem Öffnen.
"""

import json
import random
from contextlib import nullcontext

import pytest
from app.domain.errors import NotFound, Rejected
from fastapi.testclient import TestClient

from app.core.actor import act
from app.core.auth import ACTING, get_current_user
from app.core.database import AMBIENT, get_db
from app.main import app
from app.models import Log, Message, UserProfile
from app.services import ai, handgriff, log as logsvc, proposal_view, talk, tasks
from tests import factories
from tests.runner import session
from tests.test_ai_core import _Block, _Script, _answer, _ready


# ─── Hilfen ────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def house():
    """Admin, Mitarbeiterin, eine Firma – festgeschrieben (ein Handgriff läuft in eigener
    Sitzung und muss sie sehen)."""
    s = session()
    boss = factories.new_person(s, "admin")
    staff = factories.new_person(s, "employee")
    firm = factories.new_firm(s)
    s.commit()
    yield boss, staff, firm
    s.close()


class _Api:
    """Die echten Routen auf der Testsitzung; wer handelt, setzt die Anmeldung."""

    def __init__(self, db):
        self.db, self.user = db, None
        db.commit = db.flush        # Hintergrundarbeit (Aufnahmen) speichert je Einheit – hier nicht
        app.dependency_overrides[get_db] = self._session
        app.dependency_overrides[get_current_user] = self._who
        talk.OWN_SESSION = lambda: nullcontext(db)     # die Antwort sieht die Testsitzung
        self.client = TestClient(app)

    def _session(self):
        """Die Testsitzung – ausser in einem Handgriff: der läuft in seiner eigenen Sitzung
        (``AMBIENT``), wie im Betrieb."""
        yield AMBIENT.get() or self.db

    def _who(self):
        acting = ACTING.get()
        if acting is not None:                  # ein Handgriff: die Person, für die er läuft
            return acting
        act(self.db, "person", self.user.object_id, "ui")
        return self.db.query(UserProfile).filter(UserProfile.id == self.user.id).one()

    def as_(self, user):
        self.user = user
        return self.client


@pytest.fixture
def api(db):
    a = _Api(db)
    yield a
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_current_user, None)
    talk.OWN_SESSION = talk._own_session


def _tool(name, i, **kw):
    return _Block(type="tool_use", id=f"t{i}", name=name, input=kw)


def _prepare(i, key, path, body, line):
    return _tool("vorbereiten", i, handlung=key, pfad=path, werte_json=json.dumps(body),
                 zeile=line)


def _turns(*calls, say="Erledigt."):
    """Eine KI, die je Zug ein Werkzeug ruft und dann antwortet."""
    steps = [_answer(stop="tool_use", content=[c]) for c in calls]
    return _Script(*steps, _answer(content=[_Block(type="text", text=say)]))


def _note(about, body="Kran 3 quietscht"):
    return {"channel": "note", "about": [about], "subject": "Kran 3", "body": body}


def _lines(r):
    """Der Stream: je Zeile ein JSON (Leerzeilen sind Lebenszeichen)."""
    assert r.status_code == 200, r.text
    return [json.loads(x) for x in r.text.splitlines() if x.strip()]


def _say(api, who, text, **kw):
    """Sagen – und das Gespräch, wie es am Ende des Streams steht."""
    lines = _lines(api.as_(who).post("/api/v1/erp/assistant/talks", json={"text": text, **kw}))
    assert "talk" in lines[-1], lines
    return lines[-1]["talk"]


# ─── Gespräch und Handgriff ────────────────────────────────────────────────────────────

def test_the_ai_prepares_and_only_the_person_executes(db, api, house, monkeypatch):
    """(a) Die KI bereitet vor – geschrieben ist danach nichts; erst «Ausführen» legt die Notiz
    ab. (b) Ein zweites Ausführen ist 409."""
    _boss, staff, firm = house
    body = f"Kran 3 quietscht ({random.randint(1, 10**9)})"
    _ready(monkeypatch, _turns(_prepare(1, "POST /api/v1/erp/messages", "/api/v1/erp/messages",
                                        _note(firm.object_id, body), f"Notiz an {firm.object_id}")))
    t = _say(api, staff, "Bei Muster quietscht Kran 3.", hint_object_id=firm.object_id)
    (h,) = t["handgriffe"]
    assert h["state"] == "open" and h["object_id"] == firm.object_id and t["open"]
    assert t["messages"][-1]["by"] == "ai"
    assert db.query(Message).filter(Message.body == body).count() == 0, "(a)"
    r = api.as_(staff).post(f"/api/v1/erp/assistant/handgriffe/{h['id']}/run", json={"rev": 0})
    assert r.status_code == 200, r.text
    db.expire_all()
    assert db.query(Message).filter(Message.id == r.json()["data"]["id"]).one().channel == "note"
    again = api.as_(staff).post(f"/api/v1/erp/assistant/handgriffe/{h['id']}/run", json={"rev": 0})
    assert again.status_code == 409, "(b)"
    assert talk.view(db, t["id"]).open is False


def test_a_change_shows_old_and_new_as_it_is_now(db, api, house, monkeypatch):
    """(c) Telefon alt → neu vorbereitet: der Vorschlag zeigt am Datensatz, was er ändert – «alt»
    aus derselben Route, **wie es jetzt ist**. Ändert jemand dazwischen, zeigt er den neuen Stand,
    und «Übernehmen» weist ab – was jemand inzwischen eintrug, überschreibt kein alter Vorschlag still."""
    boss, staff, _firm = house
    path = f"/api/v1/erp/records/{staff.object_id}"
    _ready(monkeypatch, _turns(_prepare(1, "PATCH /api/v1/erp/records/{object_id}", path,
                                        {"phone": "+41 52 111 11 11"}, "Telefon neu")))
    (h,) = _say(api, boss, "Neue Nummer.", hint_object_id=staff.object_id)["handgriffe"]
    (change,) = h["values"]
    assert (change["field"], change["word"], change["after"]) == ("phone", "Telefon", "+41 52 111 11 11")
    assert h["opens"] == "take" and change["known"]
    other = session()
    p = other.query(UserProfile).filter(UserProfile.id == staff.id).one()
    act(other, "person", boss.object_id, "ui")
    p.phone = "+41 52 999 99 99"
    other.commit()
    other.close()
    (seen,) = api.as_(boss).get(f"/api/v1/erp/assistant/handgriffe/{h['id']}").json()["values"]
    assert seen["before"] == "+41 52 999 99 99", "(c) wie es jetzt ist"
    r = api.as_(boss).post(f"/api/v1/erp/assistant/handgriffe/{h['id']}/run", json={"rev": 0})
    assert r.status_code == 409 and r.json()["code"] == "stale" and r.json()["field"] == "phone" and "Telefon" in r.json()["detail"], r.text
    db.expire_all()
    assert "999 99 99" in db.query(UserProfile).filter(UserProfile.id == staff.id).one().phone, "überschrieben"
    # neu vorbereitet (er sah den heutigen Stand): dann geht es
    _ready(monkeypatch, _turns(_prepare(2, "PATCH /api/v1/erp/records/{object_id}", path,
                                        {"phone": "+41 52 111 11 11"}, "Telefon neu")))
    again = _say(api, boss, "Doch.", hint_object_id=staff.object_id)["handgriffe"][-1]
    r = api.as_(boss).post(f"/api/v1/erp/assistant/handgriffe/{again['id']}/run", json={"rev": 0})
    assert r.status_code == 200, r.text
    db.expire_all()
    assert "111 11 11" in db.query(UserProfile).filter(UserProfile.id == staff.id).one().phone


def test_the_ai_cannot_prepare_what_the_person_may_not_do(db, api, house, monkeypatch):
    """(d) Eine Mitarbeiterin – die Änderung einer Person darf nur ein Admin: der Probelauf weist
    ab, es entsteht kein Handgriff, und die KI erfährt den Grund."""
    boss, staff, _firm = house
    script = _turns(_prepare(1, "PATCH /api/v1/erp/records/{object_id}",
                             f"/api/v1/erp/records/{boss.object_id}", {"phone": "1"}, "x"))
    _ready(monkeypatch, script)
    t = _say(api, staff, "Ändere die Nummer vom Chef.")
    assert t["handgriffe"] == []
    result = script.seen[1]["messages"][-1]["content"][0]["content"]
    assert result.startswith("Geht nicht (403)"), "(d)"


def test_a_conversation_is_private(db, api, house, monkeypatch):
    """(e) Ein Gespräch und seine Handgriffe sieht nur, wer es führt (und der Admin)."""
    boss, staff, firm = house
    other = factories.new_person(db, "employee")
    _ready(monkeypatch, _turns(_prepare(1, "POST /api/v1/erp/messages", "/api/v1/erp/messages",
                                        _note(firm.object_id), "Notiz")))
    t = _say(api, staff, "Privat.")
    hid = t["handgriffe"][0]["id"]
    assert api.as_(other).get(f"/api/v1/erp/assistant/talks/{t['id']}").status_code == 404
    assert api.as_(other).post(f"/api/v1/erp/assistant/handgriffe/{hid}/drop").status_code == 404
    assert api.as_(boss).get(f"/api/v1/erp/assistant/talks/{t['id']}").status_code == 200
    assert handgriff.open_at(db, firm.object_id, other) == []
    assert [h.id for h in handgriff.open_at(db, firm.object_id, staff)] == [hid]


def test_without_the_ai_the_words_stay_and_the_tick_answers_later(db, api, house, monkeypatch):
    """(g) KI aus: die Nachricht steht, das Gespräch wartet und sagt warum; der Takt antwortet
    nach."""
    _boss, staff, _firm = house
    monkeypatch.setattr(ai, "ready", lambda: False)
    t = _say(api, staff, "Wichtig: Lieferung kommt Dienstag.")
    assert t["waiting"] and t["problem"] and t["messages"][0]["text"].startswith("Wichtig")
    assert t["id"] in talk.open_ids(db, staff)
    _ready(monkeypatch, _turns(say="Notiert."))
    monkeypatch.setattr(talk, "_WAITING", talk.text(
        "SELECT :t AS id WHERE :days > 0 AND :tries > 0 AND :n > 0").bindparams(t=t["id"]))
    import time
    assert talk.catch_up(db, time.monotonic() + 30) == 1
    assert talk.view(db, t["id"]).messages[-1].text == "Notiert."


def test_drop_and_the_conversation_closes(db, api, house, monkeypatch):
    _boss, staff, firm = house
    _ready(monkeypatch, _turns(_prepare(1, "POST /api/v1/erp/messages", "/api/v1/erp/messages",
                                        _note(firm.object_id), "Notiz")))
    t = _say(api, staff, "Notiere.")
    hid = t["handgriffe"][0]["id"]
    assert api.as_(staff).post(f"/api/v1/erp/assistant/handgriffe/{hid}/drop").status_code == 200
    assert t["id"] not in talk.open_ids(db, staff)
    mine = {m["id"]: m["open"] for m in api.as_(staff).get("/api/v1/erp/assistant/talks").json()}
    assert mine.get(t["id"]) is False, "zählt nicht mehr, bleibt aber erreichbar (die KI fragte vielleicht zurück)"
    assert api.as_(staff).post(f"/api/v1/erp/assistant/handgriffe/{hid}/run", json={"rev": 0}).status_code == 409



def test_a_document_is_made_in_its_draft(db, house):
    """Ein Dokument ohne Datei ist unvollständig, die Person wählt sie im Entwurf; «im Entwurf erledigt» schliesst
    ihn, und er nennt, was entstand."""
    boss, _staff, firm = house
    hid, out = handgriff.prepare(db, boss, method="POST", path="/api/v1/erp/documents",
                                 body={"art": "Lieferschein", "name": "LS 1"}, line="Dokument",
                                 home=firm.object_id, mcp=1)
    assert hid and handgriff.incomplete(out)
    assert proposal_view.view(db, [handgriff.get(db, hid)], boss)[0].missing == "Datei"
    done = handgriff.settle(db, boss, hid, 100000123)
    assert done.done is not None and done.done["result"] == 100000123
    with pytest.raises(Rejected):
        handgriff.settle(db, boss, hid, None)


def test_a_composed_paper_is_made_in_its_draft_not_taken_over(db, house):
    """Befund 06.12.2026: ein Arbeitsvertrag aus Claude (Verfassen, fertiger Text) wurde
    «übernommen» – die Route speichert nichts, es entstand nichts, niemand sagte es. Ein fertiges
    Papier wird ohne KI geprobt (ohne Gespräch nur gesetzt), «Übernehmen» weist mit «Entwurf
    öffnen» ab, «im Entwurf erledigt» schliesst ihn."""
    boss, _staff, firm = house
    paper = {"art": "Vertrag", "name": "Arbeitsvertrag Muster", "title": "Arbeitsvertrag",
             "intro": ["Zwischen der Firma und Hans Muster."],
             "sections": [{"title": "1. Beginn", "paragraphs": ["Ab 1. Januar 2027."]}]}
    assert handgriff.operation("POST /api/v1/erp/documents/compose").in_draft
    hid, out = handgriff.prepare(db, boss, method="POST", path="/api/v1/erp/documents/compose",
                                 body={"current": paper}, line="Arbeitsvertrag verfassen",
                                 home=firm.object_id, mcp=1)
    assert hid and out.ok and "Ab 1. Januar 2027." in out.data["html"], out.detail
    with pytest.raises(Rejected) as no:
        handgriff.run(db, boss, hid)
    assert no.value.code == "in_draft" and "öffnen" in no.value.detail
    assert handgriff.settle(db, boss, hid, 100000124).done["result"] == 100000124
    _, bad = handgriff.prepare(db, boss, method="POST", path="/api/v1/erp/documents/compose",
                               body={}, line="leer", home=firm.object_id, mcp=1)
    assert bad.status in (400, 422) and "current" in (bad.detail or "")


def test_the_document_route_says_what_a_proposal_carries():
    """Die KI liest die Felder einer Handlung mit Datei wie jede andere (die Form) – und dort, dass
    ein Vorschlag den Schlüssel der Datei in `file` trägt und eine Referenz fehlen darf."""
    op = handgriff.operation("POST /api/v1/erp/documents")
    props = op.schema["properties"]
    assert "Schlüssel der Datei" in props["file"]["description"] and "files" not in props
    assert "wählt ihn im Entwurf" in props["refs"]["description"]
    assert {"art", "name"} <= set(props)


def test_scanned_pages_come_into_the_talk_as_one_pdf(db, api, house):
    """Der Scanner im «+»: mehrere Seiten werden EIN PDF (dieselbe Stelle wie der Entwurf), eine
    Seite bleibt ein Bild."""
    import io
    from PIL import Image
    _boss, staff, _firm = house

    def page() -> bytes:
        buf = io.BytesIO()
        Image.new("RGB", (40, 60), "white").save(buf, format="JPEG")
        return buf.getvalue()
    two = api.as_(staff).post("/api/v1/erp/assistant/files", files=[
        ("files", ("scan-1.jpg", page(), "image/jpeg")), ("files", ("scan-2.jpg", page(), "image/jpeg"))])
    assert two.status_code == 200, two.text
    assert two.json()["mime"] == "application/pdf" and two.json()["name"] == "scan.pdf"
    one = api.as_(staff).post("/api/v1/erp/assistant/files",
                              files=[("files", ("scan.jpg", page(), "image/jpeg"))])
    assert one.status_code == 200 and one.json()["mime"] == "image/jpeg"


def test_the_ai_never_executes(db, house):
    """Die KI bereitet vor, ausführen tut nur die Person – im Gespräch und über MCP
    gibt es kein Werkzeug dafür (Bug-Form: «ausführen auf ein Wort» kommt zurück)."""
    from app.services import mcp
    boss, staff, firm = house
    names = {t.name for t in talk.tools(db, staff, 1, firm.object_id)}
    names |= {t.name for t in mcp.tools(db, staff, 1)}
    assert "vorbereiten" in names
    assert not {n for n in names if "ausf" in n or n in ("run", "execute")}




def test_a_rolled_back_savepoint_keeps_the_mails_of_the_request(db):
    """Nach dem Speichern läuft, was vorher angemeldet war – ein verworfener Sicherungspunkt nimmt
    nur seine eigenen Haken mit (Bug-Form: eine Vorschau im Sicherungspunkt löschte den Versand
    der ganzen Anfrage)."""
    from app.core import outside
    from app.core.database import SessionLocal
    s = SessionLocal()
    ran = []
    try:
        outside.after(s, lambda: ran.append("vorher"))
        sp = s.begin_nested()
        outside.after(s, lambda: ran.append("verworfen"))
        sp.rollback()
        with s.begin_nested():
            outside.after(s, lambda: ran.append("behalten"))
        s.commit()
    finally:
        s.close()
    assert ran == ["vorher", "behalten"]


def test_a_crafted_path_is_no_handgriff():
    """Punkt-Teile, Abfrage, Kodierung: nach dem Normalisieren träfe der Pfad eine andere Route
    als die geprüfte – keine Handlung."""
    for path in ("/api/v1/erp/messages/../assistant/talks", "/api/v1/erp/messages?x=1",
                 "/api/v1/erp/records/%2e%2e/1", "/api/v1/erp//messages"):
        assert handgriff.operation_for("POST", path) is None, path
    assert handgriff.operation_for("POST", "/api/v1/erp/messages") is not None


# ─── Feinschliff: unvollständig, lesen, live, Stopp ─────────────────────────────────────

def test_missing_values_make_a_card_that_waits_for_the_person(db, api, house, monkeypatch):
    """Fehlen nur Werte (die Route sagt 400/422), wird es trotzdem ein Vorschlag – die Person
    ergänzt sie im Entwurf; «Übernehmen» ohne sie sagt den Satz der Route. Was sie nicht darf,
    wird nie einer (``test_the_ai_cannot_prepare_what_the_person_may_not_do``)."""
    _boss, staff, _firm = house
    script = _turns(_prepare(1, "POST /api/v1/erp/records", "/api/v1/erp/records",
                             {"first_name": "Lea", "last_name": "Muster"},
                             "Person «Lea Muster» anlegen"))
    _ready(monkeypatch, script)
    t = _say(api, staff, "Leg Lea Muster an.")
    (h,) = t["handgriffe"]
    assert h["state"] == "open"
    result = script.seen[1]["messages"][-1]["content"][0]["content"]
    assert "unvollständig" in result
    r = api.as_(staff).post(f"/api/v1/erp/assistant/handgriffe/{h['id']}/run", json={"rev": 0})
    assert r.status_code in (400, 422) and "Telefon oder eine Anschrift" in r.json()["detail"]  # der Satz der Route


def test_the_ai_reads_what_every_staff_member_sees(db, house):
    """«abrufen»: jede lesende Route des Personals, durch die echte Route – nichts, was nur ein
    Admin sieht, und keine schreibende."""
    out = handgriff.look("/api/v1/erp/records")
    assert out.ok and out.data, out.detail
    assert not handgriff.look("/api/v1/admin/territories").ok          # nur Admin
    assert not handgriff.look("/api/v1/erp/messages").ok               # schreibt
    keys = {o.key for o in handgriff.reads()}
    assert "GET /api/v1/erp/records" in keys
    assert not any(k.startswith("GET /api/v1/erp/assistant") for k in keys)


def test_only_recent_talks_stay_and_only_mine(db, house):
    """Bug-Formen: ein Gespräch verschwand, sobald nichts offen war; die Liste wüchse ewig; fremde ständen darin."""
    boss, staff, _firm = house
    ids = [talk.say(db, staff, f"Frage {n}") for n in range(talk.RECENT + 2)]
    for tid in ids:
        logsvc.event(db, "talk", staff.object_id, {"talk": tid, "by": "ai", "text": "Antwort"})
    talk.say(db, boss, "Vom Chef")
    db.flush()
    assert [t.id for t in talk.mine(db, staff) if not t.open] == ids[::-1][:talk.RECENT]


def test_the_admin_asks_for_the_books_and_nobody_else(db, house, own_company):
    """Inhaber, 23.12.2026: die KI nennt dem Admin Zahlen aus Bank und Buchhaltung – durch dieselbe Route, als er.
    Bug-Formen: ein Mitarbeiter liest sie über die KI · der Lohn geht mit auf · eine Datei zum Herunterladen."""
    boss, staff, _firm = house
    oid = own_company.object_id
    for part in ("bank", "vat", "ledger", "year", "result"):
        path = f"/api/v1/erp/companies/{oid}/{part}"
        got = handgriff.look(path, viewer=boss, db=db)
        assert got.ok and got.data, (part, got.detail)
        for who in (staff, None):
            assert handgriff.look(path, viewer=who, db=db).status == 403, (part, who)
    keys = [o.key for o in handgriff.reads()]
    assert not [k for k in keys if "/companies/{object_id}/pay/" in k or k.endswith("/companies/{object_id}/pay")], "der Lohnlauf"
    assert not [k for k in keys if k.endswith((".csv", ".pdf", ".xml", ".zip"))]


def test_the_answer_streams_its_steps(db, api, house, monkeypatch):
    """Live wie bei Claude: je Schritt eine Zeile, am Ende das Gespräch; jeder Zug im Log mit
    seiner Dauer."""
    _boss, staff, firm = house
    _ready(monkeypatch, _turns(_prepare(1, "POST /api/v1/erp/messages", "/api/v1/erp/messages",
                                        _note(firm.object_id), "Notiz an die Firma")))
    lines = _lines(api.as_(staff).post("/api/v1/erp/assistant/talks", json={"text": "Notiz bitte."}))
    assert {"step": "bereitet vor: Notiz an die Firma"} in lines
    assert {"text": "Erledigt."} in lines                                 # Wort für Wort
    assert lines[-1]["talk"]["messages"][-1] | {"text": "Erledigt."} == lines[-1]["talk"]["messages"][-1]
    calls = db.query(Log).filter(Log.event == "ai.call").order_by(Log.id.desc()).limit(2).all()
    assert all("ms" in c.payload for c in calls)


def test_stop_halts_before_the_next_step(db, house, monkeypatch):
    """«Stopp»: die KI hält vor ihrem nächsten Schritt an; das Gespräch hat eine Antwort
    («Angehalten.»), der Takt holt nichts nach."""
    _boss, staff, _firm = house
    _ready(monkeypatch, _turns(say="Nie gesagt."))
    tid = talk.say(db, staff, "Mach etwas Langes.")
    talk.stop(db, staff, tid)
    assert talk.answer(db, tid, staff) is None
    t = talk.view(db, tid)
    assert t.messages[-1].text == talk.HALTED and not t.waiting


def test_what_the_ai_withdrew_is_not_shown(db, house):
    """Die Person sieht nur das Ergebnis: was die KI selbst weglegte, steht nicht im
    Gespräch; was die Person weglegte, schon (sie hat es entschieden)."""
    _boss, staff, firm = house
    tid = talk.say(db, staff, "Notizen bitte.")
    ids = []
    for i in range(2):
        hid, out = handgriff.prepare(db, staff, method="POST", path="/api/v1/erp/messages",
                                     body=_note(firm.object_id, f"Notiz {i}"), line=f"Notiz {i}",
                                     home=firm.object_id, talk=tid)
        assert hid, out.detail
        ids.append(hid)
    handgriff.drop(db, staff, ids[0], by="ai")
    handgriff.drop(db, staff, ids[1])
    assert [h.id for h in talk.view(db, tid).handgriffe] == [ids[1]]


# ─── Runde 15: schneller, vorab, nur das Ergebnis ──────────────────────────────────────

def test_the_ai_gets_what_it_needs_up_front(db, api, house, monkeypatch):
    """Schnell, weil sie nicht erst nachschlägt: die häufigsten Handlungen stehen im Auftrag (aus
    den Routen, im Zwischenspeicher), der offene Datensatz im Gespräch; alles andere schlägt sie nach. Bug-Form: alle
    Handlungen in jeder Frage."""
    _boss, staff, firm = house
    script = _turns()
    _ready(monkeypatch, script)
    _say(api, staff, "Was ist hier los?", hint_object_id=firm.object_id)
    sent = script.seen[0]
    system = sent["system"][0]["text"]
    assert "POST /api/v1/erp/messages" in system and "POST /api/v1/erp/orders" in system
    assert "/adjustments" not in system and len(system) < 15_000, "nicht jede Handlung des ERP"
    assert sent["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert firm.company_name in sent["messages"][0]["content"][0]["text"]
    assert {"handlungen", "aendern"} <= {t["name"] for t in sent["tools"]}


# ─── Frühere Gespräche (22.11.2026) ─────────────────────────────────────────────────────

def test_the_ai_reads_earlier_talks_of_the_person_only(db, house):
    """Die KI im «+» und Claude über MCP lesen dieselben früheren Gespräche – nur die eigenen der
    Person, mit dem, was gesagt wurde, und dem Ausgang jedes Vorschlags; eine Suche nach einem Wort
    findet nur Gespräche, in denen es fällt."""
    boss, staff, firm = house
    old = talk.say(db, staff, "Kran 3 bei Muster quietscht.")
    hid, out = handgriff.prepare(db, staff, method="POST", path="/api/v1/erp/messages",
                                 body=_note(firm.object_id, "Kran 3 quietscht"), line="Notiz: Kran 3",
                                 home=firm.object_id, talk=old)
    assert hid, out.detail
    talk.say(db, staff, "Etwas anderes.")
    foreign = talk.say(db, boss, "Geheim vom Chef.")

    listed = talk.past(db, staff)
    assert f"Gespräch {old}" in listed and "Etwas anderes" in listed and "Geheim" not in listed
    assert "Etwas anderes" not in talk.past(db, staff, q="Kran")
    whole = talk.past(db, staff, talk_id=old)
    assert "Kran 3 bei Muster quietscht." in whole and f"Vorschlag {hid} (offen)" in whole
    with pytest.raises(NotFound):
        talk.past(db, staff, talk_id=foreign)


def test_the_mcp_server_says_where_it_runs(monkeypatch):
    """Der Server nennt selbst, ob er die Produktion ist – auch wenn der Connector anders heisst."""
    from app.core.config import get_settings
    from app.services import mcp
    monkeypatch.setattr(get_settings(), "app_env", "development")
    assert "Testumgebung" in mcp.title() and mcp.instructions().startswith("TESTUMGEBUNG")
    monkeypatch.setattr(get_settings(), "app_env", "production")
    assert mcp.title() == "INEXXIO ERP" and mcp.instructions().startswith("Produktion")


def test_proposals_from_claude_stand_at_their_record_not_in_the_plus(db, house):
    """Ein Vorschlag aus Claude steht am Datensatz, den er betrifft («Auf einen Blick»), und ist
    eine Aufgabe nur für die Person, die ihn vorbereiten liess – im «+» gibt es kein Gespräch dafür
    (Bug-Form: je Verbindung ein Schein-Gespräch, das die Zahl am «+» mitzählt)."""
    from app.services import log as logsvc
    boss, staff, firm = house
    grant = logsvc.event(db, "mcp.grant", staff.object_id, {"nonce": "n1", "client": "Claude"})
    hid, out = handgriff.prepare(db, staff, method="POST", path="/api/v1/erp/messages",
                                 body=_note(firm.object_id, "Aus Claude"), line="Notiz aus Claude",
                                 home=staff.object_id, mcp=grant)
    assert hid, out.detail

    assert talk.mine(db, staff) == []
    with pytest.raises(NotFound):
        talk.assert_may(db, grant, staff)
    assert [h.id for h in handgriff.open_at(db, firm.object_id, staff)] == [hid]
    assert handgriff.open_at(db, firm.object_id, factories.new_person(db, "employee")) == []

    own = [t for t in tasks._proposals(db) if t.only == staff.object_id]
    assert [(t.object_id, t.part) for t in own] == [(firm.object_id, "handgriffe")]
    # Seine Karte sieht nur er – also ist es auch nur seine Aufgabe (Bug-Form: der Admin sah sie und fand dort nichts).
    seen = lambda who: [t.key for t in tasks.view(db, who).visible if t.part == "handgriffe" and t.object_id == firm.object_id]  # noqa: E731
    assert seen(staff) == [own[0].key] and seen(boss) == []

    handgriff.drop(db, staff, hid)
    assert handgriff.open_at(db, firm.object_id, staff) == []
    assert not [t for t in tasks._proposals(db) if t.only == staff.object_id]


def test_claude_drops_only_what_belongs_to_its_person(db, house):
    """B11, geändert 23.12.2026: Claude räumt auf, was seine Person vorbereiten liess, auch aus einer früheren
    Verbindung – nie, was jemand anderem gehört, auch nicht, wenn der Admin fragt."""
    from app.services import log as logsvc, mcp
    boss, staff, firm = house
    grant = logsvc.event(db, "mcp.grant", staff.object_id, {"nonce": "n2", "client": "Claude"})
    other = logsvc.event(db, "mcp.grant", staff.object_id, {"nonce": "n3", "client": "Claude"})
    ids = []
    for g, text in ((grant, "Eins"), (grant, "Zwei"), (other, "Fremd")):
        hid, out = handgriff.prepare(db, staff, method="POST", path="/api/v1/erp/messages",
                                     body=_note(firm.object_id, text), line=text,
                                     home=staff.object_id, mcp=g)
        assert hid, out.detail
        ids.append(hid)
    drop = next(t for t in mcp.tools(db, staff, grant) if t.name == "weglegen")
    assert "weggelegt" in drop.run({"handgriff": ids[1]})
    foreign = next(t for t in mcp.tools(db, boss, grant) if t.name == "weglegen")
    with pytest.raises(Exception, match="gehört jemand anderem"):
        foreign.run({"handgriff": ids[2]})
    seen = next(t for t in mcp.tools(db, staff, grant) if t.name == "vorschlaege")
    assert seen.reads and f"[{ids[2]}]" in seen.run({}) and f"[{ids[1]}]" not in seen.run({})
    assert "weggelegt" in drop.run({"handgriff": ids[2]})
    assert [h.id for h in handgriff.open_at(db, firm.object_id, staff)] == [ids[0]]


def test_what_a_call_cost_counts_at_once_and_stays(db, house, monkeypatch):
    """Bug-Formen: (a) die Kosten eines laufenden Gesprächs zählten erst mit seiner Antwort unter dem Deckel; (b) brach es ab,
    zählten sie nie; (c) der Eintrag nennt nicht, für wen."""
    boss, _staff, _firm = house
    monkeypatch.setattr(ai, "AT_ONCE", ai._at_once)     # wie im Betrieb: eigene Sitzung
    other = session()
    before = ai.spent_today(other)
    act(db, "person", boss.object_id, "ui")
    db.add(Message(channel="note", body="läuft noch", sender_object_id=boss.object_id))
    db.flush()                                          # das Gespräch hält seine Sitzung offen
    ai._record(db, "talk", ai.EMBED_MODEL, boss, {"in": 1000, "out": 0, "searches": 1})
    other.rollback()
    assert ai.spent_today(other) > before, "(a)"
    db.rollback()
    row = other.query(Log).filter(Log.event == "ai.call").order_by(Log.id.desc()).first()
    assert row.payload["task"] == "talk" and row.actor_id == boss.object_id and row.actor_kind == "ai", "(c)"
    assert ai.spent_today(db) > before, "(b)"
    other.close()


def test_a_cost_that_cannot_be_saved_at_once_stands_in_the_talk(db, house, monkeypatch):
    """Bug-Form: geht die eigene Sitzung nicht, fiele die bezahlte Antwort weg – oder die Kosten."""
    boss, _staff, _firm = house
    monkeypatch.setattr(ai, "AT_ONCE", lambda _db: (_ for _ in ()).throw(RuntimeError("keine Verbindung")))
    before = ai.spent_today(db)
    ai._record(db, "talk", ai.EMBED_MODEL, boss, {"in": 1000, "out": 0, "searches": 1})
    db.flush()
    assert ai.spent_today(db) > before
