/**
 * ►►► **Die Maske «Lieferantenrechnung buchen» kommt so gefüllt, wie der Server las und erkannte** (`order/bill-seed`). ◄◄◄
 *
 * Bug-Formen: der erkannte Lieferant blieb leer · die Kostenart des einen Lieferanten blieb am anderen stehen · ein
 * Satz «Bitte prüfen» verschwand, ohne dass jemand das Feld anfasste · ein Feld in einer Position fand der Sprung nicht.
 *
 *     node --test scripts/bill-seed.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const { seeded, withParty, doubtsLeft, spot, readOn } = await load('components/erp/order/bill-seed.ts');
const doc = (over = {}) => ({ object_id: 1, name: 'Hydro AG RE-7', read: { reference: 'RE-7', billed_on: '03.12.2026',
  currency: 'CHF', net_normal: '400.00', tax_normal: '32.40' }, doubts: {}, cost_kind: 'rent',
  supplier: { object_id: 9, name: 'Hydro AG', why: 'gleicher Name' }, ...over });

test('gelesen und erkannt steht alles da – Lieferant, Kostenart, Betrag, MWST', () => {
  const f = seeded(doc(), false);
  assert.deepEqual([f.party, f.costKind, f.day, f.lines.length, f.lines[0].price, f.taxes],
    [9, 'rent', '2026-12-03', 1, '400.00', { normal: '32.40' }]);
  assert.equal(seeded(doc(), true).costKind, '');                      // am Auftrag gibt es keine Kostenart
  const none = seeded(doc({ supplier: null, cost_kind: null, read: {} }), false);
  assert.deepEqual([none.party, none.costKind, none.lines[0].price], [null, '', '']);
});

test('ein gelesenes Datum steht, wie es gedruckt ist – der 5. Januar ist nie der 1. Mai', () => {
  assert.deepEqual(['05.01.2027', '2027-01-05', '21.12.2026', 'unlesbar', null].map(readOn),
    ['vom 05.01.2027', 'vom 05.01.2027', 'vom 21.12.2026', 'vom unlesbar', null]);
});

test('ein anderer Lieferant nimmt die vorgeschlagene Kostenart mit – eine selbst gewählte bleibt', () => {
  const f = seeded(doc(), false);
  assert.deepEqual(withParty(f, doc(), 5), { party: 5, costKind: '' });
  assert.deepEqual(withParty(f, doc(), 9), { party: 9 });
  assert.deepEqual(withParty({ ...f, costKind: 'goods' }, doc(), 5), { party: 5 });
});

test('«Bitte prüfen» bleibt, bis das Feld selbst angefasst ist', () => {
  const doubts = { lines: 'a', currency: 'b' };
  assert.equal(doubtsLeft(doubts, { number: 'x' }), doubts);
  assert.deepEqual(doubtsLeft(doubts, { lines: [] }), { currency: 'b' });
});

test('der Sprung findet das Feld einer Abweisung, sonst was es umschliesst', () => {
  const root = (...has) => ({ querySelector: (q) => has.find((h) => q.includes(`"${h}"`)) ?? null });
  assert.equal(spot(root('lines', 'lines.0'), 'lines.0.price'), 'lines.0');
  assert.equal(spot(root('taxes'), 'taxes.1.tax'), 'taxes');
  assert.equal(spot(root('party'), 'number'), null);
  assert.equal(spot(null, 'party'), null);
});
