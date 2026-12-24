"""►►► **Spam aus dem Formular – aussortiert, nicht gelöscht** (``services/spam``). ◄◄◄

Jede Prüfung nennt ihre Bug-Form.
"""

from types import SimpleNamespace

import pytest

from app.domain.errors import Conflict
from app.models import Message, UserProfile
from app.services import ai, people, spam, tasks
from app.services import inquiry as svc
from tests import test_contact
from tests.test_contact import CHANNEL, FIRM, JSON, form, inquiries
from tests.support import after_save

world = test_contact.world


@pytest.fixture
def spammy(world, monkeypatch):
    """Die KI hält jede Anfrage für Spam; die Gesellschaft gibt es."""
    monkeypatch.setattr(spam, "screen", lambda _db, _inq: spam.Finding("Werbung ohne Bezug."))
    monkeypatch.setattr(spam, "sites", SimpleNamespace(
        by_object_id=lambda _db, oid: SimpleNamespace(object_id=oid)))
    return world


def _post(world, **extra) -> dict:
    data = form(**extra)
    res = world.client.post("/api/v1/contact", data=data, headers=JSON)
    assert res.status_code == 200 and res.json()["ok"] is True, res.text
    return data


def test_spam_creates_nothing_but_is_held_at_the_company(spammy):
    """Bug-Form: Spam legte eine Person «Werbebot» an, eine offene Nachricht – und schickte
    eine Bestätigung an eine fremde Adresse."""
    data = _post(spammy, message="Hi, kam dashur të di çmimin tuaj")
    after_save(spammy.db)
    assert spammy.db.query(UserProfile).filter(UserProfile.email == data["email"]).first() is None
    assert spammy.sent == []
    (held,) = [h for h in spam.open_held(spammy.db, FIRM) if h.payload["email"] == data["email"]]
    assert held.payload["message"] == "Hi, kam dashur të di çmimin tuaj"
    assert held.payload["reason"] == "Werbung ohne Bezug."


def test_held_is_a_task_until_someone_decides(spammy):
    """Bug-Form: eine aussortierte Anfrage geriet in Vergessenheit – niemand sah sie."""
    data = _post(spammy)
    (held,) = [h for h in spam.open_held(spammy.db, FIRM) if h.payload["email"] == data["email"]]
    keys = {t.key: t for t in tasks.collect(spammy.db)}
    task = keys[f"held:{held.id}"]
    assert (task.object_id, task.part) == (FIRM, "aussortiert")
    spam.discard(spammy.db, held.id)
    assert f"held:{held.id}" not in {t.key for t in tasks.collect(spammy.db)}
    assert held.id not in [h.id for h in spam.open_held(spammy.db, FIRM)]


def test_no_spam_creates_the_inquiry_as_if_it_just_came(spammy):
    """«Kein Spam»: dieselbe Stelle wie das Formular (``inquiry.record``) – Person, offene
    Nachricht unter «Anfrage», Bestätigung. Bug-Form: eine verwechselte echte Anfrage war weg."""
    data = _post(spammy, name="Anna Muster")
    (held,) = [h for h in spam.open_held(spammy.db, FIRM) if h.payload["email"] == data["email"]]
    message_id = spam.release(spammy.db, held.id)
    after_save(spammy.db)
    (msg,) = inquiries(spammy.db, data["email"])
    assert msg.id == message_id and msg.channel == CHANNEL and msg.subject == svc.SUBJECT
    assert len(spammy.sent) == 1, "die Bestätigung geht jetzt hinaus"
    confirmation = spammy.db.get(Message, spammy.sent[0])
    assert confirmation.subject != svc.SUBJECT, "die Bestätigung erledigt die Anfrage nicht"


def test_one_decision_per_held_inquiry(spammy):
    """Bug-Form: zwei Klicks legten die Anfrage zweimal an (oder «Spam» nach «Kein Spam»)."""
    data = _post(spammy)
    (held,) = [h for h in spam.open_held(spammy.db, FIRM) if h.payload["email"] == data["email"]]
    spam.release(spammy.db, held.id)
    with pytest.raises(Conflict):
        spam.release(spammy.db, held.id)
    with pytest.raises(Conflict):
        spam.discard(spammy.db, held.id)


