/**
 * ►►► **Eine Uhrzeit tippen** – lesen und der Doppelpunkt, der von selbst kommt. ◄◄◄
 *
 * Gefahren gegen die echte Quelle `src/lib/clock.ts` (transpiliert, nicht nachgebaut). Die
 * Lesart muss dieselbe sein wie am Server (`domain/timekeeping.clock_minute`, Test
 * `test_a_time_is_read_with_or_without_the_colon`).
 *
 *     node --test scripts/clock.test.mjs
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';
import test from 'node:test';
import assert from 'node:assert/strict';
import ts from 'typescript';

const here = dirname(fileURLToPath(import.meta.url));
const source = readFileSync(resolve(here, '../src/lib/clock.ts'), 'utf8');
const js = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
}).outputText;
const { parseClock, typeClock } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);

test('gelesen wird mit oder ohne Doppelpunkt – wie am Server', () => {
  for (const [s, m] of [['13:40', 820], ['13.40', 820], ['1340', 820], ['940', 580], ['13', 780], ['0730', 450]]) {
    assert.equal(parseClock(s), m, s);
  }
  for (const s of ['2400', '1360', 'abc', '', '1:2', '12345']) assert.equal(parseClock(s), null, s);
});

test('der Doppelpunkt kommt beim Tippen nach der Stunde', () => {
  const typed = (keys) => [...keys].reduce((v, k) => typeClock(v, v + k), '');
  assert.equal(typed('1'), '1');
  assert.equal(typed('15'), '15:');
  assert.equal(typed('1508'), '15:08');
  assert.equal(typed('9'), '9:');
  assert.equal(typed('940'), '9:40');
  assert.equal(typed('07'), '07:');
  assert.equal(typed('15089'), '15:08');            // mehr als vier Ziffern: bleibt stehen
  assert.equal(typeClock('', '13.40'), '13:40');    // eingefügt
});

test('beim Löschen bleibt der Text, wie er ist', () => {
  assert.equal(typeClock('15:', '15'), '15');
  assert.equal(typeClock('15:08', '15:0'), '15:0');
});
