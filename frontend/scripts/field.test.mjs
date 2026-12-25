/**
 * ►►► **Ein Feld hat EINE Form** (Inhaber 06.12.2026, Design-System §7). ◄◄◄
 *
 * Gefunden, weil dasselbe Feld an drei Stellen dreimal anders aussah: im Konto grau und gross, im
 * ERP klein mit Rahmen und einer Beschriftung in Versalien daneben, im Beleg mit einem `*` hinter
 * dem Wort. Das eine Feld ist
 * `components/form/field.tsx` (`Field` · `SelectField` · `DayField`, für anderes `FieldFrame`):
 * Beschriftung mit dem Feld verbunden, «| fehlt», solange ein Pflichtwert leer ist.
 *
 * 1. **Keine Beschriftung neben einem losen Feld** – ein `Input`/`Select`/`TextArea`
 *    (oder ein rohes Element) mit einer Beschriftung daneben (`<label>`, `<Label>`, `kt-f-label`,
 *    `MICRO_LABEL`; nicht `sr-only`) oder in einem `<label>`, das es umschliesst, ist ein Feld vorbei am
 *    Baustein. Ein loses Feld ist eine Zelle einer Zeile und trägt `aria-label`. Kästchen
 *    (`type="checkbox"`) stehen in ihrem `<label>`, wie es sich gehört.
 *    Ebenso ein Referenzfeld (`ObjectSelect`, `SearchSelect`): es trägt sein `label` selbst.
 * 2. **Kein `*` in einer Beschriftung** – Pflicht sagt «| fehlt», nicht ein Stern.
 * 3. **«Leise gefüllt, deutlich leer»** (U60) – die Linie ist eine Regel an EINER Stelle (`.kt-input`): was leer ist, sagt
 *    `useField` (`data-empty`); die kräftige Linie hält 3:1 gegen jeden hellen Grund, auf dem ein Feld steht; kein
 *    Aufrufer setzt einem Feld Rahmen oder Fläche von Hand.
 * 4. **Weiss heisst «hier fehlt oder geschieht etwas»** (U98) – nur in der Kachel eines Datensatzes und nur gefüllt trägt ein
 *    Feld ihr Grau; leer, abgewiesen, unter der Maus und beim Tippen ist es weiss. Bug-Form: leere Felder grau – sie sahen
 *    gesperrt aus, und am Handy gibt es keine Maus.
 *
 *     node --test scripts/field.test.mjs
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { files, find, line, load, parse, read, ts } from './lib/source.mjs';

/** Der Baustein selbst – dort steht die eine Beschriftung neben ihrem Element. */
const HOME = 'components/form/field.tsx';
const FIELDS = new Set(['Input', 'Select', 'TextArea', 'input', 'select', 'textarea']);
const PICKS = new Set(['ObjectSelect', 'SearchSelect']);
const LABELS = new Set(['label', 'Label', 'MicroLabel']);

const tagOf = (el) => {
  const open = ts.isJsxElement(el) ? el.openingElement : ts.isJsxSelfClosingElement(el) ? el : null;
  return open ? { name: open.tagName.getText(), attrs: open.attributes } : null;
};

const attr = (attrs, name) => attrs.properties.find((p) => ts.isJsxAttribute(p) && p.name.getText() === name);

/** Ein Kästchen oder Knopf hat sein Wort im `<label>` – das ist kein Feld mit Beschriftung. */
function isBox(attrs) {
  const type = attr(attrs, 'type')?.initializer;
  return !!type && ts.isStringLiteral(type) && ['checkbox', 'radio', 'file', 'hidden'].includes(type.text);
}

function isField(el) {
  const t = tagOf(el);
  return !!t && (PICKS.has(t.name) ? !attr(t.attrs, 'label') : FIELDS.has(t.name) && !isBox(t.attrs));
}

/** Sieht dieses Element aus wie eine Beschriftung? */
function isLabel(el) {
  const t = tagOf(el);
  if (!t) return false;
  const cls = attr(t.attrs, 'className')?.initializer;
  // Nur für den Vorleser (`sr-only`) – ein Feld ohne sichtbares Wort (Anmelden, Nachricht).
  if (cls && ts.isStringLiteral(cls) && /\bsr-only\b/.test(cls.text)) return false;
  if (LABELS.has(t.name)) return true;
  if (cls && ts.isStringLiteral(cls) && /\bkt-f-label\b/.test(cls.text)) return true;
  const style = attr(t.attrs, 'style')?.initializer;
  return !!style && /\bMICRO_LABEL\b/.test(style.getText());
}

