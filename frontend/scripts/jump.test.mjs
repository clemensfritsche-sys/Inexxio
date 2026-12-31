/**
 * ►►► **Ein Sprung landet nie im Leeren** (`lib/jump`, `detail-frame.useFold` · `Card`; H15) ◄◄◄
 *
 * Bug-Formen: der Sprung zu einem Teil in einem zugeklappten Abschnitt bewegte nichts · `scrollIntoView` schob das ganze
 * ERP unter den Kopf der Website · ein zugeklappter Abschnitt nahm seinen Inhalt aus dem Baum, die Eingabe war weg.
 *
 *     node --test scripts/jump.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { calls, files, line, load, parse, read } from './lib/source.mjs';

const { UNFOLD, foldsAround, jumpTo, reveal } = await load('lib/jump.ts', {});
const React = (await import('react')).default;
const { renderToStaticMarkup } = (await import('react-dom/server')).default;

/** Ein Element, wie `lib/jump` es liest: Vorfahren, `data-fold`, die Klappe direkt darin, Ereignisse. */
const el = (name, parent, fold, inner) => ({
  name, parentElement: parent ?? null, got: [], hasAttribute: (a) => a === 'data-fold' && fold,
  querySelector: () => inner ?? null, dispatchEvent(e) { this.got.push(e.type); },
});

test('jede Klappe um das Ziel öffnet, von aussen nach innen – auch die direkt darin', () => {
  const card = el('card', el('page', null, false), true);
  const step = el('step', card, true);
  const inner = el('mehr', null, true);
  const part = el('teil', step, false, inner);
  assert.deepEqual(foldsAround(part).map((e) => e.name), ['card', 'step', 'mehr']);
  reveal(part);
  assert.deepEqual([card.got, step.got, inner.got], [[UNFOLD], [UNFOLD], [UNFOLD]]);
  assert.deepEqual(foldsAround(step).map((e) => e.name), ['card', 'step']);      // das Ziel ist selbst eine Klappe
});

test('zuerst öffnen, dann bewegen – gemessen wird, wenn es offen ist', () => {
  const log = [];
  const pane = { ...el('pane', null, false), scrollTop: 100, scrollHeight: 2000, clientHeight: 600, getBoundingClientRect: () => ({ top: 50, height: 600, bottom: 650 }),
    scrollTo: ({ top }) => log.push(`scroll ${top}`) };
  const card = { ...el('card', pane, true), dispatchEvent: () => log.push('auf'),
    getBoundingClientRect: () => { log.push('mass'); return { top: 450, height: 200, bottom: 650 }; } };
  globalThis.getComputedStyle = (e) => ({ overflowY: e === pane ? 'auto' : 'visible', paddingTop: '0px' });
  globalThis.requestAnimationFrame = (f) => f();
  jumpTo(card);
  assert.deepEqual(log, ['auf', 'mass', 'scroll 444']);      // 100 + (450 − 50) − 56
});

test('ein Ziel in einer Fläche in der Fläche kommt ganz ins Bild (ein Vorschlag im Verlauf am Auftrag)', () => {
  const to = {};
  const area = (name, parent, scrollTop, scrollHeight, top, height) => ({ ...el(name, parent, false), scrollTop, scrollHeight,
    clientHeight: height, getBoundingClientRect: () => ({ top, height, bottom: top + height }), scrollTo: (o) => { to[name] = o.top; } });
  const page = area('seite', el('body', null, false), 0, 4000, 0, 800);
  const feed = area('verlauf', page, 0, 700, 1500, 560);
  const card = { ...el('karte', feed, false), getBoundingClientRect: () => ({ top: 2100, height: 60, bottom: 2160 }) };
  globalThis.getComputedStyle = (e) => ({ overflowY: e === page || e === feed ? 'auto' : 'visible', paddingTop: '0px' });
  globalThis.requestAnimationFrame = (f) => f();
  jumpTo(card, 'center');
  assert.deepEqual(to, { verlauf: 140, seite: 1590 });      // innen nur bis ans Ende; 2100 − 140 − (800 − 60) / 2
});

test('im ERP springt nur `lib/jump` – nie `scrollIntoView`', () => {
  const bad = files('.').filter((f) => /^(components\/erp|app\/\(erp\)|lib)\//.test(f) && /\.tsx?$/.test(f))
    .flatMap((f) => { const sf = parse(f); return calls(sf, 'scrollIntoView').map((c) => `${f}:${line(c)}`); });
  assert.deepEqual(bad, []);
});

const stub = (names) => names.map((n) => `export const ${n} = () => null;`).join(' ');
globalThis.TodoCtx = React.createContext(new Map());
const { Card, FoldPage } = await load('components/erp/detail-frame.tsx', {
  '@tanstack/react-query': stub(['useQuery', 'useQueryClient']),
  '@/lib/api': 'export const api = {}; export class ApiError extends Error {}',
  '@/lib/todo': `export const TodoContext = globalThis.TodoCtx;
    export const sectionItems = () => []; ${stub(['useTodoAt', 'jumpToTodo', 'todoTip', 'todoCount'])}`,
});
const show = (lead) => renderToStaticMarkup(React.createElement(FoldPage.Provider, { value: lead && { lead, object: 1 } },
  React.createElement(Card, { title: 'Geld', fold: { line: 'noch nichts gestellt' } }, React.createElement('input', { name: 'preis' }))));

test('zugeklappt bleibt die Eingabe im Baum; der Kopf ist ein Knopf und sagt den Stand', () => {
  const shut = show('Schritte');
  assert.match(shut, /data-fold="closed"/);
  assert.match(shut, /<button[^>]*aria-expanded="false"[^>]*aria-controls="[^"]+"/);
  assert.match(shut, /noch nichts gestellt/);
  assert.match(shut, /<input name="preis"/);
  assert.match(show('Geld'), /data-fold="open"[\s\S]*aria-expanded="true"/);
  assert.doesNotMatch(show(null), /data-fold|erp-fold/);      // ausserhalb der Auftragsseite: wie immer
});

test('zugeklappt ist auf jeder Breite, und ohne Maus ist jeder Knopf mindestens 44 px', () => {
  const css = read('app/globals.css').replace(/\/\*[\s\S]*?\*\//g, '');
  const closed = css.indexOf(".erp-sec[data-fold='closed'] > .kt-body");
  assert.ok(closed > 0);
  // Bug-Form: die Regel steht in einem `@media` – breit stünde alles offen, und die Linie ginge darunter verloren.
  const before = css.slice(0, closed);
  assert.equal((before.match(/\{/g) ?? []).length, (before.match(/\}/g) ?? []).length);
  const touch = css.match(/@media \(hover: none\) \{\s*\.erp-actbtn[\s\S]*?\n\}/)[0];
  for (const c of ['.erp-actbtn', '.erp-pick', '.erp-linkbtn', '.ix-seg']) assert.ok(touch.includes(c), c);
  assert.equal((touch.match(/min-height: 44px/g) ?? []).length >= 2, true);
});
