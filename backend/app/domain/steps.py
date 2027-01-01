"""►►► **Der Schritt im Auftrag – rein** (Neubau E10a; Zielbild Fassung 9 R10, R28, R29, R36, R44, R57). ◄◄◄

Gespeichert sind nur Tatsachen (``step_facts``): erledigt, «nicht nötig», zurückgenommen. Alles andere ist hier
abgeleitet, an EINER Stelle (``progress``):

* **Die Schritte laufen der Reihe nach, je Stück** (R28): ein Stück steht an seinem ersten Schritt, der weder
  erledigt noch «nicht nötig» ist. Ein Auftrag ohne Stück ist EINE Einheit (``None``).
* **Erledigt** (R29, ohne Prüfpunkte): ein Tipp – je Stück und Schritt genau einmal (``done_problem``).
* **«Nicht nötig»** (R36) gibt es nur an einem «manchmal»-Schritt, mit Grund, für alle Stücke, die ihn noch nicht
  erledigt haben (``skip_problem``). Fallen dadurch Prüfpunkte weg, gilt es erst, wenn eine zweite Person bestätigt
  (Tor T8, «wartet auf Bestätigung»).
* **Prüfpunkte** (E11, ``domain/checks``): «‹Schritt› erledigen» beantwortet die Prüfpunkte «wer es macht»
  (``answers_problem``); «jemand anderes» beantwortet eine zweite Person – nie, wer den Schritt am Stück erledigte
  (Tor T3) –, bis dahin «wartet auf Prüfung» und der nächste Schritt «wartet» (R33; erledigen geht trotzdem, als
  Abweichung «vor der Prüfung gemacht», R34 – ``early``). Nicht gut ist ein Befund (``Finding``): Nacharbeit,
  höchstens n-mal, danach gesperrt; «sperren» sperrt sofort (Tor T4). Eine Antwort gilt je «erledigt» und
  Prüfpunkt einmal, berichtigt als neue mit Grund (R30, ``live_answers``).
* **Zurücknehmen** (``undo_problem``): nur, solange danach am selben Stück nichts erledigt ist; wer es eben selbst
  tat, ohne Grund (die 5 s «Rückgängig» der Oberfläche, am Server ``UNDO_SECONDS``), sonst mit Grund.
* **Ohne Scan** (R10, R57): ein Stück eines Artikels mit Rückverfolgung «einzeln» oder «Los» wird gescannt; ohne
  Scan nachgetragen braucht einen Grund (``scan_problem``). «Ohne» Rückverfolgung braucht keinen.
* **Fertig** (R44): jeder Schritt jedes Stücks erledigt (und geprüft) oder «nicht nötig» – oder das Stück gesperrt.

Rein: keine Datenbank.
"""

from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any, Iterable, Iterator, Optional

from .errors import Conflict, Invalid

#: Die Tatsachen.
DONE, SKIPPED, UNDONE = "done", "skipped", "undone"
#: Der Stand eines Stücks an einem Schritt (abgeleitet, E11 dazu: wartet auf die Prüfung, Nacharbeit, gesperrt).
STATES = {"done": "erledigt", "skipped": "nicht nötig", "next": "ist dran", "later": "später",
          "check": "wartet auf Prüfung", "confirm": "wartet auf Bestätigung", "rework": "Nacharbeit",
          "blocked": "gesperrt", "wait": "wartet"}
#: Die Arten einer Tatsache im Protokoll – je ein Wort.
KINDS = {DONE: "erledigt", SKIPPED: "nicht nötig", UNDONE: "zurückgenommen"}
#: Die Arten einer Abweichung im Auftrag (E11, ``order_deviations``) – je ein Wort.
DEVIATIONS = {"early": "vor der Prüfung gemacht", "drop": "Prüfpunkt weggelassen",
              "skip": "nicht nötig – Prüfpunkte fallen weg", "other": "anders gemacht",
              "adopt": "neue Fassung übernommen", "keep": "bisherige Fassung behalten",
              "proof": "ohne Nachweis gemacht – geprüft", "added": "Schritt dazu, nur hier"}
#: Die Nummern der Schritte, die nur in einem Auftrag gelten (``Line``) – weit über jeder Fassung (``template.STEPS_MAX``).
ADDED = 1001
#: So lange nimmt, wer es eben tat, ohne Grund zurück (die Oberfläche zeigt 5 s «Rückgängig»; der Rest ist Netz).
UNDO_SECONDS = 60
#: Was einen Schritt hinter sich lässt (für die Reihe) – «wartet auf Prüfung» lässt weiterarbeiten (R34).
PASSED = (DONE, SKIPPED)
_HOLDING = ("check", "confirm")


