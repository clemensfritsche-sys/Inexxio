'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Ban, Check, PenLine, ScanLine, ShieldCheck, Undo2 } from 'lucide-react';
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
import { AnswerForm, isLot, PointList, SecondCheck } from './order-checks';
import { answersOut, pointsFor, type AnswerDraft } from '@/lib/check-answers';
import { AnswerLines, Deviations, VersionProposal } from './order-deviations';
import { FactUses, initialUses, MaterialBlock, UseInputs, UsePlans, usesOut, type UseDraft } from './order-uses';
import { StepTermin, useOrderDates } from './order-dates';
import type { OrderStep, OrderSteps as Steps, StepDate, StepFact } from '@/types';

type Answer = Steps['answers'][number];

/** Der Stand eines Stücks an einem Schritt – erledigt grün, dran und wartend gelb, gesperrt rot, sonst grau. */
const UNIT_CFG: Record<keyof typeof STEP_WORDS.state, StatusCfg> = {
  done: { label: STEP_WORDS.state.done, ...TONE.done },
  skipped: { label: STEP_WORDS.state.skipped, ...TONE.closed },
  next: { label: STEP_WORDS.state.next, ...TONE.pending },
  later: { label: STEP_WORDS.state.later, ...TONE.closed },
  check: { label: STEP_WORDS.state.check, ...TONE.pending },
  confirm: { label: STEP_WORDS.state.confirm, ...TONE.pending },
  rework: { label: STEP_WORDS.state.rework, ...TONE.pending },
  wait: { label: STEP_WORDS.state.wait, ...TONE.closed },
  blocked: { label: STEP_WORDS.state.blocked, ...TONE.danger },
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
  const dates = useOrderDates(order);
  const data = q.data;
  if (data && !data.steps.length) return null;
  return (
    <Card title="Schritte" jump info="Was in diesem Auftrag zu tun ist – der Reihe nach, je Stück. Wer einen Schritt nimmt, hat ihn; seine Zeit läuft auf diesen Auftrag.">
      {!data ? <Skeleton lines={3} /> : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {data.lock && <GateLock sentence={data.lock} />}
          <Quiet>{data.finished ? 'Fertig – jeder Schritt ist erledigt.' : `${data.done} von ${data.total} erledigt`}</Quiet>
          {data.proposal && <TodoAt part="fassung" objectId={order}><VersionProposal order={order} data={data} /></TodoAt>}
          {data.steps.map((s) => <StepBlock key={s.n} order={order} step={s} data={data} date={dates.find((d) => d.step === s.n)} />)}
          <TodoAt part="abweichungen" objectId={order}><Deviations order={order} data={data} /></TodoAt>
          <TodoAt part="material" objectId={order}><MaterialBlock order={order} data={data} /></TodoAt>
          <Protocol order={order} data={data} />
          <Hours data={data} />
        </div>
      )}
    </Card>
  );
}

/** An einem Schritt, an dem nichts mehr zu tun ist, gibt es keinen Termin mehr zu setzen. */
const CLOSED = ['done', 'skipped', 'blocked'];

