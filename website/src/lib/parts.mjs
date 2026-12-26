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

/** Die sechs Zeichen vom Schild – dasselbe Alphabet wie im ERP (backend/app/domain/tag.py). */
const CODE = /^[23456789BCDFGHJKMNPQRSTVWXYZ]{6}$/;

/** Nummer und Code vom Schild als «100000825-K7M2Q9», gleich ob mit Abständen oder klein getippt; leer = passt nicht.
 * @param {string} number @param {string} code */
export function deviceRef(number, code) {
  const [n, c] = [number.replace(/\D/g, ''), code.replace(/[\s-]/g, '').toUpperCase()];
  return /^[1-9]\d{8}$/.test(n) && CODE.test(c) ? `${n}-${c}` : '';
}

/** Das Gerät, von dem jemand auf die Seite eines Teils kam (`?geraet=100000825-K7M2Q9`). @param {string} search */
export function deviceOf(search) {
  const [n = '', c = ''] = (new URLSearchParams(search).get('geraet') ?? '').split('-');
  return deviceRef(n, c);
}

/** Nummer und Code aus der Adresse der Geräteseite – vom Schild (`/100000825/K7M2Q9`) oder mit dem Namen der Seite davor.
 * @param {string} path @returns {{ number: string, code: string, scanned: boolean }} */
export function devicePath(path) {
  const m = /^(.*?)\/([1-9]\d{8})(?:\/([^/]*))?\/?$/.exec(path);
  return { number: m?.[2] ?? '', code: m?.[3] ?? '', scanned: !!m && m[1] === '' };
}