class Line:
    """►►► **Die Schritte eines Auftrags, der Reihe nach, je mit fester Nummer** – die EINE Stelle fürs Nachschlagen und für
    «davor» und «danach». ◄◄◄ Die Nummer sagt, WELCHER Schritt es ist (an ihr hängen Tatsachen, Antworten, Termine, Material,
    Aufgaben); wo er steht, sagt nur diese Liste (``place``). In der Fassung ist der Platz die Nummer (sie ändert sich nie),
    ein Schritt nur in diesem Auftrag trägt eine eigene ab ``ADDED``.

    Mit Absicht ohne ``[]``, ``len`` und Schleife: wer mit der Nummer rechnet (``steps[n - 1]``), scheitert sofort."""

    __slots__ = ("_rows",)

    def __init__(self, rows: Iterable[tuple[int, dict[str, Any]]] = ()):
        self._rows = dict(rows)

    @classmethod
    def of(cls, steps: Iterable[dict[str, Any]]) -> "Line":
        """Die Schritte einer Fassung: der Platz ist die Nummer."""
        return cls(enumerate(steps, start=1))

    def __bool__(self) -> bool:
        return bool(self._rows)

    def __contains__(self, n: int) -> bool:
        return n in self._rows

    @property
    def numbers(self) -> tuple[int, ...]:
        return tuple(self._rows)

    @property
    def steps(self) -> list[dict[str, Any]]:
        """Nur die Inhalte, der Reihe nach – für Regeln, denen die Nummer gleich ist."""
        return list(self._rows.values())

    def items(self) -> Iterator[tuple[int, dict[str, Any]]]:
        return iter(self._rows.items())

    def get(self, n: Optional[int]) -> dict[str, Any]:
        """Der Schritt ``n`` – leer, wenn es ihn hier nicht gibt."""
        return self._rows.get(n, {})

    def place(self, n: int) -> int:
        """Der wievielte er ist, ab 1 – das sieht der Mensch."""
        return self.numbers.index(n) + 1 if n in self else n

    def what(self, n: int) -> str:
        return str(self.get(n).get("what") or f"Schritt {self.place(n)}")

    def before(self, n: int) -> tuple[int, ...]:
        return self.numbers[:self.place(n) - 1]

    def after(self, n: int) -> tuple[int, ...]:
        """Was danach kommt – nach 0 (dem Anfang) alles."""
        return self.numbers[self.place(n):] if n else self.numbers

    def with_step(self, after: int, n: int, step: dict[str, Any]) -> "Line":
        """Dieselbe Linie mit Schritt ``n`` gleich nach ``after`` (0: am Anfang)."""
        rows = list(self._rows.items())
        at = self.place(after) if after else 0
        return Line([*rows[:at], (n, step), *rows[at:]])


@dataclass(frozen=True)
class Fact:
    """Eine Tatsache an einem Schritt, wie die Ableitung sie braucht."""

    id: int
    step: int
    piece: Optional[int]
    kind: str
    undoes: Optional[int] = None
    #: Wer (``user_profiles.id``).
    by: Optional[int] = None


@dataclass(frozen=True)
class Answer:
    """►► Eine Antwort auf einen Prüfpunkt (E11, R30) – an einem «erledigt» (``fact``), je Prüfpunkt (``point``, ab 0).
    ``good`` = gut · nicht gut · ``None`` (ohne Soll); ``corrects`` = die Antwort, die sie berichtigt. ◄◄"""

    id: int
    fact: int
    point: int
    good: Optional[bool]
    by: Optional[int] = None
    corrects: Optional[int] = None


@dataclass(frozen=True)
class Finding:
    """Ein Befund (R32): Prüfpunkt ``point`` nicht gut im Durchlauf ``passes``; ``left`` = wie oft noch nacharbeiten
    (0: gesperrt)."""

    point: int
    passes: int
    left: int


