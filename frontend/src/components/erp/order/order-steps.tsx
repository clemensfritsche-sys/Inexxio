'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Ban, Check, PenLine, ScanLine, Undo2 } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { STEP_WORDS, TEMPLATE_WORDS, lookup } from '@/lib/vocab';
import { joined } from '@/lib/words';
import { formatWhen } from '@/lib/when';
import { TONE, type StatusCfg } from '@/lib/status-tone';
import { Card, TodoAt } from '@/components/erp/detail-frame';
import { StatusBadge } from '@/components/erp/fields';
import { Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { GateLock } from '@/components/erp/gate-lock';
import { ObjId } from '@/components/erp/obj-id';
import { Skeleton } from '@/components/erp/skeleton';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { hm } from '@/components/erp/time/time-ui';
import { useScan } from '@/components/scan/scan-provider';
import { Field } from '@/components/form/field';
import type { OrderStep, OrderSteps as Steps, StepFact } from '@/types';

/** Der Stand eines Stücks an einem Schritt – erledigt grün, dran gelb, sonst grau. */
const UNIT_CFG: Record<keyof typeof STEP_WORDS.state, StatusCfg> = {
  done: { label: STEP_WORDS.state.done, ...TONE.done },
  skipped: { label: STEP_WORDS.state.skipped, ...TONE.closed },
  next: { label: STEP_WORDS.state.next, ...TONE.pending },
  later: { label: STEP_WORDS.state.later, ...TONE.closed },
};

/**
 * ►►► **Die Schritte eines Auftrags** (E10a): je Schritt was, wer, wo, der Stand je Stück und wer ihn hat
 * («Nehmen» am Zeichen der Stelle, R49/R78); «‹Schritt› erledigen» mit Scan oder ohne Scan mit Grund (R57),
 * «Nicht nötig» an einem «manchmal»-Schritt (R36), das Protokoll mit «Zurücknehmen» und die Stunden (R50). ◄◄◄
 */
export function OrderStepsCard({ order }: { order: number }) {
  const q = useQuery({
    queryKey: qk.orderSteps(order),
    queryFn: ({ signal }) => api.orderSteps(order, { signal }),
    meta: { what: 'Schritte' },
  });
  const data = q.data;
  if (data && !data.steps.length) return null;
  return (
    <Card title="Schritte" jump info="Was in diesem Auftrag zu tun ist – der Reihe nach, je Stück. Wer einen Schritt nimmt, hat ihn; seine Zeit läuft auf diesen Auftrag.">
      {!data ? <Skeleton lines={3} /> : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {data.lock && <GateLock sentence={data.lock} />}
          <Quiet>{data.finished ? 'Fertig – jeder Schritt ist erledigt.' : `${data.done} von ${data.total} erledigt`}</Quiet>
          {data.steps.map((s) => <StepBlock key={s.n} order={order} step={s} data={data} />)}
          <Protocol order={order} facts={data.facts} />
          <Hours data={data} />
        </div>
      )}
    </Card>
  );
}

function StepBlock({ order, step, data }: { order: number; step: OrderStep; data: Steps }) {
  const meta = joined([step.who.join(', '), step.where ? TEMPLATE_WORDS.where[step.where] : null,
    step.sometimes ? 'manchmal' : null]);
  const open = step.units.filter((u) => u.state === 'next');
  return (
    <TodoAt part={`step:${step.n}`} objectId={order}>
      <div style={{ borderTop: '1px solid var(--border-2)', paddingTop: 12, display: 'flex', flexDirection: 'column', gap: 8 }}>
        <div style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap' }}>
          <strong style={{ fontSize: 14 }}>{step.n}. {step.what}</strong>
          {meta && <span style={{ fontSize: 12, color: 'var(--fg-3)' }}>{meta}</span>}
        </div>
        {step.text && <p style={{ margin: 0, fontSize: 13, color: 'var(--fg-2)', whiteSpace: 'pre-wrap' }}>{step.text}</p>}
        {step.task && (
          <Quiet>{step.task.mine ? 'Du hast diesen Schritt.' : step.task.holder_name ? `${step.task.holder_name} hat ihn.` : 'Noch niemand hat ihn genommen.'}</Quiet>
        )}
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {step.units.map((u) => {
            const cfg = lookup(UNIT_CFG, u.state);
            return (
              <span key={u.piece ?? 0} style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}>
                {u.piece != null ? <ObjId value={u.piece} /> : <span style={{ fontSize: 12 }}>Auftrag</span>}
                {cfg && <StatusBadge cfg={cfg} />}
              </span>
            );
          })}
        </div>
        {!data.lock && open.length > 0 && <StepActions order={order} step={step} data={data} open={open.map((u) => u.piece ?? null)} />}
      </div>
    </TodoAt>
  );
}

