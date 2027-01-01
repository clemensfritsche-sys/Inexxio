'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Ban, Check, CircleHelp, PenLine, ShieldCheck, Undo2, X } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { feedKey } from '@/lib/feed';
import { useAction } from '@/lib/use-action';
import { STEP_WORDS, TEMPLATE_WORDS, lookup } from '@/lib/vocab';
import { joined } from '@/lib/words';
import { formatWhen } from '@/lib/when';
import { formatObjectId } from '@/lib/utils';
import { checkSentences, crewText, doLabel, initialUses, lockText, materialUnscanned, missingUses, openUnits, unitLabel, usesOut, type UseDraft } from '@/lib/step-work';
import { TONE, type StatusCfg } from '@/lib/status-tone';
import { TakeTask } from '@/components/erp/detail-frame';
import { LineFold } from '@/components/erp/flow-line';
import { StatusBadge } from '@/components/erp/fields';
import { Segmented } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { SlideRail } from '@/components/erp/ui/slide-rail';
import { IdentText } from '@/components/erp/ident-text';
import { useScan } from '@/components/scan/scan-provider';
import { Field } from '@/components/form/field';
import { AnswerForm, isLot, PointList, SecondCheck } from './order-checks';
import { groupNr } from '@/lib/ident';
import { answersOut, missingAnswers, pointsFor, type AnswerDraft } from '@/lib/check-answers';
import { AnswerLines } from './order-deviations';
import { FactUses, UseInputs, UsePlans } from './order-uses';
import { StepDocuments } from './order-documents';
import { StepTermin, WaitForm } from './order-dates';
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

/** Die Schritte als Query – derselbe Schlüssel für die Linie, den Hauptknopf und die Stücke. */
export function useOrderSteps(order: number) {
  return useQuery({
    queryKey: qk.orderSteps(order),
    queryFn: ({ signal }) => api.orderSteps(order, { signal }),
    meta: { what: 'Schritte' },
  });
}

/** An einem Schritt, an dem nichts mehr zu tun ist, gibt es keinen Termin mehr zu setzen. */
const CLOSED = ['done', 'skipped', 'blocked'];

/**
 * ►►► **Ein Schritt, aufgeklappt auf der Linie** (E10a): was, wer, wo, der Stand je Stück und wer ihn hat («Nehmen» am roten
 * Zeichen, R49/R78); «‹Schritt› erledigen» mit Scan oder ohne Scan mit Grund (R57), dahinter «Geht nicht?» (warten, nicht
 * nötig). ◄◄◄ `shown`: erst offen lädt er die Unterlagen.
 */
export function StepBody({ order, step, data, shown, lead, date, onDone }: {
  order: number; step: OrderStep; data: Steps; shown: boolean; lead: boolean; date?: StepDate; onDone: () => void;
}) {
  const added = data.deviations.some((d) => d.kind === 'added' && d.step === step.n);
  const meta = joined([step.who.join(', '), step.where ? TEMPLATE_WORDS.where[step.where] : null,
    step.sometimes && !added ? 'manchmal' : null]);
  const open = openUnits(step);
  const [checking, setChecking] = useState<number | null | undefined>(undefined);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      <Quiet>{meta}</Quiet>
      {step.text && <p style={{ margin: 0, fontSize: 14, color: 'var(--fg-2)', whiteSpace: 'pre-wrap' }}>{step.text}</p>}
      {shown && <StepDocuments documents={step.documents} models={data.models} />}
      {step.task && <Crew task={step.task} order={order} />}
      {!!step.check_task?.holders.length && (
        <Quiet>{step.check_task.mine ? 'Du prüfst diesen Schritt.' : `${step.check_task.holder_names[0]} prüft ihn.`}</Quiet>
      )}
      <StepTermin order={order} n={step.n} date={date} open={step.units.some((u) => !CLOSED.includes(u.state))} />
      <UsePlans step={step} />
      <PointList step={step} />
      <Units step={step} locked={!!data.lock} checking={checking} onCheck={setChecking} />
      {!data.lock && checkSentences(step).map((s) => <Quiet key={s}>{s}</Quiet>)}
      {checking !== undefined && (
        <SecondCheck order={order} step={step} piece={checking} data={data} onDone={() => setChecking(undefined)} />
      )}
      {open.length > 0 && <StepActions order={order} step={step} data={data} open={open} lead={lead} onDone={onDone} />}
      {/* Ein Schritt dazu ist auch vorher schon «nicht nötig» – sonst stünde er da, bis er dran ist. */}
      {added && !open.length && step.may_skip && <NotNeeded order={order} step={step} />}
    </div>
  );
}