@dataclass
class Progress:
    """Der Stand eines Auftrags: je Einheit (Stück oder ``None``) und Schritt (feste Nummer) ein Wort aus ``STATES`` – keines,
    wo der Schritt für die Einheit nicht gilt (sie war schon abgeschlossen, als er dazukam)."""

    line: Line
    units: list[Optional[int]]
    state: dict[tuple[Optional[int], int], str] = field(default_factory=dict)
    #: Die gültige (jüngste) «erledigt»-Tatsache je (Einheit, Schritt) bzw. je Schritt für «nicht nötig».
    done: dict[tuple[Optional[int], int], int] = field(default_factory=dict)
    skipped: dict[int, int] = field(default_factory=dict)
    #: Alle gültigen «erledigt» je (Einheit, Schritt), der Reihe nach – die Durchläufe (Nacharbeit, R32).
    passes: dict[tuple[Optional[int], int], list[int]] = field(default_factory=dict)
    #: Der Befund je (Einheit, Schritt), solange er gilt.
    findings: dict[tuple[Optional[int], int], Finding] = field(default_factory=dict)
    #: Wer den Schritt an der Einheit erledigt hat (``user_profiles.id``, jeder Durchlauf) – T3.
    doers: dict[tuple[Optional[int], int], set[int]] = field(default_factory=dict)
    #: Die gültige Antwort je (Tatsache, Prüfpunkt).
    answers: dict[tuple[int, int], Answer] = field(default_factory=dict)
    #: Einheiten mit gültigem Schluss (E13) – für den Ablauf zu Ende, wie auch immer sie dastehen.
    ended: set[int] = field(default_factory=set)
    #: Einheiten, die ausserhalb der Prüfpunkte gesperrt sind (Marke am Stück) oder gesperrt abgeschlossen wurden.
    barred: set[int] = field(default_factory=set)
    #: (Stück, Schritt), die nicht zusammengehören: es war schon abgeschlossen, als der Schritt dazukam.
    never: set[tuple[Optional[int], int]] = field(default_factory=set)

    def next_of(self, unit: Optional[int]) -> Optional[int]:
        """Der Schritt, an dem diese Einheit steht (dran, Nacharbeit, wartet) – ``None``: sie ist durch oder gesperrt."""
        return next((n for n in self.line.numbers if self.state.get((unit, n)) in ("next", "rework", "wait")),
                    None)

    def line_of(self, unit: Optional[int]) -> Line:
        """Die Schritte, die für diese Einheit gelten."""
        return Line((n, s) for n, s in self.line.items() if (unit, n) not in self.never)

    def at(self, n: int) -> list[Optional[int]]:
        """Die Einheiten, die an Schritt ``n`` zu tun sind (dran oder Nacharbeit) – «wartet» zählt nicht (R33), eine
        abgeschlossene nie."""
        return [u for u in self.units if u not in self.ended and self.state.get((u, n)) in ("next", "rework")]

    def todo(self, n: int) -> list[Optional[int]]:
        """Die Einheiten, an denen Schritt ``n`` noch zu machen ist – jetzt oder später (für «gebraucht», R39)."""
        return [u for u in self.units if u not in self.ended
                and self.state.get((u, n)) in ("next", "rework", "wait", "later") and not self.blocked(u)]

    def needs(self, n: int) -> list[Optional[int]]:
        """Die Einheiten, die für Schritt ``n`` noch Material brauchen – ohne die Nacharbeit: ihres ist schon darin."""
        return [u for u in self.todo(n) if self.state.get((u, n)) != "rework"]

    def checking(self, n: int) -> list[Optional[int]]:
        """Die Einheiten, die an Schritt ``n`` auf die zweite Person warten (T3)."""
        return [u for u in self.units if self.state.get((u, n)) == "check"]

    def blocked(self, unit: Optional[int]) -> bool:
        """Gesperrt – durch eine Prüfung (T4) oder von Hand (``barred``)."""
        return unit in self.barred or any(self.state.get((unit, n)) == "blocked" for n in self.line.numbers)

    @property
    def finished(self) -> bool:
        """R44: jede Einheit durch – jeder Schritt erledigt (und geprüft) oder «nicht nötig» – oder gesperrt (R41:
        der Schluss gilt auch für gesperrte), oder abgeschlossen (E13)."""
        return all(u in self.ended or self.blocked(u) or self.through(u)
                   for u in self.units)

    def through(self, unit: Optional[int]) -> bool:
        """Jeder Schritt, der für die Einheit gilt, ist erledigt (und geprüft) oder «nicht nötig»."""
        return all(self.state[(unit, n)] in PASSED for n in self.line_of(unit).numbers)

    def closed(self, n: int) -> bool:
        """Ist an Schritt ``n`` nichts mehr zu tun – an keiner Einheit?"""
        return all(self.blocked(u) or self.state.get((u, n), DONE) in PASSED for u in self.units)

    def count(self) -> tuple[int, int]:
        """Wie weit – (erledigt oder nicht nötig, alle) über Einheiten × Schritte."""
        return sum(1 for v in self.state.values() if v in PASSED), len(self.state)


def live(facts: Iterable[Fact]) -> list[Fact]:
    """Die Tatsachen, die gelten: weder zurückgenommen noch selbst eine Rücknahme."""
    rows = list(facts)
    gone = {f.undoes for f in rows if f.kind == UNDONE}
    return [f for f in rows if f.kind != UNDONE and f.id not in gone]


