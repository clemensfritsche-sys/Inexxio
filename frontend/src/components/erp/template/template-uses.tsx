'use client';

import { useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { api } from '@/lib/api';
import { Label } from '@/components/erp/controls';
import { ErrorText } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { Field } from '@/components/form/field';
import type { UseForm } from '@/lib/template-draft';

interface Choice { object_id: number; name: string }

const findArticles = (q: string): Promise<Choice[]> => api.articles(q)
  .then((rows) => rows.map((a) => ({ object_id: a.object_id, name: a.name })));

/**
 * ►►► **Womit ein Schritt gemacht wird** (E12, R11): je Eintrag ein Artikel und – bei Material – die Menge je Stück;
 * ein Betriebsmittel (Presse, Prüfgerät) ohne Menge, es wird belegt, nie verbraucht. Ob es passt, sagt der Server am
 * Feld `content.steps.<i>.uses.<j>.<feld>`. ◄◄◄
 */
export function UsesEditor({ at, uses, may, error, onChange }: {
  at: string; uses: UseForm[]; may: boolean; error: { field: string | null; msg: string | null };
  onChange: (u: UseForm[]) => void;
}) {
  const [names, setNames] = useState<Record<number, string>>({});
  if (!may && !uses.length) return null;
  return (
    <div style={{ display: 'grid', gap: 8 }}>
      <Label>Womit</Label>
      {uses.map((u, j) => {
        const base = `${at}.uses.${j}`;
        const msg = (f: string) => (error.field === `${base}.${f}` || (f === '' && error.field === base) ? error.msg : null);
        const set = (part: Partial<UseForm>) => onChange(uses.map((x, k) => (k === j ? { ...x, ...part } : x)));
        return (
          <div key={j} style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
            <div style={{ flex: '1 1 240px', minWidth: 0 }}>
              <ObjectSelect<Choice> value={u.article} find={findArticles} required disabled={!may}
                selected={u.article != null && names[u.article] ? { object_id: u.article, name: names[u.article] } : null}
                placeholder="Artikel – Nummer oder Name" error={msg('article') ?? msg('')}
                onChange={(id, option) => {
                  if (id != null && option) setNames({ ...names, [id]: option.name });
                  set({ article: id });
                }} />
            </div>
            <div style={{ width: 130 }}>
              <Field name={`${base}.quantity`} label="Menge je Stück" value={u.quantity} readOnly={!may} maxLength={20}
                onChange={(quantity) => set({ quantity })} error={msg('quantity')} placeholder="0.4"
                info="In der Einheit des Artikels. Leer bei einem Betriebsmittel – es wird belegt, nicht verbraucht." />
            </div>
            {may && <button type="button" className="erp-actbtn erp-actbtn-icon" aria-label="Eintrag entfernen"
              onClick={() => onChange(uses.filter((_, k) => k !== j))} style={{ marginBottom: 4 }}><Trash2 size={14} /></button>}
          </div>
        );
      })}
      {error.field === `${at}.uses` && error.msg && <ErrorText msg={error.msg} />}
      {may && (
        <button type="button" className="erp-actbtn erp-actbtn-neutral" style={{ justifySelf: 'start' }}
          onClick={() => onChange([...uses, { article: null, quantity: '' }])}>
          <Plus size={14} aria-hidden /> Womit
        </button>
      )}
    </div>
  );
}
