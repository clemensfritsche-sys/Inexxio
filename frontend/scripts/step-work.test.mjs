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
import { files, load, read } from './lib/source.mjs';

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

test('gezählt werden die Schritte je Stück, und es steht dabei, woraus die Zahl kommt; ein gesperrtes Stück ist fertig, nie «erledigt»', () => {
  const pieces = [{}, {}, {}];
  assert.equal(w.progressText({ finished: false, done: 5, total: 9, blocked: 0, pieces }), '5 von 9 erledigt (3 Stück, je 3 Schritte)');
  assert.equal(w.progressText({ finished: false, done: 0, total: 3, blocked: 0, pieces: [{}] }), '0 von 3 Schritten erledigt');
  assert.equal(w.progressText({ finished: false, done: 0, total: 1, blocked: 0, pieces: [] }), '0 von 1 Schritt erledigt');
  assert.equal(w.stepsDone(2, 9), '2 von 9 erledigt');
  assert.equal(w.progressText({ finished: true, done: 9, total: 9, blocked: 0, pieces }), 'Fertig – jeder Schritt ist erledigt.');
  assert.equal(w.progressText({ finished: true, done: 5, total: 9, blocked: 2, pieces }), 'Fertig – 1 gut, 2 gesperrt.');
});

test('EIN schwarzer Knopf: am Schritt, den ich genommen habe, sonst am ersten, der dran ist', () => {
  const s = (n, state, more = {}, mine = false) => ({ n, what: `S${n}`, units: [unit(1, state, more)], task: { mine } });
  const three = [s(1, 'done'), s(2, 'next', { may_do: true }), s(3, 'next', { may_do: true })];
  assert.equal(w.leadStep(three), 2);
  assert.equal(w.leadStep([three[0], three[1], s(3, 'next', { may_do: true }, true)]), 3);
  assert.equal(w.leadStep([s(1, 'check'), s(2, 'wait', { may_do: true, early: 'vor der Prüfung' })]), null, 'vor der Prüfung drängt sich nicht auf');
  assert.equal(w.doLabel(three[1]), 'S2 erledigen');
  assert.equal(w.doLabel(s(1, 'rework', { may_do: true })), 'Nacharbeit erledigen');
});

test('ein weiteres Stück nur, solange etwas fehlt – was niemand kennt, bleibt offen', () => {
  const plan = { j: 0, asset: false, quantity: '6', suggest: [{ object_id: 7, rest: '4' }, { object_id: 8, rest: '12' }] };
  const d = (...pieces) => ({ pieces, scanned: false });
  assert.equal(w.needsMore(plan, d()), true);
  assert.equal(w.needsMore(plan, d(7)), true, '4 von 6');
  assert.equal(w.needsMore(plan, d(7, 8)), false);
  assert.equal(w.needsMore(plan, d(8)), false);
  assert.equal(w.needsMore(plan, d(99)), true, 'der Rest eines fremden Stücks ist unbekannt');
  assert.equal(w.needsMore({ ...plan, asset: true }, d(7)), false, 'ein Betriebsmittel wird genau einmal belegt');
  assert.equal(w.needsMore({ ...plan, quantity: '0.3', suggest: [{ object_id: 7, rest: '0.1' }, { object_id: 8, rest: '0.2' }] }, d(7, 8)), false);
});