def live_answers(answers: Iterable[Answer]) -> dict[tuple[int, int], Answer]:
    """Die gültige Antwort je (Tatsache, Prüfpunkt) – die jüngste Berichtigung (R30)."""
    rows = sorted(answers, key=lambda a: a.id)
    replaced = {a.corrects for a in rows if a.corrects is not None}
    return {(a.fact, a.point): a for a in rows if a.id not in replaced}


def _checks(step: dict[str, Any], dropped: set[tuple[int, int]], n: int) -> list[tuple[int, dict[str, Any]]]:
    """Die Prüfpunkte eines Schritts, die gelten – ohne die, die als Abweichung wegfielen (R37)."""
    return [(j, c) for j, c in enumerate(step.get("checks") or [])
            if isinstance(c, dict) and (n, j) not in dropped]


def active_checks(step: dict[str, Any], dropped: set[tuple[int, int]], n: int) -> list[tuple[int, dict[str, Any]]]:
    """Die Prüfpunkte von Schritt ``n``, die gelten – (Nummer ab 0, Prüfpunkt)."""
    return _checks(step, dropped, n)


def _judged(step: dict[str, Any], n: int, fact: int, passes: int, got: dict[tuple[int, int], Answer],
            dropped: set[tuple[int, int]]) -> str:
    """Der Stand eines erledigten Durchlaufs: ``done`` · ``check`` (die zweite Person fehlt) · ``finding:<j>`` ."""
    waiting = False
    for j, check in _checks(step, dropped, n):
        answer = got.get((fact, j))
        if answer is None:
            waiting = waiting or check.get("by") == "other"
            continue
        if answer.good is False:
            return f"finding:{j}"
    return "check" if waiting else DONE


def _left(step: dict[str, Any], j: int, passes: int) -> int:
    """Wie oft noch nacharbeiten nach ``passes`` Durchläufen – 0 bei «sperren» oder am Ende (T4)."""
    check = (step.get("checks") or [])[j]
    if check.get("if_bad") != "rework":
        return 0
    return max(0, int(check.get("rework_max") or 0) - (passes - 1))


def progress(line: Line, pieces: list[int], facts: Iterable[Fact], answers: Iterable[Answer] = (),
             dropped: Iterable[tuple[int, int]] = (), confirmed: Iterable[int] = (), ended: Iterable[int] = (),
             barred: Iterable[int] = (), without: Iterable[tuple[int, int]] = ()) -> Progress:
    """►►► **Der Stand** – je Einheit der Reihe nach (R28): erledigt · nicht nötig · ist dran · später, dazu (E11)
    wartet auf Prüfung (R33) · wartet auf Bestätigung (T8) · Nacharbeit (R32) · gesperrt (T4) · wartet (der Schritt
    nach einer offenen Prüfung, R33 – erledigen geht trotzdem, als Abweichung R34). ``dropped`` = die weggefallenen
    Prüfpunkte (Schritt, Prüfpunkt); ``confirmed`` = die «nicht nötig», die eine zweite Person bestätigt hat;
    ``ended`` = die Stücke mit gültigem Schluss, ``barred`` = die von Hand gesperrten: der erste offene Schritt eines
    solchen heisst «gesperrt»; ``without`` = (Stück, Schritt), die nicht zusammengehören: es war abgeschlossen, bevor der
    Schritt dazukam. ◄◄◄"""
    units: list[Optional[int]] = list(pieces) if pieces else [None]
    out = Progress(line=line, units=units, ended=set(ended), barred=set(barred), never=set(without))
    drops, ok = set(dropped), set(confirmed)
    for f in live(facts):
        if f.kind == SKIPPED:
            out.skipped[f.step] = f.id
        elif f.kind == DONE:
            out.done[(f.piece, f.step)] = f.id
            out.passes.setdefault((f.piece, f.step), []).append(f.id)
            if f.by is not None:
                out.doers.setdefault((f.piece, f.step), set()).add(f.by)
    out.answers = live_answers(answers)
    for u in units:
        reached = waiting = False
        for n, step in out.line_of(u).items():
            base = _base(step, n, u, out, drops, ok)
            if u in out.barred and base not in PASSED:
                out.state[(u, n)], reached = ("later" if reached else "blocked"), True
            elif base in PASSED or base in _HOLDING:
                out.state[(u, n)] = base
                waiting = waiting or base in _HOLDING
            elif base in ("rework", "blocked"):
                out.state[(u, n)], reached = base, True
            elif not reached:
                out.state[(u, n)], reached = ("wait" if waiting else "next"), True
            else:
                out.state[(u, n)] = "later"
    return out


