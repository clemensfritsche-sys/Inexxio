'use client';

import { useState } from 'react';
import { PenLine } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { Skeleton } from '@/components/erp/skeleton';
import { ActionButton } from '@/components/erp/ui/action';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import { Field } from '@/components/form/field';
import type { RateMonth as Month } from '@/types';

/**
 * ►►► **Die Kurse** (E5b-1, §2.5) – Teil des Abschnitts «Geld» am Betreiber, nur der Admin. ◄◄◄ Je Währung, die an
 * Belegen vorkommt (Etiketten-Reihe, kein `<select>`), die letzten zwölf Monate und der nächste als `LedgerRow`;
 * an jeder Zeile «Kurs eintragen» bzw. «Berichtigen» (Monat und Währung stehen durch die Zeile fest, eingegeben
 * wird nur der Kurs). Ein Eintrag ist append-only, der jüngste gilt; die Regeln sagt der Server am Feld.
 */
export function Rates() {
  const view = useQuery({
    queryKey: qk.rates(),
    queryFn: ({ signal }) => api.rates({ signal }),
    meta: { what: 'Kurse' },
  }).data;
  const [picked, setPicked] = useState<string | null>(null);
  if (!view) return <Skeleton rows={3} />;
  const all = view.currencies ?? [];
  const current = all.find((c) => c.currency === picked) ?? all[0];
  if (!current) return <Quiet>Keine fremde Währung im Gebrauch.</Quiet>;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {all.length > 1 && (
        <Segmented value={current.currency} onChange={setPicked}
          options={all.map((c) => ({ value: c.currency, label: c.currency }))} />
      )}
      <div data-tip={view.hint} style={{ fontSize: 12, color: 'var(--fg-3)' }}>
        {view.source} CHF/{current.currency}
      </div>
      <div style={{ display: 'flex', flexDirection: 'column' }}>
        {(current.months ?? []).map((m) => <RateRow key={m.month} currency={current.currency} month={m} />)}
      </div>
    </div>
  );
}

/** Ein Monat: der geltende Kurs (fehlt: «fehlt»), wie oft berichtigt; die Handlung öffnet das Feld darunter. */
function RateRow({ currency, month: m }: { currency: string; month: Month }) {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [rate, setRate] = useState('');
  const [field, setField] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht eingetragen.');
  const save = async () => {
    setField(null);
    const res = await run(() => api.enterRate({ currency, month: m.month, rate: rate.trim() }),
      (e) => setField(e instanceof ApiError ? e.field ?? null : null));
    if (res) { qc.setQueryData(qk.rates(), res); setOpen(false); setRate(''); }
  };
  const label = m.rate ? 'Berichtigen' : 'Kurs eintragen';
  return (
    <div style={{ padding: '6px 0', borderBottom: '1px solid var(--border-1)', display: 'flex', flexDirection: 'column', gap: 8 }}>
      <LedgerRow ident={m.words}
        meta={m.corrected ? (m.corrected === 1 ? '1× berichtigt' : `${m.corrected}× berichtigt`) : null}
        actions={<ActionButton icon={PenLine} label={label} onClick={() => setOpen((o) => !o)} />}
        amount={m.rate
          ? <Amount value={m.rate} decimals={m.rate.split('.')[1]?.length ?? 5} />
          : <span style={{ color: 'var(--warning)', fontSize: 12.5 }}>fehlt</span>} />
      {open && (
        <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <div style={{ maxWidth: 200 }}>
            <Field name="rate" label={`Kurs ${m.words}`} value={rate} onChange={setRate} required autoFocus
              placeholder={m.rate ?? '0.94000'} info={`CHF für 1 ${currency}, bis sechs Stellen.`}
              error={field === 'rate' ? error : null} onEnter={() => void save()} />
          </div>
          <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={busy || !rate.trim()}
            onClick={() => void save()}>{label}</button>
        </div>
      )}
      {error && field !== 'rate' && <ErrorText msg={error} />}
    </div>
  );
}
