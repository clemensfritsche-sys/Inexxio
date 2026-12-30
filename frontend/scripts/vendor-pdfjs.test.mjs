import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { load } from './lib/source.mjs';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');

// Die Seite lädt PDF.js unter dem Namen, den der Build ablegt – stehen zwei verschiedene da, fiele jede PDF-Ansicht
// still auf den Rahmen des Browsers zurück, und das iPhone zeigte wieder nur die erste Seite.
test('Ansicht und Build nennen denselben PDF.js-Ordner', () => {
  const name = (src) => src.match(/PDFJS = '([^']+)'/)?.[1];
  const script = name(read('./vendor-pdfjs.mjs'));
  const lib = name(read('../src/lib/pdf-view.ts'));
  assert.ok(script && script === lib, `${script} ≠ ${lib}`);
  const pkg = JSON.parse(read('../package.json'));
  assert.equal(script, `/vendor/pdfjs-${pkg.dependencies['pdfjs-dist']}/`, 'Version im Namen = Version im Paket');
});

test('der Build legt alles ab, was die Ansicht lädt', () => {
  const files = [...read('./vendor-pdfjs.mjs').matchAll(/^ {2}.*?: '([^']+)'/gm)].map((m) => m[1]);
  const wanted = [...read('../src/lib/pdf-view.ts').matchAll(/\$\{PDFJS\}([\w.]+)/g)].map((m) => m[1]);
  assert.ok(wanted.length >= 5, 'liest der Wächter noch?');
  const all = read('./vendor-pdfjs.mjs');
  for (const w of wanted) assert.ok(all.includes(`'${w}'`), `${w} fehlt in vendor-pdfjs (${files.join(', ')})`);
  assert.ok(existsSync(new URL('../node_modules/pdfjs-dist/legacy/build/pdf.worker.min.mjs', import.meta.url)));
});

test('eine Seite wird scharf gezeichnet und passt immer in den Speicher des Handys', async () => {
  const { scaleOf } = await load('lib/pdf-view.ts');
  const size = (p, shown, density) => { const k = scaleOf(p, shown, density); return [p.width * k, p.height * k]; };
  assert.equal(Math.round(size({ width: 595, height: 842 }, 360, 3)[0]), 1600, 'am Handy genug zum Aufziehen');
  assert.equal(Math.round(size({ width: 595, height: 842 }, 880, 2)[0]), 1760, 'am Bildschirm in seiner Dichte');
  for (const p of [{ width: 2384, height: 3370 }, { width: 300, height: 9000 }, { width: 9000, height: 300 }]) {
    const [w, h] = size(p, 880, 3);
    assert.ok(w <= 2401 && w * h <= 12_000_001, `${w} × ${h}`);
  }
});

test('kommt die Datei nicht, ist das ein eigener Fehler – der Rahmen des Browsers zeigte sonst die Antwort des Servers', async () => {
  const { openPdf, NotFetched } = await load('lib/pdf-view.ts');
  const fetched = globalThis.fetch;
  try {
    for (const answer of [async () => ({ ok: false, status: 410 }), async () => { throw new TypeError('kein Netz'); }]) {
      globalThis.fetch = answer;
      await assert.rejects(openPdf({ url: '/x' }, new AbortController().signal), (e) => e instanceof NotFetched);
    }
  } finally { globalThis.fetch = fetched; }
});
