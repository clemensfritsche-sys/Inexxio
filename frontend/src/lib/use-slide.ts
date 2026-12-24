import { useCallback, useEffect, useRef } from 'react';
import { onPull } from './wave';

/** So weit gezogen (Anteil des Wegs), dass Loslassen auslöst. */
export const SLIDE_AT = 0.7;
/** Luft zwischen Griff und Rand der Bahn. */
const EDGE = 4;

/**
 * ►►► **Ein Griff auf einer Bahn – EINE Grundlage für jeden Schieber** (Kommen und Gehen, einen Schritt erledigen). ◄◄◄
 *
 * Gezogen wird über den Kern der Wölbung (`wave.onPull`): waagrecht gehört es dem Griff, senkrecht dem Scrollen. Wie
 * weit er ist, steht als `--slide` (px) an der Bahn, `data-slide` sagt, dass er gerade am Finger hängt – das Aussehen
 * macht das CSS. Losgelassen ab 70 % löst `onEnd` aus, sonst gleitet er zurück. `to` stellt ihn an den Anfang oder ans Ende.
 */
export function useSlide({ dir = 1, off, onEnd }: { dir?: 1 | -1; off: boolean; onEnd: () => void }) {
  const rail = useRef<HTMLDivElement>(null);
  const grip = useRef<HTMLElement>(null);
  const now = useRef({ dir, off, onEnd });
  useEffect(() => { now.current = { dir, off, onEnd }; });

  const room = useCallback(() => Math.max(0,
    (rail.current?.clientWidth ?? 0) - (grip.current?.offsetWidth ?? 0) - 2 * EDGE), []);
  const at = useCallback((px: number) => { rail.current?.style.setProperty('--slide', `${px}px`); }, []);
  const to = useCallback((end: boolean) => at(end ? room() : 0), [at, room]);

  /** Ein kleiner Ruck – so geht es. */
  const nudge = useCallback(() => {
    at(20);
    setTimeout(() => { if (!rail.current?.hasAttribute('data-slide')) at(0); }, 180);
  }, [at]);

  useEffect(() => {
    const el = grip.current;
    if (!el) return;
    const far = (dx: number) => Math.max(0, Math.min(room(), dx * now.current.dir));
    return onPull(el, 'x', {
      begin: (dx) => {
        if (now.current.off || dx * now.current.dir <= 0) return false;
        rail.current?.setAttribute('data-slide', '');
      },
      move: (dx) => at(far(dx)),
      end: (dx, _dy, cancelled) => {
        rail.current?.removeAttribute('data-slide');
        at(0);
        if (!cancelled && far(dx) >= room() * SLIDE_AT) now.current.onEnd();
      },
    });
  }, [at, room]);
  return { rail, grip, to, nudge };
}
