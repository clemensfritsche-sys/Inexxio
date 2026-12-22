'use client';

import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CalendarDays, Check, Trash2, X } from 'lucide-react';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { joined } from '@/lib/words';
import { daySpan } from '@/lib/when';
import { ErrorText } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { DayField } from '@/components/form/field';
import type { StepDate } from '@/types';

interface Choice { object_id: number; name: string }

const findStaff = (q: string): Promise<Choice[]> => api.searchPeople(q, 20, true)
  .then((rows) => rows.map((p) => ({ object_id: p.object_id, name: p.name ?? '' })));

/** Die Termine eines Auftrags – einmal gelesen, je Schritt gezeigt. */
export function useOrderDates(order: number): StepDate[] {
  const q = useQuery({
    queryKey: qk.orderDates(order), queryFn: ({ signal }) => api.orderDates(order, { signal }), meta: { what: 'Termine' },
  });
  return q.data ?? [];
}

/**
 * ►►► **Der Termin eines Schritts** (E14, R52): Tag, bis, wer – die Namen freiwillig. Er ordnet nur: nehmen und
 * erledigen kann den Schritt weiter jeder, der ihn kann. ◄◄◄
 */
export function StepTermin({ order, n, date, open }: { order: number; n: number; date?: StepDate; open: boolean }) {
  const [edit, setEdit] = useState(false);
  if (!date && !open) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap', fontSize: 13, color: 'var(--fg-2)' }}>
        {date && <span className="ix-tnum">Termin {joined([daySpan(date.day, date.until), (date.people ?? []).map((p) => p.name).join(', ')])}</span>}
        {open && <ActionButton icon={edit ? X : CalendarDays} worded label={edit ? 'Schliessen' : date ? 'Termin ändern' : 'Termin setzen'} onClick={() => setEdit(!edit)} />}
      </div>
      {edit && <DateForm order={order} n={n} date={date} onDone={() => setEdit(false)} />}
    </div>
  );
}

function DateForm({ order, n, date, onDone }: { order: number; n: number; date?: StepDate; onDone: () => void }) {
  const qc = useQueryClient();
  const act = useAction('Termin nicht gespeichert.');
  const [day, setDay] = useState(date?.day ?? '');
  const [until, setUntil] = useState(date?.until ?? '');
  const [people, setPeople] = useState<Choice[]>((date?.people ?? []).map((p) => ({ object_id: p.object_id, name: p.name ?? '' })));
  const save = (iso: string | null) => void act.run(async () => {
    qc.setQueryData(qk.orderDates(order), await api.setStepDate(order, n, {
      day: iso, until: iso ? until || null : null, people: iso ? people.map((p) => p.object_id) : [],
    }));
    onDone();
  });
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: 12, border: '1px solid var(--border-1)', borderRadius: 8 }}>
      <div className="kt-grid2">
        <DayField name="day" label="Tag" value={day} onChange={setDay} />
        <DayField name="until" label="Bis" value={until} onChange={setUntil} min={day || undefined}
          info="Nur, wenn es mehrere Tage sind." />
      </div>
      <ObjectSelect<Choice> label="Wer (freiwillig)" value={null} find={findStaff} kind="user" scanLabel="Person"
        placeholder="Person – Nummer oder Name"
        onChange={(id, found) => {
          if (id != null && !people.some((p) => p.object_id === id)) setPeople([...people, { object_id: id, name: found?.name ?? String(id) }]);
        }} />
      {people.map((p) => (
        <div key={p.object_id} style={{ display: 'flex', gap: 8, alignItems: 'center', fontSize: 13 }}>
          <span>{p.name}</span>
          <ActionButton icon={X} label="Wegnehmen" onClick={() => setPeople(people.filter((x) => x.object_id !== p.object_id))} />
        </div>
      ))}
      <Steady>
        <ActionButton icon={Check} label="Speichern" tone="primary" height={ACT_H.main} disabled={act.busy || !day} onClick={() => save(day)} />
        {date && <ActionButton icon={Trash2} label="Termin entfernen" height={ACT_H.main} disabled={act.busy} onClick={() => save(null)} />}
      </Steady>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}
