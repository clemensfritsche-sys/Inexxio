"""►►► **Alle Mails an einem Ort** (U86) – wer eine Mail sieht, wer sie als Aufgabe hat, von wo geantwortet wird. ◄◄◄

Die Regel: ist info@ beteiligt, sehen sie alle; ging sie nur an persönliche Adressen, nur diese Personen – auch kein
zweiter Admin. ``_finds`` fragt JEDE Stelle, an der eine Nachricht auftauchen kann."""

from __future__ import annotations

import inspect
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.domain.errors import Conflict, Forbidden, Rejected
from app.models import Mailbox, Message
from app.schemas.communication import MessageIn
from app.services import ai_tools, communication as comm, history, mail_place, mail_rest, message_search, tasks
from app.services import mailbox as mb
from tests.factories import by_gmail, new_person
from tests.test_mailbox import CH, COMPANY, _gmail

WORD = "Zwetschgenkuchen"


@pytest.fixture()
def house(db, monkeypatch):
    """info@ und zwei persönliche Postfächer: der Admin ``me`` und Mia; ``boss`` ist ein zweiter Admin ohne eigenes."""
    monkeypatch.setattr(mb, "company_address", lambda _db, _key: COMPANY)
    monkeypatch.setattr(mb, "_company_addresses", lambda _db: {COMPANY: 999999990})
    monkeypatch.setattr(mb, "ready", lambda: True)
    monkeypatch.setattr(mb, "send_after", lambda _db: None)
    w = SimpleNamespace(db=db, me=new_person(db, "admin", first_name="Max"), mia=new_person(db, "employee", first_name="Mia"),
                        boss=new_person(db, "admin"), office=new_person(db, "employee"))
    w.info = Mailbox(channel=CH, address=COMPANY, owner_object_id=w.me.object_id, token="x")
    w.mine = Mailbox(channel=f"u{w.me.object_id}", address=w.me.email, owner_object_id=w.me.object_id, token="x")
    w.hers = Mailbox(channel=f"u{w.mia.object_id}", address=w.mia.email, owner_object_id=w.mia.object_id, token="x")
    db.add_all([w.info, w.mine, w.hers])
    db.flush()
    w.kunde = new_person(db)
    return w


def _now(raw):
    raw["internalDate"] = str(int(datetime.now(timezone.utc).timestamp() * 1000))
    return raw


def _take(w, box, raw) -> Message:
    mb.ingest(w.db, box, _now(raw))
    return by_gmail(w.db, raw["id"])


def _tasks(w, who, place):
    out = tasks.view(w.db, who)
    return [t for group in out.model_dump().values() if isinstance(group, list) for t in group
            if isinstance(t, dict) and t.get("object_id") == place]


def _mine(w, place):
    """Wer diese Nachricht als Aufgabe hat: die Schlüssel, die ``tasks.mine`` je Person nennt."""
    found = [t for t in tasks._messages(w.db, [w.me, w.mia, w.boss, w.office]) if t.object_id == place]
    return found


def _finds(w, who, msg) -> list[str]:
    """Jede Stelle, an der ``who`` diese Nachricht (oder ihr Wort) findet."""
    out = []
    place = w.kunde.object_id
    for oid in (place, w.me.object_id, w.mia.object_id):
        page = history.page(w.db, oid, who, limit=50)
        if WORD in page.model_dump_json():
            out.append(f"verlauf:{oid}")
    if any(h.object_id for h in message_search.search(w.db, WORD, who)):
        out.append("suche")
    if WORD in ai_tools.history(w.db, who, place):
        out.append("ki")
    try:
        comm.readable(w.db, msg.id, who)
        out.append("lesen")
    except Rejected:
        pass
    if msg.personal is not None and _tasks(w, who, place):
        out.append("aufgabe")
    return out


# ─── Wer sie sieht ─────────────────────────────────────────────────────────────────────

