// Erzeugt die statischen Bild-Dateien der Website: Favicons (PNG), Logo-PNG für JSON-LD und
// die Open-Graph-Bilder (1200 × 630, je Sprache: Startseite, je Bereich und «Über uns», `og` in Base.astro). Einmalig bzw. nach einem Namens- oder
// Logowechsel laufen lassen; die Ergebnisse liegen versioniert in public/.
//
//   node scripts/make-assets.mjs            alles
//   node scripts/make-assets.mjs --icons    nur die Favicons
//   node scripts/make-assets.mjs --og       nur die Vorschaubilder (public/og/)
//   node scripts/make-assets.mjs --mail     nur die Bilder der Mail-Vorlage (frontend/public/mail/)
//
// Braucht Playwright mit Chromium (nicht als Abhängigkeit der Website – der Build braucht
// es nie). Gesucht wird in PLAYWRIGHT_MODULE oder im globalen npm-Verzeichnis; ein eigenes
// Chromium nennt CHROMIUM_PATH.
import { createRequire } from 'node:module';
import { readFileSync, mkdirSync, writeFileSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { execSync } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';
import { site } from '../src/config/site.mjs';
import { inquiry } from '../src/config/inquiry.mjs';
import { tFor } from '../src/i18n/t.mjs';
import { plainIn } from '../src/lib/text.mjs';
import { ogPath } from '../src/lib/seo.mjs';
import { SOURCE, languages } from '../src/config/languages.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '..');
const pub = (p) => resolve(root, 'public', p);

function loadPlaywright() {
  const candidates = [process.env.PLAYWRIGHT_MODULE, execSync('npm root -g').toString().trim()].filter(Boolean);
  for (const base of candidates) {
    try {
      return createRequire(`${base}/`)('playwright');
    } catch { /* nächster Kandidat */ }
  }
  throw new Error('Playwright nicht gefunden – PLAYWRIGHT_MODULE auf das node_modules mit «playwright» setzen.');
}

const fontUrl = pathToFileURL(resolve(root, 'src/assets/fonts/inter-latin-wght-normal.woff2')).href;
const favicon = readFileSync(pub('favicon.svg'), 'utf8');
// Nur am <svg> selbst die Masse weg – nie an Rechteck oder Pfad darin (sonst fällt der Trennstrich
// des Logos mit Unterzeile weg, 07.12.2026).
const bare = (svg) => svg.replace(/<svg\b[^>]*>/, (tag) => tag.replace(/\s(width|height)="[^"]*"/g, '')).replace(/<title>[\s\S]*?<\/title>/, '');
// Vorschaubild: Wortmarke mit Unterzeile (Design System, Inhaber 07.12.2026); Suchmaschinen: die
// Wortmarke allein – Google zeigt das Logo klein, eine Unterzeile wäre dort unlesbar.
/** Das Logo mit Unterzeile bzw. mit «ehemals HS Steiner» in einer Sprache (generator/make_taglines.py). */
const logoFile = (/** @type {string} */ name, /** @type {string} */ lang) =>
  resolve(root, `../docs/design-system/reference/assets/logo/${name}-light${lang === SOURCE ? '' : `-${lang}`}.svg`);
const tagline = (/** @type {string} */ lang) => bare(readFileSync(logoFile('inexxio-horizontal-tagline', lang), 'utf8'));
const wordmark = bare(readFileSync(pub('logo/inexxio-horizontal-light.svg'), 'utf8'));

const base = `
  @font-face { font-family: Inter; src: url('${fontUrl}') format('woff2'); font-weight: 100 900; }
  * { margin: 0; box-sizing: border-box; }
  body { font-family: Inter, sans-serif; -webkit-font-smoothing: antialiased; }
`;

/** ►► **Vorschaubilder ohne Text** (Inhaber 29.12.2026): das Logo und die Titelbilder der Website, von hinten nach vorne
 *  (Bild, links, oben, Breite in px, Klasse). Was zählt, steht ganz im mittleren Quadrat (x 285–915), das manche Apps
 *  allein zeigen; auf der Startseite liegt nur die Zange daneben. Dateinamen: `STAGE_FILES` in lib/seo.mjs. ◄◄ */
const STAGES = {
  default: [['heukran', 383, 186, 780], ['fahrzeug', 107, 249, 610], ['zange', 524, 153, 640]],
  heukrananlagen: [['heukran', 80, 158, 1040]],
  kranservice: [['kranservice', 174, 138, 860, 'fade']],
};

/** Je Bereich ein Bild – der Dateiname ist die Bereichs-ID (`OgImage` in content/types.ts). «Über uns»
 *  zeigt die Übergabe: rechts Heiri und Clemens, freigestellt (Inhaber 13.12.2026); der Titel ist
 *  derselbe wie im Streifen der Mail. */
const ogImages = languages.flatMap(({ code }) => {
  const { brand, areas } = tFor(code, { brand: site.brand, areas: site.areas });
  const eyebrow = plainIn(code, brand.ogEyebrow);
  return [
    ...Object.keys(STAGES).map((name) => ({ name, stage: STAGES[name] })),
    ...areas.map((a) => ({ name: a.id, eyebrow: a.label, title: a.ogTitle })),
    { name: 'uebergabe', eyebrow, title: plainIn(code, tFor(code, inquiry.letter.promo.title)), photo: 'src/assets/photos/uebergabe-heiri-clemens.webp' },
  ].map((og) => ({ ...og, lang: code, file: ogPath(og.name, code) }));
});

const titleImage = (/** @type {string} */ name) => resolve(root, `src/assets/illustrations/${name}-titel.webp`);

/** Die Zange mit Schläuchen und Schatten allein, ohne die Lastwagen-Zeichnung dahinter: die Zeichnung ist überall
 *  durchscheinend (Deckkraft bis 110), die Zange fast überall deckend – Lücken darin schliesst erst wachsen, dann schrumpfen. */
async function grab() {
  const { default: sharp } = await import('sharp');
  const { data, info } = await sharp(titleImage('spezial')).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  const { width, height } = info;
  const LEFT = 1040, GROUND = 925; // links davon und bis zum Boden steht nur Zeichnung, darunter nur der Schatten
  const solid = Buffer.alloc(width * height);
  const armTip = (x, y) => y < 252 || (x < 1421 && y < 318); // die Spitze des Kranarms, sie ist stellenweise deckend
  for (let i = 0; i < solid.length; i += 1) {
    const x = i % width;
    solid[i] = x >= LEFT && !armTip(x, Math.floor(i / width)) && data[i * 4 + 3] > 110 ? 255 : 0;
  }
  // sharp meint mit beiden Wörtern das Dunkle: erode macht die helle Maske grösser, dilate kleiner.
  const raw = { raw: { width, height, channels: 1 } };
  const wide = await sharp(solid, raw).erode(6).toColourspace('b-w').raw().toBuffer();
  const mask = await sharp(wide, raw).dilate(5).toColourspace('b-w').raw().toBuffer();
  for (let i = 0; i < mask.length; i += 1) {
    const shadow = i % width >= LEFT && i / width >= GROUND;
    if (!mask[i] && !shadow) data[i * 4 + 3] = 0;
  }
  return `data:image/png;base64,${(await sharp(data, { raw: { width, height, channels: 4 } }).png().toBuffer()).toString('base64')}`;
}

function stageHtml({ stage, lang }, grabUrl) {
  const img = (src, left, top, width, cls = '') => `<img class="${cls}" src="${src}" alt="" style="left:${left}px;top:${top}px;width:${width}px">`;
  return `<!doctype html><html><head><meta charset="utf-8"><style>${base}
    body { width: 1200px; height: 630px; background: linear-gradient(180deg, #FFFFFF, #F1F2F4); position: relative; overflow: hidden; }
    img { position: absolute; height: auto; }
    .fade { -webkit-mask-image: linear-gradient(180deg, transparent, #000 22%); }
  </style></head><body>
    ${stage.map(([name, ...at]) => img(name === 'zange' ? grabUrl : pathToFileURL(titleImage(name)).href, ...at)).join('')}
    ${img(pathToFileURL(logoFile('inexxio-horizontal-tagline', lang)).href, 348, 54, 504)}
  </body></html>`;
}

function ogHtml({ eyebrow, title, photo, lang }) {
  const figure = photo ? `<img class="fig" src="${pathToFileURL(resolve(root, photo)).href}" alt="">` : '';
  return `<!doctype html><html><head><meta charset="utf-8"><style>${base}
    body { width: 1200px; height: 630px; background: #F5F6F7; color: #0A0A0B; position: relative; overflow: hidden; }
    .pad { position: absolute; inset: 64px 72px; display: flex; flex-direction: column; }
    .eyebrow { font-size: 20px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; color: #C8140F; }
    h1 { margin-top: 28px; font-size: 68px; line-height: 1.04; letter-spacing: -0.03em; font-weight: 700; max-width: 960px; }
    /* Signatur des Design-Systems v3: Punktraster, zum Rand hin ausgeblendet; Haarlinie über dem Fuss. */
    .dots { position: absolute; inset: 0; background-image: radial-gradient(circle at 1px 1px, #D0D2D6 1.5px, transparent 0); background-size: 28px 28px;
      -webkit-mask-image: radial-gradient(ellipse at 85% 30%, #000 0%, transparent 65%); }
    .rail { position: absolute; left: 72px; right: 72px; bottom: 170px; height: 1px; background: #D0D2D6; }
    .foot { position: absolute; left: 72px; right: 72px; bottom: 64px; display: flex; align-items: center; justify-content: space-between; }
    .lock svg { display: block; height: 60px; width: auto; }
    .tel { font-size: 30px; font-weight: 600; font-variant-numeric: tabular-nums; }
    /* Mit Bild: die Figur rechts, unten und seitlich auslaufend wie auf der Website (.fade-out), der Titel schmaler. */
    .fig { position: absolute; right: 40px; top: 24px; height: 520px; width: auto;
      -webkit-mask-image: linear-gradient(180deg, #000 48%, transparent 82%), linear-gradient(90deg, transparent 2%, #000 28%, #000 72%, transparent 98%);
      -webkit-mask-composite: source-in; }
    .fig ~ .pad h1 { max-width: 600px; }
    .fig ~ .rail { right: 460px; }
  </style></head><body>
    <div class="dots"></div>
    ${figure}
    <div class="pad"><p class="eyebrow">${eyebrow}</p><h1>${title}</h1></div>
    <div class="rail"></div>
    <div class="foot">
      <div class="lock">${tagline(lang)}</div>
      <span class="tel">${site.phone.display}</span>
    </div>
  </body></html>`;
}

const iconHtml = (size, pad, bg) => `<!doctype html><html><head><style>${base}
  body { width: ${size}px; height: ${size}px; background: ${bg}; display: grid; place-items: center; }
  svg { width: ${size - 2 * pad}px; height: ${size - 2 * pad}px; }
</style></head><body>${favicon}</body></html>`;

const logoHtml = `<!doctype html><html><head><style>${base}
  body { width: 1200px; height: 600px; background: #FFFFFF; display: grid; place-items: center; }
  svg { width: 1040px; height: auto; }
</style></head><body>${wordmark}</body></html>`;

const { chromium } = loadPlaywright();
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined });
const tmp = mkdtempSync(resolve(tmpdir(), 'ix-assets-'));
async function shot(html, w, h, out, needsFont = false, quality = 80) {
  const page = await browser.newPage({ viewport: { width: w, height: h } });
  // Über eine Datei statt setContent: nur so darf die Seite die lokale Schrift laden.
  const file = resolve(tmp, `${out.replace(/[/.]/g, '_')}.html`);
  writeFileSync(file, html);
  await page.goto(pathToFileURL(file).href, { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);
  const inter = await page.evaluate(() => document.fonts.check('700 40px Inter'));
  if (needsFont && !inter) throw new Error(`Inter wurde für ${out} nicht geladen`);
  mkdirSync(dirname(pub(out)), { recursive: true });
  await page.screenshot({ path: pub(out), omitBackground: false, ...(out.endsWith('.jpg') ? { type: 'jpeg', quality } : {}) });
  await page.close();
  console.log(`  ${out}`);
}

/** ►► **favicon.ico** – 16, 32 und 48 px in einer Datei (je ein PNG im ICO-Rahmen). Ältere
 *  Browser und Crawler fragen ohne Link nach /favicon.ico; fehlt sie, zeigt Google ein altes. ◄◄ */
function ico(pngs) {
  const head = Buffer.alloc(6 + 16 * pngs.length);
  head.writeUInt16LE(0, 0); head.writeUInt16LE(1, 2); head.writeUInt16LE(pngs.length, 4);
  let offset = head.length;
  pngs.forEach(({ size, data }, i) => {
    const e = 6 + 16 * i;
    head.writeUInt8(size % 256, e); head.writeUInt8(size % 256, e + 1);
    head.writeUInt16LE(1, e + 4); head.writeUInt16LE(32, e + 6);
    head.writeUInt32LE(data.length, e + 8); head.writeUInt32LE(offset, e + 12);
    offset += data.length;
  });
  return Buffer.concat([head, ...pngs.map((p) => p.data)]);
}

// ►►► **Die Bilder der Mail-Vorlage** (``backend/app/services/mail_layout.py``). ◄◄◄
// Die grauen Logos der Fusszeile (INEXXIO, «ehemals HS Steiner»), das Zeichen und das Bild neben der Unterschrift
// mit dem Titel in jeder Sprache. ►► **Schrift im Bild, nicht darüber**: Gmail dreht im
// dunklen Modus die Textfarben um, Bilder nicht – weisser Text auf dem Foto würde schwarz; Outlook
// am Computer zeigt kein Hintergrundbild. ◄◄ Darum sind die Logos grau und ohne Grund.
// **Neue Fassung = neuer Name** (Mailprogramme halten ein Bild bis zu 8 Tage): die Logos tragen die
// Prüfsumme im Namen; das Bild der Übergabe die Nummer aus ``inquiry.letter.promo.src`` – erhöhen, wenn es
// sich ändert. Die Namen der Logos danach in ``mail_layout.MARK`` und ``FORMER`` eintragen.
const MAIL = resolve(root, '../frontend/public/mail');
const LOGO_DIR = resolve(root, '../docs/design-system/reference/assets/logo');

// ►► Dreifach und JPEG 90 (Inhaber 07.12.2026: «wirkt unscharf») – Handys zeigen 3 Pixel je Punkt. ◄◄
async function mailShot(html, w, h, type = 'png') {
  const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 3 });
  const file = resolve(tmp, `mail-${w}-${h}-${Math.random().toString(36).slice(2)}.html`);
  writeFileSync(file, html);
  await page.goto(pathToFileURL(file).href, { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);
  const buf = await page.screenshot(type === 'png' ? { omitBackground: true } : { type, quality: 90 });
  await page.close();
  return buf;
}

