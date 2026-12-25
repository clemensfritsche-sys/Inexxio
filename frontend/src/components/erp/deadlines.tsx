'use client';

import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { BellOff, CalendarClock, Play, Replace, X } from 'lucide-react';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { TONE, type StatusCfg } from '@/lib/status-tone';
import { useAction } from '@/lib/use-action';
import { formatObjectId } from '@/lib/utils';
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
 * ►►► **Die Fristen an einem Ding** (E14, R54–R56) – jedes Dokument mit «gültig bis»; am Stück das jüngste seiner Art, an
 * Person und Firma jedes, bis «Abgelöst durch …». Rechtzeitig wird sie eine Aufgabe; «Starten» öffnet den Auftrag, und
 * solange er läuft, ruht sie. `start` füllt den Auftrag vor. ◄◄◄
 */
export function Deadlines({ objectId, start = {}, piece = false, called }: {
  objectId: number; start?: Record<string, string>; piece?: boolean;
  /** Wie das Stück heisst – dann trägt der Auftrag die Art und diese Bezeichnung als Titel. */
  called?: string | null;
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
      info={piece ? 'Aus den Dokumenten mit «gültig bis». Das jüngste jeder Art zählt: ein neues Zeugnis löst das alte von selbst ab.'
        : 'Aus den Dokumenten mit «gültig bis». Jedes zählt für sich, bis jemand sagt, welches neue Papier es ablöst.'}>
      <TodoAt part="fristen" objectId={objectId}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {rows.map((d) => <Row key={d.document} d={d} thing={objectId} start={start} called={called} />)}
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

function Row({ d, thing, start, called }: { d: Deadline; thing: number; start: Record<string, string>; called?: string | null }) {
  const qc = useQueryClient();
  const capture = useCapture();
  const act = useAction('Nicht gespeichert.');
  const [asking, setAsking] = useState<'reason' | 'by' | null>(null);
  const [reason, setReason] = useState('');
  const cfg = lookup(STATE, d.state);
  const open = d.state === 'due' || d.state === 'over' || d.state === 'later';
  const begin = () => capture?.startOrder?.({ ...start, deadline: String(d.document), title: called ? `${d.art} ${called}` : d.name ?? d.art,
    ...(d.template ? { template: String(d.template) } : {}) });
  const drop = (how: { by: number } | { reason: string }) => void act.run(async () => {
    qc.setQueryData(qk.deadlines(thing), await api.dropDeadline(thing, d.document, how));
    setAsking(null);
  });
  const one = d.replacements.length === 1 ? d.replacements[0] : null;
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
              {one && <ActionButton icon={Replace} worded label={`Abgelöst durch ${formatObjectId(one.object_id)}`} tip={one.name}
                disabled={act.busy} onClick={() => drop({ by: one.object_id })} />}
              {d.replacements.length > 1 && <ActionButton icon={asking === 'by' ? X : Replace} worded label={asking === 'by' ? 'Schliessen' : 'Abgelöst durch …'}
                onClick={() => setAsking(asking === 'by' ? null : 'by')} />}
              <ActionButton icon={BellOff} label="Nicht mehr erinnern" onClick={() => setAsking(asking === 'reason' ? null : 'reason')} />
          </Steady>
        )}
      </div>
      {asking === 'by' && (
        <div className="erp-box">
          <span className="ix-micro">Welches Papier löst es ab?</span>
          {d.replacements.map((r) => (
            <div key={r.object_id} style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap', fontSize: 13 }}>
              <Steady>
                <ActionButton icon={Replace} worded label={`Abgelöst durch ${formatObjectId(r.object_id)}`} disabled={act.busy}
                  onClick={() => drop({ by: r.object_id })} />
              </Steady>
              <span style={{ minWidth: 0, overflowWrap: 'anywhere' }}>{r.name}</span>
            </div>
          ))}
        </div>
      )}
      {asking === 'reason' && (
        <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <div style={{ flex: '1 1 260px', minWidth: 0 }}>
            <Field name="reason" label="Warum nicht mehr erinnern?" value={reason} onChange={setReason} maxLength={500} required
              info="Nur für dieses Datum – ein neues Dokument oder Datum erinnert wieder." />
          </div>
          <Steady>
            <ActionButton icon={BellOff} label="Nicht mehr erinnern" tone="primary" height={ACT_H.main} disabled={act.busy || !reason.trim()}
              onClick={() => drop({ reason: reason.trim() })} />
          </Steady>
        </div>
      )}
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}
