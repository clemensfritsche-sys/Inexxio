"""►►► **Die Tore – EIN Gerüst** (Zielbild Fassung 9, Teil «Tore» T1–T13; R84). ◄◄◄

Ein Tor ist eine Regel, die eine Handlung anhält, bis jemand etwas löst – und die sich am Datensatz
als **Schloss mit einem Satz** zeigt (R84). Je Tor gibt es genau eine Funktion, die den **Satz**
nennt oder ``None`` (die Form «warum nicht»); die abweisende Form (``require``) baut das Gerüst aus
ihr – zwei Formen einer Regel, nie zwei Regeln.

**Die API** (klein, rein – keine Datenbank, kein HTTP):

* ``@gate("T1")`` – registriert eine Satz-Funktion ``fn(*args, **kw) -> Optional[str]``. Gibt sie
  einen ``Problem(satz, field=…)`` zurück, nennt die Abweisung ihr Feld; ein gewöhnlicher ``str``
  geht ohne Feld. ``gate("T13", error=Conflict)`` wählt die Art der Abweisung (Vorgabe ``Invalid``).
* ``check(key, *args, **kw) -> Optional[str]`` – der Satz, oder ``None``, wenn das Tor offen ist
  (Auskunft, z. B. für das Schloss am Datensatz).
* ``require(key, *args, **kw) -> None`` – das Tor: wirft die Art des Tors mit dem Satz, dem Feld und
  dem Code ``gate_<key>`` (``gate_T1``), damit die Oberfläche das Schloss erkennt.
* ``OFF`` – Schlüssel ausgeschalteter Tore, **nur für die Gegenprobe im Test**
  (``monkeypatch.setattr(gates, "OFF", {"T1"})`` oder ``with gates.off("T1"):``): ein ausgeschaltetes
  Tor sagt nie etwas – der Test zeigt, dass ohne das Tor das Falsche durchginge.

Ein Tor registriert sich beim Import seines Moduls; welche Module Tore tragen, steht unten in
``_MODULES`` (so kennt ``check`` jedes Tor, gleich wer zuerst importiert wird).
"""

from __future__ import annotations

import importlib
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Callable, Iterator, Optional

from .errors import Invalid, Rejected


class Problem(str):
    """Der Satz eines Tors – mit dem Feld, an das er gehört (``field``)."""

    field: Optional[str]

    def __new__(cls, sentence: str, field: Optional[str] = None) -> "Problem":
        obj = super().__new__(cls, sentence)
        obj.field = field
        return obj


@dataclass(frozen=True)
class Gate:
    key: str
    problem: Callable[..., Optional[str]]
    error: type[Rejected]


#: Die Tore: Schlüssel → Satz-Funktion und Art der Abweisung.
GATES: dict[str, Gate] = {}

#: Ausgeschaltete Tore – nur für die Gegenprobe im Test.
OFF: set[str] = set()


def gate(key: str, *, error: type[Rejected] = Invalid) -> Callable[[Callable[..., Optional[str]]],
                                                                    Callable[..., Optional[str]]]:
    """Registriert die Satz-Funktion des Tors ``key`` (einmal je Schlüssel)."""
    def register(fn: Callable[..., Optional[str]]) -> Callable[..., Optional[str]]:
        known = GATES.get(key)
        if known is not None and known.problem is not fn \
                and known.problem.__qualname__ != fn.__qualname__:
            raise ValueError(f"Das Tor «{key}» gibt es schon ({known.problem.__qualname__}).")
        GATES[key] = Gate(key, fn, error)
        return fn
    return register


def _gate(key: str) -> Gate:
    found = GATES.get(key)
    if found is None:
        raise KeyError(f"Das Tor «{key}» gibt es nicht.")
    return found


def check(key: str, *args: Any, **kw: Any) -> Optional[str]:
    """►► **Der Satz des Tors** – oder ``None``: offen (oder im Test ausgeschaltet). ◄◄"""
    found = _gate(key)
    if key in OFF:
        return None
    return found.problem(*args, **kw)


def require(key: str, *args: Any, **kw: Any) -> None:
    """►► **Das Tor** – wirft seine Art mit dem Satz, dem Feld und dem Code ``gate_<key>``. ◄◄"""
    why = check(key, *args, **kw)
    if why is not None:
        raise _gate(key).error(str(why), code=f"gate_{key}", field=getattr(why, "field", None))


@contextmanager
def off(*keys: str) -> Iterator[None]:
    """Tore für die Dauer des Blocks ausschalten – nur für die Gegenprobe im Test."""
    before = set(OFF)
    OFF.update(keys)
    try:
        yield
    finally:
        OFF.clear()
        OFF.update(before)


#: Die Module, die Tore tragen – geladen, sobald das Gerüst geladen ist.
_MODULES = ("app.domain.template", "app.domain.money", "app.domain.pay_check", "app.domain.article",
            "app.domain.piece", "app.domain.steps", "app.domain.finish")

for _name in _MODULES:
    importlib.import_module(_name)
