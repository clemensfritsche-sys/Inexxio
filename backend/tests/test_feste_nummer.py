"""Die feste Nummer eines Schritts (R86): nachgeschlagen wird an EINER Stelle (``domain/steps.Line``), nie gerechnet."""

import ast
from pathlib import Path

import pytest

from app.domain import steps as ds

APP = Path(__file__).resolve().parents[1] / "app"

#: Wer den Inhalt einer Fassung nach ihren Schritten fragt, und warum das nicht ``steps.load`` ist: er hat (noch) keinen Auftrag
#: vor sich. Wer am Auftrag liest, geht über ``steps.load`` – sonst fehlte ihm ein Schritt, der nur dort gilt.
CONTENT = {
    "domain/template.py": "die Fassung selbst",
    "domain/checks.py": "zwei Fassungen verglichen",
    "domain/loop.py": "die Vorlage einer Miete",
    "routers/templates.py": "der Hinweis an der Vorlage",
    "services/loops.py": "eine Wiederholung beim Einrichten",
    "services/shop.py": "die Vorlage der Website",
    "services/shipping.py": "die Vorlage der Website",
    "services/steps.py": "hier entsteht die Linie",
    "services/step_documents.py": "beim Freigeben, und wo eine Unterlage steht",
    "services/supply.py": "der Bedarf einer Kette, und welche Aufträge zu lesen sind",
    "services/uses.py": "beim Freigeben",
}


def test_the_line_knows_places_and_is_never_counted():
    line = ds.Line.of([{"what": "A"}, {"what": "B"}, {}]).with_step(1, 1001, {"what": "Neu"})
    assert line.numbers == (1, 1001, 2, 3) and [line.place(n) for n in line.numbers] == [1, 2, 3, 4]
    assert (line.before(2), line.after(1001), line.after(0)) == ((1, 1001), (2, 3), (1, 1001, 2, 3))
    assert (line.what(1001), line.what(3), line.get(7), line.get(None)) == ("Neu", "Schritt 4", {}, {})
    assert line and not ds.Line() and 1001 in line and 4 not in line
    for old in (lambda: line[1], lambda: len(line), lambda: list(line), lambda: line[1 - 1]):
        with pytest.raises(TypeError):
            old()


def _reads_content(node: ast.AST) -> bool:
    """``tpl.steps(…)``, ``content["steps"]`` oder ``content.get("steps")``."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        if node.func.attr == "steps" and isinstance(node.func.value, ast.Name) and node.func.value.id in ("tpl", "template"):
            return True
        return node.func.attr == "get" and bool(node.args) and isinstance(node.args[0], ast.Constant) and node.args[0].value == "steps"
    return isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant) and node.slice.value == "steps"


def _counts_with_step(node: ast.AST) -> bool:
    """``a.step > b.step`` oder ``f.step - 1``: aus der Nummer wird kein Platz."""
    def number(x: ast.AST) -> bool:
        return isinstance(x, ast.Attribute) and x.attr == "step"
    if isinstance(node, ast.Compare):
        return any(isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)) for op in node.ops) and any(map(number, [node.left, *node.comparators]))
    return isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)) and (number(node.left) or number(node.right))


def _sorts_by_number(node: ast.AST) -> bool:
    """Schritte nach ihrer Nummer geordnet: ``key=lambda x: x.step``, oder die Termine eines Auftrags (``dates_of``, nach Nummer
    gefasst) mit ``sorted(….items())``."""
    def key(x: ast.AST) -> bool:
        return isinstance(x, ast.Lambda) and any(isinstance(b, ast.Attribute) and b.attr == "step" for b in ast.walk(x.body))

    def called(x: ast.AST) -> str:
        return (getattr(x.func, "id", None) or getattr(x.func, "attr", "")) if isinstance(x, ast.Call) else ""
    if called(node) in ("sorted", "sort", "min", "max"):
        return any(k.arg == "key" and key(k.value) for k in node.keywords)
    if not isinstance(node, ast.FunctionDef):
        return False
    inside = list(ast.walk(node))
    return any(called(x) == "dates_of" for x in inside) and any(
        called(x) == "sorted" and any(called(a) in ("items", "keys") for a in x.args) for x in inside)


def _found(rule) -> set[str]:
    return {str(p.relative_to(APP)) for p in APP.rglob("*.py") if any(rule(n) for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))))}


def test_one_reading_of_the_steps_of_an_order():
    assert _found(_reads_content) == set(CONTENT)


def test_no_place_is_computed_from_the_number():
    assert _found(_counts_with_step) - {"domain/qst_tariff.py"} == set()       # dort ist ``step`` die Stufe eines Tarifs


def test_no_order_of_steps_follows_the_number():
    assert _found(_sorts_by_number) == set()


@pytest.mark.parametrize("rule, old", [
    (_reads_content, 'tpl.steps(v.content)'), (_reads_content, 'content["steps"][n - 1]'), (_reads_content, '(c or {}).get("steps")'),
    (_counts_with_step, "a.step > b.step"), (_counts_with_step, "rows[f.step - 1]"), (_counts_with_step, "fact.step <= len(rows)"),
    (_sorts_by_number, "def f(db):\n    for o, rows in dates_of(db, ids).items():\n        for n, r in sorted(rows.items()):\n            use(n)"),
    (_sorts_by_number, "sorted(facts, key=lambda f: (f.step, f.id))")])
def test_the_guard_sees_the_old_form(rule, old):
    assert any(rule(n) for n in ast.walk(ast.parse(old)))
