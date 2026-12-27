/**
 * ►►► **Ein Schreibvorgang lädt nur nach, was er ändert – und nie zu wenig.** ◄◄◄
 *
 * Der ERP-Feed lud nach JEDER schreibenden Anfrage alle Listen neu (auch nach einer Prüfung
 * oder dem Abgleich der Postfächer, jede Minute). Jetzt invalidiert `lib/use-feed.ts` nur die
 * Listen, die `touchedBy(path)` aus `src/lib/feed.ts` nennt. Geprüft gegen die echte
 * Quelle (transpiliert): die Bug-Formen «zu wenig» (ein Dokument lädt «zu tun» nicht nach),
 * «unbekannt = nichts» (ein neuer Endpunkt liesse den Feed stehen) und «Präfix trifft
 * Fremdes» (`/records` trifft `/recordsX`).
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
const { feedWaits, pinnedRows, touchedBy, areaKey, DETAILS, feedKey, DATA_CHANGED, FEED_PAGE, nextOffset } = await import(
  `data:text/javascript;base64,${Buffer.from(js).toString('base64')}`
);
// Nur die Listen des Feeds (ihr Schlüssel beginnt mit «feed»).
const touched = (p) => touchedBy(p).filter((a) => areaKey(a)[0] === 'feed').sort();
/** Die Listen des Feeds – vorher notiert. */
const FEED_LISTS = ['articles', 'companies', 'documents', 'orders', 'people', 'pieces', 'templates', 'todo'];
// Beispielwerte für die Pfad-Teile – die Pfade selbst sind echte Routen (test_api_routes).
const oid = 100000123, step = 4, token = 'abc', month = '2027-01';
const API = '/api/v1';

test('ein Lohnlauf lädt Dokumente und «zu tun» nach', () => {
  for (const p of [`/api/v1/erp/pay/companies/${oid}/runs/${month}/release`, `/api/v1/erp/records/${oid}/pay/uvg`]) {
    assert.ok(touched(p).includes('todo'), p);
  }
  assert.deepEqual(touched(`/api/v1/erp/pay/companies/${oid}/runs/${month}/release`), ['documents', 'todo']);
});

test('Personen, Firmen, Dokumente, Zeit – je ihre Listen', () => {
  assert.deepEqual(touched(`/api/v1/erp/records/${oid}`), ['companies', 'people', 'todo']);
  assert.deepEqual(touched(`/api/v1/auth/me/addresses/${step}`), ['companies', 'people', 'todo']);
  assert.deepEqual(touched(`/api/v1/erp/documents/${oid}/refs`), ['documents', 'todo']);
  // Die AGB einer Gesellschaft: ihr Datensatz sagt, ob noch eine neuere Vorlage wartet.
  for (const p of ['/api/v1/erp/documents/template', `/api/v1/erp/documents/${oid}/field`, '/api/v1/erp/documents']) {
    assert.deepEqual(touched(p), ['companies', 'documents', 'todo'], p);
  }
  assert.deepEqual(touched(`/api/v1/erp/time/${oid}/swipe`), ['todo']);
  assert.deepEqual(touched(`/api/v1/admin/companies/${oid}`), ['companies', 'todo']);
  // «Freigeben und senden» legt mit der Mail das Rechnungspapier an (ein Dokument).
  assert.deepEqual(touched('/api/v1/erp/messages'), ['documents', 'people', 'todo']);
  // Neubau E2: eine Vorlage steht auch an ihren Aufträgen (Name, Fassung). E14: ein Auftrag bringt Aufgaben, greift Stücke und lässt eine Frist ruhen.
  assert.deepEqual(touched(`/api/v1/erp/templates/${oid}/versions`), ['orders', 'templates', 'todo']);  // E11: eine Fassung wartet auf die zweite Person
  assert.deepEqual(touched(`/api/v1/erp/orders/${oid}`), ['orders', 'pieces', 'todo']);
  assert.deepEqual(touched(`/api/v1/erp/orders/${oid}/lines`), ['orders', 'pieces', 'todo']);
  assert.deepEqual(touched(`/api/v1/erp/orders/${oid}/invoice`), ['documents', 'orders']);
  // E14: eine Anlage ändert keine Liste, «nicht mehr erinnern» nimmt eine Aufgabe weg.
  assert.deepEqual(touched(`/api/v1/erp/pieces/${oid}/asset/retire`), ['pieces']);   // sein Zustand steht in der Liste der Stücke
  assert.deepEqual(touched(`/api/v1/erp/deadlines/${oid}/drop`), ['todo']);
  // E4: Offerte, Zusage, Anzahlung legen Papiere an und ändern das Schloss oben am Auftrag.
  // E5a: Gutschrift, Storno, Rückzahlung und Mahnung ebenso.
  for (const p of ['offer', 'accept', 'deposit', 'partial', 'ownership', 'credit', 'cancel', 'refunds', 'reminder']) {
    assert.deepEqual(touched(`/api/v1/erp/orders/${oid}/money/${p}`), ['documents', 'orders', 'todo'], p);
  }
});

