'use client';

import { useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { orderName } from '@/lib/record-name';
import { orderStatus } from '@/lib/record-status';
import { useAction } from '@/lib/use-action';
import { stepsDone } from '@/lib/step-work';
import { joined } from '@/lib/words';
import { day } from '@/lib/when';
import { Card } from '@/components/erp/detail-frame';
import { ErrorText } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { ObjectSelect } from '@/components/erp/object-select';
import type { Order } from '@/types';

interface Choice { object_id: number; name: string }

const findOrders = (q: string): Promise<Choice[]> => api.orders(q)
  .then((rows) => rows.map((o) => ({ object_id: o.object_id, name: orderName(o) ?? '' })));

/** **«Gehört zu»** (R46) – jederzeit änderbar; im Kreis weist der Server ab. Stunden und Kosten rollen hinauf. */
export function BelongsTo({ order }: { order: Order }) {
  const qc = useQueryClient();
  const act = useAction('Nicht gespeichert.');
  const now = order.belongs_to;
  return (
    <div>
      <ObjectSelect<Choice> label="Gehört zu" value={now?.object_id ?? null} find={findOrders}
        selected={now ? { object_id: now.object_id, name: now.name ?? '' } : null}
        placeholder="Auftrag – Nummer oder Titel" emptyOption="Zu keinem"
        onChange={(id) => void act.run(async () => {
          qc.setQueryData(qk.order(order.object_id), await api.updateOrder(order.object_id, { belongs_to: id }));
        })} />
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

/** **Was zu diesem Auftrag gehört** – je Auftrag, wie weit er ist. */
export function OrderParts({ order }: { order: Order }) {
  const parts = order.parts ?? [];
  if (!parts.length) return null;
  return (
    <Card title="Gehört dazu" jump fold={{ line: `${parts.length} ${parts.length === 1 ? 'Auftrag' : 'Aufträge'}` }}
      info="Aufträge, die zu diesem gehören – ihre Stunden und Kosten zählen hier mit.">
      {parts.map((p) => (
        <div key={p.object_id} style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 13, padding: '6px 0', borderBottom: '1px solid var(--border-1)' }}>
          <ObjId value={p.object_id} />
          <span>{p.title ?? 'Ohne Titel'}</span>
          <span className="ix-tnum" style={{ marginLeft: 'auto', color: 'var(--fg-3)' }}>
            {joined([orderStatus(p)?.label ?? (p.total ? stepsDone(p.done, p.total) : null), p.due && !p.state ? `bis ${day(p.due)}` : null])}
          </span>
        </div>
      ))}
    </Card>
  );
}
