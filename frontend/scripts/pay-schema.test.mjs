/**
 * ►►► **Die Felder des Lohns sind die des Backends** – `src/lib/pay-schema.ts` ist aus
 * `backend/openapi.json` erzeugt (`scripts/pay-schema.mjs`) und aktuell. ◄◄◄
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { TARGET, build } from './pay-schema.mjs';

const openapi = JSON.parse(readFileSync(resolve(import.meta.dirname, '../../backend/openapi.json'), 'utf8'));

test('pay-schema.ts ist aus der openapi.json erzeugt und aktuell', () => {
  assert.equal(readFileSync(TARGET, 'utf8'), build(openapi),
    'src/lib/pay-schema.ts ist veraltet – npm run generate:types');
});

test('jedes Feld trägt die Beschreibung des Backends (sonst wäre der Hover leer)', () => {
  const out = build(openapi);
  assert.doesNotMatch(out, /"description": ""/);
});

test('der Wächter schlägt an, wenn ein Feld im Backend dazukommt', () => {
  const changed = structuredClone(openapi);
  changed.components.schemas.Rates.properties.neu = { type: 'string', description: 'Neu.' };
  assert.notEqual(build(changed), readFileSync(TARGET, 'utf8'));
});