def _base(step: dict[str, Any], n: int, u: Optional[int], out: Progress, drops: set[tuple[int, int]],
          ok: set[int]) -> Optional[str]:
    """Der Stand aus den Tatsachen allein (ohne die Reihe) – ``None``: noch nichts geschehen."""
    passes = out.passes.get((u, n), [])
    if passes:
        judged = _judged(step, n, passes[-1], len(passes), out.answers, drops)
        if not judged.startswith("finding:"):
            return judged
        j = int(judged.split(":", 1)[1])
        left = _left(step, j, len(passes))
        out.findings[(u, n)] = Finding(point=j, passes=len(passes), left=left)
        return "rework" if left > 0 else "blocked"
    if n in out.skipped:
        needs = bool(_checks(step, drops, n))
        return "confirm" if needs and out.skipped[n] not in ok else SKIPPED
    return None


def number_problem(line: Line, n: int) -> Optional[str]:
    """Gibt es Schritt ``n`` an diesem Auftrag?"""
    return None if n in line else f"Schritt {n} gibt es in dieser Fassung nicht."


def assert_number(line: Line, n: int) -> None:
    """Zweite Form von ``number_problem`` – weist ab."""
    why = number_problem(line, n)
    if why:
        raise Invalid(why, field="step")


def done_problem(line: Line, prog: Progress, n: int, unit: Optional[int],
                 unit_word: str = "") -> Optional[tuple[str, str]]:
    """►► **Warum Schritt ``n`` an dieser Einheit nicht erledigt werden kann** – (Feld, Satz) oder ``None``. Ein
    Schritt, der auf eine offene Prüfung davor wartet («wartet»), geht – als Abweichung «vor der Prüfung gemacht»
    (R34, ``early``). ◄◄"""
    if missing := number_problem(line, n):
        return "step", missing
    if unit not in prog.units:
        if unit is None:
            return "piece", "Welches Stück? Der Auftrag hat Stücke – scannen oder wählen."
        return "piece", f"Das Stück {unit_word} ist nicht in diesem Auftrag."
    if unit in prog.ended:
        return "piece", f"Das Stück {unit_word} ist abgeschlossen – zuerst den Schluss zurücknehmen."
    state = prog.state[(unit, n)]
    at = f" an {unit_word}" if unit_word else ""
    if state == DONE:
        return "step", f"«{line.what(n)}» ist{at} schon erledigt."
    if state == SKIPPED:
        return "step", f"«{line.what(n)}» ist als «nicht nötig» vermerkt."
    if state == "check":
        return "step", f"«{line.what(n)}» ist{at} erledigt und wartet auf die Prüfung durch jemand anderes."
    if state == "confirm":
        return "step", f"«{line.what(n)}» ist «nicht nötig» und wartet auf die Bestätigung einer zweiten Person."
    if state == "blocked":
        from . import gates
        return "step", gates.check("T4", line, prog, n, unit) or f"Das Stück {unit_word} ist gesperrt."
    if state == "later":
        first = prog.next_of(unit)
        if first is None:
            return "step", f"Das Stück {unit_word} ist gesperrt – es geht nicht weiter."
        return "step", f"Zuerst «{line.what(first)}» erledigen – die Schritte laufen der Reihe nach."
    return None


def early(prog: Progress, n: int, unit: Optional[int]) -> list[int]:
    """►► **R34: die offenen Prüfungen davor** – die Schritte vor ``n``, die an dieser Einheit noch auf die zweite
    Person (oder die Bestätigung) warten. Erledigt man ``n`` trotzdem, ist das die Abweichung «vor der Prüfung
    gemacht». ◄◄"""
    return [m for m in prog.line.before(n) if prog.state.get((unit, m)) in _HOLDING]


def early_note(line: Line, prog: Progress, n: int, unit: Optional[int]) -> Optional[str]:
    """Der Satz vor dem Erledigen zu ``early`` – was noch fehlt und was daraus wird; ``None``: nichts offen (R34)."""
    open_ = [f"«{line.what(m)}»" for m in early(prog, n, unit)]
    if not open_:
        return None
    return (f"Die Prüfung von {', '.join(open_)} fehlt noch – wird «{line.what(n)}» trotzdem erledigt, steht das "
            "als Abweichung im Protokoll.")


def answers_problem(line: Line, n: int, given: dict[int, Any], dropped: set[tuple[int, int]],
                    second: bool) -> Optional[tuple[str, str]]:
    """►► **R29, R31: sind genau die Prüfpunkte beantwortet, die hier dran sind?** – beim Erledigen jeder Prüfpunkt
    «wer es macht», bei der zweiten Person jeder «jemand anderes» (beide ohne die weggefallenen). ``given`` =
    Prüfpunkt → Antwort. (Feld, Satz) oder ``None``. ◄◄"""
    step = line.get(n)
    want = {j for j, c in _checks(step, dropped, n) if (c.get("by") == "other") == second}
    known = {j for j, _ in _checks(step, dropped, n)}
    for j in given:
        if j not in known:
            return "answers", f"Prüfpunkt {j + 1} gibt es an «{line.what(n)}» nicht (oder er fiel weg)."
        if j not in want:
            who = "die zweite Person" if not second else "wer den Schritt macht"
            return "answers", f"Prüfpunkt {j + 1} beantwortet {who}."
    missing = sorted(want - set(given))
    if missing:
        ask = (step.get("checks") or [])[missing[0]].get("ask")
        return "answers", f"«{ask}» ist noch nicht beantwortet – jeder Prüfpunkt ist Pflicht (R31)."
    return None


