/**
 * ►►► **Ein Blatt im Kamerabild finden und gerade ziehen** – die Rechnung des Scanners. ◄◄◄
 *
 * Graustufen → weichzeichnen → drei Karten (hell · Kanten · Kanten fein) → je Kontur die
 * konvexe Hülle → auf vier Ecken vereinfacht → das grösste blattartige Viereck. Gerade
 * gezogen wird mit einer Perspektiv-Transformation auf die Seitenlängen des Blatts.
 *
 * Rein: bekommt `cv` (OpenCV.js) und Pixel, gibt Punkte bzw. Pixel zurück – im Browser und
 * im Test dieselbe Funktion. Findet es nichts, gibt es `null` zurück; dann gelten die Ränder
 * des Bildes (der Mensch zieht die Ecken selbst).
 */

/** Ein Punkt in Pixeln des Bildes, aus dem er stammt. */
interface Pt { x: number; y: number }
/** Die vier Ecken im Uhrzeigersinn ab oben links. */
export type Quad = [Pt, Pt, Pt, Pt];

/** Pixel wie `ImageData` – im Browser genau das, im Test ein Objekt derselben Form. */
export interface Pixels { data: Uint8ClampedArray; width: number; height: number }

// OpenCV.js bringt keine Typen mit – hier steht genau die Fläche, die der Scanner braucht.
interface Mat { delete(): void; rows: number; data: Uint8Array; data32S: Int32Array }
interface MatVector { size(): number; get(i: number): Mat; delete(): void }
export interface Cv {
  Mat: { new (): Mat; ones(rows: number, cols: number, type: number): Mat };
  MatVector: new () => MatVector;
  Size: new (width: number, height: number) => unknown;
  matFromImageData(px: Pixels): Mat;
  matFromArray(rows: number, cols: number, type: number, values: number[]): Mat;
  cvtColor(src: Mat, dst: Mat, code: number): void;
  GaussianBlur(src: Mat, dst: Mat, size: unknown, sigma: number): void;
  Canny(src: Mat, dst: Mat, low: number, high: number): void;
  threshold(src: Mat, dst: Mat, thresh: number, max: number, type: number): number;
  morphologyEx(src: Mat, dst: Mat, op: number, kernel: Mat): void;
  convexHull(points: Mat, hull: Mat, clockwise: boolean, returnPoints: boolean): void;
  findContours(src: Mat, out: MatVector, hierarchy: Mat, mode: number, method: number): void;
  approxPolyDP(curve: Mat, out: Mat, epsilon: number, closed: boolean): void;
  arcLength(curve: Mat, closed: boolean): number;
  contourArea(curve: Mat): number;
  getPerspectiveTransform(from: Mat, to: Mat): Mat;
  warpPerspective(src: Mat, dst: Mat, m: Mat, size: unknown, flags: number, border: number): void;
  COLOR_RGBA2GRAY: number; CV_8U: number; CV_32FC2: number; RETR_LIST: number;
  THRESH_BINARY: number; THRESH_OTSU: number; MORPH_CLOSE: number;
  CHAIN_APPROX_SIMPLE: number; INTER_LINEAR: number; BORDER_REPLICATE: number;
}

/** Kleiner als dieser Anteil des Bildes ist kein Blatt (sondern ein Etikett, ein Schatten). */
const MIN_AREA = 0.05;
/** Grösser ist es der Bildrand selbst (alles hell), kein Blatt. */
const MAX_AREA = 0.97;

/** Die Ecken in feste Reihenfolge: oben links, oben rechts, unten rechts, unten links. */
export function order(points: Pt[]): Quad {
  const bySum = [...points].sort((a, b) => (a.x + a.y) - (b.x + b.y));
  const byDiff = [...points].sort((a, b) => (a.y - a.x) - (b.y - b.x));
  return [bySum[0], byDiff[0], bySum[3], byDiff[3]];
}

/** Die Ränder des Bildes – wenn nichts gefunden wurde. */
export function frame(width: number, height: number): Quad {
  return [{ x: 0, y: 0 }, { x: width, y: 0 }, { x: width, y: height }, { x: 0, y: height }];
}

/** Wie weit sich zwei Viererecke unterscheiden – grösste Eckverschiebung, in Bildbreiten. */
export function moved(a: Quad, b: Quad, width: number): number {
  return Math.max(...a.map((p, i) => Math.hypot(p.x - b[i].x, p.y - b[i].y))) / width;
}

