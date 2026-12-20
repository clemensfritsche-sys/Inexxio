/**
 * ►►► **Eine Wahl ist sichtbar gewählt** (R1 Punkt 3, Befund F1). ◄◄◄
 *
 * Auf `/dokument` liessen sich die Gründe einer Ablehnung «nicht anwählen»: der Zustand war gesetzt, aber die
 * Hervorhebung (`style={… ? { borderColor } : undefined}`) änderte an einem Knopf ohne Rahmen nichts. Regel: ein
 * Element mit `aria-pressed` und einer Klasse aus einem CSS-Modul hat dort eine Regel `.<klasse>[aria-pressed…]`
 * – der gewählte Zustand ist Stil, nicht ein Inline-Wert, der still nichts tut.
 *
 *     node --test scripts/pressed.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { SRC, files, imports, jsx, parse, line, ts } from './lib/source.mjs';

/** Die Verstösse einer Datei: `[{ at, why }]` – `cssOf(spec)` liefert den Text des Moduls. */
function violations(sf, cssOf) {
  const mod = imports(sf).find((i) => i.from.endsWith('.module.css') && i.names.includes('default'));
  const out = [];
  if (!mod) return out;
  const name = sf.statements.filter(ts.isImportDeclaration)
    .find((d) => d.moduleSpecifier.text === mod.from).importClause.name.text;
  const css = cssOf(mod.from);
  for (const el of jsx(sf)) {
    const attrs = el.attributes.properties.filter(ts.isJsxAttribute);
    const at = (n) => attrs.find((a) => a.name.getText() === n);
    if (!at('aria-pressed')) continue;
    const cls = at('className')?.initializer?.getText() ?? '';
    const used = [...cls.matchAll(new RegExp(`\\b${name}\\.([A-Za-z_][\\w]*)`, 'g'))].map((m) => m[1]);
    if (!used.length) continue;
    if (!used.some((c) => new RegExp(`\\.${c}\\[aria-pressed`).test(css))) {
      out.push({ at: line(el), why: `«${used.join(' ')}» hat keine Regel [aria-pressed] im Modul` });
    }
    const style = at('style')?.initializer;
    if (style && style.getText().includes('?')) out.push({ at: line(el), why: 'gewählt als Inline-Stil' });
  }
  return out;
}

test('jede Wahl in einem CSS-Modul zeigt, dass sie gewählt ist', () => {
  const found = [];
  for (const rel of files('components').filter((f) => f.endsWith('.tsx'))) {
    const cssOf = (spec) => readFileSync(resolve(dirname(resolve(SRC, rel)), spec), 'utf8');
    for (const v of violations(parse(rel), cssOf)) found.push(`${rel}:${v.at} ${v.why}`);
  }
  assert.deepEqual(found, []);
});

test('Gegenprobe: die Form des Befunds F1 schlägt an', () => {
  const bug = `import css from './x.module.css';
    export const A = ({ on }) => <button className={\`\${css.btn} \${css.quiet}\`} aria-pressed={on}
      style={on ? { borderColor: 'red' } : undefined}>x</button>;`;
  const v = violations(parse(bug, { text: true }), () => '.btn { border: 0 } .quiet { color: red }');
  assert.equal(v.length, 2);
  const ok = `import css from './x.module.css';
    export const A = ({ on }) => <button className={css.pick} aria-pressed={on}>x</button>;`;
  assert.deepEqual(violations(parse(ok, { text: true }), () => ".pick[aria-pressed='true'] { color: red }"), []);
});