/** Ein Logo als SVG im Ausschnitt ``viewBox`` – die Breite folgt aus Höhe und Ausschnitt. */
function logoSvg(source, viewBox, h) {
  const [, , vw, vh] = viewBox.split(' ').map(Number);
  const w = Math.round((h * vw) / vh);
  return bare(source)
    .replace(/<svg\b[^>]*>/, (tag) => tag.replace(/\sviewBox="[^"]*"/, '')
      .replace('<svg', `<svg viewBox="${viewBox}" preserveAspectRatio="xMinYMid meet" width="${w}" height="${h}"`));
}

/** Die Logos der Fusszeile (Inhaber 28.12.2026): links INEXXIO, rechts «ehemals» über HS Steiner, je Sprache. Klein und
 *  **einfarbig grau auf durchsichtigem Grund**: Gmail kehrt im dunklen Modus Farben um, Bilder nicht – das mittlere Grau liest
 *  sich auf beidem und braucht kein weisses Schild. Der Name trägt die Prüfsumme (`mail_layout.MARK` · `FORMER`). */
async function mailLogos() {
  const former = readFileSync(logoFile('inexxio-horizontal-tagline-ehemals', SOURCE), 'utf8');
  const tone = '#7C7F84', grey = (/** @type {string} */ svg) => svg.replace(/#[0-9a-f]{6}\b|#[0-9a-f]{3}\b/gi, tone);
  const save = async (/** @type {string} */ name, /** @type {number} */ w, /** @type {number} */ h, /** @type {string} */ inner) => {
    const png = await mailShot(`<!doctype html><html><head><meta charset="utf-8"><style>${base}
      html, body { margin: 0; background: transparent; } main { width: ${w}px; height: ${h}px; display: flex; flex-direction: column;
        justify-content: space-between; } svg { display: block; } small { font-size: 11px; line-height: 11px; color: ${tone}; }
    </style></head><body><main>${inner}</main></body></html>`, w, h);
    const file = `${name}-${createHash('sha256').update(png).digest('hex').slice(0, 8)}.png`;
    writeFileSync(resolve(MAIL, file), png);
    console.log(`  mail/${file}, ${w} × ${h}`);
  };
  await save('fuss-inexxio', 67, 18, grey(logoSvg(wordmark, '0 0 624.06 166.99', 18)));
  for (const { code } of languages) {
    const word = plainIn(code, tFor(code, site.brand.formerly)).replace(/\s*HS Steiner\s*/, '');
    await save(`fuss-ehemals-${code}`, 88, 28, `<small>${word}</small>${grey(logoSvg(former, '329.6 211.6 702.2 80.1', 10))}`);
  }
}

/** Die Schräge als Fläche mit runden Ecken: um r eingezogen, mit runder Kante der Breite 2r nachgezogen.
 *  Dieselbe Form schneidet `backend/app/services/portrait.py` aus dem Foto einer Person. */
const SIGNET = { n: 50, slant: 13.3, r: 3 };
function signetPoints(w = SIGNET.n, h = SIGNET.n) {
  const { n, slant, r } = SIGNET;
  const a = r, b = h - r, right = w - r, s = (slant * h) / n - 0.6 * r;
  return [[a + s, a], [right, a], [right - s, b], [a, b]].map((p) => p.map((v) => v.toFixed(2)).join(',')).join(' ');
}

/** ►►► **Das Zeichen in der Unterschrift des Hauses** (Inhaber 10.12.2026, bewegt seit U98): INEXXIO weiss auf Rot in der
 *  Schräge, so hoch wie die drei Zeilen daneben. **Einmal bewegt, unter einer Sekunde, dann Ruhe:** der lange Strich läuft
 *  oben rechts hinaus und unten links wieder herein; die rote Fläche steht still. GIF, weil es das einzige bewegte Bild ist,
 *  das fast jedes Mailprogramm zeigt; das erste Bild ist das fertige (mehr zeigt das klassische Outlook nicht). Ein GIF
 *  kennt nur ganz oder gar nicht durchsichtig: die Kante ist hart geschnitten und rein rot, dreifach gerechnet – so bleibt
 *  auf keinem Grund ein Saum. Der Name trägt die Prüfsumme (`mail_layout.SIGNET`). ◄◄◄ */
async function mailSignet() {
  const { default: sharp } = await import('sharp');
  const { n, r } = SIGNET, points = signetPoints(), last = 22, way = 125;
  const [still, stroke] = [...readFileSync(resolve(LOGO_DIR, 'inexxio-symbol-on-red.svg'), 'utf8')
    .matchAll(/<path[^>]*\bd="([^"]+)"/g)].map((m) => m[1]);
  const [, move] = readFileSync(resolve(LOGO_DIR, 'inexxio-symbol-on-red.svg'), 'utf8').match(/<g[^>]*transform="([^"]+)"/);
  const frame = (/** @type {number} */ t) => {
    const e = t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2;
    const d = (e < 0.5 ? e * 2 : e * 2 - 2) * way;
    return `<!doctype html><html><head><style>html, body { margin: 0; background: transparent; } svg { display: block; }</style>
      </head><body><svg width="${n}" height="${n}" viewBox="0 0 ${n} ${n}"><clipPath id="c"><polygon points="${points}"/></clipPath>
      <polygon points="${points}" fill="#E51A14" stroke="#E51A14" stroke-width="${2 * r}" stroke-linejoin="round"/>
      <g clip-path="url(#c)"><svg x="7.5" y="7.5" width="35" height="35" viewBox="0 0 100 100" overflow="visible">
      <g transform="${move}" fill="#fff"><path fill-rule="evenodd" d="${still}"/>
      <path transform="translate(${d * 0.65} ${d * -0.76})" d="${stroke}"/></g></svg></g></svg></body></html>`;
  };
  const frames = [], size = n * 3;
  for (let i = 0; i <= last; i++) {
    const { data } = await sharp(await mailShot(frame(i / last), n, n)).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
    for (let j = 0; j < data.length; j += 4) {
      if (data[j + 3] >= 128) data[j + 3] = 255;
      else data.fill(0, j, j + 4);
    }
    frames.push(await sharp(data, { raw: { width: size, height: size, channels: 4 } }).png().toBuffer());
  }
  const gif = await sharp(frames, { join: { animated: true } })
    .gif({ loop: 1, delay: frames.map((_, i) => (i === 0 || i === last ? 500 : 40)), colours: 32, dither: 0, effort: 10 }).toBuffer();
  const hash = createHash('sha256').update(gif).digest('hex').slice(0, 8);
  writeFileSync(resolve(MAIL, `signet-${hash}.gif`), gif);
  console.log(`  mail/signet-${hash}.gif, ${n} × ${n}, ${gif.length} Bytes`);
}

