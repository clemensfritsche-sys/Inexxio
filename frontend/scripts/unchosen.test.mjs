/**
 * ►►► **Getippt, aber nicht gewählt: der Text bleibt, und das Feld sagt es** (`search-select`, `lib/unchosen`). ◄◄◄
 *
 * Bug-Form: tippen, daneben klicken – der Text war weg, der Datensatz entstand ohne die Person. Gefahren gegen das
 * echte Feld in React; der Klick daneben kommt über den ersetzten Baustein `use-outside`.
 *
 *     node --test scripts/unchosen.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const { unchosen, enterHit, holdClick } = await load('lib/unchosen.ts');

test('der Satz nennt den Text – und was weiter gilt', () => {
  assert.equal(unchosen('  ', null), null);
  assert.match(unchosen(' Sepp ', null), /^«Sepp» ist nicht gewählt – aus der Liste wählen$/);
  assert.match(unchosen('Sepp', '100 000 001 | Eva'), /gilt weiter 100 000 001 \| Eva$/);
});

test('Enter wählt nur den einen Treffer, nie «nichts»', () => {
  const [none, a, b] = [{ value: '' }, { value: '1' }, { value: '2' }];
  assert.equal(enterHit([none, a]), a);
  assert.equal(enterHit([a, b]), null);
  assert.equal(enterHit([none]), null);
  const [person, order] = [{ value: '100000207' }, { value: '100000310' }];
  assert.equal(enterHit([none, person, order], '100 000 207'), person, 'die ganze Nummer meint genau sie, nicht ihre Aufträge');
  assert.equal(enterHit([person, order], '100 000 2'), null);
});

test('der eine Klick aus dem Feld auf einen Knopf hält, der zweite gilt; anderes hält nie', () => {
  const heard = new Set();
  const d = { addEventListener: (_t, f) => heard.add(f), removeEventListener: (_t, f) => heard.delete(f) };
  const click = (button) => { let held = false;
    for (const f of [...heard]) f({ target: { closest: () => button }, preventDefault() {}, stopPropagation() { held = true; } });
    return held; };
  holdClick(d);
  assert.equal(click({}), true, 'sonst schliesst die Maske, bevor der Satz steht');
  assert.equal(click({}), false);
  holdClick(d);
  assert.equal(click(null), false);
  assert.equal(click({}), false, 'ein Klick anderswohin verbraucht es');
});

const made = [];
const doc = { nodeType: 9, addEventListener() {}, removeEventListener() {}, activeElement: null,
  createElement: (t) => el(t), createElementNS: (_, t) => el(t), createTextNode: () => ({ nodeType: 3 }) };
doc.ownerDocument = doc;
doc.defaultView = globalThis;
function el(name) {
  const n = { nodeType: 1, nodeName: name.toUpperCase(), tagName: name.toUpperCase(), ownerDocument: doc, style: {}, value: '',
    namespaceURI: 'http://www.w3.org/1999/xhtml', setAttribute() {}, removeAttribute() {}, addEventListener() {},
    removeEventListener() {}, appendChild(c) { return c; }, removeChild(c) { return c; }, insertBefore(c) { return c; }, blur() {},
    focus() {}, getBoundingClientRect: () => ({ left: 0, right: 0, top: 0, bottom: 0, width: 100 }), hasAttribute: () => false };
  Object.defineProperty(n, 'type', { value: 'text', writable: true });
  made.push(n);
  return n;
}
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
globalThis.document = { ...doc, body: el('body') };
globalThis.window = Object.assign(globalThis, { matchMedia: () => ({ matches: false }), innerHeight: 800, addEventListener() {}, removeEventListener() {} });
globalThis.HTMLIFrameElement ??= class {};
const React = (await import('react')).default;
const { createRoot } = (await import('react-dom/client')).default;
const { SearchSelect } = await load('components/erp/search-select.tsx', {
  '@/lib/use-outside': 'export const useOutside = (open, f) => { globalThis.__outside = open ? f : null; };',
  '@/lib/use-search': 'export const useSearch = (q) => ({ hits: q ? globalThis.__hits : [], pending: globalThis.__pending });',
  '@/components/erp/controls': 'export const FieldAction = () => null, inputCls = "";',
  '@/components/erp/hints': 'export const ErrorText = (p) => { globalThis.__said = p.msg; return null; };',
  '@/components/form/field': 'export const FieldFrame = ({ note, children }) => { globalThis.__said = note?.text ?? null; return children("f"); };',
  'react-dom': 'export const createPortal = () => null;',
  'lucide-react': 'export const ChevronDown = () => null, Search = () => null;',
});
const HIT = { value: '7', label: '100 000 007', name: 'Eva' };

async function field(props = {}) {
  globalThis.__said = null;
  globalThis.__hits = [HIT];
  globalThis.__pending = false;
  const picked = [];
  const at = made.length;
  const root = createRoot(el('div'));
  const render = (p) => React.act(() => root.render(React.createElement(SearchSelect, { label: 'Wer', value: '', options: [],
    search: async () => [], onChange: (v) => picked.push(v), ...props, ...p })));
  await render({});
  const input = made.slice(at).find((n) => n.nodeName === 'INPUT');
  const p = () => input[Object.keys(input).find((k) => k.startsWith('__reactProps'))];
  const wait = (ms) => React.act(() => new Promise((r) => setTimeout(r, ms)));
  return { picked, p, wait, type: (v) => React.act(() => p().onChange({ target: { value: v } })), focus: () => React.act(() => p().onFocus()),
    away: () => React.act(() => globalThis.__outside()),
    key: (k) => React.act(() => p().onKeyDown({ key: k, preventDefault() {} })) };
}

test('daneben geklickt: der Text bleibt, der Satz kommt nach dem Klick, nie vorher', async () => {
  const f = await field();
  await f.focus();
  await f.type('Eva');
  assert.equal(globalThis.__said, null, 'beim Tippen stört nichts');
  let held = 0;
  globalThis.document.addEventListener = (t) => { if (t === 'click') held += 1; };
  await f.away();
  assert.equal(held, 1, 'getippt: der Klick auf den Knopf hält einmal');
  assert.equal(f.p().value, 'Eva');
  assert.equal(globalThis.__said, null, 'der Klick soll zuerst ankommen');
  await f.wait(350);
  assert.match(globalThis.__said, /«Eva» ist nicht gewählt/);
  assert.deepEqual(f.picked, [], 'gewählt hat nur der Mensch');
  await f.focus();
  assert.equal(f.p().value, 'Eva', 'wer zurückkommt, behält seinen Text');
  await f.type('');
  await f.away();
  assert.equal(held, 1, 'leer gelassen hält nichts auf');
  await f.wait(350);
  assert.equal(globalThis.__said, null, 'leer gelassen ist kein Fehler');
});

test('Enter wählt den einen Treffer und räumt auf – nicht, solange gesucht wird', async () => {
  const f = await field();
  await f.focus();
  await f.type('Eva');
  globalThis.__pending = true;
  await f.type('Eva ');
  await f.key('Enter');
  assert.deepEqual(f.picked, []);
  globalThis.__pending = false;
  await f.type('Eva');
  await f.key('Enter');
  assert.deepEqual(f.picked, ['7']);
  await f.wait(350);
  assert.equal(globalThis.__said, null);
});
