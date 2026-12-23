/**
 * ►►► **Gestempelt oder nicht – nie «vielleicht»** (U66). ◄◄◄
 *
 * Bug-Form: ohne Antwort stand «nicht gestempelt» da, auch wenn der Stempel längst gebucht war. Dass ein Wisch nie von
 * selbst wiederholt wird, prüft `repeat.test.mjs`.
 *
 *     node --test scripts/swipe.test.mjs
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';
import test from 'node:test';
import assert from 'node:assert/strict';
import ts from 'typescript';

const here = dirname(fileURLToPath(import.meta.url));
const js = ts.transpileModule(readFileSync(resolve(here, '../src/lib/swipe.ts'), 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
}).outputText;
const { swipeTruth, NOT_STAMPED, UNKNOWN } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);

test('was der Server zeigt, gilt', () => {
  assert.deepEqual(swipeTruth('in', { present_since: '07:02' }), { ok: true, text: 'Kommen gestempelt um 07:02.' });
  assert.deepEqual(swipeTruth('out', { present_since: null, last_out: '16:30' }), { ok: true, text: 'Gehen gestempelt um 16:30.' });
  assert.deepEqual(swipeTruth('in', { present_since: null, last_out: '16:30' }), { ok: false, text: NOT_STAMPED });
  assert.deepEqual(swipeTruth('out', { present_since: '07:02' }), { ok: false, text: NOT_STAMPED });
});

test('um Mitternacht sagt die Ansicht nichts über das Gehen von gestern', () => {
  const { ok, text } = swipeTruth('out', { present_since: null, last_out: null });
  assert.equal(ok, false);
  assert.match(text, /Nicht bestätigt/);
});

test('ohne Antwort wird nichts behauptet', () => {
  assert.deepEqual(swipeTruth('in', null), { ok: false, text: UNKNOWN });
  assert.ok(!/nicht gestempelt/i.test(UNKNOWN));
});
