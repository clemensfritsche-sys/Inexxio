/**
 * ►►► **Die Wölbung – EIN Kern für jede Fläche, die aus einem Rand fliesst** (U56–U61). ◄◄◄
 *
 * Das Menü der Website und das «+» (rechts), die Liste des ERP am Handy (links): in Ruhe eine kleine Wölbung
 * am Rand, beim Ziehen fliesst sie zur Fläche und färbt sich von ihrer Ruhefarbe nach Weiss. **Ein Tipp genügt immer**,
 * Ziehen ist die Zugabe. Ohne React und ohne Nachbarn, damit die Website ihn ebenso einbindet (`website/src/scripts`).
 *
 * Das Gerüst liefert der Aufrufer (`WAVE_PARTS`), Farben sind seine CSS-Variablen `--wave-ink`, `--wave-red`,
 * `--wave-paper`. Der Kern setzt an der Wurzel `data-wave` = `rest | moving | open`; sie liegt fest am Fenster und
 * nimmt selbst keine Zeiger an. Die Rechnung (`shape`) ist rein, Wächter `scripts/wave.test.mjs`.
 */
export type WaveSide = 'left' | 'right';

export interface WaveOptions {
  side: WaveSide;
  /** Wie weit die Wölbung in Ruhe hereinragt; 0 = nicht zu sehen. */
  rest: number;
  /** Halbe Länge der Wölbung am Rand, in Ruhe. */
  half: number;
  /** Wo ihre Mitte liegt (entlang des Rands). */
  at: (along: number) => number;
  /** Wie weit die offene Fläche reicht. */
  size: (across: number) => number;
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
  /** `from`: wohin der Fokus nach dem Schliessen zurückgeht; `still`: gleich da, ohne Bewegung. */
  set: (open: boolean, from?: HTMLElement | null, still?: boolean) => void;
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
  outline: Point[];
  foot: Point[] | null;
}

/** ►► **Die Form bei `pull` Pixeln** – in Koordinaten vom Rand aus (`across` nach innen, `along` am Rand entlang). ◄◄ */
export function shape(o: { pull: number; rest: number; half: number; size: number; along: number; at: number;
  plateau?: boolean; foot?: number }): WaveShape {
  const pull = Math.max(0, o.pull);
  const reach = Math.max(1, o.size - DETACH);
  const edge = pull < DETACH ? 0 : Math.min(o.size, ((pull - DETACH) * o.size) / reach);
  const t = clamp(pull / o.size);
  const extra = Math.max(0, Math.min(pull, o.size) - edge);
  const bulge = Math.max(0, lerp(o.rest, 26, t) + extra + Math.min(0, o.pull));
  const half = lerp(o.half, 64, t) + extra * 0.7;
  const tint = smooth((t - 0.04) / 0.5);
  const turned = o.plateau ? smooth(t * 3) : 1;
  const line: Point[] = Array.from({ length: STEPS + 1 }, (_, i) => {
    const s = (i / STEPS) * 2 - 1;
    return [edge + bulge * (o.plateau ? lerp(plateau(s), round(s), turned) : round(s)), o.at + s * half];
  });
  const visible = bulge > 1 || edge > 0;
  const from = o.at + (o.foot ?? 0);
  return {
    t, tint, edge, bulge, half,
    outline: visible ? [[-4, 0], [edge, 0], ...line, [edge, o.along], [-4, o.along]] : [],
    foot: o.foot != null && visible && pull < DETACH
      ? [[-4, from], ...line.filter(([, w]) => w >= from), [-4, o.at + half]] : null,
  };
}

/** Von «vom Rand aus» auf die Fläche des Fensters. */
export const place = ([u, w]: Point, side: WaveSide, width: number): [x: number, y: number] => [side === 'left' ? u : width - u, w];

const path = (pts: Point[], side: WaveSide, w: number) => (pts.length
  ? `M${pts.map((p) => place(p, side, w).map((n) => n.toFixed(1)).join(' ')).join('L')}Z` : '');

/**
 * **Das «+»: rechts am Rand, unter dem Daumen** – im ERP (`capture/plus`) und auf der Website (`website/src/scripts/capture.ts`)
 * dieselbe Form an derselben Stelle: tiefer als die Liste links (60 %), damit nie beide dieselbe Zeile zusammendrücken, und
 * auf der Website unter dem Körper mit Menü und Anrufen (52 %).
 */
export const PLUS = { side: 'right', rest: 43, half: 66, size: (w: number) => Math.min(w - 44, 460),
  at: (h: number) => Math.min(Math.max(h * 0.8, h * 0.52 + 210), h - 76) } as const;

/** Bedient gerade jemand mit der Tastatur? Eine Bildschirmtastatur kennt weder Tab noch Escape. */
let keys = false;
let listening = false;
function listen(): void {
  if (listening) return;
  listening = true;
  window.addEventListener('keydown', (e) => { if (e.key === 'Tab' || e.key === 'Escape') keys = true; }, true);
  window.addEventListener('pointerdown', () => { keys = false; }, true);
}
/**
 * **Der Fokus geht zurück an den Griff** – seinen Rahmen zeigt er nur, wer mit der Tastatur bedient. Safari zeigt ihn sonst
 * auch nach einem Wisch: ein Viereck um das Zeichen.
 */
export function focusBack(el: HTMLElement): void {
  if (!keys) {
    el.style.outline = 'none';
    const again = () => {
      el.style.removeProperty('outline');
      el.removeEventListener('blur', again);
      el.removeEventListener('keydown', again);
    };
    el.addEventListener('blur', again);
    el.addEventListener('keydown', again);
  }
  el.focus({ preventScroll: true });
}

