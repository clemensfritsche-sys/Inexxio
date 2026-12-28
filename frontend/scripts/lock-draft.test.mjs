/**
 * ►►► **Das Schloss aus einem Vorschlag kommt ganz im Entwurf an.** ◄◄◄
 *
 * Befund 09.12.2026: ein vertrauliches Dokument aus Claude (MCP) zeigte im Entwurf das Schloss
 * ohne Namen (`[]` = nur ich, aber ohne mich), und als JSON-Text (`"[…]"`, die Form der Route)
 * ging das Schloss still verloren – der Entwurf war offen.
 *
 *     node --test scripts/lock-draft.test.mjs
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const STUBS = {
  'lucide-react': 'export const LockKeyhole = () => null;',
  '@/components/erp/communication/people': 'export const People = () => null;',
  'react': 'export const createContext = () => ({}); export const useContext = () => null;',
};
const { withCreator } = await load('components/erp/lock.tsx', STUBS);
const { draftFrom } = await load('components/erp/capture/capture-context.ts', STUBS);

const me = { object_id: 100000005, name: 'Rita Beispiel' };
const doc = (viewers) => draftFrom({ id: 7, method: 'POST', path: '/api/v1/erp/documents',
  body: { art: 'Vertrag', name: 'X', ...(viewers === undefined ? {} : { viewers }) } });

test('wer anlegt, steht im zugesperrten Schloss – offen bleibt offen', () => {
  assert.deepEqual(withCreator([], me), [me]);
  const other = { object_id: 100000009, name: 'Lea' };
  assert.deepEqual(withCreator([other], me), [me, other]);
  assert.deepEqual(withCreator([me, other], me), [me, other]);
  assert.equal(withCreator(null, me), null);
});

test('das Schloss eines Vorschlags: Liste und JSON-Text, nie still offen', () => {
  assert.deepEqual(doc([100000009]).viewers, [100000009]);
  assert.deepEqual(doc('[100000009]').viewers, [100000009]);
  assert.deepEqual(doc('[]').viewers, []);
  assert.deepEqual(doc('kaputt').viewers, []);
  assert.equal(doc(undefined).viewers, null);
  assert.equal(doc('').viewers, null);
});

test('«Gültig bis» eines Vorschlags kommt im Entwurf an und fehlt nicht als «nicht übernommen»', () => {
  const d = draftFrom({ id: 7, method: 'POST', path: '/api/v1/erp/documents',
    body: { art: 'Vignette', name: '2027', valid_until: '2028-01-31' } });
  assert.equal(d.values.valid_until, '2028-01-31');
  assert.deepEqual(d.lost, []);
});
