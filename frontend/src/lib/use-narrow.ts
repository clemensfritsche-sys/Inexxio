import { useSyncExternalStore } from 'react';

/** Bis hier steht das ERP in einer Spalte: entweder die Liste oder ein Datensatz (Tailwinds `md`, `globals.css`). */
const NARROW = '(max-width: 767px)';

const listen = (tell: () => void) => {
  const q = window.matchMedia(NARROW);
  q.addEventListener('change', tell);
  return () => q.removeEventListener('change', tell);
};

/** Ist das Fenster so schmal wie ein Handy? */
export function useNarrow(): boolean {
  return useSyncExternalStore(listen, () => window.matchMedia(NARROW).matches, () => false);
}
