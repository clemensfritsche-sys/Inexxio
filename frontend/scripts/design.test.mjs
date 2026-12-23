/**
 * ►►► **Was das Design-System still verschluckt, fällt hier auf.** ◄◄◄
 *
 * Eine unbekannte CSS-Variable, eine Klasse ohne Stil, ein Farbwert der Alt-Palette – nichts
 * davon bricht den Build; es sieht nur *fast* richtig aus. Früher als Textsuche in
 * `backend/tests/test_source_ui.py`. Je Regel ein Wächter, je Wächter die Gegenprobe:
 *
 * 1. **Jede `var(--x)` ohne Rückfall ist definiert** – im Token-Blatt, in `globals.css`, als
 *    Angabe am Element oder im Stylesheet des gemeinsamen Kopfs (`--site-header-h`). Gefunden:
 *    `var(--ok)`/`var(--warn)` färbten nichts, eine Box verlor ihren Rahmen (#1032).
 * 2. **Jede `ix-`-Klasse im Markup hat einen Stil** (Frontend oder Website) – die Rückkehrseite
 *    der Anmeldung trug `.ix-login-bg` und sah darum nicht aus wie der Dialog.
 * 3. **Die Alt-Palette ist weg, auch als Hex** (Tailwinds slate/gray/amber/green/red/sky), das
 *    Markenrot steht nur als Token, die Warnfarbe nie als Rohtoken (F-20/F-50/F-51). Die
 *    Gebietskarte trägt bewusst eine eigene kategoriale Palette.
 * 4. **Ein Zustand ist Punkt + Wort über `fields.StatusDot`** – kein selbst gebauter Punkt.
 * 5. **Das Mikro-Label steht einmal** (Klasse `.ix-micro`) – keine Versalien daneben (F-43).
 * 6. **Ein Dialog hat einen Namen, ein Reiter sagt, ob er gewählt ist** (Bildschirmleser).
 * 7. **Jedes Token wird gelesen** – im Frontend (`var()`, Tailwind), von der Website
 *    (`website/scripts/tokens.mjs`) oder von einem anderen Token. Ein Token, das niemand liest, ist
 *    die Form, in der das Design System veraltet (November 2026: 127 von 230).
 * 8. **EIN Eckradius** (`--r`, Inhaber 23.12.2026) – in Frontend und Website kein fester Radius über 4 px,
 *    keine Pille (999 bzw. 50% an einem Element, dessen Breite nur aus Innenabstand kommt), kein altes
 *    Token `--r-sm|md|lg|xl`. Kreise bleiben: sie nennen ihre Breite (oder `minWidth`).
 *
 *     node --test scripts/design.test.mjs
 */

import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative, resolve } from 'node:path';
import test from 'node:test';
import assert from 'node:assert/strict';
import { SRC, files, find, jsx, line, parse, read, stripComments, ts } from './lib/source.mjs';

const ROOT = resolve(SRC, '../..');

/** Alle Dateien mit einer Endung unter einem Verzeichnis (absolut). */
function under(dir, ...ext) {
  const walk = (abs) => readdirSync(abs).flatMap((name) => {
    const p = join(abs, name);
    if (statSync(p).isDirectory()) return walk(p);
    return ext.some((e) => name.endsWith(e)) ? [p] : [];
  });
  return walk(dir);
}

const CSS = under(SRC, '.css');
const code = (rel) => stripComments(read(rel));

// ─── 1. CSS-Variablen ────────────────────────────────────────────────────────

