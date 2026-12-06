// ►►► **OpenCascade für den 3D-Betrachter** – aus dem Paket `occt-import-js` nach
// `public/vendor/occt-import-js-<Version>/` (nicht im Repo, ~8 MB; die Version im Namen, weil
// `*.js` ein Jahr im Cache bleibt). Geladen erst, wenn jemand ein 3D-Modell öffnet
// (`lib/model.loadOcct`). Fehlt das Paket, bricht der Build ab: ohne die Dateien sähe niemand
// den Körper eines Modells. Lizenz LGPL – die Lizenztexte reisen mit.
import { copyFileSync, existsSync, mkdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const dist = join(root, 'node_modules', 'occt-import-js', 'dist');
// Derselbe Name steht in `src/lib/model.ts` (OCCT) – ein Test prüft, dass beide gleich sind.
export const OCCT = '/vendor/occt-import-js-0.0.23/';
const pkg = JSON.parse(readFileSync(join(root, 'node_modules', 'occt-import-js', 'package.json'), 'utf8'));
if (!OCCT.includes(pkg.version)) {
  console.error(`vendor-occt: Paket ${pkg.version} passt nicht zu ${OCCT}.`);
  process.exit(1);
}
const files = ['occt-import-js.js', 'occt-import-js.wasm', 'license.occt-import-js.txt', 'license.occt.txt'];
for (const f of files) {
  const from = join(dist, f);
  const to = join(root, 'public', OCCT, f);
  if (!existsSync(from)) {
    console.error(`vendor-occt: ${f} fehlt – npm ci ausführen.`);
    process.exit(1);
  }
  if (!existsSync(to) || statSync(to).size !== statSync(from).size) {
    mkdirSync(dirname(to), { recursive: true });
    copyFileSync(from, to);
  }
}
console.log(`vendor-occt: public${OCCT} bereit.`);
