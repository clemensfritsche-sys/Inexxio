"""►►► **Links, die für eine Person handeln** – und wie sie aus jedem Text verschwinden, den bei uns jemand liest. ◄◄◄

Wer einen solchen Link hat, handelt ohne Anmeldung **als seine Empfängerin**: ``/dokument?t=…`` (Zusage,
Unterschrift), die Bestätigung und Abmeldung des Newsletters, der Anmeldelink. Sie gehören in die Mail und sonst
nirgendhin – nicht in den Verlauf, nicht zur KI (im «+», über MCP, im Wissen). Darum fragt jede
**Ausgabe** diese eine Stelle; gespeichert und hinausgeschickt wird Wort für Wort, was war («Neu senden» braucht
den Link). Rein, ohne Datenbank – die Nummern der Dokumente reicht ``mail_link.numbers`` herein.
"""

from __future__ import annotations

import re
from typing import Mapping, Optional
from urllib.parse import unquote

#: Der Schlüssel einer Mail in ihrer Adresse (``mail_link.url``).
_DOCUMENT = re.compile(r"/dokument/?\?(?:[^#\s]*&)?t=([\w-]+)")
#: Die übrigen Adressen, die handeln: Newsletter (``newsletter._url``) und Anmelden (Firebase, ``login_link``).
#: Dazu «Ihre Bestellung» (``web_orders.page_url``, je Sprache eine Adresse): dort storniert der Kunde.
_ACTS = re.compile(r"/newsletter/(?:confirm|unsubscribe)/?\?(?:[^#\s]*&)?t=|oobcode=|"
                   r"/(?:bestellung|commande|order|ordine)/?\?(?:[^#\s]*&)?t=", re.I)
#: Ein Stück Text, das eine Adresse sein kann. ``\\`` beendet es: im JSON der KI steht dort ``\n``.
_RUN = re.compile(r"[^\s<>\"'()\[\]\\]+")
#: Ohne eines dieser Wörter ist ein Stück nie gemeint – so kostet ein langer Text nichts.
_HINT = re.compile(r"dokument|newsletter|oobcode|bestellung|commande|/order|ordine", re.I)
_START = re.compile(r"https?://|www\.", re.I)


def _plain(url: str) -> str:
    """Die Adresse ausgepackt: ein Mailprogramm hüllt sie ein (Outlook «Safelinks», Google, Proofpoint) und
    kodiert sie dabei, auch mehrfach."""
    if "urldefense" in url.lower():
        url = re.sub(r"-([0-9A-Fa-f]{2})", r"%\1", url).replace("_", "/")
    for _ in range(4):
        bare = unquote(url)
        if bare == url:
            break
        url = bare
    return url


def _split(run: str) -> tuple[str, str, str]:
    """Was vor der Adresse klebt, die Adresse, das Satzzeichen dahinter."""
    start = _START.search(run)
    at = start.start() if start else 0
    url = run[at:].rstrip(".,;:!?")
    return run[:at], url, run[at + len(url):]


def _token_of(url: str) -> Optional[str]:
    found = _DOCUMENT.search(_plain(url))
    return found.group(1) if found else None


def tokens(text: Optional[str]) -> set[str]:
    """Die Schlüssel aller ``/dokument``-Links in einem Text."""
    return {t for m in _RUN.finditer(text or "") if _HINT.search(m[0]) and (t := _token_of(m[0]))}


def strip(text: Optional[str], numbers: Mapping[str, str] = {}) -> str:
    """►►► **Derselbe Text ohne Links, die handeln.** ◄◄◄ Kennt ``numbers`` den Schlüssel, steht dort die Nummer
    des Dokuments («Offerte ansehen: 100000123», im ERP ein Klick auf das Dokument), sonst nichts
    («Offerte ansehen»). Jeder andere Link bleibt."""
    text = text or ""
    out: list[str] = []
    last = 0
    for m in _RUN.finditer(text):
        if not _HINT.search(m[0]):
            continue
        before, url, after = _split(m[0])
        token = _token_of(url)
        if token is None and not _ACTS.search(_plain(url)):
            continue
        ahead = text[last:m.start()] + before
        # «Offerte <https://…>» (so schreibt Gmail einen Link): die Klammern gehen mit.
        end = m.end()
        if ahead.endswith("<") and text[end:end + 1] == ">":
            ahead, end = ahead[:-1], end + 1
        nr = numbers.get(token or "")
        out += [ahead + nr if nr else ahead.rstrip(" \t").removesuffix(":"), after]
        last = end
    return "".join(out) + text[last:]