def skip_problem(line: Line, prog: Progress, n: int, reason: Any) -> Optional[tuple[str, str]]:
    """►► **Warum Schritt ``n`` nicht «nicht nötig» sein kann** (R36) – (Feld, Satz) oder ``None``. ◄◄"""
    if missing := number_problem(line, n):
        return "step", missing
    if line.get(n).get("sometimes") is not True:
        return "step", f"«{line.what(n)}» ist immer nötig – «nicht nötig» gibt es nur an einem «manchmal»-Schritt."
    if n in prog.skipped:
        return "step", f"«{line.what(n)}» ist schon als «nicht nötig» vermerkt."
    if all(prog.state.get((u, n), DONE) in (DONE, "check", "rework", "blocked") for u in prog.units):
        return "step", f"«{line.what(n)}» ist schon erledigt."
    if not str(reason or "").strip():
        return "reason", "Warum ist es nicht nötig? Ein Satz genügt."
    return None


def undo_problem(line: Line, prog: Progress, fact: Fact) -> Optional[str]:
    """►► **Warum diese Tatsache nicht zurückgenommen werden kann** – oder ``None``. Nur, solange danach an
    denselben Stücken nichts erledigt ist (die Reihe bleibt lückenlos). ◄◄"""
    if fact.kind == DONE and fact.id not in prog.passes.get((fact.piece, fact.step), []):
        return "Das ist schon zurückgenommen."
    if fact.kind == SKIPPED and prog.skipped.get(fact.step) != fact.id:
        return "Das ist schon zurückgenommen."
    if fact.kind not in (DONE, SKIPPED):
        return "Eine Rücknahme nimmt man nicht zurück."
    if fact.kind == DONE and prog.done.get((fact.piece, fact.step)) != fact.id:
        return "Danach kam eine Nacharbeit – zuerst die zurücknehmen."
    others = {j for j, c in enumerate(line.get(fact.step).get("checks") or []) if c.get("by") == "other"}
    if fact.kind == DONE and any(a.fact == fact.id and a.point in others for a in prog.answers.values()):
        return "Das hat jemand anderes schon geprüft – eine Antwort berichtigen statt zurücknehmen."
    touched = [fact.piece] if fact.kind == DONE else [u for u in prog.units if (u, fact.step) not in prog.done]
    for u in touched:
        later = [n for n in line.after(fact.step) if (u, n) in prog.done]
        if later:
            return f"Danach ist «{line.what(later[-1])}» schon erledigt – zuerst das zurücknehmen."
    return None


# ─── Ein Schritt dazu, nur in diesem Auftrag (R86) ──────────────────────────────────────────────────

def next_number(line: Line) -> int:
    """Die feste Nummer des nächsten Schritts, der dazukommt – je Auftrag einmal vergeben, sagt nichts über den Platz."""
    return max((n for n in line.numbers if n >= ADDED), default=ADDED - 1) + 1


def free_after(line: Line, facts: Iterable[Fact]) -> tuple[int, ...]:
    """►► **Nach welchen Schritten noch einer Platz hat** (0: am Anfang) – dort, wo danach an keinem Stück etwas erledigt oder
    als nicht nötig vermerkt ist, auch an keinem verschrotteten. ◄◄ Sonst fehlte es einem Stück, das schon weiter ist."""
    reached = {f.step for f in live(facts)}
    last = next((n for n in reversed(line.numbers) if n in reached), 0)
    return (last, *line.after(last))


def place_problem(line: Line, facts: Iterable[Fact], after: int) -> Optional[str]:
    """Warum nach ``after`` kein Schritt dazukommt – der Satz nennt, was schon getan ist und wo es als Erstes geht."""
    if after and after not in line:
        return number_problem(line, after)
    free = free_after(line, facts)
    if after in free:
        return None
    return f"«{line.what(free[0])}» ist schon erledigt oder nicht nötig. Ein neuer Schritt geht erst danach."


