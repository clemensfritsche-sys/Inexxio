"""►►► **Die Richtung einer Nachricht ist eine Tatsache der Nachricht** – nicht der Rolle
ihres Absenders (``messages.inbound``). ◄◄◄

Dazu, was daran hängt: wer eine automatische Mail schreibt (die Gesellschaft), woran eine
Mail sich selbst wiedererkennt (ihre Kennung, vergeben bevor sie geht) und was eine Antwort
ist (nur, was auch draussen ankam). Jede Prüfung nennt ihre Bug-Form.
"""

import base64
import email
import importlib.util
import time
from pathlib import Path

import pytest
from datetime import datetime, timezone
from types import SimpleNamespace

from sqlalchemy import text

from app.domain import communication as dc
from app.models import Message, UserProfile
from app.schemas.communication import MessageIn
from app.services import communication as comm
from app.services import mailbox as mb
from app.services import mail_parse
from tests import test_mailbox
from tests.test_mailbox import CH, COMPANY, _gmail, _one, _person
from tests.factories import post_office

world = test_mailbox.world     # dieselbe Bühne: Postfach, Mitarbeiter, eigene Adresse


def _row(db, raw) -> Message:
    return db.query(Message).filter(Message.gmail_id == raw["id"]).one()


def test_a_colleague_writing_from_a_private_address_writes_to_us(world, monkeypatch):
    """Bug-Form: ein Mitarbeiter schreibt von seiner privaten Adresse an das Postfach – die
    Mail stand als «von uns» da, war nie offen, und «Antworten» hatte niemanden im «An»."""
    db, staff, box = world
    post_office(db, monkeypatch)
    raw = _gmail(f"{staff.display_name} <{staff.email}>", to=COMPANY, subject="Frage zum Kran")
    assert mb.ingest(db, box, raw)
    out = _one(db, raw["id"])
    assert out.sender.object_id == staff.object_id
    assert not out.ours and out.open, "kam von aussen – also an uns, also offen"
    assert staff.object_id in [p.object_id for p in out.reply_all]
    reply = comm.create(db, MessageIn(channel=CH, to=[staff.object_id],
                                      subject=out.reply_subject, body="Antwort"), staff)
    assert not reply.inbound
    assert comm.answered(db, [out.id]) == {out.id}, "die Antwort nach aussen erledigt sie"
    # Bug-Form: die Antwort an die private Adresse galt selbst als «offen» (ein Mitarbeiter
    # im «An» = eine Bitte an uns) – und stand in «zu tun».
    mine = comm.load(db, [reply.id])[0]
    assert mine.ours and not mine.open
    assert not any(t.place == staff.object_id for t in comm.open_threads(db))


def test_what_a_colleague_writes_in_the_erp_is_ours(world):
    """Die Gegenprobe: im ERP geschrieben, über das Postfach hinaus – von uns, nie offen."""
    db, staff, _box = world
    lea = _person(db)
    msg = comm.create(db, MessageIn(channel=CH, to=[lea.object_id], subject="Offerte",
                                    body="Anbei"), staff)
    out = comm.load(db, [msg.id])[0]
    assert out.ours and not out.open and not msg.inbound


def test_a_reply_that_never_went_out_answers_nothing(world):
    """Bug-Form: eine Antwort, die noch wartete oder an der Gmail aufgab, galt als Antwort –
    die Anfrage verschwand aus «offen», der Kunde bekam nie etwas."""
    db, staff, box = world
    lea = _person(db)
    raw = _gmail(f"Lea <{lea.email}>", to=COMPANY, subject="Liefertermin?")
    assert mb.ingest(db, box, raw)
    asked = _row(db, raw)
    reply = comm.create(db, MessageIn(channel=CH, to=[lea.object_id],
                                      subject="Re: Liefertermin?", body="Freitag"), staff)
    reply.outgoing = True
    db.flush()
    assert comm.answered(db, [asked.id]) == set(), "wartet noch – erreicht niemanden"
    mb._give_up(db, reply, "Gmail hat sie abgewiesen (400).")
    db.flush()
    assert not reply.outgoing
    assert comm.answered(db, [asked.id]) == set(), "aufgegeben – erreicht niemanden"


