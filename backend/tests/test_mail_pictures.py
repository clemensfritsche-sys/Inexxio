"""►►► **Bilder einer fremden Mail** (``services/mail_pictures``, U98). ◄◄◄

Die Adressen schrieb jemand von aussen: der Server ruft nur öffentliche, verbindet mit der geprüften, prüft jede Umleitung
und schickt nichts mit. Ohne den Klick geht nichts hinaus."""

import base64
import io
import socket
import time

import httpx
import pytest
from PIL import Image

from app.models import MessageParty
from app.services import mail_pictures as mp
from app.services import mail_rest
from tests.test_mail_ein_ort import _now, _take, house, rest      # noqa: F401 – Fixtures
from tests.test_mailbox import _gmail


def _pic(kind="PNG", colour="red") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), colour).save(buf, kind)
    return buf.getvalue()


@pytest.fixture()
def net(monkeypatch):
    """Ein Netz aus zwei Listen: ``dns`` (Name → Adressen) und ``pages`` (Name + Pfad → Antwort); ``calls`` die Aufrufe."""
    class Net:
        dns = {"bild.example": ["93.184.216.34"]}
        pages: dict = {}
        calls: list = []

    n = Net()
    n.dns, n.pages, n.calls = dict(Net.dns), {}, []

    def lookup(host, port, *_a):
        if host not in n.dns:
            raise socket.gaierror("unbekannt")
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port)) for ip in n.dns[host]]

    def answer(request: httpx.Request) -> httpx.Response:
        n.calls.append(request)
        got = n.pages.get(request.headers["host"] + request.url.raw_path.decode(), 404)
        if isinstance(got, bytes):
            return httpx.Response(200, stream=httpx.ByteStream(got))
        return httpx.Response(302, headers={"location": got}) if isinstance(got, str) else httpx.Response(got)
    monkeypatch.setattr(mp.socket, "getaddrinfo", lookup)
    monkeypatch.setattr(mp, "_client", lambda: httpx.Client(transport=httpx.MockTransport(answer), follow_redirects=False))
    return n


def _get(url):
    return mp.fetch(url, time.monotonic() + 5)


def test_it_connects_to_the_checked_address_and_sends_nothing_along(net):
    net.pages["bild.example/a.png?id=1"] = _pic()
    assert _get("https://bild.example/a.png?id=1") == _pic()
    assert _get("http://bild.example/a.png?id=1") == _pic(), "http wird zu https"
    sent = net.calls[0]
    assert sent.url.host == "93.184.216.34" and sent.extensions["sni_hostname"] == "bild.example"
    assert not {"cookie", "authorization", "referer"} & set(sent.headers)


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.5", "172.16.0.1", "192.168.1.1", "169.254.169.254", "100.64.0.1", "0.0.0.0", "224.0.0.1"])
def test_it_never_calls_the_inside(net, ip):
    net.dns["innen.example"] = [ip]
    net.dns["halb.example"] = ["93.184.216.34", ip]
    net.pages["innen.example/"] = net.pages["halb.example/"] = _pic()
    assert _get("https://innen.example/") is None and _get("https://halb.example/") is None
    net.pages["bild.example/weiter"] = "https://innen.example/"
    assert _get("https://bild.example/weiter") is None, "auch nicht über eine Umleitung"
    assert [c.headers["host"] for c in net.calls] == ["bild.example"]


def test_only_plain_https_addresses(net):
    for url in ("https://bild.example:8443/", "https://wer@bild.example/", "ftp://bild.example/", "file:///etc/passwd",
                "https://[::1]/", "https://", "https://bild.example\\@innen/", "//bild.example/"):
        assert _get(url) is None, url
    assert net.calls == []


def test_redirects_end(net):
    net.pages.update({"bild.example/1": "/2", "bild.example/2": _pic(), "bild.example/kreis": "/kreis"})
    assert _get("https://bild.example/1") == _pic()
    assert _get("https://bild.example/kreis") is None and len(net.calls) == 2 + mp.HOPS + 1


def test_too_big_too_late_or_no_picture(net, monkeypatch):
    monkeypatch.setattr(mp, "MAX_ONE", 1000)
    net.pages.update({"bild.example/gross": b"x" * 1001, "bild.example/svg": b"<svg onload='x()'/>", "bild.example/gut": _pic()})
    assert _get("https://bild.example/gross") is None
    assert mp.fetch("https://bild.example/gut", time.monotonic() - 1) is None
    html, missing = mp.embed('<img src="https://bild.example/svg"><img src="https://bild.example/gut">')
    assert missing == 1 and html.count("data:image/png") == 1 and "https://bild.example/svg" in html


def test_every_place_a_picture_can_stand(net):
    net.pages["bild.example/a?b=1&c=2"] = _pic()
    url = "https://bild.example/a?b=1&amp;c=2"
    html = (f'<img srcset="https://bild.example/gross 2x" src="{url}"><IMG SRC=\'{url}\'><img src={url}><td background="{url}">'
            f'<div style="background:url({url})"><div style="background:url(&quot;{url}&quot;)"><style>p{{background:url("{url}")}}</style>'
            f'<picture><source srcset="https://bild.example/x"></picture><a href="{url}">Link</a>')
    assert mp.outside_of(html) == ["https://bild.example/a?b=1&c=2"]
    out, missing = mp.embed(html)
    assert missing == 0 and out.count("data:image/png;base64,") == 7 and len(net.calls) == 1
    assert "srcset" not in out and f'<a href="{url}">' in out


