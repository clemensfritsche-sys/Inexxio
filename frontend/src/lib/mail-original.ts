/**
 * ►►► **Eine fremde Mail, wie sie kam – im Rahmen ohne Rechte** (U86). ◄◄◄
 *
 * Das HTML schrieb jemand von aussen. Es läuft darum in einem eigenen Rahmen: kein Skript, kein Formular, keine
 * Herkunft (`SANDBOX`: nur ein Klick auf einen Link darf ein Fenster öffnen), und **nichts wird nachgeladen**
 * (`CSP`) – ein Zählbild meldete dem Absender sonst, dass und wann jemand die Mail liest. Eigene Bilder der Mail
 * (`data:`) zeigt er. Ohne Imports, damit `scripts/mail-original.test.mjs` es prüft.
 */

export const SANDBOX = 'allow-popups allow-popups-to-escape-sandbox';
export const CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; form-action 'none'";

/** Unser Kopf steht zuerst: eine Regel gilt für alles, was nach ihr kommt, und das erste `base` gewinnt. */
export function originalDoc(html: string): string {
  return '<!doctype html><html><head><meta charset="utf-8">'
    + `<meta http-equiv="Content-Security-Policy" content="${CSP}">`
    + '<meta name="referrer" content="no-referrer"><base target="_blank">'
    + '<style>body{margin:16px;font:14px/1.5 sans-serif;overflow-wrap:anywhere}img{max-width:100%}</style>'
    + `</head><body>${html}</body></html>`;
}
