"""►►► **Ein Lesedurchgang** – was dieselbe Frage mehrmals stellt, liest einmal. ◄◄◄

Nur, solange nichts schreibt: ``tasks.collect`` fragt jede Quelle, jede liest dieselben Personen
(Zeiterfassung, Personalangaben, Abrechnungen) – ohne Durchgang je Quelle neu, mit Durchgang einmal
(Prüfung 15.12.2026, W4: «zu tun» mit 10 Personen 229 statt 6'701 Abfragen). Ausserhalb von ``once()`` liest
jede Frage frisch; der Speicher lebt nur im Durchgang (``ContextVar``), nie über eine Anfrage hinaus.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Callable, Hashable, Iterator, Optional, TypeVar

T = TypeVar("T")
_memo: ContextVar[Optional[dict]] = ContextVar("reading", default=None)


@contextmanager
def once() -> Iterator[None]:
    """Ein Durchgang, in dem nichts geschrieben wird – geschachtelt gilt der äussere."""
    if _memo.get() is not None:
        yield
        return
    token = _memo.set({})
    try:
        yield
    finally:
        _memo.reset(token)


def cached(key: Hashable, make: Callable[[], T]) -> T:
    """Im Durchgang: einmal ``make()`` je ``key``; sonst jedes Mal."""
    memo: Any = _memo.get()
    if memo is None:
        return make()
    if key not in memo:
        memo[key] = make()
    return memo[key]
