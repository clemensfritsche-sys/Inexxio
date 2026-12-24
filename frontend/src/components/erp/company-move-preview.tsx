'use client';

import { api, ApiError } from '@/lib/api';
import { useDebouncedQuery } from '@/lib/queries';
import { formatAmount } from '@/lib/utils';
import { ErrorText } from '@/components/erp/hints';

const minus = (v: string) => (Number(v) < 0 ? `−${formatAmount(Math.abs(Number(v)))}` : formatAmount(v));

/**
 * ►► **Was eine Umbuchung ändert, bevor sie gilt** – je Zeile «vorher → nachher», gerechnet vom Server. ◄◄ Beim Umbuchen und bei der
 * Buchung des Treuhänders dieselbe; eine Abweisung steht hier als Satz.
 */
export function MovePreview({ company, origin, to, amount, day, year }: {
  company: number; origin: string; to: string; amount: string;
  /** Der Tag der Umbuchung – oder das Geschäftsjahr, in dessen Abschluss sie gehört. */
  day?: string; year?: number;
}) {
  const input = origin && to && amount.trim() && (day || year) ? { origin: Number(origin), to: Number(to), amount: amount.trim(), day, year } : null;
  const { data, error } = useDebouncedQuery({ name: `ledger-move:${company}`, input, ask: (q, req) => api.previewLedgerMove(company, q, req), what: 'Vorschau' });
  if (!input) return null;
  if (error) return <ErrorText msg={error instanceof ApiError ? error.message : 'Die Vorschau liess sich nicht rechnen.'} />;
  if (!data) return null;
  return (
    <div aria-live="polite" style={{ display: 'grid', gap: 4, fontSize: 13, color: 'var(--fg-2)' }}>
      {data.lines.map((l) => (
        <div key={l.account} style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'baseline' }}>
          <span style={{ minWidth: 0 }}>{l.name}</span>
          <span className="ix-tnum" style={{ marginLeft: 'auto', whiteSpace: 'nowrap' }}>{minus(l.before)} → <strong>{minus(l.after)}</strong></span>
        </div>
      ))}
    </div>
  );
}
