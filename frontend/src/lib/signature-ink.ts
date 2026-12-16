/**
 * ►►► **Die Tinte einer Unterschrift** – im Browser, ohne Server und ohne KI. ◄◄◄
 *
 * Aus der Fläche (gezeichnet oder die hinterlegte) wird das Bild fürs Papier: nur die Tinte auf
 * durchsichtigem Grund, eng zugeschnitten (`paperSignature`). Ein Foto der Unterschrift gibt es
 * nicht mehr (Inhaber 15.12.2026) – unterschriebenes Papier wird gescannt und löst das Original ab.
 */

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
 * ►►► **Die Unterschrift fürs Papier** – aus der Fläche (gezeichnet oder die hinterlegte):
 * **nur die Tinte** auf durchsichtigem Grund, **eng zugeschnitten** – das Bild ist so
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
