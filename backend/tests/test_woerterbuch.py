"""►►► **R83: kein altes Wort im Backend** (Zielbild Fassung 9, §7.5; Bauplan E0). ◄◄◄

Was das Backend sagt (Abweisungen, Wörter des Verlaufs, Beschreibungen der Felder für Mensch und
KI), steht in festen Zeichenketten. Keine davon trägt ein Wort aus ``domain/words.NEVER`` –
ausser in der Quelle selbst (``domain/words.py``). **Die Ausnahmeliste ist leer** (seit E1:
der alte Kern ist entfernt). Docstrings und
Kommentare zählen nicht (sie beschreiben auch, was es nicht mehr gibt).

Die Oberfläche prüft dasselbe in ``frontend/scripts/words.test.mjs``. Gegenprobe (von Hand,
Dezember 2026): «Instanz» in eine Abweisung von ``services/documents.py`` → rot.
"""

import ast
import pathlib

from app.domain import words

APP = pathlib.Path(__file__).resolve().parents[1] / "app"

#: ►► **Die Quelle der Wörter** – sie nennt die verbotenen Wörter, um sie zu verbieten. Keine
#: Ausnahme, sondern der Gegenstand des Wächters. ◄◄
SOURCE = "domain/words.py"

#: ►► **Die Ausnahmeliste – leer seit E1** (der alte Kern ist weg). Eine neue Ausnahme braucht
#: einen Grund und einen Entscheid; ein Fachbegriff mit einem alten Wort gehört stattdessen nach
#: ``words.ALLOWED`` («Reverse Charge»). ◄◄
EXCEPTIONS: dict[str, str] = {}


def _docstrings(tree: ast.AST) -> set[int]:
    out = set()
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if (isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                and body and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str)):
            out.add(id(body[0].value))
    return out


def old_words(source: str) -> list[tuple[int, list[str]]]:
    """Jede feste Zeichenkette (ohne Docstring) mit einem verbotenen Wort: (Zeile, Wörter)."""
    tree = ast.parse(source)
    docs = _docstrings(tree)
    return [(n.lineno, found) for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs
            and (found := words.forbidden_in(n.value))]


def test_no_old_word_outside_the_exceptions():
    bad = []
    for path in sorted(APP.rglob("*.py")):
        rel = path.relative_to(APP).as_posix()
        if rel in EXCEPTIONS or rel == SOURCE:
            continue
        bad += [f"{rel}:{line} → {', '.join(found)}" for line, found in old_words(path.read_text())]
    assert not bad, ("Ein altes Wort (domain/words.NEVER) – nimm das Wort aus dem Wörterbuch:\n  "
                     + "\n  ".join(bad))


def test_the_exception_list_is_empty():
    """Seit E1 trägt keine Datei mehr ein altes Wort – die Liste bleibt leer."""
    assert EXCEPTIONS == {}


def test_the_exceptions_do_not_rot():
    """Jede Ausnahme gibt es noch – und sie trägt noch ein altes Wort (sonst weg damit)."""
    stale = [rel for rel in EXCEPTIONS
             if not (APP / rel).exists() or not old_words((APP / rel).read_text())]
    assert not stale, f"Aus der Ausnahmeliste streichen: {stale}"


def test_the_guard_sees_its_bug_form():
    """Gegen die Bug-Form: eine Abweisung mit «Einzelinstanzen» wird gesehen, ein Docstring und
    das Feld «Los / Charge-Nr.» nicht."""
    src = ('def f():\n    """Die Instanz von früher."""\n'
           '    raise Invalid("Zwei Einzelinstanzen fehlen.")\n'
           'LABEL = "Los / Charge-Nr."\n')
    assert old_words(src) == [(3, ["Einzelinstanzen"])]
    assert words.forbidden_in("Kompetenzen und Chargennummer") == ["Kompetenzen", "Chargennummer"]
    assert words.forbidden_in("Fassung · Stück · Inhalt · Los") == []
    assert words.forbidden_in("0 % Reverse Charge, aber eine Charge") == ["Charge"]
