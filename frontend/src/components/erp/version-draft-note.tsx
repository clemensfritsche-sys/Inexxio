import { BadgeCheck, PencilLine } from 'lucide-react';
import { draftSentence } from '@/lib/version-draft';
import { TONE } from '@/lib/status-tone';
import { WORDS } from '@/lib/words';
import { Card } from '@/components/erp/detail-frame';
import { StatusBadge } from '@/components/erp/fields';
import { GateLock } from '@/components/erp/gate-lock';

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
    <div role="status" style={{ padding: '10px 12px', borderRadius: 'var(--r)', color: 'var(--fg-1)', fontSize: 13,
      background: base < latest ? 'var(--danger-bg)' : 'var(--warning-bg)' }}>{draftSentence(base, latest)}</div>
  );
}

/** **Ein Vorschlag, den man hier nicht freigeben kann** – die Kachel steht trotzdem da und sagt, warum («Öffnen» führt nie ins Leere). */
export function StoppedRelease({ n, sentence, onReset }: { n: number; sentence: string; onReset: () => void }) {
  return (
    <Card title={`${WORDS.version} ${n} freigeben`} icon={BadgeCheck} jump="Freigeben" anchor="freigeben">
      <GateLock sentence={sentence} />
      <div>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => onReset()}>Verwerfen</button>
      </div>
    </Card>
  );
}
