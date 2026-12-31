'use client';

import { useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CalendarClock, CalendarDays, Check, Play, Trash2, X } from 'lucide-react';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { joined } from '@/lib/words';
import { dayNear, daySpan, today } from '@/lib/when';
import { findStaff, type Choice } from '@/lib/find';
import { ErrorText } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { DayField, Field } from '@/components/form/field';
import type { StepDate } from '@/types';

/** Die Termine eines Auftrags – einmal gelesen, je Schritt gezeigt. */
export function useOrderDates(order: number): StepDate[] {
  const q = useQuery({
    queryKey: qk.orderDates(order), queryFn: ({ signal }) => api.orderDates(order, { signal }), meta: { what: 'Termine' },
  });
  return q.data ?? [];
}

/** **Der Fokus bleibt am Punkt**, wenn das Formular darin nach dem Speichern verschwindet – sonst fiele er an den Anfang der Seite. */
function useBackToPoint<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  return { ref, back: () => ref.current?.closest('.erp-pt')?.querySelector<HTMLElement>('.erp-pt-btn')?.focus({ preventScroll: true }) };
}

/**
 * ►►► **Der Termin eines Schritts** (E14, R52): Tag, bis, wer – die Namen freiwillig. Er ordnet nur: nehmen und
 * erledigen kann den Schritt weiter jeder, der ihn kann. ◄◄◄
 */
export function StepTermin({ order, n, date, open }: { order: number; n: number; date?: StepDate; open: boolean }) {
  const [edit, setEdit] = useState(false);
  // Wartet er, steht das da; ist der Tag gekommen, dazu wieder der Termin.
  const waits = !!date?.reason && date.day > today();
  if (waits) return open ? <Waiting order={order} n={n} date={date} /> : null;
  if (!date && !open) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap', fontSize: 13, color: 'var(--fg-2)' }}>
        {date?.reason && <span>Wartete auf: {joined([date.reason, date.by])}</span>}
        {date && !date.reason && <span className="ix-tnum">Termin {joined([daySpan(date.day, date.until), (date.people ?? []).map((p) => p.name).join(', ')])}</span>}
        {open && <ActionButton icon={edit ? X : CalendarDays} worded label={edit ? 'Schliessen' : date && !date.reason ? 'Termin ändern' : 'Termin setzen'} onClick={() => setEdit(!edit)} />}
      </div>
      {edit && <DateForm order={order} n={n} date={date} onDone={() => setEdit(false)} />}
    </div>
  );
}

/** **Der Schritt wartet** – bis wann, worauf, wer es sagte; geht es früher, ist er mit einem Tipp wieder dran und der geplante Termin gilt wieder. */
function Waiting({ order, n, date }: { order: number; n: number; date: StepDate }) {
  const qc = useQueryClient();
  const act = useAction('Nicht gespeichert.');
  const { ref, back } = useBackToPoint<HTMLDivElement>();
  return (
    <div ref={ref} style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap', fontSize: 14, color: 'var(--fg-2)' }}>
        <span>Wartet bis {dayNear(date.day)}: {joined([date.reason, date.by])}</span>
        <ActionButton icon={Play} worded label="Es geht weiter" disabled={act.busy} onClick={() => void act.run(async () => {
          const rows = await api.setStepDate(order, n, { day: null, until: null, people: [] });
          back();
          qc.setQueryData(qk.orderDates(order), rows);
        })} />
      </div>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

/** ►► **«Ich muss warten»** (U136): worauf und ab wann es weitergeht, beides Pflicht. ◄◄ Ein Termin mit Grund: er sperrt nichts,
 *  meine Aufgabe ist wieder frei, am Tag steht der Schritt von selbst wieder da. */
export function WaitForm({ order, n, next, onDone }: { order: number; n: number; next: string | null; onDone: () => void }) {
  const qc = useQueryClient();
  const act = useAction('Nicht gespeichert.');
  const [reason, setReason] = useState('');
  const [day, setDay] = useState(next ?? '');
  const { ref, back } = useBackToPoint<HTMLDivElement>();
  return (
    <div ref={ref} className="erp-box">
      <Field name="reason" label="Worauf?" value={reason} onChange={setReason} maxLength={200} required placeholder="Wind, Teil vom Lieferanten" autoFocus />
      <DayField name="day" label="Weiter am" value={day} onChange={setDay} required />
      <Steady>
        <ActionButton icon={CalendarClock} label="Warten" worded tone="primary" height={ACT_H.main} disabled={act.busy || !reason.trim() || !day}
          onClick={() => void act.run(async () => {
            const rows = await api.setStepDate(order, n, { day, until: null, people: [], reason: reason.trim() });
            back();
            qc.setQueryData(qk.orderDates(order), rows);
            onDone();
          })} />
      </Steady>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

function DateForm({ order, n, date, onDone }: { order: number; n: number; date?: StepDate; onDone: () => void }) {
  const qc = useQueryClient();
  const act = useAction('Termin nicht gespeichert.');
  const [day, setDay] = useState((!date?.reason && date?.day) || '');
  const [until, setUntil] = useState(date?.until ?? '');
  const [people, setPeople] = useState<Choice[]>((date?.people ?? []).map((p) => ({ object_id: p.object_id, name: p.name ?? '' })));
  const save = (iso: string | null) => void act.run(async () => {
    qc.setQueryData(qk.orderDates(order), await api.setStepDate(order, n, {
      day: iso, until: iso ? until || null : null, people: iso ? people.map((p) => p.object_id) : [],
    }));
    onDone();
  });
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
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
        {date && !date.reason && <ActionButton icon={Trash2} label="Termin entfernen" height={ACT_H.main} disabled={act.busy} onClick={() => save(null)} />}
      </Steady>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}
