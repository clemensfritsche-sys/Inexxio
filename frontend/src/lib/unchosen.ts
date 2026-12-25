import { typedNumber } from './ident';

/**
 * ►►► **Getippt ist nicht gewählt – jedes Referenzfeld sagt es** (`components/erp/search-select`). ◄◄◄
 *
 * Wer einen Namen tippt und danebenklickt, hat nichts gewählt. Früher verschwand der Text still, und der Datensatz
 * entstand ohne ihn (Chrome-Test 21.12.2026: ein Termin ohne Person). Jetzt bleibt er stehen, mit diesem Satz.
 * ►► **Er sperrt nichts** ◄◄ – ein freiwilliges Feld darf leer bleiben. Nur der EINE Klick, der direkt aus dem Feld auf
 * einen Knopf geht («Speichern», «Anlegen»), wird gehalten (`holdClick`): sonst schlösse die Maske, bevor jemand den
 * Satz liest. Der zweite Klick gilt. Ohne React, `scripts/unchosen.test.mjs`.
 */
export function unchosen(text: string, chosen: string | null): string | null {
  const t = text.trim();
  if (!t) return null;
  return chosen ? `«${t}» ist nicht gewählt, es gilt weiter ${chosen}` : `«${t}» ist nicht gewählt – aus der Liste wählen`;
}

/** Was Enter wählt: den einen Treffer – bei mehreren (oder keinem) nichts. Die Zeile «nichts» ist kein Treffer. Eine ganze
 *  Objektnummer meint genau ihren Datensatz, auch wenn die Aufträge dieser Person mit in der Liste stehen. */
export function enterHit<T extends { value: string }>(rows: T[], typed = ''): T | null {
  const exact = rows.find((r) => r.value === String(typedNumber(typed)));
  if (exact) return exact;
  const hits = rows.filter((r) => r.value !== '');
  return hits.length === 1 ? hits[0] : null;
}

type Doc = Pick<Document, 'addEventListener' | 'removeEventListener'>;

/** Den nächsten Klick halten, wenn er einen Knopf trifft – genau einmal; gerufen beim Druck neben das Feld. */
export function holdClick(doc: Doc = document) {
  const once = (e: Event) => {
    doc.removeEventListener('click', once, true);
    if (!(e.target as Element | null)?.closest?.('button')) return;
    e.preventDefault();
    e.stopPropagation();
  };
  doc.addEventListener('click', once, true);
}