def test_a_sent_mail_carries_gmails_id_and_is_never_fetched_again(world, monkeypatch):
    """Bug-Form (14.12.2026): Gmail ersetzt die ``Message-ID``, die wir mitgeben. Der Faden
    (``In-Reply-To``) nannte darum eine Kennung, die der Empfänger nie sah, und die eigene Mail
    galt beim Abholen als fremd. Jetzt: keine eigene Kennung, gespeichert wird Gmails – und der
    Abgleich erkennt die Mail an Gmails Nummer, auch bevor die Nachricht gespeichert ist."""
    db, staff, box = world
    lea = _person(db)
    posted: list = []
    n = time.time_ns()

    def post(_t, body, _w):
        posted.append(email.message_from_bytes(base64.urlsafe_b64decode(body["raw"])))
        return {"id": f"g{n}-{len(posted)}", "threadId": f"t{n}"}, ""

    def get(_t, path, **_kw):
        return SimpleNamespace(status_code=200, json=lambda: {"payload": {"headers": [
            {"name": "Message-Id", "value": f"<CA{path.rsplit('/', 1)[-1]}@mail.gmail.com>"}]}})
    monkeypatch.setattr(mb, "_token", lambda _mb, _t=None: "tok")
    monkeypatch.setattr(mb, "_post", post)
    monkeypatch.setattr(mb, "_get", get)
    first = comm.create(db, MessageIn(channel=CH, to=[lea.object_id], subject="Heukran",
                                      body="x"), staff)
    first.outgoing = True
    assert first.rfc_id is None, "keine eigene Kennung – Gmail vergibt sie"
    assert mb.send(db, first)
    assert posted[0]["Message-ID"] is None
    assert first.rfc_id == f"<CAg{n}-1@mail.gmail.com>"
    reply = comm.create(db, MessageIn(channel=CH, to=[lea.object_id], subject="Re: Heukran",
                                      body="y"), staff)
    reply.outgoing = True
    assert mb.send(db, reply)
    assert posted[1]["In-Reply-To"] == first.rfc_id, "der Faden nennt Gmails Kennung"
    # Der Abgleich holt sie aus «Gesendet» – an Gmails Nummer erkannt, nie eine zweite Zeile.
    seen = _gmail(f"Inexxio <{COMPANY}>", to=lea.email, labels=("SENT",), rfc=reply.rfc_id)
    seen["id"] = reply.gmail_id
    reply.gmail_id = reply.rfc_id = None    # als wäre sie noch nicht gespeichert (Push war schneller)
    db.flush()
    assert not mb.ingest(db, box, seen)

def test_a_request_to_a_bare_address_never_creates_a_person(world, monkeypatch):
    """Bug-Form (Produktion, 14.12.2026): Bots trugen fremde Adressen ins Newsletter-Feld ein.
    Die Bitte um Bestätigung kam beim nächsten Abgleich aus «Gesendet» herein, und ihr Empfänger
    wurde eine Person – **Gmail hatte unsere Kennung ersetzt** (``<CA…@mail.gmail.com>``), der
    Schutz über ``dc.ours`` griff nie. Erkannt wird sie an Gmails eigener Nummer."""
    db, _staff, box = world
    gid = f"g{time.time_ns()}"
    monkeypatch.setattr(mb, "_access", lambda _mb: "tok")
    monkeypatch.setattr(mb, "_post", lambda _t, _body, _w: ({"id": gid}, ""))
    mail = SimpleNamespace(text="Bitte bestätigen", html="<p>Bitte bestätigen</p>")
    to = f"neu{gid}@kunde.ch"
    assert mb.send_direct(db, CH, to, "Bitte bestätigen", mail)
    raw = _gmail(f"Inexxio <{COMPANY}>", to=to, labels=("SENT",),
                 rfc=f"<CA{gid}@mail.gmail.com>")
    raw["id"] = gid
    assert not mb.ingest(db, box, raw)
    assert db.query(UserProfile).filter(UserProfile.email == to).count() == 0
    # Gegenprobe: was jemand direkt in Gmail an eine neue Adresse schreibt, kommt herein –
    # und der Empfänger wird eine Person, wie bisher.
    other = f"direkt{gid}@kunde.ch"
    typed = _gmail(f"Inexxio <{COMPANY}>", to=other, labels=("SENT",),
                   rfc=f"<CB{gid}@mail.gmail.com>")
    assert mb.ingest(db, box, typed)
    assert db.query(UserProfile).filter(UserProfile.email == other).count() == 1

