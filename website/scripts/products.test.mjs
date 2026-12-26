// Der Konfigurator: welches Bild, welche Spanne (src/lib/choice.mjs) – und dass config/products.mjs in sich stimmt.
import test from 'node:test';
import assert from 'node:assert/strict';
import { francs, isCustom, pictureOf, spanOf } from '../src/lib/choice.mjs';
import { deviceOf, devicePath, deviceRef, partMoney, partNumber } from '../src/lib/parts.mjs';
import { places, products } from '../src/config/products.mjs';

const { words, ...all } = products;
const view = (p, answers, active) =>
  p.pictures[pictureOf(p.pictures, p.questions.map((q) => q.id), answers, p.sum ? p.questions.at(-1).id : active)].src;
const heu = all.heukran, tro = all.trommel;

test('jeder Platz gehört genau einer Antwort, jedes Bild einer Frage und Antwort, die es gibt', () => {
  const used = Object.values(all).flatMap((p) => p.questions.flatMap((q) => q.options.map((o) => o.place).filter(Boolean)));
  assert.deepEqual(used.sort(), Object.keys(places).sort());
  for (const p of Object.values(all)) {
    assert.deepEqual(p.pictures[0].when, {}, 'das erste Bild gilt immer');
    for (const v of p.pictures) for (const [q, a] of Object.entries(v.when)) {
      const found = p.questions.find((x) => x.id === q);
      assert.ok(found && (a === '*' || found.options.some((o) => o.id === a)), `${v.src}: ${q}=${a}`);
    }
  }
});

test('nur die erste Frage bestimmt den Preis', () => {
  for (const p of Object.values(all)) p.questions.forEach((q, i) => q.options.forEach((o) => assert.equal(!!o.place, i === 0)));
});

test('Heukran: jede Antwort wechselt das Bild, die zuletzt berührte Frage zählt', () => {
  assert.equal(view(heu, {}, 'stock'), 'heukran-titel');
  assert.equal(view(heu, {}, 'gut'), 'foto/heukran-greifer', 'eine offene Frage zeigt ihre Ansicht');
  const a = { stock: 'mehrere', gut: 'ballen', bau: 'kurve' };
  assert.equal(view(heu, a, 'stock'), 'foto/heukran-bruecke');
  assert.equal(view(heu, a, 'gut'), 'foto/heukran-angepasst');
  assert.equal(view(heu, a, 'bau'), 'karten/kran-versatz');
  for (const q of heu.questions) for (const o of q.options) assert.notEqual(view(heu, { [q.id]: o.id }, q.id), 'heukran-titel');
});

test('Trommel: das Bild zeigt alles Gewählte zusammen und verliert nie etwas', () => {
  const at = (a) => view(tro, a, 'ladung').replace('produkte/trommel-', '');
  assert.equal(at({}), 'start');
  assert.equal(at({ ladung: 'm7' }), 'trommel');
  assert.equal(at({ ladung: 'm7', antrieb: 'gut' }), 'trommel');
  assert.equal(at({ ladung: 'm7', antrieb: 'muede', teile: 'bleiben' }), 'antrieb');
  assert.equal(at({ ladung: 'm7', antrieb: 'gut', teile: 'neu' }), 'teile');
  assert.equal(at({ antrieb: 'muede', teile: 'neu' }), 'aufbau');
  assert.equal(at({ farbe: 'blau' }), 'trommel', 'eine Farbe zeigt die neue Trommel');
  assert.equal(at({ farbe: 'blau', antrieb: 'muede' }), 'antrieb');
});

