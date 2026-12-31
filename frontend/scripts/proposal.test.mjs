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
  opens: 'take', values: [], ...more });
const msg = (body, more) => h({ path: '/api/v1/erp/messages', body: { subject: 'S', body: 'T', ...body }, ...more });
const mail = (body, more) => msg({ channel: 'c100000001', to: [PERSON], ...body }, more);

test('jeder Wert des Servers steht da – auch der zehnte', () => {
  const values = Array.from({ length: 12 }, (_, i) => ({ field: `f${i}`, word: `F${i}`, before: '1', after: '2', known: true }));
  assert.deepEqual(P.rowsOf(h({ values })), values);
});

test('eine Nachricht nennt An, Cc, Bcc, Betreff, Text, Dokumente – und den Rest danach', () => {
  const rows = P.rowsOf(mail({ bcc: [OTHER], documents: [100000400], viewers: [] }, {
    mail: { to: ['A'], cc: [], bcc: ['B'], subject: 'S', body: 'T', documents: ['D'], incoming: false },
    values: [{ field: 'to', word: 'An', after: 'A' }, { field: 'viewers', word: 'Nur sichtbar für', after: 'nur ich' }] }));
  assert.deepEqual(rows.map((r) => `${r.word}: ${r.after}`), ['Art: E-Mail aus dem Postfach 100000001', 'An: A', 'Bcc: B',
    'Betreff: S', 'Text: T', 'Dokumente: D', 'Nur sichtbar für: nur ich']);
});

test('eine Nachricht wird nie an der Karte übernommen – Mail, Notiz, Intern und Anruf öffnen in der Eingabe (U125)', () => {
  for (const opens of ['take', 'draft', 'form']) for (const at of ['talk', 'record']) {
    for (const m of [mail({}, { opens }), ...['note', 'intern', 'phone'].map((channel) => msg({ channel }, { opens }))]) {
      assert.equal(P.planOf(m, at, false).act, 'message');
    }
  }
  assert.equal(P.planOf(h({ opens: 'take', method: 'PATCH' }), 'record', false).act, 'take');   // Gegenprobe: eine Änderung schon
});

