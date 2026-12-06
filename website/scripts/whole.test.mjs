// Der Markenname wird nie getrennt (src/lib/whole.mjs): sichtbarer Text bekommt <ix-brand>,
// alles andere bleibt Zeichen für Zeichen, wie es war.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { keepWhole } from '../src/lib/whole.mjs';

test('sichtbarer Text: INEXXIO steht im eigenen Element', () => {
  assert.equal(keepWhole('<p>Mit INEXXIO 365 zahlen Sie</p>'), '<p>Mit <ix-brand>INEXXIO</ix-brand> 365 zahlen Sie</p>');
  assert.equal(keepWhole('<li><a href="/x">INEXXIO-Garantie</a></li>'), '<li><a href="/x"><ix-brand>INEXXIO</ix-brand>-Garantie</a></li>');
});

test('Attribute, Skripte, Titel, Formulare und SVG bleiben unberührt', () => {
  const same = [
    '<img alt="INEXXIO Kran" src="/a.webp">',
    '<a aria-label="INEXXIO Startseite" href="/">x</a>',
    '<script type="application/ld+json">{"name":"INEXXIO"}</script>',
    '<title>Service | INEXXIO</title>',
    '<textarea>INEXXIO</textarea>',
    '<select><option>INEXXIO</option></select>',
    '<svg><title>INEXXIO</title><text>INEXXIO</text></svg>',
    '<style>.x::after{content:"INEXXIO"}</style>',
    '<!-- INEXXIO -->',
  ];
  for (const html of same) assert.equal(keepWhole(html), html, html);
});

test('ein zweiter Lauf ändert nichts; ein anderes Wort bleibt', () => {
  const once = keepWhole('<p>INEXXIO und INEXXIOS, INEXXIONAL</p>');
  assert.equal(once, '<p><ix-brand>INEXXIO</ix-brand> und INEXXIOS, INEXXIONAL</p>');
  assert.equal(keepWhole(once), once);
});

test('Gegenprobe: das Element trennt nicht – die Regel steht im Stylesheet', () => {
  const css = readFileSync(new URL('../src/styles/global.css', import.meta.url), 'utf8');
  assert.match(css, /ix-brand\s*\{[^}]*(?<!-)hyphens:\s*manual/);
  assert.match(css, /ix-brand\s*\{[^}]*-webkit-hyphens:\s*manual/);
});