def test_a_mail_sent_from_gmail_is_written_by_the_company(world):
    """Bug-Form: was jemand direkt in Gmail schrieb, stand im Verlauf als Mail des Admins,
    der das Postfach verband. Wer es tippte, weiss das ERP nicht – es schrieb die
    Gesellschaft."""
    db, staff, box = world
    raw = _gmail(f"Inexxio <{COMPANY}>", to="kunde@example.org", labels=("SENT",))
    assert mb.ingest(db, box, raw)
    msg = _row(db, raw)
    assert msg.sender_object_id == dc.company_of(box.channel) != staff.object_id
    assert not msg.inbound


def test_a_mail_without_a_subject_can_be_answered(world, monkeypatch):
    """Bug-Form: eine Mail ohne Betreff liess sich nicht beantworten – der Betreff der
    Antwort war leer, der Knopf blieb bei «Betreff fehlt», und sie blieb für immer offen."""
    db, staff, box = world
    post_office(db, monkeypatch)
    lea = _person(db)
    raw = _gmail(f"Lea <{lea.email}>", to=COMPANY, subject="")
    assert mb.ingest(db, box, raw)
    out = _one(db, raw["id"])
    assert out.subject == dc.NO_SUBJECT and out.reply_subject == f"Re: {dc.NO_SUBJECT}"
    comm.create(db, MessageIn(channel=CH, to=[lea.object_id], subject=out.reply_subject,
                              body="Gerne"), staff)
    assert comm.answered(db, [out.id]) == {out.id}


def test_an_outlook_quote_is_cut():
    """Bug-Form: der Kopf, den Outlook über das Zitat setzt, blieb stehen – der ganze alte
    Verlauf stand ein zweites Mal im Text."""
    de = ("Ja, das passt.\n\nVon: INEXXIO GmbH <info@example.ch>\nGesendet: Montag, 9. November "
          "2026 10:00\nAn: Lea Muster\nBetreff: Offerte\n\nAlter Text")
    en = "Thanks!\n\n________________________________\nFrom: Inexxio\nSent: Monday\n\nold"
    assert mail_parse.split_quote(de)[0] == "Ja, das passt."
    # Gmail bricht einen langen Kopf um («… schrieb Rita Beispiel · INEXXIO <» / «adresse>:»).
    wrapped = ("OK, danke!\n\nAm Di., 10. Nov. 2026 um 08:31 Uhr schrieb Rita Beispiel · "
               "INEXXIO <\npostfach@example.test>:\n\n> Wunderbar\n")
    assert mail_parse.split_quote(wrapped)[0] == "OK, danke!"
    assert mail_parse.split_quote(en)[0] == "Thanks!"
    assert mail_parse.split_quote("Von: Bern nach Basel fahren wir morgen.")[0] == \
        "Von: Bern nach Basel fahren wir morgen.", "ein Satz ist kein Zitatkopf"


def test_a_reply_names_the_whole_thread(world, monkeypatch):
    """Bug-Form: ``References`` nannte nur die letzte Mail – Outlook zeigte dem Kunden den
    früheren Verlauf nicht."""
    db, staff, box = world
    monkeypatch.setattr(mb, "company", lambda _db, _ch: None)
    lea = _person(db)
    now = int(time.time() * 1000)
    first = _gmail(f"Lea <{lea.email}>", to=COMPANY, subject="Kran", rfc="<a@kunde.ch>")
    first["internalDate"] = str(now - 3 * 3_600_000)
    assert mb.ingest(db, box, first)
    reply = comm.create(db, MessageIn(channel=CH, to=[lea.object_id], subject="Re: Kran",
                                      body="Gerne"), staff)
    reply.rfc_id = f"<CA{now}@mail.gmail.com>"     # gesendet: Gmails Kennung
    reply.at = datetime.fromtimestamp((now - 2 * 3_600_000) / 1000, timezone.utc)
    db.flush()
    again = _gmail(f"Lea <{lea.email}>", to=COMPANY, subject="Re: Kran", rfc="<b@kunde.ch>")
    again["internalDate"] = str(now - 3_600_000)
    assert mb.ingest(db, box, again)
    last = comm.create(db, MessageIn(channel=CH, to=[lea.object_id], subject="Re: Kran",
                                     body="Bis Freitag"), staff)
    last.outgoing = True
    db.flush()
    mime = mb._mime(db, box, last, mb._parent(db, last))
    assert mime["In-Reply-To"] == "<b@kunde.ch>"
    assert mime["References"].split() == ["<a@kunde.ch>", reply.rfc_id, "<b@kunde.ch>"]


