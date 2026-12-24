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
    const clear = () => { for (const p of ['top', 'bottom', 'height']) el.style.removeProperty(p); };
    const fit = () => {
      clear();
      // Nie höher als sein eigener Platz: unter dem Kopf der Seite bleibt es unter ihm.
      const own = el.getBoundingClientRect();
      const top = Math.max(own.top, view.offsetTop);
      el.style.setProperty('top', `${top}px`);
      el.style.setProperty('bottom', 'auto');
      el.style.setProperty('height', `${Math.min(own.bottom, view.offsetTop + view.height) - top}px`);
    };
    fit();
    view.addEventListener('resize', fit);
    view.addEventListener('scroll', fit);
    return () => {
      view.removeEventListener('resize', fit);
      view.removeEventListener('scroll', fit);
      clear();
    };
  }, [ref, on]);
}
