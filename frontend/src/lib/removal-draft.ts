/** ►► **Der Ausbau im Entwurf eines Auftrags** (E14) – gewählte Entnahmen (Menge als Text, leer = alles) und Teile, die
 *  nie erfasst wurden. Rein, damit `scripts/removal-draft.test.mjs` prüft, was hinausgeht. ◄◄ */
/** `quantity` nur aus einem Vorschlag: wie viel in jedem Stück ist – nie eine Stückzahl. */
export interface Extra { article: number | null; count: string; quantity?: string }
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
    .map((x): RemovalOut => ({ article: x.article as number, count: Number(x.count) || 1, ...(x.quantity ? { quantity: x.quantity } : {}) }));
  return [...uses, ...extras];
}

/** Was ein Vorschlag aus dem Gerät holen will – dieselbe Form wie von Hand gewählt. */
export function removalsOf(body: Record<string, unknown> | null | undefined): RemovalDraft {
  const raw = (Array.isArray(body?.removals) ? body.removals : []) as RemovalOut[];
  return {
    uses: Object.fromEntries(raw.filter((r) => r?.use != null).map((r) => [Number(r.use), r.quantity == null ? '' : String(r.quantity)])),
    extras: raw.filter((r) => r?.use == null && r?.article != null).map((r) => ({ article: Number(r.article), count: String(r.count ?? 1),
      ...(r.quantity == null ? {} : { quantity: String(r.quantity) }) })),
  };
}