/** Regel 1: ein loses Feld mit einer Beschriftung daneben – oder in einem `<label>`. */
export function labelProblems(sf) {
  const out = [];
  for (const parent of find(sf, (n) => ts.isJsxElement(n) || ts.isJsxFragment(n))) {
    const kids = parent.children.filter((c) => ts.isJsxElement(c) || ts.isJsxSelfClosingElement(c));
    const field = kids.find(isField);
    if (field && kids.some(isLabel)) out.push(`${line(field)}: Feld mit eigener Beschriftung daneben`);
    if (ts.isJsxElement(parent) && tagOf(parent).name === 'label') {
      const inside = find(parent, (n) => (ts.isJsxElement(n) || ts.isJsxSelfClosingElement(n)) && isField(n));
      if (inside.length) out.push(`${line(inside[0])}: Feld in einem <label> mit eigenem Wort`);
    }
  }
  return out;
}

/** Regel 2: ein `*` im Wort einer Beschriftung (`label="…"` oder Text in `<label>`/`<Label>`). */
export function starProblems(sf) {
  const star = (s) => /\*/.test(s);
  const attrs = find(sf, (n) => ts.isJsxAttribute(n) && n.name.getText() === 'label' && n.initializer
    && ts.isStringLiteral(n.initializer) && star(n.initializer.text));
  const texts = find(sf, (n) => ts.isJsxText(n) && star(n.text) && ts.isJsxElement(n.parent)
    && LABELS.has(n.parent.openingElement.tagName.getText()));
  return [...attrs, ...texts].map((n) => `${line(n)}: «*» in einer Beschriftung`);
}

const sources = [...files('components'), ...files('app')].filter((rel) => rel !== HOME && rel.endsWith('.tsx'));

test('kein Feld mit eigener Beschriftung vorbei am Baustein (`form/field`)', () => {
  const bad = sources.flatMap((rel) => labelProblems(parse(rel)).map((p) => `${rel}:${p}`));
  assert.deepEqual(bad, [], bad.join('\n'));
});

test('kein «*» in einer Beschriftung – Pflicht sagt «| fehlt»', () => {
  const bad = sources.flatMap((rel) => starProblems(parse(rel)).map((p) => `${rel}:${p}`));
  assert.deepEqual(bad, [], bad.join('\n'));
});

/** Regel 3: ein Feld (loses Element oder `className` mit der Haut) mit eigener Linie oder Fläche. */
export function skinProblems(sf) {
  return find(sf, (n) => (ts.isJsxElement(n) || ts.isJsxSelfClosingElement(n)) && isField(n)).flatMap((n) => {
    const style = attr(tagOf(n).attrs, 'style')?.initializer?.getText() ?? '';
    const own = /\b(border|background)\w*:(?!\s*(0\b|'none'|'transparent'))/.test(style);
    return own ? [`${line(n)}: Feld mit eigener Linie oder Fläche`] : [];
  });
}
test('kein Feld mit eigener Linie oder Fläche (`.kt-input` ist die eine Haut)', () => {
  const bad = sources.flatMap((rel) => skinProblems(parse(rel)).map((p) => `${rel}:${p}`));
  assert.deepEqual(bad, [], bad.join('\n'));
});

const { useField: fieldOf } = await load('components/form/use-field.ts');
test('das Feld sagt selbst, ob es leer ist – Text und Auswahl', () => {
  const marks = (value, more) => { const f = fieldOf({ name: 'x', value, ...more }); return [f.control['data-empty'], f.select['data-empty']]; };
  assert.deepEqual(marks(''), [true, true]);
  assert.deepEqual(marks('  '), [true, true]);
  assert.deepEqual(marks('0'), [undefined, undefined]);
  // Eine Abweisung ist rot, ein Hinweis zum Format nur gelb – gespeichert wird er trotzdem.
  const soft = fieldOf({ name: 'x', type: 'tel', value: '12' });
  assert.deepEqual([soft.control['aria-invalid'], soft.control['data-soft']], [true, true]);
  const hard = fieldOf({ name: 'x', type: 'tel', value: '12', error: 'Nein' });
  assert.deepEqual([hard.control['aria-invalid'], hard.control['data-soft']], [true, undefined]);
});

/** Der Kontrast zweier Farben nach WCAG. */
function contrast(a, b) {
  const lum = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
    .reduce((s, c, i) => s + c * [0.2126, 0.7152, 0.0722][i], 0);
  const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}
const css = read('styles/design-system/colors_and_type.css');
const token = (name) => {
  const v = css.match(new RegExp(`${name}:\\s*([^;]+);`))[1].trim();
  return v.startsWith('var(') ? token(v.slice(4, -1)) : v;
};

test('die Linie eines leeren Feldes hält 3:1 auf jedem hellen Grund, die gefüllte bleibt leise', () => {
  for (const ground of ['--bg-1', '--bg-2', '--bg-3']) {
    assert.ok(contrast(token('--field-line-empty'), token(ground)) >= 3, ground);
    assert.ok(contrast(token('--fg-3'), token(ground)) >= 4.5, `Beschriftung auf ${ground}`);
  }
  assert.ok(contrast(token('--field-line'), token('--bg-1')) < 2);
  assert.ok(contrast('#A3A5AA', '#FFFFFF') < 3, 'Gegenprobe: Grau-400 genügt nicht');
});