test('die Vorschläge lassen sich antippen – ohne Scan, mit dem Grund; danach fragt nichts mehr', async () => {
  const { UseInputs } = await load('components/erp/order/order-uses.tsx', {
    '@/lib/api': 'export const api = {}; export class ApiError extends Error {}',
    '@/components/scan/scan-provider': 'export const useScan = () => () => {};',
    '@/components/erp/obj-id': 'export const ObjId = ({ value }) => value;',
    '@/components/form/field': 'export const Field = () => null;',
    '@/components/erp/piece/piece-ui': 'export const findPiece = () => {};',
  });
  const step = { uses: [{ j: 0, asset: false, name: 'Rohr', unit: 'm', quantity: '6', suggest: [{ object_id: 7, rest: '12', lot: null, where: 'Lager A' }] }] };
  const shown = (drafts) => renderToStaticMarkup(React.createElement(UseInputs, { step, drafts, onChange() {} }));
  assert.match(shown({}), /<button[^>]*erp-source[^>]*>.*?000000007.*?Lager A/s);
  assert.match(shown({}), /Rohr scannen/);
  assert.doesNotMatch(shown({ 0: { pieces: [7], scanned: false } }), /scannen|erp-source/);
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
  const listed = (step) => renderToStaticMarkup(React.createElement(ScanDialog, { steps: [step], onComplete() {}, onClose() {} }));
  assert.equal((listed({ kind: 'object', candidates: [{ objectId: 100000007, label: 'Rohr' }] }).match(/<button/g) ?? []).length, 2,
    'ohne Kamera steht die Auswahl da, ohne dass man tippt');
  assert.equal((listed({ kind: 'object', expected: 100000007 }).match(/<button/g) ?? []).length, 1, 'eine Verifikation verrät ihre Nummer nie');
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

// ── Bahn mit Ziel (U59) ──────────────────────────────────────────────────────

test('die Bahn sagt, was fehlt – und nichts, wenn der Server es annimmt', async () => {
  const a = await load('lib/check-answers.ts', {});
  const point = (j, form, ask, more = {}) => ({ j, form, ask, by: 'doer', count: null, ...more });
  const yes = point(0, 'yesno', 'Naht i. O.?');
  const photo = point(1, 'photo', 'Typenschild');
  const sign = point(2, 'signature', 'Abnahme');
  assert.deepEqual(a.missingAnswers([yes, photo, sign], {}, false), ['«Naht i. O.?»', 'Foto zu «Typenschild»', '«Abnahme»']);
  assert.deepEqual(a.missingAnswers([yes, photo, sign], {
    0: { values: ['nein'] }, 1: { values: [], document: 100000123 }, 2: { values: ['Meier'], image: 'data:…' },
  }, false), []);
  assert.deepEqual(a.missingAnswers([sign], { 2: { values: ['Meier'] } }, false), ['Unterschrift zu «Abnahme»']);

  assert.deepEqual(w.missingUses({ uses: [{ j: 0, name: 'Rohr' }, { j: 1, name: 'Presse' }] }, { 0: { pieces: [1] } }), ['Presse scannen']);
  assert.equal(w.lockText([]), null);
});

test('Nacharbeit: das Material steckt schon darin – gefragt wird nur, was dazukam', () => {
  const rohr = { j: 0, name: 'Rohr', asset: false, quantity: '6', suggest: [{ object_id: 7, rest: '4' }] };
  const step = { uses: [rohr, { j: 1, name: 'Presse', asset: true, suggest: [] }] };
  assert.deepEqual(w.missingUses(step, {}, true), ['Presse scannen'], 'ein Betriebsmittel wird wieder belegt');
  assert.equal(w.needsMore(rohr, { pieces: [], scanned: false }, true), false);
  const extra = { pieces: [], scanned: false, quantity: '1,5' };
  assert.deepEqual(w.missingUses(step, { 0: extra, 1: { pieces: [9] } }, true), ['Rohr scannen']);
  assert.equal(w.needsMore(rohr, extra, true), true);
  assert.equal(w.needsMore(rohr, { ...extra, pieces: [7] }, true), false, '4 decken 1.5');
  const used = { 0: { pieces: [7], scanned: true, quantity: '1,5' } };
  assert.equal(w.usesOut(used, null, true)[0].quantity, '1,5');
  assert.equal('quantity' in w.usesOut(used, null)[0], false, 'beim ersten Mal steht die Menge in der Vorlage');
});

test('die Bahn sagt, was zuerst kommt', () => {
  assert.equal(w.lockText(['«Spaltmass»']), 'Noch: «Spaltmass»');
  assert.equal(w.lockText(['Rohr scannen', '«Spaltmass»']), 'Zuerst: Rohr scannen');
});

test('ein Schieber, eine Grundlage: Zug nur in lib/wave, Bahn nur über lib/use-slide', () => {
  const own = files().filter((f) => /onPointerMove|'pointermove'/.test(read(f)) && /slide|swipe/i.test(f) && f !== 'lib/use-slide.ts');
  assert.deepEqual(own, [], 'eigener Zug am Griff statt lib/use-slide');
  for (const f of ['components/erp/ui/slide-rail.tsx', 'components/erp/time/time-swipe.tsx']) assert.match(read(f), /useSlide\(/);
});

test('die Bahn: ihr Ziel ist ein echter Knopf, gesperrt sagt er es an', async () => {
  const { SlideRail } = await load('components/erp/ui/slide-rail.tsx', {
    '@/lib/use-slide': 'export const useSlide = () => ({ rail: { current: null }, grip: { current: null }, to() {}, nudge() {} });',
  });
  const html = (p) => renderToStaticMarkup(React.createElement(SlideRail, { label: 'Malen erledigen', busy: false, failed: false, onDone() {}, ...p }));
  assert.match(html({}), /<button type="button"[^>]*aria-label="Malen erledigen"[^>]*aria-disabled="false"/);
  const lock = html({ lock: 'Noch: «Spaltmass»' });
  assert.ok(lock.includes('data-state="lock"') && lock.includes('Noch: «Spaltmass»') && lock.includes('aria-disabled="true"'));
  assert.match(html({ busy: true }), /Wird gespeichert/);
});
