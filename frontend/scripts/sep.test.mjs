/**
 * ►►► **R1b: ein Trennzeichen – kein «·» in der Oberfläche** (Inhaber 21.12.2026). ◄◄◄
 *
 * Was nebeneinander steht (Nummer | Datum, Art | Name, Wer | Wann), trennt `SEP` aus `lib/words`
 * (generiert aus `domain/words.SEP`, « | »; `joined` lässt Leeres weg); eine Aufzählung von
 * Möglichkeiten im Satz trennt das Komma, zuletzt «oder». Keine feste Zeichenkette und kein
 * JSX-Text trägt den Mittelpunkt «·» – auch nicht die generierten Wörter (`lib/vocab.ts`,
 * `lib/status-catalog.ts`; die Beschreibungen in `lib/pay-schema.ts` stehen als Hover am Feld)
 * und keine Übersetzung (`src/i18n/*.json`). Kommentare zählen nicht. Das Backend prüft dasselbe
 * (`tests/test_kein_punkt.py`), die Website `scripts/check-site.mjs`.
 *
 *     node --test scripts/sep.test.mjs
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { files, find, line, load, parse, SRC, ts } from './lib/source.mjs';

const DOT = '·';
/** Generiert, aber sichtbar – `files()` lässt sie aus, dieser Wächter nicht. */
const GENERATED_SHOWN = ['lib/vocab.ts', 'lib/status-catalog.ts'];

/** Jede feste Zeichenkette und jeder JSX-Text mit «·»: «Zeile: Text». */
function dots(sf) {
  const texts = find(sf, (n) => ts.isStringLiteral(n) || ts.isNoSubstitutionTemplateLiteral(n)
    || ts.isTemplateHead(n) || ts.isTemplateMiddle(n) || ts.isTemplateTail(n) || ts.isJsxText(n));
  return texts.filter((n) => n.text.includes(DOT)).map((n) => `${line(n)}: ${n.text.trim().slice(0, 60)}`);
}

test('kein «·» in der Oberfläche – nebeneinander SEP aus lib/words, aufgezählt mit Komma und «oder»', () => {
  const bad = [...files(), ...GENERATED_SHOWN].flatMap((rel) => dots(parse(rel)).map((f) => `${rel}:${f}`));
  assert.deepEqual(bad, [], `Ein «·» (nimm SEP bzw. joined aus lib/words):\n${bad.join('\n')}`);
});

test('kein «·» in einer Übersetzung', () => {
  const dir = resolve(SRC, 'i18n');
  const bad = readdirSync(dir).filter((f) => f.endsWith('.json')).flatMap((f) =>
    Object.entries(JSON.parse(readFileSync(resolve(dir, f), 'utf8')))
      .filter(([k, v]) => `${k}${v}`.includes(DOT)).map(([k]) => `i18n/${f}: ${k}`));
  assert.ok(readdirSync(dir).length > 0, 'Keine Übersetzung gelesen – der Wächter wäre blind.');
  assert.deepEqual(bad, [], `Ein «·» in einer Übersetzung:\n${bad.join('\n')}`);
});

test('das Trennzeichen kommt aus dem Backend', async () => {
  const { SEP, joined } = await load('lib/words.ts');
  assert.equal(SEP, ' | ');
  assert.equal(joined(['Rechnung', '', null, 'Muster']), 'Rechnung | Muster');
});

test('der Wächter erkennt seine Bug-Form', () => {
  const sample = parse(`// Art · Name im Kommentar zählt nicht
    const a = 'Art · Name';
    const b = <p>{x} · {y}</p>;
    const c = \`\${x} · \${y}\`;
    const d = <p>{x}{SEP}{y}</p>;`, { text: true });
  assert.deepEqual(dots(sample).map((s) => s.split(':')[0]), ['2', '3', '4']);
});
