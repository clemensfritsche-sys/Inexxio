// @ts-check
/**
 * ►►► Der Markenname wird nie getrennt – «IN-EXXIO» darf es nicht geben (Inhaber, Dezember 2026). ◄◄◄
 *
 * Fliesstext trennt automatisch (`hyphens: auto` an p, li, dd, figcaption – src/styles/global.css).
 * Die Grenze dort (`hyphenate-limit-chars: 10 5 4`: Wörter unter 10 Zeichen nie) kennt Safari nicht,
 * und das deutsche Wörterbuch trennt «IN-EXXIO». Darum steht der Name auf jeder Seite in einem eigenen
 * Element `<ix-brand>` mit `hyphens: manual` (global.css) – gesetzt an EINER Stelle: beim Bauen,
 * über das fertige HTML jeder Seite (src/middleware.ts). Kein Text muss daran denken.
 *
 * Ein eigenes Element statt `<span>`: Regeln wie `.x span { display: block }` treffen es nicht.
 * Nicht angefasst wird, was kein sichtbarer Fliesstext ist: Attribute (alt, aria-label …),
 * `<script>` (JSON-LD), `<style>`, `<title>`, `<textarea>`, `<option>` und `<svg>`.
 */

export const WORD = 'INEXXIO';
export const TAG = 'ix-brand';

// Schon geschützt (ein zweiter Lauf ändert nichts) · roher Inhalt · Kommentar · Tag | Text.
const PARTS = new RegExp(`(<${TAG}>[^<]*</${TAG}>|<(script|style|title|textarea|option|svg)\\b[\\s\\S]*?</\\2\\s*>|<!--[\\s\\S]*?-->|<[^>]*>)|([^<]+)`, 'gi');
const WORD_RE = new RegExp(`\\b${WORD}\\b`, 'g');

/** @param {string} html – eine fertige Seite (oder ein Stück davon) */
export function keepWhole(html) {
  return html.replace(PARTS, (m, _tag, _name, text) => (text ? text.replace(WORD_RE, `<${TAG}>${WORD}</${TAG}>`) : m));
}
