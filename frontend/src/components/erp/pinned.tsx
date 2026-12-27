'use client';

import { Sparkles } from 'lucide-react';
import { usePinned } from '@/lib/assistant';
import { useTodoAt } from '@/lib/todo';
import { Skeleton } from '@/components/erp/skeleton';
import { Card } from '@/components/erp/detail-frame';
import { HandgriffCard } from '@/components/erp/capture/handgriff-card';

/**
 * ►►► **Meine offenen Vorschläge an diesem Datensatz** – zuoberst auf jeder Seite. ◄◄◄ Wer einen öffnet, will ihn
 * entscheiden: jeder Wert, bei einer Änderung alt → neu, und «Übernehmen» stehen da, ohne zu scrollen. Ohne Vorschlag
 * steht nichts da. Sprungziel von «zu tun» (`handgriffe`); Wächter `scripts/record-page.test.mjs`.
 */
export function Pinned({ objectId }: { objectId: number }) {
  const { data, isPending } = usePinned(objectId);
  const known = useTodoAt('handgriffe', objectId).length > 0;
  // Die Liste weiss schon, dass einer wartet: der Platz ist da, bevor er geladen ist – nichts rutscht unter dem Finger weg.
  if (isPending && known) return <Card title="Vorschlag" icon={Sparkles} wide><Skeleton block={140} label="Vorschlag wird geladen" /></Card>;
  if (!data?.handgriffe.length) return null;
  return (
    <Card title={data.handgriffe.length > 1 ? 'Vorschläge' : 'Vorschlag'} icon={Sparkles} jump wide anchor="handgriffe">
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {data.handgriffe.map((h) => <HandgriffCard key={h.id} h={h} at="record" record={objectId} />)}
      </div>
    </Card>
  );
}
