'use client';

import { useState } from 'react';
import { LockKeyhole } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { dayWritten, today } from '@/lib/when';
import { Card } from '@/components/erp/detail-frame';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { Skeleton } from '@/components/erp/skeleton';
import { DayField } from '@/components/form/field';

/** Der Vorschlag: das Monatsende nach dem bisherigen Abschluss – sonst das Ende des Vormonats. */
function proposal(closed: string | null | undefined): string {
  if (!closed) {
    const now = new Date();
    return today(new Date(now.getFullYear(), now.getMonth(), 0));
  }
  const [y, m] = closed.split('-').map(Number);
  return today(new Date(y, m + 1, 0));
}

/**
 * ►►► **Die Bücher einer eigenen Gesellschaft** (Neubau E2, Tor T13) – nur der Admin. ◄◄◄
 * «Abgeschlossen bis» und «Abschliessen» bis zu einem Monatsende. Endgültig: eine Periode öffnet sich
 * nie wieder, darum fragt der Knopf einmal nach. Welche Tage gehen, sagt der Server (am Feld).
 */
export function CompanyBooks({ company }: { company: number }) {
  const qc = useQueryClient();
  const period = useQuery({
    queryKey: qk.period(company),
    queryFn: ({ signal }) => api.companyPeriod(company, { signal }),
    meta: { what: 'Bücher' },
  }).data;
  const [until, setUntil] = useState<string | null>(null);
  const [sure, setSure] = useState(false);
  const [field, setField] = useState<string | null>(null);
  const { busy, error, run } = useAction('Nicht abgeschlossen.');
  if (!period) return <Card title="Bücher" jump><Skeleton lines={2} /></Card>;
  const value = until ?? proposal(period.closed_until);
  const close = async () => {
    setField(null);
    const res = await run(() => api.closePeriod(company, { until: value }),
      (e) => setField(e instanceof ApiError ? e.field ?? null : null));
    setSure(false);
    if (res) { qc.setQueryData(qk.period(company), res); setUntil(null); }
  };
  return (
    <Card title="Bücher" jump>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <p style={{ margin: 0, fontSize: 14, display: 'flex', alignItems: 'center', gap: 6 }}>
          <LockKeyhole size={14} style={{ color: 'var(--fg-3)' }} />
          {period.closed_until ? <>Abgeschlossen bis <strong>{dayWritten(period.closed_until)}</strong></> : 'Noch keine Periode abgeschlossen.'}
        </p>
        <div style={{ maxWidth: 240 }}>
          <DayField name="until" label="Abschliessen bis" value={value} onChange={(v) => { setUntil(v); setSure(false); }}
            info="Das Ende eines Monats – höchstens das des laufenden." error={field === 'until' ? error : null} />
        </div>
        <Quiet>Endgültig: eine abgeschlossene Periode öffnet sich nie wieder – in sie wird nichts mehr gebucht.</Quiet>
        <div>
          {!sure
            ? <button type="button" className="erp-actbtn" disabled={!value} onClick={() => setSure(true)}>Abschliessen</button>
            : <button type="button" className="erp-actbtn" disabled={busy} onClick={() => void close()}
                style={{ color: 'var(--danger)' }}>Endgültig abschliessen bis {dayWritten(value)}</button>}
        </div>
        {error && field !== 'until' && <ErrorText msg={error} />}
      </div>
    </Card>
  );
}
