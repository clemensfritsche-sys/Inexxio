'use client';

import { Sparkles } from 'lucide-react';
import { usePinned } from '@/lib/assistant';
import { HandgriffCard } from '@/components/erp/capture/handgriff-card';

/**
 * ►►► **Meine offenen Vorschläge an diesem Datensatz** – unten beim Neuesten im Verlauf. ◄◄◄ Hier mit jedem Wert, bei
 * einer Änderung alt → neu, und «Übernehmen». Ohne Vorschlag steht nichts da. Sprungziel von «zu tun» (`handgriffe`).
 */
export function Pinned({ objectId }: { objectId: number }) {
  const { data } = usePinned(objectId);
  if (!data?.handgriffe.length) return null;
  return (
    <section aria-label="Vorschläge" data-todo="handgriffe"
      style={{ display: 'flex', flexDirection: 'column', gap: 6, marginTop: 6, paddingTop: 8,
        borderTop: '1px solid var(--border-1)', scrollMarginTop: 16 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, minHeight: 28 }}>
        <Sparkles size={13} aria-hidden style={{ color: 'var(--fg-3)' }} />
        <span className="ix-micro is-quiet">{data.handgriffe.length > 1 ? 'Vorschläge' : 'Vorschlag'}</span>
      </div>
      {data.handgriffe.map((h) => <HandgriffCard key={h.id} h={h} at="record" />)}
    </section>
  );
}