def scan_problem(trace: Optional[str], scanned: bool, reason: Any) -> Optional[str]:
    """►► **R10, R57**: ein Stück mit Rückverfolgung wird gescannt; ohne Scan nachgetragen trägt es einen Grund. ◄◄
    ``trace`` = die Rückverfolgung des Artikels (``single`` · ``lot`` · ``none``), ``None`` = ohne Stück."""
    if trace in (None, "none") or scanned or str(reason or "").strip():
        return None
    return "Ohne Scan nachgetragen – warum? Ein Satz genügt (es gibt kein Offline-Arbeiten)."


def undo_needs_reason(own: bool, seconds: float) -> bool:
    """Wer es eben selbst tat, nimmt ohne Grund zurück (``UNDO_SECONDS``); sonst mit Grund."""
    return not (own and 0 <= seconds <= UNDO_SECONDS)


# ─── Mitmachen (Inhaber 22.12.2026) ─────────────────────────────────────────────────────────────────

#: Kürzer am Schritt zählt nicht als mitgemacht – ein Fehlgriff nimmt niemandem das Prüfen (wie das Zurücknehmen ohne Grund).
JOINED = timedelta(seconds=60)


def with_helpers(prog: Progress, facts: Iterable[tuple[int, Any]], holds: Iterable[tuple[int, int, Any, Any]]) -> None:
    """►►► **Wer am Schritt war, hat ihn mitgemacht** – und prüft ihn nie als zweite Person (T3). ◄◄◄ Sonst prüfte, wer
    den Träger mit eingehoben hat, die eigene Arbeit; «erledigt» tippt ja nur einer. ``facts`` = (Tatsache, Zeitpunkt),
    ``holds`` = (Schritt, ``user_profiles.id``, von, bis). Es zählt an jedem Stück, dessen «erledigt» nach dem Beginn
    kam – was vorher fertig war, darf die Person prüfen. Rein; ergänzt ``prog.doers``."""
    at = dict(facts)
    rows = [h for h in holds if h[3] - h[2] >= JOINED]
    for (unit, n), done in prog.passes.items():
        joined = {by for step, by, start, _ in rows if step == n and any(at[f] > start for f in done if f in at)}
        if joined:
            prog.doers.setdefault((unit, n), set()).update(joined)


# ─── Die Zeit auf der Aufgabe (R50, Inhaber 21.12.2026: abgeleitet aus «Nehmen») ────────────────────

def stretches(blocks: Iterable[tuple[Any, Any]], takes: Iterable[tuple[Any, Optional[int]]],
              fixes: Iterable[tuple[Any, Any, Optional[int]]] = ()) -> Iterator[tuple[Any, Any, Any, Optional[int]]]:
    """►►► **Wohin die gestempelte Zeit gehört** – rein. ◄◄◄ ``blocks`` = die gestempelten Blöcke (von, bis);
    ``takes`` = je «Nehmen» oder «Loslassen» (Zeitpunkt, Datensatz oder ``None``), aufsteigend; ``fixes`` = die
    zugeordneten Spannen (von, bis, Datensatz) in der Folge, in der sie eingetragen wurden – sie gehen vor, die jüngste
    zuerst. Eine Minute eines Blocks gehört zum Datensatz der jüngsten Aufgabe, die davor genommen wurde; sonst ``None``
    («ohne Auftrag»). Je Stück Zeit (Beginn des Blocks, von, bis, Datensatz)."""
    marks = sorted(takes, key=lambda t: t[0])
    order = list(enumerate(fixes))
    order.sort(key=lambda f: f[1][0])
    longest = max((f[1] - f[0] for _, f in order), default=None)
    starts = [f[0] for _, f in order]
    at, current = 0, None
    for a, b in sorted(blocks):
        if b <= a:
            continue
        while at < len(marks) and marks[at][0] <= a:
            current, at = marks[at][1], at + 1
        cuts = [(a, current)]
        while at < len(marks) and marks[at][0] < b:
            current, at = marks[at][1], at + 1
            cuts.append((marks[at - 1][0], current))
        near = ([order[k] for k in range(bisect_left(starts, a - longest), bisect_left(starts, b))]
                if longest is not None else [])
        ends = [c[0] for c in cuts[1:]] + [b]
        for (start, obj), end in zip(cuts, ends):
            for x, y, found in _overlaid(start, end, obj, near):
                yield a, x, y, found


def _overlaid(start: Any, end: Any, obj: Optional[int], fixes: list[tuple[int, tuple[Any, Any, Optional[int]]]]
              ) -> Iterator[tuple[Any, Any, Optional[int]]]:
    """Ein Stück Zeit mit den Zuordnungen darüber – je Teil gilt die jüngste, die ihn deckt."""
    hit = [f for f in fixes if f[1][0] < end and f[1][1] > start]
    edges = sorted({start, end} | {t for _, f in hit for t in f[:2] if start < t < end})
    for x, y in zip(edges, edges[1:]):
        over = max((f for f in hit if f[1][0] <= x and f[1][1] >= y), key=lambda f: f[0], default=None)
        yield x, y, over[1][2] if over else obj


