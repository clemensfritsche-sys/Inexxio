/**
 * ►►► **Diktieren: kein Wort geht verloren** (`src/lib/dictation.ts`, `public/dictation-1.js`). ◄◄◄
 *
 * Geprüft gegen die echten Quellen (transpiliert), ohne Browser: die Leitung ist eine Attrappe. Die Bug-Formen: was vor
 * der Bereitschaft gesprochen wurde, fehlt · reisst die Leitung, gilt der halbe Text als ganz · ■ wartet ewig ·
 * Verworfenes kommt zurück · das Vorläufige steht doppelt da · der Ton läuft zu schnell oder zu langsam · die Stille
 * hält zu früh an.
 *
 *     node --test scripts/dictation.test.mjs
 */
import { readFileSync } from 'node:fs';
import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import ts from 'typescript';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
const js = ts.transpileModule(read('../src/lib/dictation.ts'), {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
}).outputText;
const D = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);

const tick = () => new Promise((r) => { setImmediate(r); });
function line() {
  const l = {
    sent: [], closed: false, onmessage: null, onclose: null,
    send(d) { l.sent.push(d); }, close() { l.closed = true; },
    says(m) { l.onmessage({ data: JSON.stringify(m) }); },
  };
  return l;
}
async function live(opts = {}) {
  const l = line();
  let changes = 0;
  const t = new D.LiveText(() => Promise.resolve(l), () => { changes += 1; }, opts.endMs ?? 1000);
  await tick();
  return { l, t, changes: () => changes };
}

test('was vor der Leitung gesprochen wurde, geht nach – der Reihe nach', async () => {
  const { l, t } = await live();
  t.push('a'); t.push('b');
  assert.deepEqual(l.sent, []);
  l.says({ ready: true });
  t.push('c');
  assert.deepEqual(l.sent, ['a', 'b', 'c']);
});

test('das Vorläufige ersetzt sich, das Feste bleibt', async () => {
  const { l, t } = await live();
  l.says({ ready: true });
  l.says({ now: 'Das' }); l.says({ now: 'Das Regal' });
  assert.deepEqual([t.text, t.now], ['', 'Das Regal']);
  l.says({ text: 'Das Regal steht.' });
  assert.deepEqual([t.text, t.now], ['Das Regal steht.', '']);
  l.says({ text: 'Gut.' });
  assert.equal(t.text, 'Das Regal steht. Gut.');
});

test('■ wartet auf das letzte Wort', async () => {
  const { l, t } = await live();
  l.says({ ready: true });
  const end = t.end();
  assert.equal(l.sent.at(-1), '{"end":true}');
  t.push('zu spät');
  assert.equal(l.sent.length, 1);
  l.says({ text: 'Letztes.' });
  l.says({ done: true, complete: true });
  assert.deepEqual(await end, { text: 'Letztes.', complete: true, why: '' });
  assert.ok(l.closed);
});

test('■, bevor die Leitung steht: der Ton geht noch, dann das Ende', async () => {
  const { l, t } = await live();
  t.push('a');
  void t.end();
  l.says({ ready: true });
  assert.deepEqual(l.sent, ['a', '{"end":true}']);
});

test('jeder Abriss heisst «nicht vollständig» – was dasteht, bleibt', async () => {
  for (const tear of [(l) => l.onclose({}), (l) => l.says({ problem: 'Deckel erreicht.' }),
    (l) => l.says({ done: true, complete: true }), (l) => l.says({ done: true, complete: false })]) {
    const { l, t } = await live();
    l.says({ ready: true });
    l.says({ text: 'Halb' });
    tear(l);                                   // mitten im Sprechen
    t.push('mehr');
    assert.deepEqual(l.sent, []);
    const got = await t.end();
    assert.equal(got.complete, false);
    assert.equal(got.text, 'Halb');
  }
});

test('keine Verbindung, oder die letzten Wörter kommen nie: nie ewig warten', async () => {
  const never = new D.LiveText(() => Promise.reject(new Error('Kein Netz.')));
  await tick();
  assert.deepEqual(await never.end(), { text: '', complete: false, why: 'Kein Netz.' });
  const { l, t } = await live({ endMs: 20 });
  l.says({ ready: true });
  assert.equal((await t.end()).complete, false);
});

test('✕: die Leitung geht zu, auch wenn sie erst danach steht', async () => {
  const l = line();
  let up;
  const t = new D.LiveText(() => new Promise((r) => { up = r; }));
  t.drop();
  up(l);
  await tick();
  assert.ok(l.closed);
});

