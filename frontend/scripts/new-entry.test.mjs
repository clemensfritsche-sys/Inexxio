/**
 * ►►► **Eine neue Anschrift geht nie verloren und entsteht nie zweimal** (`lib/new-entry`). ◄◄◄
 *
 * Chrome-Test 21.12.2026: eine Person mit Adresse angelegt, die Adresse war weg – sie wartete 1.2 s auf die nächste
 * Taste, und «Anlegen» (oder das Wegklicken im Konto) warf den Zeitgeber fort. Gefahren gegen die echten Quellen:
 * der Kern, das Adressbuch in echtem React (Konto und Entwurf), das Verlassen der Seite.
 *
 *     node --test scripts/new-entry.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const { createNewEntry } = await load('lib/new-entry.ts');
const tick = () => new Promise((r) => setTimeout(r, 0));
const FULL = { street: 'Weg 1', zip: '8000', city: 'Zürich', country: 'CH' };

function entry(add = async () => 7) {
  const log = [];
  const e = createNewEntry({
    delay: 60_000,
    add: (v) => { log.push(['add', v]); return add(v); },
    update: async (id, v) => { log.push(['update', id, v]); },
    onDone: () => log.push(['done']),
    onError: () => log.push(['error']),
  });
  return { e, log, count: (k) => log.filter((l) => l[0] === k).length };
}

test('verlassen legt an, was vollständig ist – genau einmal', async () => {
  const { e, count } = entry();
  e.change('a', true);
  await Promise.all([e.flush(), e.flush()]);
  await e.flush();
  assert.equal(count('add'), 1);
  assert.equal(count('done'), 1);
});

test('unvollständig entsteht nichts, «Abbrechen» lässt fallen', async () => {
  const a = entry();
  a.e.change('halb', false);
  await a.e.flush();
  assert.equal(a.count('add'), 0);
  const b = entry();
  b.e.change('ganz', true);
  b.e.discard();
  await b.e.flush();
  assert.equal(b.count('add'), 0);
});

test('was während des Anlegens getippt wird, geht an denselben Eintrag', async () => {
  let go;
  const { e, log, count } = entry(() => new Promise((r) => { go = () => r(7); }));
  e.change('a', true);
  const done = e.flush();
  e.change('b', true);
  go();
  await done;
  assert.equal(count('add'), 1);
  assert.deepEqual(log.at(-2), ['update', 7, 'b']);
});

test('ein Fehler lässt ihn offen – der nächste Versuch legt ihn an', async () => {
  let bad = true;
  const { e, count } = entry(async () => { if (bad) throw new Error('x'); return 1; });
  e.change('a', true);
  await e.flush();
  assert.equal(count('error'), 1);
  bad = false;
  await e.flush();
  assert.equal(count('done'), 1);
});

// ── Das Adressbuch selbst ────────────────────────────────────────────────────────────────────────────

/** Ein Element ohne Browser – React darf daran hängen, gemalt wird nichts. */
function node(name, doc) {
  const n = { nodeType: 1, nodeName: name.toUpperCase(), tagName: name.toUpperCase(), ownerDocument: doc, style: {},
    namespaceURI: 'http://www.w3.org/1999/xhtml', childNodes: [], textContent: '',
    setAttribute() {}, removeAttribute() {}, addEventListener() {}, removeEventListener() {},
    appendChild(c) { return c; }, removeChild(c) { return c; }, insertBefore(c) { return c; }, contains: () => false };
  return n;
}
const doc = { nodeType: 9, addEventListener() {}, removeEventListener() {}, activeElement: null,
  createElement: (t) => node(t, doc), createElementNS: (_, t) => node(t, doc), createTextNode: () => ({ nodeType: 3 }) };
doc.ownerDocument = doc;
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
const listeners = {};
globalThis.window ??= globalThis;
globalThis.window.addEventListener = (k, f) => { (listeners[k] ??= new Set()).add(f); };
globalThis.window.removeEventListener = (k, f) => { listeners[k]?.delete(f); };
globalThis.document ??= { ...doc, documentElement: { dataset: {} } };
globalThis.HTMLIFrameElement ??= class {};
doc.defaultView = globalThis;