def test_a_personal_mail_is_found_by_nobody_else(house):
    """►► Auch der zweite Admin nicht – nirgends; geöffnet findet sie jeder überall. ◄◄"""
    w = house
    msg = _take(w, w.mine, _gmail(w.kunde.email, to=w.me.email, subject=WORD, body=f"{WORD} im Text"))
    assert msg.personal == [w.me.object_id] and msg.channel == w.mine.channel
    mine = _finds(w, w.me, msg)
    assert {"suche", "ki", "lesen", "aufgabe", f"verlauf:{w.kunde.object_id}"} <= set(mine)
    for other in (w.boss, w.mia, w.office, ai_tools.reader()):
        assert _finds(w, other, msg) == [], other.role
    (hit,) = message_search.search(w.db, WORD, w.me)
    assert [p.object_id for p in hit.personal] == [w.me.object_id], "das Zeichen «Nur du» in der Suche"
    assert [p["object_id"] for p in _tasks(w, w.me, w.kunde.object_id)[0]["personal"]] == [w.me.object_id]
    comm.open_to_all(w.db, msg.id, w.me, False)
    assert message_search.search(w.db, WORD, w.me)[0].personal is None
    for other in (w.boss, w.mia, w.office):
        assert {"suche", "ki", "lesen", f"verlauf:{w.kunde.object_id}"} <= set(_finds(w, other, msg)), other.role
    assert _mine(w, w.kunde.object_id)[0].personal is None


def test_only_who_got_it_opens_it(house):
    w = house
    msg = _take(w, w.mine, _gmail(w.kunde.email, to=w.me.email, subject=WORD))
    for other in (w.boss, w.mia):
        with pytest.raises(Rejected):
            comm.open_to_all(w.db, msg.id, other, True)
    assert msg.personal


def test_the_whole_conversation_opens_and_the_next_mail_is_personal_again(house):
    w = house
    first = _take(w, w.mine, _gmail(w.kunde.email, to=w.me.email, subject=WORD))
    mine = _take(w, w.mine, _gmail(w.me.email, to=w.kunde.email, subject=f"Re: {WORD}", labels=("SENT",)))
    other = _take(w, w.mine, _gmail(new_person(w.db).email, to=w.me.email, subject=WORD))
    comm.open_to_all(w.db, first.id, w.me, True)
    assert (first.personal, mine.personal) == (None, None)
    assert other.personal == [w.me.object_id], "derselbe Betreff einer fremden Person bleibt zu"
    later = _take(w, w.mine, _gmail(w.kunde.email, to=w.me.email, subject=f"Re: {WORD}"))
    assert later.personal == [w.me.object_id]
    assert comm.load(w.db, [later.id], w.me)[0].house_before


@pytest.mark.parametrize("order", ["info zuerst", "ich zuerst"])
@pytest.mark.parametrize("to,cc,task", [("me", "info", "me"), ("info", "me", "haus"), ("both", "", "haus")])
def test_info_involved_everybody_sees_it_once(house, order, to, cc, task):
    """Eine Mail in zwei Postfächern ist EINE Nachricht – gleich, welches zuerst abgeholt wird."""
    w = house
    address = {"me": w.me.email, "info": COMPANY, "both": f"{COMPANY}, {w.me.email}", "": ""}
    raw = _gmail(w.kunde.email, to=address[to], cc=address[cc], subject=WORD)
    twin = dict(raw, id=raw["id"] + "b", threadId="anders")
    boxes = [w.info, w.mine] if order == "info zuerst" else [w.mine, w.info]
    a = _take(w, boxes[0], raw)
    b = _take(w, boxes[1], twin)
    assert a.id == b.id and a.personal is None and a.channel == CH
    assert {c.channel for c in mail_place.copies(w.db, [a.id])[a.id]} == {CH, w.mine.channel}
    assert "lesen" in _finds(w, w.office, a)
    (t,) = _mine(w, w.kunde.object_id)
    assert t.asked == (None if task == "haus" else (w.me.object_id,))


@pytest.mark.parametrize("first", ["info", "ich"])
def test_a_blind_copy_never_tells_and_never_hides(house, first):
    """Der Kopf nennt eine Blindkopie nicht: kommt sie auch bei info@ an, sehen sie alle; nur bei mir, nur ich."""
    w = house
    raw = _gmail(w.kunde.email, to="dritte@fremd.example", subject=WORD)
    alone = _take(w, w.mine, _gmail(w.kunde.email, to="dritte@fremd.example", subject=f"{WORD} allein"))
    assert alone.personal == [w.me.object_id] and not comm.load(w.db, [alone.id], w.me)[0].open
    boxes = [w.info, w.mine] if first == "info" else [w.mine, w.info]
    msg = _take(w, boxes[0], raw)
    _take(w, boxes[1], dict(raw, id=raw["id"] + "b"))
    assert msg.personal is None and msg.channel == CH


