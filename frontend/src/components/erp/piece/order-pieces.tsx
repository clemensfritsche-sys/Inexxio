'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Boxes, Hand, Undo2 } from 'lucide-react';
import { useTodoAt } from '@/lib/todo';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { Card, TodoChip } from '@/components/erp/detail-frame';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { Skeleton } from '@/components/erp/skeleton';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { Field } from '@/components/form/field';
import { findPiece, PieceLine } from './piece-ui';

/**
 * ►►► **Stücke** im Auftrag (E9): was gerade in ihm steckt – greifen (Nummer oder Scan; nie in zwei laufenden
 * Aufträgen, R8; ein gesperrtes nur mit Grund, das hebt die Sperre auf, R17) und loslassen. ◄◄◄
 */
export function OrderPieces({ order }: { order: number }) {
  const list = useQuery({
    queryKey: qk.orderPieces(order),
    queryFn: ({ signal }) => api.orderPieces(order, { signal }),
    meta: { what: 'Stücke im Auftrag' },
  });
  const todo = useTodoAt('stuecke', order);
  const [piece, setPiece] = useState<number | null>(null);
  const [reason, setReason] = useState('');
  const [needsReason, setNeedsReason] = useState(false);
  const grip = useAction('Nicht gegriffen.');
  const loose = useAction('Nicht losgelassen.');
  const take = () => void grip.run(async () => {
    await api.gripPiece(order, { piece: piece as number, reason: reason.trim() || null });
    setPiece(null); setReason(''); setNeedsReason(false);
  }, (e) => { if (e instanceof ApiError && e.field === 'reason') setNeedsReason(true); });
  return (
    <Card title="Stücke" icon={Boxes} jump anchor="stuecke" extra={<TodoChip items={todo} />} fold={{ parts: ['stuecke'], line: !list.data ? 'wird geladen' : list.data.length ? `${list.data.length} im Auftrag` : 'Keines im Auftrag' }}
      info="Greifen heisst: das Stück gehört jetzt zu diesem Auftrag – es ist nicht mehr frei, steckt nie in zwei laufenden Aufträgen, und die Schritte laufen je Stück. Wer das Etikett scannt, landet hier. Loslassen gibt es wieder frei.">
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        {!list.data ? <Skeleton lines={2} />
          : list.data.length ? list.data.map((p) => (
            <PieceLine key={p.object_id} p={p} quietCost actions={(
              <Steady>
                <ActionButton icon={Undo2} label="Loslassen" worded disabled={loose.busy}
                  onClick={() => void loose.run(() => api.releasePiece(order, p.object_id))} />
              </Steady>
            )} />
          )) : <Quiet>Noch kein Stück im Auftrag.</Quiet>}
        <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <div style={{ flex: '1 1 260px', minWidth: 0 }}>
            <ObjectSelect label="Stück greifen" value={piece} onChange={(id) => { setPiece(id); grip.setError(null); }}
              find={findPiece} kind="object" placeholder="Nummer, Bezeichnung, Artikel oder scannen" scanLabel="Stück" />
          </div>
          <Steady>
            <ActionButton icon={Hand} label="Greifen" tone="primary" height={ACT_H.main}
              disabled={grip.busy || piece == null} onClick={take} />
          </Steady>
        </div>
        {needsReason && (
          <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={500} required
            info="Das Stück ist gesperrt – wer es greift, hebt die Sperre mit einem Grund auf." />
        )}
        {grip.error && <ErrorText msg={grip.error} />}
        {loose.error && <ErrorText msg={loose.error} />}
      </div>
    </Card>
  );
}
