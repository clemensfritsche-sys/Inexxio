/**
 * ►►► **Der Dokumentscanner findet ein gewöhnliches Blatt** (Rückmeldung: «er erkennt ein
 * normales Blatt nicht»). ◄◄◄
 *
 * Gegen die **echte** Quelle (`src/lib/doc-scan.ts`, transpiliert) und das echte OpenCV.js –
 * auf nachgebildeten Kamerabildern (480 px breit wie die Suche im Scanner): ein Blatt mit
 * Text auf dunklem, hellem, weissem und Holz-Tisch, mit Daumen am Rand, Gegenstand daneben,
 * Schatten, unscharf, weit weg, fast bildfüllend. Und ohne Blatt: dann nichts – ein
 * Schein-Blatt löste von selbst eine Aufnahme aus. Die frühere Fassung (eine Karte, die
 * grösste Kontur) fand 6 der 10 Fälle.
 *
 *     node --test scripts/doc-scan.test.mjs
 */

import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';
import { createRequire } from 'node:module';
import test from 'node:test';
import assert from 'node:assert/strict';
import ts from 'typescript';

const here = dirname(fileURLToPath(import.meta.url));
const source = readFileSync(resolve(here, '../src/lib/doc-scan.ts'), 'utf8');
const js = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
}).outputText;
const { detect, warp, look, alike, SAME, lift, sizeOf, watch, WATCH } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);

const loaded = createRequire(import.meta.url)('@techstark/opencv-js');
const cv = loaded instanceof Promise ? await loaded : loaded;
await new Promise((ok) => { if (cv.Mat) ok(); else cv.onRuntimeInitialized = ok; });

const W = 480, H = 640;
const Q = (a) => a.map(([x, y]) => ({ x, y }));
const TILT = Q([[90, 110], [400, 90], [430, 560], [60, 540]]);
const BIG = Q([[30, 40], [455, 25], [470, 615], [15, 600]]);
const SMALL = Q([[150, 200], [330, 190], [340, 440], [140, 450]]);
const DESK = {
  dunkel: () => 60,
  hell: (x, y) => 185 + 12 * Math.sin(x / 9 + Math.sin(y / 40) * 3),
  weiss: (x, y) => 212 + 8 * Math.sin(y / 30),
  holz: (x, y) => 150 + 25 * Math.sin(x / 5 + Math.sin(y / 60) * 4),
};

function inside(q, x, y) {
  let c = false;
  for (let i = 0, j = 3; i < 4; j = i++) {
    const a = q[i], b = q[j];
    if ((a.y > y) !== (b.y > y) && x < ((b.x - a.x) * (y - a.y)) / (b.y - a.y) + a.x) c = !c;
  }
  return c;
}

/** Ein Kamerabild: Tisch, darauf (vielleicht) ein Blatt mit Textzeilen, dazu Störungen. */
function photo({ quad = null, desk, thumb = false, thing = false, shadow = 0, noise = 6, blur = 0 }) {
  let s = 1;
  const rnd = () => ((s = (s * 1664525 + 1013904223) >>> 0) / 2 ** 32);
  const data = new Uint8ClampedArray(W * H * 4);
  const mid = quad && { x: (quad[2].x + quad[3].x) / 2, y: (quad[2].y + quad[3].y) / 2 };
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      const v = desk(x, y);
      let rgb = [v, v * 0.97, v * 0.9];
      if (quad && inside(quad, x, y)) rgb = y % 18 < 3 && x > 140 && x < 380 && y > 160 && y < 480 ? [60, 60, 60] : [240, 240, 238];
      if (shadow) rgb = rgb.map((c) => c * (1 - shadow * (x / W)));
      if (thing && x > W * 0.86 && y > H * 0.3 && y < H * 0.55) rgb = [40, 40, 45];
      if (thumb && mid && ((x - mid.x) / 40) ** 2 + ((y - mid.y) / 34) ** 2 < 1) rgb = [200, 150, 125];
      const n = (rnd() - 0.5) * 2 * noise, i = (y * W + x) * 4;
      data[i] = rgb[0] + n; data[i + 1] = rgb[1] + n; data[i + 2] = rgb[2] + n; data[i + 3] = 255;
    }
  }
  if (!blur) return { data, width: W, height: H };
  const m = cv.matFromImageData({ data, width: W, height: H });
  cv.GaussianBlur(m, m, new cv.Size(blur, blur), 0);
  const out = { data: new Uint8ClampedArray(m.data), width: W, height: H };
  m.delete();
  return out;
}

