/**
 * ►►► **Freigeben nur bei einer Änderung** (R1 Punkt 1) – `lib/template-draft.dirtyOf` gegen die echte Quelle. ◄◄◄
 *
 * Ohne Änderung steht kein Freigeben da (der Server weist eine Fassung ohne Änderung ab,
 * `test_version_unchanged_is_refused`); Name, Verrechnung und Anteil zählen, Leerraum am Rand nicht.
 *
 *     node --test scripts/template-draft.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const { formOf, dirtyOf, contentOf } = await load('lib/template-draft.ts', {});
const T = { name: 'Service', draft: { start: { pieces: 'none' }, billing: 'deposit', deposit_percent: 30 } };

test('unverändert ist nicht geändert – auch mit Leerraum am Namen', () => {
  assert.equal(dirtyOf(T, formOf(T)), false);
  assert.equal(dirtyOf(T, { ...formOf(T), name: ' Service ' }), false);
});

test('Name, Verrechnung und Anteil zählen je für sich', () => {
  assert.equal(dirtyOf(T, { ...formOf(T), name: 'Service gross' }), true);
  assert.equal(dirtyOf(T, { ...formOf(T), billing: 'offer' }), true);
  assert.equal(dirtyOf(T, { ...formOf(T), percent: '40' }), true);
});

test('der Anteil zählt nur bei der Anzahlung und geht nur dann mit', () => {
  const t = { name: 'A', draft: { billing: 'offer' } };
  assert.equal(dirtyOf(t, { ...formOf(t), percent: '40' }), false);
  assert.deepEqual(contentOf(t, { ...formOf(t), percent: '40' }), { billing: 'offer', start: { pieces: 'none' }, steps: [] });
  assert.deepEqual(contentOf(T, { ...formOf(T), percent: '40' }).deposit_percent, 40);
});

test('Start und Schritte zählen; Leerraum am Rand eines Schritts nicht (E10a)', () => {
  const step = { what: 'Demontieren', text: '', who: ['Bauen'], where: 'here', sometimes: false, documents: [] };
  const t = { name: 'A', draft: { start: { pieces: 'existing' }, billing: 'none', steps: [step] } };
  assert.equal(dirtyOf(t, formOf(t)), false);
  assert.equal(dirtyOf(t, { ...formOf(t), start: 'new' }), true);
  assert.equal(dirtyOf(t, { ...formOf(t), steps: [{ ...step, what: ' Demontieren ' }] }), false);
  assert.equal(dirtyOf(t, { ...formOf(t), steps: [{ ...step, sometimes: true }] }), true);
  assert.equal(dirtyOf(t, { ...formOf(t), steps: [] }), true);
  assert.deepEqual(contentOf(t, { ...formOf(t), steps: [{ ...step, what: ' X ' }] }).steps[0].what, 'X');
});
