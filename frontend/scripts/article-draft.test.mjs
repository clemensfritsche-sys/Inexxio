/**
 * ►►► **Der Entwurf eines Artikels** (E8, R9, R20) – `lib/article-draft` gegen die echte Quelle. ◄◄◄
 *
 * Ohne Fassung sind die Pflichtwahlen offen (keine Vorbelegung, R9); «geändert» heisst anders als die jüngste
 * Fassung; der Wechsel nennt «Vorfassung» und «bis» nur bei «Ja» (R20).
 *
 *     node --test scripts/article-draft.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const { formOf, contentOf, dirtyOf, changeOf, NO_CHANGE, addTags, tagsOf } = await load('lib/article-draft.ts', {});
const EMPTY = { draft: { unit: 'Stk', trace: null, safety: null, asset: false, maturity: null, spec: [],
  hs_code: null, origin: null, onshape: null, step: null } };
const V1 = { draft: { ...EMPTY.draft, trace: 'single', safety: true, maturity: 'series', spec: ['S355'] } };

test('ohne Fassung ist keine Pflichtwahl vorbelegt', () => {
  const f = formOf(EMPTY);
  assert.equal(f.trace, null);
  assert.equal(f.safety, null);
  assert.equal(f.maturity, null);
  assert.equal(f.asset, false);
});

test('unverändert ist nicht geändert – jeder Teil zählt für sich', () => {
  assert.equal(dirtyOf(V1, formOf(V1)), false);
  assert.equal(dirtyOf(V1, { ...formOf(V1), spec: ['S235'] }), true);
  assert.equal(dirtyOf(V1, { ...formOf(V1), safety: false }), true);
  assert.equal(dirtyOf(V1, { ...formOf(V1), spec: addTags(['S355'], ' s355 ') }), false);
});

test('leere Texte gehen als nichts, das Land gross', () => {
  const c = contentOf({ ...formOf(V1), hs_code: ' ', origin: 'ch' });
  assert.equal(c.hs_code, null);
  assert.equal(c.origin, 'CH');
});

test('«Vorfassung» und «bis» gehen nur mit «Ja» mit', () => {
  assert.deepEqual(changeOf({ interchangeable: 'no', previous: 'use_up', until: '2027-03-01', order: 100000123 }),
    { interchangeable: 'no', previous: null, use_up_until: null, use_up_order: null });
  assert.deepEqual(changeOf({ interchangeable: 'yes', previous: 'use_up', until: '2027-03-01', order: 100000123 }),
    { interchangeable: 'yes', previous: 'use_up', use_up_until: '2027-03-01', use_up_order: 100000123 });
  assert.deepEqual(changeOf({ interchangeable: 'yes', previous: 'blocked', until: '2027-03-01', order: 100000123 }),
    { interchangeable: 'yes', previous: 'blocked', use_up_until: null, use_up_order: null });
  assert.deepEqual(changeOf(NO_CHANGE), { interchangeable: null, previous: null, use_up_until: null,
    use_up_order: null });
});

test('Merkmale: Enter oder Komma macht Chips, nichts doppelt, ein alter Text wird Merkmale', () => {
  assert.deepEqual(addTags([], 'S355, verzinkt ,'), ['S355', 'verzinkt']);
  assert.deepEqual(addTags(['S355'], 'S355'), ['S355']);
  assert.deepEqual(addTags(['S355'], '  '), ['S355']);
  assert.deepEqual(tagsOf('S355, Blech 5 mm'), ['S355', 'Blech 5 mm']);
  assert.deepEqual(contentOf(formOf(V1)).spec, ['S355']);
});
