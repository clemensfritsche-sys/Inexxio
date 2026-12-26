'use client';

import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ShoppingCart } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { useAutosaveValue } from '@/lib/use-autosave';
import { Card } from '@/components/erp/detail-frame';
import { Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { DayField, Field } from '@/components/form/field';
import type { Shop } from '@/types';

const money = (v: string) => (v.trim() ? v.trim().replace(/['’\s]/g, '').replace(',', '.') : null);

/**
 * ►►► **Direkt bestellen** – der eine Schalter der Website, am Betreiber. ◄◄◄ Aus heisst: jedes Teil zeigt «Anfragen». Pausiert
 * (Ferien) ebenso, mit dem Tag. Die zwei Versandpreise gelten für alle Teile; ob Paket oder Sperrgut, folgt aus Gewicht und Massen.
 */
export function CompanyShop() {
  const { data } = useQuery({ queryKey: qk.shop(), queryFn: ({ signal }) => api.shop({ signal }), meta: { what: 'Direkt bestellen' } });
  return data ? <Form shop={data} /> : null;
}

function Form({ shop }: { shop: Shop }) {
  const qc = useQueryClient();
  const [form, setForm] = useState({
    parcel: shop.parcel == null ? '' : String(shop.parcel), bulky: shop.bulky == null ? '' : String(shop.bulky), until: shop.paused_until ?? '',
  });
  const [wrong, setWrong] = useState<{ field?: string; message: string } | null>(null);
  const act = useAction('Nicht gespeichert.');
  const refused = (e: unknown) => { if (e instanceof ApiError) setWrong({ field: e.field ?? undefined, message: e.message }); };
  const { status, errorMsg } = useAutosaveValue(form, async (v) => {
    try {
      qc.setQueryData(qk.shop(), await api.updateShop({ parcel: money(v.parcel), bulky: money(v.bulky), paused_until: v.until || null }));
      setWrong(null);
    } catch (e) { refused(e); throw e; }
  });
  const toggle = (open: boolean) => void act.run(async () => {
    qc.setQueryData(qk.shop(), await api.updateShop({ open, parcel: money(form.parcel), bulky: money(form.bulky) }));
    setWrong(null);
  }, refused);
  const at = (field: string) => (wrong?.field === field ? wrong.message : null);
  const set = (p: Partial<typeof form>) => { setForm((f) => ({ ...f, ...p })); setWrong(null); };
  const lines = shop.problem ?? (shop.parts === 1 ? '1 Teil ist jetzt direkt bestellbar.' : `${shop.parts} Teile sind jetzt direkt bestellbar.`);
  return (
    <Card title="Direkt bestellen" icon={ShoppingCart} jump anchor="shop" right={<SaveStatusIndicator status={status} errorMsg={errorMsg} />}
      info="Kunden bestellen und bezahlen ein Teil auf der Website. Bestellbar ist es mit Preis, Gewicht und Massen, wenn mindestens zwei Stück frei sind und es nicht sicherheitsrelevant ist.">
      <fieldset disabled={!shop.may_change} style={{ border: 0, padding: 0, margin: 0, display: 'grid', gap: 16 }}>
        <Segmented value={shop.open ? 'on' : 'off'} onChange={(v) => { if ((v === 'on') !== shop.open) toggle(v === 'on'); }}
          options={[{ value: 'off', label: 'Aus' }, { value: 'on', label: 'Ein' }]} />
        <div className="kt-grid2">
          <Field name="parcel" label="Versand Paket" value={form.parcel} onChange={(parcel) => set({ parcel })} currency="CHF" required
            error={at('parcel')} info="Inkl. MWST, je Paket bis 30 kg und 100 × 60 × 60 cm. Listenpreis der Post: CHF 22.50 bis 30 kg." />
          <Field name="bulky" label="Versand Sperrgut" value={form.bulky} onChange={(bulky) => set({ bulky })} currency="CHF" required
            error={at('bulky')} info="Inkl. MWST, je Stück bis 200 cm Länge. Listenpreis der Post: CHF 32.50 bis 30 kg." />
          <DayField name="paused_until" label="Pausiert bis und mit" value={form.until} onChange={(until) => set({ until })}
            info="Zum Beispiel in den Ferien. Danach geht es von selbst weiter." />
        </div>
      </fieldset>
      <Quiet>{lines}</Quiet>
      {act.error && !wrong?.field && <ErrorText msg={act.error} />}
    </Card>
  );
}