test('Text zusammensetzen', () => {
  assert.equal(D.join('Eins', 'zwei'), 'Eins zwei');
  assert.equal(D.join('Eins', ', zwei'), 'Eins, zwei');
  assert.equal(D.join('', ' Eins'), 'Eins');
  assert.equal(D.join('Eins', ''), 'Eins');
  assert.equal(D.under('Oben ', ' unten '), 'Oben\n\nunten');
  assert.equal(D.under('', 'unten'), 'unten');
  assert.equal(D.under('Oben', '  '), 'Oben');
});

test('die ganze Abschrift ersetzt nur den halben Text', () => {
  // Bug-Form: jemand tippte weiter, während abgeschrieben wurde – das Diktat stand doppelt da.
  assert.equal(D.instead('Oben\n\nHalb', 'Oben', 'Oben\n\nHalb', 'Halb und ganz.'), 'Oben\n\nHalb und ganz.');
  assert.equal(D.instead('Halb plus', '', 'Halb', 'Halb und ganz.'), 'Halb und ganz. plus');
  assert.equal(D.instead('Neu geschrieben', '', 'Halb', 'Ganz.'), 'Neu geschrieben\n\nGanz.');
});

test('fehlt Ton auf dem Weg hinaus, zählt die Sicherheitskopie', async () => {
  // Bug-Form: der Ton-Faden startete spät oder setzte aus, der Server meldete trotzdem «vollständig».
  const { l, t } = await live();
  l.says({ ready: true });
  for (let i = 0; i < 40; i++) t.push(new ArrayBuffer(3200));
  assert.ok(Math.abs(t.sent - 4) < 1e-6);
  assert.equal(D.gap(7, t.sent), true);
  assert.equal(D.gap(4.2, t.sent), false);
});

test('hört der Server von selbst auf, sagt es die Leiste', async () => {
  const { l, t } = await live();
  l.says({ ready: true });
  l.says({ done: true, complete: false });
  assert.ok(t.why);
});

test('30 s Stille halten an, ein Laut setzt sie zurück', () => {
  const s = D.silence(0);
  assert.equal(s.hear(0, 29_000), false);
  assert.equal(s.hear(0.5, 29_500), false);
  assert.equal(s.hear(0.1, 59_000), false);
  assert.equal(s.hear(0.1, 59_500), true);
});

// ─── Der Ton-Faden ───────────────────────────────────────────────────────────────────

function thread(rate) {
  let Made;
  const sent = [];
  vm.runInNewContext(read('../public/dictation-1.js'), {
    sampleRate: rate, Math, Float32Array, Int16Array,
    AudioWorkletProcessor: class { port = { postMessage: (m) => { sent.push(m); } }; },
    registerProcessor: (name, cls) => { assert.equal(name, 'dictation'); Made = cls; },
  });
  return { p: new Made(), sent };
}

/** Eine Sekunde Sinus durch den echten Faden: alle Stücke, aneinandergehängt. */
function through(rate, hz) {
  const { p, sent } = thread(rate);
  for (let at = 0; at < rate; at += 128) {
    p.process([[Float32Array.from({ length: 128 }, (_, i) => 0.5 * Math.sin((2 * Math.PI * hz * (at + i)) / rate))]]);
  }
  p.port.onmessage();
  assert.equal(sent.pop(), null, 'sagt, wenn das letzte Stück draussen ist');
  return Int16Array.from(sent.flatMap((b) => [...new Int16Array(b)]));
}
const loud = (x) => Math.max(...x.slice(200, -200).map(Math.abs)) / 32767;
const crossings = (x) => x.reduce((n, v, i) => n + (i > 0 && x[i - 1] < 0 && v >= 0 ? 1 : 0), 0);

test('16 kHz aus jedem Mikrofon: Tempo, Höhe und Lautstärke stimmen', () => {
  for (const rate of [44_100, 48_000, 16_000]) {
    const x = through(rate, 440);
    assert.ok(Math.abs(x.length - 16_000) < 40, `${rate}: ${x.length} Werte`);
    assert.ok(Math.abs(crossings(x) - 440) <= 3, `${rate}: ${crossings(x)} Hz`);
    assert.ok(Math.abs(loud(x) - 0.5) < 0.02, `${rate}: ${loud(x)}`);
  }
});

test('was über 8 kHz liegt, klingt nicht als falscher Ton mit', () => {
  assert.ok(loud(through(48_000, 11_000)) < 0.02);
});

test('ohne Signal vom Mikrofon läuft der Faden weiter', () => {
  const { p, sent } = thread(48_000);
  assert.equal(p.process([[]]), true);
  assert.deepEqual(sent, []);
});
