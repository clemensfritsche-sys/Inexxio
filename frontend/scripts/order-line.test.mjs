/**
 * ►►► **Die Linie eines Auftrags** (`lib/order-line`) ◄◄◄
 *
 * Was dazukommt, steht auf der Linie; was schiefgeht, steht daneben; aufhalten dürfen nur Geld, Ja und Tür.
 * Bug-Formen: ein Geldpunkt am internen Auftrag, «18 von 18» statt «18 von 20», ein Schloss, das nichts hält, ein
 * offener Punkt am stornierten Auftrag, eine Nacharbeit, die niemand sieht.
 *
 *     node --test scripts/order-line.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const { orderLine, placeOf } = await load('lib/order-line.ts', {});
const DAY = '2027-01-12';
const unit = (state, piece = 1, more = {}) => ({ piece, state, passes: state === 'done' ? 1 : 0, may_do: state === 'next', early: null, ...more });
const step = (n, what, units, more = {}) => ({ n, what, who: ['Bauen'], where: 'here', units, checks: [], uses: [], documents: [], task: null, check_task: null, may_skip: false, ...more });
const fact = (id, n, piece, more = {}) => ({ id, step: n, kind: 'done', piece, by: 'Kim', at: `${DAY}T10:00:00`, undone_by: null, ...more });
const steps = (list, more = {}) => ({ start: list.length ? 'existing' : 'none', may_make: false, steps: list, pieces: [{ object_id: 1 }], lost: [], facts: [], answers: [], deviations: [],
  finished: list.length > 0 && list.every((s) => s.units.every((u) => ['done', 'skipped', 'blocked'].includes(u.state))), done: 0, total: 0, lock: null, ...more });
const NONE = steps([], { pieces: [] });
const finish = (units, more = {}) => ({ applies: true, good: 'customer', units, findings: [], ...more });
const NO_FINISH = { applies: false, units: [], findings: [] };
const fu = (piece, more = {}) => ({ piece, finish: null, problem: null, blocked: false, target: null, day: null, by: null, ...more });
const gone = (piece) => fu(piece, { finish: piece + 100, target: 'customer', day: DAY, by: 'Robin' });
const money = (more = {}) => ({ billing: 'at_end', stage: 'draft', next: 'invoice', currency: 'CHF', gross: '1000', open: '0', paid: '0', state: null, invoices: [], events: [], offers: [], acceptance: null, cancelled: false, due: null, overdue: false, ...more });
const bill = (more = {}) => ({ kind: 'invoice', word: 'Rechnung', number: '100000009', document_object_id: 9, gross: '1000', open: '1000', state: 'open', due: '2027-02-11', doc_date: DAY, overdue: false, reminders: [], ...more });
const YES = { name: 'Kim', at: `${DAY}T10:00:00`, via_word: 'mündlich' };
const line = (o = {}) => orderLine({ order: {}, steps: NONE, finish: NO_FINISH, money: money(), dates: [], ...o });
const names = (l) => l.points.map((p) => p.name);
const at = (l, key) => l.points.find((p) => p.key === key);
const open = steps([step(1, 'Zuschneiden', [unit('next')]), step(2, 'Schweissen', [unit('later')])]);
const all = steps([step(1, 'Zuschneiden', [unit('done')])], { facts: [fact(1, 1, 1)] });

test('Rechnung am Schluss: Schritte, Ware, Rechnung, Bezahlt – ohne Offerte und ohne Schloss', () => {
  const l = line({ steps: open, finish: finish([fu(1, { problem: 'Es ist noch nicht durch.' })]) });
  assert.deepEqual(names(l), ['Zuschneiden', 'Schweissen', 'Ware hinaus', 'Rechnung', 'Bezahlt']);
  assert.deepEqual(l.points.map((p) => p.state), ['now', 'later', 'later', 'later', 'later']);
  assert.deepEqual([l.lead, l.money, l.said], ['step:1', 'invoice', 'Jetzt: Zuschneiden.']);
  assert.ok(l.points.every((p) => !p.lock));
});

test('Zuerst die Offerte: das Ja hält alles darunter, mit dem Satz des Servers', () => {
  const lock = 'Wartet auf die Zusage.';
  const l = line({ steps: { ...open, lock }, finish: finish([]), money: money({ billing: 'offer', next: 'offer' }) });
  assert.deepEqual(names(l), ['Offerte und Ja', 'Zuschneiden', 'Schweissen', 'Ware hinaus', 'Rechnung', 'Bezahlt']);
  assert.deepEqual(at(l, 'offer').lock, { word: 'zuerst Ja', sentence: lock });
  assert.deepEqual([l.lead, l.money, l.said, at(l, 'step:1').state], ['offer', 'offer', lock, 'later']);
  const yes = line({ steps: open, finish: finish([]), money: money({ billing: 'offer', acceptance: YES }) });
  assert.equal(at(yes, 'offer').lock, undefined);
  assert.deepEqual([at(yes, 'offer').state, yes.lead], ['done', 'step:1']);
  assert.match(at(yes, 'offer').fact, /^Ja von Kim, /);
});

test('Mit Anzahlung: beide Schlösser, der Satz steht nur am ersten; ist sie bezahlt, hält nichts mehr', () => {
  const l = line({ steps: { ...open, lock: 'Wartet auf die Zusage.' }, finish: finish([]), money: money({ billing: 'deposit', deposit_percent: 30, next: 'accept', offers: [{ current: true, state: 'open', gross: '48000', valid_until: '2027-02-01' }] }) });
  assert.deepEqual(names(l).slice(0, 3), ['Offerte und Ja', 'Anzahlung 30 %', 'Zuschneiden']);
  assert.match(at(l, 'offer').fact, /^CHF 48.000, gilt bis /);
  assert.deepEqual(at(l, 'deposit').lock, { word: 'zuerst bezahlt', sentence: null });
  const issued = money({ billing: 'deposit', acceptance: YES, next: null, open: '300', invoices: [bill({ kind: 'deposit', gross: '300', open: '300' })] });
  const waits = line({ steps: { ...open, lock: 'Wartet auf die Anzahlung.' }, finish: finish([]), money: issued });
  assert.deepEqual([waits.lead, waits.money, at(waits, 'deposit').lock.sentence], ['deposit', 'deposit', 'Wartet auf die Anzahlung.']);
  const paid = line({ steps: open, finish: finish([]), money: { ...issued, open: '0', paid: '300', invoices: [bill({ kind: 'deposit', gross: '300', open: '0', state: 'settled' })] } });
  assert.deepEqual([at(paid, 'deposit').state, at(paid, 'deposit').fact, at(paid, 'deposit').lock, paid.lead], ['done', 'CHF 300 bezahlt', undefined, 'step:1']);
  assert.equal(at(paid, 'paid').state, 'later');
});

test('Keine Rechnung: kein Geldpunkt – intern ins Lager', () => {
  const l = line({ steps: all, finish: finish([fu(1)], { good: 'stock' }), money: money({ billing: 'none', next: null }) });
  assert.deepEqual(names(l), ['Zuschneiden', 'Ins Lager']);
  assert.deepEqual([l.money, l.lead], [null, 'out']);
  assert.equal(line({ steps: all, finish: finish([gone(1)]), money: money({ billing: 'none', next: null }) }).said, 'Fertig.');
});

test('Ohne Stück: nur Arbeit und Geld; ohne Schritte und Stücke nur das Geld', () => {
  const service = steps([step(1, 'Reparieren', [unit('next', null)])], { start: 'none', pieces: [] });
  assert.deepEqual(names(line({ steps: service })), ['Reparieren', 'Rechnung', 'Bezahlt']);
  const l = line({});
  assert.deepEqual([names(l), l.lead], [['Rechnung', 'Bezahlt'], 'invoice']);
});

test('Noch kein Stück: der Punkt steht da, bis eines da ist, und hält die Schritte', () => {
  const none = steps([step(1, 'Zuschneiden', [])], { start: 'new', pieces: [], finished: false, lock: 'Zuerst die Stücke anlegen oder greifen.' });
  const l = line({ steps: none, finish: finish([]) });
  assert.deepEqual([l.points[0].name, l.points[0].state, l.lead], ['Stücke anlegen', 'now', 'pieces']);
  assert.equal(l.points[0].lock.word, 'zuerst die Stücke');
  assert.ok(!at(line({ steps: open, finish: finish([]) }), 'pieces'));
  const waits = line({ steps: none, finish: finish([]), money: money({ billing: 'offer', next: 'offer' }) });
  assert.deepEqual([at(waits, 'pieces').state, waits.lead], ['later', 'offer']);
});

test('Der Mietmonat: nur Rechnung und Bezahlt', () => {
  const l = line({ order: { loop: { object_id: 5 }, rent_from: DAY }, steps: { ...NONE, start: 'existing' }, money: money({ stage: 'invoiced', next: null, open: '1000', due: '2027-02-11', invoices: [bill()] }) });
  assert.deepEqual([names(l), l.lead], [['Rechnung', 'Bezahlt'], 'paid']);
  assert.match(at(l, 'paid').fact, /^CHF 1.000 offen, zahlbar bis /);
});

test('Bestellung der Website: im Voraus bezahlt steht vor der Ware', () => {
  const events = [{ id: 1, kind: 'payment', gross: '1000', doc_date: DAY, reversed_by: null }];
  const web = money({ billing: 'offer', acceptance: YES, next: null, paid: '1000', state: 'settled', events });
  const l = line({ finish: finish([fu(1)]), money: web });
  assert.deepEqual(names(l), ['Offerte und Ja', 'Bezahlt', 'Ware hinaus', 'Rechnung']);
  assert.deepEqual([at(l, 'paid').state, l.lead], ['done', 'out']);
  const sent = line({ finish: finish([gone(1)]), money: { ...web, stage: 'invoiced', invoices: [bill({ open: '0', state: 'settled' })], events: [...events, { id: 2, kind: 'invoice', gross: '1000', doc_date: DAY }] } });
  assert.deepEqual([names(sent), sent.said], [names(l), 'Fertig und bezahlt.']);
});

test('Storniert: nichts ist dran, was nicht kam, entfällt, der Storno steht einmal daneben', () => {
  const l = line({ steps: steps([step(1, 'Zuschneiden', [unit('done')]), step(2, 'Schweissen', [unit('next')])], { lock: 'Storniert am 12. Januar 2027.' }), finish: finish([fu(1)]),
    money: money({ cancelled: true, cancelled_words: 'Storniert am 12. Januar 2027', cancelled_reason: 'Kunde baut selbst', cancelled_by: 'Kim', next: null, stage: 'cancelled', events: [{ id: 1, kind: 'credit', gross: '100', reason: 'Kunde baut selbst', doc_date: DAY }] }) });
  assert.deepEqual(l.points.map((p) => p.state), ['done', 'gone', 'gone', 'gone', 'gone']);
  assert.deepEqual([l.lead, l.said], [null, 'Storniert am 12. Januar 2027.']);
  assert.ok(l.points.every((p) => !p.lock));
  assert.deepEqual(l.points.flatMap((p) => p.aside.map((a) => [p.key, a.title, a.reason])), [['step:2', 'Storniert am 12. Januar 2027', 'Kunde baut selbst']]);
});

test('18 von 20: der Ausschuss zählt mit und steht einmal daneben, wo er geschah', () => {
  const eighteen = Array.from({ length: 18 }, (_, i) => i + 1);
  const lost = [19, 20].map((piece) => ({ piece, kind: 'scrapped', step: 1, reason: 'Riss', by: 'Kim', at: `${DAY}T10:00:00` }));
  const l = line({ steps: steps([step(1, 'Zuschneiden', eighteen.map((p) => unit('done', p))), step(2, 'Schweissen', eighteen.map((p) => unit(p < 13 ? 'done' : 'next', p)))], { lost }),
    finish: finish(eighteen.map((p) => (p < 9 ? gone(p) : fu(p)))) });
  assert.deepEqual([at(l, 'step:1').count, at(l, 'step:2').count, at(l, 'out').count], ['20 von 20', '12 von 20', '8 von 20']);
  assert.deepEqual(at(l, 'step:1').aside.map((a) => [a.title, a.reason, a.open]), [['2 Ausschuss', 'Riss', false]]);
  assert.equal(at(l, 'step:2').aside.length, 0);
});

test('Nacharbeit steht offen daneben, danach grau; ein gesperrtes Stück offen, bis es abgeschlossen ist', () => {
  const answers = [{ id: 1, fact: 1, ask: 'Naht in Ordnung?', good: false, by: 'Robin', at: `${DAY}T10:00:00`, second: true }];
  const again = line({ steps: steps([step(1, 'Schweissen', [unit('rework')])], { facts: [fact(1, 1, 1)], answers }), finish: finish([fu(1)]) });
  assert.deepEqual(at(again, 'step:1').aside.map((a) => [a.title, a.open, a.reason]), [['Nacharbeit', true, 'Nicht gut: Naht in Ordnung?']]);
  const good = line({ steps: steps([step(1, 'Schweissen', [unit('done')])], { facts: [fact(1, 1, 1), fact(2, 1, 1)], answers }), finish: finish([fu(1)]) });
  assert.deepEqual(at(good, 'step:1').aside.map((a) => [a.title, a.open]), [['Nachgearbeitet', false]]);
  const lost = [{ piece: 1, kind: 'blocked', step: 1, reason: 'Naht nicht gut', by: 'Robin', at: `${DAY}T10:00:00` }];
  const held = (f) => at(line({ steps: steps([step(1, 'Schweissen', [unit('blocked')])], { lost, answers, facts: [fact(1, 1, 1)] }), finish: finish([f]) }), 'step:1').aside;
  assert.deepEqual(held(fu(1)).map((a) => [a.title, a.open]), [['1 gesperrt', true]]);
  assert.deepEqual(held(gone(1)).map((a) => a.open), [false]);
});

test('allein geprüft, nicht nötig, anders gemacht, hinaus mit Grund – je mit Grund und Name an ihrem Punkt', () => {
  const d = steps([step(1, 'Schweissen', [unit('done')]), step(2, 'Lackieren', [unit('skipped')])], {
    facts: [fact(1, 1, 1), fact(2, 2, null, { kind: 'skipped', reason: 'Bleibt roh' }), fact(3, 1, 1, { undone_by: 'Kim' })],
    answers: [{ id: 1, fact: 1, ask: 'Naht?', good: true, alone: true, second: true, reason: 'Niemand sonst da', by: 'Kim', at: DAY }],
    deviations: [{ id: 1, kind: 'other', step: 1, reason: 'Blech 6 mm', by: 'Kim', at: DAY }, { id: 2, kind: 'other', step: null, unchecked: true, reason: 'Kunde prüft', by: 'Kim', at: DAY },
      { id: 3, kind: 'other', step: 1, reason: 'weg', at: DAY, void: true }, { id: 4, kind: 'drop', step: 1, what: 'Mass', reason: 'Lehre defekt', by: 'Kim', at: DAY, needs_confirm: true }],
    outs: [1, 2].map((piece) => ({ piece, kind: 'out', reason: 'Kunde holt es ab', by: 'Kim', at: DAY })),
  });
  const l = line({ steps: d, finish: finish([gone(1)]) });
  const said = (k) => at(l, k).aside.map((a) => [a.title, a.reason, a.open]);
  assert.deepEqual(said('step:1'), [['Allein geprüft', 'Niemand sonst da', false], ['Prüfpunkt weggelassen', 'Mass: Lehre defekt', true], ['Anders gemacht', 'Blech 6 mm', false]]);
  assert.deepEqual(said('step:2'), [['Nicht nötig', 'Bleibt roh', false]]);
  assert.deepEqual(said('out'), [['Hinaus mit Grund', 'Kunde prüft', false], ['2 hinaus mit Grund', 'Kunde holt es ab', false]]);
  assert.equal(at(l, 'step:2').state, 'gone');
  assert.equal(placeOf({ step: null, unchecked: false }, l.points), 'step:1');
});

test('Mahnung offen, bis bezahlt ist; Gutschrift grau; überfällig ist laut', () => {
  const invoices = [bill({ overdue: true, state: 'overdue', open: '400', reminders: [{ level: 1, word: '1. Mahnung', pay_until: '2027-03-01' }] })];
  const events = [{ id: 1, kind: 'credit', gross: '100', reason: 'Kratzer', doc_date: DAY }, { id: 2, kind: 'refund', gross: '5', doc_date: DAY, reversed_by: 3 }];
  const l = line({ steps: all, finish: finish([gone(1)]), money: money({ stage: 'invoiced', next: null, open: '400', due: '2027-02-11', invoices, events }) });
  const p = at(l, 'paid');
  assert.deepEqual([p.state, p.loud, l.lead, l.money], ['now', true, 'paid', 'paid']);
  assert.match(p.fact, /^CHF 400 offen, fällig seit /);
  assert.deepEqual(p.aside.map((a) => [a.title, a.open]), [['1. Mahnung', true], ['Gutschrift CHF 100', false]]);
});

test('Ich muss warten: der Punkt sagt bis wann, warum und wer – und am Tag selbst ist er wieder dran', () => {
  const day = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
  const l = line({ steps: open, finish: finish([]), dates: [{ step: 1, day: day(1), reason: 'Wind', by: 'Robin', people: [] }] });
  assert.deepEqual([at(l, 'step:1').state, at(l, 'step:1').fact, l.lead], ['wait', 'Wartet bis morgen: Wind, Robin', null]);
  assert.equal(l.said, 'Zuschneiden wartet bis morgen: Wind, Robin.');
  assert.equal(line({ steps: open, finish: finish([]), dates: [{ step: 1, day: day(0), reason: 'Wind', by: 'Robin', people: [] }] }).lead, 'step:1');
});

test('Die Tür: ist alles gemacht und darf doch nichts hinaus, steht das Schloss davor – sonst nie', () => {
  const l = line({ steps: all, finish: finish([fu(1, { problem: 'Die Konformitätserklärung fehlt.' })]) });
  assert.deepEqual(at(l, 'step:1').lock, { word: 'noch nicht hinaus', sentence: 'Die Konformitätserklärung fehlt.' });
  assert.equal(at(line({ steps: all, finish: finish([fu(1)]) }), 'step:1').lock, undefined);
});

test('mein Schritt steht offen, auch wenn ein früherer dran ist', () => {
  const l = line({ steps: steps([step(1, 'A', [unit('next')]), step(2, 'B', [unit('next')], { task: { mine: true, holder_names: [] } })]), finish: finish([]) });
  assert.deepEqual([l.lead, at(l, 'step:2').fact], ['step:2', 'Du bist dran']);
});
