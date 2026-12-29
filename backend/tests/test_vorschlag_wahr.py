"""►►► **Ein Vorschlag zeigt alles, führt nur aus, was der Mensch sah, und lügt die KI nicht an.** ◄◄◄

U52 (22.12.2026). Jeder Test trägt seine Bug-Form: was hier steht, ist vorher geschehen."""

from types import SimpleNamespace

import pytest

from app.domain.errors import Conflict, NotFound
from app.services import ai, ai_tools, handgriff, proposal_view
from tests.factories import new_person
from tests.test_ai_core import _Block, _Script, _answer, _ready
from tests.test_assistant import house  # noqa: F401 – die Fixture

MESSAGES = "/api/v1/erp/messages"


def _one(db, person, method, path, body, home=None):
    hid, out = handgriff.prepare(db, person, method=method, path=path, body=body, line="Probe",
                                 home=home or person.object_id)
    return hid, out


def _card(db, hid, person):
    return proposal_view.view(db, handgriff.load(db, [hid]), person)[0]


# ─── Was ein Vorschlag werden kann ─────────────────────────────────────────────────────

def test_no_dead_end_is_a_proposal():
    """Bug-Form: eine Vorschau oder ein Upload stand im Katalog – der Vorschlag führte nirgendwohin."""
    keys = {o.key for o in handgriff.operations()}
    assert not [k for k in keys if k.endswith(("/preview", "articles/{object_id}/check", "/attachments", "/chunks", "documents/read",
                                             "/model", "/connect", "/card-refunds"))]
    assert {"POST /api/v1/erp/documents", "POST /api/v1/erp/documents/compose"} <= keys


@pytest.mark.parametrize("key", [
    "POST /api/v1/erp/orders/{object_id}/invoice", "POST /api/v1/erp/orders/{object_id}/money/offer",
    "POST /api/v1/erp/orders/{object_id}/money/credit", "POST /api/v1/erp/orders/{object_id}/money/cancel",
    "POST /api/v1/erp/orders/{object_id}/money/reminder", "POST /api/v1/erp/articles/{object_id}/versions",
    "POST /api/v1/erp/templates/{object_id}/versions"])
def test_a_paper_opens_its_form(key):
    """Bug-Form: «Übernehmen» stellte ein Papier, das niemand gesehen hatte."""
    assert handgriff.opens(handgriff.operation(key), {}) == "form"


@pytest.mark.parametrize("key", [
    "POST /api/v1/erp/newsletter/{object_id}/invite", "POST /api/v1/erp/money/events/{event_id}/confirm",
    "POST /api/v1/erp/messages/{message_id}/resend", "POST /api/v1/erp/inquiries/held/{held_id}/release",
    "DELETE /api/v1/admin/companies/{object_id}", "DELETE /api/v1/erp/records/{object_id}/addresses/{address_id}",
    "POST /api/v1/erp/money/events/{event_id}/reverse", "POST /api/v1/erp/orders/{object_id}/finish/delivery",
    "POST /api/v1/erp/pay/companies/{object_id}/runs/{month}/file", "POST /api/v1/erp/documents/template"])
def test_what_the_card_cannot_show_is_never_taken_there(key):
    """Bug-Form: «Telefonnummer ergänzen» stand auf der Karte, und «Übernehmen» schickte eine Mail oder schloss
    die Firma – die Handlung trägt keinen Wert, also stand auch keiner da."""
    assert handgriff.opens(handgriff.operation(key), {}) == "form"


def test_an_empty_value_and_the_target_are_said(db, house):  # noqa: F811
    """Bug-Form: «Stichworte ergänzen» mit ``viewers: null`` – die Karte war leer, das Schloss danach weg. Ebenso
    fehlte, welcher Schritt oder Datensatz gemeint ist, wenn nur der Pfad es sagt."""
    from app.services import log
    boss, staff, firm = house

    def card(path, body, method="POST"):
        hid = log.event(db, "handgriff", firm.object_id, {"method": method, "path": path, "line": "Stichworte ergänzen",
                        "mcp": 1, "body": body}, kind="ai", actor=boss.object_id)
        db.flush()
        return {v.word: v.after for v in _card(db, hid, boss).values}
    lock = card(f"/api/v1/erp/documents/{staff.object_id}/viewers", {"viewers": None})
    assert lock["Nur sichtbar für"] == "alle (offen, ohne Schloss)" and "Schloss" in lock["Was geschieht"]
    assert lock["Datensatz"].startswith(str(staff.object_id))
    assert card(f"/api/v1/erp/orders/{firm.object_id}/steps/3/skip", {"reason": "x"})["Schritt"] == "3"


