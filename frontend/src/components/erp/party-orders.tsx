'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ClipboardList, Plus } from 'lucide-react';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { day } from '@/lib/when';
import { joined } from '@/lib/words';
import { useCapture } from '@/components/erp/capture/capture-context';
import { Card } from '@/components/erp/detail-frame';
import { MoreButton } from '@/components/erp/fields';
import { Quiet } from '@/components/erp/hints';
import { useErpNav } from '@/components/erp/obj-id';
import { Skeleton } from '@/components/erp/skeleton';
import { ActionButton } from '@/components/erp/ui/action';
import { Amount, LedgerRow } from '@/components/erp/ui/ledger';
import type { PartyOrder } from '@/types';

/** So viele stehen zuerst da. */
const FIRST = 5;
/** So viele gibt der Server höchstens (`orders.of_party`). */
const MOST = 50;

/**
 * ►►► **Die Aufträge einer Person oder einer fremden Firma** ◄◄◄ – die jüngsten zuerst, an der Firma die aller ihrer
 * Personen. «Neuer Auftrag» öffnet den einen Entwurf, `party` ist dort vorbelegt; ein Auftrag gehört immer einer Person.
 */
export function PartyOrders({ objectId, party, firm = false, onlyWithOrders = false }: {
  objectId: number;
  /** Für wen der neue Auftrag vorbelegt ist; ohne wählt man die Person im Entwurf. */
  party: number | null;
  /** An einer Firma nennt jede Zeile auch die Person. */
  firm?: boolean;
  /** Ohne Auftrag steht die Kachel nicht da (Personal). */
  onlyWithOrders?: boolean;
}) {
  const capture = useCapture();
  const [all, setAll] = useState(false);
  const q = useQuery({
    queryKey: qk.partyOrders(objectId), queryFn: ({ signal }) => api.partyOrders(objectId, { signal }), meta: { what: 'Aufträge' },
  });
  const rows = q.data ?? [];
  if (onlyWithOrders && !rows.length) return null;
  return (
    <Card title="Aufträge" icon={ClipboardList} jump wide right={capture?.startOrder && (
      <ActionButton icon={Plus} label="Neuer Auftrag" tone="primary"
        onClick={() => capture.startOrder?.(party == null ? {} : { party: String(party) })} />)}>
      {q.isPending ? <Skeleton rows={3} label="Aufträge werden geladen" /> : (
        <div style={{ display: 'flex', flexDirection: 'column' }}>
          {q.data && !rows.length && <Quiet>Noch kein Auftrag.</Quiet>}
          {(all ? rows : rows.slice(0, FIRST)).map((o) => <Row key={o.object_id} order={o} firm={firm} />)}
          {!all && rows.length > FIRST && <MoreButton noun={`${rows.length - FIRST} weitere`} busy={false} onMore={() => setAll(true)} />}
          {rows.length >= MOST && <Quiet>Die {MOST} jüngsten. Ältere findet die Suche nach dem Namen.</Quiet>}
        </div>
      )}
    </Card>
  );
}

function Row({ order: o, firm }: { order: PartyOrder; firm: boolean }) {
  const nav = useErpNav();
  return (
    <button type="button" onClick={() => nav?.(o.object_id)} data-tip="Auftrag öffnen"
      style={{ all: 'unset', cursor: 'pointer', display: 'flex', flexDirection: 'column', gap: 2, minWidth: 0,
               padding: '8px 0', borderBottom: '1px solid var(--border-1)' }}>
      <LedgerRow ident={<span style={{ color: 'var(--fg-1)', fontWeight: 600 }}>{o.name}</span>}
        date={o.due && <>bis {day(o.due)}</>}
        amount={<Amount value={o.net} currency={o.net == null ? undefined : o.currency} />} />
      <span style={{ fontSize: 12, color: 'var(--fg-3)', overflowWrap: 'anywhere' }}>{joined([o.state, firm ? o.party.name : null])}</span>
    </button>
  );
}
