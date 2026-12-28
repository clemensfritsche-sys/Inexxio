/**
 * ►►► **Was die Klickprüfung vom 22.12.2026 fand – als Bild** (echte Bauteile, gezeichnet ohne Browser). ◄◄◄
 *
 * Bug-Formen: eine Lücke in den Kosten stand als 0.00 da, das Ergebnis darüber wie fertig · ein Stück des Kunden sah aus wie unseres · «Heute geprüft, gilt bis …» klang, als wäre
 * geprüft worden · «Frei bei uns 3» und «3 frei bei uns» nebeneinander.
 *
 *     node --test scripts/klickpruefung.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { calls, find, jsx, load, parse, ts } from './lib/source.mjs';

const React = (await import('react')).default;
const { renderToStaticMarkup } = (await import('react-dom/server')).default;
const stubs = {
  '@tanstack/react-query': `
    export const useQuery = ({ queryKey, select = (x) => x }) => { const got = globalThis.answers[queryKey[0]]; return { data: got && select(got) }; };
    export const useQueryClient = () => ({ setQueryData() {}, invalidateQueries() {} });`,
  '@/lib/api': 'export const api = {}; export class ApiError extends Error {}',
  '@/lib/queries': 'export const qk = new Proxy({}, { get: (_t, k) => () => [k] }); export const useDebouncedQuery = () => ({});',
  '@/components/erp/capture/capture-context': 'export const useCapture = () => null;',
  '@/components/erp/detail-frame': `
    export const Card = ({ children }) => children; export const TodoAt = ({ children }) => children;
    export const TodoChip = () => null; export const TileRow = ({ children }) => children; export const SectionSep = ({ label }) => label;`,
  '@/components/erp/object-select': 'export const ObjectSelect = () => null;',
  '@/components/erp/obj-id': 'export const ObjId = ({ value }) => value; export const useErpNav = () => null;',
  '@/components/erp/time/time-ui': 'export const hm = (m) => String(m);',
  '@/components/form/field': 'export const Field = () => null; export const DayField = () => null;',
};
const text = (C, props) => renderToStaticMarkup(React.createElement(C, props)).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').replaceAll('&#x27;', "'");

test('Kosten mit Lücke: «—» statt 0.00, die Lücke vor dem Ergebnis, «unvollständig»', async () => {
  const { OrderCosts } = await load('components/erp/order/order-costs.tsx', stubs);
  const cost = { price: '240.00', material: '0.00', outside: '0.00', labour: '100.00', left: '140.00', minutes: 60,
    rate: '1200.5', orders: 1, final: true, provisional: false, per_hour: null, gaps: [{ line: 'material', text: 'Stück 1 ohne Preis' }] };
  globalThis.answers = { orderCosts: cost };
  const shown = text(OrderCosts, { order: 1 });
  assert.match(shown, /Material\s+— Fremd/);
  assert.match(shown, /Fremdleistungen\s+0\.00/, 'ohne Lücke ist 0.00 eine Auskunft');
  assert.ok(shown.indexOf('ohne Preis') < shown.indexOf('Bleibt (unvollständig)'), shown);
  assert.match(shown, /zu CHF 1'200\.50/);
  globalThis.answers = { orderCosts: { ...cost, gaps: [] } };
  assert.doesNotMatch(text(OrderCosts, { order: 1 }), /unvollständig/);
});

test('«Bilanz und Gewinn»: ein Verlust heisst Verlust, und was fehlt, steht als Satz da', async () => {
  globalThis.window ??= { matchMedia: () => ({ matches: true }) };
  const { CompanyLedger } = await load('components/erp/company-ledger.tsx', { ...stubs,
    './company-books': 'export const Books = () => null;', './company-year-end': 'export const YearEndPart = () => null;', '@/components/erp/pay/pay-ui': 'export const DocLink = () => null;',
    '@/components/form/field': 'export const Field = () => null; export const DayField = () => null; export const SelectField = () => null;' });
  globalThis.answers = { companyLedger: { month: '2027-03', since: '2027-01-01', from_last_year: null, final: false, months: ['2027-03'], profit: '-1200.00', bank: '500.00', own: '18800.00',
    before: '0', parts: [{ key: 'profit', amount: '-1200.00', groups: [] }, { key: 'equity', amount: '20000.00', groups: [] }],
    warning: null, left_out: [], unclear: 1, differences: ['Bank: gebucht 1, auf dem Auszug 2.'], moves: [], accounts: [], export_years: [2027], closed: null,
    written: null, due: 1, halt: 'Zuerst liest eine Person von aussen den Kontenplan gegen.', plan: { state: 'none' } } };
  const shown = text(CompanyLedger, { company: 1 });
  assert.match(shown, /Verlust seit 1\. Januar/);
  assert.match(shown, /−1'200\.00/);
  assert.match(shown, /Eine Bankzeile ist/);
  assert.match(shown, /auf dem Auszug 2/);
  assert.match(shown, /Zuerst liest eine Person von aussen/);
});

test('ein Stück des Kunden heisst so, unseres nicht', async () => {
  const { PieceLine } = await load('components/erp/piece/piece-ui.tsx', stubs);
  const p = { object_id: 1, state: 'free', created_at: '2026-12-01T10:00:00Z', rest: '1', content: '1', unit: 'Stk',
    version_nr: '2-1', cost: null, origin: 'customer' };
  assert.match(text(PieceLine, { p }), /Vom Kunden/);
  assert.doesNotMatch(text(PieceLine, { p: { ...p, origin: 'supplier' } }), /Vom Kunden/);
});

test('«Frei bei uns» steht einmal da', async () => {
  const { ArticleStock } = await load('components/erp/piece/article-stock.tsx', stubs);
  const stock = { free: '3', unit: 'Stk', by_state: { free: 3, in_order: 1 }, pieces: [], may_receive: false };
  globalThis.answers = { stock };
  const shown = text(ArticleStock, { article: { object_id: 1 } });
  assert.equal(shown.match(/frei bei uns/gi).length, 1, shown);
  assert.match(shown, /1 im Auftrag/);
  globalThis.answers = { stock: { ...stock, free: '7.5' } };
  assert.match(text(ArticleStock, { article: { object_id: 1 } }), /3 frei bei uns/, 'Meter und Stücke sind zweierlei');
});

test('die nächste Prüfung ist eine Rechnung, keine Behauptung', async () => {
  const { Deadlines } = await load('components/erp/deadlines.tsx', stubs);
  globalThis.answers = { deadlines: [], nextCheck: { until: '2027-12-22', at_meter: null } };
  assert.match(text(Deadlines, { objectId: 1, piece: true }), /Würde heute geprüft: gültig bis 22\.12\.2027/);
});

test('die Sätze einer Freigabe stehen auch beim Knopf', () => {
  // Bug-Form: bei `content.steps.…` stand der Satz nur weit oben am Schritt – der Knopf tat scheinbar nichts.
  const sf = parse('components/erp/template/template-flow.tsx');
  const [node] = jsx(sf, 'ErrorText');
  const guard = find(sf, (n) => ts.isBinaryExpression(n) && n.right === node.parent || (ts.isBinaryExpression(n) && n.right === node))[0];
  assert.ok(guard, 'die Bedingung vor dem Satz');
  assert.doesNotMatch(guard.left.getText(sf), /content\.steps/);
  assert.ok(calls(sf, 'jumpTo').length, 'und die Seite geht zum Feld');
});

test('kein Knopf, der nichts tut, und nichts Getipptes überschrieben', () => {
  const source = (rel) => parse(rel).text;
  // G18: der rote Hauptknopf im Kopf stand auch da, wenn seine Stufe nicht ging.
  const order = source('components/erp/order/order-detail.tsx');
  assert.match(order.split('function useMainStep')[1], /return may\[key\] \? key : null;/);
  assert.match(order.split('function MainButton')[1], /const key = useMainStep\(order\);\s+if \(!money \|\| !key\) return null;/);
  // Die Bankdatei bot jedem Personal «einlesen» an; der Server wies ab.
  assert.match(source('components/erp/company-books.tsx'), /const bankFile = mayBook && \([\s\S]{0,300}<BankFile/);
  // G10: das Papier der KI ersetzte Art und Name, die die Person eben getippt hatte.
  const draft = source('components/erp/document-draft.tsx').split('onPaper=')[1];
  assert.match(draft, /p\.art && !typed\.art/);
  assert.match(draft, /p\.name && !typed\.name/);
  // G11: «Neu anlegen» vergass den offenen Datensatz.
  assert.match(source('app/(erp)/erp/page.tsx'), /onCreate=\{\(t\) => startCreate\(t, seedHere\(t\)\)\}/);
});

const realField = ({ '@/components/form/field': _f, ...rest }) => rest;

test('Abo: der Knopf nennt den Termin, den er auslässt, und was danach kommt; vor dem Ende heisst es «Früher kündigen»', async () => {
  const { OrderLoop } = await load('components/erp/order/order-loop.tsx', realField({ ...stubs, '@/components/erp/detail-frame': `${stubs['@/components/erp/detail-frame']} export const ReadField = () => null;`,
    '@/components/erp/order/order-money': `export const ORDER_MONEY_PART = 'geld'; export const useOrderMoney = () => ({ may_cancel: true });`,
    './order-money': `export const ORDER_MONEY_PART = 'geld'; export const useOrderMoney = () => ({ may_cancel: true });`,
    './order-form': 'export const openMoneyForm = () => {};' }));
  const loop = { root: 1, rent: false, every: 'month', first_on: '2027-01-01', until: null, ended: false, missed: 0, stop: null,
    next: { on: '2027-05-01', missed: false, waiting: false, sentence: 'Der nächste entsteht am 20.04.2027.' }, later: ['2027-06-01', '2027-07-01'], rows: [], ends: [] };
  const shown = (more) => { globalThis.answers = { orderLoop: { ...loop, ...more } }; return text(OrderLoop, { order: { object_id: 1 } }); };
  assert.match(shown({}), /01\.05\.2027 auslassen/);
  assert.match(shown({}), /Danach 01\.06\.2027, 01\.07\.2027 …/);
  assert.match(shown({}), / Kündigen/);
  assert.match(shown({ until: '2027-12-31' }), /Früher kündigen/);
  assert.doesNotMatch(shown({ next: null, until: '2027-04-30', later: [] }), /ündigen/, 'kommt nichts mehr, gibt es nichts zu kündigen');
  assert.match(shown({ rent: true, ends: ['2027-05-31'] }), / Kündigen/);
  const row = (state) => ({ rows: [{ on: '2027-04-01', order: 1, state }] });
  assert.match(shown(row('open')), /Diesen Auftrag stornieren/, 'der Auftrag ist schon da – absagen heisst stornieren');
  assert.doesNotMatch(shown(row('done')), /Diesen Auftrag stornieren/);
});

test('Weglassen: wer es verlangte, zieht es zurück; wer bestätigen dürfte, lehnt ab; zurückgenommen steht es mit Grund da', async () => {
  const { Deviations } = await load('components/erp/order/order-deviations.tsx', realField(stubs));
  const d = { id: 5, kind: 'drop', step: 1, point: 0, piece: null, by: 'Anna', at: '2026-12-22T09:00:00Z', reason: 'Verklickt', void: false,
    needs_confirm: true, may_confirm: false, confirm_problem: 'Das bestätigt jemand anderes.', may_withdraw: true };
  const point = { j: 0, ask: 'Sitzt der Anschlag?', dropped: false, drop_waiting: true };
  const data = (dev, p = point) => ({ finished: false, steps: [{ n: 1, what: 'Anreissen', checks: [p] }], deviations: dev ? [dev] : [] });
  const shown = (dev, p) => text(Deviations, { order: 1, data: data(dev, p) });
  assert.match(shown(d), /Zurückziehen/);
  assert.doesNotMatch(shown(d), /Prüfpunkt weglassen/, 'verlangt ist verlangt');
  assert.match(shown({ ...d, may_confirm: true }), /Bestätigen.*Ablehnen/);
  assert.match(shown({ ...d, may_withdraw: false, needs_confirm: false, withdrawn_by: 'Anna', withdrawn_reason: 'Falscher Punkt' }), /Zurückgenommen von Anna – Falscher Punkt/);
  assert.match(shown(null, { ...point, drop_waiting: false }), /Prüfpunkt weglassen/);
  assert.doesNotMatch(shown(null, { ...point, drop_waiting: false, dropped: true }), /Prüfpunkt weglassen/);
});

test('«Jetzt» ohne Aufgabe: steht unten eine, sagt der Satz es – nie «Nichts für dich»', async () => {
  const { Now } = await load('components/erp/now.tsx', { ...stubs,
    '@/components/erp/week': 'export const hasContent = () => false; export const useWeek = () => ({}); export const Week = () => null;' });
  const t = { key: 'a', object_id: 1, name: 'Rahmen', what: 'Schweissen', n: 1 };
  globalThis.answers = { feed: { now: { mine: null, next: [t], orders: [] } } };
  assert.match(text(Now, {}), /noch keine Aufgabe genommen – tippe unten eine an/);
  globalThis.answers = { feed: { now: { mine: null, next: [], orders: [t] } } };
  assert.match(text(Now, {}), /Nichts für dich gerade\./);
});

test('Lohn vor dem ersten Vertrag: ein Satz, keine leeren Kästen', async () => {
  const none = (...n) => n.map((x) => `export const ${x} = () => null;`).join('\n');
  const { PayCard } = await load('components/erp/pay/pay-card.tsx', { ...realField(stubs),
    '@/components/erp/detail-frame': 'export const Card = ({ children }) => children; export const TileRow = Card; export const TileStack = Card; export const SectionSep = () => null; export const TodoChip = () => null;',
    '@/components/erp/document-draft': none('DraftSheet'),
    '../time/time-contracts': none('Contracts'), '../time/time-ui': 'export const HR = null;',
    './pay-leaving': none('PayCut', 'PayLeaving'), './pay-lines': 'export const PayLines = () => "Abrechnungen";',
    './pay-time': none('PayRegistrations'), './pay-year': 'export const PayCertificate = () => "Ausweis";',
    './staff-facts': none('StaffFacts') });
  const empty = { slips: [], lines: [], expenses: [], registrations: [], certificates: [], vacation_cut: [] };
  const shown = (contracts, pay) => {
    globalThis.answers = { time: { contracts, vocab: { texts: {} } }, pay: { facts: [], may_admin: true }, paySlips: pay };
    return text(PayCard, { person: 1 });
  };
  assert.match(shown([], empty), /beginnen mit dem ersten Vertrag/);
  assert.doesNotMatch(shown([], empty), /Abrechnungen Ausweis|AbrechnungenAusweis/);
  assert.match(shown([{ id: 1 }], empty), /Abrechnungen ?Ausweis/);
  assert.match(shown([], { ...empty, slips: [{}] }), /Abrechnungen ?Ausweis/, 'wer Papiere hat, sieht sie auch ohne Vertrag');
});

test('Berichtigen sagt vorher, was mit der Sperre geschieht – sicherheitsrelevant hebt sie die zweite Person auf (C9)', async () => {
  const { CorrectForm } = await load('components/erp/order/order-steps.tsx', {
    ...stubs, './order-checks': 'export const AnswerForm = () => null; export const isLot = () => false; export const PointList = () => null; export const SecondCheck = () => null;',
    './order-deviations': 'export const AnswerLines = () => null; export const Deviations = () => null; export const VersionProposal = () => null;',
    './order-uses': 'export const FactUses = () => null; export const MaterialBlock = () => null; export const UseInputs = () => null; export const UsePlans = () => null;',
    './order-documents': 'export const StepDocuments = () => null;',
    './order-dates': 'export const StepTermin = () => null; export const useOrderDates = () => [];',
    '@/components/scan/scan-provider': 'export const useScan = () => null;',
    '@/components/erp/detail-frame': 'export const Card = null; export const TakeTask = null; export const TodoAt = null; export const TodoChip = null; export const useFold = null;',
  });
  const data = (stays) => ({ steps: [{ n: 1, checks: [{ j: 0 }], units: [{ piece: 7, state: 'blocked' }] }], pieces: [{ object_id: 7, release_problem: stays }] });
  const props = { order: 1, f: { step: 1, piece: 7 }, a: { point: 0, good: false }, onDone() {} };
  assert.match(text(CorrectForm, { ...props, data: data(null) }), /ist das Stück nicht mehr gesperrt/);
  const two = text(CorrectForm, { ...props, data: data('Das kann Lena.') });
  assert.match(two, /gesperrt bleibt das Stück noch\. Das kann Lena\./);
  assert.doesNotMatch(two, /nicht mehr gesperrt/);
});
