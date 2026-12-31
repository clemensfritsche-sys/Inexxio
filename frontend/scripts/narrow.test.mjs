/**
 * ►►► **Jede Seite trägt am Handy (360–430 px)** – zwei Regeln, die überall gelten (Inhaber
 * 06.12.2026: «Responsive Design auf dem Smartphone – überall sauber»). ◄◄◄
 *
 * Gemessen in Chromium bei 390 px: der Verlauf an Person, Firma und Gesellschaft ragte 49 bis
 * 162 px über den rechten Rand, die Fläche liess sich seitwärts schieben. Die Ursache war keine
 * einzelne Zeile, sondern die Spalte: **eine Rasterspur `1fr` (oder eine ohne Vorlage) ist
 * `minmax(auto, 1fr)`** – sie wird nie schmaler als ihr breitester Inhalt; eine abgekürzte Zeile
 * (`truncate`) tief darin schob so die ganze Seite auseinander. Ebenso eine Kachel mit fester
 * Mindestbreite (`minmax(280px, 1fr)`) in einem schmaleren Behälter.
 *
 * 1. **Jede `fr`-Spur ist `minmax(0, …fr)`** – in `gridTemplateColumns`/`…Rows` und in CSS
 *    (`grid-template-…`). Eine Kachelreihe darf eine Mindestbreite haben, aber nur als
 *    `minmax(min(100%, 240px), 1fr)`: im schmalen Behälter wird die Kachel so breit wie er.
 * 2. **Keine feste Breite ab 200 px ohne Grenze** – `width`/`minWidth`/`flexBasis` (und
 *    Tailwinds `w-[…px]`/`min-w-[…px]` ohne Breakpoint) ab 200 px nur mit `maxWidth` daneben
 *    oder als `min(100%, …)`.
 *
 *     node --test scripts/narrow.test.mjs
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { SRC, files, find, line, parse, ts } from './lib/source.mjs';

const WIDE = 200;
const GRID_PROPS = new Set(['gridTemplateColumns', 'gridTemplateRows', 'gridTemplate', 'gridAutoColumns']);
const WIDTH_PROPS = new Set(['width', 'minWidth', 'flexBasis']);

/** Das Argument-Stück eines Aufrufs ab der Klammer `open`: [Name, erstes Argument]. */
function callAt(text, open) {
  const name = /([a-z-]+)\s*$/i.exec(text.slice(0, open))?.[1] ?? '';
  let depth = 0;
  for (let i = open + 1; i < text.length; i++) {
    const c = text[i];
    if (c === '(') depth++;
    else if (c === ')') { if (depth === 0) return [name, text.slice(open + 1, i).trim()]; depth--; }
    else if (c === ',' && depth === 0) return [name, text.slice(open + 1, i).trim()];
  }
  return [name, ''];
}

/** Die Klammer, die `at` umschliesst (oder -1). */
function enclosing(text, at) {
  let depth = 0;
  for (let i = at - 1; i >= 0; i--) {
    if (text[i] === ')') depth++;
    else if (text[i] === '(') { if (depth === 0) return i; depth--; }
  }
  return -1;
}

const SHRINKS = (low) => low === '0' || /^0(px)?$/.test(low) || /^min\(\s*100%\s*,/.test(low);

/** Regel 1: was an einer Spurvorlage nicht schrumpfen kann. */
export function trackProblems(value) {
  const out = [];
  for (const m of value.matchAll(/(?<![\w.])\d*\.?\d+fr\b/g)) {
    const open = enclosing(value, m.index);
    const [name, low] = open < 0 ? ['', ''] : callAt(value, open);
    const isMax = name === 'minmax' && !value.slice(open + 1, m.index).trim().startsWith(m[0]);
    if (!isMax || !SHRINKS(low)) out.push(`«${m[0]}» ohne minmax(0, …) in «${value}»`);
  }
  for (const m of value.matchAll(/minmax\(/g)) {
    const [, low] = callAt(value, m.index + m[0].length - 1);
    if (/^\d+(\.\d+)?(px|rem|em)$/.test(low) && Number.parseFloat(low) > 0) {
      out.push(`feste Mindestbreite «${low}» – min(100%, ${low}) in «${value}»`);
    }
  }
  return [...new Set(out)];
}

/** Der Text eines Werts (Zeichenkette, Vorlage ohne Einsetzung bleibt aussen vor). */
const textOf = (n) => (ts.isStringLiteral(n) || ts.isNoSubstitutionTemplateLiteral(n) ? n.text : null);
const propName = (p) => (p.name && (ts.isIdentifier(p.name) || ts.isStringLiteral(p.name)) ? p.name.text : '');

/** Regeln 1 und 2 an einem Syntaxbaum. */
export function sourceProblems(sf) {
  const out = [];
  for (const obj of find(sf, ts.isObjectLiteralExpression)) {
    const props = obj.properties.filter(ts.isPropertyAssignment);
    const capped = props.some((p) => propName(p) === 'maxWidth');
    for (const p of props) {
      const name = propName(p);
      const text = textOf(p.initializer);
      if (GRID_PROPS.has(name) && text) {
        out.push(...trackProblems(text).map((t) => `${line(p)}: ${t}`));
      }
      if (WIDTH_PROPS.has(name) && !capped) {
        const px = ts.isNumericLiteral(p.initializer) ? Number(p.initializer.text)
          : text && /^\d+px$/.test(text.trim()) ? Number.parseInt(text, 10) : 0;
        if (px >= WIDE) out.push(`${line(p)}: ${name}: ${px} ohne maxWidth – min(100%, ${px}px)`);
      }
      if (name === 'flex' && text) {
        const fixed = /^0 0 (\d+)px$/.exec(text.trim());
        if (fixed && Number(fixed[1]) >= WIDE) out.push(`${line(p)}: flex: '${text}' – schrumpft nie`);
      }
    }
  }
  for (const n of find(sf, (x) => ts.isStringLiteral(x) || ts.isNoSubstitutionTemplateLiteral(x))) {
    for (const m of n.text.matchAll(/(?:^|\s)((?:min-)?w-\[(\d+)px\])/g)) {
      if (Number(m[2]) >= WIDE) out.push(`${line(n)}: «${m[1]}» ohne Breakpoint`);
    }
  }
  return out;
}

/** Regel 1 in einem Stylesheet (Kommentare zählen nicht). */
export function cssProblems(css) {
  const bare = css.replace(/\/\*[\s\S]*?\*\//g, '');
  const out = [];
  for (const m of bare.matchAll(/grid-template-(?:columns|rows)\s*:\s*([^;}]+)/g)) {
    out.push(...trackProblems(m[1].trim()));
  }
  return out;
}

function stylesheets(dir = SRC) {
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) return stylesheets(p);
    return /\.css$/.test(name) ? [p] : [];
  });
}