/** Eine Bewegung in EINE Richtung; quer dazu gehört sie dem Scrollen. `begin` = false: nicht unsere. */
export function onPull(el: HTMLElement, axis: 'x' | 'y', on: {
  begin?: (dx: number, dy: number, mouse: boolean) => boolean | void; move: (dx: number, dy: number) => void;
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
      if (on.begin?.(dx, dy, e.pointerType === 'mouse') === false) { drop(); return; }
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

const css = (el: HTMLElement | SVGElement, s: Record<string, string>) => {
  for (const [k, v] of Object.entries(s)) el.style.setProperty(k, v);
};
const mix = (from: string, k: number) => `color-mix(in srgb, var(--wave-paper) ${(k * 100).toFixed(1)}%, var(${from}))`;

/** Was sich nie ändert, steht einmal hier – nicht in zwei Stylesheets. */
function dress(p: Parts, side: WaveSide): void {
  css(p.root, { position: 'fixed', 'pointer-events': 'none', overflow: 'clip' });
  css(p.scrim, { position: 'absolute', inset: '0', opacity: '0', background: 'var(--wave-ink)' });
  css(p.svg, { position: 'absolute', inset: '0', width: '100%', height: '100%', 'pointer-events': 'none' });
  // Eine helle Haarlinie hebt jede Wölbung von dunklen Fotos und gleichfarbigen Knöpfen ab – auf Weiss sieht man sie nicht.
  css(p.body, { stroke: 'rgba(255, 255, 255, 0.6)', 'stroke-width': '1' });
  css(p.sheet, { position: 'absolute', overflow: 'hidden', 'pointer-events': 'auto',
    top: '0', bottom: '0', [side]: '0', 'touch-action': 'pan-y' });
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
function paint(p: Parts, o: WaveOptions, at: { pull: number; rest: number; open: boolean }): void {
  const w = p.root.clientWidth;
  const h = p.root.clientHeight;
  if (!w || !h) return;
  const size = o.size(w);
  const s = shape({ ...at, half: o.half, size, along: h, at: o.at(h), plateau: o.plateau, foot: o.foot });
  p.body.setAttribute('d', path(s.outline, o.side, w));
  p.body.style.fill = mix('--wave-ink', s.tint);
  if (p.foot) {
    p.foot.setAttribute('d', s.foot ? path(s.foot, o.side, w) : '');
    css(p.foot, { fill: mix('--wave-red', s.tint), opacity: String(clamp(1 - Math.max(0, at.pull) / DETACH)) });
  }
  const away = (size - s.edge) * (o.side === 'left' ? -1 : 1);
  css(p.sheet, { width: `${size}px`, transform: `translateX(${away}px)`,
    visibility: s.edge > 0 ? 'visible' : 'hidden', opacity: String(clamp((s.edge / size) * 2 - 0.5)) });
  const [x, y] = place([s.edge + s.bulge / 2, o.at(h)], o.side, w);
  // Ruhend fängt er nur, wo man ihn sieht – sonst nähme er dem Inhalt daneben die Berührung weg.
  const over = !at.open && at.pull <= 1 ? Math.max(0, 28 - s.bulge / 2) : 0;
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
  listen();
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)');
  let pull = 0;
  let speed = 0;
  let goal = 0;
  let rest = o.rest;
  let open = false;
  let back: HTMLElement | null = null;
  let frame = 0;
  let restFrame = 0;
  const size = () => o.size(root.clientWidth);
  const draw = () => paint(p, o, { pull, rest, open });
  const measure = () => {
    if (open) { goal = size(); if (!frame) pull = goal; }
    draw();
  };
  const step = () => {
    speed = (speed + (goal - pull) * 0.15) * 0.7;
    pull += speed;
    const there = Math.abs(goal - pull) < 0.4 && Math.abs(speed) < 0.4;
    if (there) { pull = goal; speed = 0; }
    frame = there ? 0 : requestAnimationFrame(step);
    draw();
  };
  const go = (still = false) => {
    cancelAnimationFrame(frame);
    if (still || calm.matches) { frame = 0; pull = goal; speed = 0; draw(); } else frame = requestAnimationFrame(step);
  };
  const set = (next: boolean, from?: HTMLElement | null, still = false) => {
    const changed = next !== open;
    if (next && changed) { o.onBegin?.(); back = from ?? null; }
    open = next;
    goal = next ? size() : 0;
    p.sheet.inert = !next;
    p.grip.setAttribute('aria-expanded', String(next));
    go(still);
    if (!changed) return;
    o.onChange?.(next);
    if (!next && root.contains(document.activeElement)) focusBack(back ?? p.grip);
  };
  const held = () => o.hold?.() ?? false;
  const inward = (dx: number) => (o.side === 'left' ? dx : -dx);
  let start = 0;
  const pulling = {
    begin: () => {
      cancelAnimationFrame(frame);
      frame = 0;
      speed = 0;
      start = pull;
      if (!open) o.onBegin?.();
    },
    move: (dx: number) => { pull = clamp(start + inward(dx), -8, size()); draw(); },
    end: (dx: number, _dy: number, cancelled: boolean) => {
      const d = cancelled ? 0 : inward(dx);
      set(open ? d > -PULL || held() : d > PULL, open ? back : p.grip);
    },
  };
  // Auf der Fläche zieht nur der Finger: mit der Maus markiert man dort Text.
  const outward = { ...pulling, begin: (dx: number, _dy: number, mouse: boolean) => (open && !mouse && inward(dx) < 0 ? pulling.begin() : false) };
  const stops = [onPull(p.grip, 'x', pulling), onPull(p.sheet, 'x', outward)];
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
