/**
 * ►►► **Kennungen: gruppiert gezeigt, ohne Abstände gespeichert, gesucht und kopiert** (U56). ◄◄◄
 *
 * Bug-Formen: «100 000 216» fand nichts, weil die Suche den Text wörtlich nahm · die IBAN stand als ein Wort ohne
 * Halt · beim Einfügen mitten in der IBAN sprang die Schreibmarke ans Ende · eine Lücke liess sich nicht löschen.
 *
 *     node --test scripts/ident.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { files, find, line, load, parse, read, ts } from './lib/source.mjs';

const id = await load('lib/ident.ts', {});
const NB = '\u00a0';

test('eine Nummer im Text wird zu Dreiergruppen – die Fassung bleibt, anderes bleibt', () => {
  assert.deepEqual(id.identParts('Stück 100000216 ist gesperrt.'), ['Stück ', ['100', '000', '216'], ' ist gesperrt.']);
  assert.deepEqual(id.identParts('100000216-3'), [['100', '000', '216-3']]);
  assert.deepEqual(id.identParts('100000216, 100000217'), [['100', '000', '216'], ', ', ['100', '000', '217']]);
  assert.deepEqual(id.identParts('«100000216»'), ['«', ['100', '000', '216'], '»']);
  for (const other of ['1000002161', 'CHE-109322551', '000000216', "100000216'000", '100000216.50', '012345678', 'x100000216', 'IMG_100000216.jpg'])
    assert.deepEqual(id.identParts(other), [other], other);
});

test('eine IBAN im Text wird zu Vierergruppen – kompakt oder schon gruppiert, ohne das Wort danach', () => {
  const groups = ['CH93', '0076', '2011', '6238', '5295', '7'];
  assert.deepEqual(id.identParts('CH9300762011623852957'), [groups]);
  assert.deepEqual(id.identParts('Das Konto CH93 0076 2011 6238 5295 7 gehört uns.'), ['Das Konto ', groups, ' gehört uns.']);
  assert.deepEqual(id.identParts('AT61 1904 3002 3457 3201 EUR').at(-1), ' EUR');
  assert.deepEqual(id.identParts('DE89370400440532013000')[0].at(-1), '00');
  // Bug-Form: der Betrag dahinter zählte mit, und eine Kalenderwoche galt als IBAN.
  assert.deepEqual(id.identParts('AT61 1904 3002 3457 3201 1500 EUR').at(-1), ' 1500 EUR');
  for (const other of ['DN50 ROHR MUFF 2026', 'KW52 2026 8000', 'CH00 0076 2011 6238 5295 7']) assert.deepEqual(id.identParts(other), [other]);
});

test('kopiert wird ohne Abstände: die Stücke einer Kennung ergeben sie genau', () => {
  for (const t of ['Stück 100000216-3', 'CH9300762011623852957'])
    assert.equal(id.identParts(t).flat().join(''), t);
  // Bug-Form: ein Abstand als Zeichen im Text – er käme mit in die Zwischenablage.
  const jsx = parse('components/erp/ident-text.tsx');
  assert.deepEqual(find(jsx, (n) => ts.isStringLiteral(n) && /^[\s\u00a0\u202f]+$/.test(n.text)), []);
  assert.ok(/\.ix-id > \* \+ \* \{ margin-left:/.test(read('app/globals.css')), 'der Abstand steht im CSS');
});

test('die Suche findet beide Formen, auch eingefügt', () => {
  for (const q of ['100 000 216', '100000216', `100${NB}000${NB}216`, '100\u202f000\u202f216', "100'000'216", '100’000’216', ' 100.000.216 '])
    assert.equal(id.plainNr(q), '100000216', q);
  assert.equal(id.plainNr('100 000 216-3'), '100000216-3');
  assert.ok(id.identMatch('Heukran Auftrag 100000216', '000 216'));
  assert.ok(id.identMatch('Heukran Auftrag 100000216', 'heukran'));
  assert.ok(id.identMatch('Kran 12 500', '12 500'));                 // was wörtlich dasteht, bleibt findbar
  assert.equal(id.plainNr('Kran 12 500'), 'Kran 12 500');
  assert.ok(!id.identMatch('Heukran 100000216', '100 000 217'));
  // Bug-Form: «10 000» (kg) steckte als «10000» in jeder Nummer – die Suche zeigte alles.
  assert.ok(!id.identMatch('Heukran Auftrag 100000216', '10 000'));
  assert.equal(id.plainNr('10-2'), '10-2');
});

test('B14: eine getippte Objektnummer – neun Ziffern im Kreis, mit oder ohne Trennzeichen', () => {
  assert.equal(id.typedNumber("100'000'248"), 100000248);
  assert.equal(id.typedNumber(' 100 000 248 '), 100000248);
  assert.equal(id.typedNumber('100.000.248'), 100000248);
  assert.equal(id.typedNumber('100000000'), null);
  assert.equal(id.typedNumber('10000024'), null);
  assert.equal(id.typedNumber('Schraube 100000248'), null);
});

test('IBAN tippen: die Marke bleibt hinter ihrem Zeichen', () => {
  const at = (before, raw, caret, kind) => { const r = id.typeIban(before, raw, caret, kind); return [id.groupIban(r.value), r.caret]; };
  assert.deepEqual(at('CH93', 'CH930', 5, 'insertText'), ['CH93 0', 6]);
  assert.deepEqual(at('CH930076', 'CH9X3 0076', 4, 'insertText'), ['CH9X 3007 6', 5]);
  assert.deepEqual(at('', 'ch93-0076 2011 6238 5295 7', 26, 'insertFromPaste'), ['CH93 0076 2011 6238 5295 7', 26]);
  assert.deepEqual(at('CH930076', 'CH930076', 4, 'deleteContentBackward'), ['CH90 076', 3]);   // Rücktaste am Abstand
  assert.deepEqual(at('CH930076', 'CH930076', 4, 'deleteContentForward'), ['CH93 076', 4]);
  assert.deepEqual(at('CH930076', 'CH93 007', 8, 'deleteContentBackward'), ['CH93 007', 8]);
  assert.equal(id.typeIban('', 'CH93 0076', 9).value, 'CH930076');                              // gespeichert ohne Abstände
});

/** Wer eine Nummer selbst auffüllt oder gruppiert, baut die Form nach. */
const homemade = (sf) => find(sf, (n) => ts.isCallExpression(n) && ts.isPropertyAccessExpression(n.expression)
  && ((n.expression.name.text === 'padStart' && n.arguments[0]?.getText() === '9')
    || (n.expression.name.text === 'replace' && /\(?\.\{4\}|\\d\{3\}\)\(\?=/.test(n.arguments[0]?.getText() ?? ''))));

test('die Form einer Kennung steht an einer Stelle', () => {
  const bad = files('.').filter((f) => f !== 'lib/utils.ts' && f !== 'lib/ident.ts')
    .flatMap((f) => homemade(parse(f)).map((n) => `${f}:${line(n)}`));
  assert.deepEqual(bad, []);
  assert.equal(homemade(parse("String(x).padStart(9, '0'); y.replace(/(.{4})(?=.)/g, '$1 ');", { text: true })).length, 2);
});

test('ein Telefon findet man in jeder Schreibweise, eine kurze Zahl ist keines', () => {
  for (const q of ['079 123 45 67', '+41791234567', '0041 79 123 4', '123 45 67', '+41 (0)79 123 45 67']) {
    assert.ok(id.phoneMatch('+41 79 123 45 67', q), q);
  }
  // Bug-Form: «00787» oder fünf Ziffern trafen irgendeine Telefonnummer.
  for (const q of ['00787', '0079123', '12345', '', 'Halle 1234567']) {
    assert.equal(id.phoneCore(q), '', q);
    assert.ok(!id.phoneMatch('+41 79 007 87 12', q), q);
  }
  assert.ok(!id.phoneMatch(null, '079 123 45 67') && !id.phoneMatch('+41 79 765 43 21', '079 123 45 67'));
});
