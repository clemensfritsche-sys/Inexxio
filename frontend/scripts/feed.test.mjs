/**
 * ►►► **Ein Schreibvorgang lädt nur nach, was er ändert – und nie zu wenig.** ◄◄◄
 *
 * Der ERP-Feed lud nach JEDER schreibenden Anfrage alle Listen neu (auch nach einer Prüfung
 * oder dem Abgleich der Postfächer, jede Minute). Jetzt invalidiert `lib/use-feed.ts` nur die
 * Listen, die `touchedBy(path)` aus `src/lib/feed.ts` nennt. Geprüft gegen die echte
 * Quelle (transpiliert): die Bug-Formen «zu wenig» (ein Auftrag lädt die Stücke nicht nach),
 * «unbekannt = nichts» (ein neuer Endpunkt liesse den Feed stehen) und «Präfix trifft
 * Fremdes» (`/orders` trifft `/ordersX`).
 *
 *     node --test scripts/feed.test.mjs
 */

import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';
import test from 'node:test';
import assert from 'node:assert/strict';
import ts from 'typescript';

const here = dirname(fileURLToPath(import.meta.url));
const js = ts.transpileModule(readFileSync(resolve(here, '../src/lib/feed.ts'), 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
}).outputText;
const { touchedBy, areaKey, DETAILS, feedKey, DATA_CHANGED, FEED_PAGE, nextOffset } = await import(
  `data:text/javascript;base64,${Buffer.from(js).toString('base64')}`
);
// Nur die Listen des Feeds (ihr Schlüssel beginnt mit «feed»).
const touched = (p) => touchedBy(p).filter((a) => areaKey(a)[0] === 'feed').sort();
/** Die Listen des Feeds – vorher notiert. */
const FEED_LISTS = ['articles', 'companies', 'documents', 'instances', 'orders', 'people', 'todo'];
// Beispielwerte für die Pfad-Teile – die Pfade selbst sind echte Routen (test_api_routes).
const oid = 100000123, step = 4, token = 'abc';
const API = '/api/v1';

test('ein Auftrag lädt Aufträge, Stücke, Artikel, Dokumente und «zu tun» nach', () => {
  for (const p of ['/api/v1/erp/orders', `/api/v1/erp/orders/${oid}/steps/${step}/confirm`,
    `/api/v1/erp/orders/${oid}/steps/${step}/voucher`]) {
    assert.deepEqual(touched(p), ['articles', 'documents', 'instances', 'orders', 'todo'], p);
  }
});

test('Personen, Firmen, Dokumente, Zeit – je ihre Listen', () => {
  assert.deepEqual(touched(`/api/v1/erp/records/${oid}`), ['companies', 'people', 'todo']);
  assert.deepEqual(touched(`/api/v1/auth/me/addresses/${step}`), ['companies', 'people', 'todo']);
  assert.deepEqual(touched('/api/v1/erp/articles'), ['articles']);
  assert.deepEqual(touched(`/api/v1/erp/documents/${oid}/refs`), ['documents', 'todo']);
  assert.deepEqual(touched(`/api/v1/erp/time/${oid}/swipe`), ['todo']);
  assert.deepEqual(touched(`/api/v1/admin/companies/${oid}`), ['companies', 'todo']);
  assert.deepEqual(touched('/api/v1/erp/messages'), ['people', 'todo']);
});

test('Prüfen, Vorschau-Lesen und ein leerer Abgleich ändern keine Liste', () => {
  for (const p of ['/api/v1/erp/orders/validate', '/api/v1/erp/articles/validate',
    '/api/v1/erp/documents/read', '/api/v1/erp/documents/compose', '/api/v1/erp/messages/sync',
    '/api/v1/auth/passkeys/register/verify', `/api/v1/public/document/${token}/agree`]) {
    assert.deepEqual(touched(p), [], p);
  }
  // Genau DIESER Pfad – ein Dokument neu lesen lassen ist eine Änderung am Dokument.
  assert.deepEqual(touched(`/api/v1/erp/documents/${oid}/read`), ['documents', 'todo']);
});

test('unbekannt heisst alle Listen – und ein Präfix trifft nur ganze Pfadteile', () => {
  assert.deepEqual(touched(`${API}/erp/neu`), FEED_LISTS);
  assert.deepEqual(touched(''), FEED_LISTS);
  assert.deepEqual(touched(`${API}/erp/ordersx`), FEED_LISTS);
  assert.deepEqual(touched('/api/v1/erp/records?x=1'), ['companies', 'people', 'todo']);
});

test('der Schlüssel einer Liste ist das Präfix, über das sie invalidiert wird', () => {
  assert.deepEqual([...feedKey('instances')], ['feed', 'instances']);
  assert.equal(DATA_CHANGED, 'inexxio:data-changed');
});

