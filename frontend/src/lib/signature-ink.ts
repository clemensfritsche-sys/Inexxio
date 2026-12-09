/**
 * ►►► **Eine Unterschrift aus einem Bild** – im Browser, ohne Server und ohne KI. ◄◄◄
 *
 * Auf weissem Papier unterschrieben und fotografiert, oder als Datei (JPG, PNG, WebP, SVG – auch
 * mit durchsichtigem Grund): Graustufen über Weiss → Schwelle nach Otsu (trennt die dunkle Tinte
 * vom hellen Papier, auch bei Linien und Schatten) → zuschneiden auf die Tinte → mittig auf die
 * Fläche der Unterschrift (weisser Grund, Tinte in der Farbe des Hauses). Was übrig bleibt, sieht
 * die Person auf der Fläche, bevor sie es nimmt.
 *
 * **Gelesen wird über ein `<img>`** (Grundursache, Rückmeldung 09.12.2026): `createImageBitmap`
 * kann in Chrome kein SVG – «The source image could not be decoded». Das Bild-Element kann jedes
 * Format, das der Browser zeigt, und dreht ein Foto nach seinen EXIF-Angaben. Was er nicht zeigen
 * kann (HEIC vom iPhone in Chrome), ist `'unreadable'` mit einem klaren Satz – nie die rohe Meldung.
 */

/** Grösste Kante, mit der gerechnet wird – ein Handyfoto hat 4000 px, eine Unterschrift braucht 1200. */
const WORK = 1200;
/** Rand auf der Fläche (Anteil), damit der Zug nicht am Rand klebt. */
const MARGIN = 0.08;
/** Mehr «Tinte» als dieser Anteil des Bildes ist keine Unterschrift, sondern Papier im Schatten
 *  oder ein leeres Blatt (Otsu teilt jedes Bild in zwei – auch eines ohne Tinte). */
const MAX_INK = 0.2;
/** Unter diesem Abstand zwischen hellstem und dunkelstem Grau gibt es keine Tinte (ein leeres Blatt). */
const MIN_CONTRAST = 32;

/** Was aus einem Bild wurde: gezeichnet · keine Tinte darauf · der Browser kann es nicht lesen. */
export type PhotoResult = 'drawn' | 'no-ink' | 'unreadable';

/** Die Dateiwahl: was jeder Browser lesen kann. Ein iPhone wandelt HEIC dafür selbst in JPEG. */
export const IMAGE_TYPES = 'image/jpeg,image/png,image/webp,image/gif,image/svg+xml';

/** Die Schwelle nach Otsu: die Helligkeit, die Tinte und Papier am klarsten trennt. */
function otsu(histogram: number[], total: number): number {
  let sum = 0;
  for (let i = 0; i < 256; i++) sum += i * histogram[i];
  let sumB = 0, wB = 0, best = 0, cut = 127;
  for (let i = 0; i < 256; i++) {
    wB += histogram[i];
    if (!wB) continue;
    const wF = total - wB;
    if (!wF) break;
    sumB += i * histogram[i];
    const between = wB * wF * (sumB / wB - (sum - sumB) / wF) ** 2;
    if (between > best) { best = between; cut = i; }
  }
  return cut;
}

/**
 * Die Tinte in RGBA-Pixeln finden – rein, ohne Browser. Jedes Pixel gilt **über Weiss** (ein
 * durchsichtiger Grund ist Papier, nicht Schwarz); danach ist nur die Tinte deckend, alles andere
 * durchsichtig. `null`: keine Tinte (leer, ohne Kontrast oder zu viel «Tinte»).
 */
export function inkBox(px: Uint8ClampedArray, w: number, h: number): { x0: number; y0: number; x1: number; y1: number } | null {
  const n = w * h;
  const grey = new Uint8Array(n);
  const histogram = new Array<number>(256).fill(0);
  let lo = 255, hi = 0;
  for (let i = 0; i < n; i++) {
    const a = px[i * 4 + 3] / 255;
    const lum = 0.299 * px[i * 4] + 0.587 * px[i * 4 + 1] + 0.114 * px[i * 4 + 2];
    const g = Math.round(255 - a * (255 - lum));
    grey[i] = g; histogram[g]++;
    if (g < lo) lo = g; if (g > hi) hi = g;
  }
  if (hi - lo < MIN_CONTRAST) return null;
  const cut = otsu(histogram, n);
  let x0 = w, y0 = h, x1 = -1, y1 = -1, count = 0;
  for (let i = 0; i < n; i++) {
    const on = grey[i] <= cut;
    px[i * 4 + 3] = on ? 255 : 0;
    if (!on) continue;
    count++;
    const x = i % w, y = (i / w) | 0;
    if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
  }
  if (x1 < 0 || count > n * MAX_INK) return null;
  return { x0, y0, x1, y1 };
}

/** Das Bild lesen, wie der Browser es zeigt (jedes Format, SVG, EXIF-Drehung). `null`: geht nicht. */
async function decode(url: string): Promise<{ img: HTMLImageElement; w: number; h: number } | null> {
  const img = new Image();
  img.src = url;
  try { await img.decode(); } catch { return null; }   // kein Bild, das dieser Browser lesen kann
  // Ein SVG ohne Breite und Höhe hat in manchen Browsern keine eigene Grösse.
  return { img, w: img.naturalWidth || WORK, h: img.naturalHeight || Math.round(WORK / 3) };
}

