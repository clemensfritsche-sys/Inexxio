"""►►► **Notizen: überall, ohne Betreff, zurücknehmbar, auffindbar.** ◄◄◄

Bug-Formen (je gegengeprüft): (a) eine Notiz ohne Betreff wird abgewiesen; (b) jemand anderes nimmt meine Notiz
zurück, oder eine Frage; (c) eine zurückgenommene steht noch im Verlauf, in der Suche oder im Wissen; (d) die Suche
zeigt, was hinter einem Schloss steht; (e) «%» findet alles (doppelt gesichert: Abfrage und Vergleich im gezeigten
Text – fällt nur eine Sicherung weg, bleibt der Test grün); (f) eine übernommene Notiz steht zweimal im Wissen.
"""

import math
import time
import uuid

import pytest

from app.core.actor import act
from app.domain.errors import Rejected
from app.models import AiMemory
from app.schemas.communication import MessageIn
from app.services import ai, communication as svc, history, log, memory, message_search
from tests.factories import new_firm, new_person


@pytest.fixture()
def me(db):
    who = new_person(db, "employee")
    act(db, "person", who.object_id, "ui")
    return who


def _note(db, who, about, body, **kw):
    msg = svc.create(db, MessageIn(channel="note", about=[about], body=body, **kw), who)
    db.flush()
    return msg


def _word() -> str:
    return "ral" + uuid.uuid4().hex[:10]


def _shown(db, oid, who) -> set[int]:
    return {e.message.id for e in history.page(db, oid, who).entries if e.message}


def test_a_note_needs_text_and_no_subject(db, me):
    firm = new_firm(db)
    note = _note(db, me, firm.object_id, "Lackfarbe RAL 7016")          # (a)
    assert note.channel == "note" and note.subject is None
    assert note.id in _shown(db, firm.object_id, me)
    intern = svc.create(db, MessageIn(channel="intern", about=[firm.object_id], body="Tor klemmt"), me)
    assert intern.channel == "note", "intern an niemanden mit Text ist eine Notiz"
    with pytest.raises(Rejected) as e:
        _note(db, me, firm.object_id, "  ")
    assert e.value.field == "body"


def test_only_its_author_and_the_admin_take_a_note_back(db, me):
    firm = new_firm(db)
    other, boss = new_person(db, "employee"), new_person(db, "admin")
    mine, second = _note(db, me, firm.object_id, "falsch"), _note(db, me, firm.object_id, "auch falsch")
    seen = {m.id: m.may_retract for m in svc.load(db, [mine.id], me) + svc.load(db, [second.id], other)}
    assert seen == {mine.id: True, second.id: False}
    with pytest.raises(Rejected):                                        # (b)
        svc.retract(db, mine.id, other)
    svc.retract(db, mine.id, me)
    svc.retract(db, second.id, boss)
    assert not {mine.id, second.id} & _shown(db, firm.object_id, me)     # (c)
    with pytest.raises(Rejected):
        svc.retract(db, mine.id, me)


def test_a_question_cannot_be_taken_back(db, me):
    other = new_person(db, "employee")
    ask = svc.create(db, MessageIn(channel="intern", to=[other.object_id], subject="Lager", body="Wie viel?"), me)
    db.flush()
    assert not svc.load(db, [ask.id], me)[0].may_retract
    with pytest.raises(Rejected):                                        # (b)
        svc.retract(db, ask.id, me)


def test_search_finds_the_words_and_names_the_record(db, me):
    firm, word = new_firm(db), _word()
    note = _note(db, me, firm.object_id, f"Der Rahmen bekommt {word.upper()}, matt.")
    hit, = message_search.search(db, f"{word} rahmen", me)
    assert (hit.message_id, hit.object_id, hit.type) == (note.id, firm.object_id, "organization")
    assert word.upper() in hit.snippet
    assert not message_search.search(db, f"{word} glänzend", me), "alle Wörter müssen vorkommen"
    assert not message_search.search(db, "%%%", me) and not message_search.search(db, "ab", me)   # (e)
    svc.retract(db, note.id, me)
    assert not message_search.search(db, word, me)                       # (c)


def test_search_respects_the_lock(db, me):
    firm, word, other = new_firm(db), _word(), new_person(db, "employee")
    _note(db, me, firm.object_id, word, viewers=[])
    assert message_search.search(db, word, me)
    assert not message_search.search(db, word, other)                    # (d)


def test_a_note_taken_back_is_no_knowledge_and_an_accepted_one_is_known_once(db, me, monkeypatch):
    firm, word = new_firm(db), _word()
    v = [math.sin(i + 1) for i in range(ai.EMBED_DIMS)]
    monkeypatch.setattr(ai, "embed_ready", lambda *a, **k: True)
    monkeypatch.setattr(ai, "embed", lambda *a, **k: v)
    note = _note(db, me, firm.object_id, word)
    h = log.event(db, "handgriff", firm.object_id, {"method": "POST", "path": "/api/v1/erp/messages",
                                                    "line": word, "talk": 1})
    log.event(db, "handgriff.done", firm.object_id, {"handgriff": h})
    db.flush()
    memory.catch_up(db, time.monotonic() + 30)
    assert db.get(AiMemory, ("handgriff", h)) is None                    # (f)

    def known() -> bool:
        return note.id in {f.ref_id for f in memory.search(db, word, actor=None, kinds=("note",), k=10_000)}
    assert known()
    svc.retract(db, note.id, me)
    assert not known()                                                   # (c)
