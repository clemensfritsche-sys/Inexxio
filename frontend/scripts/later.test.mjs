/**
 * ►►► **«Anderer Tag» ist 09:00 in der Ortszeit** (`src/lib/later.ts`) – auch über die Zeitumstellung. ◄◄◄
 *
 *     node --test scripts/later.test.mjs
 */
process.env.TZ = 'Europe/Zurich';

import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import assert from 'node:assert/strict';
import ts from 'typescript';

const read = (name) => ts.transpileModule(readFileSync(fileURLToPath(new URL(`../src/lib/${name}.ts`, import.meta.url)), 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
}).outputText;
const url = (js) => `data:text/javascript;base64,${Buffer.from(js).toString('base64')}`;
const { LATER, dayAt, isExact, laterAt, laterDay } = await import(url(read('later').replace("'./when'", `'${url(read('when'))}'`)));

test('ein Tag gilt um 09:00, im Winter wie im Sommer', () => {
  assert.equal(dayAt('2027-01-15'), '2027-01-15T08:00:00.000Z');
  assert.equal(dayAt('2027-03-28'), '2027-03-28T07:00:00.000Z');   // der Tag der Umstellung
  assert.equal(dayAt('2027-04-15'), '2027-04-15T07:00:00.000Z');
});

test('ein genauer Zeitpunkt bleibt, wie er ist – sein Tag steht im Feld', () => {
  const at = '2027-04-15T12:30:00.000Z';
  assert.equal(laterAt(at), at);
  assert.equal(laterDay(at), '2027-04-15');
  assert.notEqual(at, dayAt(laterDay(at)));
  assert.equal(laterAt(dayAt('2027-04-15')), dayAt('2027-04-15'));
});

test('eine feste Zeit hat keinen Tag im Feld', () => {
  for (const l of LATER) {
    assert.equal(isExact(l.key), false);
    assert.equal(laterDay(l.key), '');
    assert.ok(new Date(laterAt(l.key)) > new Date());
  }
});