def test_a_mail_is_built_when_it_is_written(world, monkeypatch):
    """►►► Gebaut beim Anlegen, nicht erst beim Senden: was im Verlauf steht, ist ab sofort,
    was hinausgeht. Bug-Form: eine Antwort bekam ihre Vorlage erst beim Versand – bis
    dahin (und wenn der Versand scheiterte, für immer) stand im ERP etwas anderes."""
    db, staff, _box = world
    monkeypatch.setattr(mb, "ready", lambda: True)
    monkeypatch.setattr(mb, "send_after", lambda _db: None)
    lea = _person(db)
    msg = comm.create(db, MessageIn(channel=CH, to=[lea.object_id], subject="Offerte",
                                    body="Anbei die Offerte."), staff)
    assert msg.outgoing and msg.html and staff.display_name in msg.html
    assert "Anbei die Offerte." in msg.html and msg.body == "Anbei die Offerte."


def test_a_mail_of_the_house_comes_from_one_place(world, monkeypatch):
    """``outbox.deliver``: wer auslöst und Personal ist, schreibt; sonst die Gesellschaft.
    Und keine zweite Stelle legt eine Mail an, die hinaus soll."""
    from pathlib import Path
    import re
    from app.services import outbox
    db, staff, box = world
    monkeypatch.setattr(mb, "ready", lambda: True)
    monkeypatch.setattr(mb, "send_after", lambda _db: None)
    lea = _person(db)
    by_staff = outbox.deliver(db, channel=CH, to=[lea.object_id], subject="Rechnung 1",
                              lead="Guten Tag", author=staff)
    by_customer = outbox.deliver(db, channel=CH, to=[lea.object_id], subject="Rechnung 2",
                                 lead="Guten Tag", author=lea)
    assert (by_staff.sender_object_id, by_staff.created_by) == (staff.object_id, staff.id)
    assert by_customer.sender_object_id == dc.company_of(CH) and by_customer.created_by is None
    assert by_staff.outgoing and by_staff.html and by_customer.html
    app = Path(__file__).resolve().parents[1] / "app" / "services"
    second = [f.name for f in app.glob("*.py") if f.name not in ("outbox.py", "communication.py")
              and re.search(r"Message\((?:[^()]|\([^()]*\))*outgoing\s*=", f.read_text())]
    assert second == [], f"Mail an zweiter Stelle angelegt: {second}"


def test_a_mail_that_did_not_go_out_says_so_and_can_be_resent(world, monkeypatch):
    """►►► Nicht gesendet steht an der Mail selbst – und «Neu senden» gibt sie wieder zum
    Versand; die Versuche zählen danach von vorn. ◄◄◄ Bug-Form: der Zustand stand an drei
    Orten (Spalte, zwei Ereignisse), die Mail sah danach aus wie gesendet."""
    from app.domain.errors import Invalid
    db, staff, box = world
    monkeypatch.setattr(mb, "send_after", lambda _db: None)
    lea = _person(db)
    msg = comm.create(db, MessageIn(channel=CH, to=[lea.object_id], subject="Termin",
                                    body="Morgen um 9"), staff)
    msg.outgoing = True
    db.flush()
    with pytest.raises(Invalid):
        comm.resend(db, msg.id, staff)          # sie wartet ja noch
    for _ in range(mb.MAX_ATTEMPTS):
        mb._failed(db, msg, "Gmail hat sie abgewiesen (400).")
    db.flush()
    out = comm.load(db, [msg.id])[0]
    assert out.failed and not out.pending
    comm.resend(db, msg.id, staff)
    db.flush()
    out = comm.load(db, [msg.id])[0]
    assert out.pending and not out.failed
    mb._failed(db, msg, "Gmail war nicht erreichbar.")
    assert msg.outgoing, "nach «Neu senden» zählen die Versuche von vorn"


