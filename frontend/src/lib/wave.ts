/**
 * ►►► **Die Wölbung – EIN Kern für jede Fläche, die aus einem Rand fliesst** (U56–U61). ◄◄◄
 *
 * Das Menü der Website (rechts), die Liste des ERP am Handy (links) und das «+» (unten): in Ruhe eine kleine Wölbung
 * am Rand, beim Ziehen fliesst sie zur Fläche und färbt sich von ihrer Ruhefarbe nach Weiss. **Ein Tipp genügt immer**,
 * Ziehen ist die Zugabe. Ohne React und ohne Nachbarn, damit die Website ihn ebenso einbindet (`website/src/scripts`).
 *
 * Das Gerüst liefert der Aufrufer (`WAVE_PARTS`), Farben sind seine CSS-Variablen `--wave-ink`, `--wave-red`,
 * `--wave-paper`. Der Kern setzt an der Wurzel `data-wave` = `rest | moving | open`; sie liegt fest am Fenster und
 * nimmt selbst keine Zeiger an. Die Rechnung (`shape`) ist rein, Wächter `scripts/wave.test.mjs`.
 */
export type WaveSide = 'left' | 'right' | 'bottom';

export interface WaveOptions {
  side: WaveSide;
  /** Wie weit die Wölbung in Ruhe hereinragt; 0 = nicht zu sehen. */
  rest: number;
  /** Halbe Länge der Wölbung am Rand, in Ruhe. */
  half: number;
  /** Wo ihre Mitte liegt (entlang des Rands). */
  at: (along: number) => number;
  /** Wie weit die offene Fläche reicht (quer zum Rand; `along` = wie lang er ist). */
  size: (across: number, along: number) => number;
  /** **Offen nur ein Stück des Rands** (von, bis) – das «+» am PC: sie wächst aus der Wölbung in diese Breite,
   *  ohne nachzuschwingen, auf jedem Bildschirm gleich schnell. Ohne: der ganze Rand. */
  span?: (along: number) => [from: number, to: number] | null;
  /** Oben breit statt spitz – trägt mehrere Symbole. */
  plateau?: boolean;
  /** Ab diesem Abstand von der Mitte ist der Körper rot (`--wave-red`). */
  foot?: number;
  /** Vor dem Öffnen (auch beim Ziehen): was die Fläche zeigt, muss da sein. */
  onBegin?: () => void;
  onChange?: (open: boolean) => void;
  /** `true`: gerade nicht von Hand schliessbar (z. B. eine laufende Aufnahme) – `set(false)` des Aufrufers gilt immer. */
  hold?: () => boolean;
}

export interface Wave {
  readonly open: boolean;
  /** `from`: wohin der Fokus nach dem Schliessen zurückgeht. */
  set: (open: boolean, from?: HTMLElement | null) => void;
  /** Ein- oder ausblenden (0), bewegt – `still`: gleich da, ohne Bewegung. */
  rest: (px: number, still?: boolean) => void;
  /** Neu messen – z. B. wenn `size` jetzt etwas anderes sagt. */
  redraw: () => void;
  destroy: () => void;
}

/** Was in der Wurzel stehen muss. */
export const WAVE_PARTS = {
  scrim: '[data-wave-scrim]', body: '[data-wave-body]', foot: '[data-wave-foot]', sheet: '[data-wave-sheet]',
  grip: '[data-wave-grip]', icon: '[data-wave-icon]', close: '[data-wave-close]',
  /** Unten zieht nur, was so heisst: der Inhalt der Fläche scrollt senkrecht. */
  handle: '[data-wave-handle]',
} as const;

type Point = [across: number, along: number];
const STEPS = 72;
/** Ab hier löst sich die Fläche vom Rand und kommt mit. */
const DETACH = 70;
/** So weit gezogen, dass Loslassen umschaltet. */
export const PULL = 50;

