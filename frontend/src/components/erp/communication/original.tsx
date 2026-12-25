'use client';

import { useState } from 'react';
import { createPortal } from 'react-dom';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { X } from 'lucide-react';
import { useDialog } from '@/lib/use-dialog';
import { SANDBOX, originalDoc } from '@/lib/mail-original';
import { day, whenTime } from '@/lib/when';
import type { components } from '@/types/api';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { Skeleton } from '@/components/erp/skeleton';

type Mail = components['schemas']['OriginalOut'];

/**
 * ►►► **«Original ansehen»** – die Mail, wie sie kam, im Rahmen ohne Rechte (`lib/mail-original`). ◄◄◄ Ein Blick, kein
 * Arbeitsplatz: ein Pop-up wie die Vorschau (`preview.tsx`). Seine Höhe lässt sich nicht messen – der Rahmen hat
 * absichtlich keine Herkunft –, darum füllt er das Fenster und scrollt selbst. **Bilder von aussen erst auf Klick**
 * (U98), für diese eine Ansicht: gemerkt wird nichts.
 */
export function Original({ id, load, onClose }: { id: string; load: (pictures: boolean) => Promise<Mail>; onClose: () => void }) {
  const { ref, onKeyDown } = useDialog(onClose, { focus: 'self' });
  const [pictures, setPictures] = useState(false);
  const q = useQuery({ queryKey: ['mail-original', id, pictures], queryFn: () => load(pictures), retry: false, gcTime: 0,
    placeholderData: keepPreviousData, meta: { what: 'Original' } });
  const mail = q.data;
  return createPortal(
    <div ref={ref} onKeyDown={onKeyDown} tabIndex={-1} className="ix-login-scrim ix-scrim-blur" role="dialog" aria-modal="true"
      aria-label="Original der Mail" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="ix-preview-card erp-original">
        <div className="erp-original-h">
          <div>{mail ? <Head mail={mail} /> : <strong>Original der Mail</strong>}</div>
          <button type="button" className="erp-idbtn" onClick={onClose} aria-label="Schliessen"><X size={18} aria-hidden /></button>
        </div>
        {mail && !q.error && <Pictures mail={mail} loading={q.isFetching} onShow={() => setPictures(true)} />}
        {q.error ? <div className="erp-original-b"><ErrorText msg={q.error.message || 'Das Original liess sich nicht laden.'} /></div>
          : !mail ? <div className="erp-original-b"><Skeleton rows={4} label="Original wird geladen" /></div>
            : mail.html ? <iframe title="Original der Mail" sandbox={SANDBOX} srcDoc={originalDoc(mail.html, window.location.origin)} />
              : <div className="erp-original-b"><Quiet>{mail.spam ? 'Diese Mail liegt im Spam. Ihre gestaltete Fassung zeigt das ERP nicht.'
                : 'Diese Mail hat keine gestaltete Fassung, mehr als im ERP steht nicht darin.'}</Quiet></div>}
      </div>
    </div>,
    document.body,
  );
}

/** Der Kopf: von wem wirklich (die Adresse, nicht nur der Name), an wen, wann. */
function Head({ mail }: { mail: Mail }) {
  const name = mail.sender && mail.sender !== mail.address ? `${mail.sender} (${mail.address})` : mail.address;
  return (
    <>
      <strong>{mail.subject}</strong>
      <span>Von {name}</span>
      {mail.to && <span>An {mail.to}</span>}
      <span>{day(mail.at)}, {whenTime(mail.at)}</span>
    </>
  );
}

const lost = (n: number) => `${n === 1 ? 'Ein Bild liess' : `${n} Bilder liessen`} sich nicht laden.`;

function Pictures({ mail, loading, onShow }: { mail: Mail; loading: boolean; onShow: () => void }) {
  if (mail.outside) {
    return (
      <div className="erp-original-n">
        <span>{loading ? 'Bilder werden geladen …' : 'Bilder von aussen sind nicht geladen.'}{mail.missing > 0 && ` ${lost(mail.missing)}`}</span>
        <button type="button" className="erp-linkbtn" disabled={loading} onClick={onShow}
          data-tip="Der Absender kann danach sehen, dass die Mail geöffnet wurde, aber nicht von wem und von wo.">Bilder anzeigen</button>
      </div>
    );
  }
  if (!mail.missing) return null;
  return <div className="erp-original-n">{lost(mail.missing)}</div>;
}
