/**
 * ►►► **Getippt ist nicht gewählt – jedes Referenzfeld sagt es** (`components/erp/search-select`). ◄◄◄
 *
 * Wer einen Namen tippt und danebenklickt, hat nichts gewählt. Früher verschwand der Text still, und der Datensatz
 * entstand ohne ihn (Chrome-Test 21.12.2026: ein Termin ohne Person). Jetzt bleibt er stehen, mit diesem Satz.
 * ►► **Er sperrt nichts** ◄◄ – ein freiwilliges Feld darf leer bleiben. Ohne React, `scripts/unchosen.test.mjs`.
 */
export function unchosen(text: string, chosen: string | null): string | null {
  const t = text.trim();
  if (!t) return null;
  return chosen ? `«${t}» ist nicht gewählt, es gilt weiter ${chosen}` : `«${t}» ist nicht gewählt – aus der Liste wählen`;
}

/** Was Enter wählt: den einen Treffer – bei mehreren (oder keinem) nichts. Die Zeile «nichts» ist kein Treffer. */
export function enterHit<T extends { value: string }>(rows: T[]): T | null {
  const hits = rows.filter((r) => r.value !== '');
  return hits.length === 1 ? hits[0] : null;
}
