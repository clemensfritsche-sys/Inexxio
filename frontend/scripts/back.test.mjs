/**
 * ►►► **«Zurück» des Handys schliesst, was zuoberst liegt** (U56, `lib/use-back`). ◄◄◄
 *
 * Gefahren gegen die echte Quelle in echtem React, mit einem nachgebauten Verlauf des Browsers (`popstate` kommt wie
 * dort verzögert). Die Bug-Formen: ein Eintrag, der nach dem Schliessen mit ✕ stehen bleibt («Zurück» täte nichts),
 * ein zweiter beim Wechsel des Datensatzes, und eine Ebene, die sich nicht schliessen lässt, deren Eintrag aber weg ist.
 *
 *     node --test scripts/back.test.mjs
 */
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { dirname, resolve } from 'node:path';
import test from 'node:test';
import assert from 'node:assert/strict';
import ts from 'typescript';
import { files, read, stripComments } from './lib/source.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const out = resolve(here, '../node_modules/.cache/back-test');
mkdirSync(out, { recursive: true });
writeFileSync(resolve(out, 'use-back.mjs'), ts.transpileModule(readFileSync(resolve(here, '../src/lib/use-back.ts'), 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
}).outputText);

// Vor dem nachgebauten Fenster: mit einem `window` suchte react-dom gleich nach einem echten Dokument.
const React = (await import('react')).default;
const { createRoot } = (await import('react-dom/client')).default;

/** Der Verlauf des Browsers – Einträge und wo man steht. */
const pop = new Set();
const nav = { stack: [{ __NA: true }], at: 0 };
globalThis.HTMLIFrameElement ??= class {};
globalThis.document ??= { createElement: () => ({ setAttribute() {} }), addEventListener() {}, activeElement: null };
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
globalThis.window = {
  HTMLIFrameElement: globalThis.HTMLIFrameElement, document: globalThis.document,
  setTimeout: globalThis.setTimeout, clearTimeout: globalThis.clearTimeout,
  addEventListener: (k, f) => k === 'popstate' && pop.add(f), removeEventListener: (k, f) => pop.delete(f),
  history: {
    get state() { return nav.stack[nav.at]; },
    pushState: (s) => { nav.stack = [...nav.stack.slice(0, nav.at + 1), s]; nav.at += 1; },
    replaceState: (s) => { nav.stack[nav.at] = s; },
    go: (n) => setTimeout(() => { nav.at = Math.max(0, nav.at + n); pop.forEach((f) => f()); }, 5),
  },
};
const { useBack, useBackHost } = await import(pathToFileURL(resolve(out, 'use-back.mjs')).href);
const wait = (ms = 60) => new Promise((r) => { setTimeout(r, ms); });

/** Ein Wurzelknoten ohne DOM: die Testbauteile zeichnen nichts. */
function node() {
  const doc = { nodeType: 9, addEventListener() {}, removeEventListener() {} };
  Object.assign(doc, { ownerDocument: doc, defaultView: globalThis.window });
  return { nodeType: 1, nodeName: 'DIV', tagName: 'DIV', ownerDocument: doc, addEventListener() {}, removeEventListener() {} };
}
const Page = (p) => { useBackHost(); useBack(p.record, p.closeRecord); useBack(p.sheet, p.closeSheet); return null; };

test('eine Ebene = ein Eintrag; ✕ nimmt ihn mit, «Zurück» schliesst nur die oberste', async () => {
  const log = [];
  const props = { record: false, sheet: false, closeRecord: () => log.push('Datensatz'), closeSheet: () => log.push('Blatt') };
  const root = createRoot(node());
  const show = async (over) => { Object.assign(props, over); await React.act(() => root.render(React.createElement(Page, { ...props }))); await wait(); };
  await show({});
  await wait(350);
  assert.equal(nav.at, 0);
  await show({ record: true });
  assert.deepEqual([nav.at, nav.stack.length], [1, 2]);
  await show({ closeRecord: () => log.push('Datensatz') });          // ein anderer Datensatz: kein zweiter Eintrag
  assert.deepEqual([nav.at, nav.stack.length], [1, 2]);
  await show({ sheet: true });
  assert.equal(nav.at, 2);
  await show({ sheet: false });                                       // mit ✕ geschlossen: der Eintrag geht mit
  assert.equal(nav.at, 1);
  assert.deepEqual(log, [], 'unser eigenes Aufräumen schliesst nichts');
  await show({ sheet: true });
  window.history.go(-1);
  await wait(20);
  assert.deepEqual(log, ['Blatt']);
  await show({ sheet: false });
  assert.equal(nav.at, 1);
  // Was sich nicht schliessen lässt (eine Aufnahme), behält seinen Eintrag.
  await show({ sheet: true, closeSheet: () => log.push('läuft') });
  window.history.go(-1);
  await wait();
  assert.deepEqual([log.at(-1), nav.at], ['läuft', 2]);
  await show({ sheet: false, record: false });
  assert.equal(nav.at, 0);
  await React.act(() => root.unmount());
  await wait();
});

test('EIN Weg für «Zurück»: jeder Dialog über `useDialog`, kein eigener Eintrag im Verlauf daneben', () => {
  assert.match(read('lib/use-dialog.ts'), /useBack\(true, /);
  assert.match(read('app/(erp)/erp/page.tsx'), /useBackHost\(\)/);
  const own = (text) => /history\.pushState|addEventListener\('popstate'/.test(stripComments(text));
  assert.deepEqual(files().filter((f) => f !== 'lib/use-back.ts' && own(read(f))), []);
  assert.ok(own("window.history.pushState({}, '')"), 'Gegenprobe');
});

test('die Liste gibt es genau einmal – ob als Seite, Spalte oder hinter der Wölbung (U56)', () => {
  const lists = (text) => (stripComments(text).match(/<FeedPanel[\s>]/g) ?? []).length;
  assert.equal(files().reduce((n, f) => n + lists(read(f)), 0), 1);
  assert.equal(lists('narrow ? <FeedPanel a /> : <FeedPanel b />'), 2, 'Gegenprobe: zwei Instanzen verlören Scrollstand und Suche');
});
