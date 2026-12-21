'use client';

import { useMemo, useState } from 'react';
import { api } from '@/lib/api';
import { useAutosaveValue } from '@/lib/use-autosave';
import { Label, Segmented } from '@/components/erp/controls';
import { Card } from '@/components/erp/detail-frame';
import { DocumentField } from '@/components/erp/document-field';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { DayField, Field } from '@/components/form/field';
import type { Article } from '@/types';

/** Was ohne Fassung am Artikel steht – als Text, wie getippt. */
interface Books {
  min_stock: string; check_months: string; warranty_months: string;
  activated: boolean; acquisition_value: string; acquisition_date: string;
}

const str = (v: unknown): string => (v == null ? '' : String(v));
const whole = (v: string): number | null => (v.trim() ? Number(v.trim()) : null);
const amount = (v: string): string | null => (v.trim() ? v.trim().replace(/['’\s]/g, '').replace(',', '.') : null);

function booksOf(a: Article): Books {
  return {
    min_stock: str(a.min_stock), check_months: str(a.check_months), warranty_months: str(a.warranty_months),
    activated: a.activated, acquisition_value: str(a.acquisition_value), acquisition_date: str(a.acquisition_date),
  };
}

/**
 * ►►► **Stammdaten** – was ohne Fassung am Artikel steht und sich jederzeit ändern darf: Mindestbestand,
 * Prüfintervall, Garantie; an einem Betriebsmittel dazu «aktiviert» mit Anschaffungswert, Datum und Beleg
 * (Pflichtfeld `article.purchase`). Speichert selbst (Auto-Save). ◄◄◄
 */
export function ArticleBooks({ article, onChanged }: { article: Article; onChanged: (a: Article) => void }) {
  const [b, setB] = useState<Books>(() => booksOf(article));
  const value = useMemo(() => b, [b]);
  const { status, errorMsg } = useAutosaveValue(value, async (v) => {
    onChanged(await api.updateArticle(article.object_id, {
      min_stock: amount(v.min_stock), check_months: whole(v.check_months), warranty_months: whole(v.warranty_months),
      ...(article.asset_problem ? {} : {
        activated: v.activated, acquisition_value: v.activated ? amount(v.acquisition_value) : null,
        acquisition_date: v.activated && v.acquisition_date ? v.acquisition_date : null,
      }),
    }));
  });
  const set = (p: Partial<Books>) => setB((x) => ({ ...x, ...p }));
  const grid = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 180px), 1fr))' } as const;
  return (
    <Card title="Stammdaten" jump right={<SaveStatusIndicator status={status} errorMsg={errorMsg} />}
      info="Gilt ohne Fassung – ändert sich jederzeit.">
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <div style={grid}>
          <Field name="min_stock" label="Mindestbestand" value={b.min_stock} onChange={(min_stock) => set({ min_stock })}
            decimals={3} info="In der Einheit des Artikels; leer = keiner." />
          <Field name="check_months" label="Prüfintervall (Monate)" value={b.check_months}
            onChange={(check_months) => set({ check_months })} decimals={0} info="1 bis 240; leer = keins." />
          <Field name="warranty_months" label="Garantie (Monate)" value={b.warranty_months}
            onChange={(warranty_months) => set({ warranty_months })} decimals={0}
            info="Freiwillig, zusätzlich zur gesetzlichen Gewährleistung – die gilt immer. Ab Lieferung bzw. Abnahme, 1 bis 240 Monate; leer = keine Garantie." />
        </div>
        {!article.asset_problem && (
          <div>
            <Label>Aktiviert</Label>
            <Segmented value={b.activated ? 'yes' : 'no'} onChange={(v) => set({ activated: v === 'yes' })}
              options={[{ value: 'yes', label: 'Ja', tip: 'In der Buchhaltung als Anlagevermögen geführt.' },
                { value: 'no', label: 'Nein' }]} />
          </div>
        )}
        {!article.asset_problem && b.activated && (
          <div style={grid}>
            <Field name="acquisition_value" label="Anschaffungswert" value={b.acquisition_value}
              onChange={(acquisition_value) => set({ acquisition_value })} decimals={2} currency="CHF" />
            <DayField name="acquisition_date" label="Anschaffungsdatum" value={b.acquisition_date}
              onChange={(acquisition_date) => set({ acquisition_date })} />
            {article.activated && (
              <DocumentField value={article.purchase?.object_id ?? null} label="Beleg" field="Beleg der Anschaffung"
                required={false} seed={{ art: 'Rechnung' }}
                target={{ object_id: article.object_id, field: 'article.purchase', extra: {}, label: 'Artikel' }} />
            )}
          </div>
        )}
      </div>
    </Card>
  );
}