function StepBlock({ order, step, data, date }: { order: number; step: OrderStep; data: Steps; date?: StepDate }) {
  const meta = joined([step.who.join(', '), step.where ? TEMPLATE_WORDS.where[step.where] : null,
    step.sometimes ? 'manchmal' : null]);
  const open = step.units.filter((u) => u.state === 'next');
  const [checking, setChecking] = useState<number | null | undefined>(undefined);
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
        {step.check_task && (
          <Quiet>{step.check_task.mine ? 'Du prüfst diesen Schritt.' : step.check_task.holder_name
            ? `${step.check_task.holder_name} prüft ihn.` : 'Wartet auf die zweite Person.'}</Quiet>
        )}
        <StepTermin order={order} n={step.n} date={date} open={step.units.some((u) => !CLOSED.includes(u.state))} />
        <UsePlans step={step} />
        <PointList order={order} step={step} finished={data.finished} />
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {step.units.map((u) => {
            const cfg = lookup(UNIT_CFG, u.state);
            return (
              <span key={u.piece ?? 0} style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}>
                {u.piece != null ? <ObjId value={u.piece} /> : <span style={{ fontSize: 12 }}>Auftrag</span>}
                {cfg && <StatusBadge cfg={cfg} />}
                {u.rework && <span style={{ fontSize: 12, color: 'var(--fg-3)' }}>{u.rework}</span>}
                {u.state === 'check' && !data.lock && (u.may_check
                  ? <ActionButton icon={ShieldCheck} label="Prüfen" onClick={() => setChecking(checking === (u.piece ?? null) ? undefined : (u.piece ?? null))} />
                  : u.check_problem && <span style={{ fontSize: 12, color: 'var(--fg-3)' }} data-tip={u.check_problem}>prüft jemand anderes</span>)}
              </span>
            );
          })}
        </div>
        {checking !== undefined && (
          <SecondCheck order={order} step={step} piece={checking} data={data} onDone={() => setChecking(undefined)} />
        )}
        {!data.lock && open.length > 0 && <StepActions order={order} step={step} data={data} open={open.map((u) => u.piece ?? null)} />}
      </div>
    </TodoAt>
  );
}

/** Erledigen (Scan · ohne Scan · am Auftrag ohne Stück) und «Nicht nötig». Hat der Schritt Prüfpunkte «wer es macht»,
 *  kommt nach der Wahl des Stücks die Eingabe der Antworten (R29–R31) – erledigt wird mit ihnen. */
