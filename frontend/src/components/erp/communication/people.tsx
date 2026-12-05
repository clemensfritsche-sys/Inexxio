'use client';

import { useCallback, useState, type ReactNode } from 'react';
import { ArrowDownUp, X } from 'lucide-react';
import { api } from '@/lib/api';
import { useSearch } from '@/lib/use-search';
import type { VoucherParty } from '@/types';
import type { Person } from '@/components/erp/communication/shared';

// ►►► **Personen als Chips wählen** – «An», «Cc», «Bcc» der Eingabe und das Schloss
// (`components/erp/lock.tsx`). ◄◄◄

/** Ein Chip – die eine Form für «Von» und «An». */
export const CHIP = { display: 'inline-flex', alignItems: 'center', gap: 6, height: 26, padding: '0 10px',
  borderRadius: 13, background: 'var(--bg-3)', fontSize: 13, maxWidth: '100%', minWidth: 0,
  color: 'var(--fg-1)' } as const;
/** Die Vorschlagsliste unter einem Chip-Feld – für «An» wie für «Von». */
export const LIST = { position: 'absolute', top: '100%', left: 0, zIndex: 30, marginTop: 4,
  background: 'var(--bg-1)', border: '1px solid var(--border-1)', borderRadius: 8,
  boxShadow: 'var(--shadow-md)', minWidth: 240, maxWidth: '100%', padding: 4 } as const;
export const HIT = { display: 'flex', gap: 10, width: '100%', textAlign: 'left', border: 0,
  padding: '6px 8px', borderRadius: 6, cursor: 'pointer', fontSize: 13, color: 'var(--fg-1)' } as const;

function PersonChip({ children, onRemove, onMove, moveTip, tip }: {
  children: ReactNode; onRemove?: () => void; onMove?: () => void; moveTip?: string; tip?: string;
}) {
  return (
    <span data-tip={tip} style={{ ...CHIP, padding: onRemove || onMove ? '0 4px 0 10px' : '0 10px' }}>
      <span className="truncate">{children}</span>
      {onMove && (
        <button type="button" onClick={onMove} aria-label={moveTip} data-tip={moveTip}
          style={{ border: 0, background: 'none', padding: 2, cursor: 'pointer', color: 'var(--fg-3)',
            display: 'flex' }}><ArrowDownUp size={13} /></button>
      )}
      {onRemove && (
        <button type="button" onClick={onRemove} aria-label="Entfernen"
          style={{ border: 0, background: 'none', padding: 2, cursor: 'pointer', color: 'var(--fg-3)',
            display: 'flex' }}><X size={13} /></button>
      )}
    </span>
  );
}

/** «An»-Feld wie in einem Mailprogramm: Chips, und tippen sucht (Nummer oder Name). */
export function People({ value, onChange, placeholder, locked, onMove, moveTip, max, staff, autoFocus,
  onLeave, lockedTip, more }: {
  value: Person[]; onChange: (v: Person[]) => void; placeholder?: string;
  /** Hinweis im Feld, wenn schon jemand darin steht – sonst sieht man nicht, dass es weitergeht. */
  more?: string;
  /** Beim Aufklappen gleich ins Feld (Cc/Bcc). */
  autoFocus?: boolean;
  /** Das Feld verlassen, ohne jemanden zu wählen – dann klappt Cc/Bcc wieder zu (Gmail). */
  onLeave?: () => void;
  /** Nur Mitarbeiter anbieten – die Empfänger einer internen Nachricht. */
  staff?: boolean;
  /** Wer nicht entfernt werden kann – der Absender der Nachricht, auf die ich antworte.
   *  Er lässt sich nur zwischen «An» und «Cc» verschieben (``onMove``). */
  locked?: ReadonlySet<number>; onMove?: (p: Person) => void; moveTip?: string;
  /** Warum ein fester Chip fest ist (Hover). */
  lockedTip?: string;
  /** Höchstens so viele (ein Anrufer ist einer). */
  max?: number;
}) {
  const [q, setQ] = useState('');
  const find = useCallback((text: string) => api.searchPeople(text, 8, staff), [staff]);
  const { hits } = useSearch<VoucherParty>(q, find, { delay: 200, minLength: 2 });
  const add = (p: VoucherParty) => {
    onChange([...value.filter((v) => v.object_id !== p.object_id), { object_id: p.object_id, name: p.name }]);
    setQ('');
  };
  return (
    <div style={{ position: 'relative', flex: 1, minWidth: 0, display: 'flex', flexWrap: 'wrap',
      gap: 6, alignItems: 'center', minHeight: 28 }}>
      {value.map((p) => locked?.has(p.object_id)
        ? <PersonChip key={p.object_id} onMove={onMove && (() => onMove(p))} moveTip={moveTip}
            tip={lockedTip ?? 'Eine Antwort geht an den, der geschrieben hat – wer frei schreiben will, beginnt eine neue Nachricht'}>{p.name}</PersonChip>
        : <PersonChip key={p.object_id} onRemove={() => onChange(value.filter((v) => v !== p))}>{p.name}</PersonChip>)}
      {(max === undefined || value.length < max) && <input value={q} onChange={(e) => setQ(e.target.value)}
        autoFocus={autoFocus} placeholder={value.length ? (more ?? '') : placeholder}
        onBlur={() => { if (!value.length && !q.trim()) onLeave?.(); }}
        style={{ border: 0, outline: 'none', font: 'inherit', fontSize: 13, flex: 1, minWidth: 140,
          background: 'transparent' }} />}
      {hits.length > 0 && (
        <div style={LIST}>
          {hits.map((h) => (
            <button key={h.object_id} type="button" onClick={() => add(h)} style={HIT}
              onMouseDown={(e) => e.preventDefault()}
              className="bg-transparent hover:bg-bg-2">
              <span className="tabular-nums" style={{ color: 'var(--fg-3)' }}>{h.object_id}</span>
              <span className="truncate">{h.name}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