/** Das Bild neben der Unterschrift: das Foto der Übergabe in der Schräge des Zeichens, gleich hoch, in die Länge gezogen;
 *  der Titel steht darin, je Sprache; rechts ein kleines weisses Schild mit Pfeil in derselben Schräge: hier geht es weiter
 *  (Inhaber 28.12.2026). PNG mit Farbtafel: durchsichtiger Grund, klein genug. */
async function mailPromo() {
  const { default: sharp } = await import('sharp');
  const photo = pathToFileURL(resolve(root, 'src/assets/photos/uebergabe-funk.jpg')).href;
  const w = 250, points = signetPoints(w);
  for (const { code } of languages) {
    const title = plainIn(code, tFor(code, inquiry.letter.promo.title));
    const html = `<!doctype html><html><head><meta charset="utf-8"><style>${base}
      html, body { margin: 0; background: transparent; } body { width: ${w}px; height: 50px; position: relative; }
      svg { display: block; } p { position: absolute; left: 24px; top: 0; height: 50px; width: 140px; display: flex; align-items: center;
        color: #FFFFFF; font-size: 13px; line-height: 17px; font-weight: 600; letter-spacing: -0.005em; text-wrap: balance; }
    </style></head><body><svg width="${w}" height="50" viewBox="0 0 ${w} 50"><defs>
      <linearGradient id="g"><stop offset="0" stop-color="#4A4D52" stop-opacity=".95"/><stop offset=".42" stop-color="#2E3034" stop-opacity=".72"/>
        <stop offset=".72" stop-color="#0A0A0B" stop-opacity="0"/></linearGradient>
      <mask id="m"><polygon points="${points}" fill="#fff" stroke="#fff" stroke-width="${2 * SIGNET.r}" stroke-linejoin="round"/></mask></defs>
      <g mask="url(#m)"><image href="${photo}" width="372" height="${(372 * 1610) / 2400}" x="-44" y="-150"/>
      <rect width="${w}" height="50" fill="url(#g)"/>
      <g transform="translate(198 12)"><polygon points="${signetPoints(34, 26)}" fill="#fff" stroke="#fff" stroke-width="${2 * SIGNET.r}"
        stroke-linejoin="round"/><path d="M15 8.5l4.5 4.5l-4.5 4.5" fill="none" stroke="#0A0A0B" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></g>
      </g></svg><p><span>${title}</span></p></body></html>`;
    const out = inquiry.letter.promo.src.replace('{lang}', code);
    const png = await sharp(await mailShot(html, w, 50)).png({ palette: true, quality: 95, effort: 10 }).toBuffer();
    writeFileSync(resolve(MAIL, out.replace(/^\/mail\//, '')), png);
    console.log(`  ${out}, ${w} × 50, ${png.length} Bytes`);
  }
}

async function ogShots() {
  const grabUrl = await grab();
  for (const og of ogImages) await shot(og.stage ? stageHtml(og, grabUrl) : ogHtml(og), 1200, 630, og.file, !og.stage, og.stage ? 92 : 80);
}

if (process.argv.includes('--mail')) {
  await mailLogos();
  await mailSignet();
  await mailPromo();
  await browser.close();
  process.exit(0);
}

if (process.argv.includes('--og')) {
  await ogShots();
  await browser.close();
  process.exit(0);
}

if (!process.argv.includes('--icons')) {
  await ogShots();
  await shot(logoHtml, 1200, 600, 'logo/inexxio-horizontal-light.png');
}
await shot(iconHtml(32, 0, 'transparent'), 32, 32, 'favicon-32.png');
await shot(iconHtml(180, 30, '#FFFFFF'), 180, 180, 'apple-touch-icon.png');
// Google zeigt in den Treffern ein Icon von mindestens 48 px (ein Vielfaches von 48) – rund
// zugeschnitten, darum mit weissem Grund und Rand wie das Apple-Icon. Dazu favicon.ico. Dasselbe
// für die Testumgebung aus ihrem Zeichen (dev-icons/, der Deploy kopiert es nur auf Staging).
async function forGoogle(svg, dir, pad192, bg192) {
  const html = (size, pad, bg) => iconHtml(size, pad, bg).replace(favicon, svg);
  const at = (f) => (dir ? `../${dir}/${f}` : f);
  await shot(html(192, pad192, bg192), 192, 192, at('favicon-192.png'));
  const sizes = [16, 32, 48];
  for (const s of sizes) await shot(html(s, 0, 'transparent'), s, s, at(`ico-${s}.png`));
  writeFileSync(pub(at('favicon.ico')), ico(sizes.map((size) => ({ size, data: readFileSync(pub(at(`ico-${size}.png`))) }))));
  for (const s of sizes) rmSync(pub(at(`ico-${s}.png`)));
  console.log(`  ${at('favicon.ico')} (16, 32, 48)`);
}
await forGoogle(favicon, '', 28, '#FFFFFF');
await forGoogle(readFileSync(resolve(root, 'dev-icons/favicon.svg'), 'utf8'), 'dev-icons', 0, 'transparent');
await browser.close();
