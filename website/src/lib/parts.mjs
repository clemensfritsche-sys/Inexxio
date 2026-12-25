// @ts-check
/** Was ein Teil auf der Website sagt – rein, für scripts/parts.ts. */
import { francs } from './choice.mjs';

/** Der Preis eines Teils: «CHF 480», «CHF 89.50»; leer = keiner. @param {string | number | null} price */
export function partMoney(price) {
  const rappen = Math.round(Number(price ?? 0) * 100);
  if (!rappen) return '';
  const rest = rappen % 100;
  return `CHF ${francs(Math.floor(rappen / 100))}${rest ? `.${String(rest).padStart(2, '0')}` : ''}`;
}

/** Die Artikelnummer am Ende der Adresse – der Name davor darf sich ändern. @param {string} path */
export const partNumber = (path) => Number(/(?:-|\/)([1-9]\d{8})\/?$/.exec(path)?.[1] ?? 0);
