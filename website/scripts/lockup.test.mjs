// Wächter: das Logo hat Höhe UND Breite ausdrücklich – nie nur `height` + `aspect-ratio`.
//   npm test
//
// Als Flex-Element (Kopf) nahm Safari/WebKit sonst für die Mindestbreite die Standardgrösse eines
// SVG ohne Masse (300 px): am iPhone schob das Logo Konto, Telefon und Menü aus dem Bild
// (03.12.2026). Chromium rechnete richtig – darum fiel es nur am Handy auf. Die Grösse setzt jeder
// Ort über `--lk-h`; die Breite rechnet `.lockup` selbst aus dem Seitenverhältnis (`--lk-ratio`).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const LOCKUP = join(ROOT, 'src/components/Lockup.astro');

function files(dir) {
  return readdirSync(dir).flatMap((n) => {
    const p = join(dir, n);
    return statSync(p).isDirectory() ? files(p) : /\.(astro|css)$/.test(n) ? [p] : [];
  });
}

/** Jede CSS-Regel, deren Selektor `.lockup` nennt: [Datei, Selektor, Deklarationen]. */
function lockupRules() {
  const out = [];
  for (const f of files(join(ROOT, 'src'))) {
    const src = readFileSync(f, 'utf8');
    for (const m of src.matchAll(/([^{}]*\.lockup\b[^{}]*)\{([^{}]*)\}/g)) {
      out.push([relative(ROOT, f), m[1].trim(), m[2]]);
    }
  }
  return out;
}

test('die Grundregel setzt Höhe und Breite ausdrücklich, ohne aspect-ratio', () => {
  const base = lockupRules().find(([f, sel]) => f.endsWith('Lockup.astro') && /(^|\s)\.lockup$/.test(sel));
  assert.ok(base, 'Lockup.astro hat eine Regel `.lockup { … }`');
  assert.match(base[2], /(^|;)\s*height:\s*var\(--lk-h\)/, 'Höhe aus --lk-h');
  assert.match(base[2], /(^|;)\s*width:\s*calc\(var\(--lk-h\)\s*\*\s*var\(--lk-ratio\)\)/, 'Breite aus Höhe × Verhältnis');
  assert.doesNotMatch(base[2], /aspect-ratio/, 'keine Breite aus aspect-ratio');
  assert.match(readFileSync(LOCKUP, 'utf8'), /--lk-ratio:\$\{ratio\}/, 'das Verhältnis kommt aus dem viewBox');
});

test('jeder Ort setzt die Grösse nur über --lk-h, nie height/width direkt', () => {
  const bad = lockupRules()
    .filter(([, sel]) => !/__svg/.test(sel))
    .filter(([f, sel]) => !(f.endsWith('Lockup.astro') && /(^|\s)\.lockup$/.test(sel)))
    .filter(([, , decl]) => /(^|;)\s*(height|width|aspect-ratio)\s*:/.test(decl))
    .map(([f, sel]) => `${f}: ${sel}`);
  assert.deepEqual(bad, [], 'Grösse des Logos nur über --lk-h');
});
