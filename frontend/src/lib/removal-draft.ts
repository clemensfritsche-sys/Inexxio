/** ►► **Der Ausbau im Entwurf eines Auftrags** (E14) – gewählte Entnahmen (Menge als Text, leer = alles) und Teile, die
 *  nie erfasst wurden. Rein, damit `scripts/removal-draft.test.mjs` prüft, was hinausgeht. ◄◄ */
export interface Extra { article: number | null; count: string }
export interface RemovalDraft { uses: Record<number, string>; extras: Extra[] }

export const NO_REMOVALS: RemovalDraft = { uses: {}, extras: [] };

export interface RemovalOut { use?: number; article?: number; quantity?: string; count?: number }

/** Was der Server bekommt; eine leere Zeile ohne Artikel zählt nicht. */
export function removalsOut(d: RemovalDraft): RemovalOut[] {
  const uses = Object.entries(d.uses).map(([use, q]): RemovalOut => {
    const quantity = q.trim().replace(',', '.');
    return { use: Number(use), ...(quantity ? { quantity } : {}) };
  });
  const extras = d.extras.filter((x) => x.article != null)
    .map((x): RemovalOut => ({ article: x.article as number, count: Number(x.count) || 1 }));
  return [...uses, ...extras];
}
