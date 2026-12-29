/**
 * ►►► **Die Seiten eines PDF im Browser** – gezeichnet mit PDF.js. ◄◄◄
 *
 * Der eingebettete Betrachter des iPhones zeigt nur die erste Seite, der von Android gar keine. PDF.js kommt erst mit
 * dem ersten PDF (`scripts/vendor-pdfjs.mjs`); scheitert es, wirft `openPdf` (`NotFetched`: die Datei kam nicht).
 */
import type { PDFDocumentLoadingTask, PDFDocumentProxy } from 'pdfjs-dist';

/** Wo PDF.js liegt – die Version im Namen (Cache); derselbe Name in `scripts/vendor-pdfjs.mjs`. */
const PDFJS = '/vendor/pdfjs-6.5.438/';

type Lib = typeof import('pdfjs-dist');
let lib: Promise<Lib> | null = null;
function loadPdfjs(): Promise<Lib> {
  lib ??= (import(/* webpackIgnore: true */ /* turbopackIgnore: true */ `${PDFJS}pdf.js`) as Promise<Lib>)
    .then((l) => { l.GlobalWorkerOptions.workerSrc = `${PDFJS}pdf.worker.js`; return l; })
    .catch((e) => { lib = null; throw e; });
  return lib;
}

/** Die Datei selbst kam nicht (kein Netz, Adresse abgelaufen) – dann hilft auch der Rahmen des Browsers nicht. */
export class NotFetched extends Error {}

async function bytesOf(from: { url: string; file?: Blob }, signal: AbortSignal): Promise<ArrayBuffer> {
  try {
    if (from.file) return await from.file.arrayBuffer();
    const r = await fetch(from.url, { signal });
    if (!r.ok) throw new Error(String(r.status));
    return await r.arrayBuffer();
  } catch (e) {
    throw new NotFetched('Das PDF lässt sich nicht holen', { cause: e });
  }
}

/** Ein PDF öffnen: die Datei selbst (Entwurf) oder ihre Adresse. `signal` bricht ab und räumt auf. */
export async function openPdf(from: { url: string; file?: Blob }, signal: AbortSignal): Promise<PDFDocumentProxy> {
  const loading = loadPdfjs();
  loading.catch((e) => console.warn('PDF.js nicht geladen', e));   // gemeldet auch, wenn schon die Datei fehlt
  const data = await bytesOf(from, signal);
  const pdfjs = await loading;
  signal.throwIfAborted();
  const task: PDFDocumentLoadingTask = pdfjs.getDocument({
    data: new Uint8Array(data),
    cMapUrl: `${PDFJS}cmaps/`, iccUrl: `${PDFJS}iccs/`, standardFontDataUrl: `${PDFJS}standard_fonts/`, wasmUrl: `${PDFJS}wasm/`,
  });
  const close = () => void task.destroy().catch((e) => console.warn('PDF nicht geschlossen', e));
  signal.addEventListener('abort', close, { once: true });
  try {
    return await task.promise;
  } catch (e) {
    close();   // kaputt oder Kennwort: der Worker und die Datei bleiben nicht im Speicher
    throw e;
  }
}

/** So breit wird eine Seite mindestens und höchstens gezeichnet (Pixel): scharf auch beim Aufziehen mit zwei Fingern. */
const WIDTH = [1600, 2400] as const;
/** So viele Pixel hat eine Seite höchstens – darüber zeichnet Safari auf dem iPhone nichts. */
const AREA = 12_000_000;

/** Wie gross eine Seite gezeichnet wird, damit sie auf `shown` CSS-Pixeln scharf ist und in den Speicher passt. */
export function scaleOf(page: { width: number; height: number }, shown: number, density: number): number {
  const width = Math.min(Math.max(shown * density, WIDTH[0]), WIDTH[1]);
  return Math.min(width / page.width, Math.sqrt(AREA / (page.width * page.height)));
}
