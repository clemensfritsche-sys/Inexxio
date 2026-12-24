/**
 * ►►► **«Lieferantenrechnung buchen»: geht alles auf, genügt ein Klick – sonst kommt das Feld ins Bild** ◄◄◄
 * (`order/bill-sheet`). Die Maske rechnet beim Öffnen von selbst, gebucht wird nur mit dem Knopf.
 *
 * Bug-Formen: «Buchen» erst nach «Vorschau» · «Buchen» trotz «Bitte prüfen» · eine Vorschau von vor der Änderung
 * schaltet «Buchen» frei · eine Abweisung ausserhalb des Bilds.
 *
 *     node --test scripts/bill-sheet.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const node = (name) => ({ nodeType: 1, nodeName: name.toUpperCase(), tagName: name.toUpperCase(), ownerDocument: doc, style: {},
  namespaceURI: 'http://www.w3.org/1999/xhtml', childNodes: [], textContent: '', setAttribute() {}, removeAttribute() {},
  addEventListener() {}, removeEventListener() {}, appendChild: (c) => c, removeChild: (c) => c, insertBefore: (c) => c,
  contains: () => false, querySelector: (q) => q });
const doc = { nodeType: 9, addEventListener() {}, removeEventListener() {}, activeElement: null,
  createElement: (t) => node(t), createElementNS: (_, t) => node(t), createTextNode: () => ({ nodeType: 3 }) };
doc.ownerDocument = doc;
doc.defaultView = globalThis;
Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true, document: { ...doc, documentElement: { dataset: {} } },
  HTMLIFrameElement: class {}, requestAnimationFrame: (f) => f() });
globalThis.window ??= globalThis;
globalThis.window.addEventListener ??= () => {};
globalThis.window.removeEventListener ??= () => {};

const React = (await import('react')).default;
const { createRoot } = (await import('react-dom/client')).default;
const nothing = (...names) => names.map((n) => `export const ${n} = () => null;`).join(' ');
const { BillSheet } = await load('components/erp/order/bill-sheet.tsx', {
  '@tanstack/react-query': 'export const useQuery = () => ({}); export const useQueryClient = () => ({ setQueryData() {} });',
  '@/lib/api': `export class ApiError extends Error { constructor(m, field) { super(m); this.field = field; } }
    globalThis.__ApiError = ApiError;
    export const assetUrl = (u) => u; export const api = { companyBillPreview: (nr, b) => globalThis.__preview(b),
      companyBillBook: async (nr, b) => { globalThis.__booked.push(b); return {}; } };`,
  '@/lib/queries': 'export const qk = { document: () => [], expenses: () => [], orderMoney: () => [] };',
  '@/lib/jump': 'export const jumpTo = (el) => { globalThis.__jumps.push(el); };',
  '@/components/erp/controls': nothing('Label', 'Segmented'),
  '@/components/erp/document-detail': nothing('DocumentPaper'),
  '@/components/erp/document-draft': 'export const Sheet = (p) => p.children;',
  '@/components/erp/hints': 'export const ErrorText = (p) => { globalThis.__errors.push(p.msg); return null; }; export const Quiet = (p) => { globalThis.__said.push(p.children); return null; };',
  '@/components/erp/object-select': 'export const ObjectSelect = (p) => { if (p.label === "Lieferant") globalThis.__party = p; return null; };',
  '@/components/erp/search-select': nothing('SearchSelect'),
  '@/components/erp/skeleton': nothing('Skeleton'),
  '@/components/erp/ui/ledger': nothing('Amount', 'LedgerRow'),
  '@/components/form/field': `export const DayField = () => null;
    export const Field = (p) => { if (p.name === 'number') globalThis.__number = p; return null; };`,
  '@/lib/find': nothing('findOrders'),
  './order-payments': `export const HOME = 'CHF'; ${nothing('findPayers')}`,
  // Das Zeichen des Knopfs «Buchen»: steht es, steht der Knopf.
  'lucide-react': `export const Check = () => { globalThis.__bookable = true; return null; }; ${nothing('Eye', 'Plus', 'X')}`,
});

const SHOWN = { rows: [], gross: '432.40', currency: 'CHF', due_on: '2026-12-31', hints: [] };
const DOC = { object_id: 1, name: 'Hydro AG RE-7', read: { reference: 'RE-7', net_normal: '400.00', tax_normal: '32.40' },
  doubts: {}, supplier: { object_id: 9, name: 'Hydro AG', why: 'gleicher Name' }, cost_kind: 'rent' };

async function open(preview, over = {}) {
  Object.assign(globalThis, { __preview: preview, __booked: [], __jumps: [], __said: [], __errors: [], __bookable: false });
  const root = createRoot(node('div'));
  await React.act(async () => root.render(React.createElement(BillSheet, {
    place: { objectId: 2, label: 'x', order: false }, doc: { ...DOC, ...over }, onClose() {} })));
  return root;
}

test('geht alles auf, steht «Buchen» gleich da – gebucht ist nichts', async () => {
  const asked = [];
  await open(async (b) => { asked.push(b); return SHOWN; });
  assert.equal(asked.length, 1);
  assert.deepEqual([asked[0].party, asked[0].cost_kind, asked[0].taxes], [9, 'rent', [{ code: 'normal', tax: '32.40' }]]);
  assert.equal(globalThis.__bookable, true);
  assert.deepEqual([globalThis.__booked, globalThis.__jumps], [[], []]);
  assert.ok(globalThis.__said.includes('Vorgeschlagen: gleicher Name.'), 'woher der Lieferant kommt');
});

test('fehlt etwas, kommt sein Feld ins Bild, «Buchen» gibt es nicht', async () => {
  await open(async () => { throw new globalThis.__ApiError('Welche Nummer?', 'party'); });
  assert.equal(globalThis.__bookable, false);
  assert.match(globalThis.__jumps[0], /"party"/);
  assert.deepEqual([...new Set(globalThis.__errors)], ['Welche Nummer?']);
  globalThis.__errors = [];
  await React.act(async () => globalThis.__number.onChange('RE-8'));
  assert.ok(globalThis.__errors.length, 'eine Änderung an einem anderen Feld lässt den Satz stehen');
  globalThis.__errors = [];
  await React.act(async () => globalThis.__party.onChange(9, { object_id: 9, label: 'Hydro AG' }));
  assert.deepEqual(globalThis.__errors, [], 'nach der Wahl ist der Satz weg');
});

test('was noch niemand wählte, ist beim Öffnen kein Fehler', async () => {
  for (const over of [{ supplier: null }, { cost_kind: null }]) {
    const asked = [];
    await open(async (b) => { asked.push(b); throw new globalThis.__ApiError('Von wem?', 'party'); }, over);
    assert.deepEqual([asked, globalThis.__errors, globalThis.__bookable], [[], [], false]);
  }
});

test('ist etwas zu prüfen, kommt es ins Bild – «Buchen» erst nach dem Hinsehen', async () => {
  await open(async () => SHOWN, { doubts: { currency: 'Bitte prüfen: …' } });
  assert.equal(globalThis.__bookable, false);
  assert.match(globalThis.__jumps[0], /"currency"/);
});

test('eine Vorschau von vor der Änderung schaltet nichts frei', async () => {
  let answer;
  await open(() => new Promise((r) => { answer = r; }));
  await React.act(async () => globalThis.__number.onChange('RE-8'));
  await React.act(async () => answer(SHOWN));
  assert.equal(globalThis.__bookable, false);
});

test('das gelesene Konto steht da, ein neues des Lieferanten rot, ein erstes leise, ein bekanntes ohne Satz', async () => {
  const read = { ...DOC.read, iban: 'CH93 0076 2011 6238 5295 7' };
  const line = 'Konto auf der Rechnung: CH93 0076 2011 6238 5295 7';
  for (const [note, red, quiet] of [[{ changed: true, text: 'Anderes Konto' }, true, false], [{ changed: false, text: 'Erstes Konto' }, false, true], [null, false, false]]) {
    // Mit Zweifel bleibt die Vorschau beim Öffnen aus: der Satz kommt vom vorgeschlagenen Lieferanten …
    await open(async () => SHOWN, { read, account_note: note, doubts: { currency: 'Bitte prüfen: …' } });
    const said = () => [globalThis.__errors.includes(note?.text), globalThis.__said.includes(note?.text)];
    assert.ok(globalThis.__said.includes(line));
    assert.deepEqual(said(), [red, quiet]);
    // … sonst von der Vorschau, zum gewählten.
    await open(async () => ({ ...SHOWN, account_note: note }), { read });
    assert.deepEqual(said(), [red, quiet]);
  }
  await open(async () => SHOWN);
  assert.ok(!globalThis.__said.some((s) => String(s).startsWith('Konto')), 'ohne gelesenes Konto keine Zeile');
});
