// Wächter: das Logo hat Höhe UND Breite ausdrücklich – nie nur `height` + `aspect-ratio`.
//   npm test
//
// Als Flex-Element (Kopf) nahm Safari/WebKit sonst für die Mindestbreite die Standardgrösse eines
// SVG ohne Masse (300 px): am iPhone schob das Logo Konto, Telefon und Menü aus dem Bild
// (03.12.2026). Chromium rechnete richtig – darum fiel es nur am Handy auf. Die Grösse setzt jeder
// Ort über `--logo-h`; die Breite rechnet `.logo` selbst aus dem Seitenverhältnis (`--logo-ratio`).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const LOGO = join(ROOT, 'src/components/Logo.astro');

function files(dir) {
  return readdirSync(dir).flatMap((n) => {
    const p = join(dir, n);
    return statSync(p).isDirectory() ? files(p) : /\.(astro|css)$/.test(n) ? [p] : [];
  });
}

/** Jede CSS-Regel, deren Selektor `.logo` nennt: [Datei, Selektor, Deklarationen]. */
function logoRules() {
  const out = [];
  for (const f of files(join(ROOT, 'src'))) {
    const src = readFileSync(f, 'utf8');
    for (const m of src.matchAll(/([^{}]*\.logo(?![\w-])[^{}]*)\{([^{}]*)\}/g)) {
      out.push([relative(ROOT, f), m[1].trim(), m[2]]);
    }
  }
  return out;
}

test('die Grundregel setzt Höhe und Breite ausdrücklich, ohne aspect-ratio', () => {
  const base = logoRules().find(([f, sel]) => f.endsWith('Logo.astro') && /(^|\s)\.logo$/.test(sel));
  assert.ok(base, 'Logo.astro hat eine Regel `.logo { … }`');
  assert.match(base[2], /(^|;)\s*height:\s*var\(--logo-h\)/, 'Höhe aus --logo-h');
  assert.match(base[2], /(^|;)\s*width:\s*calc\(var\(--logo-h\)\s*\*\s*var\(--logo-ratio\)\)/, 'Breite aus Höhe × Verhältnis');
  assert.doesNotMatch(base[2], /aspect-ratio/, 'keine Breite aus aspect-ratio');
  assert.match(readFileSync(LOGO, 'utf8'), /--logo-ratio:\$\{ratio\}/, 'das Verhältnis kommt aus dem viewBox');
});

test('jeder Ort setzt die Grösse nur über --logo-h, nie height/width direkt', () => {
  const bad = logoRules()
    .filter(([, sel]) => !/__svg/.test(sel))
    .filter(([f, sel]) => !(f.endsWith('Logo.astro') && /(^|\s)\.logo$/.test(sel)))
    .filter(([, , decl]) => /(^|;)\s*(height|width|aspect-ratio)\s*:/.test(decl))
    .map(([f, sel]) => `${f}: ${sel}`);
  assert.deepEqual(bad, [], 'Grösse des Logos nur über --logo-h');
});
