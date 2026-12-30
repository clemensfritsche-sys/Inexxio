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

const { formOf, contentOf, dirtyOf, changeOf, NO_CHANGE, addTags, tagsOf, roleOf, onlyPapers } = await load('lib/article-draft.ts', {});
const EMPTY = { draft: { unit: 'Stk', trace: null, safety: null, asset: false, maturity: null, spec: [],
  hs_code: null, origin: null, onshape: null, step: null, files: [] } };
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
  assert.deepEqual(changeOf({ interchangeable: 'no', previous: 'use_up', until: '2027-03-01', order: 100000123, kept: [] }),
    { interchangeable: 'no', previous: null, use_up_until: null, use_up_order: null, kept: [] });
  assert.deepEqual(changeOf({ interchangeable: 'yes', previous: 'use_up', until: '2027-03-01', order: 100000123, kept: [] }),
    { interchangeable: 'yes', previous: 'use_up', use_up_until: '2027-03-01', use_up_order: 100000123, kept: [] });
  assert.deepEqual(changeOf({ interchangeable: 'yes', previous: 'blocked', until: '2027-03-01', order: 100000123, kept: [] }),
    { interchangeable: 'yes', previous: 'blocked', use_up_until: null, use_up_order: null, kept: [] });
  assert.deepEqual(changeOf(NO_CHANGE), { interchangeable: null, previous: null, use_up_until: null,
    use_up_order: null, kept: [] });
});

test('Merkmale: Enter oder Komma macht Chips, nichts doppelt, ein alter Text wird Merkmale', () => {
  assert.deepEqual(addTags([], 'S355, verzinkt ,'), ['S355', 'verzinkt']);
  assert.deepEqual(addTags(['S355'], 'S355'), ['S355']);
  assert.deepEqual(addTags(['S355'], '  '), ['S355']);
  assert.deepEqual(tagsOf('S355, Blech 5 mm'), ['S355', 'Blech 5 mm']);
  assert.deepEqual(contentOf(formOf(V1)).spec, ['S355']);
});

test('Unterlagen: eine alte Fassung hat keine, eine neue Datei oder Bezeichnung zählt als geändert', () => {
  const old = { draft: { ...V1.draft, files: undefined } };
  assert.deepEqual(contentOf(formOf(old)).files, []);
  assert.equal(dirtyOf(old, formOf(old)), false);
  const file = { doc: 100000200, role: 'cut', note: ' 8 mm ' };
  assert.equal(dirtyOf(old, { ...formOf(old), files: [file] }), true);
  assert.deepEqual(contentOf({ ...formOf(old), files: [file] }).files, [{ doc: 100000200, role: 'cut', note: '8 mm' }]);
});

test('die Sorte schlägt die Rolle vor; «nur Unterlagen» nur, wenn sonst nichts anders ist', () => {
  assert.deepEqual(['application/pdf', 'image/vnd.dxf', 'text/plain', null].map(roleOf), ['drawing', 'cut', 'other', 'other']);
  assert.equal(onlyPapers([{ field: 'files' }, { field: 'step' }]), true);
  assert.equal(onlyPapers([{ field: 'files' }, { field: 'spec' }]), false);
  assert.equal(onlyPapers([]), false);
});

test('«gilt weiter» geht auch bei «Nein» mit – der neue Artikel erbt die Dateien', () => {
  assert.deepEqual(changeOf({ ...NO_CHANGE, interchangeable: 'no', kept: [100000200] }).kept, [100000200]);
});
