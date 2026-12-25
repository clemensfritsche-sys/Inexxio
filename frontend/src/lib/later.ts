import { today } from './when';

/** ►► **Wann eine Nachricht hinausgeht oder sich meldet** (`Draft.later`): eine der festen Zeiten oder ein genauer
 *  Zeitpunkt (ISO) – aus einem Vorschlag, oder ein gewählter Tag um 09:00 (`dayAt`). Alles in der Ortszeit. ◄◄ */
export const LATER = [
  { key: '1h', label: 'In 1 Std.', at: () => new Date(Date.now() + 3_600_000) },
  { key: 'tomorrow', label: 'Morgen 09:00', at: () => {
    const d = new Date(); d.setDate(d.getDate() + 1); d.setHours(9, 0, 0, 0); return d; } },
  { key: 'monday', label: 'Montag 09:00', at: () => {
    const d = new Date(); d.setDate(d.getDate() + ((8 - d.getDay()) % 7 || 7)); d.setHours(9, 0, 0, 0); return d; } },
];

/** Der Zeitpunkt zu `Draft.later` – eine der festen Zeiten oder der genaue. */
export const laterAt = (later: string) => LATER.find((l) => l.key === later)?.at().toISOString() ?? later;
export const isExact = (later: string) => !LATER.some((l) => l.key === later);

/** Ein Tag («JJJJ-MM-TT») um 09:00 – auch über die Zeitumstellung hinweg. */
export function dayAt(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(y, m - 1, d, 9).toISOString();
}

/** Der Tag zu einem genauen Zeitpunkt; leer bei einer festen Zeit. */
export const laterDay = (later: string) => (isExact(later) ? today(new Date(later)) : '');
