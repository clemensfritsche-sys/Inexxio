'use client';

import { useRef, useState } from 'react';
import { Camera } from 'lucide-react';
import { api } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { CHECK_WORDS, lookup } from '@/lib/vocab';
import { joined } from '@/lib/words';
import { Field } from '@/components/form/field';
import { Label } from '@/components/erp/controls';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjectSelect } from '@/components/erp/object-select';
import { SignaturePad } from '@/components/erp/signature-pad';
import { ActionButton } from '@/components/erp/ui/action';
import { SlideRail } from '@/components/erp/ui/slide-rail';
import { findPiece } from '@/components/erp/piece/piece-ui';
import { answersOut, consequence, missingAnswers, pointsFor, valuesNeeded, type AnswerDraft } from '@/lib/check-answers';
import { formatObjectId } from '@/lib/utils';
import { lockText } from '@/lib/step-work';
import type { OrderStep, OrderSteps as Steps } from '@/types';

type Point = OrderStep['checks'][number];
const empty = (): AnswerDraft => ({ values: [], document: null, image: null, tool: null, remote: false });

/** ►►► **Die Antworten zu den Prüfpunkten** (R29–R31, R35): je Prüfpunkt die Frage, das Soll und die Eingabe seiner
 *  Form; bei einem Los so viele Werte wie die Stichprobe; ein Prüfmittel freiwillig. ◄◄◄ */
export function AnswerForm({ order, points, lot, drafts, onChange, remoteOk, pass, unit }: {
  order: number; points: Point[]; lot: boolean;
  /** Der wievielte Durchlauf das ist und woran – dann sagt ein «nicht gut» schon vor dem Erledigen, was es auslöst. */
  pass?: number; unit?: string; drafts: Record<number, AnswerDraft>;
  onChange: (d: Record<number, AnswerDraft>) => void; remoteOk: boolean;
}) {
  if (!points.length) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {points.map((p) => (
        <PointInput key={p.j} order={order} p={p} lot={lot} d={drafts[p.j] ?? empty()} remoteOk={remoteOk && p.photo_ok}
          warn={pass == null ? null : consequence(p, drafts[p.j]?.values ?? [], pass, unit)}
          onChange={(d) => onChange({ ...drafts, [p.j]: d })} />
      ))}
    </div>
  );
}

function PointInput({ order, p, lot, d, remoteOk, warn, onChange }: {
  order: number; p: Point; lot: boolean; d: AnswerDraft; remoteOk: boolean; warn: string | null; onChange: (d: AnswerDraft) => void;
}) {
  const need = valuesNeeded(p, lot);
  const setValue = (i: number, v: string) => {
    const values = [...d.values];
    values[i] = v;
    onChange({ ...d, values });
  };
  const head = joined([p.ask, p.soll ? `Soll ${p.soll}` : null, need > 1 ? `${need} Werte` : null]);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      <Label>{head}</Label>
      {p.form === 'yesno' && Array.from({ length: need }, (_, i) => (
        <div key={i} className="erp-yesno" role="group" aria-label={need > 1 ? `${p.ask} ${i + 1}` : p.ask}>
          {need > 1 && <span className="ix-tnum" style={{ fontSize: 12, color: 'var(--fg-3)', width: 20 }}>{i + 1}</span>}
          {(['ja', 'nein'] as const).map((v) => (
            <button key={v} type="button" aria-pressed={d.values[i] === v} className="erp-choice-tile"
              onClick={() => setValue(i, d.values[i] === v ? '' : v)}>{v === 'ja' ? 'Ja' : 'Nein'}</button>
          ))}
        </div>
      ))}
      {p.form === 'number' && (
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {Array.from({ length: need }, (_, i) => (
            <div key={i} style={{ width: 120 }}>
              <Field name={`answer-${p.j}-${i}`} label={need > 1 ? `Wert ${i + 1}` : `Wert${p.unit ? ` in ${p.unit}` : ''}`}
                value={d.values[i] ?? ''} onChange={(v) => setValue(i, v)} maxLength={30} />
            </div>
          ))}
        </div>
      )}
      {warn && <span role="status" style={{ fontSize: 12.5, color: 'var(--danger)' }}>{warn}</span>}
      {p.form === 'text' && (
        <Field name={`answer-${p.j}`} label="Antwort" value={d.values[0] ?? ''} onChange={(v) => setValue(0, v)} maxLength={500} rows={2} />
      )}
      {p.form === 'signature' && (
        <>
          <Field name={`answer-${p.j}`} label="Name, wer unterschreibt" value={d.values[0] ?? ''} onChange={(v) => setValue(0, v)} maxLength={500} />
          <SignaturePad value={d.image} onChange={(image) => onChange({ ...d, image })} />
        </>
      )}
      {(p.form === 'photo' || remoteOk) && <PhotoInput order={order} p={p} d={d} onChange={onChange} />}
      {remoteOk && (
        <label style={{ display: 'inline-flex', gap: 6, alignItems: 'center', fontSize: 12.5 }}>
          <input type="checkbox" checked={d.remote} onChange={(e) => onChange({ ...d, remote: e.target.checked })} />
          Am Foto geprüft, nicht vor Ort
        </label>
      )}
      {p.form === 'number' && (
        <div style={{ maxWidth: 320 }}>
          <ObjectSelect label="Prüfmittel (freiwillig)" value={d.tool} onChange={(tool) => onChange({ ...d, tool })}
            find={findPiece} kind="object" placeholder="Nummer oder scannen" scanLabel="Prüfmittel" emptyOption="Keins" />
        </div>
      )}
    </div>
  );
}

