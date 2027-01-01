/**
 * ►►► **Die Linie eines Auftrags** (`lib/order-line`) ◄◄◄
 *
 * Was dazukommt, steht auf der Linie; was schiefgeht, steht daneben; aufhalten dürfen nur Geld, Ja und Tür.
 * Bug-Formen: ein Geldpunkt am internen Auftrag, «18 von 18» statt «18 von 20», ein Schloss, das nichts hält, ein
 * offener Punkt am stornierten Auftrag, eine Nacharbeit, die niemand sieht. **Die Linie folgt dem Server** (`turn` · `work` ·
 * `waits` · `lock` · `finished` · `state`): `holds` prüft das an jedem Fall dieser Datei.
 *
 *     node --test scripts/order-line.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { find, files, load, parse, ts } from './lib/source.mjs';

const { orderLine, placeOf, slotsOf, actFits, overtaken } = await load('lib/order-line.ts', {});
const DAY = '2027-01-12';
const unit = (state, piece = 1, more = {}) => ({ piece, state, passes: state === 'done' ? 1 : 0, may_do: state === 'next', early: null, ...more });
const step = (n, what, units, more = {}) => ({ n, place: n, what, who: ['Bauen'], where: 'here', units, checks: [], uses: [], documents: [], task: null, check_task: null, may_skip: false, ...more });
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

/** Welcher Punkt zu dem gehört, was der Server als Nächstes nennt. */
const POINT = { offer: 'offer', accept: 'offer', cancel: 'offer', deposit: 'deposit', invoice: 'invoice', refund: 'paid', pieces: 'pieces' };

/** ►► **Was für jede Linie gilt** ◄◄ – was der Server sagt, steht da, und nichts, was er nicht sagt. */
function holds(l, i) {
  const { steps: d, finish: f, money: m, order } = i;
  const p = (k) => l.points.find((x) => x.key === k);
  const open = l.points.filter((x) => ['now', 'later', 'wait'].includes(x.state));
  // Was als Nächstes kommt, ist «jetzt» und trägt die Handlung.
  const turn = m.turn === 'pay' ? (m.invoices.some((x) => x.kind === 'deposit' && Number(x.open) > 0) ? 'deposit' : 'paid') : POINT[m.turn];
  if (turn && !(m.cancelled && turn === 'pieces')) {
    assert.equal(p(turn)?.state, 'now', `${m.turn} ist dran`);
    if (turn !== 'pieces') assert.equal(l.money, turn, `«Als Nächstes» steht an ${turn}`);
    if (!['accept', 'pay', 'refund'].includes(m.turn) && !d.steps.some((s) => s.task?.mine)) assert.equal(l.lead, turn);
  }
  assert.equal(l.lead == null, !l.points.some((x) => x.state === 'now'), 'offen steht genau, was dran ist');
  if (l.lead) assert.equal(p(l.lead).state, 'now');
  if (d.lock || m.cancelled) assert.ok(l.points.every((x) => x.state !== 'now' || !['step', 'out'].includes(x.kind)), 'unter dem Schloss ist keine Arbeit dran');
  // Der rote Knopf im Kopf sagt nie anderes als die Linie: nur, was dran ist, und nur, wenn genau dieser Punkt offen steht.
  assert.equal(l.act, m.turn && turn !== 'pieces' && l.lead === turn ? m.turn : null, 'der Kopf folgt der Linie');
  // Ein Haken nur, wenn die Tatsache da ist.
  if (p('offer')?.state === 'done') assert.ok(m.acceptance || order.loop, 'ein Ja');
  if (p('invoice')?.state === 'done') assert.ok(m.invoices.some((x) => x.kind !== 'deposit' && !['credited', 'replaced'].includes(x.state)), 'eine Rechnung');
  if (p('deposit')?.state === 'done') assert.ok(m.invoices.some((x) => x.kind === 'deposit' && x.state !== 'credited' && !Number(x.open)), 'bezahlt');
  if (p('paid')?.state === 'done') assert.ok(Number(m.paid) > 0, 'Geld');
  if (p('out')?.state === 'done') assert.ok(f.units.length && f.units.every((u) => u.finish != null), 'alles hinaus');
  for (const s of d.steps) if (p(`step:${s.n}`).state === 'done') assert.ok(s.units.some((u) => u.state === 'done'), `${s.what} ist erledigt`);
  // Abgeschlossen oder durch: nichts kommt mehr. Zu viel Bezahltes bleibt zu entscheiden.
  if (order.state === 'abgeschlossen') assert.deepEqual(open.map((x) => x.key), m.turn === 'refund' ? ['paid'] : []);
  if (d.finished) assert.ok(d.steps.every((s) => ['done', 'gone'].includes(p(`step:${s.n}`).state)), 'nach «fertig» ist kein Schritt mehr offen');
  // Ein Schloss nur, wo der Server sperrt.
  const door = f.units.some((u) => u.finish == null && u.problem);
  for (const x of l.points) if (x.lock) assert.ok(!m.cancelled && (d.lock || door), `Schloss an ${x.key}`);
  if (!d.lock) assert.ok(!['offer', 'deposit', 'pieces'].some((k) => p(k)?.lock));
  // Was entschieden werden muss, ist auch zugeklappt zu sehen.
  const marked = (k) => p(k)?.aside.some((a) => a.open);
  for (const x of d.material ?? []) if (!x.decision) assert.ok(marked(`step:${x.step}`), 'Material nicht entschieden');
  for (const x of d.deviations ?? []) if (!x.void && !x.withdrawn_by && ((x.needs_confirm && !x.confirmed_by) || x.may_bill)) assert.ok(marked(placeOf(x, l.points)));
  assert.ok(l.said.trim(), 'der Satz ist nie leer');
  if (l.about) assert.ok(p(l.about));
}