const SHEETS = {
  'dunkler Tisch': { quad: TILT, desk: DESK.dunkel },
  'heller Tisch': { quad: TILT, desk: DESK.hell },
  'weisser Tisch': { quad: TILT, desk: DESK.weiss },
  'Holztisch': { quad: TILT, desk: DESK.holz },
  'Daumen am Rand': { quad: TILT, desk: DESK.hell, thumb: true },
  'Gegenstand daneben': { quad: TILT, desk: DESK.holz, thing: true },
  'Schatten': { quad: TILT, desk: DESK.hell, shadow: 0.35 },
  'unscharf': { quad: TILT, desk: DESK.weiss, blur: 9 },
  'fast bildfüllend': { quad: BIG, desk: DESK.holz },
  'weit weg': { quad: SMALL, desk: DESK.hell },
  'stark verrauscht': { quad: TILT, desk: DESK.hell, noise: 20 },
};

for (const [name, scene] of Object.entries(SHEETS)) {
  test(`findet das Blatt: ${name}`, () => {
    const q = detect(cv, photo(scene));
    assert.ok(q, 'nichts gefunden');
    const off = Math.max(...q.map((p, i) => Math.hypot(p.x - scene.quad[i].x, p.y - scene.quad[i].y)));
    assert.ok(off < 0.04 * W, `Ecken ${off.toFixed(0)} px daneben`);
  });
}

for (const [name, desk] of Object.entries(DESK)) {
  test(`ohne Blatt kein Blatt: ${name} Tisch`, () => {
    assert.equal(detect(cv, photo({ desk })), null);
    assert.equal(detect(cv, photo({ desk, thing: true, shadow: 0.3 })), null);
  });
}

/** Eine Textseite auf dem Tisch: `text` bestimmt, was darauf steht; `at` verschiebt das Blatt wie eine unruhige Hand. */
function page(text, at = 0, dim = 0) {
  const q = TILT.map((p, i) => ({ x: p.x + at * (i % 2 ? 1 : -1), y: p.y + at }));
  const px = photo({ quad: q, desk: DESK.dunkel, shadow: dim });
  const word = (u, v) => ((Math.sin((Math.floor(u * 14) + 1) * 12.9 + Math.floor(v * 32) * 78.2 + text * 37.7) * 43758.5) % 1 + 1) % 1;
  // Eine Zeile je 1/32 des Blatts – in den Massen des Blatts, nicht des Bilds (Rückweg der Perspektive über OpenCV).
  const from = cv.matFromArray(4, 1, cv.CV_32FC2, q.flatMap((p) => [p.x, p.y]));
  const to = cv.matFromArray(4, 1, cv.CV_32FC2, [0, 0, 1, 0, 1, 1, 0, 1]);
  const back = cv.getPerspectiveTransform(from, to), m = [...back.data64F];
  [from, to, back].forEach((x) => x.delete());
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      if (!inside(q, x, y)) continue;
      const z = m[6] * x + m[7] * y + m[8], u = (m[0] * x + m[1] * y + m[2]) / z, v = (m[3] * x + m[4] * y + m[5]) / z;
      const ink = u > 0.1 && u < 0.9 && v > 0.08 && v < 0.92 && (v * 32) % 1 < 0.5 && word(u, v) > 0.35;
      const i = (y * W + x) * 4, c = (ink ? 60 : 240) * (1 - dim * (x / W));
      px.data[i] = px.data[i + 1] = px.data[i + 2] = c;
    }
  }
  return look(cv, px, detect(cv, px));
}

test('dasselbe Blatt wird wiedererkannt, ein anderes nicht – auch verschoben und im Schatten', () => {
  const first = page(1);
  const same = alike(first, page(1, 8, 0.3));
  assert.ok(same >= SAME, `${same.toFixed(2)}: dasselbe Blatt gälte als neu und käme zweimal`);
  assert.ok(alike(first, page(2)) < SAME, 'das nächste Blatt käme nie dran');
});

