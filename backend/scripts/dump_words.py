"""**Das Wörterbuch für das Frontend — generiert, nicht gespiegelt** (Zielbild §7.5, Bauplan L3).

Die Kernwörter stehen einmal in ``domain/words.py``; hier werden sie nach
``frontend/src/lib/words.ts`` ausgeschrieben – wie ``vocab.ts`` (``scripts/dump_vocab``). Die
Oberfläche liest das Wort über den Schlüssel (``WORDS.piece``), der Wächter R83 der Oberfläche
(``frontend/scripts/words.test.mjs``) die verbotenen Wörter (``NEVER_WORDS``). Die CI prüft, dass
die Datei aktuell ist.

    cd backend && python -m scripts.dump_words
"""

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app.domain import words  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "words.ts"

HEAD = """// ⚠ GENERIERT aus backend/app/domain/words.py – NICHT EDITIEREN.
//   Neu erzeugen: cd backend && python -m scripts.dump_words
//
// **Das Wörterbuch ist eine Quelle, kein Spiegel** (Zielbild Fassung 9, §7.5). Ein Wort der
// Oberfläche ändert sich ausschliesslich im Backend; die Oberfläche liest es über den Schlüssel.
"""


def _ts(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


def build() -> str:
    lines = [HEAD]
    lines.append("/** Code-Schlüssel → Wort der Oberfläche. */")
    lines.append("export const WORDS = {")
    lines += [f"  {_ts(w.key)}: {_ts(w.word)}," for w in words.WORDS]
    lines += ["} as const;", "export type WordKey = keyof typeof WORDS;", ""]
    lines.append("/** Die alten Wörter, die nie vorkommen (Wächter R83) – als Wortanfang, auch gebeugt. */")
    lines.append(f"export const NEVER_WORDS = {_ts(list(words.NEVER))} as const;")
    lines.append("/** Was trotz eines verbotenen Wortes so heisst (das Feld «Los / Charge-Nr.»). */")
    lines.append(f"export const ALLOWED_PHRASES = {_ts(list(words.ALLOWED))} as const;")
    lines.append("")
    lines.append("/** Das eine Trennzeichen für Teile nebeneinander (Nummer | Datum, Art | Name) – `words.SEP`. */")
    lines.append(f"export const SEP = {_ts(words.SEP)};")
    lines.append("/** Teile nebeneinander, getrennt mit `SEP`; was leer ist, fällt weg (`words.joined`). */")
    lines.append("export function joined(parts: readonly (string | number | null | undefined | false)[]): string {")
    lines.append("  return parts.filter(Boolean).map(String).join(SEP);")
    lines.append("}")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    OUT.write_text(build(), encoding="utf-8")
    print(f"Wörterbuch → {OUT}  ({len(words.WORDS)} Wörter, {len(words.NEVER)} nie)")


if __name__ == "__main__":
    main()