/** Was der Server zu diesem Geld sagte, soweit der Fall es nicht selbst nennt. */
function served(i) {
  const { steps: d, money: m } = i;
  const { offers, acceptance: yes, billing } = m;
  const asks = ['offer', 'deposit'].includes(billing);
  const owed = m.invoices.some((x) => Number(x.open) > 0 && x.state !== 'credited');
  const work = 'work' in m ? m.work : asks && !yes && !i.order.loop ? 'Wartet auf die Zusage.' : asks && d.lock && !/Stücke?/.test(d.lock) ? d.lock : null;
  const done = d.steps.length ? d.finished && (!i.finish.applies || (i.finish.units.length > 0 && i.finish.units.every((u) => u.finish != null))) : !i.finish.applies;
  const next = m.cancelled ? null : m.next;
  const turn = 'turn' in m ? m.turn : ['offer', 'deposit', 'cancel'].includes(next) ? next : next === 'accept' ? 'accept'
    : !d.pieces.length && d.start !== 'none' && !work && !m.cancelled && !i.order.loop ? 'pieces' : next === 'invoice' && done && !m.invoices.some((x) => x.kind === 'invoice') ? 'invoice' : owed ? 'pay' : null;
  return { ...i, money: { ...m, work, turn, offers } };
}
const line = (o = {}) => {
  const i = served({ order: {}, steps: NONE, finish: NO_FINISH, money: money(), dates: [], ...o });
  const l = orderLine(i);
  holds(l, i);
  return l;
};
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
  const lost = [19, 20].map((piece) => ({ piece, kind: 'scrapped', step: 2, reason: 'Riss', by: 'Kim', at: `${DAY}T10:00:00` }));
  const l = line({ steps: steps([step(1, 'Zuschneiden', eighteen.map((p) => unit('done', p))), step(2, 'Schweissen', eighteen.map((p) => unit(p < 13 ? 'done' : 'next', p)))], { lost }),
    finish: finish(eighteen.map((p) => (p < 9 ? gone(p) : fu(p)))) });
  assert.deepEqual([at(l, 'step:1').count, at(l, 'step:2').count, at(l, 'out').count], ['20 von 20', '12 von 20', '8 von 20']);
  assert.deepEqual(at(l, 'step:2').aside.map((a) => [a.title, a.reason, a.open]), [['2 Ausschuss', 'Riss', false]]);
  assert.equal(at(l, 'step:1').aside.length, 0);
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

// ─── Die Linie folgt dem Server (unabhängige Prüfung, 31.12.2026) ────────────────────────────────────