test('Prüfen und Vorschau-Lesen ändern keine Liste', () => {
  for (const p of [`/api/v1/erp/records/${oid}/staff-facts/notice/preview`, '/api/v1/erp/documents/model',
    '/api/v1/erp/documents/read', '/api/v1/erp/documents/compose', '/api/v1/erp/messages/preview',
    `/api/v1/erp/orders/${oid}/invoice/preview`, `/api/v1/erp/orders/${oid}/money/offer/preview`,
    `/api/v1/erp/orders/${oid}/money/deposit/preview`, `/api/v1/erp/orders/${oid}/money/partial/preview`,
    `/api/v1/erp/orders/${oid}/money/credit/preview`, `/api/v1/erp/orders/${oid}/money/cancel/preview`,
    `/api/v1/erp/orders/${oid}/money/reminder/preview`, `/api/v1/erp/orders/${oid}/money/replace/preview`,
    '/api/v1/auth/passkeys/register/verify', `/api/v1/public/document/${token}/${oid}/sign`]) {
    assert.deepEqual(touched(p), [], p);
  }
  // Einen Artikel prüfen (E8) speichert nichts.
  assert.deepEqual(touched(`/api/v1/erp/articles/${oid}/check`), []);
  // Genau DIESER Pfad – ein Dokument neu lesen lassen ist eine Änderung am Dokument.
  assert.deepEqual(touched(`/api/v1/erp/documents/${oid}/read`), ['documents', 'todo']);
});

test('unbekannt heisst alle Listen – und ein Präfix trifft nur ganze Pfadteile', () => {
  assert.deepEqual(touched(`${API}/erp/neu`), FEED_LISTS);
  assert.deepEqual(touched(''), FEED_LISTS);
  assert.deepEqual(touched(`${API}/erp/recordsx`), FEED_LISTS);
  assert.deepEqual(touched('/api/v1/erp/records?x=1'), ['companies', 'people', 'todo']);
});

test('der Schlüssel einer Liste ist das Präfix, über das sie invalidiert wird', () => {
  assert.deepEqual([...feedKey('documents')], ['feed', 'documents']);
  assert.equal(DATA_CHANGED, 'inexxio:data-changed');
});

test('die Detailansichten hängen an derselben Tabelle', () => {
  const areas = (p) => new Set(touchedBy(p));
  const pay = areas(`${API}/erp/pay/companies/${oid}/runs/${month}/release`);
  for (const d of ['pay', 'time', 'document', 'documentsOf']) {
    assert.ok(pay.has(d), `Lohnlauf lädt «${d}» nicht nach`);
  }
  assert.ok(areas(`${API}/erp/documents/${oid}/refs`).has('documentsOf'), 'Kacheln am Datensatz');
  assert.ok(areas(`${API}/erp/documents`).has('document'));
  // Eine Lieferantenrechnung, an der Gesellschaft abgelegt, wartet dort auf «Buchen» – sofort, nicht erst nach Neuladen.
  for (const p of [`${API}/erp/documents`, `${API}/erp/documents/${oid}/field`]) assert.ok(areas(p).has('company'), p);
  assert.ok(areas(`${API}/erp/messages`).has('history'));
  // Jede Änderung steht im Log – jeder Schreibvorgang lädt den Verlauf nach.
  for (const p of [`${API}/erp/pay/companies/${oid}/runs/${month}/release`, `${API}/erp/records/${oid}`,
    `${API}/erp/documents/${oid}/refs`, `${API}/erp/time/${oid}/swipe`, `${API}/admin/companies/${oid}`]) {
    assert.ok(areas(p).has('history'), p);
  }
  assert.ok(areas(`${API}/erp/newsletter/${oid}/invite`).has('newsletter'));
  // Eine übrige Mail holen legt eine Nachricht an; über den Absender entscheiden ändert nur die Liste der übrigen.
  const rest = areas(`${API}/erp/messages/mailboxes/u${oid}/rest/18f/take`);
  for (const d of ['rest', 'people', 'todo', 'history']) assert.ok(rest.has(d), d);
  assert.deepEqual([...areas(`${API}/erp/messages/mailboxes/u${oid}/senders`)], ['rest']);
  // «Gehört nicht ins ERP» und «Für alle öffnen»: Verlauf, Suche (liegt unter `history`) und Aufgaben sofort neu.
  for (const w of ['dismiss', 'open']) for (const d of ['history', 'todo']) assert.ok(areas(`${API}/erp/messages/7/${w}`).has(d), `${w}: ${d}`);
  assert.ok(areas(`${API}/erp/messages/7/dismiss`).has('rest'));
  assert.ok(areas(`${API}/erp/messages/mailboxes/c${oid}/connect`).has('mailboxes'));
  assert.deepEqual([...areas(`${API}/erp/documents/compose`)], []);
  // Unbekannt heisst alles – auch jede Detailansicht.
  const all = areas(`${API}/erp/neu`);
  for (const d of DETAILS) assert.ok(all.has(d), d);
  assert.deepEqual([...areaKey('document')], ['document']);
  assert.deepEqual([...areaKey('documents')], ['feed', 'documents']);
});

