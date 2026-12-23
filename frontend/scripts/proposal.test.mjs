/**
 * ►►► **Der Mensch sieht alles, worüber er entscheidet – und nichts geht still verloren.** ◄◄◄
 *
 * Befunde vor PR 1 der KI: die Karte liess Listen weg und zeigte höchstens acht Werte, eine Notiz verlor ihr Schloss,
 * eine E-Mail liess sich an der Karte absenden, ohne dass Empfänger oder Text zu sehen waren.
 *
 *     node --test scripts/proposal.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { calls, find, jsx, load, parse, strings, ts } from './lib/source.mjs';

const P = await load('lib/proposal.ts', {});
const M = await load('lib/open-message.ts', {
  '@/lib/api': 'export const api = {}; export const absentOn404 = () => null;',
  '@/lib/notice': 'export const tell = () => () => {};',
});
const { staysHome } = await load('lib/mail-draft.ts', {});

const PERSON = 100000005, OTHER = 100000009, ARTICLE = 100000300;
const h = (more) => ({ id: 7, object_id: PERSON, method: 'POST', path: '/api/v1/erp/orders', body: {}, state: 'open',
  waits_for: [], ...more });
const msg = (body, more) => h({ path: '/api/v1/erp/messages', body: { subject: 'S', body: 'T', ...body }, ...more });
const mail = (body, more) => msg({ channel: 'c100000001', to: [PERSON], ...body }, more);

test('jeder Wert steht da – auch Listen, auch der zehnte, auch ohne die Worte des Servers', () => {
  const body = Object.fromEntries(Array.from({ length: 12 }, (_, i) => [`f${i}`, i]));
  const rows = P.rowsOf(h({ body: { ...body, no: false, lines: [{ text: 'Kran', price: '5' }], leer: '' } }));
  assert.equal(rows.length, 14);
  assert.equal(rows.find((r) => r.field === 'lines').after, 'text: Kran, price: 5');
  assert.equal(rows.find((r) => r.field === 'no').after, 'Nein');
  const values = [{ field: 'phone', word: 'Telefon', before: '1', after: '2', known: true }];
  assert.deepEqual(P.rowsOf(h({ values, body })), values);
});

test('eine Nachricht nennt An, Cc, Bcc, Betreff, Text, Dokumente – und den Rest danach', () => {
  const rows = P.rowsOf(mail({ bcc: [OTHER], documents: [100000400], viewers: [] }, {
    mail: { to: ['A'], cc: [], bcc: ['B'], subject: 'S', body: 'T', documents: ['D'], incoming: false },
    values: [{ field: 'to', word: 'An', after: 'A' }, { field: 'viewers', word: 'Nur sichtbar für', after: 'nur ich' }] }));
  assert.deepEqual(rows.map((r) => `${r.word}: ${r.after}`), ['Art: E-Mail aus dem Postfach 100000001', 'An: A', 'Bcc: B',
    'Betreff: S', 'Text: T', 'Dokumente: D', 'Nur sichtbar für: nur ich']);
});

test('eine E-Mail wird nie an der Karte übernommen – auch nicht, wenn der Server es sagt', () => {
  for (const opens of [undefined, 'take', 'draft', 'form']) for (const at of ['talk', 'record']) {
    assert.equal(P.planOf(mail({}, { opens }), at, false).act, 'message');
  }
  assert.equal(P.planOf(msg({ channel: 'note' }), 'record', false).act, 'take');   // Gegenprobe: die Notiz schon
});

test('im Gespräch wird nie übernommen', () => {
  for (const opens of [undefined, 'take', 'draft', 'form']) for (const draft of [true, false]) {
    assert.notEqual(P.planOf(h({ opens }), 'talk', draft).act, 'take');
  }
});

test('was fehlt, sperrt «Übernehmen» mit Grund – und lässt einen Ausweg', () => {
  const plan = P.planOf(h({ opens: 'take', missing: 'der Preis.' }), 'record', false);
  assert.deepEqual(plan, { act: 'take', locked: 'Fehlt noch: der Preis.', byHand: true });
  assert.equal(P.planOf(h({ opens: 'take' }), 'record', false).locked, '');
  // Im Entwurf wird ergänzt – dort sperrt nichts.
  assert.equal(P.planOf(h({ opens: 'draft', missing: 'x' }), 'record', true).locked, '');
  assert.equal(P.missingOf(h({ missing_fields: { a: 'A fehlt.', b: 'B fehlt.' } })), 'A fehlt. B fehlt.');
});

test('das Formular am Datensatz: nie «Übernehmen», und es springt an seine Stelle', () => {
  assert.equal(P.planOf(h({ opens: 'form' }), 'record', false).act, 'form');
  const spot = (path) => P.spotOf({ path: ["", "api", "v1", "erp"].join("/") + path, object_id: 1 });
  assert.deepEqual(spot('/orders/100000200/money/bills'), { objectId: 100000200, part: 'ausgaben' });
  assert.deepEqual(spot('/orders/100000200/invoice'), { objectId: 100000200, part: 'geld' });
  assert.deepEqual(spot('/templates/100000201/versions'), { objectId: 100000201, part: 'fassungen' });
});

test('ein älterer Dienst ohne die neuen Felder: wie bisher', () => {
  assert.equal(P.planOf(h({}), 'record', false).act, 'take');
  assert.equal(P.planOf(h({}), 'record', true).act, 'draft');
  assert.equal(P.missingOf(h({})), '');
  // Eine Änderung, die leert, bleibt sichtbar; was vorher dort stand, weiss niemand (kein `known`).
  assert.deepEqual(P.rowsOf(h({ method: 'PATCH', body: { phone: '2', note: '' } })),
    [{ field: 'phone', word: 'phone', after: '2' }, { field: 'note', word: 'note', after: '' }]);
});

test('wer wartet, ist gesperrt', () => {
  assert.match(P.planOf(h({ state: 'waiting', waits_for: [3] }), 'record', false).locked, /Vorschlag 3/);
});

test('die Notiz behält Schloss und «Betrifft» – unlesbar heisst zu, nie offen', () => {
  const note = (body) => P.noteOf(msg({ channel: 'note', ...body }));
  assert.deepEqual(note({ viewers: [OTHER], about: [ARTICLE] }).viewers, [OTHER]);
  assert.deepEqual(note({ about: [ARTICLE] }).about, [ARTICLE]);
  assert.deepEqual(note({ viewers: 'kaputt' }).viewers, []);
  assert.deepEqual(note({ viewers: {} }).viewers, []);
  assert.equal(note({}).viewers, null);
  assert.equal(P.noteOf(msg({ channel: 'intern', to: [OTHER] })), null);
});

test('die Mail kommt ganz an; was die Eingabe nicht zeigt, ist genannt', () => {
  const full = P.messageOf(mail({ cc: [OTHER], bcc: [OTHER], documents: [100000400], about: [ARTICLE], viewers: [OTHER] }));
  assert.deepEqual([full.to, full.cc, full.bcc, full.documents, full.about, full.viewers, full.channel, full.lost],
    [[PERSON], [OTHER], [OTHER], [100000400], [ARTICLE], [OTHER], 'c100000001', []]);
  assert.match(P.messageOf(mail({ neu: 'x' })).lost.join(), /neu: x/);
  assert.match(P.messageOf(mail({ delivery: 'circular', to: [PERSON, OTHER], cc: [ARTICLE] })).lost.join(), /cc/);
  assert.match(P.messageOf(mail({ to: [PERSON, { $handgriff: 3 }] })).lost.join(), /aus Vorschlag 3/);
  assert.match(P.messageOf(mail({ invoice: { paper: 'invoice' } })).lost.join(), /invoice/);
  assert.match(P.messageOf(msg({ channel: 'phone', to: [PERSON], documents: [100000400] })).lost.join(), /documents/);
});

test('die Eingabe öffnet an einer beteiligten Person – ein Artikel hat keine', async () => {
  const isPerson = async (id) => id === PERSON || id === OTHER;
  const host = (x) => M.hostOf(P.messageOf(x), isPerson);
  assert.equal(await host(mail({ to: [OTHER] })), OTHER);
  assert.equal(await host(mail({ to: [OTHER], cc: [PERSON] })), PERSON);
  assert.equal(await host(msg({ channel: 'note' })), PERSON);
  assert.equal(await host(msg({ channel: 'note' }, { object_id: ARTICLE })), null);
  assert.equal(await host(msg({ channel: 'note', about: [OTHER] }, { object_id: ARTICLE })), OTHER);
});

test('die Person, an der sie geschrieben wird, steht nur unter «Betrifft», wenn der Vorschlag sie nennt', () => {
  const d = (more) => ({ person: OTHER, to: [], about: [], documents: [], subject: '', body: '', ...more });
  assert.equal(staysHome(d({})), true);
  assert.equal(staysHome(d({ handgriff: 7, place: ARTICLE })), false);
  assert.equal(staysHome(d({ handgriff: 7, place: OTHER })), true);
  assert.equal(staysHome(d({ handgriff: 7, place: ARTICLE, about: [{ object_id: OTHER, name: '' }] })), true);
});

test('die Abweisung steht am Wert, den sie meint – der Rest darunter, nichts doppelt', () => {
  const rows = [{ field: 'lines', word: 'Positionen' }];
  assert.deepEqual(P.placeErrors(rows, { 'lines.0.price': 'Zu tief.', lines: 'Zu tief.', due: 'Vorbei.' }),
    { at: { lines: ['Zu tief.'] }, rest: ['Vorbei.'] });
  assert.deepEqual(P.placeErrors([{ field: 'line', word: '' }], { 'lines.0': 'x' }).rest, ['x']);
});

test('was der Entwurf nicht zeigt, nennt er in den Worten des Servers', () => {
  const p = { body: { name: 'A', due: '2027-01-01', leer: '', x: { $handgriff: 4 } },
    values: [{ field: 'due', word: 'Fertig bis', after: '2027-01-01' }] };
  assert.deepEqual(P.leftOver(p, ['name', 'x']), ['Fertig bis: 2027-01-01', 'x: aus Vorschlag 4']);
  assert.deepEqual(P.leftOver(null, []), []);
});

/** Je Entwurf: die Felder, die er liest (`initial?.x`), und die, die er als übernommen meldet (`leftOver(…, [...])`). */
function drafts(sf) {
  return find(sf, (n) => ts.isFunctionDeclaration(n) && calls(n, 'leftOver').length > 0).map((fn) => ({
    name: fn.name.text,
    shown: jsx(fn, 'ProposalLeft').length > 0,
    read: new Set(find(fn, (n) => ts.isPropertyAccessExpression(n) && n.expression.getText() === 'initial').map((n) => n.name.text)),
    used: new Set(calls(fn, 'leftOver').flatMap((c) => find(c, ts.isArrayLiteralExpression).flatMap((a) =>
      a.elements.filter(ts.isStringLiteral).map((e) => e.text)))),
  }));
}
/** Die Anschriften sind eine Liste und kommen aus dem ganzen Vorschlag, nicht aus `initial`. */
const LISTS = new Set(['addresses']);
const wrong = (d) => [...d.used].filter((k) => !d.read.has(k) && !LISTS.has(k)).concat([...d.read].filter((k) => !d.used.has(k)));

