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

const { shape, round, plateau, place, PLUS, focusBack } = await load('lib/wave.ts', {});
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
  assert.deepEqual(place([10, 50], 'left', 390), [10, 50]);
  assert.deepEqual(place([10, 50], 'right', 390), [380, 50]);
});

test('das «+» liegt unter dem Körper mit Menü und Anrufen und ganz im Fenster', () => {
  for (const h of [600, 664, 844, 1100]) {
    assert.ok(PLUS.at(h) >= h * 0.52 + 200, `zu nah am Körper bei ${h}`);
    assert.ok(PLUS.at(h) + PLUS.half <= h, `unten hinaus bei ${h}`);
  }
});

test('den Rahmen des Fokus zeigt der Griff nur, wer mit der Tastatur bedient', () => {
  const heard = {};
  const el = { style: { outline: '', removeProperty() { this.outline = ''; } }, focused: 0,
    addEventListener(t, f) { heard[t] = f; }, removeEventListener() {}, focus() { this.focused += 1; } };
  focusBack(el);
  assert.deepEqual([el.style.outline, el.focused], ['none', 1], 'nach einem Wisch kein Viereck');
  heard.keydown();
  assert.equal(el.style.outline, '', 'mit der ersten Taste ist er wieder da');
});
