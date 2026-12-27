/**
 * ►►► **Jede Datensatz-Seite hat dieselbe Form** (Design-System §7, T3 Inhaber 06.12.2026). ◄◄◄
 *
 * Gefunden, weil «Neue Firma» eine eigene Fläche (grau, ohne Abstand) und einen Knopf
 * «Abbrechen» trug – gebaut vor den Konto-Abschnitten und nie nachgezogen; die Anlegemaske der
 * Person übernahm den Knopf von ihr. Die Regeln standen nur in Worten, kein Wächter prüfte sie:
 *
 * 1. **Wer einen Kopf zeichnet (`DetailHeader`), zeichnet darunter die eine Fläche** –
 *    `RecordPane`, `DETAIL_PANE` oder (Kachelseite) `TILES_PANE`; keine eigene Fläche mit eigenem Hintergrund und Abstand.
 * 2. **Kein «Abbrechen» und kein «Verwerfen» im Kopf** – ein Entwurf verlässt man wie jeden
 *    Datensatz (Feed, ← am Handy); ein Blatt über der Seite schliesst sich selbst (`Sheet`, ×).
 * 3. **Ein offener Vorschlag steht zuoberst** – `Pinned` ist das erste Kind der Seite (Inhaber 27.12.2026: am Stück lag er
 *    zwei Bildschirme tief im Verlauf, «Übernehmen» fand niemand).
 *
 *     node --test scripts/record-page.test.mjs
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { files, find, jsx, line, parse, ts } from './lib/source.mjs';

const FRAME = 'components/erp/detail-frame.tsx';
const CANCEL = /^(Abbrechen|Verwerfen)$/;

/** Regel 1: Kopf ohne die eine Fläche. */
function paneProblems(sf) {
  if (!jsx(sf, 'DetailHeader').length) return [];
  const pane = jsx(sf, 'RecordPane').length
    || find(sf, (n) => ts.isIdentifier(n) && (n.text === 'DETAIL_PANE' || n.text === 'TILES_PANE')).length;
  return pane ? [] : ['DetailHeader ohne RecordPane/DETAIL_PANE/TILES_PANE'];
}

/** Regel 2: ein Wort «Abbrechen»/«Verwerfen» in den Attributen eines `DetailHeader`. */
function cancelProblems(sf) {
  return jsx(sf, 'DetailHeader').flatMap((el) => find(el.attributes, (n) =>
    (ts.isStringLiteral(n) || ts.isJsxText(n) || ts.isNoSubstitutionTemplateLiteral(n))
      && CANCEL.test(n.text.trim()))
    .map((n) => `${line(n)}: «${n.text.trim()}» im Kopf`));
}

/** Regel 3: eine Datensatz-Seite, deren erstes Element nicht der Vorschlag ist. */
function pinProblems(sf) {
  if (!jsx(sf, 'RecordPane').length) return [];
  const bodies = find(sf, (n) => ts.isJsxElement(n) && n.openingElement.tagName.getText(sf) === 'DetailBody');
  const first = (el) => el.children.find((c) => !(ts.isJsxText(c) && !c.text.trim()));
  return bodies.some((el) => /<Pinned\b/.test(first(el)?.getText(sf) ?? '')) ? [] : ['RecordPane ohne Pinned zuoberst'];
}

const pages = files('components').filter((rel) => rel !== FRAME);

test('wer einen Datensatz-Kopf zeichnet, zeichnet darunter die eine Fläche', () => {
  const bad = pages.flatMap((rel) => paneProblems(parse(rel)).map((p) => `${rel}: ${p}`));
  assert.deepEqual(bad, [], bad.join('\n'));
});

test('kein «Abbrechen»/«Verwerfen» im Kopf eines Datensatzes', () => {
  const bad = pages.flatMap((rel) => cancelProblems(parse(rel)).map((p) => `${rel}:${p}`));
  assert.deepEqual(bad, [], bad.join('\n'));
});

test('ein offener Vorschlag steht auf jeder Datensatz-Seite zuoberst', () => {
  const seen = pages.filter((rel) => jsx(parse(rel), 'RecordPane').length);
  assert.ok(seen.length >= 7, 'die Seiten werden gefunden');
  const bad = seen.flatMap((rel) => pinProblems(parse(rel)).map((p) => `${rel}: ${p}`));
  assert.deepEqual(bad, [], bad.join('\n'));
});

test('Gegenprobe: ein Vorschlag weiter unten fällt auf', () => {
  const low = parse(`const A = () => <RecordPane tiles><DetailBody tiles><Card /><Pinned objectId={1} /></DetailBody></RecordPane>;`, { text: true });
  assert.equal(pinProblems(low).length, 1);
  const top = parse(`const A = () => <RecordPane tiles><DetailBody tiles><Pinned objectId={1} /><Card /></DetailBody></RecordPane>;`, { text: true });
  assert.equal(pinProblems(top).length, 0);
});

test('Gegenprobe: die Wächter schlagen bei der Bug-Form an', () => {
  const own = parse(`const A = () => <><DetailHeader title="x" />
    <div className="flex-1 overflow-y-auto" style={{ background: 'var(--bg-2)' }}><DetailBody /></div></>;`, { text: true });
  assert.equal(paneProblems(own).length, 1, 'eine eigene Fläche unter dem Kopf muss auffallen');
  const ok = parse(`const A = () => <><DetailHeader title="x" /><RecordPane><DetailBody /></RecordPane></>;`, { text: true });
  assert.equal(paneProblems(ok).length, 0);
  const cancel = parse(`const A = () => <DetailHeader title="x"
    right={<button onClick={f}>Abbrechen</button>}
    actions={<HeaderAction label="Verwerfen" onClick={f} />} />;`, { text: true });
  assert.equal(cancelProblems(cancel).length, 2, '«Abbrechen» und «Verwerfen» im Kopf müssen auffallen');
});
