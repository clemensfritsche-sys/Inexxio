// IndexNow (scripts/indexnow.mjs) – ohne je etwas zu senden: der Aufruf ist eine Attrappe.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { KEY, changed, read, remember, report } from './indexnow.mjs';

const SITE = 'https://www.example.ch';
const map = (rows) => `<urlset>\n${Object.entries(rows).map(([p, at]) => `  <url><loc>${SITE}${p}</loc><lastmod>${at}</lastmod>\n    <xhtml:link rel="alternate" hreflang="fr" href="${SITE}/fr${p}"/></url>`).join('\n')}\n</urlset>`;
const dir = mkdtempSync(join(tmpdir(), 'indexnow-'));
const file = (name, text) => { const f = join(dir, name); writeFileSync(f, text); return f; };
const never = () => assert.fail('darf nicht senden');

test('die Schlüsseldatei steht im Stamm der Website und trägt genau den Schlüssel', () => {
  assert.match(KEY, /^[a-f0-9]{32}$/);
  assert.equal(readFileSync(new URL(`../public/${KEY}.txt`, import.meta.url), 'utf8'), KEY);
});

test('neu, geändert und entfallen – sonst nichts, und die Verweise auf andere Sprachen zählen nicht', () => {
  const before = read(map({ '/': '2026-10-08', '/service': '2026-10-08', '/alt': '2026-10-08' }));
  const after = read(map({ '/': '2026-10-08', '/service': '2026-12-24', '/neu': '2026-12-24' }));
  assert.equal(before.size, 3);
  assert.deepEqual(changed(before, after), [`${SITE}/service`, `${SITE}/neu`, `${SITE}/alt`]);
  assert.deepEqual(changed(after, after), []);
});

test('EIN Aufruf mit Schlüssel und allen Adressen', async () => {
  const calls = [];
  const said = await report(SITE, file('a.xml', map({ '/': '1' })), file('b.xml', map({ '/': '2', '/neu': '2' })),
    async (url, init) => { calls.push([url, JSON.parse(init.body)]); return new Response('', { status: 202 }); });
  assert.deepEqual(calls, [['https://api.indexnow.org/indexnow', {
    host: 'www.example.ch', key: KEY, keyLocation: `${SITE}/${KEY}.txt`, urlList: [`${SITE}/`, `${SITE}/neu`] }]]);
  assert.match(said, /2 Seiten gemeldet/);
});

test('ohne Änderung, ohne Stand davor und bei leerer Sitemap wird nichts gesendet', async () => {
  const same = file('same.xml', map({ '/': '1' }));
  assert.match(await report(SITE, same, same, never), /nichts zu melden/);
  await assert.rejects(report(SITE, join(dir, 'fehlt.xml'), same, never), /vor dem Deploy fehlt/);
  await assert.rejects(report(SITE, same, file('leer.xml', '<urlset></urlset>'), never), /keine Seite/);
});

test('eine Abweisung nennt den Grund; eine Fehlerseite wird nicht als Sitemap gemerkt', async () => {
  await assert.rejects(report(SITE, file('c.xml', map({ '/': '1' })), file('d.xml', map({ '/': '2' })),
    async () => new Response('key not valid', { status: 403 })), /403 key not valid/);
  await assert.rejects(remember(SITE, join(dir, 'x.xml'), async () => new Response('<html></html>')), /keine Seite/);
  await assert.rejects(remember(SITE, join(dir, 'x.xml'), async () => new Response('', { status: 404 })), /404/);
});
