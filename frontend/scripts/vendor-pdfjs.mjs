// ►►► **PDF.js für die Seiten eines PDF** – aus dem Paket `pdfjs-dist` nach `public/vendor/pdfjs-<Version>/` (nicht im
// Repo; die Version im Namen, weil `*.js` ein Jahr im Cache bleibt). Geladen erst, wenn jemand ein PDF anschaut
// (`lib/pdf-view.loadPdfjs`). Fehlt etwas, bricht der Build ab. Die Fassung `legacy` läuft auch auf älteren Handys;
// aus `.mjs` wird `.js`: so gilt überall derselbe MIME-Typ und dieselbe Cache-Regel. Lizenz Apache-2.0, sie reist mit.
import { cpSync, existsSync, mkdirSync, readFileSync, renameSync, rmSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const from = join(root, 'node_modules', 'pdfjs-dist');
// Derselbe Name steht in `src/lib/pdf-view.ts` (PDFJS) – ein Test prüft, dass beide gleich sind.
export const PDFJS = '/vendor/pdfjs-6.5.438/';
/** Paket → Ziel: der Leser, sein Arbeiter und was Scans, Schriften und Farben brauchen. */
export const FILES = {
  'legacy/build/pdf.min.mjs': 'pdf.js',
  'legacy/build/pdf.worker.min.mjs': 'pdf.worker.js',
  cmaps: 'cmaps', iccs: 'iccs', standard_fonts: 'standard_fonts', wasm: 'wasm',
  LICENSE: 'LICENSE',
};

const fail = (why) => { console.error(`vendor-pdfjs: ${why}`); process.exit(1); };
if (!existsSync(join(from, 'package.json'))) fail('pdfjs-dist fehlt – npm ci ausführen.');
const { version } = JSON.parse(readFileSync(join(from, 'package.json'), 'utf8'));
if (PDFJS !== `/vendor/pdfjs-${version}/`) fail(`Paket ${version} passt nicht zu ${PDFJS}.`);

for (const a of Object.keys(FILES)) if (!existsSync(join(from, a))) fail(`${a} fehlt im Paket.`);

const to = join(root, 'public', PDFJS);
if (!existsSync(to)) {
  // Zuerst daneben, dann umbenennen: ein abgebrochener Lauf lässt keinen halben Ordner zurück.
  const part = `${join(root, 'public', PDFJS).replace(/[\\/]$/, '')}.${process.pid}.tmp`;
  mkdirSync(part, { recursive: true });
  for (const [a, b] of Object.entries(FILES)) {
    cpSync(join(from, a), join(part, b), { recursive: true });
  }
  try { renameSync(part, to); } catch (e) { rmSync(part, { recursive: true, force: true }); if (!existsSync(to)) throw e; }
}
console.log(`vendor-pdfjs: public${PDFJS} bereit.`);
