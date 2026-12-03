import { CONTENT_DECIMALS, CONTENT_SHOWN, lookup } from '@/lib/vocab';
import { formatQuantityNumber } from '@/lib/utils';

/**
 * ►►► **Eine Menge, wie ein Mensch sie liest** – «23 m» statt «23000 mm», Tausender mit «'». ◄◄◄
 *
 * Für Material mit Inhalt (`domain/content`): gerechnet wird in der Einheit des Artikels, gezeigt
 * ab der Schwelle in der grösseren. Die Tabelle kommt generiert vom Server (`CONTENT_SHOWN`) –
 * dieselbe, nach der er seine Sätze schreibt (`content.show`).
 */
export function quantityText(value: number, unit: string): string {
  const big = lookup(CONTENT_SHOWN, unit) as readonly [string, number] | undefined;
  let n = value;
  let u = unit;
  if (big && Math.abs(n) >= big[1]) {
    n /= big[1];
    u = big[0];
  }
  return `${formatQuantityNumber(n, CONTENT_DECIMALS)} ${u}`;
}
