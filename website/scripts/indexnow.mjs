// ►►► Neue Seiten sofort an Bing melden (IndexNow) – im Deploy der Produktion, nach dem Hosting. ◄◄◄
//
//   node website/scripts/indexnow.mjs merken <adresse> <datei>             die Sitemap, wie sie live steht, ablegen
//   node website/scripts/indexnow.mjs melden <adresse> <datei> <sitemap>   mit der neuen vergleichen und melden
//
// Gemeldet wird, was neu, geändert (`lastmod`) oder entfallen ist, in EINEM Aufruf; ohne Änderung keiner. IndexNow gibt
// die Meldung an Bing und die übrigen Teilnehmer weiter (Google liest die Sitemap selbst). Scheitert etwas, ist es eine
// Warnung: die Website ist dann schon ausgeliefert, und Bing findet die Seiten später über die Sitemap.
// Der Schlüssel ist kein Geheimnis: er steht als Datei im Stamm der Website und belegt, dass die Meldung von uns kommt.
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

export const KEY = 'a77ecbeee3b4df4ff54ebbe6052ac854';
export const ENDPOINT = 'https://api.indexnow.org/indexnow';
/** So viele Adressen nimmt IndexNow je Aufruf. */
const MAX = 10000;
const TIMEOUT = 15000;

/** Die Adressen einer Sitemap mit ihrem Stand. @param {string} xml @returns {Map<string, string>} */
export function read(xml) {
  const out = new Map();
  for (const [, body] of xml.matchAll(/<url>([\s\S]*?)<\/url>/g)) {
    const loc = body.match(/<loc>([^<]+)<\/loc>/)?.[1].trim().replace(/&lt;/g, '<').replace(/&amp;/g, '&');
    if (loc) out.set(loc, body.match(/<lastmod>([^<]+)<\/lastmod>/)?.[1].trim() ?? '');
  }
  return out;
}

/** Neu, geändert oder entfallen. @param {Map<string, string>} before @param {Map<string, string>} after */
export function changed(before, after) {
  return [
    ...[...after].filter(([url, at]) => before.get(url) !== at).map(([url]) => url),
    ...[...before.keys()].filter((url) => !after.has(url)),
  ];
}

/** Die live stehende Sitemap ablegen. @param {string} site @param {string} file @param {typeof fetch} [get] */
export async function remember(site, file, get = fetch) {
  const res = await get(`${site}/sitemap.xml`, { signal: AbortSignal.timeout(TIMEOUT) });
  if (!res.ok) throw new Error(`${site}/sitemap.xml: HTTP ${res.status}`);
  const xml = await res.text();
  if (!read(xml).size) throw new Error(`${site}/sitemap.xml nennt keine Seite`);
  writeFileSync(file, xml);
  return `${read(xml).size} Seiten stehen live.`;
}

/** Vergleichen und melden. @param {string} site @param {string} before @param {string} after @param {typeof fetch} [post] */
export async function report(site, before, after, post = fetch) {
  // Ohne den Stand davor wäre jede Seite «neu» – dann lieber keine Meldung.
  if (!existsSync(before)) throw new Error('die Sitemap vor dem Deploy fehlt, nichts gemeldet');
  const now = read(readFileSync(after, 'utf8'));
  if (!now.size) throw new Error('die neue Sitemap nennt keine Seite, nichts gemeldet');
  const host = new URL(site).host;
  const urls = changed(read(readFileSync(before, 'utf8')), now).filter((u) => new URL(u).host === host);
  if (!urls.length) return 'keine Seite hat sich geändert, nichts zu melden.';
  const res = await post(ENDPOINT, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
    body: JSON.stringify({ host, key: KEY, keyLocation: `${site}/${KEY}.txt`, urlList: urls.slice(0, MAX) }),
    signal: AbortSignal.timeout(TIMEOUT),
  });
  if (!res.ok) throw new Error(`IndexNow antwortet HTTP ${res.status} ${(await res.text()).slice(0, 200)}`);
  return `${urls.length} Seiten gemeldet (HTTP ${res.status}):\n${urls.map((u) => `  ${u}`).join('\n')}`;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [step, site = '', ...files] = process.argv.slice(2);
  const base = site.replace(/\/+$/, '');
  try {
    if (step === 'merken') console.log(`indexnow: ${await remember(base, files[0])}`);
    else if (step === 'melden') console.log(`indexnow: ${await report(base, files[0], files[1])}`);
    else throw new Error(`unbekannter Schritt «${step}»`);
  } catch (e) {
    console.log(`::warning::IndexNow: ${/** @type {Error} */ (e).message}`);
  }
}
