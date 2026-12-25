'use client';

import { useMemo, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Globe } from 'lucide-react';
import { ApiError, api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAutosaveValue } from '@/lib/use-autosave';
import { formatAmount } from '@/lib/utils';
import { Card } from '@/components/erp/detail-frame';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { Field, SelectField } from '@/components/form/field';
import type { ArticleSale } from '@/types';

/**
 * ►►► **Verkauf** – der Platz des Artikels auf der Website und die Preisspanne, die dort steht. ◄◄◄ Fragen und Bilder
 * gehören der Website; gepflegt wird hier nur der Preis. Speichert selbst (Auto-Save) und gilt sofort öffentlich – darum
 * sagt ein Satz, was die Website jetzt zeigt.
 */
export function ArticleSaleCard({ articleId }: { articleId: number }) {
  const { data } = useQuery({
    queryKey: qk.articleSale(articleId),
    queryFn: ({ signal }) => api.articleSale(articleId, { signal }),
    meta: { what: 'Verkauf' },
  });
  return data ? <SaleForm key={articleId} articleId={articleId} sale={data} /> : null;
}

const str = (v: unknown): string => (v == null ? '' : String(Number(v)));
const amount = (v: string): string | null => (v.trim() ? v.trim().replace(/['’\s]/g, '').replace(',', '.') : null);

function SaleForm({ articleId, sale }: { articleId: number; sale: ArticleSale }) {
  const qc = useQueryClient();
  const [form, setForm] = useState({ place: sale.place ?? '', low: str(sale.price_from), high: str(sale.price_to) });
  const [wrong, setWrong] = useState<{ field?: string; message: string } | null>(null);
  const value = useMemo(() => form, [form]);
  const { status, errorMsg } = useAutosaveValue(value, async (v) => {
    try {
      const saved = await api.updateArticleSale(articleId, {
        place: v.place || null, price_from: amount(v.low), price_to: amount(v.high),
      });
      qc.setQueryData(qk.articleSale(articleId), saved);
      setWrong(null);
    } catch (e) {
      if (e instanceof ApiError) setWrong({ field: e.field ?? undefined, message: e.message });
      throw e;
    }
  });
  const set = (p: Partial<typeof form>) => { setForm((x) => ({ ...x, ...p })); setWrong(null); };
  const at = (field: string) => (wrong?.field === field ? wrong.message : null);
  const grid = { display: 'grid', gap: 16, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 240px), 1fr))' } as const;
  return (
    <Card title="Verkauf" icon={Globe} jump anchor="verkauf" right={<SaveStatusIndicator status={status} errorMsg={errorMsg} />}
      info="Was die öffentliche Website zu diesem Artikel zeigt – gilt sofort.">
      <div style={grid}>
        <SelectField name="place" label="Auf der Website als" value={form.place} onChange={(place) => set({ place })} error={at('place')}
          options={[{ value: '', label: 'Nicht auf der Website' }, ...sale.places.map((p) => ({ value: p.key, label: p.label }))]}
          info="Je Platz ein Artikel." />
        <Field name="price_from" label="Preis von" value={form.low} onChange={(low) => set({ low })} currency="CHF"
          error={at('price_from')} info="Inkl. MWST und Montage, so wie er auf der Website steht." />
        <Field name="price_to" label="Preis bis" value={form.high} onChange={(high) => set({ high })} currency="CHF"
          error={at('price_to')} info="Höchstens das Vierfache von «von», damit kein Tippfehler hinausgeht." />
      </div>
      <p className="ix-tnum" style={{ marginTop: 12, fontSize: 13, color: 'var(--fg-2)' }}>
        {sale.problem ?? `Auf der Website steht: CHF ${formatAmount(sale.price_from)} bis ${formatAmount(sale.price_to)}.`}
      </p>
    </Card>
  );
}
