/**
 * ►►► **Ein Betrag nach dem Verlassen** (R1 Punkt 6) – `settleAmount` gegen die echte Quelle `form/use-field.ts`. ◄◄◄
 *
 * «1000» wird «1000.00», leer bleibt leer, nichts wird gerundet; ohne feste Stellenzahl bleibt der Text.
 *
 *     node --test scripts/amount.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const { settleAmount, useField } = await load('components/form/use-field.ts', {
  '@/lib/lang': 'export const t = (s) => s;',
});

test('aufgefüllt auf die Stellen der Währung', () => {
  for (const [raw, out] of [['1000', '1000.00'], ['12.5', '12.50'], ['12.', '12.00'], ['.5', '0.50'],
    ['-3', '-3.00'], ['320.00', '320.00'], ['0', '0.00']]) {
    assert.equal(settleAmount(raw, 2), out, raw);
  }
});

test('leer, nur ein Minus und ohne feste Stellen bleibt es, wie es ist', () => {
  for (const raw of ['', ' ', '-', '.']) assert.equal(settleAmount(raw, 2), raw, JSON.stringify(raw));
  assert.equal(settleAmount('12.5', true), '12.5');
  assert.equal(settleAmount('12', 0), '12');
});

test('das Feld füllt beim Verlassen auf – nur ein Betrag (`currency`)', () => {
  const seen = [];
  const f = useField({ name: 'a', value: '1000', onChange: (v) => seen.push(v), decimals: 2, currency: 'CHF' });
  f.control.onBlur();
  assert.deepEqual(seen, ['1000.00']);
  const plain = useField({ name: 'a', value: '1000', onChange: () => {}, decimals: 2 });
  assert.equal(plain.control.onBlur, undefined);
});
