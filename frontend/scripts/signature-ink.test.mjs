/**
 * ►►► **Eine Unterschrift aus einem Bild** (`src/lib/signature-ink.ts`, Rückmeldung 09.12.2026:
 * SVG und PNG der Unterschrift gingen nicht). ◄◄◄
 *
 * Gegen die echte Quelle (transpiliert): die Tinte wird auf Papier gefunden **und auf
 * durchsichtigem Grund** (SVG, PNG mit Alpha – durchsichtig ist Papier, nicht Schwarz); ein leeres
 * Blatt ist keine Unterschrift. Die Dateiwahl nennt nur Formate, die jeder Browser liest.
 *
 *     node --test scripts/signature-ink.test.mjs
 */

import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';
import test from 'node:test';
import assert from 'node:assert/strict';
import ts from 'typescript';

const here = dirname(fileURLToPath(import.meta.url));
const source = readFileSync(resolve(here, '../src/lib/signature-ink.ts'), 'utf8');
const js = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
}).outputText;
const { inkBox, inkOnly, IMAGE_TYPES } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);

const W = 200, H = 80;
/** Ein Bild: Grund (rgba) und ein Strich von (40,30) bis (160,50) in Tinte (rgba). */
function picture(ground, ink) {
  const px = new Uint8ClampedArray(W * H * 4);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const on = x >= 40 && x <= 160 && y >= 30 && y <= 50 && Math.abs((y - 30) * 6 - (x - 40)) < 12;
    px.set(on ? ink : ground, (y * W + x) * 4);
  }
  return px;
}
const STROKE = { x0: 40, y0: 30, x1: 160, y1: 50 };
const near = (box) => box && Math.abs(box.x0 - STROKE.x0) <= 2 && Math.abs(box.x1 - STROKE.x1) <= 2
  && Math.abs(box.y0 - STROKE.y0) <= 2 && Math.abs(box.y1 - STROKE.y1) <= 2;

test('auf weissem Papier: die Tinte, zugeschnitten', () => {
  assert.ok(near(inkBox(picture([245, 245, 240, 255], [20, 24, 40, 255]), W, H)));
});

test('auf durchsichtigem Grund (SVG, PNG mit Alpha): die Tinte, nicht der Grund', () => {
  const px = picture([0, 0, 0, 0], [20, 24, 40, 255]);
  assert.ok(near(inkBox(px, W, H)));
  assert.equal(px[3], 0, 'der Grund bleibt durchsichtig');
});

test('ein leeres Blatt – hell oder durchsichtig – ist keine Unterschrift', () => {
  assert.equal(inkBox(picture([250, 250, 250, 255], [250, 250, 250, 255]), W, H), null);
  assert.equal(inkBox(picture([0, 0, 0, 0], [0, 0, 0, 0]), W, H), null);
});

test('die Dateiwahl nennt nur Formate, die jeder Browser liest (kein HEIC, kein image/*)', () => {
  const types = IMAGE_TYPES.split(',');
  assert.ok(types.includes('image/svg+xml') && types.includes('image/png') && types.includes('image/jpeg'));
  assert.ok(!types.some((t) => t.includes('*') || t.includes('heic')));
});

test('fürs Papier: das Papier wird durchsichtig, die Tinte bleibt, der Rahmen ist die Tinte', () => {
  // Bug-Form (Inhaber 09.12.2026): weisser Grund deckt auf dem Papier die Linie, und die Tinte
  // schwebt irgendwo in der Fläche statt auf der Linie.
  const px = picture([255, 255, 255, 255], [20, 24, 40, 255]);
  assert.ok(near(inkOnly(px, W, H)));
  assert.equal(px[3], 0, 'weisses Papier ist durchsichtig');
  const inkAt = ((35 * W) + 70) * 4;               // ein Punkt auf dem Strich
  assert.ok(px[inkAt + 3] > 200, 'die Tinte deckt');
  assert.equal(inkOnly(picture([255, 255, 255, 255], [255, 255, 255, 255]), W, H), null);
});
