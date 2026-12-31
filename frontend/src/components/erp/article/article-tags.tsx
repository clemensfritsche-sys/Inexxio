'use client';

import { useState } from 'react';
import { X } from 'lucide-react';
import { api } from '@/lib/api';
import { addTags } from '@/lib/article-draft';
import { useDebouncedQuery } from '@/lib/queries';
import { FieldFrame } from '@/components/form/field';
import { CHIP, HIT, LIST } from '@/components/erp/communication/people';

/**
 * ►►► **Die Merkmale eines Artikels als Chips** (Spezifikation, Inhaber 21.12.2026) – je Merkmal eines: «S355»,
 * «verzinkt», «Blech 5 mm». Enter oder Komma macht aus dem Getippten einen Chip, ✕ nimmt ihn weg. Beim Tippen schlägt
 * das ERP vor, was andere Artikel schon tragen (`api.articleTags`) – so heisst «S355» überall gleich. ◄◄◄
 * Ein langes Merkmal (ein Link) bricht im Chip um – es wird nie abgeschnitten und nie breiter als das Feld.
 * Eine Abweisung des Servers steht am Feld (`content.spec` bzw. `content.spec.<i>` am Chip).
 */
export function ArticleTags({ label, value, onChange, at, readOnly }: {
  label: string; value: string[]; onChange: (v: string[]) => void;
  at: (field: string) => string | null; readOnly: boolean;
}) {
  const [typed, setTyped] = useState('');
  const [open, setOpen] = useState(false);
  const hints = useDebouncedQuery({
    name: 'article-tags', input: open && !readOnly ? typed.trim() : null,
    ask: (q, req) => api.articleTags(q, req), what: 'Merkmale',
  });
  const offered = (hints.data ?? []).filter((t) => !value.some((v) => v.toLowerCase() === t.toLowerCase())).slice(0, 8);
  const take = (word: string) => { onChange(addTags(value, word)); setTyped(''); };
  const wrong = value.map((_, i) => at(`content.spec.${i}`));
  const problem = at('content.spec');
  return (
    <FieldFrame label={label} note={problem ? { text: problem, tone: 'danger' } : null}>
      {(id) => <div className={readOnly ? undefined : 'kt-box'} data-empty={value.length || typed ? undefined : true}
        aria-invalid={problem ? true : undefined}
        style={{ position: 'relative', display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
        {value.map((t, i) => (
          <span key={t} style={{ ...CHIP, height: 'auto', minHeight: 26, lineHeight: '18px', padding: readOnly ? '4px 10px' : '4px 4px 4px 10px',
            outline: wrong[i] ? '1px solid var(--danger)' : undefined }} data-tip={wrong[i] ?? undefined}>
            <span style={{ minWidth: 0, overflowWrap: 'anywhere' }}>{t}</span>
            {!readOnly && (
              <button type="button" aria-label={`«${t}» entfernen`} onClick={() => onChange(value.filter((_, j) => j !== i))}
                style={{ border: 0, background: 'none', padding: '15px 10px', margin: '-13px -6px -13px -8px', cursor: 'pointer', color: 'var(--fg-3)', display: 'flex', flex: 'none' }}>
                <X size={13} />
              </button>
            )}
          </span>
        ))}
        {!readOnly && (
          <input id={id} value={typed} maxLength={500}
            placeholder={value.length ? 'weiteres Merkmal …' : 'z. B. S355 – Enter macht ein Merkmal'}
            onChange={(e) => { const v = e.target.value; if (v.includes(',')) take(v); else setTyped(v); }}
            onKeyDown={(e) => {
              if (e.key === 'Enter') { e.preventDefault(); take(typed); }
              if (e.key === 'Backspace' && !typed && value.length) onChange(value.slice(0, -1));
            }}
            onFocus={() => setOpen(true)} onBlur={() => { setOpen(false); if (typed.trim()) take(typed); }}
            style={{ flex: 1, minWidth: 140, border: 0, outline: 'none', background: 'transparent', fontSize: 16,
              color: 'var(--fg-1)', height: 32 }} />
        )}
        {readOnly && !value.length && <span style={{ fontSize: 13, color: 'var(--fg-3)' }}>Keine Merkmale</span>}
        {open && offered.length > 0 && (
          <div style={LIST} role="listbox">
            {offered.map((t) => (
              <button key={t} type="button" style={{ ...HIT, overflowWrap: 'anywhere' }} className="hover:bg-bg-2"
                onMouseDown={(e) => { e.preventDefault(); take(t); }}>{t}</button>
            ))}
          </div>
        )}
      </div>}
    </FieldFrame>
  );
}
