"""►► **Der Testlauf in Teilen** – die CI fährt sie gleichzeitig, je mit eigener Datenbank (``quality.yml``). ◄◄

``INEXXIO_TEST_PART=1/2`` lässt pytest nur seinen Teil sammeln (``conftest.pytest_ignore_collect``); ohne die Variable
läuft alles. Die Teilung kommt aus der Dateiliste, niemand führt sie: jede Datei, die
grösste zuerst, kommt in den bis dahin kleinsten Teil – grosse Dateien dauern länger. Eine neue Datei gehört damit von selbst zu genau einem Teil."""

import os
from pathlib import Path

TESTS = Path(__file__).resolve().parent
PART = os.environ.get("INEXXIO_TEST_PART", "")


def all_files() -> list[Path]:
    """Jede Testdatei, die grösste zuerst (bei gleicher Grösse nach dem Pfad)."""
    return sorted(TESTS.rglob("test_*.py"), key=lambda p: (-p.stat().st_size, p.as_posix()))


def files_of(part: str) -> set[Path]:
    """Die Dateien eines Teils: ``"1/2"`` = der erste von zweien."""
    no, _, of = part.partition("/")
    if not (no.isdigit() and of.isdigit() and 1 <= int(no) <= int(of)):
        raise ValueError(f"INEXXIO_TEST_PART={part!r}: erwartet «1/2» (Teil/Anzahl).")
    size = [0] * int(of)
    mine: set[Path] = set()
    for path in all_files():
        least = size.index(min(size))
        size[least] += path.stat().st_size
        if least == int(no) - 1:
            mine.add(path)
    return mine
