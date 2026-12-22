'use client';

import { useMemo, useState } from 'react';
import { api } from '@/lib/api';
import { useAutosaveValue } from '@/lib/use-autosave';
import { Card } from '@/components/erp/detail-frame';
import { ObjectSelect } from '@/components/erp/object-select';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { Field } from '@/components/form/field';
import type { Article } from '@/types';

/** Was ohne Fassung am Artikel steht – als Text, wie getippt. */
interface Books {
  min_stock: string; check_months: string; check_meter: string; warranty_months: string;
  deadline_lead_days: string; deadline_template: number | null;
}

interface Choice { object_id: number; name: string }

const str = (v: unknown): string => (v == null ? '' : String(v));
const whole = (v: string): number | null => (v.trim() ? Number(v.trim()) : null);
const amount = (v: string): string | null => (v.trim() ? v.trim().replace(/['’\s]/g, '').replace(',', '.') : null);

const findTemplates = (q: string): Promise<Choice[]> => api.templates(q)
  .then((rows) => rows.filter((t) => t.versions.length > 0).map((t) => ({ object_id: t.object_id, name: t.name })));

function booksOf(a: Article): Books {
  return {
    min_stock: str(a.min_stock), check_months: str(a.check_months), check_meter: str(a.check_meter),
    warranty_months: str(a.warranty_months), deadline_lead_days: str(a.deadline_lead_days),
    deadline_template: a.deadline_template?.object_id ?? null,
  };
}

/**
 * ►►► **Stammdaten** – was ohne Fassung am Artikel steht und sich jederzeit ändern darf: Mindestbestand, Garantie,
 * Prüfintervall (Monate, Zähler) und was eine Frist seiner Stücke auslöst (E14): Vorlauf und Vorlage für «Starten».
 * Speichert selbst (Auto-Save). Die Anlage steht am Stück. ◄◄◄
 */
export function ArticleBooks({ article, onChanged }: { article: Article; onChanged: (a: Article) => void }) {
  const [b, setB] = useState<Books>(() => booksOf(article));
  const value = useMemo(() => b, [b]);
  const { status, errorMsg } = useAutosaveValue(value, async (v) => {
    onChanged(await api.updateArticle(article.object_id, {
      min_stock: amount(v.min_stock), check_months: whole(v.check_months), check_meter: whole(v.check_meter),
      warranty_months: whole(v.warranty_months), deadline_lead_days: whole(v.deadline_lead_days),
      deadline_template: v.deadline_template,
    }));
  });
  const set = (p: Partial<Books>) => setB((x) => ({ ...x, ...p }));
  const grid = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 180px), 1fr))' } as const;
  const template = article.deadline_template;
  return (
    <Card title="Stammdaten" jump right={<SaveStatusIndicator status={status} errorMsg={errorMsg} />}
      info="Gilt ohne Fassung – ändert sich jederzeit.">
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <div style={grid}>
          <Field name="min_stock" label="Mindestbestand" value={b.min_stock} onChange={(min_stock) => set({ min_stock })}
            decimals={3} info="In der Einheit des Artikels; leer = keiner." />
          <Field name="warranty_months" label="Garantie (Monate)" value={b.warranty_months}
            onChange={(warranty_months) => set({ warranty_months })} decimals={0}
            info="Freiwillig, zusätzlich zur gesetzlichen Gewährleistung – die gilt immer. Ab Lieferung bzw. Abnahme, 1 bis 240 Monate; leer = keine Garantie." />
        </div>
        <div style={grid}>
          <Field name="check_months" label="Prüfintervall (Monate)" value={b.check_months}
            onChange={(check_months) => set({ check_months })} decimals={0} info="1 bis 240; leer = keins." />
          <Field name="check_meter" label="Prüfintervall (Zähler)" value={b.check_meter}
            onChange={(check_meter) => set({ check_meter })} decimals={0}
            info="Alle so viele Betriebsstunden oder Kilometer; mit den Monaten gilt das frühere. Den Stand liefert ein Prüfpunkt «Zählerstand». Leer = keins." />
          <Field name="deadline_lead_days" label="Frist melden (Tage vorher)" value={b.deadline_lead_days} placeholder="30"
            onChange={(deadline_lead_days) => set({ deadline_lead_days })} decimals={0}
            info="So viele Tage vor «gültig bis» wird die Frist eines Stücks zur Aufgabe; leer = 30." />
        </div>
        <div style={{ maxWidth: 420 }}>
          <ObjectSelect<Choice> label="Vorlage für «Starten»" value={b.deadline_template} find={findTemplates}
            selected={template && template.object_id === b.deadline_template ? { object_id: template.object_id, name: template.name ?? '' } : null}
            placeholder="Vorlage – Nummer oder Name" emptyOption="Keine"
            onChange={(id) => set({ deadline_template: id })} />
        </div>
      </div>
    </Card>
  );
}