def test_limits_of_one_mail(net, monkeypatch):
    monkeypatch.setattr(mp, "MAX_COUNT", 2)
    for i in range(4):
        net.pages[f"bild.example/{i}"] = _pic()
    many = "".join(f'<img src="https://bild.example/{i}">' for i in range(4))
    assert mp.embed(many)[1] == 2 and len(net.calls) == 2
    monkeypatch.setattr(mp, "MAX_ALL", len(many) + len(mp._data(_pic())) + 5)
    assert mp.embed(many)[1] == 3


def test_one_picture_many_times_counts_every_time(monkeypatch):
    """Bug-Form: ein Bild von 2 MB, 200-mal genannt, machte aus 3 kB fast 500 MB – der Dienst hat 512."""
    monkeypatch.setattr(mp, "MAX_ALL", 5000)
    html, missing = mp.inline('<img src="cid:a">' * 100, lambda _cid: _pic())
    assert missing == 1 and len(html) < 5000
    assert mp.inline('<img src="cid:a">' * 3, lambda _cid: _pic())[1] == 0


def test_a_dripping_server_does_not_hold_the_request(net, monkeypatch):
    """Alle paar Augenblicke ein Byte hält jede Grenze je Lesevorgang ein – die Frist gilt von aussen."""
    import threading
    stop = threading.Event()

    def drip(client, *_a):
        while not stop.wait(0.05):
            if client.is_closed:
                raise httpx.ReadError("zu")
        return None
    monkeypatch.setattr(mp, "_once", drip)
    monkeypatch.setattr(mp, "WITHIN", 0.3)
    start = time.monotonic()
    assert mp.embed('<img src="https://bild.example/a">')[1] == 1
    took = time.monotonic() - start
    stop.set()
    assert took < 2


def test_a_picture_in_a_link_is_no_picture():
    link = '<a href="https://bild.example/r?src=https://bild.example/x.png&background=https://bild.example/y">Weiter</a>'
    assert mp.outside_of(link) == []


def _html_mail(sender, to, html, *parts, labels=("INBOX",)):
    raw = _gmail(sender, to=to, subject="Angebot", labels=labels)
    raw["payload"] = {"mimeType": "multipart/related", "headers": raw["payload"]["headers"], "parts": [
        {"mimeType": "text/html", "body": {"data": base64.urlsafe_b64encode(html.encode()).decode()}}, *parts]}
    return _now(raw)


def test_the_original_shows_its_own_pictures_and_asks_for_the_others(rest, net):        # noqa: F811
    w = rest
    logo = {"mimeType": "image/png", "filename": "logo.png", "headers": [{"name": "Content-ID", "value": "<logo@1>"}],
            "body": {"data": base64.urlsafe_b64encode(_pic()).decode()}}
    net.pages["bild.example/z.gif"] = _pic("GIF")
    html = '<img src="cid:logo@1"><img src="https://bild.example/z.gif"><img src="cid:fehlt">'
    raw = _html_mail("Shop <news@shop.example>", w.me.email, html, logo)
    w.fill(raw)
    first = mail_rest.original(w.db, w.mine.channel, raw["id"], w.me)
    assert first.html.count("data:image/png") == 1 and (first.outside, first.missing) == (1, 1) and net.calls == [], "ohne Klick geht nichts hinaus"
    assert (first.sender, first.address, first.subject, first.to) == ("Shop", "news@shop.example", "Angebot", w.me.email)
    then = mail_rest.original(w.db, w.mine.channel, raw["id"], w.me, True)
    assert "data:image/gif" in then.html and (then.outside, then.missing) == (0, 1) and len(net.calls) == 1


def test_our_own_pictures_need_no_click(net):
    from app.core.config import get_settings
    own = get_settings().frontend_base_url.rstrip("/") + "/mail/signet.gif"
    assert mp.outside_of(f'<img src="{own}">') == []
    assert mp.embed(f'<img src="{own}">') == (f'<img src="{own}">', 0)


def test_from_the_spam_only_the_head(rest, net):        # noqa: F811
    """Auch eine Mail aus dem Verlauf, die jemand in Gmail danach als Spam markiert hat."""
    w = rest
    raw = _html_mail("x@boese.example", w.me.email, '<img src="https://bild.example/z.gif">', labels=("SPAM",))
    w.fill(raw)
    got = mail_rest.original(w.db, w.mine.channel, raw["id"], w.me, True)
    assert got.spam and got.html == "" and got.outside == 0 and net.calls == []
    known = _html_mail(w.kunde.email, w.me.email, "<p>Hallo</p>")
    msg = _take(w, w.mine, known)
    w.fill(known)
    assert mail_rest.original_of(w.db, msg).html == "<p>Hallo</p>"
    assert w.db.query(MessageParty).filter(MessageParty.message_id == msg.id).count()
    known["labelIds"] = ["SPAM"]
    late = mail_rest.original_of(w.db, msg, True)
    assert late.spam and late.html == ""
