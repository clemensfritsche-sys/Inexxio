"""►►► **Das Wörterbuch – die Kernwörter des Neubaus an EINER Stelle** (Zielbild Fassung 9, §7.5). ◄◄◄

Je Sache ein Wort der Oberfläche, ein Code-Schlüssel und die Wörter, die nie vorkommen. Generiert
nach ``frontend/src/lib/words.ts`` (``scripts/dump_words``, die CI prüft, dass die Datei aktuell
ist); die Oberfläche tippt gegen die Schlüssel. Eine Wortänderung ist eine Zeile hier und ein
Generatorlauf (Bauplan L3).

**Klein gehalten**: nur, was das Zielbild definiert. ``never`` sind die alten Wörter, die
überall falsch sind – der Wächter R83 sucht sie in jeder festen Zeichenkette von Backend und
Oberfläche (``tests/test_woerterbuch.py``, ``frontend/scripts/words.test.mjs``), vorerst mit einer
Ausnahmeliste der alten Kern-Dateien (E1 leert sie). ``avoid`` sind Wörter, die nur in dieser
Sache falsch sind («Bestätigen» heisst beim Schritt «erledigen», im Lohn bleibt es) – sie
stehen hier, damit sie jeder sieht, aber kein Wächter kann sie von ihrem richtigen Gebrauch
unterscheiden.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Word:
    """Eine Sache: Code-Schlüssel, Wort der Oberfläche, was nie vorkommt."""

    key: str
    word: str
    #: Die alten Wörter dieser Sache – nie, nirgends (Wächter R83).
    never: tuple[str, ...] = ()
    #: Falsch nur für diese Sache – zum Lesen, nicht geprüft.
    avoid: tuple[str, ...] = ()


#: ►► **Die Kernwörter** (Zielbild §7.5), in der Reihenfolge der Tabelle dort. ◄◄
WORDS: tuple[Word, ...] = (
    Word("version", "Fassung", never=("Revision",), avoid=("Version", "F3")),
    Word("steps.done", "erledigen",
         avoid=("Erfassen", "Scannen", "Befund erfassen", "Gegenprüfen", "Bestätigen")),
    Word("piece", "Stück", never=("Instanz", "Einzelinstanz")),
    Word("content", "Inhalt", never=("Gebinde",)),
    Word("lot", "Los", never=("Charge",)),          # ausser im Feld «Los / Charge-Nr.» (ALLOWED)
    Word("blocked", "gesperrt", never=("Aussondern", "aussondern"), avoid=("aussortiert",)),
    Word("deviation", "Abweichung", never=("Abweichungsauftrag",)),
    Word("finding", "Befund", never=("Nichtkonformität",)),
    Word("checker=other", "prüft: jemand anderes", never=("Vier-Augen",),
         avoid=("⛨", "Absicherung", "Pflicht")),
    Word("TORE", "Schloss mit Satz", avoid=("Tor",)),
    Word("skill", "Fähigkeit", never=("Kompetenz", "Prüfer"), avoid=("Modul",)),
    Word("piece.rental", "Mietvertrag", never=("Mietstück",)),
    Word("asset", "Betriebsmittel", never=("Anlagegut", "Hilfsmittel")),   # Entscheid Inhaber E-3 (18.12.2026)
    Word("date", "Termin", avoid=("ab | bis am Auftrag",)),
    Word("voucher", "Geld", avoid=("Zahlung als Datensatz", "Modul «Zahlung»")),
)

#: Code-Schlüssel → Wort der Oberfläche.
BY_KEY: dict[str, str] = {w.key: w.word for w in WORDS}

#: Jedes Wort, das nie vorkommt – gegen sie prüft der Wächter.
NEVER: tuple[str, ...] = tuple(n for w in WORDS for n in w.never)

#: Was trotz eines verbotenen Wortes so heisst – das Feld am Zeugnis (Zielbild, Glossar 24).
ALLOWED: tuple[str, ...] = ("Los / Charge-Nr.",
                          # der Fachbegriff der MWST (MWSTG Art. 45) – kein Los
                          "Reverse Charge",
                          # der Fachbegriff des Gesetzes (OR 727a) – keine Fassung
                          "Revisionsstelle")

#: ►► **Ein verbotenes Wort in einem Text** – als ganzer Wortanfang, auch gebeugt und
#: zusammengesetzt («Instanzen», «Chargennummer», «Kompetenzen»), Gross-/Kleinschreibung wie
#: geschrieben. ◄◄
_NEVER = re.compile(r"(?<![\w-])(?:" + "|".join(re.escape(n) for n in NEVER) + r")\w*")


def forbidden_in(text: str) -> list[str]:
    """Die verbotenen Wörter in ``text`` (wie sie dort stehen), in ihrer Reihenfolge."""
    for phrase in ALLOWED:
        text = text.replace(phrase, "")
    return _NEVER.findall(text)


#: ►► **Das eine Trennzeichen** (R1b, Inhaber 21.12.2026): was nebeneinander steht (Nummer |
#: Datum, Art | Name, Wer | Wann), trennt « | »; eine Aufzählung von Möglichkeiten im Satz trennt
#: das Komma, zuletzt «oder». Der Mittelpunkt ist nirgends sichtbar (Wächter
#: ``tests/test_kein_punkt.py``, ``frontend/scripts/sep.test.mjs``). Auf dem Papier und in der Mail
#: ist es der Strich ``a4.SEP``; generiert nach ``lib/words.ts`` (``SEP``, ``joined``). ◄◄
SEP = " | "


def joined(parts) -> str:
    """Teile nebeneinander, getrennt mit ``SEP``; was leer ist, fällt weg."""
    return SEP.join(str(p) for p in parts if p)


def either(items) -> str:
    """Eine Aufzählung von Möglichkeiten im Satz: «a, b oder c» – Sprache, kein Trenner."""
    items = [str(i) for i in items if i]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " oder " + items[-1] if items else ""


def _check() -> None:
    """Kein Schlüssel zweimal, kein Wort der Oberfläche ist selbst verboten."""
    keys = [w.key for w in WORDS]
    if len(keys) != len(set(keys)):
        raise ValueError("Wörterbuch: ein Schlüssel steht zweimal.")
    for w in WORDS:
        if forbidden_in(w.word):
            raise ValueError(f"Wörterbuch: «{w.word}» ({w.key}) ist selbst ein verbotenes Wort.")


_check()
