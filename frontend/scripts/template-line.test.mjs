import assert from 'node:assert/strict';
import { test } from 'node:test';
import { load } from './lib/source.mjs';

const { templateLine } = await load('lib/template-line.ts', {});
const step = (what, more = {}) => ({ what, text: '', who: ['Bauen'], where: 'here', sometimes: false, documents: [], checks: [], uses: [], ...more });
const form = (more = {}) => ({ name: 'Kran', start: 'new', billing: 'at_end', percent: '', steps: [step('Zuschneiden')], good: 'customer', papers: [], ...more });
const kinds = (f) => templateLine(form(f)).map((p) => p.kind).join(' ');

test('Die Verrechnung sieht man an den Geldpunkten – alle vier und noch keine', () => {
  assert.equal(kinds({ billing: 'none' }), 'step out');
  assert.equal(kinds({ billing: null }), 'step out');
  assert.equal(kinds({}), 'step out invoice paid');
  assert.equal(kinds({ billing: 'offer' }), 'offer step out invoice paid');
  assert.equal(kinds({ billing: 'deposit', percent: '40' }), 'offer deposit step out invoice paid');
  assert.equal(kinds({ start: 'none', steps: [] }), 'invoice paid');
});

test('Aufhalten: das Ja und die Anzahlung, sonst nichts', () => {
  const l = templateLine(form({ billing: 'deposit', percent: '40' }));
  assert.deepEqual(l.filter((p) => p.lock).map((p) => [p.name, p.lock.word]), [['Offerte und Ja', 'zuerst Ja'], ['Anzahlung 40 %', 'zuerst bezahlt']]);
});

test('Was fehlt, steht am Punkt; sonst eine Tatsache', () => {
  const l = templateLine(form({ billing: 'deposit', good: null, steps: [step('', { who: [], sometimes: null }), step('Montieren', { where: 'customer', sometimes: true, checks: [{}, {}] })] }));
  assert.deepEqual(l.filter((p) => p.loud).map((p) => p.fact), ['Fehlt: Anteil in Prozent', 'Fehlt: Was, Wer kann das?, Immer oder manchmal?', 'Fehlt: Wohin gute Stücke gehen']);
  assert.equal(l.find((p) => p.name === 'Montieren').fact, 'Bauen, beim Kunden, manchmal, 2 Prüfpunkte');
});

test('Der Hinweis «Prüfung nicht zuletzt» steht neben dem letzten Schritt, nie auf der Linie', () => {
  const l = templateLine(form({ steps: [step('Schweissen'), step('Lackieren')] }), 'Nach der letzten Prüfung kommt noch «Lackieren».');
  assert.deepEqual(l.filter((p) => p.aside.length).map((p) => [p.name, p.aside[0].reason]), [['Lackieren', 'Nach der letzten Prüfung kommt noch «Lackieren».']]);
});