/** Der Bereich eines Schlüssels aus `lib/queries.ts` (`name: (…) => key('<Bereich>', …)`). */
const queries = readFileSync(resolve(here, '../src/lib/queries.ts'), 'utf8');
const areaOf = (name) => new RegExp(`\\b${name}: \\([^)]*\\) => key\\('(\\w+)'`).exec(queries)?.[1];

test('ein neuer oder geänderter Auftrag steht ohne Neuladen an seiner Person und Firma', () => {
  // Bug-Form: der Schlüssel läge unter der Person – ein Auftrag lädt keine Personen nach.
  assert.ok(areaOf('partyOrders'));
  for (const p of [`${API}/erp/orders`, `${API}/erp/orders/${oid}`, `${API}/erp/orders/${oid}/lines`, `${API}/erp/orders/${oid}/money/cancel`]) {
    assert.ok(touchedBy(p).includes(areaOf('partyOrders')), p);
    assert.ok(!touchedBy(p).includes(areaOf('newsletter')), p);
  }
});

test('Phase 5: jede Änderung lädt das Angeheftete; ein Handgriff lädt alles, Sagen nur das Gespräch', () => {
  const areas = (p) => new Set(touchedBy(p));
  // Ob sich im Umfeld etwas änderte, leitet der Server aus dem Log ab – jede Änderung am
  // Datensatz lädt das Angeheftete nach.
  for (const p of [`${API}/erp/records/${oid}`, `${API}/admin/companies/${oid}`,
    `${API}/erp/documents/${oid}/refs`]) {
    assert.ok(areas(p).has('pins') && areas(p).has('history'), p);
  }
  // Ein Handgriff kann alles, was das ERP kann – er lädt alles nach (Bug-Form: eine Notiz,
  // eine Firma, ein Dokument aus einem Handgriff stünde nicht im Feed).
  for (const p of [`${API}/erp/assistant/handgriffe/${oid}/run`, `${API}/erp/assistant/handgriffe/${oid}/done`]) {
    for (const d of DETAILS) assert.ok(areas(p).has(d), `${p} → ${d}`);
  }
  for (const p of [`${API}/erp/assistant/talks`, `${API}/erp/assistant/handgriffe/${oid}/drop`]) {
    for (const d of ['talks', 'todo', 'pins']) assert.ok(areas(p).has(d), `${p} → ${d}`);
    assert.ok(!areas(p).has('documents'), p);
  }
  // Eine Datei ändert nichts; das Wissen neu wählen nur «Auf einen Blick».
  assert.deepEqual(touched(`${API}/erp/assistant/files`), []);
  assert.deepEqual([...areas(`${API}/erp/assistant/pins/${oid}/refresh`)], ['pins']);
  assert.deepEqual([...areas(`${API}/erp/documents/compose`)], []);
});

test('Diktieren bringt nur Text ins Feld – es lädt nichts nach', () => {
  assert.deepEqual([...touchedBy(`${API}/erp/dictation`)], []);
  // `*` ist genau EIN Pfadteil – nicht null, nicht zwei.
  assert.ok(touchedBy(`${API}/erp/assistant/handgriffe/1/run`).includes('documents'));
  assert.ok(!touchedBy(`${API}/erp/assistant/handgriffe/1/2/run`).includes('documents'));
});

test('jede Liste des Feeds blättert, bis eine Seite nicht voll ist', () => {
  const full = Array(FEED_PAGE).fill(0);
  assert.equal(nextOffset(full, [full]), FEED_PAGE, 'nach einer vollen Seite kommt die nächste');
  assert.equal(nextOffset(full, [full, full]), 2 * FEED_PAGE);
  assert.equal(nextOffset([1, 2], [full, [1, 2]]), undefined, 'eine halbe Seite ist die letzte');
  assert.equal(nextOffset([], [[]]), undefined);
  // Bug-Form: 1'000 Dokumente, gefragt einmal – erreicht wird jede Zeile nur, wenn weiter gefragt wird.
  const rows = Array.from({ length: 1000 }, (_, i) => i);
  const pages = [];
  for (let at = 0; at !== undefined;) {
    const page = rows.slice(at, at + FEED_PAGE);
    pages.push(page);
    at = nextOffset(page, pages);
  }
  assert.equal(pages.flat().length, 1000);
});

