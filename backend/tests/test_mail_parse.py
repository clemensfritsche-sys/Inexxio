"""Eine Mail wird schnell gelesen, wie auch immer sie gebaut ist – und ihr Text bleibt vollständig (``services/mail_parse``)."""

import base64
import signal
from contextlib import contextmanager

import pytest

from app.services import mail_parse


@contextmanager
def within(seconds: int):
    def late(*_):
        raise AssertionError(f"dauerte länger als {seconds} s")
    old = signal.signal(signal.SIGALRM, late)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


def mail(text: str, mime: str = "text/plain") -> dict:
    return {"mimeType": mime, "body": {"data": base64.urlsafe_b64encode(text.encode()).decode()}}


@pytest.mark.parametrize("text", [
    "Am " + "schrieb" * 30_000,
    "Am schrieb\n" * 30_000,
    "Guten Tag\n" + ">\n" * 400_000,
    "Von: a\n" * 60_000,
], ids=["eine lange Zeile", "viele Zeilen", "viele Zitatzeilen", "viele Köpfe"])
def test_a_long_text_is_read_quickly(text):
    with within(3):
        head, quote = mail_parse.text_and_quote(mail(text))
    assert head or quote


@pytest.mark.parametrize("html", [
    "Hallo" + "<div>" * 60_000 + "</p>" * 60_000,
    "Hallo" + "<div>" * 60_000 + "<p></b>" * 60_000,
], ids=["falsche Endtags", "Elemente dazwischen"])
def test_deeply_nested_html_is_read_quickly(html):
    with within(3):
        assert mail_parse.text_and_quote(mail(html, "text/html"))[0] == "Hallo"


def test_a_long_bounce_is_read_quickly():
    head = {"from": "mailer-daemon@example.test", "references": "<" + "@a" * 100_000 + " <a1@example.test>"}
    with within(3):
        back = mail_parse.bounce(mail("Message-ID: <a\n" * 30_000 + "Status: 5.1.1\n"), head)
    assert back.ids == ("<a1@example.test>",) and back.reason == "5.1.1"


def test_the_text_stays_whole_only_the_search_is_short():
    """Ein langer Absatz ohne Umbruch steht ganz da, und das Zitat danach ist trotzdem getrennt."""
    long = "Wir brauchen einen Kran. " * 400
    text = f"{long.strip()}\n\nAm 3. Mai 2026 um 10:00 schrieb {'Muster ' * 80}<a@example.test>:\n> Guten Tag"
    head, quote = mail_parse.split_quote(text)
    assert head == long.strip()
    assert quote.startswith("Am 3. Mai 2026") and quote.endswith("> Guten Tag") and "Muster " * 80 in quote


@pytest.mark.parametrize("html, said", [
    ('<p>Passwort <a href="https://bank.example/neu?c=1">hier zurücksetzen</a>.</p>',
     "Passwort hier zurücksetzen <https://bank.example/neu?c=1>."),
    ('<a href="https://www.kunde.example/">www.kunde.example</a>', "www.kunde.example"),      # steht schon da
    ('<a href="https://kunde.example"><img src="x.png"></a>', ""),                             # nur ein Bild
    ('<a href="mailto:a@b.example">Mail</a> <a href="javascript:alert(1)">los</a>', "Mail los"),
    ('<a href="https://a.example/1">offen <a href="https://a.example/2">zwei</a>',
     "offen <https://a.example/1>zwei <https://a.example/2>"),
])
def test_a_link_keeps_its_address(html, said):
    """Bug-Form: aus einer Mail nur in HTML verschwand die Adresse hinter jedem Knopf."""
    assert mail_parse._html_text(html)[0].strip() == said


def test_a_link_in_the_quote_stays_in_the_quote():
    out, quoted, quote = mail_parse._html_text(
        'Ja.<div class="gmail_quote">Alt <a href="https://alt.example/x">Link</a></div>')
    assert (out, quoted, quote.strip()) == ("Ja.", True, "Alt Link <https://alt.example/x>")
