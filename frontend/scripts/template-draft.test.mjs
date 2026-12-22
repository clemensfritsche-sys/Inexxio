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

const { formOf, dirtyOf, contentOf, checkOut, emptyCheck, hasSoll, useOut, versionsText } = await load('lib/template-draft.ts', {});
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

test('der Schluss geht nur mit Stücken mit und zählt als Änderung (E13)', () => {
  const t = { name: 'A', draft: { start: { pieces: 'new' }, billing: 'none', steps: [], finish: { good: 'stock', papers: [] } } };
  assert.equal(dirtyOf(t, formOf(t)), false);
  assert.equal(dirtyOf(t, { ...formOf(t), good: 'customer' }), true);
  assert.equal(dirtyOf(t, { ...formOf(t), papers: ['protocol'] }), true);
  assert.deepEqual(contentOf(t, { ...formOf(t), papers: ['conformity'] }).finish, { good: 'stock', papers: ['conformity'] });
  assert.equal('finish' in contentOf(t, { ...formOf(t), start: 'none' }), false);
});

test('Start und Schritte zählen; Leerraum am Rand eines Schritts nicht (E10a)', () => {
  const step = { what: 'Demontieren', text: '', who: ['Bauen'], where: 'here', sometimes: false, documents: [], checks: [], uses: [] };
  const t = { name: 'A', draft: { start: { pieces: 'existing' }, billing: 'none', steps: [step] } };
  assert.equal(dirtyOf(t, formOf(t)), false);
  assert.equal(dirtyOf(t, { ...formOf(t), start: 'new' }), true);
  assert.equal(dirtyOf(t, { ...formOf(t), steps: [{ ...step, what: ' Demontieren ' }] }), false);
  assert.equal(dirtyOf(t, { ...formOf(t), steps: [{ ...step, sometimes: true }] }), true);
  assert.equal(dirtyOf(t, { ...formOf(t), steps: [] }), true);
  assert.deepEqual(contentOf(t, { ...formOf(t), steps: [{ ...step, what: ' X ' }] }).steps[0].what, 'X');
});

test('Prüfpunkte: nur die Teile ihrer Form, «wenn nicht gut» nur mit Soll (E11)', () => {
  const yes = { ...emptyCheck(), ask: ' Naht i. O.? ', form: 'yesno', by: 'other', photo_ok: true, if_bad: 'block', unit: 'mm' };
  assert.deepEqual(checkOut(yes), { ask: 'Naht i. O.?', form: 'yesno', by: 'other', photo_ok: true, expect: null, sample: 1 });
  assert.equal(hasSoll(yes), false);
  const soll = { ...yes, expect: true, if_bad: 'rework', rework_max: '2', sample: '5' };
  assert.deepEqual(checkOut(soll), { ask: 'Naht i. O.?', form: 'yesno', by: 'other', photo_ok: true, expect: true,
    if_bad: 'rework', rework_max: 2, sample: 5 });
  const nr = { ...emptyCheck(), ask: 'Bohrung', form: 'number', by: 'doer', photo_ok: true, nominal: '12', plus: '0.1', unit: 'mm' };
  assert.deepEqual(checkOut(nr), { ask: 'Bohrung', form: 'number', by: 'doer', photo_ok: false, nominal: '12', minus: null,
    plus: '0.1', unit: 'mm', if_bad: null, sample: 1 });
  assert.equal(checkOut({ ...nr, meter: true }).meter, true);                    // E14: der Zählerstand, nur an einer Zahl
  assert.equal('meter' in checkOut({ ...nr, form: 'text', meter: true }), false);
  assert.deepEqual(checkOut({ ...emptyCheck(), ask: 'Bild', form: 'photo', by: 'doer' }),
    { ask: 'Bild', form: 'photo', by: 'doer', photo_ok: false });
});

test('Ein Prüfpunkt mehr ist eine Änderung; gelesen wie gespeichert ist keine (E11)', () => {
  const check = { ask: 'Naht', form: 'yesno', by: 'doer', photo_ok: false, expect: true, if_bad: 'block', sample: 1 };
  const step = { what: 'Schweissen', text: '', who: ['Schweissen'], where: 'here', sometimes: false, documents: [], checks: [check] };
  const t = { name: 'A', draft: { start: { pieces: 'new' }, billing: 'none', steps: [step] } };
  assert.equal(dirtyOf(t, formOf(t)), false);
  assert.deepEqual(contentOf(t, formOf(t)).steps[0].checks, [check]);
  const f = formOf(t);
  assert.equal(dirtyOf(t, { ...f, steps: [{ ...f.steps[0], checks: [] }] }), true);
});

test('«Womit» (E12): leere Menge heisst Betriebsmittel, eine Änderung zählt, Zahlen bleiben Text', () => {
  assert.deepEqual(useOut({ article: 100000123, quantity: ' 0.4 ' }), { article: 100000123, quantity: '0.4' });
  assert.deepEqual(useOut({ article: 100000124, quantity: '' }), { article: 100000124, quantity: null });
  const step = { what: 'Schweissen', text: '', who: ['Schweissen'], where: 'here', sometimes: false, documents: [], checks: [],
    uses: [{ article: 100000123, quantity: '0.4' }] };
  const t = { name: 'A', draft: { start: { pieces: 'none' }, billing: 'none', steps: [step] } };
  assert.equal(formOf(t).steps[0].uses[0].quantity, '0.4');
  assert.equal(dirtyOf(t, formOf(t)), false);
  assert.equal(dirtyOf(t, { ...formOf(t), steps: [{ ...formOf(t).steps[0], uses: [] }] }), true);
  // Gegenprobe: ohne «uses» im Entwurf bleibt die Liste leer, nie undefined.
  assert.deepEqual(formOf({ name: 'B', draft: { steps: [{ what: 'X' }] } }).steps[0].uses, []);
});

test('welche Fassung gilt: nie die jüngste, solange sie auf die zweite Person wartet (T9)', () => {
  assert.equal(versionsText([{ n: 1, state: 'replaced' }, { n: 2, state: 'valid' }]), 'Fassung 2 gilt.');
  assert.equal(versionsText([{ n: 1, state: 'valid' }, { n: 2, state: 'waiting' }]),
    'Fassung 1 gilt. Fassung 2 wartet auf die Bestätigung einer anderen Person mit «Konstruieren».');
});