def test_without_ai_every_inquiry_goes_through(world, monkeypatch):
    """Im Zweifel kein Spam: keine KI, ein Fehler, eine unbrauchbare Antwort – die Anfrage
    kommt an. Bug-Form: ein Ausfall der KI verschluckte echte Anfragen."""
    monkeypatch.setattr(ai, "ask", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("weg")))
    data = _post(world)
    assert len(inquiries(world.db, data["email"])) == 1
    monkeypatch.setattr(ai, "ask", lambda *a, **k: None)
    data = _post(world)
    assert len(inquiries(world.db, data["email"])) == 1


def test_the_verdict_of_the_ai_decides(world, monkeypatch):
    """Was die KI sagt, gilt – «kein Spam» geht durch, «Spam» wird aussortiert."""
    monkeypatch.setattr(ai, "ask", lambda *a, **k: spam.Verdict(spam=False, reason="Kunde"))
    assert spam.screen(world.db, svc.Inquiry(name="A", email="a@b.ch", message="Kran?")) is None
    monkeypatch.setattr(ai, "ask", lambda *a, **k: spam.Verdict(spam=True, reason=" Bot  "))
    assert spam.screen(world.db, svc.Inquiry(name="A", email="a@b.ch", message="x")).reason == "Bot"


def _held_once(world, monkeypatch, **extra) -> dict:
    """Eine Anfrage, die die KI aussortiert – danach sagt die KI «kein Spam» (sie urteilt nicht
    jedes Mal gleich)."""
    monkeypatch.setattr(ai, "ask", lambda *a, **k: spam.Verdict(spam=True, reason="Bot"))
    data = _post(world, **extra)
    monkeypatch.setattr(ai, "ask", lambda *a, **k: spam.Verdict(spam=False, reason="Kunde"))
    return data


def test_a_held_sender_stays_held_even_if_the_ai_changes_its_mind(world, monkeypatch):
    """Bug-Form: ein aussortierter Bot kam wenige Minuten später
    mit demselben Text durch – Person, offene Nachricht, Bestätigung an
    eine fremde Adresse."""
    data = _held_once(world, monkeypatch)
    _post(world, email=data["email"].upper(), message="Hola, quería saber tu precio.")
    assert inquiries(world.db, data["email"]) == []
    held = [h for h in spam.open_held(world.db, FIRM) if h.payload["email"].lower() == data["email"].lower()]
    assert len(held) == 2 and "gleicher Absender" in held[0].payload["reason"]


def test_same_name_and_firm_stay_held_under_a_new_address(world, monkeypatch):
    """Bug-Form: derselbe Bot (Name «Werbebot», Firma «google») mit jeder Anfrage unter einer
    neuen Adresse."""
    _held_once(world, monkeypatch, name="Werbebot", company="google")
    data = _post(world, name=" werbebot ", company="Google")
    assert inquiries(world.db, data["email"]) == []


def test_a_name_alone_or_a_released_sender_is_not_held(world, monkeypatch):
    """Gegenprobe: ohne Firma reicht der Name nicht (zwei echte «Anna Muster»), und wer «Kein
    Spam» bekam, wird wieder von der KI beurteilt."""
    _held_once(world, monkeypatch, name="Anna Muster", company="")
    data = _post(world, name="Anna Muster", company="")
    assert len(inquiries(world.db, data["email"])) == 1
    first = _held_once(world, monkeypatch)
    (held,) = [h for h in spam.open_held(world.db, FIRM) if h.payload["email"] == first["email"]]
    monkeypatch.setattr(spam, "sites", SimpleNamespace(
        by_object_id=lambda _db, oid: SimpleNamespace(object_id=oid)))
    spam.release(world.db, held.id)
    _post(world, email=first["email"])
    assert len(inquiries(world.db, first["email"])) == 2


def _bot(world, monkeypatch, n: int) -> list[dict]:
    """Derselbe Bot n-mal – Name und Firma gleich, jedes Mal eine neue Adresse (wie in Produktion)."""
    monkeypatch.setattr(ai, "ask", lambda *a, **k: spam.Verdict(spam=True, reason="Bot"))
    return [_post(world, name="Werbebot", company="google") for _ in range(n)]


