/**
 * ►►► **Mitmachen und Zuordnen** (Inhaber 22.12.2026): wer dran ist, steht in einem Satz; eine Lücke in der Zeit heisst
 * «ohne Auftrag» und lässt sich nur dort zuordnen, wo der Server es erlaubt. ◄◄◄
 *
 *     node --test scripts/mitmachen.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { calls, files, load, parse } from './lib/source.mjs';

const { crewText } = await load('lib/step-work.ts', {});

test('Wer dran ist: ein Satz, mit mir und mit mehreren', () => {
  const t = (mine, ...holder_names) => crewText({ mine, holder_names });
  assert.equal(t(false), 'Noch niemand hat ihn genommen.');
  assert.equal(t(false, 'Lea Kern'), 'Lea Kern ist dran.');
  assert.equal(t(false, 'Lea Kern', 'Karl Weiss'), 'Lea Kern und Karl Weiss sind dran.');
  assert.equal(t(true), 'Du bist dran.');
  assert.equal(t(true, 'Lea Kern', 'Karl Weiss'), 'Du bist dran, mit Lea Kern und Karl Weiss.');
});

/** Zeit zuordnen geht an EINEM Ort: in der Zeitkarte. */
const HOME = 'components/erp/time/time-work.tsx';
const outside = (name, sf) => name !== HOME && calls(sf, (s) => s.endsWith('.assignWork')).length > 0;

test('Zugeordnet wird nur in der Zeitkarte (mit Gegenprobe)', () => {
  const bad = files('.').filter((f) => /\.tsx?$/.test(f) && !f.startsWith('types/')).filter((f) => outside(f, parse(f)));
  assert.deepEqual(bad, []);
  assert.equal(calls(parse(HOME), (s) => s.endsWith('.assignWork')).length, 1);
  assert.ok(outside('components/erp/now.tsx', parse('api.assignWork(1, {});', { text: true })));
});
