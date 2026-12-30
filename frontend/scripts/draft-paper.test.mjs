/**
 * **Ein Papier unserer Vorlage steht im Entwurf ganz da** (Befund 29.12.2026: eine HTML-Datei aus einem Vorschlag zeigte nur
 * ein Symbol mit Dateinamen). Die Nummer kommt erst mit der Freigabe, die Marke dafür bleibt in der Datei.
 *
 *     node --test scripts/draft-paper.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const { draftPaper } = await load('lib/draft-paper.ts');

test('auf jeder Seite steht, dass die Nummer mit der Freigabe kommt', () => {
  const file = '<p><!--nr-->29.12.2026</p><p><!--nr-->29.12.2026</p>';
  const out = draftPaper(file);
  assert.equal(out.split('Nr. folgt mit «Freigeben»').length - 1, 2);
  assert.ok(!out.includes('<!--nr-->'));
});

test('ein Papier ohne eigene Nummer bleibt, wie es ist', () => {
  assert.equal(draftPaper('<p>Nr. 100000001</p>'), '<p>Nr. 100000001</p>');
});
