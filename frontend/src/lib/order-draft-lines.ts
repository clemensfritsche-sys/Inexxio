/** ►► **Die Positionen im Entwurf eines Auftrags** – was ein Vorschlag mitbringt, änderbar; nichts fällt still weg: was die
 *  Maske nicht als Feld hat, steht als Wort daneben (`rest`) und geht unverändert mit. Rein, damit
 *  `scripts/order-draft-lines.test.mjs` prüft, was hinausgeht. ◄◄ */
export interface DraftLine { kind: string; text: string; quantity: string; unit: string; price: string; rest: Record<string, unknown> }

const OWN = ['kind', 'text', 'quantity', 'unit', 'price'];
const said = (v: unknown, other = '') => (v == null || v === '' ? other : String(v));

export function linesOf(body: Record<string, unknown> | null | undefined, unit: string): DraftLine[] {
  const raw = Array.isArray(body?.lines) ? body.lines : [];
  return raw.filter((l): l is Record<string, unknown> => !!l && typeof l === 'object').map((l) => ({
    kind: said(l.kind, 'work'), text: said(l.text), quantity: said(l.quantity, '1'), unit: said(l.unit, unit), price: said(l.price),
    rest: Object.fromEntries(Object.entries(l).filter(([k, v]) => !OWN.includes(k) && v != null && v !== '')),
  }));
}

export const linesOut = (lines: readonly DraftLine[]) => lines.map(({ rest, ...l }) => ({
  ...rest, ...l, text: l.text.trim(), quantity: l.quantity.trim() || '1', price: l.price.trim(),
}));

const WORDS: Record<string, string> = {
  article: 'Artikel', tax_code: 'Steuercode', work_place: 'Ort der Arbeit', zero_reason: 'Grund für Preis 0', hs_code: 'Zolltarifnummer',
  origin: 'Ursprung', customs_value: 'Zollwert', warranty_piece: 'Garantieverlängerung am Stück',
  warranty_months: 'Garantieverlängerung in Monaten', claim_piece: 'Garantiefall am Stück',
};
/** Was an der Position sonst noch steht, in Worten. */
export const restOf = (l: DraftLine): string[] => Object.entries(l.rest).map(([k, v]) => `${WORDS[k] ?? k}: ${String(v)}`);

/** Was beim Wechsel zwischen Ware und Arbeit bleibt – Steuercode, Ort und Zollangaben gehören zur Art. */
export const keptRest = (l: DraftLine) => Object.fromEntries(Object.entries(l.rest)
  .filter(([k]) => ['zero_reason', 'warranty_piece', 'warranty_months', 'claim_piece'].includes(k)));
