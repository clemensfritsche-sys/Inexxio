/**
 * **Ein geplanter Vertrag ist nicht «Kein Vertrag»** (26.12.2026): die Kachel «Zeit» kannte nur den geltenden.
 *
 *     node --test scripts/contract-shown.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const { shownContract } = await load('lib/contract-shown.ts');
const c = (state, valid_from) => ({ state, valid_from });

test('der geltende, sonst der nächste geplante, sonst keiner', () => {
  const now = c('current', '2026-01-01'), next = c('planned', '2027-01-01'), later = c('planned', '2027-06-01');
  assert.equal(shownContract([next, now]), now);
  assert.equal(shownContract([later, next]), next);
  assert.equal(shownContract([c('ended', '2025-01-01'), next]), next);
  assert.equal(shownContract([c('ended', '2025-01-01'), c('replaced', '2024-01-01')]), undefined);
  assert.equal(shownContract([]), undefined);
});
