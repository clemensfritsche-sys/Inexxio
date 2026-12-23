// **Die Positionen eines Vorschlags im Entwurf eines Auftrags** (`lib/order-draft-lines.ts`) – nichts fällt still weg.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { keptRest, linesOf, linesOut, restOf } from '../src/lib/order-draft-lines.ts';

const LINE = { kind: 'goods', text: 'Kette', quantity: 2, unit: 'Stk', price: '40', tax_code: 'export', claim_piece: 100000300, origin: null };

test('was der Vorschlag sagt, geht hinaus – auch, was die Maske nicht als Feld hat', () => {
  const [line] = linesOf({ lines: [LINE, null] }, 'Stk');
  assert.deepEqual(restOf(line), ['Steuercode: export', 'Garantiefall am Stück: 100000300']);
  assert.deepEqual(linesOut([{ ...line, text: ' Kette 10 mm ', quantity: '' }]),
    [{ tax_code: 'export', claim_piece: 100000300, kind: 'goods', text: 'Kette 10 mm', quantity: '1', unit: 'Stk', price: '40' }]);
});

test('ohne Vorschlag keine Position; ein Wechsel der Art nimmt nur mit, was nicht zur Art gehört', () => {
  assert.deepEqual(linesOf(null, 'Stk'), []);
  assert.deepEqual(keptRest(linesOf({ lines: [LINE] }, 'Stk')[0]), { claim_piece: 100000300 });
});
