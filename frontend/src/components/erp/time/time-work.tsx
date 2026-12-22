'use client';

import { useState } from 'react';
import { Check, Pencil, X } from 'lucide-react';
import { api } from '@/lib/api';
import { parseClock } from '@/lib/clock';
import { useAction } from '@/lib/use-action';
import type { TimeDay, TimeView, TimeWork } from '@/types';
import { ErrorText, InfoHint } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { ObjId } from '@/components/erp/obj-id';
import { findOrders } from '@/components/erp/order/find-orders';
import { ActionButton } from '@/components/erp/ui/action';
import { ROW_FORM, TimeField, hm } from './time-ui';

/**
 * ►►► **Woran war ich?** (Inhaber 22.12.2026) – die gestempelte Zeit des Tages, je Stück der Auftrag; eine Lücke steht
 * als «ohne Auftrag» da. ◄◄◄ **Der eine Ort zum Zuordnen**: von, bis, Auftrag – nur die Person selbst, 7 Tage lang.
 * Stempel und Lohn bleiben, wie sie sind; eine Lücke ist keine Aufgabe und keine Mahnung. Was erlaubt ist, sagt der
 * Server (`task_time.assign`).
 */
export function DayWork({ person, month, d, onAssigned }: {
  person: number; month: string; d: TimeDay; onAssigned: (view: TimeView) => void;
}) {
  const [edit, setEdit] = useState<string | null>(null);
  if (!d.work.length) return null;
  return (
    <div style={{ display: 'grid', gap: 8, gridTemplateColumns: 'minmax(0, 1fr)', minWidth: 0 }}>
      <span className="ix-micro" style={{ display: 'inline-flex', gap: 5, alignItems: 'center' }}>
        Aufträge
        <InfoHint text="Woran du in der gestempelten Zeit warst. «Nehmen» am Auftrag trägt es von selbst ein; stimmt etwas nicht, ordnest du es hier bis 7 Tage danach zu. Am Lohn ändert es nichts." />
      </span>
      {d.work.map((w) => (edit === w.start
        ? <AssignForm key={w.start} w={w} onClose={() => setEdit(null)}
            save={async (start, end, order) => {
              onAssigned(await api.assignWork(person, { day: d.day, start, end, order }, month));
              setEdit(null);
            }} />
        : <WorkRow key={w.start} w={w} onEdit={d.may_assign ? () => setEdit(w.start) : undefined} />))}
    </div>
  );
}

function WorkRow({ w, onEdit }: { w: TimeWork; onEdit?: () => void }) {
  const free = w.object_id == null;
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 12, minHeight: 28, fontSize: 12.5 }}>
      <span className="ix-tnum" style={{ color: 'var(--fg-3)', whiteSpace: 'nowrap' }}>{w.start}–{w.end}</span>
      <span className="truncate" style={{ minWidth: 0, flex: '1 1 auto', color: free ? 'var(--fg-3)' : 'var(--fg-1)' }}>
        {free ? 'ohne Auftrag' : <><ObjId value={w.object_id} /> {w.name ?? ''}</>}
      </span>
      <span className="ix-tnum">{hm(w.minutes)}</span>
      {onEdit && <ActionButton icon={Pencil} label={free ? 'Zuordnen' : 'Ändern'} worded={free} height={28} onClick={onEdit} />}
    </div>
  );
}

function AssignForm({ w, save, onClose }: {
  w: TimeWork; save: (start: string, end: string, order: number | null) => Promise<void>; onClose: () => void;
}) {
  const [start, setStart] = useState(w.start);
  const [end, setEnd] = useState(w.end);
  const [order, setOrder] = useState<number | null>(w.object_id ?? w.guess ?? null);
  const act = useAction('Nicht zugeordnet.');
  const ready = parseClock(start) != null && parseClock(end) != null && (order != null || w.object_id != null);
  const submit = () => void act.run(() => save(start, end, order));
  return (
    <div style={{ display: 'grid', gap: 8 }}>
      <div style={ROW_FORM}>
        <TimeField id="work-from" name="start" label="Von" value={start} onChange={setStart} clock width={96}
          bad={parseClock(start) == null} />
        <TimeField id="work-to" name="end" label="Bis" value={end} onChange={setEnd} clock width={96}
          bad={parseClock(end) == null} />
        <div style={{ flex: '1 1 240px', minWidth: 0 }}>
          <ObjectSelect label="Auftrag" value={order} onChange={(id) => setOrder(id)} find={findOrders} kind="object"
            placeholder="Nummer oder Name" scanLabel="Auftrag" emptyOption={w.object_id != null ? 'ohne Auftrag' : undefined} />
        </div>
        <span style={{ display: 'inline-flex', gap: 8 }}>
          <ActionButton icon={Check} label="Zuordnen" tone="primary" disabled={!ready || act.busy} onClick={submit} />
          <ActionButton icon={X} label="Abbrechen" onClick={onClose} />
        </span>
      </div>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}