test('B22: ein Klick auf die offene Zeile schliesst – erst nach 500 ms, nie im Doppelklick, nie verborgen', async () => {
  const { rowClick, CLOSE_AFTER_MS } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
  assert.equal(CLOSE_AFTER_MS, 500);
  assert.equal(rowClick(true, 1000, 1000 + 499), 'open');    // Doppelklick, oder er lädt noch
  assert.equal(rowClick(true, 1000, 1000 + 500), 'close');   // schon offen: zurück zu «Jetzt»
  assert.equal(rowClick(false, 1000, 9000), 'open');         // eine andere Zeile, oder am Handy die Liste
});

/** Eine Aufgabe an Datensatz `nr` – nehmbar oder (nur für den Admin sichtbar) die eines anderen. */
const due = (nr, over = {}) => ({ object_id: nr, items: [{ type: 'order', offered: true, ...over }] });

test('zuoberst steht der eigene Datensatz, darunter die Aufgabe – jede Zeile genau einmal', () => {
  const rows = [{ type: 'order', objectId: 9 }, { type: 'article', objectId: 5 }, { type: 'user', objectId: 3 }, { type: 'user', objectId: 2 }];
  const at = (over) => {
    const p = pinnedRows(rows, { me: 3, task: 5, filter: null, search: '', todos: [due(3), due(5)], ...over });
    const nrs = p.rest.map((r) => r.objectId);
    assert.equal((p.own ? 1 : 0) + p.todo.filter((t) => t.row).length + nrs.length, rows.length);   // nichts doppelt, nichts weg
    return [p.own?.objectId ?? null, p.todo.map((t) => t.todo.object_id), nrs];
  };
  assert.deepEqual(at({}), [3, [5], [9, 2]]);                            // meine Aufgabe an mir selbst steht in meiner Zeile
  assert.deepEqual(at({ filter: 'user' }), [3, [], [9, 5, 2]]);
  assert.deepEqual(at({ filter: 'order' }), [null, [], [9, 5, 3, 2]]);   // ein anderer Filter zeigt nur seine Art
  assert.deepEqual(at({ search: 'kran' }), [null, [], [9, 5, 3, 2]]);    // die Suche ordnet niemand um
  assert.deepEqual(at({ me: null, task: null, todos: [] }), [null, [], [9, 5, 3, 2]]);
});

test('«Zu tun» zeigt jeden Datensatz mit einer Aufgabe – auch ohne geladene Zeile, in der Reihenfolge des Servers', () => {
  const rows = [1, 2, 3, 4, 5, 6].map((n) => ({ type: 'order', objectId: n }));
  // 99 ist ein Stück: seine Zeile ist nie geladen. Bug-Form: es zählte mit und stand nirgends (27.12.2026).
  const todos = [due(5, { offered: false }), due(99, { type: 'piece' }), due(2), due(4), due(1)];
  const at = (over) => {
    const p = pinnedRows(rows, { me: null, task: 4, filter: null, search: '', todos, ...over });
    return [p.todo.map((t) => t.todo.object_id), p.waiting, p.rest.map((r) => r.objectId)];
  };
  assert.deepEqual(at({}), [[4, 99, 2], 5, [1, 3, 5, 6]]);               // eingeklappt bleibt, was oben fehlt, unten stehen
  assert.deepEqual(at({ all: true }), [[4, 99, 2, 1, 5], 5, [3, 6]]);    // was nur der Admin sieht, zuletzt
  assert.deepEqual(at({ me: 2 }), [[4, 99, 1], 4, [3, 5, 6]]);
  assert.deepEqual(at({ filter: 'order' }), [[], 0, [1, 2, 3, 4, 5, 6]]);
  assert.deepEqual(at({ todos: [due(7, { type: null })] })[1], 0);       // ohne Art lässt es sich nicht öffnen – dann zählt es auch nicht
});

test('auf «Zu tun» wartet nur die Liste, die es zuoberst zeigt', () => {
  const at = (over) => feedWaits({ loading: false, tasksPending: true, filter: null, search: '', ...over });
  assert.equal(at({}), true);                            // sonst rutschen die Zeilen, wenn die Aufgaben kommen
  assert.equal(at({ tasksPending: false }), false);      // Antwort, Fehler oder Zeit um
  assert.equal(at({ filter: 'order' }), false);
  assert.equal(at({ search: 'kran' }), false);
  assert.equal(at({ loading: true, tasksPending: false }), true);
});
