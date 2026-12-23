'use client';

import type { ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';
import { useDialog } from '@/lib/use-dialog';
import { useVisualFrame } from '@/lib/use-visual-frame';
import { PullBar } from '@/components/erp/ui/wave-sheet';

/**
 * ►► **Schreiben am Handy: ein Blatt über den ganzen Bildschirm** (U56). ◄◄ Nur der Rahmen – die Eingabe darin ist
 * dieselbe wie am Computer (`composer`), und ihr Entwurf lebt dort weiter, wenn das Blatt zugeht. Es ist so hoch wie das
 * Sichtbare (`lib/use-visual-frame`): mit offener Tastatur bleiben Text und «Senden» im Bild, gescrollt wird nur darin.
 */
export function ComposeFrame({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const { ref, onKeyDown } = useDialog(onClose, { focus: 'none' });
  useVisualFrame(ref, true);
  return createPortal(
    <div ref={ref} onKeyDown={onKeyDown} role="dialog" aria-modal="true" aria-label={title} tabIndex={-1} className="erp-compose">
      <PullBar sheet={() => ref.current} onClose={onClose} />
      <div className="erp-compose-top">
        <h2>{title}</h2>
        <button type="button" className="erp-idbtn" onClick={onClose} aria-label="Schliessen, der Entwurf bleibt"><X size={18} aria-hidden /></button>
      </div>
      <div className="erp-compose-body erp-scroll">{children}</div>
    </div>,
    document.body,
  );
}