/** Ein Foto als Dokument am Auftrag – «Foto zu ‹Frage›»; die Antwort trägt seine Nummer. */
function PhotoInput({ order, p, d, onChange }: { order: number; p: Point; d: AnswerDraft; onChange: (d: AnswerDraft) => void }) {
  const input = useRef<HTMLInputElement | null>(null);
  const act = useAction('Foto nicht abgelegt.');
  const pick = (files: FileList | null) => {
    const file = files?.[0];
    if (!file) return;
    void act.run(async () => {
      const res = await api.fileDocument([file], { art: 'Foto', name: `Foto zu «${p.ask}»`, source: 'file', refs: [order] });
      onChange({ ...d, document: res.document.object_id });
    });
  };
  return (
    <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
      <input ref={input} type="file" accept="image/*" capture="environment" hidden onChange={(e) => pick(e.target.files)} />
      <ActionButton icon={Camera} label={d.document ? 'Anderes Foto' : 'Foto'} disabled={act.busy} onClick={() => input.current?.click()} />
      {d.document != null && <Quiet>{`Foto ${formatObjectId(d.document)} abgelegt`}</Quiet>}
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

/** ►► **Die zweite Person prüft** (R33, T3) – die Prüfpunkte «jemand anderes» an einem Stück, das darauf wartet. ◄◄ Wer
 *  daran gearbeitet hat, prüft allein: nur mit Grund (`check_alone`). */
export function SecondCheck({ order, step, piece, data, onDone }: {
  order: number; step: OrderStep; piece: number | null; data: Steps; onDone: () => void;
}) {
  const [drafts, setDrafts] = useState<Record<number, AnswerDraft>>({});
  const act = useAction('Nicht geprüft.');
  const points = pointsFor(step, true);
  const lot = isLot(data, piece);
  const unit = step.units.find((u) => (u.piece ?? null) === piece);
  const alone = !!unit?.check_alone;
  const [reason, setReason] = useState('');
  const missing = missingAnswers(points, drafts, lot);
  return (
    <div className="erp-box">
      {alone && <Field name="check-alone" label="Warum prüft niemand anderes?" value={reason} onChange={setReason} maxLength={2000} rows={2} required
        info="Du hast hier gearbeitet. Der Grund steht mit deinem Namen an der Prüfung, im Verlauf und im Prüfprotokoll." />}
      <AnswerForm order={order} points={points} lot={lot} drafts={drafts} onChange={setDrafts} remoteOk
        pass={unit?.passes || 1} unit={piece == null ? 'der Auftrag' : undefined} />
      <SlideRail label={`${step.what} geprüft`} lock={lockText(alone && !reason.trim() ? ['Grund', ...missing] : missing)} busy={act.busy} failed={!!act.error}
        onDone={() => void act.run(async () => {
          await api.stepCheck(order, step.n, { piece, answers: answersOut(points, drafts, lot), reason: alone ? reason.trim() : null });
          onDone();
        })} />
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

export function isLot(data: Steps, piece: number | null): boolean {
  return data.pieces.find((x) => x.object_id === piece)?.trace === 'lot';
}

/** Die Prüfpunkte eines Schritts als Liste – die Frage, das Soll und nur, was vom Üblichen abweicht (jemand anderes
 *  prüft, «nicht gut» sperrt). Weglassen steht bei den Abweichungen (`order-deviations`). */
export function PointList({ step }: { step: OrderStep }) {
  if (!step.checks.length) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <span className="ix-micro">Prüfpunkte</span>
      {step.checks.map((p) => <PointRow key={p.j} p={p} />)}
    </div>
  );
}

function PointRow({ p }: { p: Point }) {
  const line = joined([p.ask, p.form === 'yesno' ? null : lookup(CHECK_WORDS.form, p.form), p.soll ? `Soll ${p.soll}` : null,
    p.by === 'other' ? 'prüft jemand anderes' : null, p.if_bad === 'block' ? 'sperrt, wenn nicht gut' : null]);
  return (
    <div style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 12.5 }}>
      <span style={{ color: p.dropped ? 'var(--fg-3)' : 'var(--fg-2)', textDecoration: p.dropped ? 'line-through' : undefined }}>{line}</span>
      {p.drop_waiting && <Quiet>Weglassen wartet auf Bestätigung</Quiet>}
    </div>
  );
}
