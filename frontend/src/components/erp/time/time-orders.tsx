'use client';

import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { monthTitle } from '@/lib/when';
import { ObjId } from '@/components/erp/obj-id';
import { hm } from './time-ui';

/**
 * ►►► **Stunden je Auftrag** im gezeigten Monat (E10a, R50) – abgeleitet: jede gestempelte Minute gehört der
 * Aufgabe, die die Person gerade genommen hatte; ohne Aufgabe «Ohne Aufgabe». Die Summe ist die gestempelte Zeit. ◄◄◄
 */
export function TimeOrders({ person, month }: { person: number; month: string }) {
  const q = useQuery({
    queryKey: qk.timeOrders(person, month),
    queryFn: ({ signal }) => api.timeOrders(person, month, { signal }),
    meta: { what: 'Stunden je Auftrag' },
  });
  const rows = q.data ?? [];
  if (!rows.some((r) => r.object_id != null)) return null;
  return (
    <div style={{ display: 'grid', gap: 4 }}>
      <span className="ix-micro" data-tip="Gestempelte Zeit, während eine Aufgabe genommen war – je Auftrag.">
        Stunden je Auftrag | {monthTitle(month)}
      </span>
      {rows.map((r) => (
        <div key={r.object_id ?? 0} style={{ display: 'flex', justifyContent: 'space-between', gap: 12, fontSize: 12.5 }}>
          <span className="truncate" style={{ minWidth: 0 }}>
            {r.object_id != null ? <><ObjId value={r.object_id} /> {r.name ?? ''}</> : 'Ohne Aufgabe'}
          </span>
          <span className="ix-tnum">{hm(r.minutes)}</span>
        </div>
      ))}
    </div>
  );
}
