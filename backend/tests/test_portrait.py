"""►►► **Das Foto der Unterschrift** (``services/portrait``, U98). ◄◄◄

Das Bild gehört zum Namen: unterschreibt ein Mensch, sein Foto, sonst das Zeichen (U123). Geholt wird im Takt, nie beim
Senden; in der Mail steht nie eine Adresse von Google; wer nicht mehr zum Personal gehört, dessen Foto ist weg."""

import io
import time

import httpx
import pytest
from PIL import Image, ImageDraw, ImageFont

from app.core import clock
from app.models import Attachment, Log, Mailbox, Message
from app.services import mail_layout as layout
from app.services import mailbox, outbox, portrait
from tests.factories import new_person
from tests.test_mailbox import CH

_REAL = mailbox.picture_url
PHOTO = "https://lh3.googleusercontent.com/a/abc=s96-c"


def _png(im) -> bytes:
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def _face(ground=(255, 255, 255)) -> bytes:
    """Ein Kunstbild wie ein Porträt: ruhiger Grund, davor viele Töne."""
    im = Image.new("RGB", (400, 400), ground)
    for y in range(100, 400):
        for x in range(110, 290):
            im.putpixel((x, y), (120 + x % 97, 80 + y % 89, 60 + (x + y) % 71))
    return _png(im)


def _tile(letter: str, colour=(123, 31, 162)) -> bytes:
    im = Image.new("RGB", (400, 400), colour)
    ImageDraw.Draw(im).text((200, 200), letter, fill="white", font=ImageFont.load_default(size=220), anchor="mm")
    return _png(im)


@pytest.fixture()
def real_picture_url():
    return _REAL


@pytest.fixture()
def w(db, monkeypatch):
    """Eine Mitarbeiterin mit eigenem Postfach; ``asked`` sind die Abrufe bei Google."""
    monkeypatch.setattr(db, "commit", db.flush)
    me = new_person(db, "employee", first_name="Lea")
    me.photo_url = PHOTO
    db.add(Mailbox(channel=f"u{me.object_id}", address=me.email, owner_object_id=me.object_id, token="x"))
    db.flush()

    class W:
        asked: list[str] = []
        answer = staticmethod(_face)

    out = W()
    out.db, out.me, out.asked = db, me, []

    def fetch(url):
        out.asked.append(url)
        return out.answer()
    monkeypatch.setattr(portrait, "_fetch", fetch)
    out.google = {}
    monkeypatch.setattr(mailbox, "picture_url", lambda mb: out.google.get(mb.channel))
    return out


def _run(w):
    return portrait.refresh(w.db, time.monotonic() + 20)


def _mail(w, channel, by=True) -> str:
    msg = Message(sender_object_id=w.me.object_id, channel=channel, subject="x", body="y", at=clock.utcnow(),
                  created_by=w.me.id if by else None, outgoing=True)
    w.db.add(msg)
    w.db.flush()
    outbox.build(w.db, msg)
    return msg.html


def _picture(html: str) -> str:
    assert "googleusercontent" not in html
    return "Foto" if portrait.PATH in html else "Zeichen" if layout.SIGNET in html else "nichts"


def test_the_picture_belongs_to_the_name(w):
    own = f"u{w.me.object_id}"
    assert _picture(_mail(w, own)) == "Zeichen" and w.asked == []        # noch keine Kopie: gewartet wird nicht
    assert _run(w)["fetched"] == 1
    assert _picture(_mail(w, own)) == "Foto"
    assert _picture(_mail(w, CH)) == "Foto", "auch im Namen der Gesellschaft: sie unterschreibt"
    assert _picture(_mail(w, own, by=False)) == _picture(_mail(w, CH, by=False)) == "Zeichen", "die Firma unterschreibt"
    assert len(w.asked) == 1 and _run(w)["fetched"] == 0 and len(w.asked) == 1


def test_a_new_photo_is_a_new_address_and_the_old_one_stays(w):
    _run(w)
    old = portrait.address(w.db, w.me)
    w.me.photo_url = PHOTO.replace("abc", "neu")
    assert portrait.address(w.db, w.me) == ""
    _run(w)
    new = portrait.address(w.db, w.me)
    assert new and new != old
    assert all(portrait.picture(w.db, a.rsplit("/", 1)[1][:-4]) for a in (old, new))


def test_who_left_leaves_no_photo(w):
    other = new_person(w.db, "employee")
    other.photo_url = PHOTO
    w.db.add(Mailbox(channel=f"u{other.object_id}", address=other.email, owner_object_id=other.object_id, token="x"))
    w.db.flush()
    _run(w)
    mine, theirs = (portrait.address(w.db, p).rsplit("/", 1)[1][:-4] for p in (w.me, other))
    w.me.role = "user"
    w.db.flush()
    assert _run(w)["forgotten"] == 1
    w.db.flush()
    assert portrait.picture(w.db, mine) is None and portrait.picture(w.db, theirs)
    assert _run(w) == {"fetched": 0, "forgotten": 0, "failed": 0, "changed": 0}