def spans(blocks: Iterable[tuple[Any, Any]], takes: Iterable[tuple[Any, Optional[int]]],
          fixes: Iterable[tuple[Any, Any, Optional[int]]] = ()) -> Iterator[tuple[Any, Optional[int], float]]:
    """Je Stück Zeit (Beginn des Blocks, Datensatz, Minuten) – ``stretches``."""
    for a, x, y, obj in stretches(blocks, takes, fixes):
        yield a, obj, (y - x).total_seconds() / 60


def assign(blocks: Iterable[tuple[Any, Any]], takes: Iterable[tuple[Any, Optional[int]]],
           fixes: Iterable[tuple[Any, Any, Optional[int]]] = ()) -> dict[Optional[int], float]:
    """►► Die Zeit je Datensatz (``spans``). So ist die Summe aller Datensätze nie mehr als gestempelt – genau gleich
    (Invariante I39). ◄◄"""
    out: dict[Optional[int], float] = {}
    for _, obj, n in spans(blocks, takes, fixes):
        out[obj] = out.get(obj, 0.0) + n
    return out


# ─── Die Tore T3, T4, T8 (E11) ──────────────────────────────────────────────────────────────────────

from . import gates  # noqa: E402 – das Gerüst lädt dieses Modul selbst (``gates._MODULES``)


def _named(skills: Iterable[str]) -> str:
    return " oder ".join(f"«{s}»" for s in skills)


def _skilled_problem(may: bool, skills: Iterable[str] = ()) -> Optional[str]:
    named = _named(skills)
    if not may and named:
        return gates.Problem(f"Die zweite Prüfung macht, wer die Fähigkeit {named} hat – oder der Admin.",
                             field="answers")
    if not may:
        return gates.Problem("Die zweite Prüfung macht, wer eine Fähigkeit des Schritts hat – oder der Admin.",
                             field="answers")
    return None


@gates.gate("T3", error=Conflict)
def second_problem(actor: int, doers: set[int], may: bool, skills: Iterable[str] = (),
                   reason: Optional[str] = None) -> Optional[str]:
    """►► **Tor T3 «zweite»** (R33): die zweite Prüfung macht nur, wer eine Fähigkeit des Schritts hat (Inhaber
    21.12.2026) oder der Admin; wer den Schritt an diesem Stück erledigte oder mitmachte (in irgendeinem Durchlauf),
    prüft allein nur mit ``reason`` (Inhaber 31.12.2026) – «allein geprüft» steht an der Prüfung. ◄◄
    ``actor`` und ``doers`` sind ``user_profiles.id``; ``skills`` nennt der Satz."""
    why = _skilled_problem(may, skills)
    if why is None and actor in doers and not reason:
        named = _named(skills)
        return gates.Problem(f"Das prüft jemand anderes{f' mit {named}' if named else ''}. Wer es gemacht oder mitgemacht hat, "
                             "prüft allein nur mit einem Grund.", field="reason")
    return why


@gates.gate("T4", error=Conflict)
def rework_problem(line: Line, prog: Progress, n: int, unit: Optional[int]) -> Optional[str]:
    """►► **Tor T4 «nacharbeit»** (R32): nach dem letzten erlaubten Mal (oder bei «sperren» sofort) ist das Stück
    gesperrt – an diesem Schritt geht nichts mehr. ``None``: es ist nicht gesperrt. ◄◄"""
    finding = prog.findings.get((unit, n))
    if finding is None or finding.left > 0:
        return None
    check = (line.get(n).get("checks") or [])[finding.point]
    if check.get("if_bad") == "rework":
        return (f"«{check.get('ask')}» war nach {finding.passes - 1} Nacharbeit"
                f"{'en' if finding.passes - 1 != 1 else ''} nicht gut – das Stück ist gesperrt.")
    return f"«{check.get('ask')}» war nicht gut – das Stück ist gesperrt."


@gates.gate("T8", error=Conflict)
def skip_second_problem(actor: int, by: set[int], may: bool) -> Optional[str]:
    """►► **Tor T8 «manchmal»** (R36, R37): fallen Prüfpunkte weg («nicht nötig» an einem Schritt mit Prüfpunkten,
    ein Prüfpunkt weg), bestätigt eine zweite Person – nie, wer es wollte; mit einer Fähigkeit des Schritts oder
    Admin. ◄◄"""
    if actor in by:
        return gates.Problem("Nie prüft, wer es wegfallen liess – das bestätigt jemand anderes.", field="answers")
    return _skilled_problem(may)