/** Fläche eines Vierecks (Gauss), in Pixeln. */
function areaOf(q: Quad): number {
  let a = 0;
  for (let i = 0; i < 4; i++) { const p = q[i], n = q[(i + 1) % 4]; a += p.x * n.y - n.x * p.y; }
  return Math.abs(a) / 2;
}

/** Sieht es aus wie ein Blatt? Jeder Winkel zwischen 45° und 135° (auch schräg fotografiert). */
function sheetLike(q: Quad): boolean {
  for (let i = 0; i < 4; i++) {
    const p = q[(i + 3) % 4], c = q[i], n = q[(i + 1) % 4];
    const ax = p.x - c.x, ay = p.y - c.y, bx = n.x - c.x, by = n.y - c.y;
    const cos = (ax * bx + ay * by) / (Math.hypot(ax, ay) * Math.hypot(bx, by) || 1);
    if (Math.abs(cos) > 0.71) return false;
  }
  return true;
}

/** So viel heller (Grauwert) muss das Blatt innen sein als aussen, an einer Stelle seines Rands. */
const EDGE_CONTRAST = 10;
/** An so viel seines Rands muss es das sein (eine Hand, ein Gegenstand darf den Rest decken) –
 *  und an jeder Seite mindestens an einem Drittel. */
const EDGE_SUPPORT = 0.7;
const SIDE_SUPPORT = 0.35;

/**
 * ►► **Das Blatt finden** – vier Ecken oder `null`. ◄◄
 *
 * Drei Karten liefern Kandidaten: **hell** (Otsu – das Blatt ist heller als der Tisch),
 * **Kanten** (Canny) und **Kanten fein** (wenig Kontrast, weisser Tisch). Jede Kontur wird zur
 * konvexen Hülle (eine Hand am Rand, ein Knick, ein Daumen beissen sich nicht hinein) und so
 * weit vereinfacht, bis vier Ecken bleiben. **Ein Blatt ist es erst, wenn sein Rand trägt**:
 * entlang aller vier Seiten innen heller als aussen (`support`) – Maserung, Schatten und
 * Gegenstände ergeben Vierecke, die das nicht sind. Es gewinnt das grösste, das am besten trägt (Fläche × Rand³).
 */
export function detect(cv: Cv, px: Pixels): Quad | null {
  const src = cv.matFromImageData(px);
  const gray = new cv.Mat();
  try {
    cv.cvtColor(src, gray, cv.COLOR_RGBA2GRAY);
    cv.GaussianBlur(gray, gray, new cv.Size(5, 5), 0);
    const maps: ((m: Mat) => void)[] = [
      (m) => { cv.threshold(gray, m, 0, 255, cv.THRESH_BINARY + cv.THRESH_OTSU); },
      (m) => cv.Canny(gray, m, 50, 150),
      (m) => cv.Canny(gray, m, 12, 36),
    ];
    const total = px.width * px.height;
    const img = { data: gray.data, width: px.width, height: px.height };
    let best: Quad | null = null;
    let bestScore = 0;
    for (const make of maps) {
      for (const q of quads(cv, make, MIN_AREA * total, MAX_AREA * total)) {
        const s = support(img, q);
        const score = s >= EDGE_SUPPORT ? areaOf(q) * s ** 3 : 0;
        if (score > bestScore) { best = q; bestScore = score; }
      }
    }
    return best;
  } finally {
    src.delete(); gray.delete();
  }
}

/** Die blattartigen Vierecke einer Karte, deren Fläche zwischen `min` und `max` liegt. */
function quads(cv: Cv, make: (m: Mat) => void, min: number, max: number): Quad[] {
  const bin = new cv.Mat();
  const contours = new cv.MatVector();
  const hierarchy = new cv.Mat();
  const kernel = cv.Mat.ones(5, 5, cv.CV_8U);
  try {
    make(bin);
    cv.morphologyEx(bin, bin, cv.MORPH_CLOSE, kernel);
    cv.findContours(bin, contours, hierarchy, cv.RETR_LIST, cv.CHAIN_APPROX_SIMPLE);
    const out: Quad[] = [];
    for (let i = 0; i < contours.size(); i++) {
      const c = contours.get(i);
      const q = cv.contourArea(c) >= min * 0.5 ? quadOf(cv, c) : null;
      c.delete();
      const area = q ? areaOf(q) : 0;
      if (q && area > min && area < max) out.push(q);
    }
    return out;
  } finally {
    bin.delete(); contours.delete(); hierarchy.delete(); kernel.delete();
  }
}

