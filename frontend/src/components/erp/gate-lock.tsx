'use client';

import { LockKeyhole } from 'lucide-react';
import { IdentText } from '@/components/erp/ident-text';

/**
 * ►►► **Ein Tor zeigt sich als Schloss mit seinem Satz** (Zielbild R84). ◄◄◄ Statt eines toten
 * Knopfs steht da, warum es nicht weitergeht – der Satz kommt vom Server (z. B.
 * `TemplateOut.release_problem`) und nennt, wer oder was es löst. Die Oberfläche baut die Regel
 * nicht nach.
 */
export function GateLock({ sentence }: { sentence: string }) {
  return (
    <div role="note" style={{
      display: 'flex', alignItems: 'flex-start', gap: 8, padding: '10px 12px',
      borderRadius: 'var(--r)', background: 'var(--bg-2)', color: 'var(--fg-2)', fontSize: 13, lineHeight: 1.45,
    }}>
      <LockKeyhole size={15} aria-label="Schloss" style={{ flex: 'none', marginTop: 2, color: 'var(--fg-3)' }} />
      <span><IdentText text={sentence} /></span>
    </div>
  );
}