def test_both_of_us_one_message_one_task(house):
    w = house
    raw = _gmail(w.kunde.email, to=f"{w.me.email}, {w.mia.email}", subject=WORD)
    msg = _take(w, w.mine, raw)
    _take(w, w.hers, dict(raw, id=raw["id"] + "b"))
    assert msg.personal == sorted([w.me.object_id, w.mia.object_id])
    (t,) = _mine(w, w.kunde.object_id)
    assert set(t.asked) == {w.me.object_id, w.mia.object_id}
    assert _finds(w, w.boss, msg) == []
    _take(w, w.hers, _gmail(w.mia.email, to=w.kunde.email, cc=w.me.email, subject=f"Re: {WORD}", labels=("SENT",)))
    assert _mine(w, w.kunde.object_id) == [], "Mia hat geantwortet – auch für mich erledigt"


def test_a_plus_address_and_an_alias_are_ours(house, monkeypatch):
    w = house
    local, domain = w.me.email.split("@")
    plus = _take(w, w.mine, _gmail(w.kunde.email, to=f"{local}+shop@{domain}", subject=WORD))
    assert plus.personal == [w.me.object_id] and comm.load(w.db, [plus.id], w.me)[0].open
    alias = _take(w, w.info, _gmail(w.kunde.email, to=f"verkauf@{COMPANY.split('@')[1]}", subject="Alias"))
    assert alias.personal is None and alias.to_house


def test_undisclosed_recipients_mean_the_mailbox_it_lies_in(house):
    """«An: undisclosed recipients» nennt niemanden: gemeint ist das Postfach, in dem sie liegt – also eine Aufgabe."""
    w = house
    raw = _gmail(w.kunde.email, to="undisclosed-recipients:;", subject=WORD)
    msg = _take(w, w.mine, raw)
    assert msg.personal == [w.me.object_id] and comm.load(w.db, [msg.id], w.me)[0].open


def test_between_us_only_the_two_and_the_task_is_hers(house):
    """Ich schreibe Mia von Adresse zu Adresse: nur wir zwei; die Aufgabe hat Mia, ihre Antwort erledigt sie."""
    w = house
    raw = _gmail(w.me.email, to=w.mia.email, subject=WORD, labels=("SENT",))
    msg = _take(w, w.mine, raw)
    _take(w, w.hers, dict(raw, id=raw["id"] + "b", labelIds=["INBOX"]))
    assert msg.inbound and msg.personal == sorted([w.me.object_id, w.mia.object_id])
    assert _finds(w, w.boss, msg) == []
    (t,) = _mine(w, w.me.object_id)
    assert t.asked == (w.mia.object_id,)
    _take(w, w.hers, _gmail(w.mia.email, to=w.me.email, subject=f"Re: {WORD}", labels=("SENT",)))
    assert _mine(w, w.me.object_id) == []


def test_forwarding_to_info_hands_it_over(house):
    """Ich leite eine persönliche Mail an info@ weiter: meine Aufgabe ist erledigt, das Haus hat eine; die Mail selbst
    bleibt bei mir."""
    w = house
    msg = _take(w, w.mine, _gmail(w.kunde.email, to=w.me.email, subject=WORD))
    fwd = _take(w, w.mine, _gmail(w.me.email, to=COMPANY, subject=f"Fwd: {WORD}", body="Bitte übernehmen", labels=("SENT",)))
    assert msg.personal and fwd.personal is None and fwd.inbound
    assert not comm.load(w.db, [msg.id], w.me)[0].open and comm.load(w.db, [fwd.id], w.me)[0].open
    assert _finds(w, w.office, msg) == [f"verlauf:{w.me.object_id}", "suche"], "nur die Weiterleitung"


def test_a_house_answer_does_not_close_a_personal_mail(house):
    w = house
    msg = _take(w, w.mine, _gmail(w.kunde.email, to=w.me.email, subject=WORD))
    _take(w, w.info, _gmail(COMPANY, to=w.kunde.email, subject=f"Re: {WORD}", labels=("SENT",)))
    assert comm.load(w.db, [msg.id], w.me)[0].open


def test_a_personal_answer_closes_the_house_mail_and_says_so(house):
    """Antworte ich persönlich auf eine Mail an info@, ist sie erledigt – und die übrigen lesen, wer es war."""
    w = house
    msg = _take(w, w.info, _gmail(w.kunde.email, to=COMPANY, subject=WORD))
    ans = _take(w, w.mine, _gmail(w.me.email, to=w.kunde.email, subject=f"Re: {WORD}", labels=("SENT",)))
    assert ans.personal
    seen = comm.load(w.db, [msg.id], w.office)[0]
    assert not seen.open and seen.answered_apart == w.me.display_name
    assert comm.load(w.db, [msg.id], w.me)[0].answered_apart is None