/** Eine Kontur als Viereck: Hülle, dann vereinfachen, bis vier Ecken bleiben. */
function quadOf(cv: Cv, contour: Mat): Quad | null {
  const hull = new cv.Mat();
  try {
    cv.convexHull(contour, hull, false, true);
    const len = cv.arcLength(hull, true);
    for (const eps of [0.02, 0.03, 0.045, 0.06, 0.08, 0.1]) {
      const approx = new cv.Mat();
      cv.approxPolyDP(hull, approx, eps * len, true);
      const n = approx.rows;
      let q: Quad | null = null;
      if (n === 4) {
        const pts: Pt[] = [];
        for (let k = 0; k < 4; k++) pts.push({ x: approx.data32S[k * 2], y: approx.data32S[k * 2 + 1] });
        q = order(pts);
      }
      approx.delete();
      if (n === 4) return q && sheetLike(q) ? q : null;
      if (n < 4) return null;
    }
    return null;
  } finally {
    hull.delete();
  }
}

/**
 * **Trägt der Rand?** Anteil der Stellen entlang der vier Seiten, an denen es innen um
 * `EDGE_CONTRAST` heller ist als aussen (je 6 px senkrecht zur Seite); 0, wenn eine Seite
 * weniger als `SIDE_SUPPORT` trägt. Wo «aussen» nicht mehr im Bild liegt, wird nicht gezählt;
 * liegt eine ganze Seite auf dem Bildrand, ist es 0 – dort ist kein Rand zu sehen, und ein
 * Blatt, das hinausragt, hätte ohnehin nicht seine Ecken.
 */
function support(img: { data: Uint8Array; width: number; height: number }, q: Quad): number {
  const cx = (q[0].x + q[1].x + q[2].x + q[3].x) / 4;
  const cy = (q[0].y + q[1].y + q[2].y + q[3].y) / 4;
  const at = (x: number, y: number) => {
    const ix = Math.round(x), iy = Math.round(y);
    return ix < 0 || iy < 0 || ix >= img.width || iy >= img.height ? null : img.data[iy * img.width + ix];
  };
  let good = 0, all = 0;
  for (let i = 0; i < 4; i++) {
    let sideGood = 0, sideAll = 0;
    const a = q[i], b = q[(i + 1) % 4];
    const len = Math.hypot(b.x - a.x, b.y - a.y) || 1;
    let nx = -(b.y - a.y) / len, ny = (b.x - a.x) / len;
    if (nx * (cx - a.x) + ny * (cy - a.y) < 0) { nx = -nx; ny = -ny; }   // zeigt nach innen
    for (let t = 0.1; t <= 0.9; t += 0.04) {
      const x = a.x + (b.x - a.x) * t, y = a.y + (b.y - a.y) * t;
      const inner = at(x + nx * 6, y + ny * 6), outer = at(x - nx * 6, y - ny * 6);
      if (outer === null || inner === null) continue;
      sideAll++;
      if (inner - outer >= EDGE_CONTRAST) sideGood++;
    }
    if (sideAll < 5 || sideGood < SIDE_SUPPORT * sideAll) return 0;
    good += sideGood; all += sideAll;
  }
  return all >= 20 ? good / all : 0;
}

/** Die längste Kante eines Blatts in Pixeln – A4 zu 300 dpi; vergrössert wird nie. */
const MAX_SIDE = 3508;
/** So nah am Verhältnis A4 (hoch oder quer) IST es A4: schräg fotografiert misst man die Seiten nur ungefähr. */
const NEAR_A4 = 0.1;

/** Die Grösse des gerade gezogenen Blatts – aus seinen Seitenlängen, höchstens `max` px. */
export function sizeOf(q: Quad, max = MAX_SIDE): { width: number; height: number } {
  const d = (a: Pt, b: Pt) => Math.hypot(a.x - b.x, a.y - b.y);
  let w = Math.max(d(q[0], q[1]), d(q[3], q[2]));
  let h = Math.max(d(q[0], q[3]), d(q[1], q[2]));
  if (Math.abs(Math.max(w, h) / Math.max(1, Math.min(w, h)) / Math.SQRT2 - 1) <= NEAR_A4) {
    if (h >= w) w = h / Math.SQRT2; else h = w / Math.SQRT2;
  }
  const k = Math.min(1, max / Math.max(w, h, 1));
  return { width: Math.max(1, Math.round(w * k)), height: Math.max(1, Math.round(h * k)) };
}

