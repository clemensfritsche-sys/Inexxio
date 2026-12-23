'use client';

import { useQuery } from '@tanstack/react-query';
import { Plus, Square, SquareCheck, Trash2 } from 'lucide-react';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { joined } from '@/lib/words';
import { Label } from '@/components/erp/controls';
import { Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { ObjectSelect } from '@/components/erp/object-select';
import { Skeleton } from '@/components/erp/skeleton';
import { ActionButton, Steady } from '@/components/erp/ui/action';
import { Field } from '@/components/form/field';
import type { Inside } from '@/types';
import type { Extra, RemovalDraft } from '@/lib/removal-draft';

interface Choice { object_id: number; name: string }

/**
 * ►►► **Was aus dem Gerät kommt** (E14, W15) – wählbar, was laut ERP darin steckt (ein ganzes Stück behält seine
 * Nummer, von einer Menge auch ein Teil); dazu Teile, die nie erfasst wurden, mit ihrem Artikel. ◄◄◄
 */
export function Removals({ device, draft, onChange, findArticles }: {
  device: number; draft: RemovalDraft; onChange: (d: RemovalDraft) => void; findArticles: (q: string) => Promise<Choice[]>;
}) {
  const q = useQuery({
    queryKey: qk.inside(device), queryFn: ({ signal }) => api.pieceInside(device, { signal }), meta: { what: 'Was darin steckt' },
  });
  const extra = (i: number, part: Partial<Extra>) => onChange({ ...draft, extras: draft.extras.map((x, k) => (k === i ? { ...x, ...part } : x)) });
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <Label missing={!Object.keys(draft.uses).length && !draft.extras.some((x) => x.article != null)}>Was wird ausgebaut?</Label>
      {!q.data ? <Skeleton lines={2} /> : !q.data.length ? <Quiet>Laut ERP steckt nichts darin.</Quiet>
        : q.data.map((x) => <InsideRow key={x.use} x={x} draft={draft} onChange={onChange} />)}
      {draft.extras.map((x, i) => (
        <div key={i} style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <div style={{ flex: '1 1 240px', minWidth: 0 }}>
            <ObjectSelect<Choice> label="Teil, das nie erfasst wurde" value={x.article} find={findArticles} required
              placeholder="Artikel – Nummer oder Name" onChange={(id) => extra(i, { article: id })} />
          </div>
          <div style={{ width: 110 }}>
            <Field name={`removals.${i}.count`} label="Anzahl" value={x.count} onChange={(count) => extra(i, { count })} decimals={0} />
          </div>
          {x.quantity && (
            <div style={{ width: 110 }}>
              <Field name={`removals.${i}.quantity`} label="Menge je Stück" value={x.quantity} onChange={(quantity) => extra(i, { quantity })} decimals={3} />
            </div>
          )}
          <Steady><ActionButton icon={Trash2} label="Wegnehmen" onClick={() => onChange({ ...draft, extras: draft.extras.filter((_, k) => k !== i) })} /></Steady>
        </div>
      ))}
      <Steady>
        <ActionButton icon={Plus} label="Teil, das nie erfasst wurde" tip="Ältere Geräte: das Stück entsteht neu, ohne Preis."
          onClick={() => onChange({ ...draft, extras: [...draft.extras, { article: null, count: '1' }] })} />
      </Steady>
    </div>
  );
}

function InsideRow({ x, draft, onChange }: { x: Inside; draft: RemovalDraft; onChange: (d: RemovalDraft) => void }) {
  const chosen = x.use in draft.uses;
  const toggle = () => {
    const uses = { ...draft.uses };
    if (chosen) delete uses[x.use]; else uses[x.use] = '';
    onChange({ ...draft, uses });
  };
  return (
    <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap', fontSize: 13 }}>
      <Steady>
        <ActionButton icon={chosen ? SquareCheck : Square} label={chosen ? 'Nicht ausbauen' : 'Ausbauen'} tone={chosen ? 'primary' : 'neutral'} onClick={toggle} />
      </Steady>
      <ObjId value={x.piece.object_id} /><span>{x.piece.name}</span>
      <span style={{ color: 'var(--fg-3)' }}>{joined([`${Number(x.quantity)} ${x.unit}`, x.whole ? 'ganzes Stück, behält seine Nummer' : null])}</span>
      {chosen && !x.whole && (
        <span style={{ width: 130 }}>
          <Field name={`use.${x.use}`} label={`Menge (${x.unit})`} value={draft.uses[x.use]} placeholder={String(Number(x.quantity))}
            onChange={(v) => onChange({ ...draft, uses: { ...draft.uses, [x.use]: v } })} info="Leer: alles." />
        </span>
      )}
    </div>
  );
}
