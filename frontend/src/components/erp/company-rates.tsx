'use client';

import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction, fieldOf } from '@/lib/use-action';
import { Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { Skeleton } from '@/components/erp/skeleton';
import { Field } from '@/components/form/field';
import { joined } from '@/lib/words';
import type { RateMonth as Month } from '@/types';

/**
 * ►►► **Die Kurse** (E5b-1, §2.5) – Teil des Abschnitts «Geld» am Betreiber, nur der Admin. ◄◄◄ Je Währung, die an
 * Belegen vorkommt (Etiketten-Reihe, kein `<select>`), die letzten zwölf Monate und der nächste als kleine
 * Flächen; ein Klick öffnet das Feld darunter (eingegeben wird nur der Kurs). Ein Eintrag ist append-only, der jüngste gilt; die Regeln sagt der Server am Feld.
 */
export function Rates() {
  const view = useQuery({
    queryKey: qk.rates(),
    queryFn: ({ signal }) => api.rates({ signal }),
    meta: { what: 'Kurse' },
  }).data;
  const [picked, setPicked] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  if (!view) return <Skeleton rows={3} />;
  const all = view.currencies ?? [];
  const current = all.find((c) => c.currency === picked) ?? all[0];
  if (!current) return <Quiet>Keine fremde Währung im Gebrauch.</Quiet>;
  const months = current.months ?? [];
  const month = months.find((m) => m.month === open);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {all.length > 1 && (
        <Segmented value={current.currency} onChange={setPicked}
          options={all.map((c) => ({ value: c.currency, label: c.currency }))} />
      )}
      <div data-tip={view.hint} style={{ fontSize: 13, color: 'var(--fg-3)' }}>{view.source} CHF/{current.currency}</div>
      <div className="erp-cells" style={{ '--cell': '132px' } as React.CSSProperties}>
        {months.map((m) => (
          <button key={m.month} type="button" className="erp-cell" aria-expanded={open === m.month}
            data-tip={joined([m.rate ? 'Berichtigen' : 'Kurs eintragen', m.corrected ? `${m.corrected}× berichtigt` : null])}
            onClick={() => setOpen(open === m.month ? null : m.month)}>
            <div><small>{m.words}</small>
              <b className="ix-tnum" style={m.rate ? undefined : { color: 'var(--warning)' }}>{m.rate ?? 'fehlt'}</b></div>
          </button>
        ))}
      </div>
      {month && <RateForm key={`${current.currency}:${month.month}`} currency={current.currency} month={month} onDone={() => setOpen(null)} />}
    </div>
  );
}

/** Der Kurs eines Monats – eintragen oder berichtigen; Monat und Währung stehen durch die Kachel fest. */
function RateForm({ currency, month: m, onDone }: { currency: string; month: Month; onDone: () => void }) {
  const qc = useQueryClient();
  const [rate, setRate] = useState('');
  const [field, setField] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht eingetragen.');
  const save = async () => {
    setField(null);
    const res = await run(() => api.enterRate({ currency, month: m.month, rate: rate.trim() }),
      (e) => setField(fieldOf(e)));
    if (res) { qc.setQueryData(qk.rates(), res); onDone(); }
  };
  return (
    <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
      <div style={{ maxWidth: 200 }}>
        <Field name="rate" label={`Kurs ${m.words}`} value={rate} onChange={setRate} required autoFocus
          placeholder={m.rate ?? '0.94000'} info={`CHF für 1 ${currency}, bis sechs Stellen.`}
          error={field === 'rate' ? error : null} onEnter={() => void save()} />
      </div>
      <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !rate.trim()}
        onClick={() => void save()}>{m.rate ? 'Berichtigen' : 'Kurs eintragen'}</button>
      {error && field !== 'rate' && <ErrorText msg={error} />}
    </div>
  );
}