def test_what_goes_out_opens_the_composer(db, house):  # noqa: F811
    """Bug-Form: die Karte sagte «Übernehmen», und die Mail ging ungelesen hinaus. Auch eine Notiz
    öffnet dort, zum Ändern (U125); ein Kanal, den es nicht gibt, führt nie zum blinden Senden."""
    op = handgriff.operation(f"POST {MESSAGES}")
    assert {handgriff.opens(op, {"channel": c}) for c in ("note", "phone", "intern", "c100000001", "")} == {"draft"}
    boss, _staff, firm = house
    from app.services import log
    hid = log.event(db, "handgriff", firm.object_id, {
        "method": "POST", "path": MESSAGES, "line": "Mail", "mcp": 1,
        "body": {"channel": f"c{firm.object_id}", "to": [boss.object_id], "subject": "x", "body": "y"}},
        kind="ai", actor=boss.object_id)
    db.flush()
    with pytest.raises(Conflict) as no:
        handgriff.run(db, boss, hid)
    assert no.value.code == "in_draft"


def test_a_proposal_belongs_to_one_person(db, house):  # noqa: F811
    """Bug-Form: ein Vorschlag aus einer Mail (alt) stand für jedes Personal da. Ohne Gespräch und ohne Claude sieht
    ihn niemand, auch der Admin nicht."""
    from app.services import log
    boss, _staff, firm = house
    base = {"method": "PATCH", "path": f"/api/v1/erp/records/{firm.object_id}", "line": "x", "body": {}}
    mail = log.event(db, "handgriff", firm.object_id, {**base, "mail": 1}, kind="ai", actor=boss.object_id)
    own = log.event(db, "handgriff", firm.object_id, {**base, "mcp": 1}, kind="ai", actor=boss.object_id)
    db.flush()
    assert [h.id for h in handgriff.open_at(db, firm.object_id, boss)] == [own]
    assert [r.only for r in handgriff.open_where(db) if r.object_id == firm.object_id] == [boss.object_id]
    with pytest.raises(NotFound):
        handgriff.assert_may(db, mail, boss)


def test_open_and_changed_read_the_indexes(db):
    """Bug-Form: ``event IN (…)`` bzw. die Nummer als Text trafen keinen Index – bei 4'000 Vorschlägen dauerte jedes
    Öffnen eines Datensatzes Sekunden."""
    from sqlalchemy import text
    db.execute(text("SET LOCAL enable_seqscan = off"))
    # Auf der kleinen Tabelle des Testlaufs kostet der allgemeine Index gleich viel, und die Statistik entschied, welcher
    # gewinnt. Ohne ihn (nur in dieser Transaktion) zeigt sich, ob die Abfrage die eigenen Indizes treffen KANN.
    db.execute(text("DROP INDEX ix_log_event_at"))

    def plan(sql):
        return "\n".join(r[0] for r in db.execute(text(f"EXPLAIN {sql}")))
    found = plan(f"SELECT 1 FROM log h WHERE h.event = 'handgriff' AND h.id = 1 AND {handgriff.OPEN_SQL}")
    assert "ix_log_handgriff_done" in found and "ix_log_handgriff_dropped" in found, found
    found = plan("SELECT x.id FROM log x WHERE x.event = 'handgriff.changed' AND (x.payload ->> 'handgriff')::bigint = 1 "
                 "ORDER BY x.id DESC LIMIT 1")
    assert "ix_log_handgriff_changed" in found, found


# ─── Nichts fällt still weg ────────────────────────────────────────────────────────────

def test_an_unknown_field_is_refused_and_names_the_real_ones(db, house):  # noqa: F811
    """Bug-Form: die Route verwarf ``telefon`` still, der Vorschlag «gelang», und nichts geschah. Auch
    verschachtelt."""
    boss, staff, _firm = house
    path = f"/api/v1/erp/records/{staff.object_id}"
    hid, out = _one(db, boss, "PATCH", path, {"telefon": "+41 52 111 11 11"})
    assert hid is None and out.code == "unknown_field"
    assert "telefon" in out.detail and "phone" in out.detail
    _hid, deep = _one(db, boss, "POST", "/api/v1/erp/records", {
        "first_name": "A", "last_name": "B", "email": "a@example.test", "addresses": [{"strasse": "x"}]})
    assert deep.code == "unknown_field" and "addresses.0.strasse" in deep.detail