test('gesperrt, alles andere erledigt: danach kommt für das Stück nichts mehr – abgeschlossen ist es «Fertig»', () => {
  const list = [step(1, 'Bauen', [unit('done', 1), unit('done', 2)]), step(2, 'Prüfen', [unit('done', 1), unit('blocked', 2)]), step(3, 'Packen', [unit('done', 1), unit('later', 2)])];
  const l = line({ steps: steps(list, { finished: true }), finish: finish([gone(1), fu(2, { blocked: true })]) });
  assert.deepEqual([at(l, 'step:3').state, l.lead], ['done', 'out']);
  const alone = line({ order: { state: 'abgeschlossen' }, steps: steps([step(1, 'Prüfen', [unit('blocked')]), step(2, 'Packen', [unit('later')])], { finished: true }), finish: finish([gone(1)]), money: money({ billing: 'none', next: null }) });
  assert.deepEqual([at(alone, 'step:2').state, at(alone, 'step:2').fact, alone.said], ['gone', 'gesperrt', 'Fertig.']);
});

const offer = (state, more = {}) => ({ current: true, state, gross: '1081', valid_until: '2027-02-01', ...more });

test('Offerte ohne Ja: nie ein Haken – offen ist sie dran, abgelehnt nicht mehr', () => {
  const pending = line({ money: money({ next: 'accept', offers: [offer('open')] }) });
  assert.deepEqual([at(pending, 'offer').state, pending.lead, pending.money, pending.said], ['now', 'offer', 'offer', 'Wartet auf die Zusage.']);
  const working = line({ steps: open, money: money({ next: 'accept', offers: [offer('open')] }) });
  assert.deepEqual([at(working, 'offer').state, working.lead], ['now', 'step:1']);
  const no = line({ steps: open, money: money({ offers: [offer('rejected', { rejection: { name: 'Toni', at: DAY, reason: 'price' } })] }) });
  assert.deepEqual([at(no, 'offer').state, at(no, 'offer').fact, no.lead], ['gone', 'abgelehnt', 'step:1']);
  const again = line({ steps: { ...open, lock: 'Wartet auf die Zusage.' }, money: money({ billing: 'offer', next: 'offer', offers: [offer('rejected', { rejection: { name: 'Toni', at: DAY } })] }) });
  assert.deepEqual([at(again, 'offer').state, again.lead, at(again, 'offer').aside[0].open], ['now', 'offer', true]);
  assert.equal(again.said, 'Neue Offerte nötig, die letzte ist abgelehnt.');
  const late = line({ steps: { ...open, lock: 'Wartet auf die Zusage.' }, money: money({ billing: 'offer', next: 'offer', offers: [offer('expired')] }) });
  assert.equal(late.said, 'Neue Offerte nötig, die letzte ist abgelaufen.');
});

test('das Ja der Wiederholung gilt; ein Widerruf ist sofort dran', () => {
  const rent = line({ order: { loop: { object_id: 5 } }, steps: open, money: money({ billing: 'offer' }) });
  assert.deepEqual([at(rent, 'offer').state, rent.lead], ['done', 'step:1']);
  const lock = 'Die Kundschaft hat widerrufen, zuerst stornieren.';
  const back = line({ steps: { ...open, lock }, money: money({ billing: 'offer', next: 'cancel', work: null, acceptance: { ...YES, withdrawn_at: DAY, withdrawn_by: 'Kim' } }) });
  assert.deepEqual([at(back, 'offer').state, back.lead, back.said, at(back, 'offer').lock.word], ['now', 'offer', lock, 'widerrufen']);
});

const deposit = (more = {}) => bill({ kind: 'deposit', gross: '3243', open: '3243', ...more });

