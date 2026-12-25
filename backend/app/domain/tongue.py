"""►►► **Die Sprache eines Papiers – die EINE Stelle.** ◄◄◄

Ein Papier (und die Mail dazu) hat genau eine Sprache, fest ab dem Ausstellen. Das Haus schreibt vier (``LANGUAGES``), das ERP selbst
bleibt deutsch: Arten, Felder und Angaben in der Datenbank sind immer deutsch, übersetzt wird nur, was auf dem Papier steht.

Wie auf der Website und im Konto ist **der deutsche Text der Schlüssel**: ``say("Zahlbar bis")``, mit Werten
``say("{days} Tage nach Rechnung", days=30)``. Die Wörterbücher liegen je Sprache in ``assets/papiere/<sprache>/*.json``.

* ``speaking(lang)`` – was darin gesetzt wird, entsteht in dieser Sprache (``render`` braucht so keinen eigenen Parameter in jeder Stufe).
* Fehlt ein Satz, wird der Wächter rot (``tests/test_papier_sprachen.py``: jeder Text in ``say`` steht in jeder Sprache, nichts ist
  verwaist, die Werte stimmen überein). Im Betrieb steht dann der deutsche Satz da, und die Lücke wird gemeldet – kein Papier hält an.

Recht: massgebend bleibt der Text, den jemand freigegeben hat; Übersetzungen der Sätze liest ein Mensch gegen, sie entstehen nie beim Ausstellen.
"""

import json
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator, Optional

from ..core import report

LANGUAGES = ("de", "fr", "en", "it")
#: Wie die Sprachen im ERP heissen.
NAMES = {"de": "Deutsch", "fr": "Französisch", "en": "Englisch", "it": "Italienisch"}
SOURCE = "de"

_BOOKS = Path(__file__).resolve().parent.parent / "assets" / "papiere"
_NOW: ContextVar[str] = ContextVar("paper_language", default=SOURCE)


def of(lang: Optional[str]) -> str:
    """Die Sprache, in der wir schreiben – Unbekanntes und Leeres ist Deutsch."""
    return lang if lang in LANGUAGES else SOURCE


def current() -> str:
    return _NOW.get()


@contextmanager
def speaking(lang: Optional[str]) -> Iterator[str]:
    """Was in diesem Block gesetzt wird, spricht ``lang``."""
    token = _NOW.set(of(lang))
    try:
        yield _NOW.get()
    finally:
        _NOW.reset(token)


@lru_cache(maxsize=None)
def book(lang: str) -> dict[str, str]:
    """Das Wörterbuch einer Sprache – alle ihre Dateien zusammen («Deutsch → Übersetzung»)."""
    out: dict[str, str] = {}
    for file in sorted((_BOOKS / lang).glob("*.json")):
        out.update(json.loads(file.read_text(encoding="utf-8")))
    return out


def say(german: str, **values: Any) -> str:
    """►► **Ein Satz in der Sprache des Papiers** – der deutsche Text ist der Schlüssel, Werte stehen in ``{…}``. ◄◄"""
    lang, text = current(), german
    if lang != SOURCE and german:
        found = book(lang).get(german)
        if found is None:
            report.warn("Ein Satz auf einem Papier ist nicht übersetzt.", language=lang, text=german[:80])
        else:
            text = found
    return text.format(**values) if values else text
