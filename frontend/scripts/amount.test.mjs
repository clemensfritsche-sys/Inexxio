/**
 * ►►► **Ein Betrag im Feld** (R1 Punkt 6, Prüfung 3 und 4) – `amountShown` und `useField` gegen die echte Quelle
 * `form/use-field.ts` (mit der echten Formatier-Stelle `lib/utils.formatAmount`). ◄◄◄
 *
 * Wenn niemand tippt, steht der Betrag wie überall im ERP da («1'000.00»); getippt wird roh, die Eingabe liest
 * Apostroph und Komma. Das Verlassen ändert den Wert nie – ein Auto-Save speichert nicht noch einmal.
 *
 *     node --test scripts/amount.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const { amountShown, numericOnly, useField } = await load('components/form/use-field.ts', {
  '@/lib/lang': 'export const t = (s) => s;',
});
const { formatAmount } = await load('lib/utils.ts');

test('gezeigt mit Tausendertrennung und den Stellen der Währung – wie formatAmount', () => {
  for (const [raw, out] of [['1000', "1'000.00"], ['12.5', '12.50'], ['12.', '12.00'], ['.5', '0.50'],
    ['-3', '-3.00'], ['1234567.8', "1'234'567.80"], ['0', '0.00']]) {
    assert.equal(amountShown(raw, 2), out, raw);
    assert.equal(amountShown(raw, 2), formatAmount(raw, 2), `${raw}: EINE Formatier-Stelle`);
  }
  assert.equal(amountShown('1000', 0), "1'000");
});

test('leer, nur ein Minus und ohne feste Stellen bleibt es, wie es ist', () => {
  for (const raw of ['', ' ', '-', '.', 'abc']) assert.equal(amountShown(raw, 2), raw, JSON.stringify(raw));
  assert.equal(amountShown('12.5', true), '12.5');
});

test('die Eingabe liest das gezeigte Format wieder (Apostroph, Komma)', () => {
  assert.equal(numericOnly("1'000.00", { decimals: 2 }), '1000.00');
  assert.equal(numericOnly("1'000,5", { decimals: 2 }), '1000.5');
  assert.equal(numericOnly('1’250,75', { decimals: 2 }), '1250.75');
});

test('nur die Anzeige: ruhend formatiert, beim Tippen roh, das Verlassen ändert den Wert nie', () => {
  const seen = [];
  const focus = { editing: false, set: (e) => seen.push(['focus', e]) };
  const spec = { name: 'a', value: '1000', onChange: (v) => seen.push(['change', v]), decimals: 2, currency: 'CHF' };
  const resting = useField(spec, focus);
  assert.equal(resting.control.value, "1'000.00");
  resting.control.onFocus();
  assert.equal(useField(spec, { ...focus, editing: true }).control.value, '1000');
  resting.control.onBlur();
  // Gegenprobe der Bug-Form: ein Verlassen, das den Wert setzt, löste ein zweites Auto-Save aus.
  assert.deepEqual(seen, [['focus', true], ['focus', false]], 'kein onChange beim Verlassen');
  resting.control.onChange({ target: { value: "1'000.50" } });
  assert.deepEqual(seen.at(-1), ['change', '1000.50']);
});

test('ohne Währung bleibt ein Zahlenfeld, wie es ist', () => {
  const plain = useField({ name: 'a', value: '1000', onChange: () => {}, decimals: 2 }, { editing: false, set: () => {} });
  assert.equal(plain.control.value, '1000');
  assert.equal(plain.control.onBlur, undefined);
});
