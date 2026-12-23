"""►►► **Diktieren: der Text steht da, während jemand spricht** (``services/dictation``). ◄◄◄

Google ist ein echter WebSocket-Server in diesem Prozess (``google``), mit Drehbuch; am anderen Ende hängt der
TestClient. Bug-Formen: Ton geht hinaus, bevor Google bereit ist · das letzte Wort nach ■ fehlt, und niemand sagt es ·
reisst Google ab, hält der Browser das Diktat für vollständig · jemand ohne Rolle diktiert · der Deckel gilt nicht ·
ein Diktat steht nicht im Log · «ß».
"""

import base64
import json
import threading
import time
from types import SimpleNamespace

import pytest
import uvicorn
from fastapi.testclient import TestClient
from sqlalchemy import text
from websockets.sync.client import connect
from websockets.sync.server import serve

from app.core.config import get_settings
from app.domain.errors import Invalid, TooLarge, Unauthorized, Unavailable
from app.main import app
from app.services import ai, dictation
from tests import factories
from tests.runner import session

LIVE = "/api/v1/erp/dictation/live"
SECOND = b"\1\0" * dictation.RATE


def interim(s):
    return {"serverContent": {"interimInputTranscription": {"text": s}}}


def final(s):
    return {"serverContent": {"inputTranscription": {"text": s, "languageCode": "de-DE"}}}


class Google:
    """Antwortet auf jedes Stück Ton mit dem nächsten Eintrag von ``during``, nach dem Ende mit ``after``;
    ``"close"`` schliesst die Leitung."""

    def __init__(self):
        self.setup, self.audio, self.ended = None, b"", False
        self.ready = {"setupComplete": {}}
        self.during, self.after = [], []

    def __call__(self, con):
        self.setup = json.loads(con.recv())
        if isinstance(self.ready, int):
            con.close(self.ready, "model not found")
            return
        con.send(json.dumps(self.ready))
        for raw in con:
            got = json.loads(raw)["realtimeInput"]
            if got.get("audioStreamEnd"):
                self.ended = True
                for item in self.after:
                    if isinstance(item, float):
                        time.sleep(item)
                        continue
                    if item == "close":
                        con.close(1011)
                        return
                    time.sleep(0.05)
                    con.send(json.dumps(item).encode())        # Google schickt Bytes
                continue
            self.audio += base64.b64decode(got["audio"]["data"])
            if self.during:
                item = self.during.pop(0)
                if item == "close":
                    con.close()
                    return
                con.send(json.dumps(item))


