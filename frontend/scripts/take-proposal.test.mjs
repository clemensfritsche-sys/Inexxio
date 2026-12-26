/**
 * ►►► **«Übernehmen» ist fertig, sobald der Server gebucht hat – und nichts geht dabei verloren.** ◄◄◄
 *
 * Gemeldet am 26.12.2026: der Knopf drehte, bis die ganze Seite geladen war, und lud alles doppelt. Die Bug-Formen:
 * ein zweites `refetchQueries` nach der Invalidierung (jede Abfrage doppelt) · eine Ansicht, die mit alten Werten neu
 * beginnt · Getipptes, das verloren geht · ein Formular, das alle Felder schickt und die Übernahme zurückschreibt · eine
 * verlorene Antwort, die wie «nicht übernommen» aussieht. Gefahren mit dem echten Query-Client.
 *
 *     node --test scripts/take-proposal.test.mjs
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { QueryClient, QueryObserver } from '@tanstack/react-query';
import { calls, files, load, parse } from './lib/source.mjs';

const { track, flushOpen, savesOpen, whileOpen, changesSince } = await load('lib/open-saves.ts');
const { whenFresh } = await load('lib/detail-fresh.ts');
const { createSaver } = await load('lib/saver.ts');
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

/** Eine offene Abfrage, die nach `ms()` antwortet; `ok()` sagt, ob sie gelingt. */
async function watched(qc, queryKey, { ms = () => 0, ok = () => true } = {}) {
  const seen = { asked: 0 };
  new QueryObserver(qc, { queryKey, queryFn: async () => {
    seen.asked += 1;
    const n = seen.asked;
    await wait(ms());
    if (!ok()) throw new Error('aus');
    return n;
  } }).subscribe(() => {});
  while (qc.getQueryData(queryKey) === undefined) await wait(5);
  return seen;
}
const client = () => new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: 60_000 } } });

test('nach der Übernahme lädt jede Abfrage einmal, und die Ansicht beginnt mit den neuen Werten', async () => {
  const qc = client();
  let ms = 0;
  const people = await watched(qc, ['feed', 'people'], { ms: () => ms });
  const time = await watched(qc, ['time', 1], { ms: () => ms });
  ms = 150;
  void qc.invalidateQueries();
  const at = await new Promise((r) => { whenFresh(qc, () => r([qc.getQueryData(['feed', 'people']), qc.getQueryData(['time', 1])])); });
  assert.deepEqual(at, [2, 2], 'mit alten Werten begonnen');
  assert.deepEqual([people.asked, time.asked], [2, 2], 'doppelt geladen');
  qc.clear();
});

test('auf Verlauf und andere Listen wartet die Ansicht nicht', async () => {
  const qc = client();
  let ms = 0;
  await watched(qc, ['history', 1], { ms: () => ms });
  await watched(qc, ['feed', 'orders'], { ms: () => ms });
  ms = 2000;
  void qc.invalidateQueries();
  const from = Date.now();
  await new Promise((r) => { whenFresh(qc, r); });
  assert.ok(Date.now() - from < 1000);
  qc.clear();
});

test('scheitert das Nachladen, beginnt die Ansicht nicht mit alten Werten – erst nach dem nächsten, der gelingt', async () => {
  const qc = client();
  let ok = true;
  await watched(qc, ['feed', 'people'], { ok: () => ok });
  ok = false;
  void qc.invalidateQueries();
  let begun = 0;
  whenFresh(qc, () => { begun += 1; });
  await wait(350);
  assert.equal(begun, 0);
  ok = true;
  void qc.invalidateQueries();
  await wait(350);
  assert.equal(begun, 1);
  qc.clear();
});