/** ►► **Gerade ziehen** – das Blatt aus dem Bild, als eigene Pixel. ◄◄ */
export function warp(cv: Cv, px: Pixels, q: Quad, size = sizeOf(q)): Pixels {
  const { width, height } = size;
  const src = cv.matFromImageData(px);
  const dst = new cv.Mat();
  const from = cv.matFromArray(4, 1, cv.CV_32FC2, q.flatMap((p) => [p.x, p.y]));
  const to = cv.matFromArray(4, 1, cv.CV_32FC2, [0, 0, width, 0, width, height, 0, height]);
  const m = cv.getPerspectiveTransform(from, to);
  try {
    cv.warpPerspective(src, dst, m, new cv.Size(width, height), cv.INTER_LINEAR, cv.BORDER_REPLICATE);
    return { data: new Uint8ClampedArray(dst.data), width, height };
  } finally {
    src.delete(); dst.delete(); from.delete(); to.delete(); m.delete();
  }
}

/** Eine Kachel für das Licht: so viele davon hat die lange Kante des Blatts. */
const CELLS = 48;
/** So hell wird das Papier (0–255), und höchstens so viel heller wird eine Stelle. */
const PAPER = 245, MAX_GAIN = 2.2;
/** Dunkler als dieser Anteil des Papiers ist es kein Schatten, sondern gedruckt (ein Balken, ein Foto). */
const PRINTED = 0.55;

/**
 * ►► **Schatten aufhellen** – das Papier überall gleich hell, die Farben bleiben. ◄◄
 *
 * Je Kachel das hellste Zehntel = das Papier dort. Gedrucktes (dunkler als `PRINTED`) und kleine Lücken füllt die
 * Umgebung, dann wird geglättet; jede Stelle wird um dasselbe Mass für Rot, Grün und Blau heller, nie dunkler. Ein dunkles
 * Bild ohne Papier bleibt, wie es ist.
 */
export function lift(px: Pixels): Pixels {
  const { width: w, height: h, data } = px;
  const cell = Math.max(8, Math.ceil(Math.max(w, h) / CELLS));
  const gw = Math.ceil(w / cell), gh = Math.ceil(h / cell);
  const light = paperLight(px, cell, gw, gh);
  const paper = [...light].sort((a, b) => a - b)[Math.floor(light.length * 0.8)];
  if (paper < 90) return px;
  const known = light.map((v) => (v < paper * PRINTED ? 0 : v));
  const map = blurred(closed(filled(known, gw, gh, paper), gw, gh), gw, gh, 1).map((v) => Math.min(MAX_GAIN, Math.max(1, PAPER / v)));
  const out = new Uint8ClampedArray(data.length);
  for (let y = 0; y < h; y++) {
    const gy = Math.min(gh - 1, Math.max(0, (y + 0.5) / cell - 0.5)), y0 = Math.floor(gy), y1 = Math.min(gh - 1, y0 + 1), fy = gy - y0;
    for (let x = 0; x < w; x++) {
      const gx = Math.min(gw - 1, Math.max(0, (x + 0.5) / cell - 0.5)), x0 = Math.floor(gx), x1 = Math.min(gw - 1, x0 + 1), fx = gx - x0;
      const k = (map[y0 * gw + x0] * (1 - fx) + map[y0 * gw + x1] * fx) * (1 - fy)
        + (map[y1 * gw + x0] * (1 - fx) + map[y1 * gw + x1] * fx) * fy;
      const i = (y * w + x) * 4;
      out[i] = data[i] * k; out[i + 1] = data[i + 1] * k; out[i + 2] = data[i + 2] * k; out[i + 3] = 255;
    }
  }
  return { data: out, width: w, height: h };
}

