"""Jede Aufgabe sagt, was zu tun ist (``domain/task_words``) – auch eine neue Art."""

import re
from pathlib import Path

from app.domain import task_words

SERVICES = Path(__file__).parents[1] / "app" / "services"
#: Wo ein Schlüssel entsteht: an einer Aufgabe, in ``Due``, als Konstante ``KEY`` oder in einer Schleife.
LINE = re.compile(r'[Tt]ask\((?:key=|f")|Due\(|KEY.* = f?"|add\("loop-|"money-bill", ART|return f"check:')
#: Ein Schlüssel in so einer Zeile: «art:{…}», «loop-…», «money-bill».
KIND = re.compile(r'"([a-z]+(?:-[a-z]+)*)(?::\{|", c,|", (?:IMPORT_)?ART)')
#: Heisst wie ihr Schritt.
NAMED = {"step"}


def kinds() -> set[str]:
    return {m.group(1) for f in SERVICES.glob("*.py") for line in f.read_text().splitlines() if LINE.search(line)
            for m in KIND.finditer(line)} - NAMED


def test_every_kind_has_a_word():
    found = kinds()
    assert len(found) > 50, found
    assert not {k for k in found if k not in task_words.WORDS and not any(w.startswith(f"{k}:") for w in task_words.WORDS)}


def test_no_word_without_a_kind():
    assert not {w.split(":")[0] for w in task_words.WORDS} - kinds() - {"pay-eo", "pay-suva"}      # ``Registration.key``


def test_the_word_says_what_to_do():
    assert task_words.word("money-next:100000001:invoice", "geld") == "Rechnung stellen"
    assert task_words.word("step:100000001:2", "step:2", "Schweissen") == "Schweissen"
    assert task_words.word("check:100000001:2", "step:2", "Schweissen") == "Prüfen | Schweissen"
    assert task_words.word("time:100000001:open:2026-12-01", "zeiterfassung") == "«Gehen» nachtragen"
    assert task_words.word("field:100000001:phone", "person", "Telefon") == "Telefon ergänzen"
    assert task_words.many("money-pay:4", "ausgaben") == "Rechnungen bezahlen"
    assert task_words.many("step:100000001:2", "step:2") == "Schritte"
    assert task_words.many("money-due:4", "geld") == "× Mahnen"


def test_an_unknown_kind_is_named_after_its_place():
    assert task_words.word("neu:1", "offene-posten") == "Offene posten"
