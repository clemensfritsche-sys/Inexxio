'use client';

import { Building2, User } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { ReadField } from '@/components/erp/detail-frame';
import { ErrorText } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import type { Order } from '@/types';

/**
 * ►►► **Der Kunde – für die Firma oder privat** (Inhaber 20.12.2026). ◄◄◄ Es bestellt immer eine
 * Person; ist sie einer Firma zugeordnet, steht hier die Wahl als zwei Knöpfe «Firma <Name>» ·
 * «Privat» (vorbelegt «Firma»). Ohne Firma gibt es nur privat – dann keine Wahl. Ab dem ersten
 * Papier steht sie fest (`may_buyer`, der Satz `why_buyer` im Hover); eine Abweisung des Servers
 * (ein Steuercode passte nicht mehr) steht darunter.
 */
export function Buyer({ order }: { order: Order }) {
  const qc = useQueryClient();
  const { busy, error, run } = useAction('Nicht geändert.');
  const pick = async (business: boolean) => {
    if (business === order.business) return;
    const res = await run(() => api.updateOrder(order.object_id, { business }));
    if (res) qc.setQueryData(qk.order(order.object_id), res);
  };
  const firm = order.firm;
  const options = firm ? [
    { business: true, icon: Building2, label: `Firma ${firm.name}` },
    { business: false, icon: User, label: 'Privat' },
  ] : [];
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="kt-grid2">
        <ReadField label="Person" value={<>
          <ObjId value={order.party.object_id} />
          {order.party.name && <span style={{ marginLeft: 8 }}>{order.party.name}</span>}
        </>} />
        {!firm && <ReadField label="Bestellt" value="Privat" />}
      </div>
      {firm && (
        <div data-tip={order.may_buyer ? undefined : order.why_buyer ?? undefined}>
          <div className="kt-f-label" style={{ marginBottom: 6 }}>Bestellt</div>
          <div className="erp-choice" role="group" aria-label="Bestellt für">
            {options.map((o) => (
              <button key={String(o.business)} type="button" className="erp-choice-tile"
                aria-pressed={order.business === o.business}
                disabled={busy || !order.may_buyer} onClick={() => void pick(o.business)}>
                <o.icon size={20} aria-hidden /> {o.label}
              </button>
            ))}
          </div>
        </div>
      )}
      {error && <ErrorText msg={error} />}
    </div>
  );
}