/** Je Kachel die Helligkeit, die neun von zehn Stellen nicht überschreiten – das Papier zwischen der Schrift. */
function paperLight({ data, width: w, height: h }: Pixels, cell: number, gw: number, gh: number): Float32Array {
  const step = Math.max(1, Math.floor(cell / 16));
  const out = new Float32Array(gw * gh);
  for (let gy = 0; gy < gh; gy++) {
    for (let gx = 0; gx < gw; gx++) {
      const seen = new Uint32Array(256);
      let n = 0;
      for (let y = gy * cell; y < Math.min(h, (gy + 1) * cell); y += step) {
        for (let x = gx * cell; x < Math.min(w, (gx + 1) * cell); x += step) {
          const i = (y * w + x) * 4;
          seen[Math.round(data[i] * 0.3 + data[i + 1] * 0.59 + data[i + 2] * 0.11)]++; n++;
        }
      }
      let v = 255;
      for (let left = n * 0.1; v > 0 && (left -= seen[v]) > 0; v--);
      out[gy * gw + gx] = v;
    }
  }
  return out;
}

/** Je Stelle der grösste bzw. kleinste Wert im Umkreis `r`. */
function extreme(src: Float32Array, w: number, h: number, r: number, pick: (a: number, b: number) => number): Float32Array {
  return src.map((_, i) => {
    const x = i % w, y = Math.floor(i / w);
    let v = src[i];
    for (let b = Math.max(0, y - r); b <= Math.min(h - 1, y + r); b++) {
      for (let a = Math.max(0, x - r); a <= Math.min(w - 1, x + r); a++) v = pick(v, src[b * w + a]);
    }
    return v;
  });
}

/** Kleine dunkle Stellen (dichte Schrift, eine Linie) mit ihrer Umgebung füllen. */
const closed = (src: Float32Array, w: number, h: number) => extreme(extreme(src, w, h, 2, Math.max), w, h, 2, Math.min);

/** Lücken (0) von ihrem Rand her füllen; ganz ohne Rand gilt `fallback`. */
function filled(src: Float32Array, w: number, h: number, fallback: number): Float32Array {
  let now = src;
  for (let round = 0; round < w + h && now.includes(0); round++) {
    const wide = extreme(now, w, h, 1, Math.max);
    now = now.map((v, i) => v || wide[i]);
  }
  return now.map((v) => v || fallback);
}

/** So oft hintereinander muss das Blatt ruhig liegen, bis es von selbst aufnimmt (≈ 1.5 s). */
const STEADY = 6;
/** «Ruhig» heisst: keine Ecke bewegt sich um mehr als diesen Anteil der Bildbreite. */
const STILL = 0.02;
/** Kleiner im Bild (längste Seite des Blatts zur längsten des Bilds) wird es unscharf: dann nur von Hand. */
const NEAR = 0.5;
/** Ab hier ist es noch dasselbe Blatt (gemessen: dasselbe ab 0.77, ein anderes bis 0.59). Dasselbe Formular, anders ausgefüllt,
 *  liegt auch darüber: das nimmt man von Hand auf, und die Anzeige sagt es. */
export const SAME = 0.68;

/** Was der Auslöser sich merkt. */
export interface Watch { last: Quad | null; steady: number }
export const WATCH: Watch = { last: null, steady: 0 };
/** Was gerade zu sagen ist: kein Blatt · zu weit weg · gleich so weit · schon aufgenommen · jetzt. */
export type Seen = 'none' | 'far' | 'hold' | 'taken' | 'fire';

/**
 * ►► **Wann der Scanner von selbst aufnimmt**: das Blatt ist gross genug im Bild, liegt ruhig und ist nicht das
 * eben aufgenommene. ◄◄ `isTaken` wird erst gefragt, wenn es ruhig liegt (der Vergleich kostet Zeit).
 */
export function watch(w: Watch, found: Quad | null, width: number, height: number, isTaken: (q: Quad) => boolean): [Watch, Seen] {
  if (!found) return [WATCH, 'none'];
  const steady = w.last && moved(found, w.last, width) < STILL ? w.steady + 1 : 0;
  const { width: a, height: b } = sizeOf(found);
  if (Math.max(a, b) < NEAR * Math.max(width, height)) return [{ last: found, steady: 0 }, 'far'];
  if (steady < STEADY) return [{ last: found, steady }, 'hold'];
  // Schon aufgenommen: der Zähler bleibt voll – liegt ein anderes Blatt da, geht es gleich weiter, sobald es ruhig ist.
  return isTaken(found) ? [{ last: found, steady: STEADY - 1 }, 'taken'] : [WATCH, 'fire'];
}

/** So klein wird ein Blatt für den Vergleich – gross genug, dass sich zwei Textseiten unterscheiden. */
const LOOK = { width: 120, height: 170 };

