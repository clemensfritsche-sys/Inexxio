'use client';

import { useEffect, useRef, type RefObject } from 'react';

/**
 * ►►► **Ein Klick daneben schliesst – EIN Baustein für jedes Aufklapp-Menü und jede Liste.** ◄◄◄
 *
 * Solange `open`, ruft ein Zeiger-Druck ausserhalb aller `inside`-Elemente `onOutside`. Mehrere
 * Elemente, weil eine Liste per Portal am `body` hängt und kein Nachfahre ihres Feldes ist.
 * `ignore` (ein Selektor) nennt, was darüber liegt und trotzdem dazugehört (der Scan-Dialog
 * einer Auswahl). Maus und Stift schliessen beim `pointerdown` (vor dem `click` – ein Klick auf
 * eine Zeile der Liste kommt also an, weil die Liste `inside` ist). ►► **Ein Finger schliesst erst
 * mit einem Tipp** (`onTap`): wer die Seite am Handy scrollt, um die Liste zu sehen, berührt sie
 * daneben – das ist kein «daneben». ◄◄
 */
export function useOutside(open: boolean, onOutside: () => void,
                           inside: RefObject<Element | null>[], ignore?: string) {
  const latest = useRef(onOutside);
  latest.current = onOutside;
  const refs = useRef(inside);
  refs.current = inside;
  useEffect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => {
      const t = e.target as Element | null;
      if (!t || refs.current.some((r) => r.current?.contains(t))) return;
      if (ignore && t.closest?.(ignore)) return;
      latest.current();
    };
    const press = (e: PointerEvent) => { if (e.pointerType !== 'touch') away(e); };
    document.addEventListener('pointerdown', press);
    const stop = onTap(away);
    return () => { document.removeEventListener('pointerdown', press); stop(); };
  }, [open, ignore]);
}

/** Weiter als so (px) bewegt, ist es kein Tipp, sondern Scrollen. */
const TAP_SLOP = 10;

/**
 * ►►► **Ein Tipp mit dem Finger – nicht Scrollen.** ◄◄◄ Ruft `onTapped` mit dem `pointerup` eines
 * Fingers, der kaum gewandert ist und den der Browser nicht zum Scrollen übernommen hat
 * (`pointercancel`). Gibt das Abmelden zurück. Gebraucht von `useOutside` und der Hover-Blase am
 * Handy (`components/erp/hints.TipHost`).
 */
export function onTap(onTapped: (e: PointerEvent) => void): () => void {
  let start: { id: number; x: number; y: number } | null = null;
  const down = (e: PointerEvent) => {
    start = e.pointerType === 'touch' ? { id: e.pointerId, x: e.clientX, y: e.clientY } : null;
  };
  const cancel = () => { start = null; };
  const up = (e: PointerEvent) => {
    const s = start;
    start = null;
    if (!s || s.id !== e.pointerId) return;
    if (Math.hypot(e.clientX - s.x, e.clientY - s.y) <= TAP_SLOP) onTapped(e);
  };
  document.addEventListener('pointerdown', down);
  document.addEventListener('pointercancel', cancel);
  document.addEventListener('pointerup', up);
  return () => {
    document.removeEventListener('pointerdown', down);
    document.removeEventListener('pointercancel', cancel);
    document.removeEventListener('pointerup', up);
  };
}