def test_an_absence_note_settles_nothing(house):
    w = house
    msg = _take(w, w.mine, _gmail(w.kunde.email, to=w.me.email, subject=WORD))
    assert not mb.ingest(w.db, w.mine, _now(_gmail(w.me.email, to=w.kunde.email, subject=f"Re: {WORD}", labels=("SENT",),
                                                   Auto_Submitted="auto-replied")))
    assert comm.load(w.db, [msg.id], w.me)[0].open


def test_absent_the_task_goes_back_to_all(house, monkeypatch):
    w = house
    _take(w, w.info, _gmail(w.kunde.email, to=w.me.email, cc=COMPANY, subject=WORD))
    (before,) = _mine(w, w.kunde.object_id)
    monkeypatch.setattr(tasks, "_away", lambda _db, p: p.object_id == w.me.object_id)
    (t,) = _mine(w, w.kunde.object_id)
    assert before.asked == (w.me.object_id,) and t.asked is None and t.key == before.key


def test_absent_a_personal_mail_stays_personal(house, monkeypatch):
    w = house
    _take(w, w.mine, _gmail(w.kunde.email, to=w.me.email, subject=WORD))
    monkeypatch.setattr(tasks, "_away", lambda _db, _p: True)
    (t,) = _mine(w, w.kunde.object_id)
    assert t.personal == (w.me.object_id,)


# ─── Was hinausgeht ────────────────────────────────────────────────────────────────────

def _write(w, who, channel, **kw):
    return comm.create(w.db, MessageIn(channel=channel, to=[w.kunde.object_id], subject=WORD, body="x", **kw), who)


def test_only_i_send_from_my_address_and_only_we_see_it(house):
    w = house
    msg = _write(w, w.me, w.mine.channel)
    assert msg.personal == [w.me.object_id] and _finds(w, w.boss, msg) == []
    for other in (w.boss, w.mia):
        with pytest.raises(Rejected):
            _write(w, other, w.mine.channel)


def test_done_without_an_answer_stays_with_the_personal_mail(house):
    """«Erledigt ohne Antwort» und eine interne Frage zu einer persönlichen Mail tragen ihren Betreff – also dieselben
    Personen."""
    w = house
    msg = _take(w, w.mine, _gmail(w.kunde.email, to=w.me.email, subject=WORD))
    done = comm.create(w.db, MessageIn(channel="intern", about=[w.kunde.object_id], subject=WORD, body="erledigt",
                                       answers=msg.id), w.me)
    assert done.personal == [w.me.object_id] and _finds(w, w.boss, done) == []


def test_a_circular_never_leaves_a_personal_address(house):
    w = house
    with pytest.raises(Rejected) as e:
        _write(w, w.me, w.mine.channel, delivery="circular")
    assert e.value.field == "channel"


def test_a_paper_of_the_house_never_leaves_a_personal_address(house, monkeypatch):
    from tests.test_e13_schluss import house as operator
    from tests.test_gestellt_nicht_gesendet import _invoice
    w = house
    operator(w.db)
    w.me.competences = ["buero"]
    _, doc = _invoice(w.db, w.me)
    with pytest.raises(Rejected) as e:
        _write(w, w.me, w.mine.channel, documents=[doc.object_id])
    assert e.value.field == "channel"


def test_nothing_leaves_a_personal_mailbox_open(house):
    """Auch, was das ERP selbst schreibt: ohne Angabe gehört es der Person des Postfachs."""
    w = house
    msg = Message(sender_object_id=w.me.object_id, channel=w.mine.channel, subject=WORD, body="x",
                  at=datetime.now(timezone.utc), inbound=False)
    comm.write(w.db, msg, {"to": [w.kunde.object_id], "cc": [], "bcc": [], "about": []})
    assert msg.personal == [w.me.object_id]


def test_the_answer_leaves_from_the_address_that_was_asked(house):
    w = house
    own = _take(w, w.mine, _gmail(w.kunde.email, to=w.me.email, subject=WORD))
    both = _take(w, w.info, _gmail(w.kunde.email, to=f"{w.me.email}, {COMPANY}", subject="Beide"))
    assert comm.load(w.db, [own.id], w.me)[0].reply_channel == w.mine.channel
    seen = comm.load(w.db, [both.id], w.me)[0]
    assert seen.reply_channel == CH
    assert [p.object_id for p in seen.reply_all] == [w.kunde.object_id], "mir selbst antworte ich nicht"


# ─── Verbinden, trennen, Austritt ──────────────────────────────────────────────────────