/** Benutzt ohne Rückfall · definiert (Deklaration `--x:` oder Name als Text `'--x'`). */
function variables(text) {
  return {
    used: [...text.matchAll(/var\((--[a-z0-9-]+)\s*\)/g)].map((m) => m[1]),
    defined: [...text.matchAll(/(--[a-z0-9-]+)\s*:/g), ...text.matchAll(/['"](--[a-z0-9-]+)['"]/g)].map((m) => m[1]),
  };
}

test('jede CSS-Variable ohne Rückfall ist irgendwo definiert', () => {
  const sources = [...CSS.map((p) => readFileSync(p, 'utf8')), ...files().map(code),
    readFileSync(resolve(ROOT, 'website/scripts/export-shell.mjs'), 'utf8')];
  const defined = new Set(sources.flatMap((t) => variables(t).defined));
  const where = [...CSS.map((p) => [relative(SRC, p), readFileSync(p, 'utf8')]), ...files().map((r) => [r, code(r)])];
  const bad = where.flatMap(([rel, t]) => variables(t).used.filter((v) => !defined.has(v)).map((v) => `${rel}: ${v}`));
  assert.ok(defined.has('--fg-1') && defined.size > 50, 'Die Tokens nicht gelesen – der Wächter wäre blind.');
  assert.deepEqual([...new Set(bad)], [], `Benutzt, aber nirgends definiert – erzeugt still nichts:\n${bad.join('\n')}`);
});

// ─── 2. ix-Klassen ───────────────────────────────────────────────────────────

/** Die `ix-`-Klassen in `className` (Text, Vorlage, Ausdruck) – ohne `ix-shell` (Website-Build). */
function ixClasses(sf) {
  const out = new Set();
  for (const attr of find(sf, (n) => ts.isJsxAttribute(n) && n.name.getText() === 'className' && n.initializer)) {
    const texts = find(attr, (n) => ts.isStringLiteral(n) || ts.isNoSubstitutionTemplateLiteral(n)
      || ts.isTemplateHead(n) || ts.isTemplateMiddle(n) || ts.isTemplateTail(n));
    if (ts.isStringLiteral(attr.initializer)) texts.push(attr.initializer);
    for (const t of texts) for (const m of t.text.matchAll(/(?<![\w-])(ix-[\w-]*\w)/g)) out.add(m[1]);
  }
  out.delete('ix-shell');
  return out;
}

test('jede ix-Klasse im Markup hat einen Stil', () => {
  const styles = [...CSS, ...under(resolve(ROOT, 'website/src'), '.css', '.astro')]
    .map((p) => readFileSync(p, 'utf8')).join('\n');
  const styled = (c) => new RegExp(`\\.${c.replace(/[-]/g, '\\-')}(?![\\w-])`).test(styles);
  const bad = files().filter((r) => r.endsWith('.tsx'))
    .flatMap((rel) => [...ixClasses(parse(rel))].filter((c) => !styled(c)).map((c) => `${rel}: ${c}`));
  assert.deepEqual(bad, [], `Klassen ohne Stil – sie erzeugen still nichts:\n${bad.join('\n')}`);
});

// ─── 3. Alt-Palette ──────────────────────────────────────────────────────────

const OLD_HEX = new RegExp('#(0F172A|1E293B|334155|475569|64748B|94A3B8|CBD5E1|E2E8F0|F1F5F9|F8FAFC|'
  + '111827|1F2937|374151|4B5563|6B7280|9CA3AF|D1D5DB|E5E7EB|F3F4F6|F9FAFB|'
  + 'F59E0B|D97706|B45309|FFFBEB|16A34A|15803D|F0FDF4|BBF7D0|DC2626|FEF2F2|FCA5A5|'
  + '0284C7|F0F9FF|BAE6FD|2563EB|E51A14)\\b|--ix-red\\b|var\\(--color-warning', 'i');
/** Die Gebietskarte malt Gesellschaften, keine Zustände; das Token-Blatt ist die Quelle. */
const OWN_PALETTE = new Set(['components/erp/territory-map.tsx']);

function oldColours(text) {
  return [...text.matchAll(new RegExp(OLD_HEX.source, 'gi'))].map((m) => m[0]);
}

test('die Alt-Palette ist weg – auch als Hex, das Rot nur als Token', () => {
  const css = CSS.map((p) => relative(SRC, p)).filter((r) => !r.startsWith('styles/design-system/'))
    .map((r) => [r, read(r)]);
  const bad = [...files().filter((r) => !OWN_PALETTE.has(r)).map((r) => [r, code(r)]), ...css]
    .flatMap(([rel, t]) => oldColours(t).map((c) => `${rel}: ${c}`));
  assert.deepEqual(bad, [], `Farbe über die Tokens (colors_and_type.css):\n${bad.join('\n')}`);
});

// ─── 4. Zustandspunkt · 5. Mikro-Label ───────────────────────────────────────

/** Punkte, die kein Zustand sind – mit Grund. */
const NOT_A_STATE = new Map([
  ['components/erp/territory-map.tsx', 'die Farbe einer Gesellschaft auf der Karte'],
  ['components/erp/time/time-calendar.tsx', 'eine Markierung in der Ecke eines Kalendertags'],
  ['components/erp/fields.tsx', 'StatusDot selbst'],
  ['components/erp/controls.tsx', 'die Empfehlung am Schieber (IconSwitch.mark)'],
]);

const prop = (obj, name) => obj.properties.find((p) => ts.isPropertyAssignment(p) && p.name.getText() === name)?.initializer;
const small = (e) => e && ts.isNumericLiteral(e) && Number(e.text) >= 5 && Number(e.text) <= 8;

/** Ein Stil 5–8 px im Quadrat, rund oder gefüllt – ein selbst gebauter Punkt. */
function handDots(sf) {
  return find(sf, (n) => ts.isObjectLiteralExpression(n) && small(prop(n, 'width')) && small(prop(n, 'height'))
    && (prop(n, 'background') || prop(n, 'backgroundColor') || /rounded-full/.test(n.parent?.parent?.parent?.getText() ?? '')
      || (ts.isNumericLiteral(prop(n, 'borderRadius') ?? n) && Number(prop(n, 'borderRadius').text) >= 999)))
    .map((n) => `${line(n)}: ${n.getText().slice(0, 50)}`);
}

test('ein Zustandspunkt ist fields.StatusDot – kein Eigenbau', () => {
  const stale = [...NOT_A_STATE.keys()].filter((r) => !files().includes(r));
  assert.deepEqual(stale, [], 'Ausnahmen ohne Datei – bitte streichen');
  const bad = files().filter((r) => r.endsWith('.tsx') && !NOT_A_STATE.has(r))
    .flatMap((rel) => handDots(parse(rel)).map((f) => `${rel}:${f}`));
  assert.deepEqual(bad, [], `Status = Punkt + Wort über StatusDot:\n${bad.join('\n')}`);
});

/** Wo Versalien bewusst stehen: das Mikro-Label selbst, der Abschnittskopf, das Zahlungsformular des Dienstes. */
const UPPERCASE_HOME = new Set(['components/erp/fields.tsx', 'components/erp/detail-frame.tsx',
  'components/erp/module-ui.tsx', 'components/erp/pay-online.tsx']);

function uppercase(sf) {
  return find(sf, (n) => ts.isPropertyAssignment(n) && n.name.getText() === 'textTransform'
    && ts.isStringLiteral(n.initializer) && n.initializer.text === 'uppercase').map((n) => `${line(n)}`);
}

test('das Mikro-Label steht einmal – keine Versalien daneben', () => {
  const bad = files().filter((r) => !UPPERCASE_HOME.has(r))
    .flatMap((rel) => uppercase(parse(rel)).map((f) => `${rel}:${f}`));
  assert.deepEqual(bad, [], `Beschriftung über die Klasse .ix-micro / Label:\n${bad.join('\n')}`);
});

// ─── 6. Bildschirmleser ──────────────────────────────────────────────────────

const attrOf = (el, name) => el.attributes.properties.find((a) => ts.isJsxAttribute(a) && a.name.getText() === name);
const roleIs = (el, role) => attrOf(el, 'role')?.initializer?.text === role;

function unnamed(sf) {
  return jsx(sf).filter((el) => (roleIs(el, 'dialog') && !attrOf(el, 'aria-label') && !attrOf(el, 'aria-labelledby'))
    || (roleIs(el, 'tab') && !attrOf(el, 'aria-selected'))).map((el) => `${line(el)}: role=${attrOf(el, 'role').initializer.text}`);
}

test('ein Dialog hat einen Namen, ein Reiter sagt, ob er gewählt ist', () => {
  const bad = files().filter((r) => r.endsWith('.tsx')).flatMap((rel) => unnamed(parse(rel)).map((f) => `${rel}:${f}`));
  assert.deepEqual(bad, [], `aria-label/aria-labelledby am Dialog, aria-selected am Reiter:\n${bad.join('\n')}`);
});

// ─── 7. Jedes Token wird gelesen ─────────────────────────────────────────────

const TOKENS = 'styles/design-system/colors_and_type.css';

/** Tokens aus dem `:root`-Block, die niemand liest (`readers` = alle Texte, die lesen dürfen). */
function unread(sheet, readers) {
  const root = sheet.match(/:root\s*\{([\s\S]*?)\n\}/)?.[1] ?? '';
  const defined = [...root.matchAll(/(--[\w-]+)\s*:/g)].map((m) => m[1]);
  const read = new Set([...readers, root].flatMap((t) => [...t.matchAll(/var\((--[\w-]+)/g), ...t.matchAll(/'(--[\w-]+)':/g)].map((m) => m[1])));
  return defined.filter((v) => !read.has(v));
}

test('jedes Token wird gelesen', () => {
  const sheet = readFileSync(resolve(SRC, TOKENS), 'utf8');
  const readers = [...CSS.filter((p) => !p.endsWith('colors_and_type.css')).map((p) => readFileSync(p, 'utf8')),
    ...files().map(code), readFileSync(resolve(ROOT, 'frontend/tailwind.config.js'), 'utf8'),
    readFileSync(resolve(ROOT, 'website/scripts/tokens.mjs'), 'utf8')];
  assert.ok(sheet.includes('--fg-1:'), 'Das Token-Blatt nicht gelesen – der Wächter wäre blind.');
  assert.deepEqual(unread(sheet, readers), [], `Tokens, die niemand liest – löschen:\n${unread(sheet, readers).join('\n')}`);
});

// ─── 8. EIN Radius ───────────────────────────────────────────────────────────

const RADIUS_MAX = 4;
const isRound = (value) => /(^|[^\d.])(999(px)?|50%)(?![\d.%])/.test(value);

/** Ist dieser Wert ein erlaubter Radius? `--r`, höchstens 4 px, rund (999, 50%) – sonst nicht. */
function radiusOk(value) {
  const plain = value.replace(/var\(--[\w-]+(\s*,\s*)?/g, ' ');
  return [...plain.matchAll(/(\d*\.?\d+)(px|%|[a-z]+)?/gi)].every(([, n, unit]) => {
    if (Number(n) === 0) return true;
    if (unit === '%') return Number(n) === 50;
    if (unit && unit !== 'px') return false;
    return Number(n) <= RADIUS_MAX || Number(n) === 999;
  });
}

/** Rund, aber die Breite kommt aus dem Innenabstand – das ist eine Pille, kein Kreis. */
const pill = (value, padded, sized) => isRound(value) && padded && !sized;

/** Radien in CSS-Schreibweise: Stylesheets, Astro und `cssText`/`style=""` in Zeichenketten. */
function cssRadii(text) {
  const bad = [];
  for (const [body] of text.matchAll(/[^{}]+/g)) {
    for (const m of body.matchAll(/(?<![\w-])border-(?:[a-z]+-[a-z]+-)?radius\s*:\s*([^;}"'`\n]+)/g)) {
      const value = m[1].trim();
      const padding = body.match(/(?<![\w-])padding(?:-inline|-left)?\s*:\s*([^;}"'\n]+)/)?.[1] ?? '';
      const sized = /(?<![\w-])(min-)?width\s*:/.test(body);
      if (!radiusOk(value) || pill(value, /[1-9]/.test(padding), sized)) bad.push(m[0].trim());
    }
  }
  return bad;
}

/** Radien als Stil-Objekt (`borderRadius: …`, auch hinter einer Bedingung) – auf dem Syntaxbaum. */
function styleRadii(sf) {
  const isRadius = (n) => ts.isPropertyAssignment(n) && /^border\w*Radius$/.test(n.name.getText().replace(/['"]/g, ''));
  return find(sf, isRadius).filter((n) => {
    const init = n.initializer;
    const values = [init, ...find(init, () => true)]
      .filter((x) => ts.isNumericLiteral(x) || ts.isStringLiteralLike(x)
        || ts.isTemplateHead(x) || ts.isTemplateMiddleOrTemplateTail(x)).map((x) => x.text);
    const names = new Map(n.parent.properties.filter((p) => p.name).map((p) => [p.name.getText(), p]));
    const padding = names.get('padding')?.getText().replace(/^padding\s*:/, '') ?? '';
    const sized = names.has('width') || names.has('minWidth');
    return values.some((v) => !radiusOk(v) || pill(v, /[1-9]/.test(padding), sized));
  }).map((n) => `${line(n)}: ${n.getText()}`);
}

/** Alte Tokens und Tailwinds eigene Stufen über 4 px (`rounded-ds` ist die eine Klasse). */
const oldRadii = (text) => text.match(/--r-(sm|md|lg|xl)\b|(?<![\w-])rounded(-[trblse]{1,2})?-(md|lg|[2-4]?xl|\[[^\]]*\])(?![\w-])/g) ?? [];

test('EIN Radius: nichts über 4 px, keine Pille, kein altes Token', () => {
  const site = resolve(ROOT, 'website/src');
  const sheets = [...under(SRC, '.css', '.ts', '.tsx'), ...under(site, '.css', '.astro', '.ts', '.mjs')];
  assert.ok(sheets.length > 200, 'Die Quellen nicht gelesen – der Wächter wäre blind.');
  const text = sheets.flatMap((p) => {
    const body = stripComments(readFileSync(p, 'utf8'));
    return [...cssRadii(body), ...oldRadii(body)].map((f) => `${relative(ROOT, p)}: ${f}`);
  });
  const objects = files().flatMap((rel) => styleRadii(parse(rel)).map((f) => `frontend/src/${rel}:${f}`));
  const bad = [...text, ...objects];
  assert.deepEqual(bad, [], `Der eine Radius ist var(--r) (Tailwind rounded-ds):\n${bad.join('\n')}`);
});

test('die Wächter erkennen ihre Bug-Form', () => {
  assert.deepEqual(unread(':root {\n  --a:#fff; --b:var(--c); --c:1px;\n}', ['x { color: var(--b); }']), ['--a']);
  assert.deepEqual(unread(':root {\n  --a:#fff;\n}', ["const MAP = { '--a': '--white' };"]), []);
  const sample = (t) => parse(t, { text: true });
  assert.deepEqual(variables("a { color: var(--warn); } b { --ok: 1; }"), { used: ['--warn'], defined: ['--ok'] });
  assert.deepEqual(variables('a { color: var(--warn, red); }').used, []);
  assert.deepEqual([...ixClasses(sample('const a = <div className="ix-login-bg x" />;'))], ['ix-login-bg']);
  assert.deepEqual([...ixClasses(sample('const a = <div className={`ix-row ${on ? "ix-on" : ""}`} />;'))].sort(), ['ix-on', 'ix-row']);
  assert.deepEqual(oldColours("const c = '#64748b'; const r = 'var(--ix-red)';"), ['#64748b', '--ix-red']);
  assert.deepEqual(oldColours("const c = 'var(--inexxio)';"), []);
  assert.equal(handDots(sample("const a = <span style={{ width: 7, height: 7, borderRadius: 999 }} />;")).length, 1);
  assert.equal(handDots(sample("const a = <span style={{ width: 6, height: 6, background: c }} />;")).length, 1);
  assert.equal(handDots(sample("const a = <span style={{ width: 16, height: 16, borderRadius: 999 }} />;")).length, 0);
  assert.deepEqual(cssRadii('.a { border-radius: 8px; } .b { border-radius: 14px 14px 4px 14px; } .c { border-top-left-radius: 1rem }').length, 3);
  assert.deepEqual(cssRadii('.a { padding: 4px 10px; border-radius: 999px; }').length, 1);
  assert.deepEqual(cssRadii('.a { padding: 0 5px; min-width: 20px; border-radius: 999px; } .b { width: 9px; border-radius: 50%; }'
    + ' .c { border-radius: var(--r) var(--r) 0 0; } .d { border-radius: calc(var(--r) - 2px); } .e { border-radius: 2px; }'), []);
  const radii = (t) => styleRadii(sample(`const a = ${t};`)).length;
  assert.equal(radii('{ borderRadius: 6 }'), 1);
  assert.equal(radii("{ borderRadius: ours ? '12px 12px 4px 12px' : 'var(--r)' }"), 1);
  assert.equal(radii("{ padding: '0 10px', borderRadius: 999 }"), 1);
  assert.equal(radii("{ width: 32, height: 32, borderRadius: 999 }"), 0);
  assert.equal(radii("{ padding: '0 10px', borderRadius: 'var(--r)' }"), 0);
  assert.deepEqual(oldRadii('a { border-radius: var(--r-md) } <i className="rounded-lg rounded-ds rounded-full rounded-[12px]" />'),
    ['--r-md', 'rounded-lg', 'rounded-[12px]']);
  assert.equal(uppercase(sample("const s = { textTransform: 'uppercase' };")).length, 1);
  assert.equal(unnamed(sample('const a = <div role="dialog" aria-modal="true" />;')).length, 1);
  assert.equal(unnamed(sample('const a = <button role="tab" />;')).length, 1);
  assert.equal(unnamed(sample('const a = <div role="dialog" aria-label="Scannen" />;')).length, 0);
});

/** Was `overscroll-behavior` trägt – je Regel ihre Auswahl. */
const overscroll = (css) => [...css.replace(/\/\*[\s\S]*?\*\//g, '').matchAll(/([^{}]+)\{[^{}]*overscroll-behavior:[^{}]*\}/g)].map((m) => m[1].trim());

test('inneres Scrollen im ERP geht nie ans Fenster weiter (B7) – und nur echte Scrollflächen halten es fest (U57)', () => {
  const css = readFileSync(new URL('../src/app/globals.css', import.meta.url), 'utf8');
  const rules = overscroll(css);
  for (const surface of ['.erp-scroll', '[data-record-pane]', '[role="dialog"]']) {
    assert.ok(rules.some((r) => r.split(',').some((x) => x.trim() === surface)), `${surface} hält das Scrollen`);
  }
  // Auf jedem Element fing es auch gekürzte Kästen (`overflow: hidden`): darüber liess sich nicht mehr wischen.
  assert.deepEqual(rules.filter((r) => /\*/.test(r)), []);
  assert.deepEqual(overscroll('.erp-area, .erp-area * { overscroll-behavior: contain; }').filter((r) => /\*/.test(r)).length, 1);
  // Die Fläche der Liste und die des Schreibens heissen so.
  for (const f of ['feed-panel.tsx', 'communication/compose-frame.tsx', 'capture/capture-sheet.tsx']) {
    assert.match(readFileSync(new URL(`../src/components/erp/${f}`, import.meta.url), 'utf8'), /erp-scroll/, f);
  }
});

/** Glas, das der Build still wegwirft: steht `-webkit-` NACH der Norm, behält er nur die Safari-Form (23.12.2026). */
const lostGlass = (css) => css.match(/(?<!-webkit-)backdrop-filter:[^;]+;\s*-webkit-backdrop-filter/g) ?? [];

test('Glas gilt in jedem Browser: -webkit-backdrop-filter steht vor backdrop-filter', () => {
  const css = readFileSync(new URL('../src/app/globals.css', import.meta.url), 'utf8');
  assert.deepEqual(lostGlass(css), []);
  assert.equal(lostGlass('.a { backdrop-filter: blur(1px); -webkit-backdrop-filter: blur(1px); }').length, 1);
  assert.equal(lostGlass('.a { -webkit-backdrop-filter: blur(1px); backdrop-filter: blur(1px); }').length, 0);
});
