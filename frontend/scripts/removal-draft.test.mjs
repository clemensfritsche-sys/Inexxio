// **Der Ausbau im Entwurf** (`lib/removal-draft.ts`, E14): leer = alles, Komma wird Punkt, eine leere Zeile zählt nicht.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { NO_REMOVALS, removalsOf, removalsOut } from '../src/lib/removal-draft.ts';

test('nichts gewählt ist nichts', () => {
  assert.deepEqual(removalsOut(NO_REMOVALS), []);
  assert.deepEqual(removalsOut({ uses: {}, extras: [{ article: null, count: '3' }] }), []);
});

test('Entnahmen mit und ohne Menge, nie erfasste Teile mit Anzahl', () => {
  assert.deepEqual(removalsOut({ uses: { 7: '', 9: ' 0,5 ' }, extras: [{ article: 100000200, count: '' }, { article: 100000201, count: '2' }] }), [
    { use: 7 }, { use: 9, quantity: '0.5' }, { article: 100000200, count: 1 }, { article: 100000201, count: 2 }]);
});

test('ein Vorschlag kommt an und geht gleich wieder hinaus', () => {
  const removals = [{ use: 7 }, { use: 9, quantity: '0.5' }, { article: 100000200, count: 2 }];
  assert.deepEqual(removalsOut(removalsOf({ removals })), removals);
  assert.deepEqual(removalsOf(null), NO_REMOVALS);
});
