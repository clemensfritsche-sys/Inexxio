/**
 * ►►► **R83: kein altes Wort in der Oberfläche** (Zielbild Fassung 9, §7.5; Bauplan E0). ◄◄◄
 *
 * Die Kernwörter stehen EINMAL im Backend (`domain/words.py`) und kommen generiert hierher
 * (`lib/words.ts`, `scripts/dump_words`). Keine feste Zeichenkette und kein JSX-Text trägt ein
 * Wort aus `NEVER_WORDS` – die Ausnahmeliste ist seit E1 leer (der alte Kern ist entfernt).
 * Kommentare zählen nicht. Das Backend prüft dasselbe (`tests/test_woerterbuch.py`).
 *
 *     node --test scripts/words.test.mjs
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { files, find, line, load, parse, ts } from './lib/source.mjs';

/** Datei → warum sie noch ein altes Wort tragen darf. **Leer seit E1** (der alte Kern ist weg);
 *  ein neuer Eintrag braucht einen Grund, der hier steht. */
const EXCEPTIONS = {};

const { NEVER_WORDS, ALLOWED_PHRASES } = await load('lib/words.ts');
const escape = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
/** Wortanfang, auch gebeugt und zusammengesetzt («Instanzen», «Kompetenzen») – wie im Backend. */
const NEVER = new RegExp(
  `(?<![\\p{L}\\p{N}_-])(?:${NEVER_WORDS.map(escape).join('|')})[\\p{L}\\p{N}_]*`, 'gu');

/** Die verbotenen Wörter in einem Text (das Feld «Los / Charge-Nr.» ausgenommen). */
function forbiddenIn(text) {
  const rest = ALLOWED_PHRASES.reduce((t, p) => t.split(p).join(''), text);
  return rest.match(NEVER) ?? [];
}

/** Jede feste Zeichenkette und jeder JSX-Text mit einem verbotenen Wort: «Zeile: Wörter». */
function oldWords(sf) {
  const texts = find(sf, (n) => ts.isStringLiteral(n) || ts.isNoSubstitutionTemplateLiteral(n)
    || ts.isTemplateHead(n) || ts.isTemplateMiddle(n) || ts.isTemplateTail(n) || ts.isJsxText(n));
  return texts.flatMap((n) => {
    const found = forbiddenIn(n.text);
    return found.length ? [`${line(n)}: ${found.join(', ')}`] : [];
  });
}

test('kein altes Wort ausserhalb der Ausnahmeliste – das Wort kommt aus lib/words', () => {
  const bad = files().filter((rel) => !(rel in EXCEPTIONS))
    .flatMap((rel) => oldWords(parse(rel)).map((f) => `${rel}:${f}`));
  assert.deepEqual(bad, [], `Ein altes Wort (domain/words.NEVER):\n${bad.join('\n')}`);
});

test('die Ausnahmeliste verrottet nicht – jede Datei gibt es und trägt noch ein altes Wort', () => {
  const all = new Set(files());
  const stale = Object.keys(EXCEPTIONS).filter((rel) => !all.has(rel) || !oldWords(parse(rel)).length);
  assert.deepEqual(stale, [], `Aus der Ausnahmeliste streichen: ${stale.join(', ')}`);
});

test('der Wächter erkennt seine Bug-Form', () => {
  assert.ok(NEVER_WORDS.includes('Instanz'), 'NEVER_WORDS leer gelesen – der Wächter wäre blind.');
  const sample = parse(`// Instanz im Kommentar zählt nicht
    const a = 'Zwei Einzelinstanzen';
    const b = <p>Kompetenzen</p>;
    const c = \`Los / Charge-Nr. \${x}\`;`, { text: true });
  assert.deepEqual(oldWords(sample), ['2: Einzelinstanzen', '3: Kompetenzen']);
});
