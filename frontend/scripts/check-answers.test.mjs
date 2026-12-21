/**
 * ►►► **Die Antworten auf Prüfpunkte** (E11, R29–R31) – `lib/check-answers` gegen die echte Quelle. ◄◄◄
 *
 * Genau so viele Werte, wie der Prüfpunkt verlangt (am Los die Stichprobe, wie `domain/checks.values_needed`), nichts
 * ergänzt und nichts gekürzt; ein Foto trägt keinen Wert, das Bild nur die Unterschrift.
 *
 *     node --test scripts/check-answers.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const { answersOut, pointsFor, valuesNeeded } = await load('lib/check-answers.ts', {});
const YES = { j: 0, form: 'yesno', by: 'doer', sample: 3, dropped: false };
const NUM = { j: 1, form: 'number', by: 'other', sample: 2, dropped: false };
const PHOTO = { j: 2, form: 'photo', by: 'doer', sample: null, dropped: false };
const SIGN = { j: 3, form: 'signature', by: 'doer', sample: null, dropped: false };
const GONE = { j: 4, form: 'yesno', by: 'doer', sample: 1, dropped: true };

test('am Los die Stichprobe, sonst ein Wert; Foto und Text nie mehr als einer', () => {
  assert.equal(valuesNeeded(YES, true), 3);
  assert.equal(valuesNeeded(YES, false), 1);
  assert.equal(valuesNeeded({ ...PHOTO, sample: 5 }, true), 1);
});

test('beim Erledigen «wer es macht», bei der zweiten Person «jemand anderes» – weggefallene nie', () => {
  const step = { checks: [YES, NUM, PHOTO, SIGN, GONE] };
  assert.deepEqual(pointsFor(step, false).map((p) => p.j), [0, 2, 3]);
  assert.deepEqual(pointsFor(step, true).map((p) => p.j), [1]);
});

test('Werte genau in der verlangten Zahl – ein fehlender bleibt leer, der Server weist ab', () => {
  const drafts = { 0: { values: ['ja', 'nein'], document: null, image: 'x', tool: 7, remote: false } };
  const [yes] = answersOut([YES], drafts, true);
  assert.deepEqual(yes, { point: 0, values: [true, false, null], document: null, image: null, tool: 7, remote: false });
  const [num] = answersOut([NUM], { 1: { values: [' 12.1 ', '12', '13'], document: null, image: null, tool: null, remote: true } }, true);
  assert.deepEqual(num.values, ['12.1', '12']);
  assert.equal(num.remote, true);
});

test('Foto ohne Wert, das Bild nur bei der Unterschrift', () => {
  const [photo, sign] = answersOut([PHOTO, SIGN], {
    2: { values: ['x'], document: 100000009, image: 'y', tool: null, remote: false },
    3: { values: ['Anna Muster'], document: null, image: 'data:image/png', tool: null, remote: false },
  }, false);
  assert.deepEqual(photo.values, []);
  assert.equal(photo.document, 100000009);
  assert.equal(photo.image, null);
  assert.deepEqual(sign.values, ['Anna Muster']);
  assert.equal(sign.image, 'data:image/png');
});
