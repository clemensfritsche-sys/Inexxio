"""►►► **R1b: kein Mittelpunkt, der sichtbar wird** (Inhaber 21.12.2026). ◄◄◄

Was nebeneinander steht, trennt « | » (``domain/words.SEP`` · ``joined``, auf Papier und in der
Mail der Strich ``a4.SEP`` · ``a4.joined``); eine Aufzählung von Möglichkeiten im Satz trennt das
Komma, zuletzt «oder» (``words.either``). Der Mittelpunkt «·» steht in keiner festen
Zeichenkette des Backends, die ein Mensch zu sehen bekommt – Abweisungen, Papiere, Mails, Wörter
des Verlaufs – und in keiner sichtbaren Vorlage (Rechtstexte, Bilder als SVG).

**Bleiben dürfen**: Docstrings und Kommentare (sie beschreiben, niemand sieht sie), die
Beschreibung eines Feldes (``description=`` – sie liest die KI über ``handlung``) und die Dateien,
die nur die KI liest (``AI_ONLY``, ``assets/ai/``). Die Oberfläche prüft dasselbe in
``frontend/scripts/sep.test.mjs``, die Website in ``website/scripts/check-site.mjs``.

Gegenprobe (von Hand, R1b): « · » zurück in ``mail_layout.sender_name`` → rot; ein «·» im Titel von
``assets/logo-unterzeile.svg`` → rot.
"""

import ast
import pathlib

APP = pathlib.Path(__file__).resolve().parents[1] / "app"
DOT = "·"

#: ►► **Was nur die KI liest** – Auftrag, Werkzeuge, Wissen. Kein Mensch sieht diese Texte. ◄◄
AI_ONLY = {"services/ai_tools.py", "services/talk.py", "services/memory.py"}

#: ►► **Sichtbare Vorlagen ausser Python** – Rechtstexte (A4 auf /agb), Bilder als SVG (ihr Titel
#: ist der Hover), Wörter der Website. Nicht: ``assets/ai/`` (nur die KI), die Breiten der Schrift
#: (Daten, keine Wörter). ◄◄
VISIBLE_ASSETS = ("legal/**/*", "*.svg", "*.json", "*.md", "*.html", "*.txt")
NOT_VISIBLE = {"fonts/inter-widths.json"}


def _hidden(tree: ast.AST) -> set[int]:
    """Docstrings (auch die Zeichenkette unter einer Zuweisung) und jede ``description=``."""
    out: set[int] = set()
    for node in ast.walk(tree):
        if (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)):
            out.add(id(node.value))
        if isinstance(node, ast.Call):
            for kw in node.keywords:
                if kw.arg == "description":
                    out |= {id(n) for n in ast.walk(kw.value)}
    return out


def dots(source: str) -> list[int]:
    """Die Zeilen jeder festen Zeichenkette mit «·» – ohne Docstring und ohne ``description=``."""
    tree = ast.parse(source)
    hidden = _hidden(tree)
    return sorted({n.lineno for n in ast.walk(tree)
                   if isinstance(n, ast.Constant) and isinstance(n.value, str)
                   and DOT in n.value and id(n) not in hidden})


def test_no_dot_in_a_visible_string():
    bad = []
    for path in sorted(APP.rglob("*.py")):
        rel = path.relative_to(APP).as_posix()
        if rel in AI_ONLY:
            continue
        bad += [f"{rel}:{line}" for line in dots(path.read_text())]
    assert not bad, ("Ein «·» in einer sichtbaren Zeichenkette – nebeneinander « | » "
                     "(words.SEP · joined, auf Papier a4.joined), aufgezählt «a, b oder c» "
                     "(words.either):\n  " + "\n  ".join(bad))


def test_no_dot_in_a_visible_asset():
    assets = APP / "assets"
    seen = {p for pattern in VISIBLE_ASSETS for p in assets.glob(pattern) if p.is_file()}
    bad = [p.relative_to(assets).as_posix() for p in sorted(seen)
           if p.relative_to(assets).as_posix() not in NOT_VISIBLE
           and not p.relative_to(assets).as_posix().startswith("ai/")
           and DOT in p.read_text(encoding="utf-8")]
    assert not bad, f"Ein «·» in einer sichtbaren Vorlage: {', '.join(bad)}"
    assert any(p.name == "logo-unterzeile.svg" for p in seen), "Die Vorlagen leer gelesen – blind."


def test_the_guard_sees_its_bug_form():
    sample = '''"""Modul · Docstring zählt nicht."""
X = "Art · Name"
def f():
    """Auch hier · nicht."""
    return Field(description="für die KI · erlaubt"), f"{a} · {b}"
'''
    assert dots(sample) == [2, 5]


def test_the_separator_is_one_place():
    from app.domain import words
    assert words.SEP == " | "
    assert words.joined(["Rechnung", "", None, "Muster"]) == "Rechnung | Muster"
    assert words.either(["Stk", "h", "kg"]) == "Stk, h oder kg"
    assert words.either(["Stk"]) == "Stk" and words.either([]) == ""
