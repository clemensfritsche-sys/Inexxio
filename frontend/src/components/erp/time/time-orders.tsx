'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { monthTitle } from '@/lib/when';
import { ObjId } from '@/components/erp/obj-id';
import { Segmented } from '@/components/erp/controls';
import { hm } from './time-ui';

/**
 * ►►► **Stunden je Auftrag** im gezeigten Monat oder im ganzen Jahr (E10a, R50; die Jahresauswertung R51, E10b) –
 * abgeleitet: jede gestempelte Minute gehört der Aufgabe, die die Person gerade genommen hatte; ohne Aufgabe «Ohne
 * Auftrag». Die Summe ist die gestempelte Zeit. ◄◄◄
 */
export function TimeOrders({ person, month }: { person: number; month: string }) {
  const [span, setSpan] = useState<'month' | 'year'>('month');
  const period = span === 'year' ? month.slice(0, 4) : month;
  const q = useQuery({
    queryKey: qk.timeOrders(person, period),
    queryFn: ({ signal }) => api.timeOrders(person, period, { signal }),
    meta: { what: 'Stunden je Auftrag' },
  });
  const rows = q.data ?? [];
  if (span === 'month' && !rows.some((r) => r.object_id != null)) return null;
  const total = rows.reduce((sum, r) => sum + r.minutes, 0);
  return (
    <div style={{ display: 'grid', gap: 4 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
        <span className="ix-micro" data-tip="Gestempelte Zeit, während eine Aufgabe genommen war – je Auftrag. Stimmt etwas nicht, ordnest du es am Tag zu.">
          Stunden je Auftrag | {span === 'year' ? period : monthTitle(month)}
        </span>
        <Segmented value={span} onChange={(v) => setSpan(v as 'month' | 'year')}
          options={[{ value: 'month', label: 'Monat' }, { value: 'year', label: 'Jahr' }]} />
      </div>
      {rows.map((r) => (
        <div key={r.object_id ?? 0} style={{ display: 'flex', justifyContent: 'space-between', gap: 12, fontSize: 12.5 }}>
          <span className="truncate" style={{ minWidth: 0 }}>
            {r.object_id != null ? <><ObjId value={r.object_id} /> {r.name ?? ''}</> : 'Ohne Auftrag'}
          </span>
          <span className="ix-tnum">{hm(r.minutes)}</span>
        </div>
      ))}
      {rows.length > 1 && (
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, fontSize: 12.5, fontWeight: 600,
          borderTop: '1px solid var(--border-1)', paddingTop: 4 }}>
          <span>Total gestempelt</span>
          <span className="ix-tnum">{hm(total)}</span>
        </div>
      )}
    </div>
  );
}
