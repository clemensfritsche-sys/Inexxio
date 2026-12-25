/**
 * ►►► **Offenes ist nie verborgen** (U97) – der Verlauf zeigt fünf Einträge, dazu Geplantes und alles, was wartet. ◄◄◄
 *
 *     node --test scripts/history-shown.test.mjs
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const { FIRST, shownKeys, waitsFurther } = await load('lib/history-shown.ts', {});
const at = (n) => new Date(Date.UTC(2026, 11, 25 - n)).toISOString();
const rows = (n, over = {}) => Array.from({ length: n }, (_, i) => ({ key: `k${i}`, at: at(i), message: over[i] ?? {} }));

test('die jüngsten stehen da, der Rest nicht', () => {
  assert.deepEqual([...shownKeys(rows(9), true)], Array.from({ length: FIRST }, (_, i) => `k${i}`));
  assert.equal(shownKeys(rows(2), true).size, 2);
});

test('was wartet, steht da, egal wie alt – in einem Spiegel zählt es nicht', () => {
  const list = rows(9, { 8: { open: true } });
  assert.ok(shownKeys(list, true).has('k8'));
  assert.ok(!shownKeys(list, false).has('k8'));
});

test('Geplantes steht immer da und nimmt niemandem den Platz', () => {
  assert.equal(shownKeys(rows(9, { 0: { planned: true }, 1: { planned: true } }), true).size, FIRST + 2);
});

test('wartet etwas Älteres als alles Geladene, muss die nächste Seite her', () => {
  const task = (key, n) => [{ key, since: at(n) }];
  assert.equal(waitsFurther(rows(9), task('msg:1:x', 20)), true);
  assert.equal(waitsFurther(rows(9), task('msg:1:x', 8)), false, 'die älteste geladene ist es selbst');
  assert.equal(waitsFurther(rows(9), task('mailbox:1', 20)), false, 'ein Postfach ist keine Nachricht');
  assert.equal(waitsFurther([], task('msg:1:x', 20)), false);
});