def _bot_held(world) -> list:
    return [h for h in spam.open_held(world.db, FIRM) if h.payload.get("name") == "Werbebot"]


def test_one_sender_is_one_group_and_one_task(world, monkeypatch):
    """Bug-Form (Produktion, 02.12.2026): ein Bot schickte 170 Anfragen am Tag – 275 Zeilen unter
    «Aussortiert» und 275 Aufgaben in «zu tun» für einen einzigen Absender."""
    _bot(world, monkeypatch, 3)
    held = _bot_held(world)
    assert len(held) == 3
    (group,) = [g for g in spam.by_sender(held)]
    assert [h.id for h in group] == [h.id for h in held]
    keys = [t.key for t in tasks.collect(world.db) if t.part == "aussortiert"
            and t.key.split(":")[1] in {str(h.id) for h in held}]
    assert keys == [f"held:{held[-1].id}"]        # eine Aufgabe, an der ältesten
    from app.routers import spam as route
    groups = [g for g in route.read_held(company=FIRM, db=world.db, actor=None)
              if g.items[0].name == "Werbebot"]
    assert [g.count for g in groups] == [3]


def test_spam_counts_for_the_sender_and_later_ones_are_dropped_silently(world, monkeypatch):
    """«Spam» einmal – alle offenen dieses Absenders sind entschieden, und was danach von derselben
    E-Mail kommt, steht nur noch im Log (nie zur Prüfung, nie eine Aufgabe, nie eine Person). Bug-Form: jede neue
    Anfrage des Bots wäre wieder unter «Aussortiert» gelandet."""
    _bot(world, monkeypatch, 3)
    first = _bot_held(world)[0]
    assert spam.discard(world.db, first.id) == 3
    assert _bot_held(world) == []
    monkeypatch.setattr(ai, "ask", lambda *a, **k: spam.Verdict(spam=False, reason="Kunde"))
    later = _post(world, name="Werbebot", company="google", email=first.payload["email"])
    assert _bot_held(world) == [] and inquiries(world.db, later["email"]) == []
    from sqlalchemy import text
    auto = world.db.execute(text(
        "SELECT count(*) FROM log WHERE event = 'inquiry.discarded' AND payload ->> 'auto' = 'true'")).scalar()
    assert auto == 1
    assert not [t for t in tasks.collect(world.db) if t.part == "aussortiert"
                and t.key == f"held:{first.id}"]


def test_spam_for_one_sender_leaves_another_open(world, monkeypatch):
    """Gegenprobe: «Spam» für den Bot entscheidet nicht über eine andere aussortierte Anfrage."""
    _bot(world, monkeypatch, 2)
    other = _post(world, name="Anna Muster", company="Muster AG")
    spam.discard(world.db, _bot_held(world)[0].id)
    left = [h for h in spam.open_held(world.db, FIRM) if h.payload["email"] == other["email"]]
    assert len(left) == 1


def test_no_spam_counts_for_the_sender(world, monkeypatch):
    """«Kein Spam» einmal – alle offenen Anfragen dieses Absenders werden angelegt, je mit
    Bestätigung, je genau ein Entscheid. Bug-Form: «Kein Spam» galt nur für eine Anfrage – der
    Rest blieb unter «Aussortiert» und in «zu tun»."""
    monkeypatch.setattr(spam, "sites", SimpleNamespace(
        by_object_id=lambda _db, oid: SimpleNamespace(object_id=oid)))
    sent = len(world.sent)
    _bot(world, monkeypatch, 3)
    held = _bot_held(world)
    message = spam.release(world.db, held[0].id)
    after_save(world.db)
    assert _bot_held(world) == []
    made = [m for e in (h.payload["email"] for h in held) for m in inquiries(world.db, e)]
    assert len(made) == 3 and message in {m.id for m in made}
    assert len(world.sent) - sent == 3, "je Anfrage eine Bestätigung"
    from sqlalchemy import text
    decided = world.db.execute(text(
        "SELECT count(*) FROM log WHERE event = 'inquiry.released' "
        "AND (payload ->> 'held')::bigint = ANY(:ids)"), {"ids": [h.id for h in held]}).scalar()
    assert decided == 3, "je Anfrage genau ein Entscheid"
    for h in held:
        with pytest.raises(Conflict):
            spam.release(world.db, h.id)