test('jeder Entwurf nennt den Rest – und behauptet nur, was er wirklich liest', () => {
  const all = ['new-record', 'template/new-template', 'article/new-article', 'order/new-order']
    .flatMap((f) => drafts(parse(`components/erp/${f}.tsx`)));
  assert.deepEqual(all.map((d) => d.name).sort(), ['NewArticle', 'NewCompany', 'NewOrder', 'NewPerson', 'NewTemplate']);
  for (const d of all) { assert.ok(d.shown, d.name); assert.deepEqual(wrong(d), [], d.name); }
  for (const f of ['document-draft', 'communication/composer']) {
    assert.ok(jsx(parse(`components/erp/${f}.tsx`), 'ProposalLeft').length, f);
  }
});

test('Gegenprobe: ein behauptetes, nie gelesenes Feld fällt auf', () => {
  const [d] = drafts(parse(`function X({ initial, p }) { const a = initial?.name; const l = leftOver(p, ['name', 'due']); return null; }`, { text: true }));
  assert.deepEqual(wrong(d), ['due']);
});

test('eine Nachricht hat genau einen Weg in die Eingabe', () => {
  const card = parse('components/erp/capture/handgriff-card.tsx');
  assert.equal(calls(card, 'openMessage').length, 1);
  assert.ok(!strings(card).some((s) => /messages/.test(s.text)));
});
