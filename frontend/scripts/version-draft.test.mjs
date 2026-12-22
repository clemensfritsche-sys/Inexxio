/**
 * ►►► **Ein Entwurf geht beim Wegklicken nicht verloren** (`lib/version-draft`, `lib/use-version-draft`). ◄◄◄
 *
 * Der echte Hook in echtem React. Bug-Form (Klickprüfung 22.12.2026): Schritte einer Vorlage erfasst, einen anderen
 * Datensatz geöffnet – alles weg, ohne Hinweis. Und die Folge des Behaltens: ein Entwurf von gestern darf nicht still
 * über die Fassung gehen, die inzwischen jemand anderes freigab.
 *
 *     node --test scripts/version-draft.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const React = (await import('react')).default;
const { createRoot } = (await import('react-dom/client')).default;

const store = new Map();
globalThis.localStorage = {
  getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, v), removeItem: (k) => store.delete(k),
};
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
globalThis.window ??= globalThis;
globalThis.document ??= { createElement: () => ({}), addEventListener() {}, activeElement: null };
globalThis.HTMLIFrameElement ??= class {};

const { useVersionDraft } = await load('lib/use-version-draft.ts', {});
const { draftSentence, loadVersionDraft } = await load('lib/version-draft.ts', {});
const tpl = await load('lib/template-draft.ts', {});

function mount(template) {
  const doc = { nodeType: 9, addEventListener() {}, removeEventListener() {} };
  doc.ownerDocument = doc;
  doc.defaultView = globalThis;
  const root = createRoot({ nodeType: 1, nodeName: 'DIV', tagName: 'DIV', ownerDocument: doc, addEventListener() {}, removeEventListener() {} });
  const seen = {};
  function Page({ t }) {
    seen.draft = useVersionDraft(7, t.versions, {
      fresh: () => tpl.formOf(t), read: (d) => tpl.formOf({ name: d.name, draft: d.content }),
      write: (f) => (tpl.dirtyOf(t, f) ? { name: f.name, content: tpl.contentOf(t, f) } : null),
    });
    return null;
  }
  const render = (t) => React.act(async () => root.render(React.createElement(Page, { t })));
  return { seen, render, ready: render(template), act: (f) => React.act(async () => f()), leave: () => React.act(async () => root.unmount()) };
}
const T = (versions, billing = 'at_end') => ({ name: 'Service', versions, draft: { start: { pieces: 'none' }, billing, steps: [] } });
const step = { ...tpl.emptyStep(), what: 'Montieren' };

test('getippt, weggeklickt, wieder geöffnet: der Entwurf steht da – bis er verworfen ist', async () => {
  store.clear();
  const a = mount(T(0));
  await a.ready;
  assert.equal(store.size, 0, 'nur geöffnet: nichts behalten');
  await a.act(() => a.seen.draft.setForm((f) => ({ ...f, steps: [step] })));
  await a.leave();
  const b = mount(T(0));
  await b.ready;
  assert.equal(b.seen.draft.form.steps[0].what, 'Montieren');
  assert.equal(b.seen.draft.dirty, true);
  await b.act(() => b.seen.draft.reset());
  assert.deepEqual(b.seen.draft.form.steps, []);
  assert.equal(loadVersionDraft(7), null);
});

test('zurückgetippt ist nichts mehr geändert – und nichts mehr behalten', async () => {
  store.clear();
  const a = mount(T(1));
  await a.ready;
  await a.act(() => a.seen.draft.setForm((f) => ({ ...f, billing: 'offer' })));
  assert.equal(loadVersionDraft(7).base, 1);
  await a.act(() => a.seen.draft.setForm((f) => ({ ...f, billing: 'at_end' })));
  assert.equal(loadVersionDraft(7), null);
});

test('eine andere Fassung kam dazwischen: der Entwurf nennt es; ohne Eingabe folgt die Seite still', async () => {
  store.clear();
  const a = mount(T(1));
  await a.ready;
  await a.act(() => a.seen.draft.setForm((f) => ({ ...f, steps: [step] })));
  await a.leave();
  const b = mount(T(2, 'offer'));
  await b.ready;
  assert.equal(b.seen.draft.base, 1);
  assert.match(draftSentence(1, 2), /begann mit Fassung 1, inzwischen gibt es Fassung 2/);
  assert.match(draftSentence(2, 2), /Fassung 3 freigeben/);
  await b.act(() => b.seen.draft.reset());
  assert.equal(b.seen.draft.base, 2);
  await b.render(T(3, 'none'));
  assert.equal(b.seen.draft.form.billing, 'none');
  assert.equal(b.seen.draft.dirty, false);
});

test('unlesbar oder ohne Speicher: einfach kein Entwurf', () => {
  store.clear();
  store.set('inexxio.version.draft.7', '{kaputt');
  assert.equal(loadVersionDraft(7), null);
});
