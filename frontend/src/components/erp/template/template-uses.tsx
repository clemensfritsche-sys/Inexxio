'use client';

import { useQuery } from '@tanstack/react-query';
import { Plus, Trash2 } from 'lucide-react';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { Label } from '@/components/erp/controls';
import { ErrorText } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { Field } from '@/components/form/field';
import type { UseForm } from '@/lib/template-draft';

interface Choice { object_id: number; name: string }

const findArticles = (q: string): Promise<Choice[]> => api.articles(q)
  .then((rows) => rows.map((a) => ({ object_id: a.object_id, name: a.name })));

/** Ein Eintrag: der Artikel und – nur bei Material – die Menge. Ob er ein Betriebsmittel ist, sagt seine Fassung. */
function UseLine({ base, u, may, error, onChange, onRemove }: {
  base: string; u: UseForm; may: boolean; error: { field: string | null; msg: string | null };
  onChange: (u: UseForm) => void; onRemove: () => void;
}) {
  const msg = (f: string) => (error.field === `${base}.${f}` || (f === '' && error.field === base) ? error.msg : null);
  const article = useQuery({
    queryKey: qk.article(u.article ?? 0), enabled: u.article != null, meta: { what: 'Artikel' },
    queryFn: ({ signal }) => api.article(u.article ?? 0, { signal }),
  }).data;
  const tool = article?.draft.asset === true;
  const unit = typeof article?.draft.unit === 'string' ? article.draft.unit : null;
  return (
    <div data-field={base} style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
      <div style={{ flex: '1 1 240px', minWidth: 0 }}>
        <ObjectSelect<Choice> value={u.article} find={findArticles} required disabled={!may}
          selected={article ? { object_id: article.object_id, name: article.name } : null}
          placeholder="Artikel – Nummer oder Name" error={msg('article') ?? msg('')}
          onChange={(id) => onChange({ ...u, article: id })} />
      </div>
      {/* Steht an einem Betriebsmittel noch eine Menge, bleibt das Feld – sonst liesse sie sich nicht leeren. */}
      {tool && !u.quantity ? (
        <span style={{ width: 150, fontSize: 12.5, color: 'var(--fg-3)', alignSelf: 'center' }}>Betriebsmittel – ohne Menge</span>
      ) : (
        <div style={{ width: 150 }}>
          <Field name={`${base}.quantity`} label={unit ? `Menge je Stück (${unit})` : 'Menge je Stück'} value={u.quantity}
            readOnly={!may} maxLength={20} onChange={(quantity) => onChange({ ...u, quantity })} error={msg('quantity')}
            info="In der Einheit des Artikels. Leer bei einem Betriebsmittel – es wird belegt, nicht verbraucht." />
        </div>
      )}
      {may && <button type="button" className="erp-actbtn erp-actbtn-icon" aria-label="Eintrag entfernen"
        onClick={onRemove} style={{ marginBottom: 4 }}><Trash2 size={14} /></button>}
    </div>
  );
}

/**
 * ►►► **Womit ein Schritt gemacht wird** (E12, R11): je Eintrag ein Artikel und – bei Material – die Menge je Stück;
 * ein Betriebsmittel (Presse, Prüfgerät) ohne Menge, es wird belegt, nie verbraucht. Ob es passt, sagt der Server am
 * Feld `content.steps.<i>.uses.<j>.<feld>`. ◄◄◄
 */
export function UsesEditor({ at, uses, may, error, onChange }: {
  at: string; uses: UseForm[]; may: boolean; error: { field: string | null; msg: string | null };
  onChange: (u: UseForm[]) => void;
}) {
  if (!may && !uses.length) return null;
  return (
    <div style={{ display: 'grid', gap: 8 }}>
      <Label>Womit</Label>
      {uses.map((u, j) => (
        <UseLine key={j} base={`${at}.uses.${j}`} u={u} may={may} error={error}
          onChange={(x) => onChange(uses.map((y, k) => (k === j ? x : y)))}
          onRemove={() => onChange(uses.filter((_, k) => k !== j))} />
      ))}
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
