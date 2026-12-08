// ►►► Die Breiten der Schrift Inter, wie der Browser sie zeichnet – einmal gemessen, damit der
// Server Zeilen und Seiten eines Papiers genau rechnen kann (services/a4.py, «Seiten wie auf
// Papier»). ◄◄◄ Neu messen, wenn die Schrift wechselt:
//   node backend/scripts/inter_widths.mjs <papier.html>   (ein Papier aus a4.written – es trägt die Schrift)
// Ausgabe: backend/app/assets/fonts/inter-widths.json – je Gewicht die Breite in em je Zeichen.
import { createRequire } from 'node:module';
import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE ? path.join(process.env.PLAYWRIGHT_MODULE, 'playwright') : 'playwright');
const paper = process.argv[2];
if (!paper) throw new Error('Pfad zu einem Papier (HTML aus a4.written) fehlt');
const out = path.join(path.dirname(fileURLToPath(import.meta.url)), '../app/assets/fonts/inter-widths.json');

const chars = [];
for (let c = 32; c < 127; c++) chars.push(String.fromCharCode(c));
for (let c = 160; c < 256; c++) chars.push(String.fromCharCode(c));
chars.push(...'–—‘’‚“”„«»‹›…·•€−≤≥×÷±°²³½¼¾‰™®©№→←↑↓✓≈∅∞µ'.split(''));

const browser = await chromium.launch();
const page = await browser.newPage();
await page.goto('file://' + path.resolve(paper));
// Die Schrift lädt erst, wenn sie gebraucht wird – beide Gewichte ausdrücklich, sonst misst man
// die Ersatzschrift.
const loaded = await page.evaluate(async () => (await Promise.all(
  ['400 16px Inter', '600 16px Inter'].map((f) => document.fonts.load(f)))).every((x) => x.length > 0));
if (!loaded) throw new Error('Inter nicht geladen – misst sonst die Ersatzschrift');
const widths = await page.evaluate((list) => {
  const box = document.createElement('div');
  box.style.cssText = 'position:absolute;left:0;top:0;white-space:pre;font-family:Inter;font-size:1000px';
  document.body.appendChild(box);
  const of = (weight) => Object.fromEntries(list.map((ch) => {
    box.style.fontWeight = String(weight);
    box.textContent = ch.repeat(10);
    return [ch, Math.round(box.getBoundingClientRect().width / 10) / 1000];
  }));
  return { 400: of(400), 600: of(600) };
}, chars);
await browser.close();
writeFileSync(out, JSON.stringify(widths) + '\n');
console.log(`${chars.length} Zeichen → ${out}`);