def test_without_a_mailbox_a_mail_waits_and_no_mail_is_offered(db, monkeypatch):
    """►►► Nur ein Modus: eine Mail geht hinaus oder wartet auf ihr Postfach. ◄◄◄ Bug-Form:
    ohne Anbindung an Gmail wurde sie «nur erfasst» – sie stand wie gesendet da und ging nie
    hinaus; und die Eingabe bot ein Postfach an, das nichts senden konnte."""
    from app.services import outbox
    monkeypatch.setattr(mb, "ready", lambda: False)
    monkeypatch.setattr(mb, "send_after", lambda _db: None)
    lea = _person(db)
    msg = outbox.deliver(db, channel="c999999977", to=[lea.object_id], subject="Rechnung 9",
                         lead="Guten Tag")
    out = comm.load(db, [msg.id])[0]
    assert msg.outgoing and out.pending, "wartet – steht nie als gesendet da"
    assert "c999999977" not in [c.key for c in comm.channels(db)]


def _mime(plain: str, html: str) -> dict:
    enc = lambda t: base64.urlsafe_b64encode(t.encode()).decode()  # noqa: E731
    return {"mimeType": "multipart/alternative", "parts": [
        {"mimeType": "text/plain", "body": {"data": enc(plain)}},
        {"mimeType": "text/html", "body": {"data": enc(html)}}]}


def test_the_quote_is_cut_where_the_mail_program_marked_it():
    """►►► Das Zitat fällt dort weg, wo das Mailprogramm es markiert hat (wie Gmails «…»),
    unabhängig von Sprache und Zeilenumbruch. ◄◄◄ Bug-Form: nur Textmuster – ein umbrochener
    Kopf «… schrieb Rita Beispiel · INEXXIO <» / «adresse>:» blieb stehen."""
    from app.services.mail_parse import text_and_quote

    def _text(payload):
        return text_and_quote(payload)[0]
    gmail = ('<div dir="ltr">OK, danke!</div><br><div class="gmail_quote"><div dir="ltr" '
             'class="gmail_attr">Am Di., 10. Nov. 2026 um 08:31 Uhr schrieb Rita Beispiel · '
             'INEXXIO &lt;<a href="mailto:x@y.ch">x@y.ch</a>&gt;:<br></div><blockquote '
             'class="gmail_quote">Wunderbar</blockquote></div>')
    outlook = ('<div><p>Ja, Freitag passt.</p></div><hr><div id="divRplyFwdMsg"><b>Von:</b> '
               'Inexxio<br><b>Gesendet:</b> Montag</div><div>Alter Text</div>')
    apple = ('<div>Gerne!</div><div><br><blockquote type="cite"><div>Wann kommt der '
             'Techniker?</div></blockquote></div>')
    inline = ('<div>Zu Punkt 1: ja.</div><div class="gmail_quote"><blockquote class="gmail_quote">'
              'Punkt 1?</blockquote></div><div>Und sonst alles gut.</div>')
    assert _text(_mime("OK, danke!\n\nAm … schrieb …\n> Wunderbar", gmail)) == "OK, danke!"
    assert _text(_mime("x", outlook)) == "Ja, Freitag passt."
    assert _text(_mime("x", apple)) == "Gerne!"
    assert _text(_mime("x", inline)) == "Zu Punkt 1: ja.\nUnd sonst alles gut."
    # Ohne Zeichen gilt der Text-Teil wie bisher (das Muster schneidet später, ``split_quote``).
    plain = "Hallo\n\nGrüsse"
    assert _text(_mime(plain, "<div>Hallo</div><div>Grüsse</div>")) == plain


def test_the_quote_is_kept_not_lost():
    """►►► Was unter dem Text stand, geht nicht verloren: der Verlauf zeigt nur den Text, das
    Zitat steht zugeklappt an der Mail (``messages.quote``). Bug-Form (Inhaber 28.11.2026):
    Jemand leitete «Anfrage von Helvetia» weiter – die Anfrage selbst fiel beim Abholen weg. ◄◄◄"""
    from app.services.mail_parse import text_and_quote
    forward = ('<div dir="ltr">Hallo Rita<br><br>Anfrage von Helvetia<br><br>Gruss Hans</div>'
               '<div class="gmail_quote"><div class="gmail_attr">---------- Forwarded message '
               '---------<br>Von: Helvetia</div><div>Firmenauflösung per 01.01.2027 – bitte '
               'Policen prüfen.</div></div>')
    text, quote = text_and_quote(_mime("x", forward))
    assert "Anfrage von Helvetia" in text and "Firmenauflösung" not in text
    assert "Firmenauflösung per 01.01.2027" in quote and "Von: Helvetia" in quote
    plain = "Gerne, bis Freitag.\n\nAm 10.11.2026 um 08:31 schrieb Anna Muster <a@b.ch>:\n> Passt Freitag?"
    text, quote = text_and_quote(_mime(plain, ""))
    assert text == "Gerne, bis Freitag." and "Passt Freitag?" in quote
    assert text_and_quote(_mime("Nur Text", "")) == ("Nur Text", "")