test('Storno mit bezahlter Anzahlung: gutgeschrieben, und was zurückzuzahlen ist, steht offen', () => {
  const o = { cancelled: true, cancelled_words: 'Storniert am 12. Januar 2027', billing: 'deposit', acceptance: YES, next: null, stage: 'cancelled', invoices: [deposit({ state: 'credited', open: '0' })] };
  const d = { ...open, lock: 'Storniert am 12. Januar 2027' };
  const l = line({ order: { state: 'storniert' }, steps: d, money: money({ ...o, paid: '3243', open: '-3243', may_refund: true, turn: 'refund' }) });
  assert.deepEqual([at(l, 'deposit').fact, at(l, 'paid').state, l.lead, l.money], ['gutgeschrieben', 'now', 'paid', 'paid']);
  assert.match(l.said, /^Storniert am 12\. Januar 2027\. CHF 3.243 zu viel bezahlt\.$/);
  const back = line({ order: { state: 'storniert' }, steps: d, money: money({ ...o, paid: '3243', refunded: '3243' }) });
  assert.deepEqual([at(back, 'paid').state, at(back, 'paid').fact, back.lead], ['gone', 'zurückbezahlt', null]);
});

test('offene Anzahlung: dort steht die Zahlung, auch wenn die Rechnung als Nächstes käme', () => {
  const held = line({ steps: { ...open, lock: 'Wartet auf die Anzahlung.' }, money: money({ billing: 'deposit', acceptance: YES, open: '3243', invoices: [deposit()], waits: 'Wartet auf die Anzahlung.' }) });
  assert.deepEqual([held.lead, held.money, at(held, 'invoice').state], ['deposit', 'deposit', 'later']);
  const free = line({ steps: open, money: money({ acceptance: YES, open: '3243', invoices: [deposit()] }) });
  assert.deepEqual([free.lead, free.money, at(free, 'deposit').lock], ['step:1', 'deposit', undefined]);
});

test('zwei Anzahlungen heissen nicht «30 %», und die nächste Frist ist die der offenen', () => {
  const l = line({ steps: { ...open, lock: 'Wartet auf die Anzahlung.' }, money: money({ billing: 'deposit', deposit_percent: 30, acceptance: YES, open: '2162', paid: '3243',
    invoices: [deposit({ open: '0', state: 'settled', due: '2027-03-01' }), deposit({ gross: '2162', open: '2162', due: '2027-02-01' })] }) });
  assert.equal(at(l, 'deposit').name, '2 Anzahlungen');
  assert.match(at(l, 'deposit').fact, /^CHF 2.162 offen, zahlbar bis 1\. Feb/);
  assert.equal(at(l, 'paid').state, 'later');
});

test('nicht entschiedenes Material steht offen am Schritt, der es nahm', () => {
  const d = steps([step(1, 'Rohr einbauen', [unit('done')]), step(2, 'Rohr aussen', [unit('done')])], { material: [{ id: 2, step: 2, name: 'Rohr', decision: null }, { id: 1, step: 1, name: 'Rohr', decision: 'included' }] });
  const l = line({ steps: d, finish: finish([gone(1)]) });
  assert.deepEqual([at(l, 'step:1').aside.length, at(l, 'step:2').aside.map((a) => [a.title, a.open]), l.lead], [0, [['Material nicht entschieden', true]], 'invoice']);
});

test('abgeschlossen ohne Rechnung (gratis) oder voll gutgeschrieben: am Geld kommt nichts mehr', () => {
  const o = { order: { state: 'abgeschlossen' }, steps: all, finish: finish([gone(1)]) };
  const free = line({ ...o, money: money({ next: null, gross: '0' }) });
  assert.deepEqual([at(free, 'invoice').state, at(free, 'invoice').fact, free.said], ['gone', 'keine nötig', 'Fertig.']);
  const back = line({ ...o, money: money({ next: null, stage: 'invoiced', invoices: [bill({ state: 'credited', open: '0' })] }) });
  assert.deepEqual([at(back, 'invoice').fact, at(back, 'paid').state, back.said], ['gutgeschrieben', 'gone', 'Fertig.']);
  const over = line({ ...o, money: money({ next: null, stage: 'invoiced', paid: '1100', open: '-100', may_refund: true, turn: 'refund', invoices: [bill({ state: 'settled', open: '0' })] }) });
  assert.deepEqual([over.lead, over.said], ['paid', 'CHF 100 zu viel bezahlt.']);
});

