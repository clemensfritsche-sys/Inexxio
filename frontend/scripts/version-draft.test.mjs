/**
 * ►►► **Ein Entwurf geht beim Wegklicken nicht verloren** (`lib/version-draft`, `lib/use-version-draft`). ◄◄◄
 *
 * Der echte Hook in echtem React. Bug-Form (Klickprüfung 22.12.2026): Schritte einer Vorlage erfasst, einen anderen
 * Datensatz geöffnet – alles weg, ohne Hinweis. Und die Folge des Behaltens: ein Entwurf von gestern darf nicht still
 * über die Fassung gehen, die inzwischen jemand anderes freigab.
 *
 *     node --test scripts/version-draft.test.mjs
 */
import test, { afterEach } from 'node:test';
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
const heard = new EventTarget();
for (const k of ['addEventListener', 'removeEventListener', 'dispatchEvent']) globalThis[k] ??= heard[k].bind(heard);
globalThis.document ??= { createElement: () => ({}), addEventListener() {}, activeElement: null };
globalThis.HTMLIFrameElement ??= class {};

// Beide aus derselben Ladung (gleicher Quelltext = gleiche Adresse): der wartende Vorschlag steht im Modul.
const { useVersionDraft } = await load('lib/use-version-draft.ts', {});
const { draftSentence, loadVersionDraft, proposeVersion } = await load('lib/version-draft.ts', {});

const tpl = await load('lib/template-draft.ts', {});

// Eine offen gebliebene Seite nähme der nächsten den Vorschlag weg.
const mounted = new Set();
afterEach(async () => { for (const root of mounted) await React.act(async () => root.unmount()); mounted.clear(); });

function mount(template) {
  const doc = { nodeType: 9, addEventListener() {}, removeEventListener() {} };
  doc.ownerDocument = doc;
  doc.defaultView = globalThis;
  const root = createRoot({ nodeType: 1, nodeName: 'DIV', tagName: 'DIV', ownerDocument: doc, addEventListener() {}, removeEventListener() {} });
  mounted.add(root);
  const seen = {};
  function Page({ t }) {
    seen.draft = useVersionDraft({ object_id: 7, name: t.name, versions: Array.from({ length: t.versions }, (_, i) => ({ released_at: `2026-12-0${i + 1}T00:00:00Z` })) }, {
      fresh: () => tpl.formOf(t), read: (d) => tpl.formOf({ name: d.name, draft: d.content }),
      write: (f) => (tpl.dirtyOf(t, f) ? { name: f.name, content: tpl.contentOf(t, f) } : null),
    });
    return null;
  }
  const render = (t) => React.act(async () => root.render(React.createElement(Page, { t })));
  return { seen, render, ready: render(template), act: (f) => React.act(async () => f()), leave: () => { mounted.delete(root); return React.act(async () => root.unmount()); } };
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

const given = (handgriff, what, rev = 0) => ({ nr: 7, handgriff, rev, at: '2026-12-02T12:00:00Z', proposal: { values: [], body: {
  name: 'Anders', reason: 'Erste Fassung', content: { start: { pieces: 'none' }, billing: 'offer', steps: [{ ...step, what }] } } } });

test('ein Vorschlag füllt die Fassung aus – auf der offenen Seite, mit Grund; er überlebt das Neuladen bis zur Freigabe', async () => {
  store.clear();
  const a = mount(T(0));
  await a.ready;
  await a.act(() => proposeVersion(given(5, 'Prüfen')));      // Bug-Form 27.12.2026: «Öffnen» tat nichts
  assert.equal(a.seen.draft.form.steps[0].what, 'Prüfen');
  assert.equal(a.seen.draft.reason, 'Erste Fassung');
  assert.deepEqual(a.seen.draft.left, ['name: Anders'], 'was nicht hineinpasst, steht da');
  await a.act(() => a.seen.draft.setReason('Mein Grund'));
  await a.leave();
  const b = mount(T(0));
  await b.ready;
  assert.equal(b.seen.draft.handgriff, 5);
  assert.equal(b.seen.draft.reason, 'Mein Grund');
  await b.act(() => proposeVersion(given(5, 'Prüfen')));
  assert.equal(b.seen.draft.reason, 'Mein Grund', 'nochmals geöffnet: das Geänderte bleibt');
  assert.throws(() => proposeVersion(given(5, 'Messen', 9)), /zuerst freigeben oder verwerfen/, 'inzwischen geändert: nie still überschrieben');
  await b.act(() => b.seen.draft.reset());
  assert.equal(b.seen.draft.handgriff, null);
  assert.equal(loadVersionDraft(7), null);
});

test('von einem anderen Datensatz aus geöffnet: er wartet, bis die Seite dasteht', async () => {
  store.clear();
  proposeVersion(given(6, 'Prüfen'));
  const a = mount(T(1));
  await a.ready;
  assert.equal(a.seen.draft.handgriff, 6);
  assert.equal(a.seen.draft.form.name, 'Anders');
  assert.equal(a.seen.draft.base, 1);
  await a.leave();
  store.clear();
  proposeVersion(given(6, 'Prüfen'));
  const b = mount(T(3));
  await b.ready;
  assert.equal(b.seen.draft.base, 2, 'seit dem Vorschlag kam eine Fassung dazu: veraltet');
});

test('ein eigener Entwurf geht nie still verloren', async () => {
  store.clear();
  const a = mount(T(0));
  await a.ready;
  await a.act(() => a.seen.draft.setForm((f) => ({ ...f, steps: [step] })));
  assert.throws(() => proposeVersion(given(8, 'Prüfen')), /zuerst freigeben oder verwerfen/);
  assert.equal(a.seen.draft.form.steps[0].what, 'Montieren');
});