def test_the_wrong_google_account_is_refused_naming_both(house):
    w = house
    said = mb._store(w.db, w.mine.channel, w.me, "privat@gmail.example", "t", "1")
    assert "privat@gmail.example" in said and w.me.email in said


def test_who_left_has_no_mailbox_anymore(house, monkeypatch):
    w = house
    monkeypatch.setattr(mb, "_token", lambda *_a, **_k: None)
    w.mia.role = "user"
    w.db.flush()
    assert mb._sync_box(w.db, w.hers.id, mb._ours(w.db), {}, None) == 0
    assert not w.hers.is_active and w.info.is_active


def test_an_expired_personal_mailbox_is_a_task_of_its_person_only(house):
    w = house
    w.hers.problem = "abgelaufen"
    w.db.flush()
    (t,) = [t for t in tasks._mailboxes(w.db) if t.object_id == w.mia.object_id]
    assert t.only == w.mia.object_id


# ─── Was nicht hierher gehört, und was übrig bleibt ────────────────────────────────────

def test_dismissed_it_is_empty_and_the_sender_stays_out(house):
    w = house
    msg = _take(w, w.mine, _gmail(w.kunde.email, to=w.me.email, subject=WORD, body=WORD))
    comm.dismiss(w.db, msg.id, w.me, True)
    assert not msg.is_active and WORD not in f"{msg.subject}{msg.body}{msg.quote}"
    raw = _gmail(w.kunde.email, to=w.me.email, subject="Noch eine")
    assert not mb.ingest(w.db, w.mine, _now(raw))
    assert mb.ingest(w.db, w.info, _now(_gmail(w.kunde.email, to=COMPANY, subject="An das Haus"))), "gilt nur für mein Postfach"


def test_dismissed_by_one_the_other_keeps_it(house):
    w = house
    msg = _take(w, w.mine, _gmail(w.kunde.email, to=f"{w.me.email}, {w.mia.email}", subject=WORD))
    comm.dismiss(w.db, msg.id, w.me, False)
    assert msg.is_active and msg.personal == [w.mia.object_id] and _finds(w, w.me, msg) == []


def test_the_house_mail_is_dismissed_by_the_admin_only(house):
    w = house
    msg = _take(w, w.info, _gmail(w.kunde.email, to=COMPANY, subject=WORD))
    with pytest.raises(Forbidden):
        comm.dismiss(w.db, msg.id, w.office, False)
    comm.dismiss(w.db, msg.id, w.boss, False)
    assert not msg.is_active
    with pytest.raises(Conflict):
        comm.dismiss(w.db, _write(w, w.me, CH).id, w.me, False)


class _Gmail:
    """Ein Gmail aus einer Liste – nur, was ``mail_rest`` fragt."""

    def __init__(self, *raws):
        self.raws = {r["id"]: r for r in raws}
        self.asked = []

    def __call__(self, _token, path, **params):
        self.asked.append((path, params))
        body = ({"messages": [{"id": i} for i in self.raws]} if path == "messages"
                else self.raws[path.split("/")[1]])
        return SimpleNamespace(status_code=200, json=lambda: body)


@pytest.fixture()
def rest(house, monkeypatch):
    def fill(*raws):
        gmail = _Gmail(*raws)
        monkeypatch.setattr(mb, "_get", gmail)
        return gmail
    monkeypatch.setattr(mb, "_access", lambda _mb: "tok")
    monkeypatch.setattr(mb, "company", lambda _db, key: object() if key == CH else None)
    monkeypatch.setattr(mail_rest.outside, "now", lambda *_a: None)
    house.fill = fill
    return house


def test_the_rest_is_what_the_erp_does_not_have(rest):
    w = rest
    letter = _gmail("news@shop.example", to=w.me.email, subject="Rabatt", labels=("INBOX", "CATEGORY_PROMOTIONS"))
    known = _gmail(w.kunde.email, to=w.me.email, subject=WORD)
    assert not mb.ingest(w.db, w.mine, _now(letter))
    _take(w, w.mine, known)
    w.fill(letter, known)
    before = w.db.query(Message).count()
    page = mail_rest.listing(w.db, w.mine.channel, w.me)
    assert [m.id for m in page.mails] == [letter["id"]] and w.db.query(Message).count() == before
    got = mail_rest.take(w.db, w.mine.channel, letter["id"], w.me, True)
    msg = w.db.get(Message, got.message_id)
    assert msg.personal == [w.me.object_id] and msg.subject == "Rabatt"
    assert mb.ingest(w.db, w.mine, _now(_gmail("news@shop.example", to=w.me.email, subject="Zwei",
                                                labels=("INBOX", "CATEGORY_PROMOTIONS")))), "künftig immer"


