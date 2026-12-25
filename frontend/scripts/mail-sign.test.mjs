/**
 * ►►► **Wer eine Nachricht sieht, steht vor ihrem Betreff** – «Nur du», «Nur du und Mia», «Vertraulich», sonst nichts. ◄◄◄
 *
 *     node --test scripts/mail-sign.test.mjs
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { load, read } from './lib/source.mjs';

const { signOf } = await load('lib/mail-sign.ts', {});
const me = { object_id: 1, name: 'Rita Beispiel' };
const mia = { object_id: 2, name: 'Mia Muster' };
const leo = { object_id: 3, name: 'Leo Probe' };
const word = (m, who = 1) => signOf(m, who)?.word ?? null;

test('alle sehen sie: kein Zeichen', () => {
  assert.equal(word({ personal: null, viewers: null }), null);
  assert.equal(word({}), null);
});

test('persönlich: die angemeldete Person heisst «du» und steht zuerst', () => {
  assert.equal(word({ personal: [me] }), 'Nur du');
  assert.equal(word({ personal: [mia, me] }), 'Nur du und Mia');
  assert.equal(word({ personal: [me, mia, leo] }), 'Nur du, Mia und Leo');
  assert.equal(word({ personal: [me, mia, leo, { object_id: 4, name: 'X Y' }] }), 'Nur du und 3 weitere');
  assert.equal(word({ personal: [mia] }), 'Nur Mia');
  assert.equal(word({ personal: [me] }, null), 'Nur Rita');
});

test('ein gesetztes Schloss ist «Vertraulich» – auch mit leerer Liste', () => {
  assert.equal(word({ viewers: [mia] }), 'Vertraulich');
  assert.equal(word({ viewers: [] }), 'Vertraulich');
  assert.equal(word({ personal: [me], viewers: [me] }), 'Nur du');
});

test('das Zeichen steht im Verlauf und in der Antwort', () => {
  for (const f of ['timeline', 'composer']) assert.match(read(`components/erp/communication/${f}.tsx`), /<MailSign m=/);
});