def test_an_own_mail_with_a_login_code_never_comes_in(world):
    """Bug-Form (Klickprüfung 22.12.2026): fehlte die Notiz ``mail.sent``, holte der Abgleich die eigene Mail mit dem
    Anmeldelink aus «Gesendet» herein – der Code stand im Verlauf. Gegenprobe: dieselbe Mail ohne Code kommt."""
    db, _staff, box = world
    link = "https://example.org/__/auth/action?mode=signIn&oobCode=PLATZHALTER"
    mail = _gmail(f"Inexxio <{COMPANY}>", to="kunde@example.org", subject="Anmelden", body=link, labels=("SENT",))
    assert not mb.ingest(db, box, mail)
    assert db.query(Message).filter(Message.gmail_id == mail["id"]).count() == 0
    plain = _gmail(f"Inexxio <{COMPANY}>", to="kunde@example.org", subject="Anmelden", body="Hallo", labels=("SENT",))
    assert mb.ingest(db, box, plain)
    # Von aussen (jemand antwortet auf seinen Anmeldelink) kommt sie – ohne den Code.
    lea = _person(db)
    asked = _gmail(f"Lea <{lea.email}>", to=COMPANY, body=f"Geht nicht: {link}")
    assert mb.ingest(db, box, asked)
    assert _row(db, asked).body.endswith("oobCode=[entfernt]")


def test_migration_242_takes_the_code_out_of_messages_and_log(world):
    """Der Code geht aus Text, HTML und Log (auch aus der Zeile, die die Migration selbst schreibt), der Rest des
    Verlaufs bleibt, die Schwärzung steht im Log; ein zweiter Lauf findet nichts. Gegenprobe: ``log_redact`` nähme
    auch die Nachricht daneben mit."""
    db, staff, box = world
    lea = _person(db)
    sql = _migration_242().SQL
    db.execute(text(sql))                                   # ohne Treffer (frische Produktion)
    link = "https://example.org/a?mode=signIn&oobCode=PLATZHALTER&x=1"
    told = comm.create(db, MessageIn(channel=CH, to=[lea.object_id], subject="Anmelden", body=f"Hier: {link}"), staff)
    told.html = f'<a href="https://l.example.org/?q=oobCode%3DPLATZHALTER">{link}</a>'
    beside = comm.create(db, MessageIn(channel=CH, to=[lea.object_id], subject="Kran", body="Text daneben"), staff)
    beside.html = "Text daneben"
    db.flush()
    leaks = text("SELECT count(*) FROM log WHERE changes::text LIKE '%PLATZHALTER%'")
    redacted = text("SELECT count(*) FROM log WHERE event = 'log.redacted'")
    assert db.execute(leaks).scalar() > 0
    had = db.execute(redacted).scalar()
    db.execute(text(sql))
    db.refresh(told)
    assert told.body == "Hier: https://example.org/a?mode=signIn&oobCode=[entfernt]&x=1"
    assert "PLATZHALTER" not in told.html
    assert db.execute(leaks).scalar() == 0
    done = db.execute(redacted).scalar()
    assert done > had
    assert db.execute(text("SELECT count(*) FROM log WHERE changes::text LIKE '%Text daneben%'")).scalar() > 0
    assert beside.body == "Text daneben"
    db.execute(text(sql))
    assert db.execute(redacted).scalar() == done, "ein zweiter Lauf findet nichts"
    assert db.execute(text("SELECT current_setting('inexxio.redacting', true)")).scalar() == "off"


def _migration_242():
    path = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "242_anmeldecode_weg.py"
    spec = importlib.util.spec_from_file_location("m242", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
