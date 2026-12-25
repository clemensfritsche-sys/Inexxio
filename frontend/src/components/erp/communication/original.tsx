'use client';

import { createPortal } from 'react-dom';
import { useQuery } from '@tanstack/react-query';
import { X } from 'lucide-react';
import { useDialog } from '@/lib/use-dialog';
import { SANDBOX, originalDoc } from '@/lib/mail-original';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { Skeleton } from '@/components/erp/skeleton';

/**
 * ►►► **«Original ansehen»** – die Mail, wie sie kam, im Rahmen ohne Rechte (`lib/mail-original`). ◄◄◄ Ein Blick, kein
 * Arbeitsplatz: ein Pop-up wie die Vorschau (`preview.tsx`). Seine Höhe lässt sich nicht messen – der Rahmen hat
 * absichtlich keine Herkunft –, darum füllt er das Fenster und scrollt selbst.
 */
export function Original({ id, load, onClose }: { id: string; load: () => Promise<{ html: string }>; onClose: () => void }) {
  const { ref, onKeyDown } = useDialog(onClose, { focus: 'self' });
  const q = useQuery({ queryKey: ['mail-original', id], queryFn: load, retry: false, gcTime: 0, meta: { what: 'Original' } });
  return createPortal(
    <div ref={ref} onKeyDown={onKeyDown} tabIndex={-1} className="ix-login-scrim ix-scrim-blur" role="dialog" aria-modal="true"
      aria-label="Original der Mail" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="ix-preview-card erp-original">
        <div className="erp-original-h">
          <span className="erp-lab">Bilder von aussen sind nicht geladen: der Absender erfährt nicht, dass du sie liest.</span>
          <button type="button" className="erp-idbtn" onClick={onClose} aria-label="Schliessen"><X size={18} aria-hidden /></button>
        </div>
        {q.error ? <div className="erp-original-b"><ErrorText msg={q.error.message || 'Das Original liess sich nicht laden.'} /></div>
          : !q.data ? <div className="erp-original-b"><Skeleton rows={4} label="Original wird geladen" /></div>
            : q.data.html ? <iframe title="Original der Mail" sandbox={SANDBOX} srcDoc={originalDoc(q.data.html)} />
              : <div className="erp-original-b"><Quiet>Diese Mail kam als reiner Text, mehr als im ERP steht nicht darin.</Quiet></div>}
      </div>
    </div>,
    document.body,
  );
}