test('die Spanne: die gewählte, sonst die weite – und nie zu wenig versprochen', () => {
  const prices = { 'heukran-schiene': { low: 1, high: 3 }, 'heukran-bruecke': { low: 2, high: 5 }, 'heukran-drehkran': { low: 4, high: 9 } };
  assert.deepEqual(spanOf(heu.questions, { stock: 'mehrere' }, prices), { low: 2, high: 5 });
  assert.deepEqual(spanOf(heu.questions, {}, prices), { low: 1, high: 9 });
  assert.deepEqual(spanOf(heu.questions, { stock: 'unsure' }, prices), { low: 1, high: 9 });
  assert.equal(spanOf(heu.questions, { stock: 'mehrere', bau: 'kurve' }, prices), null, 'nach Mass: kein Betrag');
  assert.ok(isCustom(heu.questions, { bau: 'kurve' }));
  const { 'heukran-drehkran': _, ...some } = prices;
  assert.equal(spanOf(heu.questions, {}, some), null, 'fehlt ein Produkt, gibt es keine weite Spanne');
  assert.deepEqual(spanOf(heu.questions, { stock: 'ein' }, some), { low: 1, high: 3 });
  assert.equal(spanOf(heu.questions, { stock: 'winkel' }, some), null);
  assert.equal(spanOf(heu.questions, {}, {}), null);
});

test('Beträge schweizerisch, ganze Franken', () => {
  assert.equal(francs(41000), "41'000");
  assert.equal(francs(1234567.4), "1'234'567");
  assert.equal(francs(900), '900');
});

test('Teile: Preis und Nummer aus der Adresse', () => {
  assert.equal(partMoney('480.00'), 'CHF 480');
  assert.equal(partMoney('1089.5'), "CHF 1'089.50");
  assert.equal(partMoney(null), '');
  assert.equal(partNumber('/produkte/auslaufrinne-100000123'), 100000123);
  assert.equal(partNumber('/fr/produits/goulotte-2-m-100000123/'), 100000123);
  assert.equal(partNumber('/produkte'), 0);
  assert.equal(partNumber('/produkte/rinne-1234'), 0);
});

test('jede Sprache leitet die Adressen der Teile und Geräte auf ihre Seite', async () => {
  const { readFileSync } = await import('node:fs');
  const { hosting } = JSON.parse(readFileSync('../firebase.json', 'utf8'));
  const { languages, SOURCE } = await import('../src/config/languages.mjs');
  for (const l of languages.filter((x) => x.status !== 'planned')) {
    for (const page of ['/produkte', '/geraet']) {
      const base = l.code === SOURCE ? page : JSON.parse(readFileSync(`src/i18n/${l.code}/pfade.json`, 'utf8'))[page];
      assert.ok(hosting.rewrites.some((r) => r.source === `${base}/**` && r.destination === `${base}.html`), `${l.code}: ${base}`);
    }
  }
});

test('Schild: Nummer und Code, wie sie jemand tippt oder scannt', () => {
  assert.equal(deviceRef('100 000 825', 'k7m-2q9'), '100000825-K7M2Q9');
  for (const [n, c] of [['100000825', 'K7M2Q'], ['100000825', 'K7M2QO'], ['10000082', 'K7M2Q9'], ['', '']]) assert.equal(deviceRef(n, c), '');
  assert.equal(deviceOf('?geraet=100000825-K7M2Q9'), '100000825-K7M2Q9');
  assert.equal(deviceOf('?geraet=<script>'), '');
  assert.deepEqual(devicePath('/100000825/K7M2Q9'), { number: '100000825', code: 'K7M2Q9', scanned: true });
  assert.deepEqual(devicePath('/fr/appareil/100000825/K7M2Q9/'), { number: '100000825', code: 'K7M2Q9', scanned: false });
  assert.deepEqual(devicePath('/geraet'), { number: '', code: '', scanned: false });
});

test('die Adresse am Schild führt auf die Geräteseite – für immer, und sonst keine', async () => {
  const { readFileSync } = await import('node:fs');
  const { hosting } = JSON.parse(readFileSync('../firebase.json', 'utf8'));
  const { pattern, destination } = hosting.rewrites.filter((r) => r.regex).map((r) => ({ pattern: new RegExp(r.regex), destination: r.destination }))[0];
  assert.equal(destination, '/geraet.html');
  for (const good of ['/100000825', '/100000825/K7M2Q9', '/100000825/K7M2Q9/']) assert.ok(pattern.test(good), good);
  for (const bad of ['/1000008250/K7M2Q9', '/010000825/K7M2Q9', '/erp/100000825', '/en/100000825']) assert.ok(!pattern.test(bad), bad);
  assert.ok(!hosting.redirects.some((r) => new RegExp(r.regex.replace('(?i)', ''), 'i').test('/100000825/K7M2Q9')), 'keine Weiterleitung davor');
});
