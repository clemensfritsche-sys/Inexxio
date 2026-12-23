/**
 * ►►► **Die Wölbung ist rund, geht ganz zu und liegt am richtigen Rand** (`lib/wave`, U56–U61) ◄◄◄
 *
 * Bug-Formen: die Spitze hatte ein gerades Stück · das Menü sprang, wo sich die Fläche vom Rand löst · der rote Fuss
 * stand über der weissen Fläche.
 *
 *     node --test scripts/wave.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const { shape, round, plateau, place, hump, settle } = await load('lib/wave.ts', {});
const MENU = { rest: 40, half: 142, size: 340, along: 660, at: 340, plateau: true, foot: 27 };
const LIST = { rest: 43, half: 75, size: 336, along: 600, at: 360 };
const at = (o, pull) => shape({ ...o, pull });

test('die Spitze ist rund: sie fällt sofort ab und hat an den Enden keinen Knick', () => {
  assert.equal(round(0), 1);
  assert.ok(round(0.1) < 0.98, 'kein gerades Stück in der Mitte');
  assert.ok(round(0.97) < 0.001 && round(1) === 0, 'läuft flach in den Rand aus');
  assert.ok(plateau(0.3) === 1 && plateau(1) === 0, 'der breite Rücken trägt drei Symbole');
});

test('ruhend liegt sie am Rand, offen reicht die Fläche genau bis zu ihrer Breite', () => {
  const rest = at(LIST, 0);
  assert.deepEqual([rest.edge, rest.bulge, rest.tint], [0, 43, 0]);
  const open = at(LIST, 336);
  assert.deepEqual([open.edge, Math.round(open.bulge), open.tint], [336, 26, 1]);
  assert.equal(at({ ...LIST, rest: 0 }, 0).outline.length, 0, 'ausgeblendet ist nichts gezeichnet');
});

test('nirgends springt sie: ein Pixel am Finger bewegt den vordersten Punkt um wenige', () => {
  for (const o of [MENU, LIST]) {
    for (let p = 0; p < o.size; p += 1) {
      const [a, b] = [at(o, p), at(o, p + 1)].map((s) => s.edge + s.bulge);
      assert.ok(Math.abs(b - a) < 2.5, `Sprung bei ${p}: ${a} → ${b}`);
    }
  }
});

test('der rote Fuss gehört zur Ruhe – sobald sich die Fläche löst, ist er weg', () => {
  assert.ok(at(MENU, 0).foot.every(([, w]) => w >= 340 + 27));
  assert.equal(at(MENU, 80).foot, null);
  assert.equal(at(LIST, 0).foot, null);
});

test('jeder Rand hat seine Richtung', () => {
  assert.deepEqual(place([10, 50], 'left', 390, 600), [10, 50]);
  assert.deepEqual(place([10, 50], 'right', 390, 600), [380, 50]);
  assert.deepEqual(place([10, 50], 'bottom', 390, 600), [50, 590]);
});

test('die feste Wölbung («+» auf der Website) füllt genau ihren Kasten', () => {
  const pts = hump(132, 38).slice(1, -1).split('L').map((p) => p.split(' ').map(Number));
  assert.equal(Math.min(...pts.map(([, y]) => y)), 0, 'die Spitze berührt oben');
  assert.ok(pts.every(([x]) => x >= 0 && x <= 132));
});

test('mit `span` wächst sie in ihre Breite, bevor der Inhalt kommt – am Rand des Fensters und mitten darauf', () => {
  for (const [at0, span, along] of [[168, [0, 460], 1280], [1178, [820, 1280], 1280], [500, [270, 730], 1000]]) {
    const o = { rest: 38, half: 66, size: 640, along, at: at0, span };
    const wide = (p) => { const ws = shape({ ...o, pull: p }).outline.map(([, w]) => w); return [Math.min(...ws), Math.max(...ws)]; };
    assert.deepEqual(wide(0), [at0 - 66, at0 + 66], 'in Ruhe ist nur die Wölbung da');
    let last = wide(0);
    for (let p = 1; p <= 640; p += 1) {
      const [a, b] = wide(p);
      assert.ok(a >= span[0] - 0.01 && b <= span[1] + 0.01, `bei ${p} ragt sie hinaus: ${a} … ${b}`);
      assert.ok(Math.abs(a - last[0]) < 4 && Math.abs(b - last[1]) < 4, `Sprung in der Breite bei ${p}`);
      last = [a, b];
    }
    assert.deepEqual(wide(280), span, 'ist der Inhalt zu lesen, ist sie so breit wie er');
    assert.equal(shape({ ...o, pull: 640 }).at, (span[0] + span[1]) / 2, 'offen sitzt ✕ in der Mitte des Blatts');
  }
});

test('das Blatt am PC steht ohne Nachschwingen, bei 60 Bildern je Sekunde wie bei 144', () => {
  const run = (ms, until) => { let [x, v] = [0, 0]; for (let t = 0; t < until; t += ms) { [x, v] = settle(x, v, 640, ms); assert.ok(x <= 640); } return x; };
  assert.ok(Math.abs(run(20, 200) - run(5, 200)) < 0.01, 'dieselbe Zeit, derselbe Ort');
  assert.ok(run(20, 600) > 635 && run(20, 100) < 500, 'weder ein Sprung noch ein Warten');
});
