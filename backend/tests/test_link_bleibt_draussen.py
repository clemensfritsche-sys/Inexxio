"""►► **Ein Link, der für eine Person handelt, bleibt draussen** (``domain/door_links``). ◄◄ Wer ihn hat, handelt
ohne Anmeldung als seine Empfängerin – darum steht er in der Mail und in der Datenbank («Neu senden»), aber in
keinem Text, den bei uns jemand liest: Verlauf, KI (jede Aufgabe, jedes Werkzeug), MCP, Wissen, Log."""

import json
from datetime import datetime, timezone
from types import SimpleNamespace
from urllib.parse import quote

import pytest

from app.core.actor import act
from app.core.auth import maybe_user
from app.domain import door_links
from app.main import app
from app.models import MailLink, Message
from app.schemas.communication import MessageIn
from app.services import ai, ai_tools, communication, follow, history, mail_link, mcp, memory, offers
from tests.test_offerte_schluss import _order, _sent_offer, db, http, staff  # noqa: F401
from tests.test_sending import _channel, _doc, _person, _staff

T = "Abc-_defghijklmnopqrstuvwxyz1234"
URL = f"https://inexxio.com/dokument?t={T}"
#: Was es an Formen gibt: wie wir schreiben, wie Gmail zitiert, eingepackt (Outlook, Proofpoint), Lang, Newsletter,
#: Anmeldelink, im JSON eines Werkzeugs.
DOORS = {
    "klar": f"Offerte ansehen: {URL}", "sprache": f"Voir: {URL}&lang=fr", "gmail": f"> Offerte <{URL}>",
    "klammer": f"(siehe {URL}).", "ohne-https": f"inexxio.com/dokument?t={T}",
    "outlook": f"https://eur01.safelinks.protection.outlook.com/?url={quote(URL, safe='')}&data=05",
    "doppelt": f"https://x.example/?u={quote(quote(URL, safe=''), safe='')}",
    "proofpoint": "https://urldefense.proofpoint.com/v2/url?u=https-3A__inexxio.com_dokument-3Ft-3DAbcdefghij&d=x",
    "bestätigen": "https://inexxio.com/api/v1/newsletter/confirm?t=ab.cd",
    "abmelden": "https://inexxio.com/api/v1/newsletter/unsubscribe?t=ab.cd",
    "anmelden": "https://x.firebaseapp.com/__/auth/action?mode=signIn&oobCode=GEHEIM&continueUrl=y",
    "json": json.dumps({"body": f"Hallo\n{URL}\nGruss"}),
}


@pytest.mark.parametrize("form", DOORS)
def test_no_door_survives(form):
    out = door_links.strip(DOORS[form])
    assert not any(x in out for x in (T, "?t=", "%3Ft%3D", "3Ft-3D", "oobCode", "defghij")), out


def test_everything_else_stays():
    """Gegenprobe: ein gewöhnlicher Link, die AGB, der Link zum Hochladen (Claude braucht ihn) bleiben Wort für Wort."""
    for text in ("Siehe https://inexxio.com/agb und https://a.ch/dokument?teil=3.", "https://inexxio.com/newsletter",
                 "https://inexxio.com/api/v1/mcp/upload/abc?t=1", "Das Dokument: anbei", "", "a:  b <c>"):
        assert door_links.strip(text) == text
    assert door_links.strip(f"Offerte ansehen: {URL}\nGruss", {T: "100000123"}) == "Offerte ansehen: 100000123\nGruss"
    assert json.loads(door_links.strip(DOORS["json"]))["body"].startswith("Hallo")


def _sent(db):  # noqa: F811
    who = _staff(db)
    act(db, "person", who.object_id, "ui")
    channel, kunde = _channel(db, who), _person(db, "Kunde Muster")
    doc = _doc(db, who)
    msg = communication.create(db, MessageIn(channel=channel, to=[kunde.object_id], subject="Hallo", body="Gerne.",
                                             documents=[doc.object_id]), who)
    token = db.query(MailLink.token).filter(MailLink.message_id == msg.id).scalar()
    return who, kunde, doc, msg, token, channel


def _reply(db, kunde, channel, token) -> Message:  # noqa: F811
    """Die Antwort der Kundin – mit unserer Mail als Zitat."""
    link = mail_link.url(token)
    msg = Message(sender_object_id=kunde.object_id, channel=channel, subject="Re: Hallo", inbound=True,
                  body=f"Hier: {link}", quote=f"> Dokument ansehen <{link}>", at=datetime.now(timezone.utc),
                  gmail_id=f"g{kunde.object_id}")
    communication.write(db, msg, {"to": [], "cc": [], "bcc": [], "about": []})
    return msg