const React = (await import('react')).default;
const { createRoot } = (await import('react-dom/client')).default;
const NONE = 'export default null;';
const { AddressBook, addressGaps } = await load('components/erp/address-book.tsx', {
  '@/lib/api': 'export const api = { addAddress: (o, b) => globalThis.__add(o, b), changeAddress: (o, id, b) => globalThis.__change(o, id, b) };',
  // Die Eingabe selbst: der Test tippt über `onChange`.
  '@/components/erp/address-field': 'export const AddressField = (p) => { globalThis.__field = p; return null; };',
  '@/components/form/field': 'export const Field = () => null;',
  '@/components/erp/hints': 'export const ErrorText = () => null;',
  '@/components/form/save-status': 'export const SaveStatusIndicator = () => null;',
  '@/lib/notice': 'export const tell = () => () => {};',
  '@/lib/use-action': 'export const errorText = () => "";',
  '@/lib/lang': 'export const useT = () => (s) => s;',
  'lucide-react': 'export const MapPin = () => null, Pencil = MapPin, Plus = MapPin, Trash2 = MapPin;',
  'none': NONE,
});

async function mount(props) {
  const root = createRoot(node('div', doc));
  await React.act(() => root.render(React.createElement(AddressBook, { owner: null, account: 'private', addresses: [],
    loginEmail: 'x@y.ch', mapsKey: null, ...props })));
  return { type: (a) => React.act(() => globalThis.__field.onChange(a)), leave: () => React.act(() => root.unmount()) };
}

/** Tippen wie ein Mensch: Feld um Feld – kein Treffer der Suche. */
async function typeAll(m) {
  await m.type({ street: 'Weg 1', zip: '', city: '', country: 'CH' });
  await m.type({ street: 'Weg 1', zip: '8000', city: '', country: 'CH' });
  await m.type(FULL);
}

for (const [who, owner] of [['im Konto', null], ['am Datensatz', 100000001]]) {
  test(`${who}: getippt und sofort weggeklickt – die Anschrift ist gespeichert`, async () => {
    const calls = [];
    globalThis.__add = async (o, b) => { calls.push([o, b]); return { addresses: [] }; };
    const m = await mount({ owner });
    await typeAll(m);
    assert.equal(calls.length, 0, 'getippt wartet auf die Pause');
    await m.leave();
    await tick();
    assert.equal(calls.length, 1);
    assert.equal(calls[0][0], owner);
    assert.equal(calls[0][1].city, 'Zürich');
    assert.equal(calls[0][1].is_default_billing, true);
  });
}

test('die Seite geht zu: sie geht noch hinaus – und beim Abbau nicht noch einmal', async () => {
  let calls = 0;
  globalThis.__add = async () => { calls += 1; return { addresses: [] }; };
  const m = await mount({});
  await typeAll(m);
  await React.act(async () => { for (const f of [...listeners.pagehide]) f(); });
  assert.equal(calls, 1, 'beim Verlassen, nicht erst beim Abbau');
  await m.leave();
  await tick();
  assert.equal(calls, 1);
});

test('ein Treffer der Suche wartet auf nichts', async () => {
  let calls = 0;
  globalThis.__add = async () => { calls += 1; return { addresses: [] }; };
  const m = await mount({});
  await m.type(FULL);
  await tick();
  assert.equal(calls, 1);
  await m.leave();
});

test('im Entwurf einer neuen Person gilt jede Taste sofort – auch, was noch unvollständig ist', async () => {
  const typed = {};
  let list = [];
  const m = await mount({ typing: (k, v) => { typed[k] = v; }, draft: (f) => { list = f(list); } });
  await m.type({ street: 'Weg 1', zip: '', city: 'Zürich', country: 'CH' });
  assert.deepEqual(addressGaps(typed.private), ['PLZ']);
  await m.type(FULL);
  assert.deepEqual(addressGaps(typed.private), []);
  assert.equal(typed.private.is_default_billing, true);
  await m.type({ street: '', zip: '', city: '', country: 'CH' });
  assert.equal(typed.private, null, 'wieder leer ist erlaubt');
  await m.type(FULL);
  await m.leave();
  assert.equal(list.length, 1);
  assert.equal(typed.private, null, 'eine Zeile oder getippt – nie beides');
});

test('was fehlt, nur wenn etwas dasteht', () => {
  assert.deepEqual(addressGaps({}), []);
  assert.deepEqual(addressGaps({ street2: 'c/o' }), ['Strasse', 'PLZ', 'Ort']);
});
