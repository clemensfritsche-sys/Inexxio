"""►►► **Ein Lesedurchgang** – was dieselbe Frage mehrmals stellt, liest einmal. ◄◄◄

Nur, solange nichts schreibt: ``tasks.collect`` fragt jede Quelle, jede liest dieselben Personen
(Zeiterfassung, Personalangaben, Abrechnungen) – ohne Durchgang je Quelle neu, mit Durchgang einmal
(Prüfung 15.12.2026, W4: «zu tun» mit 10 Personen 229 statt 6'701 Abfragen). Ausserhalb von ``once()`` liest
jede Frage frisch; der Speicher lebt nur im Durchgang (``ContextVar``), nie über eine Anfrage hinaus.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Callable, Hashable, Iterable, Iterator, Optional, TypeVar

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


def active() -> bool:
    """Läuft gerade ein Durchgang?"""
    return _memo.get() is not None


def cached(key: Hashable, make: Callable[[], T]) -> T:
    """Im Durchgang: einmal ``make()`` je ``key``; sonst jedes Mal."""
    memo: Any = _memo.get()
    if memo is None:
        return make()
    if key not in memo:
        memo[key] = make()
    return memo[key]


def expect(space: str, ids: Iterable[Hashable]) -> None:
    """►► **Nach diesen wird gleich gefragt** – im Durchgang holt die erste Frage (``one``) sie alle zusammen. ◄◄
    ``space``: wovon die Nummern sind (``order`` · ``voucher`` · ``user`` …). Ausserhalb eines Durchgangs nichts."""
    memo: Any = _memo.get()
    if memo is not None:
        memo.setdefault(("expect", space), set()).update(ids)


def one(space: str, name: str, key: Hashable, many: Callable[[list], dict]) -> Any:
    """►►► **Eine Frage an ein Ding, beantwortet für alle erwarteten** – ``many(ids)`` liest viele in EINER Abfrage;
    ausserhalb eines Durchgangs genau dieses eine. ◄◄◄ So bleibt jede Lesefunktion, wie sie ist («der Beleg dieses
    Auftrags»), und kostet über hundert Aufträge doch nur eine Abfrage (Runde A: 100 Aufträge, 2'763 → rund 100). Was
    ``many`` nicht nennt, gibt es nicht (``None``)."""
    memo: Any = _memo.get()
    if memo is None:
        return many([key]).get(key)
    got: dict = memo.setdefault(("one", space, name), {})
    if key not in got:
        ids = [i for i in {*memo.get(("expect", space), ()), key} if i not in got]
        found = many(ids)
        got.update({i: found.get(i) for i in ids})
    return got[key]


def each(space: str, name: str, keys: Iterable[Hashable], many: Callable[[list], dict]) -> dict:
    """Dieselbe Frage an mehrere Dinge: im Durchgang über ``one``, ausserhalb EINE Abfrage für alle. Was es nicht gibt,
    fehlt in der Antwort."""
    ids = list(dict.fromkeys(keys))
    if not ids:
        return {}
    expect(space, ids)
    found = {i: one(space, name, i, many) for i in ids} if active() else many(ids)
    return {i: v for i in ids if (v := found.get(i)) is not None}


def grouped(rows: Iterable[T], by: str) -> dict[Any, list[T]]:
    """Zeilen je Wert eines Felds, in ihrer Reihenfolge."""
    out: dict[Any, list[T]] = {}
    for r in rows:
        out.setdefault(getattr(r, by), []).append(r)
    return out