/** So viele Stücke stehen einzeln da, der Rest ist eine Zahl zum Aufklappen. */
const UNITS_SHOWN = 6;

/** **Die Stücke, an denen hier noch etwas ist** – was erledigt ist, zählt der Kopf des Punkts und nennt das Protokoll. */
function Units({ step, locked, checking, onCheck }: {
  step: OrderStep; locked: boolean; checking: number | null | undefined; onCheck: (piece: number | null | undefined) => void;
}) {
  const [all, setAll] = useState(false);
  const many = step.units.length > 1;
  // Was eine Hand braucht, zuerst: prüfen, nacharbeiten, gesperrt; dann, was einfach dran ist.
  const rank = (u: Unit) => (['check', 'rework', 'confirm', 'blocked'].includes(u.state) ? 0 : 1);
  const rows = step.units.filter((u) => !many || u.state !== 'done').sort((a, b) => rank(a) - rank(b));
  const shown = all ? rows : rows.slice(0, UNITS_SHOWN);
  if (!rows.length || (!many && rows[0].piece == null && ['next', 'done', 'later'].includes(rows[0].state))) return null;
  return (
    <div style={{ display: 'flex', gap: '8px 14px', flexWrap: 'wrap', alignItems: 'center' }}>
      {shown.map((u) => {
        const cfg = lookup(UNIT_CFG, u.state);
        const mine = checking === (u.piece ?? null);
        return (
          <span key={u.piece ?? 0} style={{ display: 'inline-flex', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
            {u.piece != null && <ObjId value={u.piece} />}
            {cfg && (u.state !== 'next' || !many) && <StatusBadge cfg={cfg} />}
            {u.rework && <span style={{ fontSize: 13, color: 'var(--fg-3)' }}>{u.rework}</span>}
            {u.state === 'check' && !locked && u.may_check && (
              <ActionButton icon={mine ? X : ShieldCheck} worded label={mine ? 'Schliessen' : u.check_alone ? 'Allein prüfen' : 'Prüfen'}
                onClick={() => onCheck(mine ? undefined : (u.piece ?? null))} />
            )}
          </span>
        );
      })}
      {rows.length > shown.length && (
        <button type="button" className="erp-linkbtn" onClick={() => setAll(true)}>und {rows.length - shown.length} weitere</button>
      )}
    </div>
  );
}

/** ►► **Wer daran ist** – und «Mitmachen», wenn ihn schon jemand hat (der Lehrling auch ohne die Fähigkeit). ◄◄ Läuft
 *  meine Zeit auf einem anderen Auftrag, steht es da, mit dem Wechsel hierher: sonst zählt die Arbeit dort. */
function Crew({ task, order }: { task: NonNullable<OrderStep['task']>; order: number }) {
  const mine = useQuery({ queryKey: feedKey('todo'), queryFn: () => api.tasks(), select: (t) => t.mine ?? null,
    meta: { what: 'Aufgaben' } }).data;
  const word = task.offered ? 'Nehmen' : task.join ? 'Mitmachen' : null;
  const away = mine && mine.object_id !== order && !task.mine ? mine : null;
  return (
    <>
      {(crewText(task) || task.join) && <div style={{ display: 'flex', alignItems: 'center', gap: '8px 12px', flexWrap: 'wrap' }}>
        {crewText(task) && <Quiet>{crewText(task)}</Quiet>}
        {task.join && <TakeTask taskKey={task.key} label="Mitmachen" />}
      </div>}
      {task.join && task.join_note && <Quiet>{task.join_note}</Quiet>}
      {away && <Quiet>
        Deine Zeit läuft auf <ObjId value={away.object_id} /> {away.name ?? ''}{word ? ` – mit «${word}» läuft sie hier.` : '.'}
      </Quiet>}
    </>
  );
}

type Unit = OrderStep['units'][number];

/** Erledigen (Scan · ohne Scan · am Auftrag ohne Stück) und «Geht nicht?». Hat der Schritt Prüfpunkte «wer es macht»,
 *  kommt nach der Wahl des Stücks die Eingabe der Antworten (R29–R31) – erledigt wird mit ihnen. */
function StepActions({ order, step, data, open, lead, onDone }: {
  order: number; step: OrderStep; data: Steps; open: Unit[]; lead: boolean; onDone: () => void;
}) {
  const scan = useScan();
  const act = useAction('Nicht erledigt.');
  const [pending, setPending] = useState<{ piece: number | null; scanned: boolean } | null>(null);
  const [stuck, setStuck] = useState(false);
  /** Sicherheitsrelevantes Material ohne gute Prüfung geht mit diesem Schritt zum Kunden: der Satz des Servers. */
  const [ask, setAsk] = useState<string | null>(null);
  const [risk, setRisk] = useState('');
  const pieces = open.map((u) => u.piece).filter((p): p is number => p != null);
  const asks = pointsFor(step, false).length > 0 || step.uses.length > 0;
  const unitOf = (piece: number | null) => open.find((u) => (u.piece ?? null) === piece);
  const done = (piece: number | null, scanned: boolean, reason: string | null = null,
    drafts: Record<number, AnswerDraft> = {}, used: Record<number, UseDraft> = {}) => void act.run(async () => {
    const answers = answersOut(pointsFor(step, false), drafts, isLot(data, piece));
    await api.stepDone(order, step.n, { piece, scanned, reason: scanned ? null : reason, risk: risk.trim() || null, answers, uses: usesOut(used, reason, step.units.some((u) => (u.piece ?? null) === piece && u.state === 'rework')) });
    setPending(null);
    setAsk(null); setRisk('');
    onDone();
  }, (e) => {
    if (e instanceof ApiError && e.field === 'reason' && piece != null) setPending({ piece, scanned: false });
    if (e instanceof ApiError && e.field === 'risk') setAsk(e.message);
  });
  // Fragt der Schritt nichts, ist er mit der Wahl erledigt – ausser davor fehlt eine Prüfung: das sagt erst ein Satz (R34).
  const chosen = (piece: number | null, scanned: boolean) => (asks || unitOf(piece)?.early ? setPending({ piece, scanned }) : done(piece, scanned));
  const viaScan = () => scan({
    steps: [{
      label: 'Stück', kind: 'object', restrict: true,
      candidates: pieces.map((p) => ({ objectId: p, label: pieceLabel(p, data) })),
    }],
    onComplete: (ids, via) => { if (ids[0] != null) chosen(ids[0], via === 'scan'); },
  });
  // Schwarz ist genau eine Bahn: am Schritt, der dran ist – und steht eine Eingabe offen, die an ihrem Ende. Was der
  // Griff auslöst, ist dasselbe wie eh und je: scannen, die Eingabe öffnen oder gleich erledigen.
  const opens = asks || !!unitOf(null)?.early;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {!pending && (
        <SlideRail label={doLabel(step)} hint={pieces.length ? 'Schieben und scannen' : opens ? 'Schieben und eingeben' : undefined}
          quiet={!lead || stuck} busy={act.busy} failed={!!act.error} onDone={pieces.length ? viaScan : () => chosen(null, false)} />
      )}
      <Steady>
        {(pieces.length > 0 || pending) && (
          <ActionButton icon={pending ? X : PenLine} label={pending ? 'Schliessen' : 'Ohne Scan'} worded height={ACT_H.main} disabled={act.busy}
            onClick={() => setPending(pending ? null : { piece: pieces[0], scanned: false })} />
        )}
        <ActionButton icon={stuck ? X : CircleHelp} label={stuck ? 'Schliessen' : 'Geht nicht?'} worded height={ACT_H.main} disabled={act.busy} onClick={() => setStuck(!stuck)} />
      </Steady>
      {pending && ask && (
        <div className="erp-box">
          <Quiet>{ask}</Quiet>
          <Field name="risk" label="Warum geht es trotzdem hinaus?" value={risk} onChange={setRisk} maxLength={500} required
            info="Steht mit Ihrem Namen am Auftrag und am Stück." />
        </div>
      )}
      {pending && (
        <DoneForm key={pending.piece ?? 0} order={order} step={step} open={open} data={data} pending={pending} busy={act.busy} failed={!!act.error}
          onPiece={(piece) => setPending({ piece, scanned: false })}
          onDone={(reason, drafts, used) => done(pending.piece, pending.scanned, reason, drafts, used)} />
      )}
      {stuck && <Stuck order={order} step={step} next={data.next_day ?? null} onDone={() => setStuck(false)} />}
      {act.error && act.error !== ask && <ErrorText msg={act.error} />}
    </div>
  );
}

function pieceLabel(piece: number, data: Steps): string {
  const p = data.pieces.find((x) => x.object_id === piece);
  return p ? `Stück von ${groupNr(`${p.article}-${p.version}`)}` : 'Stück';
}

/** Vor dem Erledigen: **an welchem Stück** (auch nach dem Scan), die Antworten und das Material – und EINE Frage «Warum
 *  ohne Scan?» für Stück und Material zusammen (R57). Je Stück eine eigene Eingabe: ein Wechsel beginnt leer. */
function DoneForm({ order, step, open, data, pending, busy, failed, onPiece, onDone }: {
  order: number; step: OrderStep; open: Unit[]; data: Steps; pending: { piece: number | null; scanned: boolean };
  busy: boolean; failed: boolean; onPiece: (p: number) => void;
  onDone: (reason: string | null, drafts: Record<number, AnswerDraft>, used: Record<number, UseDraft>) => void;
}) {
  const [reason, setReason] = useState('');
  const [drafts, setDrafts] = useState<Record<number, AnswerDraft>>({});
  const [used, setUsed] = useState<Record<number, UseDraft>>(() => initialUses(step));
  const { piece, scanned } = pending;
  const trace = data.pieces.find((p) => p.object_id === piece)?.trace;
  const unit = open.find((u) => (u.piece ?? null) === piece);
  const rework = unit?.state === 'rework';
  const loose = materialUnscanned(step, used);
  const points = pointsFor(step, false);
  // Der Grund ist Pflicht wie am Server (R57): am Stück mit Rückverfolgung und an jedem Material ohne Scan.
  const needsReason = loose || (!scanned && (trace === 'single' || trace === 'lot'));
  const missing = [...missingUses(step, used, rework), ...missingAnswers(points, drafts, trace === 'lot'),
    ...(needsReason && !reason.trim() ? ['Grund, warum ohne Scan'] : [])];
  return (
    <div className="erp-box">
      <strong style={{ fontSize: 13 }}>
        <IdentText text={joined([`${step.what} erledigen`, piece != null ? `Stück ${formatObjectId(piece)}` : null, unit?.rework])} />
      </strong>
      {!scanned && open.length > 1 && piece != null && (
        <Segmented value={String(piece)} onChange={(v) => onPiece(Number(v))}
          options={open.filter((u) => u.piece != null).map((u) => ({ value: String(u.piece), label: unitLabel(u) }))} />
      )}
      {unit?.early && <Quiet>{unit.early}</Quiet>}
      <UseInputs step={step} drafts={used} rework={rework} onChange={setUsed} />
      <AnswerForm order={order} points={points} lot={trace === 'lot'} drafts={drafts}
        onChange={setDrafts} remoteOk={false} pass={(unit?.passes ?? 0) + 1} unit={piece == null ? 'der Auftrag' : undefined} />
      {((!scanned && piece != null) || loose) && (
        <Field name="reason" label="Warum ohne Scan?" value={reason} onChange={setReason} maxLength={2000}
          required={needsReason}
          info="Für das Stück und das Material. Pflicht bei einem Stück mit Rückverfolgung und bei jedem Material, damit nachvollziehbar bleibt, woran und woraus gearbeitet wurde." />
      )}
      <SlideRail label={doLabel(step)} lock={lockText(missing)} busy={busy} failed={failed}
        onDone={() => onDone(reason.trim() || null, drafts, used)} />
    </div>
  );
}

/** ►► **«Geht nicht?»** – warten (ein Termin mit Grund, U136), an einem «manchmal»-Schritt auch «Nicht nötig» (R36). ◄◄ */
function Stuck({ order, step, next, onDone }: { order: number; step: OrderStep; next: string | null; onDone: () => void }) {
  const [way, setWay] = useState<'wait' | 'skip'>('wait');
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      {step.may_skip && <Segmented value={way} onChange={(v) => setWay(v === 'skip' ? 'skip' : 'wait')}
        options={[{ value: 'wait', label: 'Ich muss warten' }, { value: 'skip', label: 'Nicht nötig' }]} />}
      {way === 'wait' || !step.may_skip ? <WaitForm order={order} n={step.n} next={next} onDone={onDone} />
        : <SkipForm order={order} step={step} onDone={onDone} />}
    </div>
  );
}

