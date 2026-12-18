"""►►► **R83: kein altes Wort im Backend** (Zielbild Fassung 9, §7.5; Bauplan E0). ◄◄◄

Was das Backend sagt (Abweisungen, Wörter des Verlaufs, Beschreibungen der Felder für Mensch und
KI), steht in festen Zeichenketten. Keine davon trägt ein Wort aus ``domain/words.NEVER`` –
ausser in den Dateien der Ausnahmeliste: dem alten Kern, den E1 entfernt, und den wenigen
bleibenden Stellen, die heute noch ein altes Wort tragen. **E1 leert die Liste.** Docstrings und
Kommentare zählen nicht (sie beschreiben auch, was es nicht mehr gibt).

Die Oberfläche prüft dasselbe in ``frontend/scripts/words.test.mjs``. Gegenprobe (von Hand,
Dezember 2026): «Instanz» in eine Abweisung von ``services/documents.py`` → rot.
"""

import ast
import pathlib

from app.domain import words

APP = pathlib.Path(__file__).resolve().parents[1] / "app"

#: ►► **Die Ausnahmeliste** – Datei → warum sie heute noch ein altes Wort trägt. ◄◄
KERN = "alter Kern – E1 entfernt die Datei"
EXCEPTIONS = {
    "domain/chain.py": KERN, "domain/loop.py": KERN, "domain/modules.py": KERN,
    "domain/statuses.py": KERN, "domain/voucher.py": KERN,
    "routers/instances.py": KERN, "routers/orders.py": KERN, "routers/places.py": KERN,
    "schemas/article.py": KERN, "schemas/order.py": KERN, "schemas/process.py": KERN,
    "services/articles.py": KERN, "services/consumption.py": KERN, "services/flow.py": KERN,
    "services/instances.py": KERN, "services/kern.py": KERN, "services/loop.py": KERN,
    "services/materialize.py": KERN, "services/order_state.py": KERN,
    "services/orders.py": KERN, "services/places.py": KERN, "services/process.py": KERN,
    "services/release.py": KERN, "services/voucher.py": KERN, "services/voucher_rules.py": KERN,
    "services/workstep.py": KERN,
    "domain/log.py": "Wort der Kern-Tabelle «instances» (TABLE_WORDS) – E1 nimmt den Kern heraus",
    "services/objects.py": "Typ «instance» der Registry – E1 nimmt den Kern heraus",
    "services/ai_tools.py": "Beschreibung der Werkzeuge nennt Instanzen – E1 mit ROUTES",
    "services/reading.py": "Auftrag an die KI: «Chargen» → «Los / Charge-Nr.» mit E1",
    "domain/competences.py": "«Kompetenz» → «Fähigkeit» (E1/E2, Migration der Wörter)",
    "services/tasks.py": "«Kompetenz» → «Fähigkeit» (E1/E2)",
    "schemas/admin.py": "Feld «Kompetenzen» → «Fähigkeiten» (E1/E2)",
    "domain/words.py": "das Wörterbuch selbst nennt die verbotenen Wörter",
}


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
        if rel in EXCEPTIONS:
            continue
        bad += [f"{rel}:{line} → {', '.join(found)}" for line, found in old_words(path.read_text())]
    assert not bad, ("Ein altes Wort (domain/words.NEVER) – nimm das Wort aus dem Wörterbuch:\n  "
                     + "\n  ".join(bad))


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