def test_an_unknown_filter_is_refused(db, house):  # noqa: F811
    """Bug-Form: «?status=offen» fiel weg, und die KI hielt die ganze Liste für die offenen."""
    boss, *_ = house
    out = handgriff.look("/api/v1/erp/orders", {"status": "offen"}, viewer=boss, db=db)
    assert out.status == 400 and "status" in out.detail
    assert handgriff.look("/api/v1/erp/orders", {}, viewer=boss, db=db).ok


def test_a_field_called_title_is_in_the_schema():
    """Bug-Form: die Überschrift des Schemas wurde entfernt – und mit ihr jedes FELD namens «title»."""
    order = handgriff.operation("POST /api/v1/erp/orders").schema["properties"]
    assert "title" in order and isinstance(order["title"], dict)
    assert "title" not in {k for k, v in order["title"].items() if isinstance(v, str)}


def test_search_finds_everyday_words_and_never_breaks():
    """Bug-Form: bei Gleichstand verglich die Sortierung zwei Handlungen und brach ab."""
    found = [o.key for o in handgriff.find("Wareneingang")]
    assert any("/pieces" in k for k in found), found
    for words in ("ändern", "e", "auftrag person artikel stück", ""):
        handgriff.find(words, limit=500)


# ─── Die Karte ─────────────────────────────────────────────────────────────────────────

def test_the_card_shows_every_value_in_words(db, house):  # noqa: F811
    """Bug-Form: Listen waren unsichtbar («An», «Dokumente»), Datensätze nur Nummern, ab acht Werten war Schluss."""
    boss, staff, firm = house
    hid, out = _one(db, boss, "POST", MESSAGES, {
        "channel": "note", "about": [firm.object_id, staff.object_id], "subject": "Kran 3", "body": "Quietscht",
        "viewers": []}, firm.object_id)
    assert hid, out.detail
    card = _card(db, hid, boss)
    seen = {v.word: v.after for v in card.values}
    assert str(firm.object_id) in seen["Betrifft"] and staff.display_name in seen["Betrifft"]
    assert seen["Text"] == "Quietscht" and seen["Nur sichtbar für"] == "nur ich"
    assert card.mail and card.mail.subject == "Kran 3" and card.opens == "draft"


def test_a_message_settles_its_proposal_exactly_once(db, house):  # noqa: F811
    """Bug-Form: speichern und «erledigt» waren zwei Aufrufe – riss die Verbindung dazwischen ab, stand die Notiz da und
    der Vorschlag war offen: beim zweiten Mal gab es sie doppelt."""
    from app.models import Message
    from app.routers.communication import create
    from app.schemas.communication import MessageIn
    boss, _staff, firm = house
    hid, out = handgriff.prepare(db, boss, method="POST", path=MESSAGES, line="Probe", home=firm.object_id, mcp=1,
                                 body={"channel": "note", "about": [firm.object_id], "body": "Quietscht"})
    assert hid, out.detail

    def save(text):
        return create(MessageIn(channel="intern", about=[firm.object_id], body=text), proposal=hid, db=db, user=boss)
    made = save("Quietscht laut")
    assert made.body == "Quietscht laut" and handgriff.get(db, hid).done is not None
    count = db.query(Message).filter(Message.body.like("Quietscht%")).count()
    with pytest.raises(Conflict):
        save("Quietscht nochmals")
    assert db.query(Message).filter(Message.body.like("Quietscht%")).count() == count


def test_what_is_missing_is_said(db, house):  # noqa: F811
    """Bug-Form: «noch unvollständig» wusste nur die KI. Ohne Maske entsteht keine Karte, die niemand ergänzen kann."""
    boss, staff, _firm = house
    hid, _out = _one(db, boss, "POST", "/api/v1/erp/records", {"first_name": "Lea", "last_name": "Muster"})
    card = _card(db, hid, boss)
    assert card.opens == "draft" and card.missing and "phone" in card.missing_fields
    none, out = _one(db, boss, "POST", f"/api/v1/erp/records/{staff.object_id}/addresses", {"city": "Wängi"})
    assert none is None and handgriff.incomplete(out)