function StepActions({ order, step, data, open }: {
  order: number; step: OrderStep; data: Steps; open: (number | null)[];
}) {
  const scan = useScan();
  const act = useAction('Nicht erledigt.');
  const [pending, setPending] = useState<{ piece: number | null; scanned: boolean } | null>(null);
  const [skip, setSkip] = useState(false);
  const pieces = open.filter((p): p is number => p != null);
  const asks = pointsFor(step, false).length > 0 || step.uses.length > 0;
  const done = (piece: number | null, scanned: boolean, reason: string | null = null,
    drafts: Record<number, AnswerDraft> = {}, used: Record<number, UseDraft> = {}) => void act.run(async () => {
    const answers = answersOut(pointsFor(step, false), drafts, isLot(data, piece));
    await api.stepDone(order, step.n, { piece, scanned, reason, answers, uses: usesOut(used) });
    setPending(null);
  }, (e) => { if (e instanceof ApiError && e.field === 'reason' && piece != null) setPending({ piece, scanned: false }); });
  const chosen = (piece: number | null, scanned: boolean) => (asks ? setPending({ piece, scanned }) : done(piece, scanned));
  const viaScan = () => scan({
    steps: [{
      label: 'Stück', kind: 'object', restrict: true,
      candidates: pieces.map((p) => ({ objectId: p, label: pieceLabel(p, data) })),
    }],
    onComplete: (ids, via) => { if (ids[0] != null) chosen(ids[0], via === 'scan'); },
  });
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <Steady>
        {pieces.length ? <>
          <ActionButton icon={ScanLine} label={`${step.what} erledigen`} tone="primary" height={ACT_H.main}
            disabled={act.busy} onClick={viaScan} />
          <ActionButton icon={PenLine} label="Ohne Scan" height={ACT_H.main} disabled={act.busy}
            onClick={() => setPending(pending ? null : { piece: pieces[0], scanned: false })} />
        </> : (
          <ActionButton icon={Check} label={`${step.what} erledigen`} tone="primary" height={ACT_H.main}
            disabled={act.busy} onClick={() => chosen(null, false)} />
        )}
        {step.may_skip && (
          <ActionButton icon={Ban} label="Nicht nötig" height={ACT_H.main} disabled={act.busy} onClick={() => setSkip(!skip)} />
        )}
      </Steady>
      {pending && (
        <DoneForm order={order} step={step} pieces={pieces} data={data} pending={pending} busy={act.busy}
          onPiece={(piece) => setPending({ piece, scanned: false })}
          onDone={(reason, drafts, used) => done(pending.piece, pending.scanned, reason, drafts, used)} />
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

/** Vor dem Erledigen: welches Stück, warum ohne Scan (R57 – mit Rückverfolgung Pflicht) und die Antworten. */
function DoneForm({ order, step, pieces, data, pending, busy, onPiece, onDone }: {
  order: number; step: OrderStep; pieces: number[]; data: Steps; pending: { piece: number | null; scanned: boolean };
  busy: boolean; onPiece: (p: number) => void;
  onDone: (reason: string | null, drafts: Record<number, AnswerDraft>, used: Record<number, UseDraft>) => void;
}) {
  const [reason, setReason] = useState('');
  const [drafts, setDrafts] = useState<Record<number, AnswerDraft>>({});
  const [used, setUsed] = useState<Record<number, UseDraft>>(() => initialUses(step));
  const { piece, scanned } = pending;
  const trace = data.pieces.find((p) => p.object_id === piece)?.trace;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: 12, background: 'var(--bg-2)', borderRadius: 8 }}>
      {!scanned && pieces.length > 1 && piece != null && (
        <Segmented value={String(piece)} onChange={(v) => onPiece(Number(v))}
          options={pieces.map((p) => ({ value: String(p), label: String(p).padStart(9, '0') }))} />
      )}
      {!scanned && piece != null && (
        <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={2000}
          required={trace === 'single' || trace === 'lot'}
          info="Warum ohne Scan – bei einem Stück mit Rückverfolgung Pflicht, damit nachvollziehbar bleibt, woran gearbeitet wurde." />
      )}
      <UseInputs step={step} drafts={used} onChange={setUsed} />
      <AnswerForm order={order} points={pointsFor(step, false)} lot={trace === 'lot'} drafts={drafts}
        onChange={setDrafts} remoteOk={false} />
      <Steady>
        <ActionButton icon={Check} label="Erledigen" tone="primary" height={ACT_H.main} disabled={busy}
          onClick={() => onDone(reason.trim() || null, drafts, used)} />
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
function Protocol({ order, data }: { order: number; data: Steps }) {
  const facts = data.facts;
  if (!facts.length) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6, borderTop: '1px solid var(--border-2)', paddingTop: 12 }}>
      <span className="ix-micro">Protokoll</span>
      {[...facts].reverse().map((f) => (
        <div key={f.id} style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
          <FactRow order={order} f={f} />
          <FactUses f={f} />
          <AnswerLines order={order} answers={data.answers.filter((a) => a.fact === f.id)}
            onCorrect={(a) => <CorrectForm order={order} data={data} f={f} a={a} />} />
        </div>
      ))}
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

/** **Eine Antwort berichtigen** – dieselbe Eingabe wie beim Erledigen, dazu der Grund; die alte bleibt sichtbar. */
function CorrectForm({ order, data, f, a }: { order: number; data: Steps; f: StepFact; a: Answer }) {
  const [drafts, setDrafts] = useState<Record<number, AnswerDraft>>({});
  const [reason, setReason] = useState('');
  const act = useAction('Nicht berichtigt.');
  const step = data.steps.find((s) => s.n === f.step);
  const point = step?.checks.find((p) => p.j === a.point);
  if (!point) return null;
  const lot = isLot(data, f.piece ?? null);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: 12, background: 'var(--bg-2)', borderRadius: 8 }}>
      <AnswerForm order={order} points={[point]} lot={lot} drafts={drafts} onChange={setDrafts} remoteOk={a.second} />
      <Field name="reason" label="Warum berichtigen?" value={reason} onChange={setReason} maxLength={2000} required />
      <Steady>
        <ActionButton icon={Check} label="Berichtigen" tone="primary" height={ACT_H.main} disabled={act.busy || !reason.trim()}
          onClick={() => void act.run(() => api.correctAnswer(order, a.id,
            { answer: answersOut([point], drafts, lot)[0], reason: reason.trim() }))} />
      </Steady>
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
