/**
 * ►►► **Die Unterlagen am Schritt** (`order-documents`, `video-view`) – echte Bauteile, gezeichnet ohne Browser. ◄◄◄
 *
 * Bug-Formen: schon das Anschauen des Schritts öffnet ein Dokument (es stünde im Log) · ein vertrauliches ist ein Knopf ·
 * dasselbe 3D-Modell steht zweimal da · das Video spielt von einer Adresse (Safari spielt sie nicht) oder im Vollbild davon.
 *
 *     node --test scripts/step-documents.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const React = (await import('react')).default;
const { renderToStaticMarkup } = (await import('react-dom/server')).default;
const stubs = {
  '@tanstack/react-query': 'export const useQuery = (q) => { globalThis.asked.push(q); return {}; };',
  '@/lib/api': 'export const api = {}; export const assetUrl = (x) => x;',
  '@/lib/queries': 'export const qk = new Proxy({}, { get: (_t, k) => (...a) => [k, ...a] });',
  '@/components/erp/documents': "export const mimeIcon = () => 'i';",
  '@/components/erp/document-detail': "export const DocumentPaper = () => 'PAPIER'; export const FileLink = () => null;",
  '@/components/erp/obj-id': 'export const ObjId = ({ value }) => value;',
};
const doc = (object_id, more) => ({ object_id, name: 'Zeichnung', mime: 'application/pdf', problem: null, version_nr: null, ...more });

test('je Unterlage ein Knopf, geholt wird nichts; vertraulich ist nur ein Satz, ein Modell steht einmal da', async () => {
  const { StepDocuments } = await load('components/erp/order/order-documents.tsx', stubs);
  globalThis.asked = [];
  const model = doc(100000003, { mime: 'model/step', version_nr: '100000123-2' });
  const html = renderToStaticMarkup(React.createElement(StepDocuments, {
    documents: [doc(100000001), doc(100000002, { name: null, mime: null, problem: 'vertraulich' })], models: [model] }));
  assert.equal(html.match(/<button/g).length, 2);
  assert.match(html.replace(/<[^>]+>/g, ''), /Zeichnung.*3D-Modell 100000123-2.*Unterlage 100000002: vertraulich/);
  assert.deepEqual(globalThis.asked, []);
  const twice = renderToStaticMarkup(React.createElement(StepDocuments, { documents: [doc(100000003)], models: [model] }));
  assert.equal(twice.match(/<button/g).length, 1);
  assert.equal(renderToStaticMarkup(React.createElement(StepDocuments, { documents: [], models: [] })), '');
});

test('ein gespeichertes Video wird ganz geholt, nie von seiner Adresse gespielt; im Entwurf spielt es gleich', async () => {
  const { VideoView } = await load('components/erp/video-view.tsx', stubs);
  const shown = (url) => { globalThis.asked = []; return renderToStaticMarkup(React.createElement(VideoView, { url, mime: 'video/mp4', style: {} })); };
  const saved = shown(`/api/v1/attachments/${'x'}`);
  assert.doesNotMatch(saved, /<video/);
  assert.equal(globalThis.asked[0].enabled, true);
  const draft = shown('blob:https://x/1');
  assert.match(draft, /<video src="blob:[^>]*playsInline/i);
  assert.equal(globalThis.asked[0].enabled, false);
});