test('ohne Arbeit, die Rechnung erst nach dem Termin: sie wartet, mit dem Satz des Servers', () => {
  const l = line({ money: money({ turn: null, waits: 'Die Rechnung ist ab dem 1.2.2027 dran.' }) });
  assert.deepEqual([at(l, 'invoice').state, l.lead, l.said, l.about], ['wait', null, 'Die Rechnung ist ab dem 1.2.2027 dran.', 'invoice']);
});

test('alles Ausschuss: neue Stücke greifen ist dran', () => {
  const lost = [1, 2].map((piece) => ({ piece, kind: 'scrapped', step: 1, reason: 'Riss', by: 'Kim', at: DAY }));
  const d = steps([step(1, 'Zuschneiden', []), step(2, 'Packen', [])], { start: 'existing', pieces: [], lost, finished: false, lock: 'Zuerst ein Stück greifen.' });
  const l = line({ steps: d, finish: finish([]) });
  assert.deepEqual([l.lead, at(l, 'pieces').fact, l.said], ['pieces', 'alles war Ausschuss', 'Zuerst ein Stück greifen.']);
  const over = line({ order: { state: 'abgeschlossen' }, steps: d, finish: finish([]), money: money({ next: null, turn: null, stage: 'invoiced', paid: '1000', invoices: [bill({ open: '0', state: 'settled' })] }) });
  assert.deepEqual([at(over, 'pieces'), over.said], [undefined, 'Fertig und bezahlt.']);
});

test('eine Packung zu 100 zählt 100, auch wenn 30 davon Ausschuss sind', () => {
  const lost = [{ piece: 2, count: 30, kind: 'scrapped', step: 2, reason: 'krumm', by: 'Kim', at: DAY }];
  const l = line({ steps: steps([step(1, 'Sortieren', [unit('done')]), step(2, 'Packen', [unit('next')])], { pieces: [{ object_id: 1, count: 70 }], lost }), finish: finish([fu(1)]) });
  assert.deepEqual([at(l, 'step:1').count, at(l, 'step:2').count, at(l, 'step:2').aside[0].title], ['100 von 100', '0 von 100', '30 Ausschuss']);
});

test('eine halbe Vorauszahlung steht da, eine Teilrechnung wird an «Bezahlt» bezahlt', () => {
  const half = line({ steps: open, money: money({ paid: '500', open: '500', state: 'partial' }) });
  assert.deepEqual([at(half, 'paid').state, at(half, 'paid').fact], ['later', 'CHF 500 im Voraus bezahlt']);
  const part = line({ steps: open, money: money({ open: '300', invoices: [bill({ kind: 'partial', gross: '300', open: '300' })] }) });
  assert.deepEqual([at(part, 'paid').state, part.money, part.lead], ['now', 'paid', 'step:1']);
});

test('was schon hinaus kann, ist dran, auch wenn andere noch in der Arbeit sind', () => {
  const l = line({ steps: steps([step(1, 'Bauen', [unit('done', 1), unit('next', 2)])]), finish: finish([fu(1), fu(2, { problem: 'Es ist noch nicht durch.' })]) });
  assert.deepEqual([at(l, 'out').state, l.lead], ['now', 'step:1']);
});

test('der rote Knopf im Kopf: nur, wenn das Geld wirklich dran ist, mit der Handlung des offenen Punkts', () => {
  assert.equal(line({ steps: open, money: money({ turn: null }) }).act, null);                                          // die Arbeit ist dran, `next` nennt schon die Rechnung
  assert.equal(line({ steps: open, money: money({ open: '300', invoices: [bill({ kind: 'partial', gross: '300', open: '300' })] }) }).act, null);
  assert.equal(line({ steps: all, finish: finish([gone(1)]) }).act, 'invoice');
  assert.equal(line({ steps: all, finish: finish([gone(1)]), money: money({ next: null, open: '1081', invoices: [bill()] }) }).act, 'pay');
  assert.deepEqual([actFits('pay', 'remind:100000001'), actFits('pay', 'invoice'), actFits(null, 'invoice')], [true, false, false]);
});

