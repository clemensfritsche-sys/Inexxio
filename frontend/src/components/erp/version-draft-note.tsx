import { PencilLine } from 'lucide-react';
import { draftSentence } from '@/lib/version-draft';
import { TONE } from '@/lib/status-tone';
import { StatusBadge } from '@/components/erp/fields';

/** Das Zeichen im Kopf der Karte: hier steht ein Entwurf, nicht was gilt. */
export function DraftBadge({ base, latest }: { base: number; latest: number }) {
  const stale = base < latest;
  return (
    <span data-tip={draftSentence(base, latest)}>
      <StatusBadge cfg={{ label: stale ? 'Entwurf veraltet' : 'Entwurf', ...(stale ? TONE.danger : TONE.pending), icon: PencilLine }} />
    </span>
  );
}

/** Das Band über dem Freigeben: es ist geändert, gilt aber noch nicht – oder der Entwurf ist veraltet. */
export function DraftBand({ base, latest }: { base: number; latest: number }) {
  return (
    <div role="status" style={{ padding: '10px 12px', borderRadius: 'var(--r-md)', color: 'var(--fg-1)', fontSize: 13,
      background: base < latest ? 'var(--danger-bg)' : 'var(--warning-bg)' }}>{draftSentence(base, latest)}</div>
  );
}
