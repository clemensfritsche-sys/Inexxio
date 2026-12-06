'use client';

import { useState } from 'react';
import { Eye, Loader2, Lightbulb, Sparkles } from 'lucide-react';
import { usePinned } from '@/lib/assistant';
import { when, whenTitle } from '@/lib/when';
import { MICRO_LABEL } from '@/components/erp/fields';
import { ObjId } from '@/components/erp/obj-id';
import { HandgriffCard } from '@/components/erp/capture/handgriff-card';

/**
 * ►►► **Auf einen Blick – unten beim Neuesten im Verlauf** (Projektakte, Phase 5 §8.3). ◄◄◄
 *
 * Zuerst **die offenen Vorschläge** zu diesem Datensatz (aus Mails für jedes Personal, aus meinen
 * Gesprächen nur meine) – hier mit dem, was sich ändert (alt → neu), und «Übernehmen». Dann **das
 * Wissen, das jetzt zählt** – **nur auf Bedarf**: erst der Knopf «Anzeigen» fragt die KI (und nur,
 * wenn sich im Umfeld etwas geändert hat; sonst kommt der letzte Stand, `lib/assistant.usePinned`).
 * So kostet ein Datensatz, den nur jemand ansieht, keine Tokens.
 * Sprungziel von «zu tun» (Abschnitt `handgriffe`).
 */
export function Pinned({ objectId }: { objectId: number }) {
  const { data, choosing, ask } = usePinned(objectId);
  const [shown, setShown] = useState(false);
  if (!data) return null;
  const handgriffe = data.handgriffe;
  const knowledge = shown ? data.knowledge : [];
  function show() { setShown(true); ask(); }
  return (
    <section aria-label="Auf einen Blick" data-todo="handgriffe"
      style={{ display: 'flex', flexDirection: 'column', gap: 6, marginTop: 6, paddingTop: 8,
        borderTop: '1px solid var(--border-1)', scrollMarginTop: 16 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, minHeight: 28 }}>
        <Eye size={13} aria-hidden style={{ color: 'var(--fg-3)' }} />
        <span style={{ ...MICRO_LABEL, color: 'var(--fg-3)', flex: 1 }}>Auf einen Blick</span>
        {choosing ? (
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, fontSize: 11.5, color: 'var(--fg-4)' }}>
            <Loader2 size={12} className="animate-spin" aria-hidden />sieht nach …
          </span>
        ) : !shown ? (
          <button type="button" onClick={show} data-tip="Die KI sagt, was hier jetzt zählt"
            style={{ display: 'inline-flex', alignItems: 'center', gap: 4, height: 26, padding: '0 8px',
              border: '1px solid var(--border-2)', borderRadius: 'var(--r-sm)', background: 'var(--bg-1)',
              font: '600 12px var(--font-body)', color: 'var(--accent)', cursor: 'pointer' }}>
            <Sparkles size={12} aria-hidden />Anzeigen
          </button>
        ) : data.chosen_at && (
          <span className="tabular-nums" style={{ fontSize: 11.5, color: 'var(--fg-4)' }}
            data-tip={whenTitle(data.chosen_at)}>{when(data.chosen_at)}</span>
        )}
      </div>
      {handgriffe.map((h) => <HandgriffCard key={h.id} h={h} at="record" />)}
      {knowledge.map((k, i) => (
        <div key={i} className="erp-knowledge">
          <Lightbulb size={14} aria-hidden style={{ flex: 'none', marginTop: 2, color: 'var(--fg-3)' }} />
          <span style={{ flex: 1, minWidth: 0, overflowWrap: 'anywhere' }}>{k.text}</span>
          {k.source_object_id ? <ObjId value={k.source_object_id} /> : null}
          {k.at && <span className="tabular-nums erp-capture-when" data-tip={whenTitle(k.at)}>{when(k.at)}</span>}
        </div>
      ))}
      {shown && !choosing && !knowledge.length && !data.problem && (
        <p style={{ margin: 0, fontSize: 12, color: 'var(--fg-3)' }}>Nichts, was jetzt besonders zählt.</p>
      )}
      {shown && data.problem && <p style={{ margin: 0, fontSize: 12, color: 'var(--fg-3)' }}>{data.problem}</p>}
    </section>
  );
}
