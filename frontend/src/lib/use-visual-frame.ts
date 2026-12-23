import { useEffect, type RefObject } from 'react';

/**
 * ►► **Was fest am Fenster liegt, steht über der Tastatur** (U56). ◄◄ iOS und Chrome schieben die Tastatur über die
 * Seite, ohne sie kleiner zu machen; sichtbar ist nur, was `visualViewport` sagt. Das Element (`position: fixed`) folgt
 * ihm, solange `on` – die Eingabe und ihr Knopf bleiben im Bild.
 */
export function useVisualFrame(ref: RefObject<HTMLElement | null>, on: boolean): void {
  useEffect(() => {
    const el = ref.current;
    const view = window.visualViewport;
    if (!on || !el || !view) return undefined;
    const fit = () => {
      el.style.setProperty('top', `${view.offsetTop}px`);
      el.style.setProperty('bottom', 'auto');
      el.style.setProperty('height', `${view.height}px`);
    };
    fit();
    view.addEventListener('resize', fit);
    view.addEventListener('scroll', fit);
    return () => {
      view.removeEventListener('resize', fit);
      view.removeEventListener('scroll', fit);
      for (const p of ['top', 'bottom', 'height']) el.style.removeProperty(p);
    };
  }, [ref, on]);
}
