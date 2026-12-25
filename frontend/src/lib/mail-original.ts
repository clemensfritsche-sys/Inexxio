/**
 * ►►► **Eine fremde Mail, wie sie kam – im Rahmen ohne Rechte** (U86). ◄◄◄
 *
 * Das HTML schrieb jemand von aussen. Es läuft darum in einem eigenen Rahmen: kein Skript, kein Formular, keine
 * Herkunft (`SANDBOX`: nur ein Klick auf einen Link darf ein Fenster öffnen), und **nichts wird von aussen nachgeladen**
 * (`csp`) – ein Zählbild meldete dem Absender sonst, dass, wann und von wo jemand die Mail liest. Er zeigt, was als
 * `data:` darin liegt (die Bilder der Mail; auf Wunsch die von aussen, geholt vom Server: `services/mail_pictures`), und
 * unsere eigenen Bilder (`own`: die Adresse dieser Seite). Ohne Imports, damit `scripts/mail-original.test.mjs` es prüft.
 */

export const SANDBOX = 'allow-popups allow-popups-to-escape-sandbox';
export const csp = (own: string) => `default-src 'none'; style-src 'unsafe-inline'; img-src data: ${own}; form-action 'none'`;

/** Am Handy: eine Mail, die für 600 px gebaut ist, wird schmal statt abgeschnitten. */
const FIT = 'img{max-width:100%}img[width]{height:auto}@media(max-width:640px){body{margin:8px}'
  + 'table[width]:not([width$="%"]),td[width]:not([width$="%"]){width:auto!important}}';

/** Unser Kopf steht zuerst: eine Regel gilt für alles, was nach ihr kommt, und das erste `base` gewinnt. */
export function originalDoc(html: string, own: string): string {
  return '<!doctype html><html><head><meta charset="utf-8">'
    + `<meta http-equiv="Content-Security-Policy" content="${csp(own)}">`
    + '<meta name="viewport" content="width=device-width,initial-scale=1">'
    + '<meta name="referrer" content="no-referrer"><base target="_blank">'
    + `<style>body{margin:16px;font:14px/1.5 sans-serif;overflow-wrap:anywhere}${FIT}</style>`
    + `</head><body>${html}</body></html>`;
}