/** Die Tinte eines Bildes: ein Bild nur aus der Unterschrift (sonst durchsichtig), zugeschnitten. */
async function inkOf(file: Blob, ink: string): Promise<HTMLCanvasElement | PhotoResult> {
  const url = URL.createObjectURL(file);
  try { return await cutInk(url, ink); } finally { URL.revokeObjectURL(url); }
}

async function cutInk(url: string, ink: string): Promise<HTMLCanvasElement | PhotoResult> {
  const read = await decode(url);
  if (!read) return 'unreadable';
  const scale = Math.min(1, WORK / Math.max(read.w, read.h));
  const w = Math.max(1, Math.round(read.w * scale)), h = Math.max(1, Math.round(read.h * scale));
  const work = document.createElement('canvas');
  work.width = w; work.height = h;
  const ctx = work.getContext('2d', { willReadFrequently: true })!;
  ctx.drawImage(read.img, 0, 0, w, h);
  let img: ImageData;
  try { img = ctx.getImageData(0, 0, w, h); } catch { return 'unreadable'; }   // gesperrtes Bild
  const box = inkBox(img.data, w, h);
  if (!box) return 'no-ink';
  ctx.putImageData(img, 0, 0);
  ctx.globalCompositeOperation = 'source-in';   // die Tinte in der Farbe des Hauses
  ctx.fillStyle = ink;
  ctx.fillRect(0, 0, w, h);
  const out = document.createElement('canvas');
  out.width = box.x1 - box.x0 + 1; out.height = box.y1 - box.y0 + 1;
  out.getContext('2d')!.drawImage(work, box.x0, box.y0, out.width, out.height, 0, 0, out.width, out.height);
  return out;
}

/** Ab dieser Deckkraft (0–255) zählt ein Pixel zur Tinte, wenn zugeschnitten wird. */
const CORE = 96;
/** Grösser als dreifach wird eine kleine Unterschrift nicht gezogen (sonst wird sie unscharf). */
const MAX_GROW = 3;

/**
 * **Nur die Tinte, weich** – rein, ohne Browser: jedes Pixel bekommt seine Deckkraft aus seiner
 * Helligkeit über Weiss (Papier wird durchsichtig, Kanten bleiben weich wie auf Papier); zurück
 * der Rahmen der Tinte. `null`: keine Tinte.
 */
export function inkOnly(px: Uint8ClampedArray, w: number, h: number): { x0: number; y0: number; x1: number; y1: number } | null {
  let x0 = w, y0 = h, x1 = -1, y1 = -1;
  for (let i = 0; i < w * h; i++) {
    const a = px[i * 4 + 3] / 255;
    const lum = 0.299 * px[i * 4] + 0.587 * px[i * 4 + 1] + 0.114 * px[i * 4 + 2];
    const cover = Math.min(255, Math.round(a * (255 - lum) * 1.25));
    px[i * 4 + 3] = cover;
    if (cover < CORE) continue;
    const x = i % w, y = (i / w) | 0;
    if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
  }
  return x1 < 0 ? null : { x0, y0, x1, y1 };
}

/**
 * ►►► **Die Unterschrift fürs Papier** – aus der Fläche (gezeichnet, aus einem Bild oder die
 * hinterlegte): **nur die Tinte** auf durchsichtigem Grund, **eng zugeschnitten** – das Bild ist so
 * gross wie die Tinte (in der Auflösung der Fläche, höchstens dreifach gezogen). Wie gross sie auf
 * dem Papier steht, sagt das Papier (`a4`, Höhe der Tinte bis 16 mm, Inhaber 09.12.2026): eine
 * breite Unterschrift wird so nicht mehr in eine feste 3 : 1-Fläche gedrückt. Ihr tiefster Punkt
 * ist die Unterkante – sie sitzt auf der Linie und deckt sie nie. ◄◄◄
 * `null`: auf der Fläche ist keine Tinte.
 */
export function paperSignature(source: CanvasImageSource, w: number, h: number): HTMLCanvasElement | null {
  const work = document.createElement('canvas');
  work.width = w; work.height = h;
  const ctx = work.getContext('2d', { willReadFrequently: true })!;
  ctx.drawImage(source, 0, 0, w, h);
  const img = ctx.getImageData(0, 0, w, h);
  const box = inkOnly(img.data, w, h);
  if (!box) return null;
  ctx.putImageData(img, 0, 0);
  const bw = box.x1 - box.x0 + 1, bh = box.y1 - box.y0 + 1;
  const scale = Math.min(w / bw, h / bh, MAX_GROW);
  const out = document.createElement('canvas');
  out.width = Math.max(1, Math.round(bw * scale)); out.height = Math.max(1, Math.round(bh * scale));
  out.getContext('2d')!.drawImage(work, box.x0, box.y0, bw, bh, 0, 0, out.width, out.height);
  return out;
}

/**
 * Das Bild auf die Fläche der Unterschrift zeichnen (sie ist schon weiss grundiert). Ausser bei
 * `'drawn'` bleibt die Fläche, wie sie war.
 */
export async function drawPhoto(target: HTMLCanvasElement, file: Blob, ink: string): Promise<PhotoResult> {
  const cut = await inkOf(file, ink);
  if (typeof cut === 'string') return cut;
  const W = target.width, H = target.height;
  const room = Math.min((W * (1 - 2 * MARGIN)) / cut.width, (H * (1 - 2 * MARGIN)) / cut.height);
  const w = cut.width * room, h = cut.height * room;
  target.getContext('2d')!.drawImage(cut, (W - w) / 2, (H - h) / 2, w, h);
  return 'drawn';
}