/** Erledigen (Scan · ohne Scan · am Auftrag ohne Stück) und «Nicht nötig». */
function StepActions({ order, step, data, open }: {
  order: number; step: OrderStep; data: Steps; open: (number | null)[];
}) {
  const scan = useScan();
  const act = useAction('Nicht erledigt.');
  const [hand, setHand] = useState<number | null | undefined>(undefined);
  const [skip, setSkip] = useState(false);
  const pieces = open.filter((p): p is number => p != null);
  const done = (piece: number | null, scanned: boolean, reason: string | null = null) => void act.run(async () => {
    await api.stepDone(order, step.n, { piece, scanned, reason });
    setHand(undefined);
  }, (e) => { if (e instanceof ApiError && e.field === 'reason' && piece != null) setHand(piece); });
  const viaScan = () => scan({
    steps: [{
      label: 'Stück', kind: 'object', restrict: true,
      candidates: pieces.map((p) => ({ objectId: p, label: pieceLabel(p, data) })),
    }],
    onComplete: (ids, via) => { if (ids[0] != null) done(ids[0], via === 'scan'); },
  });
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <Steady>
        {pieces.length ? <>
          <ActionButton icon={ScanLine} label={`${step.what} erledigen`} tone="primary" height={ACT_H.main}
            disabled={act.busy} onClick={viaScan} />
          <ActionButton icon={PenLine} label="Ohne Scan" height={ACT_H.main} disabled={act.busy}
            onClick={() => setHand(hand === undefined ? pieces[0] : undefined)} />
        </> : (
          <ActionButton icon={Check} label={`${step.what} erledigen`} tone="primary" height={ACT_H.main}
            disabled={act.busy} onClick={() => done(null, false)} />
        )}
        {step.may_skip && (
          <ActionButton icon={Ban} label="Nicht nötig" height={ACT_H.main} disabled={act.busy} onClick={() => setSkip(!skip)} />
        )}
      </Steady>
      {hand !== undefined && hand !== null && (
        <WithoutScan pieces={pieces} data={data} piece={hand} onPiece={setHand} busy={act.busy}
          onDone={(reason) => done(hand, false, reason)} />
      )}
      {skip && <SkipForm order={order} step={step} onDone={() => setSkip(false)} />}
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

function pieceLabel(piece: number, data: Steps): string {
  const p = data.pieces.find((x) => x.object_id === piece);
  return p ? `Stück von ${p.article}-${p.version}` : 'Stück';
}

/** Ohne Scan: welches Stück und warum (R57 – ein Stück mit Rückverfolgung braucht den Grund). */
function WithoutScan({ pieces, data, piece, onPiece, busy, onDone }: {
  pieces: number[]; data: Steps; piece: number; onPiece: (p: number) => void; busy: boolean;
  onDone: (reason: string | null) => void;
}) {
  const [reason, setReason] = useState('');
  const trace = data.pieces.find((p) => p.object_id === piece)?.trace;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: 12, background: 'var(--bg-2)', borderRadius: 8 }}>
      {pieces.length > 1 && (
        <Segmented value={String(piece)} onChange={(v) => onPiece(Number(v))}
          options={pieces.map((p) => ({ value: String(p), label: String(p).padStart(9, '0') }))} />
      )}
      <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={2000}
        required={trace === 'single' || trace === 'lot'}
        info="Warum ohne Scan – bei einem Stück mit Rückverfolgung Pflicht, damit nachvollziehbar bleibt, woran gearbeitet wurde." />
      <Steady>
        <ActionButton icon={Check} label="Erledigen" tone="primary" height={ACT_H.main} disabled={busy}
          onClick={() => onDone(reason.trim() || null)} />
      </Steady>
    </div>
  );
}