def test_the_history_the_ai_and_claude_read_the_number_instead(db):  # noqa: F811
    """Verlauf, Antwort mit Zitat, KI-Zeile, MCP, Vorschlag aus Mail: die Nummer statt des Links; gespeichert bleibt er."""
    who, kunde, doc, msg, token, channel = _sent(db)
    back = _reply(db, kunde, channel, token)
    out, answer = communication.load(db, [msg.id, back.id], who)
    nr = str(doc.object_id)
    assert token not in out.model_dump_json() and nr in out.body
    assert token not in answer.model_dump_json() and nr in answer.body and nr in answer.quote
    assert token in msg.body and token in msg.html, "gespeichert (und «Neu senden») unverändert"
    page = history.page(db, kunde.object_id, who, limit=30)
    assert token not in page.model_dump_json()
    assert token not in ai_tools.history(db, who, kunde.object_id)
    assert token not in json.dumps(follow._content(db, back, kunde))
    for name, args in (("history", {"object_id": kunde.object_id}),
                       ("abrufen", {"pfad": f"/api/v1/erp/history/{kunde.object_id}", "abfrage_json": "{}"})):
        got = mcp.handle(db, who, "g", {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                        "params": {"name": name, "arguments": args}})["result"]
        assert not got["isError"], got
        assert token not in json.dumps(got) and nr in json.dumps(got)


def test_a_change_in_the_log_shows_none():
    shown = history._changes_of("update", {"notes": [URL, f"neu {URL}"]})
    assert T not in "".join(x.model_dump_json() for x in shown)
    assert T not in json.dumps(history._payload_of({"line": f"Notiz: {URL}"}))


def test_the_one_door_of_the_ai_lets_none_through(db, monkeypatch):  # noqa: F811
    """Jede Aufgabe, jedes Werkzeug (auch eines, das es noch nicht gibt) – zuletzt geprüft in ``ai.converse``."""
    seen: list = []
    calls = [SimpleNamespace(type="tool_use", name="x", id="1", input={}, to_dict=lambda: {"type": "tool_use"})]
    turns = [SimpleNamespace(content=calls, stop_reason="tool_use", usage=SimpleNamespace(input_tokens=1, output_tokens=1)),
             SimpleNamespace(content=[SimpleNamespace(type="text", text="ok")], stop_reason="end_turn",
                             usage=SimpleNamespace(input_tokens=1, output_tokens=1))]
    monkeypatch.setattr(ai, "_gate", lambda: "")
    monkeypatch.setattr(ai, "available", lambda db: True)
    monkeypatch.setattr(ai, "_client", lambda *a: None)
    monkeypatch.setattr(ai, "_turn", lambda *a, **k: seen.append(json.dumps(k["messages"])) or turns[len(seen) - 1])
    act(db, "system", None, "job")
    tool = ai.Tool("x", "x", {}, lambda a: "z" * (ai.TOOL_TEXT - 40) + URL)
    assert ai.converse(db, task="talk", actor=None, system="s", content=[{"type": "text", "text": URL}],
                       schema=None, tools=[tool]) == "ok"
    assert len(seen) == 2 and T[:8] not in "".join(seen)


def test_the_knowledge_keeps_none(db, monkeypatch):  # noqa: F811
    kept: list[str] = []
    monkeypatch.setattr(ai, "embed_ready", lambda: True)
    monkeypatch.setattr(memory, "remember", lambda db, kind, ref, body, at, actor: kept.append(body) or True)
    monkeypatch.setattr(memory, "_missing", lambda db, kind, limit: [SimpleNamespace(ref_id=1, text=URL, at=None)])
    monkeypatch.setattr(db, "commit", db.flush)
    act(db, "system", None, "job")
    memory.catch_up(db, deadline=float("inf"))
    assert kept and T not in "".join(kept)


def test_staff_never_accepts_for_the_customer(db, staff, http):  # noqa: F811
    """Bug-Form: ein angemeldetes Personal öffnet den Link und nimmt an oder lehnt ab. Gegenprobe: ohne Anmeldung
    und als die Kundin selbst geht beides wie bisher; bestellt eine Person aus dem Personal, nimmt sie selbst an."""
    order = _order(db, staff, before="offer")
    offer, token = _sent_offer(db, staff, order)
    page = http.get(f"/api/v1/public/document/{token}").json()
    [d] = [d for d in page["documents"] if d["offer"]]
    assert d["offer"]["staff"] is None and d["offer"]["may_reject"] is True
    base = f"/api/v1/public/document/{token}/{d['object_id']}"
    app.dependency_overrides[maybe_user] = lambda: staff
    page = http.get(f"/api/v1/public/document/{token}").json()
    [d] = [d for d in page["documents"] if d["offer"]]
    assert "Personal" in d["offer"]["staff"] and d["offer"]["order"] == order.object_id
    assert d["offer"]["may_reject"] is False
    for way in ("accept", "refuse"):
        r = http.post(f"{base}/{way}", json={"name": "Hans"})
        assert r.status_code == 403 and r.json()["code"] == "staff", r.text
    from app.services import people
    kunde = people.by_object_id(db, order.party_object_id)
    assert offers.link_problem(db, offer, kunde) is None, "die Kundin angemeldet"
    kunde.role = "employee"
    assert offers.link_problem(db, offer, kunde) is None, "sie bestellt selbst"
    app.dependency_overrides[maybe_user] = lambda: None
    assert http.post(f"{base}/accept", json={"name": "Hans"}).status_code == 200