@pytest.fixture
def google(monkeypatch):
    g = Google()
    server = serve(g, "localhost", 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.socket.getsockname()[1]
    monkeypatch.setattr(ai, "live_blocked", lambda db: None)
    monkeypatch.setattr(ai, "live_line", lambda words: (f"ws://localhost:{port}", {}, {"setup": {"words": words}}))
    monkeypatch.setattr(dictation, "TAIL_S", 1.0)
    monkeypatch.setattr(dictation, "QUIET_S", 0.4)
    monkeypatch.setattr(dictation, "LAG_S", 0.0)
    yield g
    server.shutdown()


@pytest.fixture
def speaker(monkeypatch):
    s = session()
    staff, guest = factories.new_person(s, "employee"), factories.new_person(s, "user")
    s.commit()

    def person_of(db, token):
        if token not in ("staff", "guest"):
            raise Unauthorized("Die Anmeldung ist abgelaufen oder ungültig – bitte neu anmelden.")
        return db.get(type(staff), (staff if token == "staff" else guest).id)
    monkeypatch.setattr(dictation, "person_of", person_of)
    yield staff
    # Der Server liest in eigener Sitzung, darum ist sie gespeichert – danach zählt sie nicht mehr als Personal.
    staff.role = "user"
    s.commit()
    s.close()


def talk(sent=2, token="staff", end=True):
    """Ein Diktat: ``sent`` Sekunden Ton, dann ■ – alles, was der Browser bekam."""
    got = []
    with TestClient(app).websocket_connect(LIVE) as ws:
        ws.send_text(json.dumps({"token": token}))
        got.append(ws.receive_json())
        if "problem" in got[0]:
            return got
        for _ in range(sent):
            ws.send_bytes(SECOND)
        if end:
            time.sleep(0.2)
            ws.send_text('{"end": true}')
        while not ({"done", "problem"} & set(got[-1])):
            got.append(ws.receive_json())
    return got


def calls(person):
    s = session()
    try:
        return [r.payload for r in s.execute(text(
            "SELECT payload FROM log WHERE event = 'ai.call' AND actor_id = :a ORDER BY id"), {"a": person.object_id})]
    finally:
        s.close()


# ─── Live ──────────────────────────────────────────────────────────────────────────────

def test_the_text_comes_while_someone_speaks(google, speaker):
    google.during = [interim("Das Regal"), final("Das Regal ist groß.")]
    google.after = [final("Danke.")]
    got = talk()
    assert got == [{"ready": True}, {"now": "Das Regal"}, {"text": "Das Regal ist gross."}, {"text": "Danke."},
                   {"done": True, "complete": True}]
    assert google.audio.startswith(SECOND * 2) and google.ended
    assert set(google.audio[len(SECOND) * 2:]) == {0}, "am Schluss Stille, damit der Satz abgeschlossen wird"


def test_the_last_word_that_never_became_firm_is_said(google, speaker):
    """Blieb nach ■ etwas vorläufig, ist das Diktat nicht vollständig – der Browser schickt die Aufnahme ganz."""
    google.during = [interim("Und noch")]
    assert talk(1)[-1] == {"done": True, "complete": False}
    assert calls(speaker)[-1]["stop"] == "cut"


def test_silence_is_complete(google, speaker):
    assert talk(1) == [{"ready": True}, {"done": True, "complete": True}]


@pytest.mark.parametrize("before", [[], [final("Das steht.")]])
def test_when_google_hangs_up_it_is_not_complete(google, speaker, before):
    google.during = [*before, "close"]
    got = talk(2, end=False)
    assert got[-1] == {"done": True, "complete": False} or got[-1].get("problem"), got


def test_when_google_hangs_up_after_the_end_it_is_not_complete(google, speaker):
    """Bug-Form: «vollständig», weil nichts Vorläufiges offen war – der Browser warf die Aufnahme weg."""
    google.during, google.after = [final("Satz eins.")], ["close"]
    assert talk(1)[-1] == {"done": True, "complete": False}


def test_a_late_second_sentence_still_comes(google, speaker):
    """Bug-Form: nach dem ersten festen Satz oder ``turnComplete`` war Schluss."""
    google.after = [final("Eins."), {"serverContent": {"turnComplete": True}}, 0.25, final("Zwei.")]
    got = talk(1)
    assert {"text": "Zwei."} in got and got[-1]["complete"]


def test_audio_in_a_burst_gets_more_time(monkeypatch):
    now = time.monotonic()
    slow = dictation._Talk(seconds=5, began=now - 7, ended=now - 2)
    burst = dictation._Talk(seconds=5, began=now - 2.1, ended=now - 2)
    assert slow.settled() and not burst.settled()


@pytest.mark.parametrize("first", ["[]", "null", "kein json", b"x"])
def test_a_stranger_raises_no_alarm(google, speaker, monkeypatch, first):
    """Bug-Form: jeder ohne Anmeldung löste eine Alarm-Mail aus."""
    monkeypatch.setattr(dictation.report, "error", lambda *a, **k: pytest.fail("Alarm"))
    with TestClient(app).websocket_connect(LIVE) as ws:
        (ws.send_bytes if isinstance(first, bytes) else ws.send_text)(first)
        assert "problem" in ws.receive_json()


def test_a_refusal_after_the_greeting_pauses_too(google, speaker, monkeypatch):
    """Google nimmt die Leitung an und schliesst dann mit Grund – sonst wäre live still tot."""
    monkeypatch.setattr(ai, "_vertex_paused", {})
    google.ready = 1008
    assert "problem" in talk()[0]
    assert ai.LIVE_MODEL in ai._vertex_paused


def test_only_two_whole_at_once(vertex, db):
    assert dictation._AT_ONCE.acquire() and dictation._AT_ONCE.acquire()
    try:
        with pytest.raises(Unavailable):
            dictation.whole(db, b"x", "audio/webm", "Diktat", 1, factories.new_person(db, "employee"))
    finally:
        dictation._AT_ONCE.release()
        dictation._AT_ONCE.release()


def test_google_must_be_ready_first(google, speaker):
    google.ready = {"error": "nein"}
    assert "problem" in talk()[0]
    assert google.audio == b"" and not calls(speaker), "ohne Bereitschaft kein Ton und keine Kosten"


@pytest.mark.parametrize("token,word", [("guest", ""), ("falsch", "Anmeldung")])
def test_only_staff_dictates(google, speaker, token, word):
    got = talk(token=token)
    assert len(got) == 1 and got[0]["problem"] and word in got[0]["problem"]
    assert google.setup is None, "Google hört nie etwas"


def test_the_cap_holds(google, speaker, monkeypatch):
    monkeypatch.setattr(ai, "live_blocked", lambda db: "Der Tagesdeckel der KI ist erreicht – morgen wieder.")
    assert talk() == [{"problem": "Der Tagesdeckel der KI ist erreicht – morgen wieder."}]


def test_it_ends_by_itself_when_time_is_up(google, speaker, monkeypatch):
    monkeypatch.setattr(dictation, "MAX_S", 1)
    google.during = [final("Eins."), final("Zwei.")]
    got = talk(1, end=False)
    assert got[-1] == {"done": True, "complete": True} and google.ended


def test_a_dictation_is_in_the_log_with_its_price_and_without_its_words(google, speaker):
    google.during = [interim("Geheim"), final("Geheimes Wort.")]
    talk()
    row = calls(speaker)[-1]
    assert row["task"] == "dictation" and row["seconds"] == 2.0 and row["stop"] == "done"
    assert row["chf"] == pytest.approx(2 / 60 * 0.0064 * ai.CHF_PER_USD, abs=1e-6)
    assert row["first_ms"] >= 0 and row["tail_ms"] >= 0
    assert "Geheim" not in json.dumps(row)


def test_the_browser_leaves_and_nothing_breaks(google, speaker):
    """Gegen den echten Server (uvicorn) – der TestClient bricht beim Gehen alles ab, uvicorn nicht."""
    google.during = [final("Halb.")]
    server = uvicorn.Server(uvicorn.Config(app, port=0, lifespan="off", log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    until(lambda: server.started)
    port = server.servers[0].sockets[0].getsockname()[1]
    with connect(f"ws://127.0.0.1:{port}{LIVE}") as ws:
        ws.send('{"token": "staff"}')
        assert json.loads(ws.recv()) == {"ready": True}
        ws.send(SECOND)
        assert json.loads(ws.recv()) == {"text": "Halb."}
    until(lambda: calls(speaker))
    assert calls(speaker)[-1]["stop"] == "gone", "bezahlt ist es trotzdem"
    server.should_exit = True
    thread.join(5)


def until(ready):
    for _ in range(100):
        if ready():
            return
        time.sleep(0.05)
    raise AssertionError("Es geschah nicht.")


# ─── Die Leitung zu Google ─────────────────────────────────────────────────────────────

@pytest.fixture
def vertex(monkeypatch):
    """Vertex AI, eingerichtet; ``post`` antwortet der Reihe nach (eine Zahl ist ein HTTP-Fehler)."""
    v = SimpleNamespace(answers=[], seen=[], credentials=SimpleNamespace(valid=True, token="tok"))

    def post(url, data, timeout, headers):
        v.seen.append((url, json.loads(data)))
        a = v.answers.pop(0)
        return (SimpleNamespace(status_code=a, text="nein", json=lambda: {}) if isinstance(a, int)
                else SimpleNamespace(status_code=200, text="", json=lambda: a))
    v.post = post
    monkeypatch.setattr(ai, "_vertex_session", lambda: v)
    monkeypatch.setattr(get_settings(), "vertex_project", "haus")
    monkeypatch.setattr(ai, "_vertex_paused", {})
    monkeypatch.setattr(ai, "spent_today", lambda db: 0.0)
    return v


def test_the_line_to_google(vertex):
    url, headers, first = ai.live_line(["Fritsche"])
    assert url == ("wss://aiplatform.eu.rep.googleapis.com/ws/google.cloud.aiplatform.v1beta1.LlmBidiService/"
                   "BidiGenerateContent")
    assert headers == {"Authorization": "Bearer tok"}
    s = first["setup"]
    assert s["model"] == "projects/haus/locations/eu/publishers/google/models/gemini-transcribe-live-1"
    assert s["inputAudioTranscription"] == {"languageCodes": ["de-DE"], "customVocabulary": ["Fritsche"]}
    assert "sessionResumption" not in s, "sonst hält Google die Aufnahme einen Tag"


def test_a_refusal_pauses_only_dictation(vertex, db):
    assert "VERTEX_VOICE_REGION" in ai.live_refused(404)
    assert ai.live_blocked(db) and ai._vertex_ready(ai.TRANSCRIBE_MODEL) and ai._vertex_ready(ai.EMBED_MODEL)


def test_the_names_of_the_house_go_along(db):
    p = factories.new_person(db, "employee")
    f = factories.new_firm(db)
    db.flush()
    got = dictation.words(db)
    assert f"{p.first_name} {p.last_name}" in got and f.company_name in got
    assert len(got) <= 1000 and len(got) == len(set(got)), "mehr als 1000 nimmt der Anbieter nicht"


# ─── Am Stück ──────────────────────────────────────────────────────────────────────────

def said(*parts, stop="STOP"):
    return {"candidates": [{"content": {"parts": list(parts)}, "finishReason": stop}]}


def test_a_file_becomes_text(vertex, db):
    vertex.answers = [said({"text": "Zehn Stück, "}, {"audioTranscription": {"text": "weiß."}})]
    p = factories.new_person(db, "employee")
    db.flush()
    assert dictation.whole(db, b"ton", "audio/x-m4a", "Notiz.m4a", 60, p) == "Zehn Stück, weiss."
    url, body = vertex.seen[0]
    assert url.startswith("https://aiplatform.eu.rep.googleapis.com/v1beta1/projects/haus/locations/eu/")
    part = body["contents"][0]["parts"][0]["inlineData"]
    assert part["mimeType"] == "audio/mp4" and base64.b64decode(part["data"]) == b"ton"
    row = db.execute(text("SELECT payload FROM log WHERE event = 'ai.call' ORDER BY id DESC LIMIT 1")).scalar()
    assert row["chf"] == pytest.approx(0.0032 * ai.CHF_PER_USD, abs=1e-6)


def test_silence_is_empty_text(vertex, db):
    vertex.answers = [{"candidates": []}]
    assert dictation.whole(db, b"ton", "audio/webm;codecs=opus", "Diktat", 3, factories.new_person(db, "employee")) == ""


@pytest.mark.parametrize("answer,kind", [(503, Unavailable), (said({"text": "x"}, stop="MAX_TOKENS"), Invalid),
                                         (said({"text": "x"}, stop="CONTINUATION"), Invalid), (said({"text": "x"}, stop="MODEL_ARMOR"), Invalid),
                                         (said(stop="SAFETY"), Invalid), (400, Invalid)])
def test_what_did_not_work_is_said(vertex, db, answer, kind):
    """Abgeschnitten ist nie still übernommen; «noch einmal» (503) nur, wo es hilft."""
    vertex.answers = [answer]
    with pytest.raises(kind) as e:
        dictation.whole(db, b"ton", "audio/webm", "Diktat", 3, factories.new_person(db, "employee"))
    assert e.value.detail


@pytest.mark.parametrize("raw,mime,name,kind", [
    (b"x", "application/pdf", "a.pdf", Invalid), (b"", "audio/webm", "a", Invalid),
    (b"x" * (dictation.MAX_WHOLE + 1), "audio/webm", "a", TooLarge)])
def test_what_is_no_sound_is_refused(vertex, db, raw, mime, name, kind):
    with pytest.raises(kind) as e:
        dictation.whole(db, raw, mime, name, 1, factories.new_person(db, "employee"))
    assert e.value.field == "file" and not vertex.seen


def test_the_ending_counts_when_the_browser_does_not_know(vertex, db):
    vertex.answers = [said({"text": "Ja."})]
    assert dictation.whole(db, b"x", "application/octet-stream", "Sprachnachricht.OPUS", 1,
                           factories.new_person(db, "employee")) == "Ja."
