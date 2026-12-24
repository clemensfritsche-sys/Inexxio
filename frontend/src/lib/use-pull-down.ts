import { useEffect, useRef, type RefObject } from 'react';
import { onPull } from '@/lib/wave';

/** So weit nach unten gezogen, dass Loslassen das Blatt schliesst. */
const CLOSE_AT = 90;
/** So lange gleitet es hinaus (`--dur-base`), bevor es geht. */
const GLIDE_MS = 220;

/**
 * ►► **Ein Blatt nach unten ziehen schliesst es** (U57) – über dasselbe `onClose` wie ✕, Danebentippen und Escape, nie
 * ein zweiter Weg. ◄◄ Gezogen wird am Griff (`handle`, in CSS `touch-action: none`), bewegt wird das Blatt (`sheet`).
 *
 * Sonst gleitet es zurück und `onClose` entscheidet (es ist vielleicht gerade nicht schliessbar oder fragt nach). Mit
 * `leaves` geht es sicher: dann gleitet es ganz hinaus und ruft `onClose` erst danach.
 */
export function usePullDown(handle: RefObject<HTMLElement | null>, sheet: () => HTMLElement | null, onClose?: () => void,
  leaves = false): void {
  const now = useRef({ sheet, onClose });
  now.current = { sheet, onClose };
  useEffect(() => {
    const el = handle.current;
    if (!el) return undefined;
    let timer = 0;
    const put = (y: string, glide = false) => {
      const s = now.current.sheet();
      if (!s) return;
      s.style.transition = glide ? 'transform var(--dur-base) var(--ease-out)' : 'none';
      s.style.transform = y && `translateY(${y})`;
    };
    // Führt das Schliessen auf eine andere Seite und kommt jemand von dort zurück, steht das Blatt wieder da.
    const back = () => put('');
    window.addEventListener('pageshow', back);
    const stop = onPull(el, 'y', {
      begin: (_dx, dy) => dy > 0 && !timer,
      move: (_dx, dy) => put(dy > 0 ? `${dy}px` : ''),
      end: (_dx, dy, cancelled) => {
        const close = !cancelled && dy > CLOSE_AT;
        put(close && leaves ? '100%' : '', true);
        if (!close) return;
        if (!leaves) { now.current.onClose?.(); return; }
        timer = window.setTimeout(() => { timer = 0; now.current.onClose?.(); }, GLIDE_MS);
      },
    });
    return () => { stop(); window.clearTimeout(timer); window.removeEventListener('pageshow', back); };
  }, [handle, leaves]);
}
