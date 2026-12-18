/**
 * ►►► **R83: kein altes Wort in der Oberfläche** (Zielbild Fassung 9, §7.5; Bauplan E0). ◄◄◄
 *
 * Die Kernwörter stehen EINMAL im Backend (`domain/words.py`) und kommen generiert hierher
 * (`lib/words.ts`, `scripts/dump_words`). Keine feste Zeichenkette und kein JSX-Text trägt ein
 * Wort aus `NEVER_WORDS` – ausser in den Dateien der Ausnahmeliste: dem alten Kern, den E1
 * entfernt, und den wenigen bleibenden Stellen, die heute noch ein altes Wort tragen. **E1 leert
 * die Liste.** Kommentare zählen nicht. Das Backend prüft dasselbe (`tests/test_woerterbuch.py`).
 *
 *     node --test scripts/words.test.mjs
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { files, find, line, load, parse, ts } from './lib/source.mjs';

const KERN = 'alter Kern – E1 entfernt die Datei';
/** Datei → warum sie heute noch ein altes Wort trägt. */
const EXCEPTIONS = {
  'components/erp/beleg/goods.tsx': KERN,
  'components/erp/capture-work.tsx': KERN,
  'components/erp/definition-lines.tsx': KERN,
  'components/erp/flow-column.tsx': KERN,
  'components/erp/instance-detail.tsx': KERN,
  'components/erp/process-designer.tsx': KERN,
  'components/erp/step-frame.tsx': KERN,
  'components/erp/stock-view.tsx': KERN,
  'components/erp/unit-number.tsx': KERN,
  'components/erp/unit-numbers.tsx': KERN,
  'components/erp/article-detail.tsx': KERN,
  'lib/article.ts': KERN,
  'app/(erp)/erp/page.tsx': 'Feed-Typ «Instanzen» – E1 nimmt den Kern aus dem Feed',
  'lib/use-feed-lists.ts': 'Feed-Typ «Instanzen» – E1',
  'lib/erp-record.ts': 'Typ «Instanz» – E1',
  'components/erp/detail-frame.tsx': 'Zeichen für Einzelinstanzen – E1',
  'lib/record-status.ts': 'Instanz-Art «Charge» – E1',
  'components/erp/competences.tsx': '«Kompetenzen» → «Fähigkeiten» (E1/E2)',
};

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