/** ►► **Wie ein Blatt aussieht** – gerade gezogen, klein, ohne Licht und Schatten (je Stelle die Abweichung von ihrer
 *  Umgebung). Damit lässt sich fragen, ob es noch dasselbe ist, auch wenn das Telefon inzwischen anders steht. ◄◄ */
export function look(cv: Cv, px: Pixels, q: Quad): Float32Array {
  const { width: w, height: h } = LOOK;
  const flat = warp(cv, px, q, LOOK).data;
  const g = new Float32Array(w * h);
  for (let i = 0; i < g.length; i++) g[i] = flat[i * 4] + flat[i * 4 + 1] + flat[i * 4 + 2];
  const near = blurred(g, w, h, 1), around = blurred(g, w, h, 6);
  for (let i = 0; i < g.length; i++) g[i] = near[i] - around[i];
  return g;
}

/** Ein Mittelwert je Stelle über `r` Pixel in jede Richtung (zwei Durchgänge, am Rand über weniger). */
function blurred(src: Float32Array, w: number, h: number, r: number): Float32Array {
  const pass = (from: Float32Array, step: number, line: number, n: number, lines: number) => {
    const out = new Float32Array(from.length);
    for (let l = 0; l < lines; l++) {
      for (let i = 0; i < n; i++) {
        let sum = 0, k = 0;
        for (let j = Math.max(0, i - r); j <= Math.min(n - 1, i + r); j++) { sum += from[l * line + j * step]; k++; }
        out[l * line + i * step] = sum / k;
      }
    }
    return out;
  };
  return pass(pass(src, 1, w, w, h), w, 1, h, w);
}

/** Weniger Zeichnung als das: eine leere Seite. */
const BLANK = 5;

/** Wie ähnlich zwei Blätter sind: 1 = gleich, 0 = nichts gemeinsam. Bis zu drei Pixel verschoben zählt nicht (die Ecken
 *  sitzen nie zweimal gleich), der Rand auch nicht. */
export function alike(a: Float32Array, b: Float32Array): number {
  const { width: w, height: h } = LOOK;
  const size = (m: Float32Array) => Math.sqrt(m.reduce((sum, v) => sum + v * v, 0) / m.length);
  if (size(a) < BLANK && size(b) < BLANK) return 1;         // zwei leere Seiten: da ist nur Rauschen zu vergleichen
  let best = 0;
  for (let dy = -3; dy <= 3; dy++) {
    for (let dx = -3; dx <= 3; dx++) {
      let ab = 0, aa = 1, bb = 1;
      for (let y = 6; y < h - 6; y++) {
        for (let x = 6; x < w - 6; x++) {
          const p = a[y * w + x], q = b[(y + dy) * w + x + dx];
          ab += p * q; aa += p * p; bb += q * q;
        }
      }
      best = Math.max(best, ab / Math.sqrt(aa * bb));
    }
  }
  return best;
}

/**
 * **OpenCV laden** – einmal, erst wenn gescannt wird (~10 MB, `scripts/vendor-opencv.mjs`).
 *
 * Das Modul von OpenCV.js ist selbst «thenable»: wer es als Wert einer Promise auflöst, löst
 * es endlos weiter auf (die Seite hängt). Darum kommt es verpackt (`{ cv }`) zurück, und
 * bereit ist es, sobald `cv.Mat` da ist – nachgesehen, nicht auf ein Ereignis gewartet.
 */
/** Wo OpenCV liegt – die Version im Namen (Cache); derselbe Name in `scripts/vendor-opencv.mjs`. */
const OPENCV = '/vendor/opencv-4.12.0-release.1.js';

let loading: Promise<{ cv: Cv }> | null = null;
export function loadCv(src = OPENCV, waitMs = 30000): Promise<{ cv: Cv }> {
  if (loading) return loading;
  loading = new Promise<{ cv: Cv }>((resolve, reject) => {
    const w = window as unknown as { cv?: Cv };
    const started = Date.now();
    const poll = () => {
      if (w.cv?.Mat) { resolve({ cv: w.cv }); return; }
      if (Date.now() - started > waitMs) { loading = null; reject(new Error('OpenCV startet nicht')); return; }
      setTimeout(poll, 50);
    };
    if (w.cv) { poll(); return; }
    const s = document.createElement('script');
    s.src = src;
    s.async = true;
    s.onload = poll;
    s.onerror = () => { loading = null; reject(new Error('OpenCV lässt sich nicht laden')); };
    document.head.appendChild(s);
  });
  return loading;
}
