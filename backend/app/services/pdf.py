"""►►► **Ein PDF öffnen – die eine Stelle.** ◄◄◄ (Seiten zählen, Text einer Seite, Bild einer Seite)

PDFium verträgt keine zwei Aufrufe zugleich: im Dienst (bis 40 Fäden) zerstörte es den Speicher, der ganze Server fiel
aus («Uncaught signal 11», Dezember 2026) oder das Ergebnis war still falsch. Darum:

* es läuft **nie im Dienst**, nur in einem kleinen Prozess, der nach einer Antwort endet (``pdf_child``) – stirbt er,
  ist das eine gewöhnliche Ausnahme, die der Takt zählt, und sein Speicher ist wieder frei;
* **immer nur einer zur Zeit**, mit Zeit- und Speichergrenze.

``None`` heisst: diese Datei ist kein lesbares PDF. Alles andere, was schiefgeht, **wirft** (503) – nie wird aus einer
Störung ein «nicht lesbar», das jemand speichert.
"""

from __future__ import annotations

import subprocess
import sys
import threading
from pathlib import Path
from typing import Optional

from ..domain.errors import Unavailable
from .pdf_child import UNREADABLE

_CHILD = str(Path(__file__).with_name("pdf_child.py"))
#: So lange darf eine Frage an ein PDF dauern, und so lange wartet die nächste, bis sie dran ist.
TIMEOUT, WAIT = 30, 40
_ONE = threading.Lock()


def _ask(raw: bytes, *args: str) -> Optional[bytes]:
    if not _ONE.acquire(timeout=WAIT):
        raise Unavailable("Es werden gerade viele PDF gelesen – bitte gleich noch einmal.")
    try:
        # Ohne die Umgebung des Dienstes: was ein fremdes PDF liest, braucht keinen seiner Schlüssel.
        ran = subprocess.run([sys.executable, "-I", _CHILD, *args], input=raw, capture_output=True, timeout=TIMEOUT, env={})
    except subprocess.TimeoutExpired:
        raise Unavailable(f"Das PDF liess sich in {TIMEOUT} Sekunden nicht lesen.")
    finally:
        _ONE.release()
    if ran.returncode == UNREADABLE:
        return None
    if ran.returncode != 0:
        said = ran.stderr.decode("utf-8", "replace").strip().splitlines()
        raise Unavailable(f"Das PDF liess sich nicht lesen ({said[-1][:200] if said else f'Ende {ran.returncode}'}).")
    return ran.stdout


def pages(raw: bytes) -> Optional[int]:
    """Wie viele Seiten – ``None``: kein lesbares PDF."""
    said = _ask(raw, "pages")
    return int(said) if said is not None else None


def text(raw: bytes, n: int) -> str:
    """Der Text, den Seite ``n`` selbst trägt – leer bei einem Scan."""
    return (_ask(raw, "text", str(n)) or b"").decode("utf-8")


def image(raw: bytes, n: int, edge: int) -> bytes:
    """Seite ``n`` als JPEG, die längere Kante ``edge`` Pixel."""
    said = _ask(raw, "image", str(n), str(edge))
    if said is None:
        raise Unavailable("Das PDF liess sich nicht lesen.")
    return said
