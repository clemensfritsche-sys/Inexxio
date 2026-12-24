"""►►► **Ein Papier als PDF – der Server macht es, auf jedem Gerät dasselbe.** ◄◄◄

Der Druck des Browsers taugt dafür nicht: Safari auf dem iPhone setzt eigene Ränder und eine eigene Fusszeile, das
A4-Blatt bricht um, und der QR-Code des Zahlteils ist abgeschnitten (Dezember 2026). Darum setzt hier Chromium genau das
HTML, das die Seite zeigt (``services/a4``), in Originalgrösse – der Zahlteil bleibt 1:1, wie die QR-Norm es verlangt.

* **Nichts wird abgelegt**: das eingefrorene HTML bleibt der Beleg, das PDF entsteht daraus bei jedem Abruf neu (rund
  eine halbe Sekunde; das eben erstellte merkt sich die Instanz, ``_KEPT``).
* Chromium läuft **nie im Dienst**, nur als eigener Prozess: **einer zur Zeit**, mit Zeitgrenze, ohne die Umgebung des
  Dienstes, ohne Netz und ohne Skripte (``_LOCKED``). Stirbt er, ist das eine gewöhnliche Ausnahme.
* **Geprüft wird die Datei, nicht der Rückgabewert** – Chromium endet auch ohne PDF mit 0.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import signal
import subprocess
import threading
from collections import OrderedDict
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Optional

from sqlalchemy.orm import Session

from ..core import report
from ..domain.errors import NotFound, Unavailable
from ..models import Document

#: So lange darf ein PDF dauern, so lange wartet das nächste, und so viele warten höchstens (Firebase Hosting bricht
#: nach 60 s ab).
TIMEOUT, WAIT, QUEUE = 20, 20, 4
#: Das Paket des Images (``Dockerfile``); lokal und in der CI der Browser, der da ist.
BROWSERS = ("chromium-headless-shell", "google-chrome", "chromium")
_BUSY = "Es werden gerade viele PDF erstellt – bitte gleich noch einmal."
_FAILED = "Das PDF lässt sich gerade nicht erstellen – bitte gleich noch einmal."

#: So beginnt ein Papier aus unserer Vorlage (``a4._html``) – jede andere HTML-Datei (eine gespeicherte Mail, ein Beleg
#: aus einem Shop) ist keines und wird nie gesetzt.
_OURS = re.compile(r'\s*<!doctype html>\s*(?=<html lang=")', re.I)
#: Weiterleiten kann ein Papier nicht; in der Vorlage kommt das Wort nie vor, eingesetzter Text ist maskiert.
_REDIRECT = re.compile(r"http-equiv", re.I)
#: Vor allem anderen, noch vor ``<html>``: keine Skripte, kein Netz, keine anderen Dateien – Schrift und Bilder trägt
#: ein Papier in sich. Weiter hinten könnte der Inhalt die Sperre umgehen.
_LOCKED = ("<!doctype html><meta charset=\"utf-8\"><meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; "
           "img-src data:; font-src data:\">")
#: Eine ersetzte Rechnung fordert nichts mehr – ohne Zahlteil, wie auf der Seite (``beleg/paper``).
_NO_SLIP = "<style>.slip{display:none!important}</style>"

_ONE = threading.Lock()
_ROOM = threading.BoundedSemaphore(QUEUE + 1)
#: Die zuletzt erstellten, damit der zweite Abruf desselben Klicks nicht noch einmal rechnet.
_KEPT: OrderedDict[str, bytes] = OrderedDict()
_KEEP = 32                  # mehr als alle Rechtstexte in allen Sprachen: sie verdrängen kein Papier und rechnen nur einmal


def is_paper(html: Optional[str]) -> bool:
    """Ist das ein Papier aus unserer Vorlage? Nur dann gibt es ein PDF – Knopf und Route fragen dasselbe."""
    return bool(html and _OURS.match(html) and not _REDIRECT.search(html))


def link(url: Optional[str], html: Optional[str]) -> Optional[str]:
    """Die Adresse der Datei eines Papiers, als PDF (``routers/attachments``: ``pdf``) – mit demselben Schloss."""
    return f"{url}{'&' if '?' in url else '?'}pdf=1" if url and is_paper(html) else None


def html_of(db: Session, doc: Document) -> str:
    """**Das Papier, wie die Seite es zeigt** – mit Nummer und Unterschriften, ein Rechtstext gesetzt; ohne Zahlteil,
    wenn die Rechnung ersetzt ist. ``NotFound``, wenn das Dokument kein Papier aus der Vorlage ist."""
    from . import documents, legal, replacing, signing
    raw = documents.raw_of(db, doc) if doc.mime == "text/html" else None
    if raw is None:
        html = legal.html_of(db, doc)
        if html is None:
            raise NotFound("Dieses Dokument gibt es nicht als Papier.")
        return html
    sigs = documents.signatures_of(db, [doc.id])[doc.id]
    html = signing.signed_html(raw.decode("utf-8", "replace"), sigs, doc.object_id)
    if not is_paper(html):
        raise NotFound("Dieses Dokument gibt es nicht als Papier.")
    return html.replace("</head>", _NO_SLIP + "</head>", 1) if replacing.is_replaced(db, doc) else html


def name_of(html: str) -> str:
    """Wie die Datei nach aussen heisst: der Titel des Papiers – «Rechnung 100000149.pdf», in seiner Sprache."""
    found = re.search(r"<title>([^<]*)</title>", html)
    words = " ".join(re.sub(r'[\\/:|*?"<>\x00-\x1f]', " ", unescape(found.group(1)) if found else "").split())
    return f"{words[:120] or 'Dokument'}.pdf"


def headers(name: str, *, closed: bool) -> dict[str, str]:
    """Immer zum Herunterladen. Kurz gemerkt nur im eigenen Browser: das Papier ändert sich mit jeder Unterschrift."""
    from urllib.parse import quote
    return {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}", "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store" if closed else "private, max-age=60"}


def render(html: str) -> bytes:
    """**Das PDF zu diesem Papier** – ``Unavailable`` (503), wenn es gerade nicht geht; nie eine halbe Datei."""
    if not is_paper(html):
        raise ValueError("Gesetzt wird nur ein Papier aus unserer Vorlage.")
    html = _OURS.sub(lambda _: _LOCKED, html, count=1)
    key = hashlib.sha256(html.encode()).hexdigest()
    if (kept := _KEPT.get(key)) is not None:            # ein Griff: dazwischen könnte ein anderer Faden sie verdrängen
        return kept
    if not _ROOM.acquire(blocking=False):
        raise Unavailable(_BUSY)
    try:
        if not _ONE.acquire(timeout=WAIT):
            raise Unavailable(_BUSY)
        try:
            if key not in _KEPT:                        # wer wartete, bekommt vielleicht, was eben fertig wurde
                _KEPT[key] = _chromium(html)
                while len(_KEPT) > _KEEP:
                    _KEPT.popitem(last=False)
            return _KEPT[key]
        finally:
            _ONE.release()
    finally:
        _ROOM.release()


def _chromium(html: str) -> bytes:
    browser = next(filter(None, map(shutil.which, BROWSERS)), None)
    if browser is None:
        report.error("PDF: auf diesem Server fehlt Chromium (backend/Dockerfile).")
        raise Unavailable(_FAILED)
    with TemporaryDirectory(prefix="papier-", ignore_cleanup_errors=True) as home:
        page, out = Path(home, "papier.html"), Path(home, "papier.pdf")
        page.write_text(html, encoding="utf-8")
        said = _run([browser, "--headless", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
                     "--host-resolver-rules=MAP * ~NOTFOUND", f"--user-data-dir={home}/profil",
                     "--no-pdf-header-footer", f"--print-to-pdf={out}", page.as_uri()], home)
        raw = out.read_bytes() if out.exists() else b""
    if not (raw.startswith(b"%PDF") and raw.rstrip().endswith(b"%%EOF")):
        report.error(f"PDF nicht erstellt: {said}")
        raise Unavailable(_FAILED)
    return raw


def _run(command: list[str], home: str) -> str:
    """Chromium laufen lassen, in einer eigenen Gruppe: ist die Zeit um, endet sie ganz – kein Kindprozess bleibt."""
    env = {"HOME": home, "PATH": os.environ.get("PATH", os.defpath)}
    ran = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.PIPE, start_new_session=True)
    try:
        _, err = ran.communicate(timeout=TIMEOUT)
        return f"Ende {ran.returncode}, {err.decode('utf-8', 'replace').strip()[-300:]}"
    except subprocess.TimeoutExpired:
        return f"keine Antwort in {TIMEOUT} Sekunden"
    finally:
        try:
            os.killpg(ran.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        ran.wait()
