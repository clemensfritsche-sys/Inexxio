/**
 * ►►► **Ein Feld hat EINE Form** (Inhaber 06.12.2026, Design-System §7). ◄◄◄
 *
 * Gefunden, weil dasselbe Feld an drei Stellen dreimal anders aussah: im Konto grau und gross
 * (`KtField`), im ERP klein mit Rahmen und einer Beschriftung in Versalien daneben (`Label` +
 * `<Input className={inputCls}>`), im Beleg mit einem `*` hinter dem Wort. Das eine Feld ist
 * `components/form/field.tsx` (`Field` · `SelectField` · `DayField`, für anderes `FieldFrame`):
 * Beschriftung mit dem Feld verbunden, «· fehlt», solange ein Pflichtwert leer ist.
 *
 * 1. **Keine Beschriftung neben einem losen Feld** – ein `Input`/`Select`/`TextArea`/`DayInput`
 *    (oder ein rohes Element) mit einer Beschriftung daneben (`<label>`, `<Label>`, `kt-f-label`,
 *    `MICRO_LABEL`; nicht `sr-only`) oder in einem `<label>`, das es umschliesst, ist ein Feld vorbei am
 *    Baustein. Ein loses Feld ist eine Zelle einer Zeile und trägt `aria-label`. Kästchen
 *    (`type="checkbox"`) stehen in ihrem `<label>`, wie es sich gehört.
 * 2. **Kein `*` in einer Beschriftung** – Pflicht sagt «· fehlt», nicht ein Stern.
 *
 *     node --test scripts/field.test.mjs
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { files, find, line, parse, ts } from './lib/source.mjs';

/** Der Baustein selbst – dort steht die eine Beschriftung neben ihrem Element. */
const HOME = 'components/form/field.tsx';
const FIELDS = new Set(['Input', 'Select', 'TextArea', 'DayInput', 'input', 'select', 'textarea']);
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
  return !!t && FIELDS.has(t.name) && !isBox(t.attrs);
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

test('kein «*» in einer Beschriftung – Pflicht sagt «· fehlt»', () => {
  const bad = sources.flatMap((rel) => starProblems(parse(rel)).map((p) => `${rel}:${p}`));
  assert.deepEqual(bad, [], bad.join('\n'));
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
    <DayInput name="d" value={v} aria-label="Bis" /></div>;`)).length, 1);
  // Erlaubt: das eine Feld, eine Zelle mit aria-label, ein Kästchen in seinem <label>.
  assert.equal(labelProblems(sample(`const A = () => <div><Field name="n" label="Grund" value={v} onChange={f} />
    <Input name="q" className={inputCls} aria-label="Menge" value={v} onChange={f} /></div>;`)).length, 0);
  assert.equal(labelProblems(sample(`const A = () => <form><label htmlFor="e" className="sr-only">E-Mail</label>
    <input id="e" type="email" value={v} onChange={f} /></form>;`)).length, 0);
  assert.equal(labelProblems(sample(`const A = () => <label><input type="checkbox" checked={c} onChange={f} />
    Sie sollen unterschreiben</label>;`)).length, 0);
  // Der Stern – als Attribut und als Text.
  assert.equal(starProblems(sample(`const A = () => <><Field name="a" label="Art *" value={v} />
    <Label>Name *</Label><label>Ort*</label></>;`)).length, 3);
  assert.equal(starProblems(sample(`const A = () => <><Field name="a" label="Art" required value={v} />
    <span>3 * 4</span></>;`)).length, 0);
});