def test_a_dismissed_mail_can_be_taken_back(rest):
    w = rest
    raw = _gmail(w.kunde.email, to=w.me.email, subject=WORD, body="Text")
    first = _take(w, w.mine, raw)
    comm.dismiss(w.db, first.id, w.me, False)
    assert not mb.ingest(w.db, w.mine, raw), "von selbst kommt sie nicht wieder"
    w.fill(raw)
    assert [m.id for m in mail_rest.listing(w.db, w.mine.channel, w.me).mails] == [raw["id"]]
    got = mail_rest.take(w.db, w.mine.channel, raw["id"], w.me, False)
    assert got.message_id != first.id and w.db.get(Message, got.message_id).body == "Text"


def test_the_rest_is_read_by_its_person_only(rest):
    w = rest
    w.fill()
    for who, channel in ((w.boss, w.mine.channel), (w.mia, w.mine.channel), (w.office, CH)):
        with pytest.raises(Forbidden):
            mail_rest.listing(w.db, channel, who)
    assert mail_rest.listing(w.db, CH, w.boss).mails == []


def test_spam_is_text_without_links(rest):
    w = rest
    body = "Ihr Code 482913\nJetzt bestätigen <https://www.boese.example/x>"
    good = _gmail("bank@gut.example", to=w.me.email, subject="Bestätigung", body=body)
    bad = _gmail("x@boese.example", to=w.me.email, subject="Bestätigung", body=body, labels=("SPAM",))
    w.fill(good, bad)
    fine = mail_rest.detail(w.db, w.mine.channel, good["id"], w.me)
    assert fine.codes == ["482913"] and [(x.text, x.host) for x in fine.links] == [("Jetzt bestätigen", "boese.example")]
    spam = mail_rest.detail(w.db, w.mine.channel, bad["id"], w.me)
    assert spam.spam and spam.links == [] and spam.codes == [] and "https://" not in spam.body


def test_the_ai_has_no_way_to_the_rest():
    from app.services import handgriff
    assert not [o for o in handgriff.operations() if "/rest" in o.path or o.path.endswith("/original")]


# ─── Aus der unabhängigen Prüfung ─────────────────────────────────────────────────────

def _twin(raw, end="b", labels=None):
    """Dieselbe Mail, wie sie in einem zweiten Postfach liegt."""
    out = dict(raw, id=raw["id"] + end, threadId=raw["id"] + end)
    return dict(out, labelIds=list(labels)) if labels else out


def test_sent_as_another_address_is_never_lost(house):
    """«Senden als»: was unter «Gesendet» liegt, ist von uns – gleich mit welcher Adresse und in welchem Postfach."""
    w = house
    for box, sender in ((w.mine, COMPANY), (w.info, w.me.email), (w.info, "chef@privat.example"), (w.mine, "x@privat.example")):
        msg = _take(w, box, _gmail(sender, to=w.kunde.email, subject=f"{WORD} {sender} {box.channel}", labels=("SENT",)))
        assert msg is not None and not msg.inbound, (box.channel, sender)
        assert not comm.load(w.db, [msg.id], w.me)[0].open


def test_what_i_took_out_a_colleague_still_gets(house):
    """An mich, Mia als Blindkopie: ich nehme sie heraus – Mia bekommt sie trotzdem, und ich sie nicht zurück."""
    w = house
    raw = _gmail(w.kunde.email, to=w.me.email, subject=WORD)
    comm.dismiss(w.db, _take(w, w.mine, raw).id, w.me, False)
    assert _take(w, w.hers, _twin(raw)).personal == [w.mia.object_id]


def test_taken_out_it_does_not_come_back_through_a_colleague(house):
    w = house
    raw = _gmail(w.kunde.email, to=f"{w.me.email}, {w.mia.email}", subject=WORD)
    msg = _take(w, w.mine, raw)
    comm.dismiss(w.db, msg.id, w.me, True)
    _take(w, w.hers, _twin(raw))
    assert msg.personal == [w.mia.object_id]
    for first, second in ((w.hers, w.mine), (w.mine, w.hers)):     # «nie» gilt auch, wenn ihr Postfach sie bringt
        raw = _gmail(w.kunde.email, to=f"{w.me.email}, {w.mia.email}", subject=f"{WORD} {first.channel}")
        _take(w, first, raw)
        mb.ingest(w.db, second, _now(_twin(raw)))
        assert (by_gmail(w.db, raw["id"]) or by_gmail(w.db, raw["id"] + "b")).personal == [w.mia.object_id]


