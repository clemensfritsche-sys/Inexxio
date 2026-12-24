'use client';

/**
 * ►► **Meine Unterschrift** – im Konto unter «Sicherheit», wie der Passkey: nur die Person selbst
 * hinterlegt, ersetzt oder entfernt sie (`/auth/me/signature`). Danach steht sie beim
 * Unterschreiben gleich in der Fläche (`signature-pad`, `offer`). Ein unterschriebenes Papier
 * behält seine eigene Kopie – nichts hier ändert es. ◄◄
 */

import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { PenLine, Pencil, Trash2 } from 'lucide-react';
import { api } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { useT } from '@/lib/lang';
import { SignaturePad, pngDataUrl } from '@/components/erp/signature-pad';

const KEY = ['me', 'signature'] as const;

export function SignatureCard() {
  const t = useT();
  const qc = useQueryClient();
  const query = useQuery({ queryKey: KEY, queryFn: () => api.mySignature(), meta: { what: 'Unterschrift' } });
  const image = query.data?.image ?? null;
  const [editing, setEditing] = useState(false);
  const { busy, error, run } = useAction(t('Das hat nicht geklappt.'));

  async function keep(png: Blob) {
    const saved = await api.keepMySignature(await pngDataUrl(png));
    qc.setQueryData(KEY, saved);
    setEditing(false);
  }
  async function remove() {
    await run(async () => {
      await api.forgetMySignature();
      qc.setQueryData(KEY, { image: null });
    });
  }

  return (
    <div className="kt-card">
      <span className="kt-card-ic"><PenLine aria-hidden /></span>
      <div style={{ flex: 1, minWidth: 0, display: 'grid', gap: 10 }}>
        <span className="kt-card-tag">{t('Meine Unterschrift')}</span>
        {editing ? (
          <SignaturePad value={null} onChange={() => {}} onSigned={keep} />
        ) : image ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={image} alt={t('Meine Unterschrift')}
            style={{ width: '100%', maxWidth: 300, aspectRatio: '3 / 1', objectFit: 'contain', borderRadius: 'var(--r)', background: '#fff' }} />
        ) : (
          <div className="kt-card-text">
            {query.isPending ? '' : t('Keine Unterschrift hinterlegt')}
          </div>
        )}
        <p className="kt-note">
          {t('Nur Sie sehen und benutzen sie. Ein unterschriebenes Papier behält seine eigene Kopie.')}
        </p>
        {error && <p className="kt-note is-error">{error}</p>}
        {editing && (
          <button type="button" className="kt-pill kt-pill--ghost" style={{ justifySelf: 'start' }}
            onClick={() => setEditing(false)}>{t('Abbrechen')}</button>
        )}
      </div>
      {!editing && !query.isPending && (
        <div style={{ display: 'flex', gap: 8 }}>
          <button type="button" className="kt-round" data-tip={image ? t('Ersetzen') : t('Hinterlegen')}
            aria-label={image ? t('Unterschrift ersetzen') : t('Unterschrift hinterlegen')} onClick={() => setEditing(true)}>
            <Pencil size={16} />
          </button>
          {image && (
            <button type="button" className="kt-round" data-tip={t('Entfernen')} aria-label={t('Unterschrift entfernen')}
              disabled={busy} onClick={() => void remove()}>
              <Trash2 size={16} />
            </button>
          )}
        </div>
      )}
    </div>
  );
}
