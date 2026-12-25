/**
 * ►►► **Eine gescannte Seite: das ganze Foto, der Zuschnitt, das Ergebnis.** ◄◄◄
 *
 * Das Foto bleibt, solange der Entwurf offen ist: das Ergebnis wird jedes Mal neu daraus gerechnet, ein falscher Zuschnitt
 * lässt sich also immer berichtigen. Im Speicher liegen JPEGs, nie rohe Bildpunkte (ein Foto davon wiegt 33 MB).
 */

import { type Cv, type Pixels, type Quad, detect, frame, lift, warp } from '@/lib/doc-scan';
import { FILE_MAX_MB } from '@/lib/vocab';

export interface ScanPage {
  id: number;
  /** Das ganze Foto, wie es aufgenommen wurde. */
  photo: Blob;
  width: number;
  height: number;
  /** Das Blatt darin – `null` = das ganze Bild, ungeschnitten. */
  quad: Quad | null;
  /** Vierteldrehungen im Uhrzeigersinn. */
  turn: number;
  /** Was ins Dokument kommt: gerade gezogen, Schatten weg, gedreht. */
  sheet: Blob;
  /** Klein, für den Streifen – viele ganze Seiten zugleich entpackt wären dem Handy zu viel. */
  thumb: Blob;
}

/** So breit wird ein Bild für die Suche nach dem Blatt verkleinert – schnell genug für vier je Sekunde. */
export const PROBE_W = 480;
/** Grösser nimmt nicht jeder Browser ein Bild auf eine Zeichenfläche (Safari: 16.7 Millionen Punkte). */
const MAX_PHOTO = 4000;

let nextId = 1;

function canvas(width: number, height: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const c = document.createElement('canvas');
  c.width = Math.max(1, Math.round(width));
  c.height = Math.max(1, Math.round(height));
  const g = c.getContext('2d', { willReadFrequently: true });
  if (!g) throw new Error('Zu wenig Speicher für dieses Bild.');
  return [c, g];
}

/** Ein Bild in der verlangten Breite auf eine Zeichenfläche. */
export function drawn(src: CanvasImageSource, w: number, h: number, width = w): HTMLCanvasElement {
  const [c, g] = canvas(width, h * (width / w));
  g.drawImage(src, 0, 0, c.width, c.height);
  return c;
}

export const pixels = (c: HTMLCanvasElement): Pixels => c.getContext('2d')!.getImageData(0, 0, c.width, c.height);

/** Die Fläche gleich hergeben – Safari hält sie sonst, bis der Speicher ausgeht. */
function free(c: HTMLCanvasElement): void { c.width = 0; c.height = 0; }

/** Ein Bild klein, als Bildpunkte – für die Suche. */
export function small(src: CanvasImageSource, w: number, h: number): Pixels {
  const c = drawn(src, w, h, PROBE_W);
  const px = pixels(c);
  free(c);
  return px;
}

function jpeg(c: HTMLCanvasElement, quality: number): Promise<Blob> {
  return new Promise((resolve, reject) => {
    c.toBlob((b) => (b ? resolve(b) : reject(new Error('Das Bild liess sich nicht speichern.'))), 'image/jpeg', quality);
  });
}

/** Das Foto auf einer Zeichenfläche – aufrecht, höchstens `MAX_PHOTO`. */
async function opened(photo: Blob): Promise<HTMLCanvasElement> {
  const bmp = await createImageBitmap(photo).catch(() => { throw new Error('Dieses Bild kann der Browser nicht öffnen.'); });
  try {
    return drawn(bmp, bmp.width, bmp.height, bmp.width * Math.min(1, MAX_PHOTO / Math.max(bmp.width, bmp.height)));
  } finally { bmp.close(); }
}

function turned(px: Pixels, turn: number): HTMLCanvasElement {
  const [flat, f] = canvas(px.width, px.height);
  f.putImageData(new ImageData(px.data as Uint8ClampedArray<ArrayBuffer>, px.width, px.height), 0, 0);
  if (!turn) return flat;
  const [c, g] = canvas(turn % 2 ? px.height : px.width, turn % 2 ? px.width : px.height);
  g.translate(c.width / 2, c.height / 2);
  g.rotate((turn * Math.PI) / 2);
  g.drawImage(flat, -px.width / 2, -px.height / 2);
  free(flat);
  return c;
}

/** Aus dem Foto das Ergebnis rechnen. */
async function rendered(cv: Cv | null, photo: Blob, src: HTMLCanvasElement, quad: Quad | null, turn: number): Promise<{ sheet: Blob; thumb: Blob }> {
  const out = quad || turn ? turned(quad && cv ? lift(warp(cv, pixels(src), quad)) : pixels(src), turn) : src;
  const little = drawn(out, out.width, out.height, 160);
  try {
    return { sheet: out === src ? photo : await jpeg(out, 0.85), thumb: await jpeg(little, 0.7) };
  } finally {
    free(little);
    if (out !== src) free(out);
  }
}

/** Das Blatt in einem Bild, in dessen eigenen Bildpunkten. */
export function find(cv: Cv, src: HTMLCanvasElement): Quad | null {
  const k = src.width / PROBE_W;
  return detect(cv, small(src, src.width, src.height))?.map((p) => ({ x: p.x * k, y: p.y * k })) as Quad ?? null;
}

/** Eine neue Seite aus einem Bild und dem Blatt darin. Scheitert das Zuschneiden, bleibt das ganze Foto: die Seite geht nicht verloren. */
export async function newPage(cv: Cv | null, src: HTMLCanvasElement, quad: Quad | null): Promise<ScanPage> {
  const photo = await jpeg(src, 0.9);
  const page = { id: nextId++, photo, width: src.width, height: src.height, turn: 0 };
  try {
    return { ...page, quad, ...await rendered(cv, photo, src, quad, 0) };
  } catch {
    return { ...page, quad: null, sheet: photo, thumb: photo };
  } finally { free(src); }
}

/** Eine neue Seite aus einem Foto vom Gerät. */
export async function pageOf(cv: Cv | null, file: Blob): Promise<ScanPage> {
  const src = await opened(file);
  return newPage(cv, src, cv && find(cv, src));
}

/** Dieselbe Seite, anders geschnitten oder gedreht – neu aus dem ganzen Foto gerechnet. */
export async function changed(cv: Cv | null, page: ScanPage, to: { quad?: Quad | null; turn?: number }): Promise<ScanPage> {
  const quad = to.quad === undefined ? page.quad : whole(page, to.quad) ? null : to.quad;
  const turn = (to.turn ?? page.turn) % 4;
  const src = await opened(page.photo);
  try { return { ...page, quad, turn, ...await rendered(cv, page.photo, src, quad, turn) }; } finally { free(src); }
}

const whole = (page: ScanPage, q: Quad | null) => !q || frame(page.width, page.height).every((p, i) => p.x === q[i].x && p.y === q[i].y);

/** Warum die Seiten so nicht gehen – oder `null`. Eine halbe Million Byte bleibt für das PDF drumherum. */
export function tooBig(sizes: number[]): string | null {
  const mb = sizes.reduce((a, b) => a + b, 0) / 1024 / 1024;
  return mb <= FILE_MAX_MB - 0.5 ? null
    : `Zusammen ${mb.toFixed(0)} MB, ein Dokument darf ${FILE_MAX_MB} MB haben. Bitte Seiten löschen und als zweites Dokument scannen.`;
}
