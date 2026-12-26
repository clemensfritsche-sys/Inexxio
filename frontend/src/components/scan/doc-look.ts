import type { CSSProperties } from 'react';

/** Ein Knopf auf dem dunklen Grund des Scanners – 44 px, mit dem Daumen zu treffen. */
export const BTN: CSSProperties = {
  display: 'inline-flex', alignItems: 'center', justifyContent: 'center', gap: 8, height: 44, minWidth: 44, padding: '0 14px',
  borderRadius: 'var(--r)', background: 'rgba(255,255,255,.16)', color: '#fff', border: 0, fontSize: 14, whiteSpace: 'nowrap',
};

/** Der eine Knopf, um den es gerade geht. */
export const BTN_MAIN: CSSProperties = { ...BTN, background: '#fff', color: '#0b0b0c', fontWeight: 600 };
