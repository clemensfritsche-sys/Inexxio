'use client';

import { Trash2 } from 'lucide-react';
import { MONEY_LINE_KINDS, MONEY_UNITS, type MoneyUnit } from '@/lib/vocab';
import { keptRest, restOf, type DraftLine } from '@/lib/order-draft-lines';
import { joined } from '@/lib/words';
import { Label, Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ActionButton, Steady } from '@/components/erp/ui/action';
import { Field } from '@/components/form/field';

const UNITS = Object.keys(MONEY_UNITS) as MoneyUnit[];
export const FIRST_UNIT = UNITS[0];
const KINDS = [{ value: 'goods', label: MONEY_LINE_KINDS.goods }, { value: 'work', label: MONEY_LINE_KINDS.work }];

/**
 * ►► **Die Positionen, die ein Vorschlag mitbringt** – jede änderbar, bevor der Auftrag entsteht; sie gehen mit «Anlegen» in
 * einem Schritt mit. ◄◄ Weitere kommen wie immer am Auftrag dazu. Eine Abweisung steht am Feld, das sie nennt.
 */
export function NewOrderLines({ lines, currency, onChange, refused }: {
  lines: DraftLine[]; currency: string; onChange: (l: DraftLine[]) => void; refused: Record<string, string>;
}) {
  const set = (i: number, part: Partial<DraftLine>) => onChange(lines.map((l, k) => (k === i ? { ...l, ...part } : l)));
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      {lines.map((l, i) => {
        const at = (f: string) => refused[`lines.${i}.${f}`] ?? null;
        const own = ['text', 'quantity', 'price'];
        const other = Object.entries(refused).filter(([k]) => k === `lines.${i}`
          || (k.startsWith(`lines.${i}.`) && !own.includes(k.slice(`lines.${i}.`.length)))).map(([, v]) => v);
        const rest = restOf(l);
        return (
          <div key={i} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <Field name={`lines.${i}.text`} label={`Position ${i + 1}`} value={l.text} required maxLength={500}
              onChange={(text) => set(i, { text })} error={at('text')} />
            <div style={{ display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 120px), 1fr))' }}>
              <Field name={`lines.${i}.quantity`} label="Menge" value={l.quantity} decimals={3}
                onChange={(quantity) => set(i, { quantity })} error={at('quantity')} />
              <Field name={`lines.${i}.price`} label="Preis netto je Einheit" currency={currency} value={l.price} decimals={2} required
                onChange={(price) => set(i, { price })} error={at('price')} />
            </div>
            <div>
              <Label>Einheit</Label>
              <Segmented value={l.unit} onChange={(unit) => set(i, { unit })} options={UNITS.map((u) => ({ value: u, label: u }))} />
            </div>
            <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
              <Segmented value={l.kind === 'goods' ? 'goods' : 'work'}
                onChange={(v) => { if ((v === 'goods') !== (l.kind === 'goods')) set(i, { kind: v, rest: keptRest(l) }); }} options={KINDS} />
              <Steady><ActionButton icon={Trash2} label="Wegnehmen" onClick={() => onChange(lines.filter((_, k) => k !== i))} /></Steady>
            </div>
            {rest.length > 0 && <Quiet>{joined(rest)}</Quiet>}
            {other.map((x) => <ErrorText key={x} msg={x} />)}
          </div>
        );
      })}
    </div>
  );
}
