// Ein Papier wird am Handy als Ganzes verkleinert, nie über `zoom`: Safari liesse die Zeilen ineinanderlaufen.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { load } from './lib/source.mjs';

const A4 = readFileSync(new URL('../../backend/app/services/a4.py', import.meta.url), 'utf8');

test('das Blatt füllt jede Breite genau, der Rahmen löst die Verkleinerung des Papiers nie aus', async () => {
  const { paperFit, PAPER_WIDTH } = await load('lib/paper-fit.ts');
  const steps = [...A4.matchAll(/max-width:(\d+)px\)\{\.sheet\{zoom/g)].map((m) => Number(m[1]));
  assert.ok(steps.length > 0, 'das Papier verkleinert sich nicht mehr selbst – dieser Wächter ist hinfällig');
  assert.ok(PAPER_WIDTH > Math.max(...steps) && PAPER_WIDTH >= (210 / 25.4) * 96 + 32);
  for (const room of [320, 360, 375, 390, 412, 430, 768, 825, 826, 880]) {
    const { width, scale } = paperFit(room);
    assert.ok(Math.abs(width * scale - room) < 0.01, `${room}: ${width * scale}`);
    assert.ok(width > Math.max(...steps) && scale <= 1, `${room}: Rahmen ${width}, Faktor ${scale}`);
  }
  assert.equal(paperFit(880).scale, 1, 'nie vergrössert');
  assert.deepEqual(paperFit(0), { width: PAPER_WIDTH, scale: 1 }, 'noch ohne Platz gemessen');
});
