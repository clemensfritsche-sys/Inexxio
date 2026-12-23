'use client';

import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { BellOff, CalendarClock, Play } from 'lucide-react';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { TONE, type StatusCfg } from '@/lib/status-tone';
import { useAction } from '@/lib/use-action';
import { lookup } from '@/lib/vocab';
import { joined } from '@/lib/words';
import { day } from '@/lib/when';
import { useCapture } from '@/components/erp/capture/capture-context';
import { Card, TodoAt } from '@/components/erp/detail-frame';
import { StatusBadge } from '@/components/erp/fields';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { Field } from '@/components/form/field';
import type { Deadline } from '@/types';

const STATE: Record<string, StatusCfg> = {
  later: { label: 'gültig', ...TONE.done },
  due: { label: 'fällig', ...TONE.pending },
  over: { label: 'abgelaufen', ...TONE.danger },
  running: { label: 'läuft', ...TONE.pending },
  dropped: { label: 'nicht mehr erinnern', ...TONE.closed },
  ended: { label: 'Stück weg', ...TONE.closed },
};

/**
 * ►►► **Die Fristen an einem Ding** (E14, R54–R56) – jedes Dokument mit «gültig bis»; das jüngste seiner Art zählt.
 * Rechtzeitig wird sie eine Aufgabe; «Starten» öffnet den Auftrag, und solange er läuft, ruht sie. Erledigt ist sie
 * erst mit dem neuen Dokument. `start` füllt den Auftrag vor. ◄◄◄
 */
export function Deadlines({ objectId, start = {}, piece = false }: {
  objectId: number; start?: Record<string, string>; piece?: boolean;
}) {
  const q = useQuery({
    queryKey: qk.deadlines(objectId), queryFn: ({ signal }) => api.deadlines(objectId, { signal }), meta: { what: 'Fristen' },
  });
  const next = useQuery({
    queryKey: qk.nextCheck(objectId), enabled: piece, queryFn: ({ signal }) => api.nextCheck(objectId, { signal }),
    meta: { what: 'Nächste Prüfung' },
  });
  const rows = q.data ?? [];
  if (!rows.length && !next.data?.until) return null;
  return (
    <Card title="Fristen" icon={CalendarClock} jump
      info="Aus den Dokumenten mit «gültig bis» – das jüngste jeder Art zählt. Erledigt ist eine Frist mit dem neuen Dokument.">
      <TodoAt part="fristen" objectId={objectId}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {rows.map((d) => <Row key={d.document} d={d} thing={objectId} start={start} />)}
          {next.data?.until && (
            <Quiet>
              Würde heute geprüft: gültig bis {day(next.data.until)}
              {next.data.at_meter != null ? ` oder bis Zählerstand ${Number(next.data.at_meter)}` : ''} (Prüfintervall des Artikels).
            </Quiet>
          )}
        </div>
      </TodoAt>
    </Card>
  );
}

function Row({ d, thing, start }: { d: Deadline; thing: number; start: Record<string, string> }) {
  const qc = useQueryClient();
  const capture = useCapture();
  const act = useAction('Nicht gespeichert.');
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState('');
  const cfg = lookup(STATE, d.state);
  const open = d.state === 'due' || d.state === 'over' || d.state === 'later';
  const begin = () => capture?.startOrder?.({ ...start, deadline: String(d.document), title: d.name ?? d.art,
    ...(d.template ? { template: String(d.template) } : {}) });
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap', fontSize: 13 }}>
        <ObjId value={d.document} />
        <span>{joined([d.art, d.name && d.name !== d.art ? d.name : null])}</span>
        <span className="ix-tnum" style={{ color: 'var(--fg-2)' }}>bis {day(d.until)}</span>
        {cfg && <StatusBadge cfg={cfg} />}
        {d.order != null && <ObjId value={d.order} />}
        {open && (
          <Steady>
              {capture?.startOrder && <ActionButton icon={Play} label="Starten" tone={d.state === 'later' ? 'neutral' : 'primary'}
                tip={d.template_name ? `Einen Auftrag nach «${d.template_name}» anlegen` : 'Einen Auftrag dafür anlegen'} onClick={begin} />}
              <ActionButton icon={BellOff} label="Nicht mehr erinnern" onClick={() => setAsking(!asking)} />
          </Steady>
        )}
      </div>
      {asking && (
        <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <div style={{ flex: '1 1 260px', minWidth: 0 }}>
            <Field name="reason" label="Warum nicht mehr erinnern?" value={reason} onChange={setReason} maxLength={500} required
              info="Nur für dieses Datum – ein neues Dokument oder Datum erinnert wieder." />
          </div>
          <Steady>
            <ActionButton icon={BellOff} label="Nicht mehr erinnern" tone="primary" height={ACT_H.main} disabled={act.busy || !reason.trim()}
              onClick={() => void act.run(async () => {
                qc.setQueryData(qk.deadlines(thing), await api.dropDeadline(thing, d.document, reason.trim()));
                setAsking(false);
              })} />
          </Steady>
        </div>
      )}
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}