def test_opened_stays_open_whatever_a_stale_run_still_holds(house):
    """Ein zweiter Lauf mit der alten Liste im Speicher macht nichts wieder zu."""
    w = house
    raw = _gmail(w.kunde.email, to=w.me.email, subject=WORD)
    msg = _take(w, w.mine, raw)
    assert msg.personal
    w.db.execute(text("UPDATE messages SET personal = NULL WHERE id = :i"), {"i": msg.id})
    mb.ingest(w.db, w.hers, _now(_twin(raw)))
    w.db.flush()
    assert w.db.execute(text("SELECT personal FROM messages WHERE id = :i"), {"i": msg.id}).scalar() is None


def test_a_blind_copy_is_told_to_its_writer_only(house):
    w = house
    secret = new_person(w.db)
    for to, cc in ((w.mia.email, ""), (w.kunde.email, COMPANY)):
        msg = _take(w, w.mine, _gmail(w.me.email, to=to, cc=cc, subject=f"{WORD} {to}", labels=("SENT",), Bcc=secret.email))
        assert [p.object_id for p in comm.load(w.db, [msg.id], w.me)[0].bcc] == [secret.object_id]
        assert comm.load(w.db, [msg.id], w.mia)[0].bcc == []


def test_an_opened_mail_is_answered_by_the_house_except_by_its_person(house, monkeypatch):
    w = house
    monkeypatch.setattr(comm, "channels", lambda _db: [SimpleNamespace(key=CH, mail=True)])
    msg = _take(w, w.mine, _gmail(w.kunde.email, to=w.me.email, subject=WORD))
    comm.open_to_all(w.db, msg.id, w.me, False)
    assert [comm.load(w.db, [msg.id], who)[0].reply_channel for who in (w.me, w.mia)] == [w.mine.channel, CH]


def test_the_house_before_is_not_told_from_behind_a_lock(house):
    w = house
    before = _take(w, w.info, _gmail(w.kunde.email, to=COMPANY, subject=WORD))
    msg = _take(w, w.hers, _gmail(w.kunde.email, to=w.mia.email, subject=WORD))
    assert comm.load(w.db, [msg.id], w.mia)[0].house_before
    before.viewers = [w.office.object_id]
    w.db.flush()
    assert not comm.load(w.db, [msg.id], w.mia)[0].house_before


def test_without_a_subject_there_is_no_conversation_to_open(house):
    w = house
    a, b = (_take(w, w.mine, _gmail(w.kunde.email, to=w.me.email, subject="")) for _ in range(2))
    comm.open_to_all(w.db, a.id, w.me, True)
    assert a.personal is None and b.personal == [w.me.object_id]


def test_a_resent_personal_mail_leaves_no_trace_for_others(house):
    w = house
    msg = _write(w, w.me, w.mine.channel)
    for _ in range(3):
        mb._failed(w.db, msg, "Gmail 400")
    comm.resend(w.db, msg.id, w.me)
    w.db.flush()
    row = w.db.execute(text("SELECT object_id FROM log WHERE event = 'mail.resend' AND row_key = :k"), {"k": str(msg.id)}).one()
    assert row[0] is None


def test_a_signature_is_confirmed_by_the_house_or_not_at_all(house, monkeypatch):
    """Ist kein Postfach der Gesellschaft verbunden, geht die Bestätigung nicht von der persönlichen Adresse hinaus."""
    from app.services import acknowledge, newsletter, signing
    w = house
    link = SimpleNamespace(message_id=_write(w, w.me, w.mine.channel).id)
    doc = SimpleNamespace(id=1, object_id=100000001, art="Vertrag", viewers=None)
    sig = SimpleNamespace(person_object_id=w.kunde.object_id, name="K", signed_at=datetime.now(timezone.utc))
    monkeypatch.setattr(signing, "sign", lambda *_a: None)
    monkeypatch.setattr(signing.documents, "signatures_of", lambda *_a: {1: [sig]})
    sent = []
    monkeypatch.setattr(acknowledge, "send", lambda *_a, channel, **_k: sent.append(channel))
    for house_box in (None, CH):
        monkeypatch.setattr(newsletter, "sending_channel", lambda _db, box=house_box: box)
        signing.sign_by_link(w.db, link, doc, w.kunde.object_id, "x")
    assert sent == [CH]