test('die Detailansichten hängen an derselben Tabelle', () => {
  const areas = (p) => new Set(touchedBy(p));
  const order = areas(`${API}/erp/orders/${oid}/steps/${step}/voucher`);
  for (const d of ['order', 'instance', 'article', 'stock', 'units', 'documentsOf', 'payments']) {
    assert.ok(order.has(d), `Handlung am Auftrag lädt «${d}» nicht nach`);
  }
  assert.ok(areas(`${API}/erp/documents/${oid}/refs`).has('documentsOf'), 'Kacheln am Datensatz');
  assert.ok(areas(`${API}/erp/documents`).has('document'));
  assert.ok(areas(`${API}/erp/messages`).has('history'));
  // Jede Änderung steht im Log – jeder Schreibvorgang lädt den Verlauf nach.
  for (const p of [`${API}/erp/orders/${oid}/steps/${step}/confirm`, `${API}/erp/records/${oid}`,
    `${API}/erp/documents/${oid}/refs`, `${API}/erp/time/${oid}/swipe`, `${API}/admin/companies/${oid}`]) {
    assert.ok(areas(p).has('history'), p);
  }
  assert.ok(areas(`${API}/erp/newsletter/${oid}/invite`).has('newsletter'));
  assert.ok(areas(`${API}/erp/messages/mailboxes/c${oid}/connect`).has('mailboxes'));
  assert.deepEqual([...areas(`${API}/erp/orders/validate`)], []);
  // Unbekannt heisst alles – auch jede Detailansicht.
  const all = areas(`${API}/erp/neu`);
  for (const d of DETAILS) assert.ok(all.has(d), d);
  assert.deepEqual([...areaKey('order')], ['order']);
  assert.deepEqual([...areaKey('orders')], ['feed', 'orders']);
});

test('Phase 5: jede Änderung lädt das Angeheftete; ein Handgriff lädt alles, Sagen nur das Gespräch', () => {
  const areas = (p) => new Set(touchedBy(p));
  // Ob sich im Umfeld etwas änderte, leitet der Server aus dem Log ab – jede Änderung am
  // Datensatz lädt das Angeheftete nach.
  for (const p of [`${API}/erp/records/${oid}`, `${API}/admin/companies/${oid}`,
    `${API}/erp/orders/${oid}/steps/${step}/voucher`]) {
    assert.ok(areas(p).has('pins') && areas(p).has('history'), p);
  }
  // Ein Handgriff kann alles, was das ERP kann – er lädt alles nach (Bug-Form: eine Notiz,
  // eine Firma, ein Auftrag aus einem Handgriff stünde nicht im Feed).
  for (const p of [`${API}/erp/assistant/handgriffe/${oid}/run`, `${API}/erp/assistant/handgriffe/${oid}/done`]) {
    for (const d of DETAILS) assert.ok(areas(p).has(d), `${p} → ${d}`);
  }
  for (const p of [`${API}/erp/assistant/talks`, `${API}/erp/assistant/handgriffe/${oid}/drop`]) {
    for (const d of ['talks', 'todo', 'pins', 'recordings']) assert.ok(areas(p).has(d), `${p} → ${d}`);
    assert.ok(!areas(p).has('orders'), p);
  }
  // Eine Datei ändert nichts; das Wissen neu wählen nur «Auf einen Blick».
  assert.deepEqual(touched(`${API}/erp/assistant/files`), []);
  assert.deepEqual([...areas(`${API}/erp/assistant/pins/${oid}/refresh`)], ['pins']);
  assert.deepEqual([...areas(`${API}/erp/orders/validate`)], []);
});

test('Phase 4: ein Stück der Aufnahme lädt nichts nach, «weiter abschreiben» bringt den Text', () => {
  const areas = (p) => new Set(touchedBy(p));
  const rec = 4711;
  // Alle 30 s ein Stück – lüde es alles nach (unbekannt → alle), liefe der Feed während eines
  // Meetings im Kreis.
  assert.deepEqual([...areas(`${API}/erp/recordings/${rec}/chunks`)], []);
  for (const d of ['recordings', 'todo']) {
    assert.ok(areas(`${API}/erp/recordings/${rec}/advance`).has(d), d);
  }
  for (const p of [`${API}/erp/recordings`, `${API}/erp/recordings/${rec}/stop`]) {
    assert.ok(areas(p).has('recordings') && areas(p).has('todo'), p);
  }
  // `*` ist genau EIN Pfadteil – nicht null, nicht zwei.
  assert.ok(areas(`${API}/erp/recordings/${rec}/x/chunks`).has('recordings'));
  assert.ok(areas(`${API}/erp/recordings//chunks`).has('recordings'));
  assert.ok(areas(`${API}/erp/recordings/${rec}/chunks/x`).has('recordings'));
});

test('jede Liste des Feeds blättert, bis eine Seite nicht voll ist', () => {
  const full = Array(FEED_PAGE).fill(0);
  assert.equal(nextOffset(full, [full]), FEED_PAGE, 'nach einer vollen Seite kommt die nächste');
  assert.equal(nextOffset(full, [full, full]), 2 * FEED_PAGE);
  assert.equal(nextOffset([1, 2], [full, [1, 2]]), undefined, 'eine halbe Seite ist die letzte');
  assert.equal(nextOffset([], [[]]), undefined);
  // Bug-Form: 1'000 Artikel, gefragt einmal – erreicht wird jede Zeile nur, wenn weiter gefragt wird.
  const rows = Array.from({ length: 1000 }, (_, i) => i);
  const pages = [];
  for (let at = 0; at !== undefined;) {
    const page = rows.slice(at, at + FEED_PAGE);
    pages.push(page);
    at = nextOffset(page, pages);
  }
  assert.equal(pages.flat().length, 1000);
});