test('im Gespräch wird nie übernommen', () => {
  for (const opens of ['take', 'draft', 'form']) for (const draft of [true, false]) {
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
  const at = (path, where = 'record') => P.planOf(h({ opens: 'form', state: 'open', method: 'POST', object_id: 100000200,
    path: ['', 'api', 'v1', 'erp'].join('/') + path }), where, false);
  assert.equal(at('/orders/100000200/invoice').act, 'form');
  // Ohne bekannte Stelle täte «Öffnen» am Datensatz nichts – dann ein Satz und «Von Hand erledigt»; aus dem Gespräch zur Karte.
  assert.deepEqual(at('/records/100000200/sign-out'), { act: 'hand', locked: '', byHand: true });
  assert.equal(at('/records/100000200/sign-out', 'talk').act, 'record');
  assert.equal(at('/records/100000999/sign-out').act, 'form');           // steht an einem anderen Datensatz: dorthin
  const spot = (path) => P.spotOf({ path: ["", "api", "v1", "erp"].join("/") + path, object_id: 1 });
  assert.deepEqual(spot('/orders/100000200/money/bills'), { objectId: 100000200, part: 'ausgaben' });
  assert.deepEqual(spot('/orders/100000200/invoice'), { objectId: 100000200, part: 'geld' });
  assert.equal(spot('/orders/100000200/steps/12/done').part, 'step:12');
  assert.equal(spot('/orders/100000200/finish').part, 'schluss');
  assert.deepEqual(spot('/templates/100000201/versions'), { objectId: 100000201, part: 'freigeben' });
});

test('die Offerte und die Fassung öffnen ausgefüllt und melden sich selbst zurück – «Von Hand erledigt» steht nur bei den anderen', () => {
  const at = (path) => h({ method: 'POST', opens: 'form', state: 'open', path: ['', 'api', 'v1', 'erp'].join('/') + path });
  assert.equal(P.filledForm(at('/orders/100000200/money/offer')), 'offer');
  assert.equal(P.filledForm(at('/orders/100000200/money/offer/preview')), null);
  for (const kind of ['articles', 'templates']) {
    assert.equal(P.filledForm(at(`/${kind}/100000200/versions`)), 'version');
    assert.equal(P.planOf(at(`/${kind}/100000200/versions`), 'record', false).byHand, false);
  }
  assert.equal(P.planOf(at('/orders/100000200/money/offer'), 'record', false).byHand, false);
  assert.equal(P.planOf(at('/orders/100000200/invoice'), 'record', false).byHand, true);
});

test('die Notiz behält Schloss und «Betrifft» – unlesbar heisst zu, nie offen', () => {
  const note = (body) => P.messageOf(msg({ channel: 'note', ...body }));
  assert.deepEqual(note({ viewers: [OTHER], about: [ARTICLE] }).viewers, [OTHER]);
  assert.deepEqual(note({ about: [ARTICLE] }).about, [ARTICLE]);
  assert.deepEqual(note({ viewers: 'kaputt' }).viewers, []);
  assert.deepEqual(note({ viewers: {} }).viewers, []);
  assert.equal(note({}).viewers, null);
  assert.equal(note({}).note, true);
  assert.equal(P.messageOf(msg({ channel: 'intern', to: [OTHER] })).note, false);
});

test('die Mail kommt ganz an; was die Eingabe nicht zeigt, ist genannt', () => {
  const full = P.messageOf(mail({ cc: [OTHER], bcc: [OTHER], documents: [100000400], about: [ARTICLE], viewers: [OTHER] }));
  assert.deepEqual([full.to, full.cc, full.bcc, full.documents, full.about, full.viewers, full.channel, full.lost],
    [[PERSON], [OTHER], [OTHER], [100000400], [ARTICLE], [OTHER], 'c100000001', []]);
  assert.match(P.messageOf(mail({ neu: 'x' })).lost.join(), /neu: x/);
  assert.match(P.messageOf(mail({ delivery: 'circular', to: [PERSON, OTHER], cc: [ARTICLE] })).lost.join(), /cc/);
  assert.match(P.messageOf(mail({ to: [PERSON, 'Meier'] })).lost.join(), /Meier/);
  assert.match(P.messageOf(mail({ invoice: { paper: 'invoice' } })).lost.join(), /invoice/);
  assert.match(P.messageOf(msg({ channel: 'phone', to: [PERSON], documents: [100000400] })).lost.join(), /documents/);
});

test('Mail und Anruf öffnen an einer beteiligten Person, Intern und Notiz am Datensatz des Vorschlags', async () => {
  const isPerson = async (id) => id === PERSON || id === OTHER;
  const host = (x) => M.hostOf(P.messageOf(x), isPerson);
  assert.equal(await host(mail({ to: [OTHER] })), OTHER);
  assert.equal(await host(mail({ to: [OTHER], cc: [PERSON] })), PERSON);
  assert.equal(await host(msg({ channel: 'note' })), PERSON);
  assert.equal(await host(msg({ channel: 'note' }, { object_id: ARTICLE })), ARTICLE);
  assert.equal(await host(msg({ channel: 'note', about: [OTHER] }, { object_id: ARTICLE })), ARTICLE);
  assert.equal(await host(msg({ channel: 'intern', to: [OTHER] }, { object_id: ARTICLE })), ARTICLE);
  assert.equal(await host(msg({ channel: 'phone' }, { object_id: ARTICLE })), null);     // ein Anruf braucht eine Person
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
  const p = { body: { name: 'A', due: '2027-01-01', leer: '', x: 4 },
    values: [{ field: 'due', word: 'Fertig bis', after: '2027-01-01' }] };
  assert.deepEqual(P.leftOver(p, ['name', 'x']), ['Fertig bis: 2027-01-01']);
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
/** Listen und die neue Firma kommen aus dem ganzen Vorschlag, nicht aus `initial`. */
const LISTS = new Set(['addresses', 'new_company', 'lines', 'removals']);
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

test('die Anschrift eines Vorschlags ist im Entwurf sichtbar: je Konto genau eine Rechnungs- und eine Lieferadresse', () => {
  const at = (street1, more) => ({ street1, zip: '9546', city: 'Tuttwil', ...more });
  const said = (addresses) => P.addressesOf({ addresses })
    .map((a) => `${a.account} ${a.street1} ${a.is_default_billing ? 'R' : '-'}${a.is_default_delivery ? 'L' : '-'}`);
  assert.deepEqual(said([at('A')]), ['private A RL']);
  assert.deepEqual(said([at('A', { account: 'business' }), at('B'), at('C')]), ['business A RL', 'private B RL', 'private C --']);
  assert.deepEqual(said([at('A'), at('B', { is_default_delivery: true })]), ['private A R-', 'private B -L']);
  assert.deepEqual(P.addressesOf(null), []);
});