const still = (watching, q, taken, rounds) => {
  let seen;
  for (let i = 0; i < rounds; i++) [watching, seen] = watch(watching, q, W, H, taken);
  return [watching, seen];
};

test('aufgenommen wird erst, wenn das Blatt ruhig liegt – und das eben aufgenommene nicht noch einmal', () => {
  const no = () => false, yes = () => true;
  assert.equal(still(WATCH, TILT, no, 6)[1], 'hold');
  assert.equal(still(WATCH, TILT, no, 7)[1], 'fire');
  const [after, seen] = still(WATCH, TILT, yes, 20);
  assert.equal(seen, 'taken');
  assert.equal(watch(after, TILT, W, H, no)[1], 'fire', 'nach dem Umblättern beginnt das Warten nicht von vorne');
  const moving = TILT.map((p) => ({ x: p.x + 60, y: p.y }));
  assert.equal(watch(after, moving, W, H, no)[1], 'hold');
  assert.equal(watch(after, null, W, H, no)[1], 'none');
});

test('ein kleines Blatt im Bild löst nie von selbst aus (es wäre unscharf)', () => {
  const tiny = Q([[180, 250], [320, 250], [320, 440], [180, 440]]);
  assert.equal(still(WATCH, tiny, () => false, 30)[1], 'far');
});

test('was fast A4 ist, ist A4; eine Quittung behält ihre Form; vergrössert wird nie', () => {
  const box = (w, h) => sizeOf(Q([[0, 0], [w, 0], [w, h], [0, h]]));
  for (const [w, h] of [[1000, 1300], [1000, 1540]]) {
    const s = box(w, h);
    assert.ok(Math.abs(s.height / s.width - Math.SQRT2) < 0.01, `${w}×${h} → ${s.width}×${s.height}`);
  }
  assert.ok(box(1400, 1000).width > box(1400, 1000).height, 'quer bleibt quer');
  assert.deepEqual(box(400, 1200), { width: 400, height: 1200 });
  assert.equal(box(5000, 7070).height, 3508);
});

/** Ein gerades Blatt mit Schatten nach rechts, schwarzer Schrift, rotem Stempel und dunklem Balken oben. */
function flat(paper = 235) {
  const w = 300, h = 424, data = new Uint8ClampedArray(w * h * 4);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      let c = [paper, paper, paper];
      if (y < 60) c = [40, 50, 90];
      else if (x > 200 && x < 250 && y > 300 && y < 340) c = [200, 40, 40];
      else if (y % 12 < 3 && x > 30 && x < 180) c = [40, 40, 40];
      const i = (y * w + x) * 4, k = 1 - 0.45 * (x / w);
      data[i] = c[0] * k; data[i + 1] = c[1] * k; data[i + 2] = c[2] * k; data[i + 3] = 255;
    }
  }
  const at = (px, x, y) => [...px.data.slice((y * w + x) * 4, (y * w + x) * 4 + 3)];
  return { px: { data, width: w, height: h }, at };
}

test('der Schatten geht weg, Farbe und dunkler Balken bleiben', () => {
  const { px, at } = flat();
  const out = lift(px);
  assert.ok(at(px, 290, 200)[0] < 140, 'der Schatten im Muster fehlt');
  for (const x of [10, 150, 290]) assert.ok(at(out, x, 200)[0] > 225, `Papier bei ${x}: ${at(out, x, 200)}`);
  const [r, g, b] = at(out, 225, 320);
  assert.ok(r > 170 && g < 80 && b < 80, `Stempel: ${[r, g, b]}`);
  assert.ok(at(out, 100, 30)[0] < 75 && at(out, 280, 30)[2] < 140, `Balken: ${at(out, 100, 30)} ${at(out, 280, 30)}`);
  assert.ok(at(out, 100, 121)[0] < 70, 'die Schrift ist verblasst');
});

test('ein dunkles Bild ohne Papier bleibt, wie es ist', () => {
  const { px } = flat(60);
  assert.equal(lift(px), px);
});

test('gerade gezogen ist das Blatt so gross wie gemessen', () => {
  const px = photo({ quad: TILT, desk: DESK.dunkel });
  const size = sizeOf(TILT), out = warp(cv, px, TILT);
  assert.deepEqual([out.width, out.height, out.data.length], [size.width, size.height, size.width * size.height * 4]);
});
