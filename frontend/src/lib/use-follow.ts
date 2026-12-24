import { useEffect, type RefObject } from 'react';

/** **Die Sprungleiste läuft mit**: der aktive Eintrag bleibt im Bild. Bewegt wird nur die Leiste selbst – nie
 *  `scrollIntoView`, das schöbe die Seite mit. */
export function useFollow(nav: RefObject<HTMLElement | null>, active: unknown): void {
  useEffect(() => {
    const on = nav.current?.querySelector<HTMLElement>('[aria-current="true"]');
    let box = on?.parentElement ?? null;
    while (box && box.scrollWidth <= box.clientWidth && box !== nav.current) box = box.parentElement;
    if (!on || !box || box.scrollWidth <= box.clientWidth) return;
    const a = on.getBoundingClientRect();
    const b = box.getBoundingClientRect();
    box.scrollTo({ left: box.scrollLeft + a.left - b.left - (b.width - a.width) / 2, behavior: 'smooth' });
  }, [nav, active]);
}
