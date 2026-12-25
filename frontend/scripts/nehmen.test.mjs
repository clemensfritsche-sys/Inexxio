/**
 * ►►► **«Nehmen» steht nur am Datensatz** (Zielbild R78, E10a). ◄◄◄
 *
 * Eine Aufgabe nimmt man dort, wo sie zu tun ist – am roten Zeichen der Stelle (`detail-frame.TodoChip`
 * → `TakeTask`). Der Feed und «Jetzt» zeigen nur, öffnen den Datensatz; nehmen kann man dort nicht.
 * Darum ruft genau EINE Datei `api.takeTask` (detail-frame), und `TakeTask` steht nie im Feed oder in «Jetzt».
 *
 *     node --test scripts/nehmen.test.mjs
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { calls, files, jsx, parse, ts } from './lib/source.mjs';

const HOME = 'components/erp/detail-frame.tsx';
const NEVER = ['components/erp/feed-panel.tsx', 'components/erp/now.tsx'];

/** Wo gegen die Regel genommen wird: Aufrufe von `takeTask` ausserhalb von HOME, `TakeTask` in NEVER. */
function offenders(name, sf) {
  const out = [];
  if (name !== HOME && calls(sf, (s) => s === 'takeTask' || s.endsWith('.takeTask')).length) out.push(`${name}: api.takeTask`);
  if (NEVER.includes(name) && jsx(sf, 'TakeTask').length) out.push(`${name}: <TakeTask>`);
  return out;
}

test('R78: nur der Datensatz nimmt eine Aufgabe', () => {
  const bad = files('.').filter((f) => /\.tsx?$/.test(f) && !f.startsWith('types/'))
    .flatMap((f) => offenders(f, parse(f)));
  assert.deepEqual(bad, []);
});

test('R78 Gegenprobe: ein «Nehmen» im Feed oder in «Jetzt» schlägt an', () => {
  const sample = parse('export const X = () => <TakeTask taskKey="a" />; api.takeTask("a");', { text: true });
  assert.equal(offenders('components/erp/now.tsx', sample).length, 2);
  assert.equal(offenders('components/erp/feed-panel.tsx', sample).length, 2);
  assert.equal(offenders(HOME, sample).length, 0);
});

test('R78: der Datensatz nimmt wirklich (der Wächter sieht den einen Aufruf)', () => {
  assert.equal(calls(parse(HOME), (s) => s.endsWith('.takeTask')).length, 1);
});

/** Wo eine Aufgabe losgelassen wird: nur, wo sie genommen wird (der Datensatz), und in «Jetzt» (B32). */
const LET_GO = [HOME, 'components/erp/now.tsx'];

function letGoOutside(name, sf) {
  return !LET_GO.includes(name) && calls(sf, (s) => s.endsWith('.letGo')).length ? [`${name}: api.letGo`] : [];
}

test('B32: «Loslassen» steht, wo «Nehmen» steht, und in «Jetzt» – sonst nirgends', () => {
  const bad = files('.').filter((f) => /\.tsx?$/.test(f) && !f.startsWith('types/') && f !== 'lib/api.ts')
    .flatMap((f) => letGoOutside(f, parse(f)));
  assert.deepEqual(bad, []);
  assert.equal(calls(parse(HOME), (s) => s.endsWith('.letGo')).length, 1);
  assert.equal(letGoOutside('components/erp/feed-panel.tsx', parse('api.letGo();', { text: true })).length, 1);
});

/** ►► **«Nehmen» schwebt nie** (U97): `TodoAt` ist das Zeichen in der Titelzeile, keine Hülle um etwas; eine Kachel nennt ihre
 *  Stelle selbst (`Card todo`). Bug-Form: eine Hülle mit dem Zeichen an der Ecke, über dem Inhalt. ◄◄ */
const wraps = (sf) => jsx(sf, 'TodoAt').filter((n) => n.parent?.kind === ts.SyntaxKind.JsxElement && n.parent.openingElement === n).length;

test('U97: das Zeichen steht in der Titelzeile, nie als Hülle um die Sache', () => {
  const bad = files('components').filter((f) => f.endsWith('.tsx') && wraps(parse(f)));
  assert.deepEqual(bad, []);
  assert.equal(wraps(parse('const X = () => <TodoAt part="a" objectId={1}><b /></TodoAt>;', { text: true })), 1);
  assert.equal(wraps(parse('const X = () => <TodoAt part="a" objectId={1} />;', { text: true })), 0);
});
