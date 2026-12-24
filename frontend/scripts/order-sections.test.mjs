/**
 * ►►► **Die Seite eines Auftrags: zuerst die Arbeit** (Klickprüfung H15, Inhaber 22.12.2026) ◄◄◄
 *
 * Bug-Form: am Handy zwei Bildschirme Stammdaten und Geld, bis der Schritt kam. Und die Gegenseite: eine Ordnung, die
 * sich beim Neuladen unter den Fingern ändert.
 *
 *     node --test scripts/order-sections.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { calls, find, load, parse, ts } from './lib/source.mjs';

const { orderBlocks, orderSections } = await load('lib/order-sections.ts', {});
const w = await load('lib/step-work.ts', {});
const ALL = ['buyer', 'costs', 'data', 'finish', 'flow', 'history', 'loop', 'money', 'parts', 'pieces', 'spend', 'steps'];
const at = (any, finished, applies, open, billed = true) => orderSections({ steps: { any, finished }, finish: { applies, open }, billed });

test('solange gearbeitet wird: Schritte, Stücke, Schluss, Geld, Ausgaben, Kosten – dann das Nachschlagen', () => {
  const p = at(true, false, true, true);
  assert.equal(p.lead, 'steps');
  assert.deepEqual(p.order, ['steps', 'pieces', 'finish', 'money', 'spend', 'costs', 'parts', 'buyer', 'flow', 'loop', 'data', 'history']);
});

test('ist jeder Schritt fertig, rückt der Schluss nach oben, danach das Geld', () => {
  assert.deepEqual(at(true, true, true, true).order.slice(0, 3), ['finish', 'money', 'steps']);
  assert.deepEqual([at(true, true, true, false).lead, at(true, true, true, false).order[0]], ['money', 'money']);
  assert.equal(at(true, true, true, false, false).lead, 'steps');      // keine Rechnung: nie ein leeres Geld zuoberst
});

test('ohne Schritte beginnt die Seite beim Schluss oder beim Geld', () => {
  assert.equal(at(false, false, false, false).lead, 'money');
  assert.equal(at(false, false, true, true).lead, 'finish');
  assert.equal(at(false, false, true, false, false).lead, 'finish');
});

test('in jedem Stand steht jeder Abschnitt genau einmal da, der offene zuoberst', () => {
  for (let i = 0; i < 32; i += 1) {
    const p = at(...[1, 2, 4, 8, 16].map((b) => !!(i & b)));
    assert.deepEqual([...p.order].sort(), ALL);
    assert.equal(p.order[0], p.lead);
  }
});

test('als Kacheln steht jeder Abschnitt in derselben Reihenfolge, die Arbeit neben dem Überblick', () => {
  for (let i = 0; i < 64; i += 1) {
    const p = at(...[1, 2, 4, 8, 16].map((b) => !!(i & b)));
    const b = orderBlocks(p.order, !!(i & 32));
    assert.deepEqual([...b.main, ...b.side, ...b.below], p.order);
    assert.equal(b.main[0], p.lead);
    assert.deepEqual([...b.main].sort(), ['finish', 'money', 'pieces', 'steps']);
  }
  const { order } = at(true, false, true, true);
  assert.deepEqual(orderBlocks(order, true).below, ['data', 'history']);
  assert.deepEqual(orderBlocks(order, false).side, ['spend', 'costs']);      // ohne Schritte bliebe die Arbeit daneben kurz
});

test('die Reihenfolge wird EINMAL bestimmt – ein Neuladen ordnet nicht um', () => {
  const sf = parse('components/erp/order/order-detail.tsx');
  const [call, ...more] = calls(sf, 'orderSections');
  assert.equal(more.length, 0);
  let p = call;
  while (p && !ts.isIfStatement(p)) p = p.parent;
  assert.match(p?.expression.getText() ?? '', /!plan\.current\b.*!steps\.isPending.*!finish\.isPending/);
  assert.equal(find(sf, (n) => ts.isPropertyAssignment(n) && n.name.getText() === 'steps').length > 0, true);
});

const unit = (state, more = {}) => ({ piece: 1, state, may_do: false, ...more });
test('offen steht nur der Schritt, an dem jetzt etwas zu tun ist', () => {
  assert.equal(w.stepActive({ units: [unit('next')] }), true);
  assert.equal(w.stepActive({ units: [unit('done'), unit('check')] }), true);
  assert.equal(w.stepActive({ units: [unit('later')] }), false);
  // Vor der Prüfung davor geht es (R34), aber es drängt sich nicht auf.
  assert.equal(w.stepActive({ units: [unit('wait', { may_do: true, early: 'Schritt 2 ist noch nicht geprüft.' })] }), false);
});

test('ein zugeklappter Schritt sagt, wo er steht', () => {
  assert.equal(w.stepState({ units: [unit('done'), unit('done')] }), 'erledigt');
  assert.equal(w.stepState({ units: [unit('done'), unit('done'), unit('next')] }), '2 erledigt, 1 dran');
  assert.equal(w.finishText([]), 'Noch kein Stück');
  assert.equal(w.finishText([{ finish: 3 }, { finish: null }]), '1 von 2 Stück abgeschlossen');
  assert.equal(w.finishText([{ finish: 3 }]), 'Jedes Stück ist abgeschlossen');
});