def test_no_spam_clears_a_sender_who_was_spam_and_spam_flips_it_back(world, monkeypatch):
    """Wer als Spam entschieden war und dann «Kein Spam» bekommt, wird wieder von der KI beurteilt;
    ein späteres «Spam» hält ihn wieder fest. Bug-Form: ``seen`` fand die alte Spam-Entscheidung und
    verwarf jede weitere Anfrage des Absenders still – für immer."""
    monkeypatch.setattr(spam, "sites", SimpleNamespace(
        by_object_id=lambda _db, oid: SimpleNamespace(object_id=oid)))
    mail = _bot(world, monkeypatch, 1)[0]["email"]
    spam.discard(world.db, _bot_held(world)[0].id)
    probe = svc.Inquiry(name="Werbebot", company="google", email=mail, message="x")
    assert spam.seen(world.db, probe).auto
    # Die KI irrte – derselbe Absender schreibt echt, landet unter «Aussortiert»; ein Mensch sagt
    # «Kein Spam».
    with monkeypatch.context() as m:
        m.setattr(spam, "seen", lambda _db, _inq: None)
        _post(world, name="Werbebot", company="google")
    (open_one,) = _bot_held(world)
    spam.release(world.db, open_one.id)
    assert spam.seen(world.db, probe) is None, "nach «Kein Spam» nicht mehr festgehalten"
    monkeypatch.setattr(ai, "ask", lambda *a, **k: spam.Verdict(spam=False, reason="Kunde"))
    later = _post(world, name="Werbebot", company="google")
    assert len(inquiries(world.db, later["email"])) == 1
    # Ein späteres «Spam» hält ihn wieder fest.
    probe.email = _bot(world, monkeypatch, 1)[0]["email"]
    spam.discard(world.db, _bot_held(world)[0].id)
    found = spam.seen(world.db, probe)
    assert found is not None and found.auto


def test_name_and_firm_alone_never_drop_an_inquiry_silently(world, monkeypatch):
    """Gleich heissen können zwei: unter neuer Adresse steht die Anfrage zur Prüfung da, auch wenn dieser
    Name mit dieser Firma schon als «Spam» entschieden ist."""
    _bot(world, monkeypatch, 1)
    spam.discard(world.db, _bot_held(world)[0].id)
    later = _post(world, name="Werbebot", company="google")
    assert [h.payload["email"] for h in _bot_held(world)] == [later["email"]]


def test_a_known_person_is_never_dropped_silently(world, monkeypatch):
    """Wer im ERP schon eine Person ist, dessen Anfrage steht immer zur Prüfung da – auch nach einem «Spam» zu
    derselben Adresse."""
    known = _held_once(world, monkeypatch)
    (held,) = [h for h in spam.open_held(world.db, FIRM) if h.payload["email"] == known["email"]]
    spam.discard(world.db, held.id)
    probe = svc.Inquiry(name="Anna Muster", email=known["email"], message="Kran?")
    assert spam.seen(world.db, probe).auto, "Gegenprobe: eine unbekannte Adresse wird verworfen"
    people.ensure(world.db, known["email"], "Anna Muster")
    assert spam.seen(world.db, probe).auto is False
    _post(world, email=known["email"])
    assert len([h for h in spam.open_held(world.db, FIRM) if h.payload["email"] == known["email"]]) == 1


def test_a_known_person_never_stands_in_the_group_of_another(world, monkeypatch):
    """«Spam» für einen Absender entscheidet nie die Anfrage einer Person im ERP mit, die gleich heisst."""
    _bot(world, monkeypatch, 1)
    known = form()["email"]
    people.ensure(world.db, known, "Werbebot")
    _post(world, name="Werbebot", company="google", email=known)
    other = next(h for h in _bot_held(world) if h.payload["email"] != known)
    assert spam.discard(world.db, other.id) == 1
    assert [h.payload["email"] for h in _bot_held(world)] == [known]
