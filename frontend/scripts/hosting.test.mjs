/**
 * ►►► **Eine abgelegte Datei öffnet sich nie mit Skripten** – auch über unsere Adresse nicht. ◄◄◄
 *
 * Das Backend schickt ein HTML-Papier mit `sandbox`; Firebase Hosting ersetzt die Kopfzeile aber durch die eigene
 * (`firebase.json`), und die Regel der Website erlaubt Skripte. Darum haben abgelegte Dateien ihre eigene – und sie steht NACH der allgemeinen: die letzte gewinnt.
 *
 *     node --test scripts/hosting.test.mjs
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const config = JSON.parse(readFileSync(new URL('../../firebase.json', import.meta.url), 'utf8'));
/** Das Muster aller abgelegten Dateien – aus dem einen Weg des Backends (`api.attachmentBlob`), nicht von Hand. */
const FILES = '/api/v1/attachments/{token}'.replace('{token}', '**');

/** Die Richtlinie, die für eine abgelegte Datei gilt – `null`, wenn die der Website gewinnt. */
function policy(blocks) {
  const has = (b) => b.headers.some((h) => h.key === 'Content-Security-Policy');
  const last = blocks.filter((b) => has(b) && (b.source === '**' || b.source === FILES)).at(-1);
  if (last?.source !== FILES) return null;
  const value = last.headers.find((h) => h.key === 'Content-Security-Policy').value;
  return Object.fromEntries(value.split(';').map((d) => d.trim().split(/\s+/)).map(([k, ...v]) => [k, v.join(' ')]));
}

test('eine abgelegte Datei führt keine Skripte aus und schickt nichts weg', () => {
  const rule = policy(config.hosting.headers);
  assert.ok(rule, `firebase.json: «${FILES}» braucht eine eigene Richtlinie nach «**»`);
  assert.equal(rule['default-src'], "'none'");
  assert.equal(rule['form-action'], "'none'");
  for (const k of ['script-src', 'script-src-elem', 'script-src-attr', 'connect-src', 'object-src', 'frame-src']) {
    assert.ok(!(k in rule) || rule[k] === "'none'", `${k} darf hier nichts erlauben`);
  }
});

test('eine abgelegte Datei bleibt nicht auf dem Gerät – die Kopfzeile des Schlosses ersetzt Hosting', () => {
  const own = config.hosting.headers.filter((b) => b.source === FILES).at(-1);
  assert.equal(own.headers.find((h) => h.key === 'Cache-Control')?.value, 'private, no-store');
});

test('der Wächter schlägt an, wenn die Regel fehlt oder vor der allgemeinen steht', () => {
  const blocks = config.hosting.headers;
  const own = blocks.filter((b) => b.source === FILES);
  const others = blocks.filter((b) => b.source !== FILES);
  assert.equal(policy(others), null);
  assert.equal(policy([...own, ...others]), null);
});