/** **«Nicht nötig»**, bevor der Schritt dran ist (R36) – nur an einem Schritt dazu. */
function NotNeeded({ order, step }: { order: number; step: OrderStep }) {
  const [asking, setAsking] = useState(false);
  return (
    <>
      <Steady>
        <ActionButton icon={asking ? X : Ban} label={asking ? 'Schliessen' : 'Nicht nötig'} worded height={ACT_H.main} onClick={() => setAsking(!asking)} />
      </Steady>
      {asking && <SkipForm order={order} step={step} onDone={() => setAsking(false)} />}
    </>
  );
}

function SkipForm({ order, step, onDone }: { order: number; step: OrderStep; onDone: () => void }) {
  const [reason, setReason] = useState('');
  const act = useAction('Nicht gespeichert.');
  return (
    <div className="erp-box">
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

/** **Das Protokoll eines Schritts** – wer, wann, woran, mit oder ohne Scan; zurücknehmen gleich danach ohne Grund, sonst mit.
 *  Solange am Schritt gearbeitet wird, ist es eine Zeile (`start` = false). */
export function Protocol({ order, data, n, start }: { order: number; data: Steps; n: number; start: boolean }) {
  const facts = data.facts.filter((f) => f.step === n);
  if (!facts.length) return null;
  return (
    <LineFold label="Protokoll" said={facts.length === 1 ? '1 Eintrag' : `${facts.length} Einträge`} start={start}>
      {[...facts].reverse().map((f) => (
        <div key={f.id} style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
          <FactRow order={order} f={f} />
          <FactUses f={f} />
          <AnswerLines order={order} answers={data.answers.filter((a) => a.fact === f.id)}
            onCorrect={(a, close) => <CorrectForm order={order} data={data} f={f} a={a} onDone={close} />} />
        </div>
      ))}
    </LineFold>
  );
}

function FactRow({ order, f }: { order: number; f: StepFact }) {
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState('');
  const act = useAction('Nicht zurückgenommen.');
  const undo = (why: string | null) => void act.run(async () => { await api.stepUndo(order, f.id, why); setAsking(false); });
  const struck = f.undone_by != null;
  const line = joined([
    lookup(STEP_WORDS.kind, f.kind), f.piece != null ? formatObjectId(f.piece) : null,
    f.kind === 'done' ? (f.scanned ? 'gescannt' : 'ohne Scan') : null, f.by,
  ]);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 12.5 }}>
        <span style={{ textDecoration: struck ? 'line-through' : undefined, color: struck ? 'var(--fg-3)' : 'var(--fg-2)' }}><IdentText text={line} /></span>
        <span style={{ color: 'var(--fg-3)', fontSize: 11.5 }} data-tip={formatWhen(f.at).title}>{formatWhen(f.at).text}</span>
        {f.may_undo && !f.undo_needs_reason && (
          <ActionButton icon={Undo2} label="Rückgängig" disabled={act.busy} onClick={() => undo(null)} />
        )}
        {f.may_undo && f.undo_needs_reason && (
          <ActionButton icon={asking ? X : Undo2} label={asking ? 'Schliessen' : 'Zurücknehmen'} disabled={act.busy} onClick={() => setAsking(!asking)} />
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
export function CorrectForm({ order, data, f, a, onDone }: { order: number; data: Steps; f: StepFact; a: Answer; onDone: () => void }) {
  const [drafts, setDrafts] = useState<Record<number, AnswerDraft>>({});
  const [reason, setReason] = useState('');
  const act = useAction('Nicht berichtigt.');
  const step = data.steps.find((s) => s.n === f.step);
  const point = step?.checks.find((p) => p.j === a.point);
  if (!point) return null;
  const lot = isLot(data, f.piece ?? null);
  // Gesperrt hat dieser Befund – ein gutes Ergebnis hebt die Sperre mit auf (`checking.lift_if_gone`): das steht vorher da.
  // Bei einem sicherheitsrelevanten Stück hebt sie die zweite Person auf: der Satz des Servers (`release_problem`).
  const stays = data.pieces.find((p) => p.object_id === f.piece)?.release_problem;
  const lifts = a.good === false && step?.units.some((u) => (u.piece ?? null) === (f.piece ?? null) && u.state === 'blocked');
  return (
    <div className="erp-box">
      <strong style={{ fontSize: 13 }}><IdentText text={joined(['Berichtigen', f.piece != null ? `Stück ${formatObjectId(f.piece)}` : null])} /></strong>
      {lifts && stays && <Quiet>Berichtigt ist es sofort, gesperrt bleibt das Stück noch. {stays}</Quiet>}
      {lifts && !stays && <Quiet>Ist das berichtigte Ergebnis gut, ist {f.piece != null ? 'das Stück' : 'der Auftrag'} nicht mehr gesperrt. Dein Name und der Grund stehen im Protokoll.</Quiet>}
      <AnswerForm order={order} points={[point]} lot={lot} drafts={drafts} onChange={setDrafts} remoteOk={a.second} />
      <Field name="reason" label="Warum berichtigen?" value={reason} onChange={setReason} maxLength={2000} required />
      <Steady>
        <ActionButton icon={Check} label="Berichtigen" tone="primary" height={ACT_H.main} disabled={act.busy || !reason.trim()}
          onClick={() => void act.run(async () => {
            await api.correctAnswer(order, a.id, { answer: answersOut([point], drafts, lot)[0], reason: reason.trim() });
            onDone();
          })} />
      </Steady>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}
