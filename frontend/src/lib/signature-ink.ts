/**
 * ►►► **Eine Unterschrift aus einem Foto** – im Browser, ohne Server und ohne KI. ◄◄◄
 *
 * Auf weissem Papier unterschrieben und fotografiert: Graustufen → Schwelle nach Otsu (trennt die
 * dunkle Tinte vom hellen Papier, auch bei Linien und Schatten) → zuschneiden auf die Tinte →
 * mittig auf die Fläche der Unterschrift (weisser Grund, Tinte in der Farbe des Hauses). Was
 * übrig bleibt, sieht die Person auf der Fläche, bevor sie es nimmt.
 */

/** Grösste Kante, mit der gerechnet wird – ein Handyfoto hat 4000 px, eine Unterschrift braucht 1200. */
const WORK = 1200;
/** Rand auf der Fläche (Anteil), damit der Zug nicht am Rand klebt. */
const MARGIN = 0.08;
/** Mehr «Tinte» als dieser Anteil des Bildes ist keine Unterschrift, sondern Papier im Schatten
 *  oder ein leeres Blatt (Otsu teilt jedes Bild in zwei – auch eines ohne Tinte). */
const MAX_INK = 0.2;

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

/** Die Tinte eines Fotos: ein Bild nur aus der Unterschrift (sonst durchsichtig), zugeschnitten. */
async function inkOf(file: Blob, ink: string): Promise<HTMLCanvasElement | null> {
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, WORK / Math.max(bitmap.width, bitmap.height));
  const w = Math.round(bitmap.width * scale), h = Math.round(bitmap.height * scale);
  const work = document.createElement('canvas');
  work.width = w; work.height = h;
  const ctx = work.getContext('2d', { willReadFrequently: true })!;
  ctx.drawImage(bitmap, 0, 0, w, h);
  const img = ctx.getImageData(0, 0, w, h);
  const px = img.data;
  const grey = new Uint8Array(w * h);
  const histogram = new Array<number>(256).fill(0);
  for (let i = 0; i < grey.length; i++) {
    const g = Math.round(0.299 * px[i * 4] + 0.587 * px[i * 4 + 1] + 0.114 * px[i * 4 + 2]);
    grey[i] = g; histogram[g]++;
  }
  const cut = otsu(histogram, grey.length);
  let x0 = w, y0 = h, x1 = -1, y1 = -1, count = 0;
  for (let i = 0; i < grey.length; i++) {
    const on = grey[i] <= cut;
    px[i * 4 + 3] = on ? 255 : 0;
    if (!on) continue;
    count++;
    const x = i % w, y = (i / w) | 0;
    if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
  }
  if (x1 < 0 || count > grey.length * MAX_INK) return null;
  ctx.putImageData(img, 0, 0);
  ctx.globalCompositeOperation = 'source-in';   // die Tinte in der Farbe des Hauses
  ctx.fillStyle = ink;
  ctx.fillRect(0, 0, w, h);
  const out = document.createElement('canvas');
  out.width = x1 - x0 + 1; out.height = y1 - y0 + 1;
  out.getContext('2d')!.drawImage(work, x0, y0, out.width, out.height, 0, 0, out.width, out.height);
  return out;
}

/**
 * Das Foto auf die Fläche der Unterschrift zeichnen (sie ist schon weiss grundiert). `false`:
 * auf dem Bild ist keine Tinte zu erkennen – die Fläche bleibt, wie sie war.
 */
export async function drawPhoto(target: HTMLCanvasElement, file: Blob, ink: string): Promise<boolean> {
  const cut = await inkOf(file, ink);
  if (!cut) return false;
  const W = target.width, H = target.height;
  const room = Math.min((W * (1 - 2 * MARGIN)) / cut.width, (H * (1 - 2 * MARGIN)) / cut.height);
  const w = cut.width * room, h = cut.height * room;
  target.getContext('2d')!.drawImage(cut, (W - w) / 2, (H - h) / 2, w, h);
  return true;
}
