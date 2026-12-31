'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Boxes, Hand, Plus, Undo2, X } from 'lucide-react';
import { useTodoAt } from '@/lib/todo';
import { api, ApiError } from '@/lib/api';
import { findArticles, type Choice } from '@/lib/find';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { Card, TodoChip } from '@/components/erp/detail-frame';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { Skeleton } from '@/components/erp/skeleton';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { Field } from '@/components/form/field';
import { useOrderSteps } from '@/components/erp/order/order-steps';
import { findPiece, PieceLine } from './piece-ui';

/**
 * ►►► **Stücke** im Auftrag (E9): was gerade in ihm steckt – greifen (Nummer oder Scan; nie in zwei laufenden
 * Aufträgen, R8; ein gesperrtes nur mit Grund, das hebt die Sperre auf, R17) und loslassen, was falsch gegriffen ist. ◄◄◄
 */
export function OrderPieces({ order }: { order: number }) {
  const list = useOrderPieces(order);
  const todo = useTodoAt('stuecke', order);
  return (
    <Card title="Stücke" icon={Boxes} jump anchor="stuecke" extra={<TodoChip items={todo} />} fold={{ parts: ['stuecke'], line: !list.data ? 'wird geladen' : list.data.length ? `${list.data.length} im Auftrag` : 'Keines im Auftrag' }}
      info="Greifen heisst: das Stück gehört jetzt zu diesem Auftrag – es ist nicht mehr frei, steckt nie in zwei laufenden Aufträgen, und die Schritte laufen je Stück. Wer das Etikett scannt, landet hier. Loslassen lässt sich, was falsch gegriffen ist. Angefangenes bleibt im Auftrag: fertig machen, sperren oder verschrotten.">
      <PiecesBody order={order} />
    </Card>
  );
}

const useOrderPieces = (order: number) => useQuery({
  queryKey: qk.orderPieces(order),
  queryFn: ({ signal }) => api.orderPieces(order, { signal }),
  meta: { what: 'Stücke im Auftrag' },
});

/** Die Stücke, anlegen und greifen – in der Kachel, und solange noch keines da ist, am Punkt der Linie. */
export function PiecesBody({ order }: { order: number }) {
  const list = useOrderPieces(order);
  const make = !!useOrderSteps(order).data?.may_make;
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
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        {!list.data ? <Skeleton lines={2} />
          : list.data.length ? list.data.map((p) => (
            <PieceLine key={p.object_id} p={p} quietCost actions={p.may_let_go && !p.never_was && (
              <Steady>
                <ActionButton icon={Undo2} label="Loslassen" worded disabled={loose.busy}
                  onClick={() => void loose.run(() => api.releasePiece(order, p.object_id))} />
              </Steady>
            )} />
          )) : <Quiet>Noch kein Stück im Auftrag.</Quiet>}
        {list.data && <NeverWas order={order} pieces={list.data.filter((p) => p.never_was).map((p) => p.object_id)} />}
        {make && <MakePieces order={order} />}
        <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <div style={{ flex: '1 1 260px', minWidth: 0 }}>
            <ObjectSelect label="Stück greifen" value={piece} onChange={(id) => { setPiece(id); grip.setError(null); }}
              find={findPiece} kind="object" placeholder="Nummer, Bezeichnung, Artikel oder scannen" scanLabel="Stück" />
          </div>
          <Steady>
            <ActionButton icon={Hand} label="Greifen" tone={make ? undefined : 'primary'} worded={make} height={ACT_H.main}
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
  );
}

/** **Zu viel angelegt** – 20 statt 2 getippt: die letzten, an denen noch nichts gemacht ist, gab es nie. Ein Grund für alle. */
function NeverWas({ order, pieces }: { order: number; pieces: number[] }) {
  const [open, setOpen] = useState(false);
  const [count, setCount] = useState('1');
  const [reason, setReason] = useState('');
  const act = useAction('Nicht entfernt.');
  if (!pieces.length) return null;
  const n = Number(count);
  const last = [...pieces].sort((a, b) => b - a).slice(0, n);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <Steady>
        <ActionButton icon={open ? X : Undo2} label={open ? 'Schliessen' : 'Zu viel angelegt'} worded onClick={() => setOpen(!open)} />
      </Steady>
      {open && (
        <div className="erp-box">
          <Quiet>Es gehen die letzten, an denen noch nichts gemacht ist (höchstens {pieces.length}). Sie zählen nicht als Ausschuss und
            bleiben im Verlauf sichtbar.</Quiet>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <div style={{ flex: '0 1 110px' }}>
              <Field name="too-many" label="Wie viele?" value={count} onChange={setCount} decimals={0} required />
            </div>
            <div style={{ flex: '1 1 220px', minWidth: 0 }}>
              <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={500} required placeholder="20 statt 2 getippt" />
            </div>
          </div>
          <Steady>
            <ActionButton icon={Undo2} label={n === 1 ? 'Dieses Stück gab es nie' : 'Diese Stücke gab es nie'} worded height={ACT_H.inline}
              disabled={act.busy || !reason.trim() || !(n >= 1) || n > pieces.length}
              onClick={() => void act.run(async () => {
                await api.releasePiece(order, last[0], reason.trim(), last.slice(1));
                setOpen(false); setReason(''); setCount('1');
              })} />
          </Steady>
          {act.error && <ErrorText msg={act.error} />}
        </div>
      )}
    </div>
  );
}

/** **Stücke anlegen** – die neuen Stücke, mit denen die Vorlage beginnt; einmal, sobald die Zusage bzw. Anzahlung da ist. */
function MakePieces({ order }: { order: number }) {
  const [article, setArticle] = useState<number | null>(null);
  const [count, setCount] = useState('1');
  const make = useAction('Nicht angelegt.');
  return (
    <>
      <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
        <div style={{ flex: '1 1 220px', minWidth: 0 }}>
          <ObjectSelect<Choice> label="Artikel" value={article} find={findArticles} required
            placeholder="Nummer oder Name" onChange={(id) => { setArticle(id); make.setError(null); }} />
        </div>
        <div style={{ flex: '0 1 110px' }}>
          <Field name="count" label="Anzahl" value={count} onChange={setCount} decimals={0} required
            info="So viele Stücke entstehen am Artikel (1–500) und stecken gleich in diesem Auftrag." />
        </div>
        <Steady>
          <ActionButton icon={Plus} label="Stücke anlegen" worded tone="primary" height={ACT_H.main}
            disabled={make.busy || article == null || !(Number(count) >= 1)}
            onClick={() => void make.run(() => api.makePieces(order, { article: article as number, count: Number(count) }))} />
        </Steady>
      </div>
      {make.error && <ErrorText msg={make.error} />}
    </>
  );
}
