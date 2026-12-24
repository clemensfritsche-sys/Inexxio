'use client';

import { useEffect, useId, useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react';
import { X } from 'lucide-react';
import { cn } from '@/lib/utils';
import { useVisualFrame } from '@/lib/use-visual-frame';
import { createWave, onPull, type Wave, type WaveOptions } from '@/lib/wave';

/**
 * ►►► **Eine Fläche, die aus dem Rand fliesst** – die React-Hülle um den einen Kern `lib/wave` (U56–U58). ◄◄◄
 * Im ERP zweimal: die Liste (links, schwarz, nur am Handy) und das «+» (rechts, rot, überall;
 * auch im Rahmen auf der Website, `erp/erfassen`).
 *
 * **`active: false` heisst: keine Wölbung** – dann ist `children` ein gewöhnlicher Block an seinem Platz. Es ist immer
 * dasselbe Element: die Liste behält Scrollstand und Suche, ob sie die ganze Seite ist oder hinter dem Rand liegt.
 */
export function WaveSheet({ shape, active = true, still = false, open, onOpen, hold = false, away = false, lazy = false, focus, onGone, label, tip,
  icon, count = 0, className, style, children }: {
  /** Form und Rand – fest, ausserhalb des Bauteils angelegt. */
  shape: Pick<WaveOptions, 'side' | 'rest' | 'half' | 'at' | 'size'>;
  active?: boolean;
  /** Zu Beginn offen: gleich da, statt hereinzugleiten. */
  still?: boolean;
  open: boolean;
  onOpen: (open: boolean) => void;
  /** Gerade nicht schliessbar (eine Aufnahme läuft). */
  hold?: boolean;
  /** Ganz beiseite, ohne etwas auszuhängen (die Stecknadel zeigt auf die Seite). */
  away?: boolean;
  /** Der Inhalt ist nur da, solange man etwas von ihm sieht. */
  lazy?: boolean;
  /** Wohin der Fokus beim Öffnen geht (Selektor) – ohne: auf die Fläche. */
  focus?: string;
  /** Wieder ganz im Rand (mit `lazy`). */
  onGone?: () => void;
  /** Was der Griff öffnet – sein Name. */
  label: string;
  /** Seine Blase, solange sie zu ist. */
  tip?: string;
  icon: ReactNode;
  /** Die Zahl am Griff; 0 = keine. */
  count?: number;
  className?: string;
  /** `--wave-ink` und `--wave-paper`. */
  style?: CSSProperties;
  children: ReactNode;
}) {
  const root = useRef<HTMLDivElement>(null);
  const wave = useRef<Wave | null>(null);
  const id = useId();
  const [seen, setSeen] = useState(false);
  const now = useRef({ open, onOpen, hold, focus, onGone, still });
  now.current = { open, onOpen, hold, focus, onGone, still };

  // Vor dem ersten Bild: sonst stünde sie einen Augenblick als ganze Seite da.
  useLayoutEffect(() => {
    const el = root.current;
    if (!el || !active) return undefined;
    // Sie wächst aus dem Rand, statt einfach dazustehen – ausser sie geht gleich auf.
    const w = createWave(el, { ...shape, rest: 0, hold: () => now.current.hold, onChange: (o) => now.current.onOpen(o) });
    wave.current = w;
    w.rest(shape.rest, now.current.open);
    if (now.current.open) w.set(true, null, now.current.still);
    return () => {
      w.destroy();
      wave.current = null;
      undress(el);
    };
  }, [active, shape]);

  // Ob etwas zu sehen ist, sagt der Kern (`data-wave`) – auch mitten in einem Zug und während des Zurückgleitens.
  useEffect(() => {
    const el = root.current;
    if (!el || !lazy) return undefined;
    let was = false;
    const look = () => {
      const is = !!el.dataset.wave && el.dataset.wave !== 'rest';
      setSeen(is);
      if (was && !is) now.current.onGone?.();
      was = is;
    };
    const watch = new MutationObserver(look);
    watch.observe(el, { attributeFilter: ['data-wave'] });
    look();
    return () => watch.disconnect();
  }, [lazy]);

  useEffect(() => {
    const w = wave.current;
    if (!w) return undefined;
    if (w.open !== open) w.set(open);
    if (!open) return undefined;
    // Der Fokus geht hinein, sobald die Fläche zu sehen ist – am Handy auf sie, nicht in ein Feld: sonst käme die Tastatur.
    const t = window.setTimeout(() => {
      const sheet = root.current?.querySelector<HTMLElement>('[data-wave-sheet]');
      if (!sheet || (sheet !== document.activeElement && sheet.contains(document.activeElement))) return;
      const field = now.current.focus ? sheet.querySelector<HTMLElement>(now.current.focus) : null;
      (field ?? sheet).focus({ preventScroll: true });
    }, 160);
    return () => window.clearTimeout(t);
  }, [open, active]);
  // Steht die Tastatur offen, wird getippt – die eingefahrene Wölbung läge dann neben oder über dem Feld.
  useEffect(() => {
    const view = window.visualViewport;
    if (!active || open || !view) return undefined;
    let typing = false;
    const look = () => {
      const next = view.height * view.scale < window.innerHeight - KEYBOARD;
      if (next !== typing) wave.current?.rest(next ? 0 : shape.rest);
      typing = next;
    };
    view.addEventListener('resize', look);
    return () => view.removeEventListener('resize', look);
  }, [active, open, shape]);
  useVisualFrame(root, active && open);

  return (
    <div ref={root} className={cn('erp-wave', `is-${shape.side}`, away && 'is-away', className)} style={style}>
      <div data-wave-scrim="" />
      <svg aria-hidden><path data-wave-body="" /></svg>
      <div data-wave-sheet="" id={id} tabIndex={-1}>
        {(!lazy || open || seen) && children}
      </div>
      <button type="button" data-wave-grip="" aria-controls={id} data-tip={open ? undefined : tip}
        aria-label={open ? 'Schliessen' : count ? `${label}, ${count} zu tun` : label}>
        <span data-wave-icon="">{icon}{count > 0 && <b className="erp-wave-n tabular-nums">{count > 9 ? '9+' : count}</b>}</span>
        <span data-wave-close=""><X size={20} aria-hidden /></span>
      </button>
    </div>
  );
}

/** So viel fehlt der Höhe mindestens, wenn die Tastatur offen ist (eine Browserleiste ist kleiner). */
const KEYBOARD = 160;

/** Nimmt ab, was der Kern angezogen hat – danach gilt wieder nur das Stylesheet. */
function undress(root: HTMLElement): void {
  const vars = [...root.style].filter((p) => p.startsWith('--')).map((p) => [p, root.style.getPropertyValue(p)] as const);
  for (const el of [root, ...root.querySelectorAll<HTMLElement>(
    ':scope > [data-wave-scrim], :scope > svg, :scope > [data-wave-sheet], :scope > [data-wave-grip]')]) el.removeAttribute('style');
  vars.forEach(([k, v]) => root.style.setProperty(k, v));
  root.querySelector('[data-wave-body]')?.setAttribute('d', '');
  root.querySelector<HTMLElement>(':scope > [data-wave-sheet]')!.inert = false;
  delete root.dataset.wave;
}

/** So weit nach unten gezogen, dass Loslassen das Blatt schliesst. */
const CLOSE_AT = 90;

/**
 * ►► **Der Griff eines Blatts** (U57): nach unten ziehen schliesst – über dasselbe `onClose` wie ✕ und Escape, nie ein
 * zweiter Weg. ◄◄ Nur am Finger (`globals.css` `.erp-pullbar`); gezogen wird das Blatt (`sheet`), der Inhalt scrollt
 * weiter wie immer. Ist es gerade nicht schliessbar oder fragt es nach, gleitet es zurück.
 */
export function PullBar({ sheet, onClose }: { sheet: () => HTMLElement | null; onClose?: () => void }) {
  const bar = useRef<HTMLDivElement>(null);
  const now = useRef({ sheet, onClose });
  now.current = { sheet, onClose };
  useEffect(() => {
    const el = bar.current;
    if (!el) return undefined;
    const put = (y: number, glide = false) => {
      const s = now.current.sheet();
      if (!s) return;
      s.style.transition = glide ? 'transform var(--dur-base) var(--ease-out)' : 'none';
      s.style.transform = y > 0 ? `translateY(${y}px)` : '';
    };
    return onPull(el, 'y', {
      begin: (_dx, dy) => dy > 0,
      move: (_dx, dy) => put(Math.max(0, dy)),
      end: (_dx, dy, cancelled) => {
        put(0, true);
        if (!cancelled && dy > CLOSE_AT) now.current.onClose?.();
      },
    });
  }, []);
  return <div ref={bar} className="erp-pullbar" aria-hidden><i /></div>;
}
