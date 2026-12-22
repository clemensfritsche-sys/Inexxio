/**
 * ►►► **Woran an einem Schritt gearbeitet wird** – `lib/step-work` und die Bauteile daran, gegen die echte Quelle. ◄◄◄
 *
 * Aus der Runde «Claude for Chrome» (Dezember 2026): eine Nacharbeit hatte keinen Knopf, ein gesperrtes Stück hiess
 * «erledigt», nach dem Sperren ging «Abschliessen» ans alte Ziel, und die Kamera liess sich am Handy nicht schliessen.
 *
 *     node --test scripts/step-work.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const w = await load('lib/step-work.ts', {});
const React = (await import('react')).default;
const { renderToStaticMarkup } = (await import('react-dom/server')).default;
const unit = (piece, state, more = {}) => ({ piece, state, may_do: false, may_check: false, check_problem: null, ...more });

test('erledigt wird, wo der Server es annimmt – auch Nacharbeit und vor der Prüfung', () => {
  const units = [unit(1, 'next', { may_do: true }), unit(2, 'rework', { may_do: true }),
    unit(3, 'wait', { may_do: true }), unit(4, 'next'), unit(5, 'blocked')];
  assert.deepEqual(w.openUnits({ units }).map((u) => u.piece), [1, 2, 3]);
  assert.equal(w.unitLabel(units[1]), '000000002 Nacharbeit');
  assert.equal(w.unitLabel(units[0]), '000000001');
});

test('gezählt werden Arbeitsgänge; ein gesperrtes Stück ist fertig, nie «erledigt»', () => {
  const pieces = [{}, {}, {}];
  assert.equal(w.progressText({ finished: false, done: 5, total: 9, blocked: 0, pieces }), '5 von 9 Arbeitsgängen erledigt');
  assert.equal(w.progressText({ finished: true, done: 9, total: 9, blocked: 0, pieces }), 'Fertig – jeder Schritt ist erledigt.');
  assert.equal(w.progressText({ finished: true, done: 5, total: 9, blocked: 2, pieces }), 'Fertig – 1 gut, 2 gesperrt.');
});

test('warum ich nicht prüfe, steht einmal da – nicht je Stück, und nie, wenn ich darf', () => {
  const s = 'Das prüft jemand anderes mit «Schweissen».';
  const units = [unit(1, 'check', { check_problem: s }), unit(2, 'check', { check_problem: s }), unit(3, 'check', { may_check: true })];
  assert.deepEqual(w.checkSentences({ units }), [s]);
});

test('EIN Grund ohne Scan: er gilt jedem ungescannten Material, ein Betriebsmittel verlangt keinen', () => {
  const uses = [{ j: 0, asset: false, suggest: [{ object_id: 7 }] }, { j: 1, asset: true, suggest: [{ object_id: 9 }] }];
  const start = w.initialUses({ uses });
  assert.deepEqual(start, { 0: { pieces: [], scanned: false }, 1: { pieces: [9], scanned: false } });
  assert.equal(w.materialUnscanned({ uses }, start), false);
  const loose = { ...start, 0: { pieces: [7], scanned: false } };
  assert.equal(w.materialUnscanned({ uses }, loose), true);
  assert.equal(w.materialUnscanned({ uses }, { 0: { pieces: [7], scanned: true } }), false);
  assert.deepEqual(w.usesOut({ 0: { pieces: [7], scanned: true }, 1: { pieces: [9], scanned: false }, 2: { pieces: [], scanned: false } }, 'Kamera defekt'),
    [{ use: 0, pieces: [7], scanned: true, reason: null }, { use: 1, pieces: [9], scanned: false, reason: 'Kamera defekt' }]);
});

test('«Abschliessen» folgt den Zielen des Servers – nach dem Sperren nie dem alten', () => {
  assert.equal(w.finishTarget(['customer'], null), 'customer');
  assert.equal(w.finishTarget(['stay', 'back'], 'back'), 'back');
  assert.equal(w.finishTarget(['stay', 'back'], 'customer'), 'stay');
  assert.equal(w.finishTarget([], 'customer'), '');
});

test('verbaut wird Material, ein Betriebsmittel steckt in nichts', () => {
  const rows = [{ id: 1, quantity: '0.6' }, { id: 2, quantity: null }];
  assert.deepEqual(w.byUse(rows), { material: [rows[0]], tools: [rows[1]] });
});

test('die Kamera hat ein sichtbares Schliessen – auch ohne Taschenlampe', async () => {
  const { ScanDialog } = await load('components/scan/scan-dialog.tsx', {
    '@/components/scan/use-barcode-scanner': "export const useBarcodeScanner = () => ({ videoRef: null, state: 'denied', torch: null, setTorch() {} });",
    '@/components/erp/search-select': 'export const OptionRow = () => null;',
  });
  globalThis.window ??= globalThis;
  const html = renderToStaticMarkup(React.createElement(ScanDialog, {
    steps: [{ label: 'Stück', kind: 'object' }], onComplete() {}, onClose() {} }));
  assert.match(html, /<button[^>]*aria-label="Schliessen"/);
});

test('ein Prüfmittel fragt nur eine Messung – nie ein Ja/Nein, Text, Foto oder eine Unterschrift', async () => {
  const none = (names) => names.map((n) => `export const ${n} = () => null;`).join('\n');
  const { AnswerForm } = await load('components/erp/order/order-checks.tsx', {
    '@/lib/api': 'export const api = {};',
    '@/lib/use-action': 'export const useAction = () => ({ busy: false, error: null, run() {} });',
    '@/components/form/field': none(['Field']),
    '@/components/erp/controls': none(['Label']),
    '@/components/erp/hints': none(['ErrorText', 'Quiet']),
    '@/components/erp/signature-pad': none(['SignaturePad']),
    '@/components/erp/ui/action': `export const ACT_H = {};\n${none(['ActionButton', 'Steady'])}`,
    '@/components/erp/piece/piece-ui': 'export const findPiece = () => {};',
    '@/components/erp/object-select': 'export const ObjectSelect = (p) => p.label;',
  });
  const asks = (form) => renderToStaticMarkup(React.createElement(AnswerForm, { order: 1, lot: false, drafts: {},
    onChange() {}, remoteOk: false, points: [{ j: 0, form, ask: 'Mass', sample: 1 }] })).includes('Prüfmittel');
  assert.deepEqual(['number', 'yesno', 'text', 'photo', 'signature'].filter(asks), ['number']);
});
