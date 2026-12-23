"""►► **CLAUDE.md bleibt kurz, und was sie nennt, gibt es.** ◄◄

Sie wird in jeder Sitzung ganz gelesen. Der Stand je Modul steht in ``docs/stand/``, ein Rundenbericht in
``docs/history/``. Wächst sie hier über die Grenze, gehört das Neue in die Datei des Moduls."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAX_CHARS = 45_000
MAX_LINE = 1_200
#: Ein Pfad unter ``docs/`` – ein Platzhalter (``<modul>``) ist keiner.
PATH = re.compile(r"(?<![\w/.-])docs/[\w./-]*(?!\S*[<>*])")


def problems(text: str) -> list[str]:
    """Was an diesem Text gegen die drei Regeln verstösst – je Befund ein Satz."""
    found = []
    if len(text) > MAX_CHARS:
        found.append(f"CLAUDE.md hat {len(text)} Zeichen, erlaubt sind {MAX_CHARS}.")
    found += [f"Zeile {n} hat {len(line)} Zeichen, erlaubt sind {MAX_LINE}."
              for n, line in enumerate(text.splitlines(), 1) if len(line) > MAX_LINE]
    found += [f"{path} gibt es nicht." for path in sorted({p.rstrip(".") for p in PATH.findall(text)})
              if not (ROOT / path).exists()]
    return found


def test_claude_md_is_short_and_its_paths_exist():
    assert problems((ROOT / "CLAUDE.md").read_text(encoding="utf-8")) == []


def test_every_module_file_is_named_in_claude_md():
    text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    files = sorted((ROOT / "docs" / "stand").glob("*.md"))
    assert files, "docs/stand/ ist leer."
    assert [f.name for f in files if f"docs/stand/{f.name}" not in text] == []


def test_the_guard_bites():
    """Gegenprobe: jede der drei Regeln schlägt an, und ein guter Text bleibt still."""
    assert problems("Siehe `docs/attic.md`, `docs/stand/<modul>.md` und `docs/history/`.") == []
    assert "Zeichen, erlaubt sind 45000" in problems("kurz\n" * 9_001)[0]
    assert problems("kurz\n" + "x" * 1_201) == ["Zeile 2 hat 1201 Zeichen, erlaubt sind 1200."]
    assert problems("Siehe `docs/gibt-es-nicht.md`.") == ["docs/gibt-es-nicht.md gibt es nicht."]
