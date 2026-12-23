/**
 * ►►► **Was etwas anlegt, geht nie von selbst ein zweites Mal hinaus.** ◄◄◄
 *
 * Bug-Form: stirbt der Server nach dem Speichern (503, abgerissene Verbindung), schickte der Browser die Anfrage
 * still noch einmal – ein Scan lag doppelt im ERP, eine Zahlung wäre doppelt gebucht.
 *
 *     node --test scripts/repeat.test.mjs
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const { api } = await load('lib/api.ts', { '@/lib/feed': "export const DATA_CHANGED = 'data-changed';" });
globalThis.window = { dispatchEvent: () => {} };
globalThis.CustomEvent ??= class {};
api.backoff = async () => {};

/** Der Server antwortet der Reihe nach so (`null` = die Verbindung reisst ab). */
function server(...answers) {
  const seen = [];
  globalThis.fetch = async (url, init) => {
    seen.push(init?.method ?? 'GET');
    const a = answers[Math.min(seen.length, answers.length) - 1];
    if (a === null) throw new TypeError('Failed to fetch');
    const [status, body] = a;
    return { ok: status < 400, status, json: async () => { if (!body) throw new Error('kein JSON'); return body; }, clone() { return this; } };
  };
  return seen;
}

test('ein POST ohne Antwort geht nur einmal hinaus und sagt, dass man nachsehen soll', async () => {
  for (const lost of [null, [503], [502]]) {
    const seen = server(lost, [200, {}]);
    await assert.rejects(api.stopTalk(7), (e) => e.code === 'unsure' && /nachsehen/.test(e.message));
    assert.equal(seen.length, 1);
  }
});

test('sagt der Dienst selbst, warum es nicht ging, steht sein Satz da', async () => {
  server([503, { detail: 'Die Datei ist gerade nicht erreichbar.', code: 'unavailable' }]);
  await assert.rejects(api.stopTalk(7), /gerade nicht erreichbar/);
});

test('Lesen wird wiederholt, ein Wisch nie – was gilt, liest die Seite nach (U66, `lib/swipe`)', async () => {
  let seen = server(null, [503], [200, {}]);
  await api.getDocument(100000123);
  assert.equal(seen.length, 3);
  for (const answer of [null, [503]]) {
    seen = server(answer, [200, {}]);
    await assert.rejects(api.timeSwipe(100000005, 'in', 'k'));
    assert.equal(seen.length, 1);
  }
});
