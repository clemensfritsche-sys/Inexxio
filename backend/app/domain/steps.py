"""►►► **Der Schritt im Auftrag – rein** (Neubau E10a; Zielbild Fassung 9 R10, R28, R29, R36, R44, R57). ◄◄◄

Gespeichert sind nur Tatsachen (``step_facts``): erledigt, «nicht nötig», zurückgenommen. Alles andere ist hier
abgeleitet, an EINER Stelle (``progress``):

* **Die Schritte laufen der Reihe nach, je Stück** (R28): ein Stück steht an seinem ersten Schritt, der weder
  erledigt noch «nicht nötig» ist. Ein Auftrag ohne Stück ist EINE Einheit (``None``).
* **Erledigt** (R29, ohne Prüfpunkte): ein Tipp – je Stück und Schritt genau einmal (``done_problem``).
* **«Nicht nötig»** (R36) gibt es nur an einem «manchmal»-Schritt, mit Grund, für alle Stücke, die ihn noch nicht
  erledigt haben (``skip_problem``). Wegfallende Prüfpunkte (zweite Person, T8) kommen mit E11.
* **Zurücknehmen** (``undo_problem``): nur, solange danach am selben Stück nichts erledigt ist; wer es eben selbst
  tat, ohne Grund (die 5 s «Rückgängig» der Oberfläche, am Server ``UNDO_SECONDS``), sonst mit Grund.
* **Ohne Scan** (R10, R57): ein Stück eines Artikels mit Rückverfolgung «einzeln» oder «Los» wird gescannt; ohne
  Scan nachgetragen braucht einen Grund (``scan_problem``). «Ohne» Rückverfolgung braucht keinen.
* **Fertig** (R44): jeder Schritt jedes Stücks erledigt oder «nicht nötig».

Rein: keine Datenbank.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

#: Die Tatsachen.
DONE, SKIPPED, UNDONE = "done", "skipped", "undone"
#: Der Stand eines Stücks an einem Schritt (abgeleitet).
STATES = {"done": "erledigt", "skipped": "nicht nötig", "next": "ist dran", "later": "später"}
#: Die Arten einer Tatsache im Protokoll – je ein Wort.
KINDS = {DONE: "erledigt", SKIPPED: "nicht nötig", UNDONE: "zurückgenommen"}
#: So lange nimmt, wer es eben tat, ohne Grund zurück (die Oberfläche zeigt 5 s «Rückgängig»; der Rest ist Netz).
UNDO_SECONDS = 60


@dataclass(frozen=True)
class Fact:
    """Eine Tatsache an einem Schritt, wie die Ableitung sie braucht."""

    id: int
    step: int
    piece: Optional[int]
    kind: str
    undoes: Optional[int] = None


@dataclass
class Progress:
    """Der Stand eines Auftrags: je Einheit (Stück oder ``None``) und Schritt (ab 1) ein Wort aus ``STATES``."""

    steps: int
    units: list[Optional[int]]
    state: dict[tuple[Optional[int], int], str] = field(default_factory=dict)
    #: Die gültige Tatsache je (Einheit, Schritt) bzw. je Schritt für «nicht nötig» (Einheit ``None``).
    done: dict[tuple[Optional[int], int], int] = field(default_factory=dict)
    skipped: dict[int, int] = field(default_factory=dict)

    def next_of(self, unit: Optional[int]) -> Optional[int]:
        """Der Schritt, an dem diese Einheit steht – ``None``: sie ist durch."""
        return next((n for n in range(1, self.steps + 1) if self.state[(unit, n)] == "next"), None)

    def at(self, n: int) -> list[Optional[int]]:
        """Die Einheiten, die an Schritt ``n`` stehen."""
        return [u for u in self.units if self.state.get((u, n)) == "next"]

    @property
    def finished(self) -> bool:
        """R44: jeder Schritt jeder Einheit erledigt oder «nicht nötig» (ohne Schritte: nichts zu tun)."""
        return all(self.next_of(u) is None for u in self.units)

    def count(self) -> tuple[int, int]:
        """Wie weit – (erledigt oder nicht nötig, alle) über Einheiten × Schritte."""
        total = len(self.units) * self.steps
        return sum(1 for v in self.state.values() if v in (DONE, SKIPPED)), total


def live(facts: Iterable[Fact]) -> list[Fact]:
    """Die Tatsachen, die gelten: weder zurückgenommen noch selbst eine Rücknahme."""
    rows = list(facts)
    gone = {f.undoes for f in rows if f.kind == UNDONE}
    return [f for f in rows if f.kind != UNDONE and f.id not in gone]


def progress(steps: int, pieces: list[int], facts: Iterable[Fact]) -> Progress:
    """►►► **Der Stand** – je Einheit der Reihe nach (R28): erledigt · nicht nötig · ist dran · später. ◄◄◄"""
    units: list[Optional[int]] = list(pieces) if pieces else [None]
    out = Progress(steps=steps, units=units)
    for f in live(facts):
        if f.kind == SKIPPED:
            out.skipped[f.step] = f.id
        elif f.kind == DONE:
            out.done[(f.piece, f.step)] = f.id
    for u in units:
        reached = False
        for n in range(1, steps + 1):
            if (u, n) in out.done:
                out.state[(u, n)] = DONE
            elif n in out.skipped:
                out.state[(u, n)] = SKIPPED
            elif not reached:
                out.state[(u, n)], reached = "next", True
            else:
                out.state[(u, n)] = "later"
    return out


def _what(steps: list[dict[str, Any]], n: int) -> str:
    return str(steps[n - 1].get("what") or f"Schritt {n}")


def done_problem(steps: list[dict[str, Any]], prog: Progress, n: int, unit: Optional[int],
                 unit_word: str = "") -> Optional[tuple[str, str]]:
    """►► **Warum Schritt ``n`` an dieser Einheit nicht erledigt werden kann** – (Feld, Satz) oder ``None``. ◄◄"""
    if not 1 <= n <= len(steps):
        return "step", f"Schritt {n} gibt es in dieser Fassung nicht."
    if unit not in prog.units:
        if unit is None:
            return "piece", "Welches Stück? Der Auftrag hat Stücke – scannen oder wählen."
        return "piece", f"Das Stück {unit_word} ist nicht in diesem Auftrag."
    state = prog.state[(unit, n)]
    if state == DONE:
        return "step", f"«{_what(steps, n)}» ist{' an ' + unit_word if unit_word else ''} schon erledigt."
    if state == SKIPPED:
        return "step", f"«{_what(steps, n)}» ist als «nicht nötig» vermerkt."
    if state == "later":
        first = prog.next_of(unit)
        return "step", f"Zuerst «{_what(steps, first)}» erledigen – die Schritte laufen der Reihe nach."
    return None


def skip_problem(steps: list[dict[str, Any]], prog: Progress, n: int, reason: Any) -> Optional[tuple[str, str]]:
    """►► **Warum Schritt ``n`` nicht «nicht nötig» sein kann** (R36) – (Feld, Satz) oder ``None``. ◄◄"""
    if not 1 <= n <= len(steps):
        return "step", f"Schritt {n} gibt es in dieser Fassung nicht."
    if steps[n - 1].get("sometimes") is not True:
        return "step", f"«{_what(steps, n)}» ist immer nötig – «nicht nötig» gibt es nur an einem «manchmal»-Schritt."
    if n in prog.skipped:
        return "step", f"«{_what(steps, n)}» ist schon als «nicht nötig» vermerkt."
    if all(prog.state[(u, n)] == DONE for u in prog.units):
        return "step", f"«{_what(steps, n)}» ist schon erledigt."
    if not str(reason or "").strip():
        return "reason", "Warum ist es nicht nötig? Ein Satz genügt."
    return None


def undo_problem(steps: list[dict[str, Any]], prog: Progress, fact: Fact) -> Optional[str]:
    """►► **Warum diese Tatsache nicht zurückgenommen werden kann** – oder ``None``. Nur, solange danach an
    denselben Stücken nichts erledigt ist (die Reihe bleibt lückenlos). ◄◄"""
    if fact.kind == DONE and prog.done.get((fact.piece, fact.step)) != fact.id:
        return "Das ist schon zurückgenommen."
    if fact.kind == SKIPPED and prog.skipped.get(fact.step) != fact.id:
        return "Das ist schon zurückgenommen."
    if fact.kind not in (DONE, SKIPPED):
        return "Eine Rücknahme nimmt man nicht zurück."
    touched = [fact.piece] if fact.kind == DONE else [u for u in prog.units if (u, fact.step) not in prog.done]
    for u in touched:
        later = [n for n in range(fact.step + 1, prog.steps + 1) if (u, n) in prog.done]
        if later:
            return f"Danach ist «{_what(steps, later[-1])}» schon erledigt – zuerst das zurücknehmen."
    return None


def scan_problem(trace: Optional[str], scanned: bool, reason: Any) -> Optional[str]:
    """►► **R10, R57**: ein Stück mit Rückverfolgung wird gescannt; ohne Scan nachgetragen trägt es einen Grund. ◄◄
    ``trace`` = die Rückverfolgung des Artikels (``single`` · ``lot`` · ``none``), ``None`` = ohne Stück."""
    if trace in (None, "none") or scanned or str(reason or "").strip():
        return None
    return "Ohne Scan nachgetragen – warum? Ein Satz genügt (es gibt kein Offline-Arbeiten)."


def undo_needs_reason(own: bool, seconds: float) -> bool:
    """Wer es eben selbst tat, nimmt ohne Grund zurück (``UNDO_SECONDS``); sonst mit Grund."""
    return not (own and 0 <= seconds <= UNDO_SECONDS)


# ─── Die Zeit auf der Aufgabe (R50, Inhaber 21.12.2026: abgeleitet aus «Nehmen») ────────────────────

def assign(blocks: Iterable[tuple[Any, Any]], takes: Iterable[tuple[Any, Optional[int]]]) -> dict[Optional[int], float]:
    """►►► **Wohin die gestempelte Zeit gehört** – rein. ◄◄◄ ``blocks`` = die gestempelten Blöcke (von, bis);
    ``takes`` = je «Nehmen» oder «Loslassen» (Zeitpunkt, Datensatz oder ``None``), aufsteigend. Eine Minute eines
    Blocks gehört zum Datensatz der jüngsten Aufgabe, die davor genommen wurde; sonst ``None`` («ohne Aufgabe»).
    So ist die Summe aller Datensätze nie mehr als gestempelt – genau gleich (Invariante I39)."""
    marks = sorted(takes, key=lambda t: t[0])
    out: dict[Optional[int], float] = {}
    for a, b in blocks:
        if b <= a:
            continue
        current = None
        for at, obj in marks:
            if at <= a:
                current = obj
        cursor = a
        for at, obj in marks:
            if a < at < b:
                out[current] = out.get(current, 0.0) + (at - cursor).total_seconds() / 60
                cursor, current = at, obj
        out[current] = out.get(current, 0.0) + (b - cursor).total_seconds() / 60
    return out