function SkipForm({ order, step, onDone }: { order: number; step: OrderStep; onDone: () => void }) {
  const [reason, setReason] = useState('');
  const act = useAction('Nicht gespeichert.');
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: 12, background: 'var(--bg-2)', borderRadius: 8 }}>
      <Field name="reason" label="Warum nicht nötig?" value={reason} onChange={setReason} maxLength={2000} required
        placeholder="Kein Rost am Träger" info="Gilt für alle Stücke, die diesen Schritt noch nicht erledigt haben." />
      <Steady>
        <ActionButton icon={Ban} label="Nicht nötig" tone="primary" height={ACT_H.main} disabled={act.busy || !reason.trim()}
          onClick={() => void act.run(async () => { await api.stepSkip(order, step.n, reason.trim()); onDone(); })} />
      </Steady>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

/** Das Protokoll – wer, wann, woran, mit oder ohne Scan; zurücknehmen gleich danach ohne Grund, sonst mit. */
function Protocol({ order, facts }: { order: number; facts: StepFact[] }) {
  if (!facts.length) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6, borderTop: '1px solid var(--border-2)', paddingTop: 12 }}>
      <span className="ix-micro">Protokoll</span>
      {[...facts].reverse().map((f) => <FactRow key={f.id} order={order} f={f} />)}
    </div>
  );
}

function FactRow({ order, f }: { order: number; f: StepFact }) {
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState('');
  const act = useAction('Nicht zurückgenommen.');
  const undo = (why: string | null) => void act.run(async () => { await api.stepUndo(order, f.id, why); setAsking(false); });
  const struck = f.undone_by != null;
  const line = joined([
    `${f.step}. ${f.what}`, lookup(STEP_WORDS.kind, f.kind), f.piece != null ? String(f.piece).padStart(9, '0') : null,
    f.kind === 'done' ? (f.scanned ? 'gescannt' : 'ohne Scan') : null, f.by,
  ]);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 12.5 }}>
        <span style={{ textDecoration: struck ? 'line-through' : undefined, color: struck ? 'var(--fg-3)' : 'var(--fg-2)' }}>{line}</span>
        <span style={{ color: 'var(--fg-3)', fontSize: 11.5 }} data-tip={formatWhen(f.at).title}>{formatWhen(f.at).text}</span>
        {f.may_undo && !f.undo_needs_reason && (
          <ActionButton icon={Undo2} label="Rückgängig" disabled={act.busy} onClick={() => undo(null)} />
        )}
        {f.may_undo && f.undo_needs_reason && (
          <ActionButton icon={Undo2} label="Zurücknehmen" disabled={act.busy} onClick={() => setAsking(!asking)} />
        )}
      </div>
      {f.reason && <Quiet>Grund: {f.reason}</Quiet>}
      {struck && <Quiet>Zurückgenommen von {f.undone_by}{f.undone_reason ? ` – ${f.undone_reason}` : ''}</Quiet>}
      {asking && (
        <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <div style={{ flex: '1 1 260px', minWidth: 0 }}>
            <Field name="reason" label="Warum zurücknehmen?" value={reason} onChange={setReason} maxLength={2000} required />
          </div>
          <Steady>
            <ActionButton icon={Undo2} label="Zurücknehmen" tone="primary" height={ACT_H.main}
              disabled={act.busy || !reason.trim()} onClick={() => undo(reason.trim())} />
          </Steady>
        </div>
      )}
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

/** Stunden je Person an diesem Auftrag – aus «Nehmen» und den Stempeln abgeleitet. */
function Hours({ data }: { data: Steps }) {
  if (!data.hours.length) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4, borderTop: '1px solid var(--border-2)', paddingTop: 12 }}>
      <span className="ix-micro" data-tip="Gestempelte Zeit, während die Person eine Aufgabe dieses Auftrags hatte.">Stunden</span>
      {data.hours.map((h) => (
        <div key={h.person} style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12.5 }}>
          <span>{h.name}</span><span className="ix-tnum">{hm(h.minutes)}</span>
        </div>
      ))}
    </div>
  );
}