def test_a_database_error_never_skips_a_mail(house, monkeypatch):
    w = house
    w.mine.history_id = "1"
    monkeypatch.setattr(mb, "_token", lambda *_a: "t")
    monkeypatch.setattr(mb, "_new_ids", lambda *_a: (["x1"], "2"))
    monkeypatch.setattr(mb, "_get", lambda *_a, **_k: SimpleNamespace(status_code=200, json=lambda: {"id": "x1"}))

    def locked(*_a, **_k):
        raise OperationalError("x", {}, Exception("deadlock detected"))
    monkeypatch.setattr(mb, "ingest", locked)
    with pytest.raises(OperationalError):
        mb._sync_one(w.db, w.mine, None)
    assert w.mine.history_id == "1"


def test_a_refused_own_mail_is_in_the_rest_and_can_be_taken(rest):
    """Mia als Absenderin, aber nicht über ihr «Gesendet» (Kalender, Scanner): von selbst nie, von Hand schon."""
    w = rest
    raw = _now(_gmail(w.mia.email, to=w.me.email, subject=WORD, labels=("INBOX",)))
    assert not mb.ingest(w.db, w.mine, raw)
    w.fill(raw)
    assert [m.id for m in mail_rest.listing(w.db, w.mine.channel, w.me).mails] == [raw["id"]]
    assert mail_rest.take(w.db, w.mine.channel, raw["id"], w.me, False).message_id


def test_dismissed_it_stands_in_my_rest_while_the_colleague_keeps_it(rest):
    w = rest
    raw = _gmail(w.kunde.email, to=f"{w.me.email}, {w.mia.email}", subject=WORD)
    msg = _take(w, w.mine, raw)
    comm.dismiss(w.db, msg.id, w.me, False)
    w.fill(raw)
    assert [m.id for m in mail_rest.listing(w.db, w.mine.channel, w.me).mails] == [raw["id"]]
    assert mail_rest.take(w.db, w.mine.channel, raw["id"], w.me, False).message_id == msg.id
    assert msg.personal == sorted([w.me.object_id, w.mia.object_id])


@pytest.mark.parametrize("url,host", [
    ("https://www.bank.example/x?a=1", "bank.example"), ("http://user@boese.example\\@bank.example/x", ""),
    ("https://bank.example@boese.example/", ""), ("https://boese.example\\.bank.example/", ""),
    ("https://b\u0430nk.example/", "xn--bnk-6cd.example"), ("https:///x", ""), ("https://[x/", "")])
def test_a_link_says_where_it_really_goes(url, host):
    assert mail_rest.host_of(url) == host


# ─── Wächter: jede Abfrage über Nachrichten kennt die Regel ────────────────────────────

def test_every_message_list_goes_through_the_one_rule():
    """Wer Nachrichten für jemanden sucht, fragt ``viewers.sql`` oder ``sees_message`` – eine neue Lesestelle fällt hier
    auf, statt still eine persönliche Mail zu zeigen."""
    import pathlib
    import app
    root = pathlib.Path(app.__file__).parent
    readers = {p.relative_to(root).as_posix() for p in root.rglob("*.py")
               if "FROM messages" in (s := p.read_text(encoding="utf-8")) or "JOIN messages" in s or "query(Message" in s}
    assert readers == {
        "services/communication.py",      # viewers.sql in page, sees_message in readable; der Rest rechnet Zustände
        "services/message_search.py",     # viewers.sql
        "services/memory.py",             # personal IS NULL
        "services/mailbox.py",            # Abgleich und Versand
        "services/mail_place.py",         # Orte
        "services/mail_rest.py",          # nur Nummern und Kennungen
        "services/site_stats_view.py",    # nur Absender von Anfragen der Website
        "services/unsent.py",             # nur, welche Papiere hinausgingen und ob es Kontakt gab – zeigt keine Mail
        "services/outbox.py",             # baut die Mail, die hinausgeht
        "services/mail_link.py",          # der Link der Kundschaft
        "services/wishes.py",             # readable (sees_message); sonst nur, welcher Auftrag aus einer Anfrage wurde
        "services/handgriff.py",          # der Vorschlag aus einer Mail: viewers.sql in open_at, sees_message in may
        "services/sender_read.py",        # liest im Takt für die KI, nie Vertrauliches; den Vorschlag zeigt handgriff.may
    }, "eine neue Lesestelle: gilt dort viewers.sql bzw. sees_message?"
    assert "sees_message" in inspect.getsource(comm.readable)
