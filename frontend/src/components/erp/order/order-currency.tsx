'use client';

import { useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { SALE_CURRENCIES, type SaleCurrency } from '@/lib/vocab';
import { Label, Segmented } from '@/components/erp/controls';
import { ErrorText } from '@/components/erp/hints';
import type { OrderMoney as Money } from '@/types';

/** Die Währungen, in denen verkauft wird (generiert, `money.SALE_CURRENCIES`). */
const OPTIONS = Object.keys(SALE_CURRENCIES).map((c) => ({ value: c, label: c }));

/**
 * ►►► **Die Währung des Belegs** (E5b-1, W1–W2): vorbelegt aus dem Land der Rechnungsanschrift; als Segment
 * «CHF · EUR» nur bis zum ersten Papier – danach steht sie fest (der Satz des Servers `currency_why` im Hover).
 * Ein Wechsel rechnet nichts um: «Die Preise bleiben Zahlen …» (`currency_note`). ◄◄◄
 */
export function CurrencyChoice({ order, money }: { order: number; money: Money }) {
  const qc = useQueryClient();
  const { busy, error, run } = useAction('Nicht geändert.');
  if (money.currency_why) return null;
  const pick = async (v: string) => {
    if (v === money.currency) return;
    const res = await run(() => api.setOrderCurrency(order, v as SaleCurrency));
    if (res) qc.setQueryData(qk.orderMoney(order), res);
  };
  return (
    <div style={{ maxWidth: 280, paddingBottom: 8 }}>
      <Label>Währung</Label>
      <Segmented value={money.currency} disabled={busy} onChange={(v) => void pick(v)} options={OPTIONS}
        tip={money.currency_note ?? undefined} />
      {money.currency !== 'CHF' && money.currency_note && (
        <p style={{ margin: '6px 0 0', fontSize: 12, color: 'var(--fg-3)' }}>{money.currency_note}</p>
      )}
      {error && <ErrorText msg={error} />}
    </div>
  );
}

/**
 * **Die Kurszeile** am Stand (§2.5): bei Fremdwährung leise «Kurs 0.94000 CHF/EUR | März 2027», die Quelle im
 * Hover; fehlt der Kurs des Monats, der Satz des Halts. In CHF nichts.
 */
export function RateLine({ money }: { money: Money }) {
  if (!money.rate_line) return null;
  return (
    <p style={{ margin: 0, fontSize: 12, color: 'var(--fg-3)', fontVariantNumeric: 'tabular-nums' }}
      data-tip={money.rate_hint ?? undefined}>
      {money.rate_line}
    </p>
  );
}
