/**
 * ►►► **Was kommt und geht, Woche für Woche** (`lib/money-weeks`, Kachelseite 23.12.2026). ◄◄◄ Bug-Form: eine Rechnung, die
 * in keiner Säule steht (die Summe stimmt dann nicht), oder zwei Währungen in einer Zahl.
 *
 *     node --test scripts/money-weeks.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const { moneyWeeks, WEEKS } = await load('lib/money-weeks.ts', {});
const TODAY = '2027-03-16';
const bill = (due, open, more = {}) => ({ due, open: String(open), currency: 'CHF', overdue: due < TODAY, ...more });
const at = (weeks, side) => weeks.filter((w) => w[side]).map((w) => `${w.key}:${w[side]}`);

test('jede Rechnung steht genau einmal: überfällig, in ihrer Woche oder später', () => {
  const rows = [bill('2027-01-01', 1), bill(TODAY, 2), bill('2027-03-22', 4), bill('2027-03-23', 8), bill('2027-04-19', 16), bill('2027-04-20', 32), bill('2028-01-01', 64)];
  const weeks = moneyWeeks(rows, [], 'CHF', TODAY);
  assert.equal(weeks.length, WEEKS + 2);
  assert.deepEqual(at(weeks, 'in'), ['over:1', 'w0:6', 'w1:8', 'w4:16', 'later:96']);
});

test('überfällig sagt der Server, nicht das Datum', () => {
  assert.deepEqual(at(moneyWeeks([], [bill('2027-03-10', 5, { overdue: false })], 'CHF', TODAY), 'out'), ['w0:5']);
});

test('eine andere Währung zählt nie mit', () => {
  assert.deepEqual(at(moneyWeeks([bill('2027-03-20', 5, { currency: 'EUR' })], [], 'CHF', TODAY), 'in'), []);
});
