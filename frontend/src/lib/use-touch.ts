import { useSyncExternalStore } from 'react';

const COARSE = '(pointer: coarse)';
const watch = (changed: () => void) => {
  const m = window.matchMedia(COARSE);
  m.addEventListener('change', changed);
  return () => m.removeEventListener('change', changed);
};
/** Ein iPad gibt sich als Mac aus und meldet mit Trackpad einen feinen Zeiger; einen Mac mit Touch gibt es nicht. */
const isIpad = () => /Mac/.test(navigator.platform) && navigator.maxTouchPoints > 1;

/** Handy oder Tablet: dort zeigt der eingebettete Betrachter des Browsers ein PDF nicht ganz. */
export const useTouch = () => useSyncExternalStore(watch, () => window.matchMedia(COARSE).matches || isIpad(), () => false);