const clamp = (x: number, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const smooth = (x: number) => { const t = clamp(x); return t * t * (3 - 2 * t); };
const smoother = (x: number) => { const t = clamp(x); return t * t * t * (t * (6 * t - 15) + 10); };

/** Die Höhe der Wölbung an der Stelle `s` (−1 … 1): durchgehend rund, an den Enden ohne Knick. */
export const round = (s: number) => (1 - s * s) ** 3;
/** Dieselbe Wölbung mit breitem Rücken – drei Symbole untereinander haben Platz. */
export const plateau = (s: number) => 1 - smoother((Math.abs(s) - 0.36) / 0.64);

export interface WaveShape {
  /** Wie weit offen, 0 … 1. */
  t: number;
  /** Wie weit umgefärbt, 0 … 1. */
  tint: number;
  /** Wie weit die Fläche vom Rand weg ist. */
  edge: number;
  /** Wie weit die Wölbung darüber hinausragt. */
  bulge: number;
  half: number;
  /** Wo ihre Mitte jetzt liegt. */
  at: number;
  outline: Point[];
  foot: Point[] | null;
}

/** ►► **Die Form bei `pull` Pixeln** – in Koordinaten vom Rand aus (`across` nach innen, `along` am Rand entlang). ◄◄ */
export function shape(o: { pull: number; rest: number; half: number; size: number; along: number; at: number;
  pad?: number; plateau?: boolean; foot?: number; span?: [number, number] | null }): WaveShape {
  const pad = o.pad ?? 0;
  const pull = Math.max(0, o.pull);
  const reach = Math.max(1, o.size - DETACH);
  const edge = pull < DETACH ? 0 : Math.min(o.size, ((pull - DETACH) * o.size) / reach);
  const t = clamp(pull / o.size);
  const extra = Math.max(0, Math.min(pull, o.size) - edge);
  const bulge = Math.max(0, lerp(o.rest + (o.rest ? pad : 0), 26, t) + extra + Math.min(0, o.pull));
  const half = lerp(o.half + pad * 0.7, 64, t) + extra * 0.7;
  const tint = smooth((t - 0.04) / 0.5);
  const turned = o.plateau ? smooth(t * 3) : 1;
  // Mit `span` geht sie in die Breite, bevor ihr Inhalt zu sehen ist (`paint`), und ihre Mitte wandert über die Fläche.
  const wide = o.span ? smooth(t / 0.4) : 1;
  const [first, last] = o.span ?? [0, o.along];
  const mid = o.span ? lerp(o.at, (first + last) / 2, wide) : o.at;
  const a = o.span ? Math.max(first, Math.min(mid - half, lerp(mid - half, first, wide))) : first;
  const b = o.span ? Math.min(last, Math.max(mid + half, lerp(mid + half, last, wide))) : last;
  const line: Point[] = Array.from({ length: STEPS + 1 }, (_, i) => {
    const s = (i / STEPS) * 2 - 1;
    return [edge + bulge * (o.plateau ? lerp(plateau(s), round(s), turned) : round(s)), mid + s * half];
  });
  const visible = bulge > 1 || edge > 0;
  const from = o.at + (o.foot ?? 0);
  return {
    t, tint, edge, bulge, half, at: mid,
    outline: visible ? [...corner(edge, a, a > 0 ? 1 : 0), ...line, ...corner(edge, b, b < o.along ? -1 : 0).reverse()] : [],
    foot: o.foot != null && visible && pull < DETACH
      ? [[-4, from], ...line.filter(([, w]) => w >= from), [-4, o.at + half]] : null,
  };
}

/** Eine Ecke der Fläche – 4 px rund (`--r`), wo sie frei steht (`inward` = wohin der Rand weitergeht), sonst gerade. */
function corner(edge: number, w: number, inward: -1 | 0 | 1): Point[] {
  const r = Math.min(4, edge);
  return inward && r > 0
    ? [[-4, w], [edge - r, w], [edge - r * 0.3, w + inward * r * 0.3], [edge, w + inward * r]]
    : [[-4, w], [edge, w]];
}

/** Von «vom Rand aus» auf die Fläche des Fensters. */
export function place([u, w]: Point, side: WaveSide, width: number, height: number): [x: number, y: number] {
  if (side === 'left') return [u, w];
  return side === 'right' ? [width - u, w] : [w, height - u];
}

const path = (pts: Point[], side: WaveSide, w: number, h: number) => (pts.length
  ? `M${pts.map((p) => place(p, side, w, h).map((n) => n.toFixed(1)).join(' ')).join('L')}Z` : '');

/** Eine feste Wölbung aus dem unteren Rand, `w` breit und `h` hoch – das «+» auf der Website, bevor sein Rahmen da ist. */
export const hump = (w: number, h: number) => path(
  shape({ pull: 0, rest: h, half: w / 2, size: w * 3, along: w, at: w / 2 }).outline, 'bottom', w, h);

/** Eine Bewegung in EINE Richtung; quer dazu gehört sie dem Scrollen. `begin` = false: nicht unsere. */
export function onPull(el: HTMLElement, axis: 'x' | 'y', on: {
  begin?: (dx: number, dy: number) => boolean | void; move: (dx: number, dy: number) => void;
  end: (dx: number, dy: number, cancelled: boolean) => void;
}): () => void {
  let from: { x: number; y: number; id: number } | null = null;
  let live = false;
  let swallow = false;
  // Gehört wird am Fenster, ab dem Drücken: eine schnelle Maus ist weg vom Griff, bevor er sie fängt.
  const hear = (yes: boolean) => {
    const f = yes ? 'addEventListener' : 'removeEventListener';
    window[f]('pointermove', move as EventListener);
    window[f]('pointerup', up as EventListener);
    window[f]('pointercancel', up as EventListener);
  };
  const drop = () => { from = null; hear(false); };
  const down = (e: PointerEvent) => {
    if (e.button || !e.isPrimary) return;
    hear(true);
    from = { x: e.clientX, y: e.clientY, id: e.pointerId };
    live = false;
    swallow = false;
  };
  const move = (e: PointerEvent) => {
    if (!from || e.pointerId !== from.id) return;
    // Die Taste ist längst los (ausserhalb des Fensters): zu Ende, ohne dass etwas geschieht.
    if (!e.buttons) { up(e); return; }
    const dx = e.clientX - from.x;
    const dy = e.clientY - from.y;
    if (!live) {
      const [main, cross] = axis === 'x' ? [Math.abs(dx), Math.abs(dy)] : [Math.abs(dy), Math.abs(dx)];
      if (cross > 10 && cross > main) { drop(); return; }
      if (main < 6) return;
      if (on.begin?.(dx, dy) === false) { drop(); return; }
      live = true;
      on.move(dx, dy);
      el.setPointerCapture(e.pointerId);
      return;
    }
    on.move(dx, dy);
  };
  const up = (e: PointerEvent) => {
    if (!from || e.pointerId !== from.id) return;
    const { x, y } = from;
    drop();
    if (!live) return;
    live = false;
    swallow = e.type === 'pointerup';
    on.end(e.clientX - x, e.clientY - y, e.type !== 'pointerup');
  };
  // Nach einem Zug ist das kein Klick auf das, was unter dem Finger liegt.
  const click = (e: Event) => { if (swallow) { swallow = false; e.preventDefault(); e.stopPropagation(); } };
  const still = (e: Event) => e.preventDefault();
  el.addEventListener('pointerdown', down);
  el.addEventListener('click', click, true);
  el.addEventListener('dragstart', still);
  return () => {
    drop();
    el.removeEventListener('pointerdown', down);
    el.removeEventListener('click', click, true);
    el.removeEventListener('dragstart', still);
  };
}

/** Eine Feder in Millisekunden, die nie überschwingt – nach rund 0,4 s steht sie. Zurück kommt Ort und Tempo (px je ms). */
export function settle(at: number, speed: number, goal: number, ms: number): [number, number] {
  const k = 0.013;
  const off = at - goal;
  const push = (speed + k * off) * ms;
  const fade = Math.exp(-k * ms);
  return [goal + (off + push) * fade, (speed - k * push) * fade];
}

const css = (el: HTMLElement | SVGElement, s: Record<string, string>) => {
  for (const [k, v] of Object.entries(s)) el.style.setProperty(k, v);
};
const mix = (from: string, k: number) => `color-mix(in srgb, var(--wave-paper) ${(k * 100).toFixed(1)}%, var(${from}))`;

/** Was sich nie ändert, steht einmal hier – nicht in zwei Stylesheets. */
function dress(p: Parts, side: WaveSide): void {
  css(p.root, { position: 'fixed', 'pointer-events': 'none', overflow: 'clip' });
  css(p.scrim, { position: 'absolute', inset: '0', opacity: '0', background: 'var(--wave-ink)' });
  css(p.svg, { position: 'absolute', inset: '0', width: '100%', height: '100%', 'pointer-events': 'none' });
  css(p.sheet, { position: 'absolute', overflow: 'hidden', 'pointer-events': 'auto',
    ...(side === 'bottom' ? { left: '0', right: '0', bottom: '0' } : { top: '0', bottom: '0', [side]: '0', 'touch-action': 'pan-y' }) });
  css(p.grip, { position: 'absolute', left: '0', top: '0', width: '56px', height: '56px', 'pointer-events': 'auto',
    display: 'grid', 'place-items': 'center', 'touch-action': 'none' });
  for (const i of [p.icon, p.close]) css(i, { 'grid-area': '1 / 1', display: 'grid', 'place-items': 'center' });
}

interface Parts {
  root: HTMLElement; scrim: HTMLElement; svg: SVGElement; body: SVGElement; foot: SVGElement | null;
  sheet: HTMLElement; grip: HTMLElement; icon: HTMLElement; close: HTMLElement;
}
function partsOf(root: HTMLElement): Parts {
  const get = <T extends Element>(sel: string): T => {
    const el = root.querySelector<T>(sel);
    if (!el) throw new Error(`Wölbung: ${sel} fehlt.`);
    return el;
  };
  const body = get<SVGElement>(WAVE_PARTS.body);
  return { root, body, svg: body.closest('svg') as SVGElement, foot: root.querySelector<SVGElement>(WAVE_PARTS.foot),
    scrim: get(WAVE_PARTS.scrim), sheet: get(WAVE_PARTS.sheet), grip: get(WAVE_PARTS.grip),
    icon: get(WAVE_PARTS.icon), close: get(WAVE_PARTS.close) };
}

/** Zeichnet einen Stand – die eine Stelle, die ins Dokument schreibt. */
function paint(p: Parts, o: WaveOptions, at: { pull: number; rest: number; pad: number; open: boolean }): void {
  const w = p.root.clientWidth;
  const h = p.root.clientHeight;
  if (!w || !h) return;
  const [across, along] = o.side === 'bottom' ? [h, w] : [w, h];
  const size = o.size(across, along);
  const span = o.span?.(along);
  const s = shape({ ...at, half: o.half, size, along, at: o.at(along), plateau: o.plateau, foot: o.foot, span });
  p.body.setAttribute('d', path(s.outline, o.side, w, h));
  p.body.style.fill = mix('--wave-ink', s.tint);
  if (p.foot) {
    p.foot.setAttribute('d', s.foot ? path(s.foot, o.side, w, h) : '');
    css(p.foot, { fill: mix('--wave-red', s.tint), opacity: String(clamp(1 - Math.max(0, at.pull) / DETACH)) });
  }
  const bottom = o.side === 'bottom';
  const away = (size - s.edge) * (o.side === 'left' ? -1 : 1);
  css(p.sheet, { [bottom ? 'height' : 'width']: `${size}px`, transform: `translate${bottom ? 'Y' : 'X'}(${away}px)`,
    visibility: s.edge > 0 ? 'visible' : 'hidden', opacity: String(clamp((s.edge / size) * 2 - 0.5)) });
  if (o.span) css(p.sheet, span ? { left: `${span[0]}px`, right: 'auto', width: `${span[1] - span[0]}px` } : { left: '0', right: '0', width: 'auto' });
  const depth = bottom && s.edge === 0 ? s.bulge - lerp(22, s.bulge / 2, s.tint) : s.bulge / 2;
  const [x, y] = place([s.edge + depth, s.at], o.side, w, h);
  // Ruhend fängt er nur, wo man ihn sieht – sonst nähme er dem Inhalt daneben die Berührung weg.
  const over = !bottom && !at.open && at.pull <= 1 ? Math.max(0, 28 - s.bulge / 2) : 0;
  css(p.grip, { 'clip-path': over ? `inset(0 ${o.side === 'left' ? over : 0}px 0 ${o.side === 'left' ? 0 : over}px)` : 'none',
    transform: `translate(${x - 28}px, ${y - 28}px)`, opacity: s.bulge > 1 ? '1' : '0',
    // Unterwegs flacht die Wölbung kurz ganz ab – verborgen verlöre der Griff dabei den Fokus.
    visibility: s.bulge > 1 || at.rest > 1 || at.open ? 'visible' : 'hidden',
    color: `color-mix(in srgb, var(--wave-ink) ${(s.tint * 100).toFixed(1)}%, var(--wave-paper))` });
  css(p.icon, { opacity: String(1 - s.tint), transform: `rotate(${s.tint * 90}deg) scale(${1 - s.tint * 0.4})` });
  css(p.close, { opacity: String(s.tint), transform: `rotate(${(s.tint - 1) * 90}deg)` });
  css(p.scrim, { opacity: String((s.edge / size) * 0.36), 'pointer-events': at.open ? 'auto' : 'none' });
  p.root.dataset.wave = at.open ? 'open' : at.pull > 1 ? 'moving' : 'rest';
}

export function createWave(root: HTMLElement, o: WaveOptions): Wave {
  const p = partsOf(root);
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)');
  let pull = 0;
  let speed = 0;
  let goal = 0;
  let rest = o.rest;
  let pad = 0;
  let open = false;
  let back: HTMLElement | null = null;
  let frame = 0;
  let restFrame = 0;
  const size = () => (o.side === 'bottom' ? o.size(root.clientHeight, root.clientWidth) : o.size(root.clientWidth, root.clientHeight));
  const draw = () => paint(p, o, { pull, rest, pad, open });
  const measure = () => {
    pad = o.side === 'bottom' ? parseFloat(getComputedStyle(root).paddingBottom) || 0 : 0;
    if (open) { goal = size(); if (!frame) pull = goal; }
    draw();
  };
  let before = 0;
  const step = (now: number) => {
    if (o.span?.(root.clientWidth)) {
      [pull, speed] = settle(pull, speed, goal, before ? Math.min(now - before, 32) : 16);
      before = now;
    } else {
      speed = (speed + (goal - pull) * 0.15) * 0.7;
      pull += speed;
    }
    const there = Math.abs(goal - pull) < 0.4 && Math.abs(speed) < 0.4;
    if (there) { pull = goal; speed = 0; }
    frame = there ? 0 : requestAnimationFrame(step);
    draw();
  };
  const go = () => {
    cancelAnimationFrame(frame);
    before = 0;
    if (calm.matches) { frame = 0; pull = goal; speed = 0; draw(); } else frame = requestAnimationFrame(step);
  };
  const set = (next: boolean, from?: HTMLElement | null) => {
    const changed = next !== open;
    if (next && changed) { o.onBegin?.(); back = from ?? null; }
    open = next;
    goal = next ? size() : 0;
    p.sheet.inert = !next;
    p.grip.setAttribute('aria-expanded', String(next));
    go();
    if (!changed) return;
    o.onChange?.(next);
    if (!next && root.contains(document.activeElement)) (back ?? p.grip).focus({ preventScroll: true });
  };
  const held = () => o.hold?.() ?? false;
  const inward = (dx: number, dy: number) => (o.side === 'left' ? dx : o.side === 'right' ? -dx : -dy);
  let start = 0;
  const pulling = {
    begin: () => {
      cancelAnimationFrame(frame);
      frame = 0;
      speed = 0;
      start = pull;
      if (!open) o.onBegin?.();
    },
    move: (dx: number, dy: number) => { pull = clamp(start + inward(dx, dy), -8, size()); draw(); },
    end: (dx: number, dy: number, cancelled: boolean) => {
      const d = cancelled ? 0 : inward(dx, dy);
      set(open ? d > -PULL || held() : d > PULL, open ? back : p.grip);
    },
  };
  const axis = o.side === 'bottom' ? 'y' : 'x';
  const outward = { ...pulling, begin: (dx: number, dy: number) => (open && inward(dx, dy) < 0 ? pulling.begin() : false) };
  const stops = [
    onPull(p.grip, axis, pulling),
    ...(o.side === 'bottom' ? [...root.querySelectorAll<HTMLElement>(WAVE_PARTS.handle)] : [p.sheet])
      .map((el) => onPull(el, axis, outward)),
  ];
  const tap = () => { if (!open || !held()) set(!open, p.grip); };
  const shut = () => { if (!held()) set(false); };
  // Was ein Escape schon selbst verbraucht hat (eine Liste, ein Dialog), schliesst hier nichts mehr.
  const esc = (e: KeyboardEvent) => {
    if (e.key === 'Escape' && open && !e.defaultPrevented && root.contains(document.activeElement)) shut();
  };
  p.grip.addEventListener('click', tap);
  p.scrim.addEventListener('click', shut);
  root.addEventListener('keydown', esc);
  const seen = new ResizeObserver(measure);
  dress(p, o.side);
  root.hidden = false;
  p.sheet.inert = true;
  p.grip.setAttribute('aria-expanded', 'false');
  measure();
  seen.observe(root);
  return {
    get open() { return open; },
    set,
    redraw: measure,
    rest: (px, still = false) => {
      cancelAnimationFrame(restFrame);
      const from = rest;
      const t0 = performance.now();
      const tick = (now: number) => {
        const k = still || calm.matches ? 1 : clamp((now - t0) / 280);
        rest = lerp(from, px, 1 - (1 - k) ** 3);
        draw();
        if (k < 1) restFrame = requestAnimationFrame(tick);
      };
      tick(t0);
    },
    destroy: () => {
      cancelAnimationFrame(frame);
      cancelAnimationFrame(restFrame);
      seen.disconnect();
      stops.forEach((s) => s());
      p.grip.removeEventListener('click', tap);
      p.scrim.removeEventListener('click', shut);
      root.removeEventListener('keydown', esc);
    },
  };
}