test('jemand war schneller: der Satz nennt, wer es war, und nur, was geschah', () => {
  const said = (m, key) => overtaken(money(m), key, 'Zusage erfassen');
  assert.equal(said({ acceptance: { ...YES, name: 'Toni', recorded_by: 'Kim' } }, 'accept'), 'Zusage erfassen: Schon erfasst von Kim. Ihre Eingabe ist nicht gespeichert.');
  assert.match(said({ acceptance: { ...YES, name: 'Toni', recorded_by: null } }, 'accept'), /Schon erfasst von Toni\./);
  assert.match(said({ open: '0' }, 'pay'), /Schon erfasst\. /);
  assert.match(said({ acceptance: null }, 'accept'), /Geht nicht mehr/);
});

test('Schritt dazu, nur hier (R86): die Nummer sagt welcher, der Platz kommt vom Server', () => {
  const two = (a, b) => [unit(a, 1), unit(b, 2)];
  const list = [step(1, 'Zuschneiden', two('done', 'done')), step(1001, 'Verstärken', two('done', 'next'), { place: 2 }), step(2, 'Schweissen', two('next', 'later'), { place: 3 })];
  const lost = [{ piece: 3, kind: 'scrapped', step: 2, reason: 'Riss', by: 'Kim', at: DAY }];
  const l = line({ steps: steps(list, { pieces: [{ object_id: 1 }, { object_id: 2 }], lost, deviations: [{ id: 1, kind: 'added', step: 1001, reason: 'Riss am Träger', by: 'Kim', at: DAY }] }), finish: finish([fu(1), fu(2)]) });
  assert.deepEqual(l.points.filter((p) => p.kind === 'step').map((p) => [p.key, p.place, p.name]), [['step:1', 1, 'Zuschneiden'], ['step:1001', 2, 'Verstärken'], ['step:2', 3, 'Schweissen']]);
  // Was später verloren ging, hatte ihn hinter sich – nach dem Platz, nicht nach der Zahl 1001.
  assert.equal(at(l, 'step:1001').count, '2 von 3');
  assert.equal(at(l, 'step:1001').only.reason, 'Riss am Träger');
  assert.deepEqual([at(l, 'step:1001').aside, at(l, 'step:1').only], [[], undefined]);          // auf der Linie, nicht daneben
});

test('Das «+» steht vor, zwischen und nach den Schritten – nie im Geld und nie nach der Tür', () => {
  const k = (...kinds) => slotsOf(kinds.map((x) => (typeof x === 'number' ? { kind: 'step', n: x } : { kind: x })));
  assert.deepEqual(k('offer', 1, 1001, 2, 'out', 'invoice', 'paid'), [null, 0, 1, 1001, 2, null, null, null]);
  assert.deepEqual(k('invoice', 'paid'), [0, null, null]);
  assert.deepEqual(k(), [0]);
});

/** ►► **Die feste Nummer wird nie verglichen oder gerechnet** ◄◄ – `s.n > x.step`, `steps[f.step - 1]`: 1001 ist kein Platz. */
const isNumber = (x) => (ts.isParenthesizedExpression(x) ? isNumber(x.expression)
  : ts.isBinaryExpression(x) && x.operatorToken.kind === ts.SyntaxKind.QuestionQuestionToken ? isNumber(x.left)
    : ts.isPropertyAccessExpression(x) && ['step', 'n'].includes(x.name.text));
const counts = (src) => find(src, (n) => ts.isBinaryExpression(n)
  && [ts.SyntaxKind.LessThanToken, ts.SyntaxKind.GreaterThanToken, ts.SyntaxKind.LessThanEqualsToken, ts.SyntaxKind.GreaterThanEqualsToken,
    ts.SyntaxKind.MinusToken, ts.SyntaxKind.PlusToken].includes(n.operatorToken.kind)
  && [n.left, n.right].some(isNumber));

test('Kein Platz aus der Nummer eines Schritts', () => {
  const read = files().filter((f) => /components\/erp\/(order\/order-(?!timeline)|week)|lib\/(order-line|step-work)/.test(f));
  assert.ok(read.length > 10);
  assert.deepEqual(read.filter((f) => counts(parse(f)).length), []);
  for (const old of ['(x.step ?? 0) > s.n', 'rows[f.step - 1]', 's.n < t.n']) assert.equal(counts(parse(old, { text: true })).length, 1, old);
});