def test_an_order_stands_at_its_person(db, house):  # noqa: F811
    boss, *_ = house
    kunde = new_person(db, "user")
    assert handgriff._body_target({"party": kunde.object_id}) == kunde.object_id


# ─── Die KI ────────────────────────────────────────────────────────────────────────────

def test_only_the_last_word_is_the_answer(db, monkeypatch):
    """Bug-Form: «Ich schaue nach …» aus jedem Zwischenschritt stand mit in der Antwort."""
    staff = new_person(db, "employee")
    call = _Block(type="tool_use", id="t1", name="find", input={"q": "x"})
    _ready(monkeypatch, _Script(
        _answer(stop="tool_use", content=[_Block(type="text", text="Ich schaue nach."), call]),
        _answer(content=[_Block(type="text", text="Kran 3 ist frei.")])))
    assert ai.converse(db, task="talk", actor=staff, system="s", schema=None, content=[],
                       tools=ai_tools.tools_for(db)) == "Kran 3 ist frei."


def test_a_cut_answer_says_so(db, monkeypatch):
    staff = new_person(db, "employee")
    _ready(monkeypatch, _Script(_answer(stop="max_tokens", content=[_Block(type="text", text="Erstens")])))
    got = ai.converse(db, task="talk", actor=staff, system="s", schema=None, content=[])
    assert got.startswith("Erstens") and ai.CUT_OFF in got


def test_a_long_result_says_what_is_missing():
    """Bug-Form: bei 8000 Zeichen war still Schluss – die KI hielt den Rest für nicht vorhanden."""
    assert ai.cut("x" * ai.TOOL_TEXT) == "x" * ai.TOOL_TEXT
    assert "Abgeschnitten: 5 von" in ai.cut("x" * (ai.TOOL_TEXT + 5))


def test_a_refusal_is_an_error_for_the_ai(db):
    """Bug-Form: «Geht nicht …» kam als gewöhnliches Ergebnis – die KI meldete Erfolg."""
    staff = new_person(db, "employee")
    tools = ai_tools.erp_tools(db, staff, home=staff.object_id, source=("talk", 0))
    block = SimpleNamespace(id="t1", name="abrufen", input={"pfad": "/api/v1/gibt/es/nicht"})
    assert ai._use({t.name: t for t in tools}, block)["is_error"] is True


def test_an_overloaded_provider_is_asked_again(db, monkeypatch):
    """Bug-Form: einmal ausgelastet, und die Antwort fiel aus. Ein anderer Fehler wird nicht wiederholt."""
    class Busy(Exception):
        status_code = 529

    monkeypatch.setattr(ai._time, "sleep", lambda s: None)
    calls, steps = [], []

    def turn(_rest=0.0, exc=Busy):
        calls.append(1)
        if len(calls) < 3:
            raise exc()
        return "da"
    spec = ai.TASKS["talk"]
    end = ai._time.monotonic() + 200
    assert ai._tried(turn, spec, end, steps.append) == "da"
    assert len(calls) == 3 and steps == [ai.AGAIN_STEP] * 2
    calls.clear()
    with pytest.raises(ValueError):
        ai._tried(lambda _rest: turn(exc=ValueError), spec, end, None)
    assert len(calls) == 1


def test_an_overload_in_the_middle_of_the_answer_counts():
    """Bug-Form: bricht der Stream ab, trägt die Ausnahme Status 200 – sie galt als «weist die Anfrage ab (200)»
    und wurde nie wiederholt."""
    class Broken(Exception):
        status_code = 200

        def __init__(self, kind):
            self.body = {"type": "error", "error": {"type": kind}}
    busy = Broken("overloaded_error")
    assert ai._overloaded(busy) and ai.status_of(busy) == 529 and "200" not in ai.problem_of(busy)
    assert ai.status_of(Broken("rate_limit_error")) == 429


def test_no_past_decision_steers_the_answer():
    """Bug-Form: «früher so entschieden, richte dich danach» – ein alter Fall übersteuerte den Datensatz."""
    from app.services import memory, talk
    assert not hasattr(memory, "as_prompt") and "richte dich danach" not in talk.AUFTRAG


def test_a_choice_is_said_in_its_word():
    """Bug-Form (27.12.2026): die Karte einer Anlage sagte «Die Klasse: vehicle»."""
    assert proposal_view.word(None, "asset_class") == "Klasse"
    assert proposal_view._choice("asset_class", "vehicle") == "Motorfahrzeug"