test('solange etwas getippt, abgewiesen oder eine zweite Übernahme unterwegs ist, beginnt nichts neu', async () => {
  const qc = client();
  let refuse = true;
  const saver = createSaver({ delay: 10_000 });
  const untrack = track(saver);
  saver.change('neu', async () => { if (refuse) throw new Error('Telefon'); });
  let begun = 0;
  whenFresh(qc, () => { begun += 1; });
  await wait(250);
  assert.equal(begun, 0, 'Getipptes offen');
  await assert.rejects(flushOpen(), /nicht gespeichert/);
  await wait(250);
  assert.equal(begun, 0, 'Abgewiesenes offen');
  refuse = false;
  await flushOpen();
  await wait(250);
  assert.equal(begun, 1);
  untrack();

  let end;
  const second = whileOpen(() => new Promise((r) => { end = r; }));
  assert.equal(savesOpen(), true);
  end(); await second;
  assert.equal(savesOpen(), false);
});

test('Getipptes ist gespeichert, bevor übernommen wird', async () => {
  const log = [];
  const saver = createSaver({ delay: 10_000 });
  const untrack = track(saver);
  saver.change('079', async (v) => { await wait(30); log.push(v); });
  await flushOpen();
  log.push('übernommen');
  assert.deepEqual(log, ['079', 'übernommen']);
  untrack();
});

test('ein Formular schickt nur, was sich geändert hat – nach einem Fehler noch einmal', async () => {
  const save = changesSince({ name: 'Alt', phone: null });
  const sent = [];
  const send = async (c) => { sent.push(c); };
  await assert.rejects(save({ name: 'Alt', phone: '079' }, async () => { throw new Error('aus'); }));
  await save({ name: 'Alt', phone: '079' }, send);
  await save({ name: 'Alt', phone: '079' }, send);
  await save({ name: 'Alt', phone: null }, send);
  assert.deepEqual(sent, [{ phone: '079' }, { phone: null }]);
});

// ─── Ohne Antwort ────────────────────────────────────────────────────────────

const { taken } = await load('lib/take-proposal.ts');
/** Der Server: `run` antwortet mit `status` (0 = abgerissen), der Vorschlag steht danach auf `state`. */
function server(status, state) {
  const asked = [];
  globalThis.fetch = async (url, init) => {
    const method = init?.method?.toUpperCase() ?? 'GET';
    asked.push(method);
    if (method === 'POST' && status === 0) throw new TypeError('Failed to fetch');
    const at = method === 'POST' ? status : 200;
    const body = method === 'POST' && at < 400 ? { handgriff: { id: 7, state } } : at < 400 ? { id: 7, state } : { detail: 'Abgewiesen', code: 'x' };
    return { ok: at < 400, status: at, json: async () => body, clone() { return this; } };
  };
  return asked;
}

for (const status of [0, 409, 500, 502, 504]) {
  test(`Antwort ${status || 'verloren'}: gebucht heisst übernommen, sonst steht der Fehler – nie ein zweites Mal`, async () => {
    let asked = server(status, 'done');
    assert.equal((await taken({ id: 7, rev: 0 })).state, 'done');
    assert.deepEqual(asked, ['POST', 'GET']);
    asked = server(status, 'open');
    await assert.rejects(taken({ id: 7, rev: 0 }));
    assert.equal(asked.filter((m) => m === 'POST').length, 1);
  });
}

test('eine klare Abweisung fragt nicht nach', async () => {
  const asked = server(422, 'open');
  await assert.rejects(taken({ id: 7, rev: 0 }), /Abgewiesen/);
  assert.deepEqual(asked, ['POST']);
});

// ─── Die Bug-Form im Quelltext ───────────────────────────────────────────────

const reloads = (sf) => calls(sf, (name) => name.endsWith('.refetchQueries')).length;

test('niemand lädt nach einer Handlung alles von Hand nach – ausser dem Ziehen zum Aktualisieren', () => {
  const pulled = ['components/erp/detail-frame.tsx', 'components/erp/feed-panel.tsx'];
  const bad = files().filter((rel) => !pulled.includes(rel) && reloads(parse(rel)));
  assert.deepEqual(bad, [], 'die Invalidierung lädt schon (lib/use-feed) – hier lüde alles doppelt');
  assert.equal(reloads(parse("await qc.refetchQueries({ type: 'active' });", { text: true })), 1);
});
