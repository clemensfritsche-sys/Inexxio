/**
 * ►►► **Das Original einer Mail läuft im Rahmen ohne Rechte.** ◄◄◄ Das HTML schrieb jemand von aussen: kein Skript, keine
 * Herkunft, kein Nachladen – und kein anderer Weg, fremdes HTML in die Seite zu setzen.
 *
 *     node --test scripts/mail-original.test.mjs
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { find, files, load, parse, read, ts } from './lib/source.mjs';

const OWN = 'https://erp.example';
const { csp, SANDBOX, originalDoc } = await load('lib/mail-original.ts', {});
const CSP = csp(OWN);

/** Was einem Rahmen fehlt, damit fremdes HTML darin nichts tun kann – leer: gut. */
function weak(sandbox, csp) {
  const allowed = new Set(sandbox.split(/\s+/).filter(Boolean));
  const rule = Object.fromEntries(csp.split(';').map((d) => d.trim().split(/\s+/)).map(([k, ...v]) => [k, v.join(' ')]));
  return [...[...allowed].filter((a) => !['allow-popups', 'allow-popups-to-escape-sandbox'].includes(a)),
    ...(rule['default-src'] === "'none'" ? [] : ['default-src']),
    ...(rule['img-src'] === `data: ${OWN}` ? [] : ['img-src']),
    ...Object.keys(rule).filter((k) => !['default-src', 'img-src', 'style-src', 'form-action'].includes(k))];
}

/** Die Rahmen einer Datei, die `srcDoc` setzen, ohne `sandbox`. */
function bare(source) {
  return find(source, (n) => (ts.isJsxSelfClosingElement(n) || ts.isJsxOpeningElement(n)) && n.tagName.getText(source) === 'iframe')
    .map((n) => n.attributes.properties.map((p) => p.name?.getText(source)))
    .filter((names) => names.includes('srcDoc') && !names.includes('sandbox'));
}

test('kein Skript, keine Herkunft, nichts von aussen', () => {
  assert.deepEqual(weak(SANDBOX, CSP), []);
  const shown = read('components/erp/communication/original.tsx');
  assert.match(shown, /sandbox=\{SANDBOX\} srcDoc=\{originalDoc\(mail\.html, window\.location\.origin\)/);
});

test('unsere Regel steht vor allem, was die Mail mitbringt', () => {
  const evil = '<meta http-equiv="Content-Security-Policy" content="img-src *"><base target="_self"><img src="https://x.example/p.gif">';
  const out = originalDoc(evil, OWN);
  assert.ok(out.indexOf(CSP) > 0 && out.indexOf(CSP) < out.indexOf(evil));
  assert.ok(out.indexOf('<base target="_blank">') < out.indexOf(evil));
});

test('jeder Rahmen mit eigenem Inhalt hat eine Sandbox', () => {
  for (const f of files().filter((x) => x.endsWith('.tsx'))) assert.deepEqual(bare(parse(f)), [], f);
});

test('der Wächter schlägt an', () => {
  assert.deepEqual(weak('allow-popups allow-scripts allow-same-origin', CSP), ['allow-scripts', 'allow-same-origin']);
  assert.deepEqual(weak(SANDBOX, "default-src 'none'; img-src data: https:"), ['img-src']);
  assert.deepEqual(weak(SANDBOX, `default-src 'none'; img-src data: ${OWN}; script-src *`), ['script-src']);
  assert.equal(bare(parse('const x = <iframe srcDoc={h} />;', { text: true })).length, 1);
});