test('Gegenprobe: die Wächter schlagen bei der Bug-Form an', () => {
  const sample = (code) => parse(code, { text: true });
  // Die Form vor dem 06.12.2026: Beschriftung und Feld als Geschwister.
  assert.equal(labelProblems(sample(`const A = () => <div><Label>Grund</Label>
    <Input name="note" className={inputCls} value={v} onChange={f} /></div>;`)).length, 1);
  assert.equal(labelProblems(sample(`const A = () => <div><span style={MICRO_LABEL}>An</span>
    <Select name="x" className={inputCls} value={v} onChange={f}>{o}</Select></div>;`)).length, 1);
  assert.equal(labelProblems(sample(`const A = () => <label style={{ display: 'flex' }}>
    <span style={{ ...MICRO_LABEL }}>Grund</span><Input name="r" value={v} onChange={f} /></label>;`)).length >= 1, true);
  assert.equal(labelProblems(sample(`const A = () => <div><span className="kt-f-label">Bis</span>
    <Input name="d" value={v} aria-label="Bis" /></div>;`)).length, 1);
  // Erlaubt: das eine Feld, eine Zelle mit aria-label, ein Kästchen in seinem <label>.
  assert.equal(labelProblems(sample(`const A = () => <div><Field name="n" label="Grund" value={v} onChange={f} />
    <Input name="q" className={inputCls} aria-label="Menge" value={v} onChange={f} /></div>;`)).length, 0);
  assert.equal(labelProblems(sample(`const A = () => <form><label htmlFor="e" className="sr-only">E-Mail</label>
    <input id="e" type="email" value={v} onChange={f} /></form>;`)).length, 0);
  assert.equal(labelProblems(sample(`const A = () => <label><input type="checkbox" checked={c} onChange={f} />
    Sie sollen unterschreiben</label>;`)).length, 0);
  // Ein Referenzfeld ohne `label` neben einer Beschriftung – und das eine, das seine selbst trägt.
  assert.equal(labelProblems(sample(`const A = () => <div><Label missing={!t}>Vorlage</Label>
    <ObjectSelect<Choice> value={t} find={f} required /></div>;`)).length, 1);
  assert.equal(labelProblems(sample(`const A = () => <div><Label>Weg</Label>
    <ObjectSelect<Choice> label="An" value={t} find={f} /></div>;`)).length, 0);
  // Eigene Linie am Feld – und das Feld im Chip-Rahmen, das keine hat.
  assert.equal(skinProblems(sample(`const A = () => <TextArea name="r" value={v} onChange={f}
    style={{ padding: 12, border: '1px solid var(--border-2)' }} />;`)).length, 1);
  assert.equal(skinProblems(sample(`const A = () => <input value={v} style={{ border: 0, background: 'transparent' }} />;`)).length, 0);
  // Der Stern – als Attribut und als Text.
  assert.equal(starProblems(sample(`const A = () => <><Field name="a" label="Art *" value={v} />
    <Label>Name *</Label><label>Ort*</label></>;`)).length, 3);
  assert.equal(starProblems(sample(`const A = () => <><Field name="a" label="Art" required value={v} />
    <span>3 * 4</span></>;`)).length, 0);
});

/** Regel 4: was an der Fläche eines Feldes nicht stimmt – leer: gut. */
export function restProblems(sheet) {
  const bad = [];
  const white = sheet.match(/:is\(\.kt-input, \.kt-box\):is\(([^{]*)\) \{ --fl: var\(--bg-1\); \}/)?.[1] ?? '';
  for (const state of ['[data-empty]', ':placeholder-shown', "[aria-invalid='true']", ':focus']) if (!white.includes(state)) bad.push(state);
  if (!/:is\(\.kt-input, \.kt-box\):hover \{[^}]*--fl: var\(--bg-1\)/.test(sheet)) bad.push(':hover');
  for (const m of sheet.matchAll(/([^{}]*)\{[^}]*--field-rest: (?!var\(--bg-1\))/g)) {
    if (!m[1].replace(/\/\*[^]*?\*\//g, '').split(',').every((s) => s.trim().startsWith('.erp-tiles '))) bad.push(`Grau ausserhalb der Kachel: ${m[1].trim()}`);
  }
  return bad;
}
test('grau ist nur ein gefülltes Feld in der Kachel eines Datensatzes', () => {
  const sheet = read('app/globals.css');
  assert.deepEqual(restProblems(sheet), []);
  assert.equal(token('--field-rest'), token('--bg-1'), 'ohne Kachel weiss');
  assert.deepEqual(restProblems(sheet.replace('):is([data-empty], ', '):is(')), ['[data-empty]']);
  assert.equal(restProblems(`${sheet}\n.kt-card { --field-rest: var(--gray-50); }`).length, 1);
});