def test_without_an_own_mailbox_the_photo_comes_and_goes_too(w):
    """Bug-Form: nur Personen mit persönlichem Postfach – wer nur über info@ schreibt, hatte nie ein Foto, und nach dem
    Austritt bliebe es liegen."""
    other = new_person(w.db, "employee")
    other.photo_url = PHOTO
    w.db.flush()
    assert _run(w)["fetched"] == 2
    name = portrait.address(w.db, other).rsplit("/", 1)[1][:-4]
    other.role = "user"
    w.db.flush()
    assert _run(w)["forgotten"] == 1 and portrait.picture(w.db, name) is None and portrait.address(w.db, w.me)


def test_a_new_picture_at_google_arrives_by_itself(w):
    """Das verbundene Postfach sagt, welches Bild gilt; die Anmeldung mit dem alten schreibt es nicht zurück."""
    from app.core.auth import _sync_user_profile
    _run(w)
    old = portrait.address(w.db, w.me)
    new = w.google[f"u{w.me.object_id}"] = PHOTO.replace("abc", "neu")
    assert _run(w)["changed"] == 1 and w.me.photo_url == new and portrait.address(w.db, w.me) not in ("", old)
    _sync_user_profile(w.db, w.me, w.me.email, {"picture": PHOTO, "email_verified": True})
    assert w.me.photo_url == new and _run(w)["changed"] == 0
    w.google.clear()
    assert _run(w)["changed"] == 0 and w.me.photo_url == new, "keine Antwort ändert nichts"
    alone = new_person(w.db, "employee")
    _sync_user_profile(w.db, alone, alone.email, {"picture": PHOTO, "email_verified": True})
    assert alone.photo_url == PHOTO, "ohne Postfach gilt das Bild der Anmeldung"


def test_google_names_the_picture_or_nothing(w, monkeypatch, real_picture_url):
    box = mailbox.active(w.db, f"u{w.me.object_id}")
    monkeypatch.setattr(mailbox, "_access", lambda mb: "t")
    for answer, want in ((httpx.Response(200, json={"picture": PHOTO}), PHOTO), (httpx.Response(200, json={}), None),
                         (httpx.Response(200, text="kein json"), None), (httpx.Response(403), None)):
        monkeypatch.setattr(mailbox.httpx, "get", lambda *a, _r=answer, **k: _r)
        assert real_picture_url(box) == want


def test_a_letter_tile_is_no_photo(w):
    w.answer = lambda: _tile("L")
    assert _run(w)["fetched"] == 0 and portrait.address(w.db, w.me) == ""
    _run(w)
    assert len(w.asked) == 1, "einmal angeschaut genügt"
    for letter in "CWMI":
        assert portrait.slanted(_tile(letter)) is None, letter
    for ground in ((255, 255, 255), (20, 60, 120)):
        assert portrait.slanted(_face(ground)), "ein Foto auf ruhigem Grund bleibt ein Foto"


def test_a_failure_costs_nothing_but_the_photo(w):
    def gone():
        raise httpx.ConnectTimeout("weg")
    w.answer = gone
    assert [_run(w)["failed"] for _ in range(5)] == [1, 1, 1, 0, 0], "nach drei Versuchen gibt er auf"
    assert _picture(_mail(w, f"u{w.me.object_id}")) == "Zeichen"
    assert w.db.query(Log).filter(Log.event == "tick.item_failed").count() >= 3


def test_only_a_photo_from_google_is_fetched(w):
    for url in ("http://lh3.googleusercontent.com/a", "https://boese.example/a", "https://googleusercontent.com.boese.example/a",
                "https://x@lh3.googleusercontent.com/a", "https://169.254.169.254/latest", ""):
        w.me.photo_url = url
        _run(w)
    assert w.asked == [] and w.db.query(Attachment).filter(Attachment.token.startswith(portrait._prefix(w.me.object_id))).count() == 0


def test_the_shape_is_the_slant_of_the_signet():
    im = Image.open(io.BytesIO(portrait.slanted(_face())))
    assert im.size == (layout.SIGNET_SIZE * 3,) * 2 and im.mode == "RGBA"
    seen = {k: im.getpixel(k)[3] for k in ((2, 2), (147, 147), (75, 75), (45, 5), (105, 145))}
    assert seen == {(2, 2): 0, (147, 147): 0, (75, 75): 255, (45, 5): 255, (105, 145): 255}


def test_the_route_serves_the_photo_to_everyone(w):
    from fastapi import Response
    from app.routers.communication import portrait_image
    _run(w)
    name = portrait.address(w.db, w.me).rsplit("/", 1)[1]
    got = portrait_image(name, w.db)
    assert isinstance(got, Response) and got.status_code == 200 and got.media_type == "image/png"
    assert "public" in got.headers["cache-control"]
