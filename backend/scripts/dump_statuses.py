"""**Der Status-Katalog für das Frontend — generiert, nicht gespiegelt.**

Die Zustände eines Dokuments und eines Auftrags (``domain/document_states`` · ``order_states``) werden
**ausgeschrieben**, genau wie ``api.ts`` aus dem OpenAPI-Schema entsteht. Ein neuer Zustand ist eine Zeile in ``CATALOG``;
Beschriftung und Ampelton landen hier ohne weiteres Zutun. Die CI prüft, dass die Datei aktuell
ist (derselbe Vergleich wie bei den Typen).

    cd backend && python -m scripts.dump_statuses
"""

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app.domain import document_states as ds  # noqa: E402
from app.domain import order_states  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "status-catalog.ts"

HEAD = '''// ⚠ GENERIERT aus backend/app/domain/document_states.py und order_states.py – NICHT EDITIEREN.
//   Neu erzeugen: cd backend && python -m scripts.dump_statuses
//
// **Die Statusliste ist eine Quelle, kein Spiegel.** Was hier steht, steht dort – ein
// neuer Zustand wird ausschliesslich im Backend ergänzt, Beschriftung und Ampelton kommen
// von selbst hier an.

/** Ampelton eines Zustands. Die konkreten Farbwerte stehen in den Design-Tokens. */
export type StatusTone = 'done' | 'pending' | 'danger' | 'closed';

'''


def _ts(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


def build() -> str:
    """Die Zustände eines Dokuments – abgeleitet, nie gespeichert."""
    lines = [HEAD,
             "/** Ein Zustand eines Dokuments (abgeleitet, nie gespeichert). */",
             "export interface DocumentStateEntry {",
             "  value: string;",
             "  label: string;",
             "  tone: StatusTone;",
             "}",
             "",
             "/** Jeder Zustand eines Dokuments als Typ – die Oberfläche tippt ihre Symbole dagegen. */",
             "export type DocumentState = " + " | ".join(_ts(s.value) for s in ds.CATALOG) + ";",
             "",
             "/** Der Katalog der Dokumente. Reihenfolge = Anzeige-Reihenfolge. */",
             "export const DOCUMENT_STATE_CATALOG: readonly DocumentStateEntry[] = ["]
    for s in ds.CATALOG:
        lines.append(f"  {{ value: {_ts(s.value)}, label: {_ts(s.label)}, tone: {_ts(s.tone)} }},")
    lines += ["];", "",
              "/** Jeder Zustand eines Auftrags (abgeleitet; läuft er noch, hat er keinen). */",
              "export type OrderState = " + " | ".join(_ts(s.value) for s in order_states.CATALOG) + ";",
              "",
              "export const ORDER_STATE_CATALOG: readonly { value: OrderState; label: string; tone: StatusTone }[] = ["]
    for s in order_states.CATALOG:
        lines.append(f"  {{ value: {_ts(s.value)}, label: {_ts(s.label)}, tone: {_ts(s.tone)} }},")
    lines += ["];", ""]
    return "\n".join(lines)


def main() -> None:
    OUT.write_text(build(), encoding="utf-8")
    print(f"Status-Katalog → {OUT}  ({len(ds.CATALOG)} Zustände je Dokument, {len(order_states.CATALOG)} je Auftrag)")


if __name__ == "__main__":
    main()