const UI = [...files('components'), ...files('app')];

test('jede fr-Spur schrumpft (minmax(0, …)) und keine feste Breite ab 200 px ohne Grenze', () => {
  const bad = UI.flatMap((rel) => sourceProblems(parse(rel)).map((p) => `${rel}:${p}`));
  assert.deepEqual(bad, [], bad.join('\n'));
});

test('Stylesheets: jede fr-Spur schrumpft', () => {
  const bad = stylesheets().flatMap((abs) =>
    cssProblems(readFileSync(abs, 'utf8')).map((p) => `${relative(SRC, abs)}: ${p}`));
  assert.deepEqual(bad, [], bad.join('\n'));
});

/** Regel 3: der Behälter eines Felds – ein Raster ohne Spurvorlage wächst mit seinem Inhalt (ein langer Link im Chip). */
export function frameProblems(css) {
  const bare = css.replace(/\/\*[\s\S]*?\*\//g, '');
  return ['.kt-f', '.kt-body'].filter((name) => {
    const rules = [...bare.matchAll(/([^{}]+)\{([^{}]*)\}/g)].filter((m) => m[1].trim() === name).map((m) => m[2]);
    return !rules.some((body) => /grid-template-columns\s*:\s*minmax\(\s*0\s*,/.test(body));
  });
}

test('Der Behälter eines Felds wird nie breiter als seine Spalte', () => {
  assert.deepEqual(frameProblems(readFileSync(join(SRC, 'app/globals.css'), 'utf8')), []);
  assert.deepEqual(frameProblems('.kt-f { display: grid; } .kt-body { grid-template-columns: minmax(0, 1fr); }'), ['.kt-f']);
});

test('Gegenprobe: die Wächter schlagen bei der Bug-Form an', () => {
  // Die Form des Befunds: `1fr` wächst mit dem Inhalt, eine Kachel mit fester Mindestbreite.
  assert.equal(trackProblems('1fr auto').length, 1);
  assert.equal(trackProblems('repeat(3, 1fr)').length, 1);
  assert.equal(trackProblems('repeat(auto-fit, minmax(280px, 1fr))').length, 2);
  assert.equal(trackProblems('minmax(1fr, 2fr)').length, 2);
  assert.deepEqual(trackProblems('minmax(0, 4fr) minmax(0,8fr)'), []);
  assert.deepEqual(trackProblems('repeat(auto-fit, minmax(min(100%, 240px), 1fr))'), []);
  assert.deepEqual(trackProblems('120px minmax(0,1fr) 48px'), []);
  assert.equal(cssProblems('.a { grid-template-columns: 4fr 8fr; } /* 1fr */').length, 2);
  assert.deepEqual(cssProblems('.a { grid-template-columns: minmax(0, 1fr); }'), []);
  const bug = parse(`const A = () => <div className="w-[320px] md:w-[400px]"
    style={{ display: 'grid', gridTemplateColumns: '1fr auto', minWidth: 240, flex: '0 0 220px' }} />;`, { text: true });
  assert.equal(sourceProblems(bug).length, 4, sourceProblems(bug).join('\n'));
  const ok = parse(`const A = () => <div className="md:w-[400px]"
    style={{ gridTemplateColumns: 'minmax(0, 1fr) auto', width: 320, maxWidth: '80vw', minWidth: 'min(100%, 240px)' }} />;`, { text: true });
  assert.deepEqual(sourceProblems(ok), []);
});
