'use client';

import { useState } from 'react';
import { Check, GitBranch, ListX, Plus, Receipt, ShieldCheck, Undo2, X } from 'lucide-react';
import { api } from '@/lib/api';
import { useAction, fieldOf } from '@/lib/use-action';
import { CHECK_WORDS, MONEY_UNITS, lookup, type MoneyUnit } from '@/lib/vocab';
import { joined } from '@/lib/words';
import { formatWhen } from '@/lib/when';
import { formatObjectId } from '@/lib/utils';
import { Field } from '@/components/form/field';
import { Label, Segmented } from '@/components/erp/controls';
import { TodoAt } from '@/components/erp/detail-frame';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { GateLock } from '@/components/erp/gate-lock';
import { SearchSelect } from '@/components/erp/search-select';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { IdentText } from '@/components/erp/ident-text';
import type { OrderSteps as Steps } from '@/types';

type Deviation = Steps['deviations'][number];
type Answer = Steps['answers'][number];

/**
 * ►►► **Abweichungen** (R34, R37, R38; T8): vor der Prüfung gemacht, Prüfpunkt weggelassen, «nicht nötig» mit
 * Prüfpunkten, anders gemacht – je mit Grund, wer, wann; «Bestätigen» als zweite Person (nie, wer sie verlangte),
 * «Verrechnen?» bei «anders gemacht» mit Geld. «Anders gemacht» und «Prüfpunkt weglassen» verlangt man hier; ein
 * verlangtes Weglassen lässt sich zurückziehen bzw. ablehnen, solange es niemand bestätigt hat. ◄◄◄
 */
export function Deviations({ order, data, n, here = () => true, fixed }: {
  order: number; data: Steps;
  /** Der Schritt, an dessen Punkt der Linie sie stehen – dann nur seine Prüfpunkte. */
  n?: number;
  /** Welche Abweichungen hier stehen (`lib/order-line.placeOf`). */
  here?: (d: Deviation) => boolean;
  /** Nur zeigen, was hier steht – festgehalten wird am Schritt. */
  fixed?: boolean;
}) {
  const [adding, setAdding] = useState<'other' | 'drop' | null>(null);
  const shown = data.deviations.filter((d) => !d.void && more(d) && here(d));
  const points = droppable(data).filter((p) => n == null || p.n === n);
  const add = (kind: 'other' | 'drop', label: string) => (
    <button type="button" className="erp-linkbtn" aria-expanded={adding === kind} onClick={() => setAdding(adding === kind ? null : kind)}>
      {adding === kind ? <X size={12} aria-hidden /> : <Plus size={12} aria-hidden />} {adding === kind ? 'schliessen' : label}
    </button>
  );
  // Am fertigen Auftrag gibt es nichts mehr festzuhalten: ohne Abweichung steht nichts da.
  if (!shown.length && (data.finished || fixed)) return null;
  return (
    <div data-todo={shown.some(waits) ? 'abweichungen' : undefined} style={{ display: 'flex', flexDirection: 'column', gap: 8, borderTop: '1px solid var(--border-2)', paddingTop: 12 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
        {shown.length > 0 && <span className="ix-micro" data-tip="Was anders lief als in der Vorlage – nachvollziehbar mit Grund.">Abweichungen</span>}
        {shown.some(waits) && <TodoAt part="abweichungen" objectId={order} />}
        {!data.finished && !fixed && add('other', 'Anders gemacht')}
        {!data.finished && !fixed && points.length > 0 && add('drop', 'Prüfpunkt weglassen')}
      </div>
      {adding === 'other' && <OtherForm order={order} data={data} at={n} onDone={() => setAdding(null)} />}
      {adding === 'drop' && <DropForm order={order} points={points} onDone={() => setAdding(null)} />}
      {shown.map((d) => <DeviationRow key={d.id} order={order} d={d} data={data} />)}
    </div>
  );
}

/** An dieser Abweichung ist noch etwas zu entscheiden – dorthin springt die Aufgabe. */
const waits = (d: Deviation) => (!!d.needs_confirm && !d.confirmed_by) || !!d.may_bill;

/** Mehr, als schon neben der Linie steht (was, Grund, Name): etwas zu tun, bestätigt, zurückgenommen, verrechnet. */
const more = (d: Deviation) => waits(d) || !!(d.may_withdraw || d.confirmed_by || d.withdrawn_by || d.billed || d.money);

/** Die Prüfpunkte, deren Weglassen sich noch verlangen lässt – weder weggefallen noch schon verlangt. */
function droppable(data: Steps) {
  return data.steps.flatMap((s) => s.checks.filter((p) => !p.dropped && !p.drop_waiting)
    .map((p) => ({ n: s.n, j: p.j, label: joined([`${s.place}. ${s.what}`, p.ask]) })));
}

/** **Einen Prüfpunkt weglassen** (R37, T8) – welcher, warum; er fällt erst weg, wenn eine zweite Person es bestätigt. */
function DropForm({ order, points, onDone }: { order: number; points: ReturnType<typeof droppable>; onDone: () => void }) {
  const [which, setWhich] = useState(points.length === 1 ? '0' : '');
  const [reason, setReason] = useState('');
  const act = useAction('Nicht weggelassen.');
  const p = which === '' ? undefined : points[Number(which)];
  return (
    <div className="erp-box">
      {points.length <= 7 ? (
        <div role="group" aria-label="Welcher Prüfpunkt?" style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          <Label missing={!p}>Welcher Prüfpunkt?</Label>
          {points.map((x, i) => (
            <button key={x.label + i} type="button" aria-pressed={which === String(i)} className="erp-choice-tile erp-source"
              onClick={() => setWhich(String(i))}>{x.label}</button>
          ))}
        </div>
      ) : (
        <SearchSelect label="Welcher Prüfpunkt?" value={which} onChange={setWhich} required placeholder="Prüfpunkt suchen"
          options={points.map((x, i) => ({ value: String(i), label: x.label }))} />
      )}
      <Field name="reason" label="Warum weglassen?" value={reason} onChange={setReason} maxLength={2000} rows={2} required />
      <Quiet>Bis eine zweite Person es bestätigt, gilt der Prüfpunkt weiter.</Quiet>
      <Steady>
        <ActionButton icon={ListX} label="Weglassen verlangen" tone="primary" height={ACT_H.main} disabled={act.busy || !p || !reason.trim()}
          onClick={() => void act.run(async () => {
            if (p) await api.dropCheck(order, p.n, { point: p.j, reason: reason.trim() });
            onDone();
          })} />
      </Steady>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

/** **Das Weglassen zurücknehmen** – mit Grund: wer es verlangte, zieht es zurück; wer bestätigen dürfte, lehnt es ab. */
function WithdrawForm({ order, d, word, onDone }: { order: number; d: Deviation; word: string; onDone: () => void }) {
  const [reason, setReason] = useState('');
  const act = useAction('Nicht gespeichert.');
  return (
    <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
      <div style={{ flex: '1 1 260px', minWidth: 0 }}>
        <Field name="reason" label="Warum bleibt der Prüfpunkt?" value={reason} onChange={setReason} maxLength={2000} required />
      </div>
      <Steady>
        <ActionButton icon={Undo2} label={word} tone="primary" height={ACT_H.main} disabled={act.busy || !reason.trim()}
          onClick={() => void act.run(async () => { await api.withdrawDeviation(order, d.id, reason.trim()); onDone(); })} />
      </Steady>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

function DeviationRow({ order, d, data }: { order: number; d: Deviation; data: Steps }) {
  const [billing, setBilling] = useState(false);
  const [back, setBack] = useState(false);
  // Wer bestätigen kann, hat es nicht selbst verlangt: er lehnt ab.
  const backWord = d.may_confirm ? 'Ablehnen' : 'Zurückziehen';
  const act = useAction('Nicht bestätigt.');
  const step = d.step != null ? data.steps.find((s) => s.n === d.step) : null;
  const point = step && d.point != null ? step.checks.find((p) => p.j === d.point) : null;
  const w = formatWhen(d.at);
  const line = joined([d.unchecked ? 'hinaus mit Grund' : lookup(CHECK_WORDS.deviation, d.kind) ?? d.kind, step ? `${step.place}. ${step.what}` : null,
    point ? point.ask : null, d.piece != null ? formatObjectId(d.piece) : null, d.money ? 'mit Geld' : null, d.by]);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 12.5 }}>
        <span style={{ color: d.withdrawn_by ? 'var(--fg-3)' : 'var(--fg-2)', textDecoration: d.withdrawn_by ? 'line-through' : undefined }}><IdentText text={line} /></span>
        <span style={{ color: 'var(--fg-3)', fontSize: 11.5 }} data-tip={w.title}>{w.text}</span>
        {d.may_confirm && (
          <ActionButton icon={ShieldCheck} label="Bestätigen" worded disabled={act.busy}
            onClick={() => void act.run(() => api.confirmDeviation(order, d.id))} />
        )}
        {d.may_withdraw && <ActionButton icon={back ? X : Undo2} label={back ? 'Schliessen' : backWord} worded onClick={() => setBack(!back)} />}
        {d.may_bill && <ActionButton icon={billing ? X : Receipt} label={billing ? 'Schliessen' : 'Verrechnen?'} worded onClick={() => setBilling(!billing)} />}
      </div>
      {d.reason && <Quiet>Grund: {d.reason}</Quiet>}
      {back && d.may_withdraw && <WithdrawForm order={order} d={d} word={backWord} onDone={() => setBack(false)} />}
      {d.withdrawn_by && <Quiet>Zurückgenommen von {d.withdrawn_by}{d.withdrawn_reason ? ` – ${d.withdrawn_reason}` : ''}</Quiet>}
      {d.confirmed_by && <Quiet>Bestätigt von {d.confirmed_by}</Quiet>}
      {d.needs_confirm && !d.confirmed_by && !d.may_confirm && d.confirm_problem && <GateLock sentence={d.confirm_problem} />}
      {d.billed && <Quiet>{d.billed}</Quiet>}
      {d.unbilled && <Quiet>{d.unbilled}</Quiet>}
      {billing && <BillForm order={order} d={d} onDone={() => setBilling(false)} />}
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

/** «Kostet es den Kunden etwas?» – Pflichtwahl ohne Vorbelegung (R38, R86). */
export function MoneyAsk({ value, onChange }: { value: boolean | null; onChange: (v: boolean) => void }) {
  return (
    <div>
      <Label missing={value === null}>Kostet es den Kunden etwas?</Label>
      <div style={{ display: 'flex', gap: 6 }}>
        {([true, false] as const).map((v) => (
          <button key={String(v)} type="button" aria-pressed={value === v} className="erp-seg" onClick={() => onChange(v)}
            data-tip={v ? 'Dann fragt das Büro «Verrechnen?» – mit Preis oder als Kulanz.' : undefined}>
            {v ? 'Ja, mit Geld' : 'Nein'}
          </button>
        ))}
      </div>
    </div>
  );
}

/** **Anders gemacht** (R38): an welchem Schritt (freiwillig), warum, mit Geld oder ohne – Pflichtwahl ohne Vorbelegung. */
function OtherForm({ order, data, at, onDone }: { order: number; data: Steps; at?: number; onDone: () => void }) {
  const [step, setStep] = useState<string>(at == null ? '' : String(at));
  const [reason, setReason] = useState('');
  const [money, setMoney] = useState<boolean | null>(null);
  const act = useAction('Nicht gespeichert.');
  const options = [{ value: '', label: 'Ganzer Auftrag' }, ...data.steps.map((s) => ({ value: String(s.n), label: `${s.place}. ${s.what}` }))];
  return (
    <div className="erp-box">
      {data.steps.length <= 6
        ? <div><Label>Woran?</Label><Segmented value={step} onChange={setStep} options={options} /></div>
        : null}
      <Field name="reason" label="Was lief anders und warum?" value={reason} onChange={setReason} maxLength={2000} rows={2} required />
      <MoneyAsk value={money} onChange={setMoney} />
      <Steady>
        <ActionButton icon={GitBranch} label="Festhalten" tone="primary" height={ACT_H.main}
          disabled={act.busy || !reason.trim() || money === null}
          onClick={() => void act.run(async () => {
            await api.addDeviation(order, { step: step ? Number(step) : null, reason: reason.trim(), money: money === true });
            onDone();
          })} />
      </Steady>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

/** **Verrechnen?** (R38) – eine Position am Auftrag: Preis, oder 0 als Kulanz. */
function BillForm({ order, d, onDone }: { order: number; d: Deviation; onDone: () => void }) {
  const [text, setText] = useState(d.reason ?? '');
  const [quantity, setQuantity] = useState('1');
  const [unit, setUnit] = useState<MoneyUnit>('h');
  const [price, setPrice] = useState('');
  const [kind, setKind] = useState<'work' | 'goods'>('work');
  const act = useAction('Nicht verrechnet.');
  const [field, setField] = useState<string | null>(null);
  const fieldError = (f: string) => (field === f ? act.error : null);
  return (
    <div className="erp-box">
      <Segmented value={kind} onChange={(v) => setKind(v as 'work' | 'goods')}
        options={[{ value: 'work', label: 'Arbeit' }, { value: 'goods', label: 'Ware' }]} />
      <Field name="text" label="Bezeichnung" value={text} onChange={setText} maxLength={500} required error={fieldError('text')} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'flex-end' }}>
        <div style={{ width: 100 }}>
          <Field name="quantity" label="Menge" value={quantity} onChange={setQuantity} maxLength={20} error={fieldError('quantity')} />
        </div>
        <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
          {(Object.keys(MONEY_UNITS) as MoneyUnit[]).map((u) => (
            <button key={u} type="button" aria-pressed={unit === u} className="erp-seg"
              data-tip={MONEY_UNITS[u].word} onClick={() => setUnit(u)}>{u}</button>
          ))}
        </div>
        <div style={{ width: 140 }}>
          <Field name="price" label="Preis je Einheit" value={price} onChange={setPrice} maxLength={20} required
            info="Netto. 0 heisst Kulanz – die Position steht mit Preis 0 und Grund Kulanz." error={fieldError('price')} />
        </div>
      </div>
      <Steady>
        <ActionButton icon={Check} label={price.trim() === '0' ? 'Als Kulanz festhalten' : 'Verrechnen'} tone="primary"
          height={ACT_H.main} disabled={act.busy || !text.trim() || !price.trim()}
          onClick={() => void act.run(async () => {
            setField(null);
            await api.billDeviation(order, d.id, { text: text.trim(), quantity: quantity.trim(), unit, price: price.trim(), kind });
            onDone();
          }, (e) => setField(fieldOf(e)))} />
      </Steady>
      {act.error && !field && <ErrorText msg={act.error} />}
    </div>
  );
}

/** ►► **Eine neuere Fassung der Vorlage** (R24): übernehmen (nur, solange am Auftrag nichts erledigt ist) oder die
 *  bisherige behalten mit Grund. ◄◄ */
export function VersionProposal({ order, data }: { order: number; data: Steps }) {
  const [keeping, setKeeping] = useState(false);
  const [reason, setReason] = useState('');
  const act = useAction('Nicht entschieden.');
  const p = data.proposal;
  if (!p) return null;
  return (
    <div className="erp-box" data-todo="fassung">
      <span style={{ fontSize: 13, display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: '4px 10px' }}>
        <span><strong>Neue Fassung <IdentText text={p.version_nr} /></strong>{` ${p.name}`}</span><TodoAt part="fassung" objectId={order} />{data.version_nr && <span>Dieser Auftrag läuft nach <IdentText text={`${data.version_nr}.`} /></span>}
      </span>
      <Quiet>Grund: {p.reason}{p.checks_changed ? ' | die Prüfungen sind anders' : ''}</Quiet>
      {p.documents_only && <Quiet>Nur die Unterlagen sind anders. Was erledigt ist, bleibt erledigt, und abschliessen geht auch ohne Entscheid.</Quiet>}
      <Steady>
        {p.may_adopt && (
          <ActionButton icon={Check} label="Übernehmen" tone="primary" height={ACT_H.main} disabled={act.busy}
            onClick={() => void act.run(() => api.decideVersion(order, { adopt: true }))} />
        )}
        <ActionButton icon={keeping ? X : GitBranch} label={keeping ? 'Schliessen' : 'Bisherige behalten'} worded height={ACT_H.main} disabled={act.busy}
          onClick={() => setKeeping(!keeping)} />
      </Steady>
      {!p.may_adopt && p.adopt_problem && <GateLock sentence={p.adopt_problem} />}
      {keeping && (
        <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <div style={{ flex: '1 1 260px', minWidth: 0 }}>
            <Field name="reason" label="Warum die bisherige?" value={reason} onChange={setReason} maxLength={2000} required />
          </div>
          <Steady>
            <ActionButton icon={Check} label="Behalten" tone="primary" height={ACT_H.main} disabled={act.busy || !reason.trim()}
              onClick={() => void act.run(() => api.decideVersion(order, { adopt: false, reason: reason.trim() }))} />
          </Steady>
        </div>
      )}
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

/** Die Antworten an einem «erledigt» im Protokoll – Wert, Soll, gut oder nicht, wer; «Berichtigen» mit Grund. */
export function AnswerLines({ order, answers, onCorrect }: {
  order: number; answers: Answer[]; onCorrect: (a: Answer, close: () => void) => React.ReactNode;
}) {
  if (!answers.length) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 2, paddingLeft: 12 }}>
      {answers.map((a) => <AnswerLine key={a.id} order={order} a={a} onCorrect={onCorrect} />)}
    </div>
  );
}

function shownValues(a: Answer): string | null {
  if (a.form === 'photo') return a.document != null ? `Foto ${formatObjectId(a.document)}` : null;
  if (!a.values.length) return null;
  return a.values.map((v) => (v === true ? 'Ja' : v === false ? 'Nein' : String(v))).join(', ');
}

function AnswerLine({ a, onCorrect }: { order: number; a: Answer; onCorrect: (a: Answer, close: () => void) => React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const verdict = a.good === true ? 'gut' : a.good === false ? 'nicht gut' : null;
  const line = joined([a.ask, shownValues(a), a.soll ? `Soll ${a.soll}` : null, verdict, a.remote ? 'am Foto' : null,
    a.tool != null ? `Prüfmittel ${formatObjectId(a.tool)}` : null, a.alone ? 'allein geprüft' : a.second ? 'zweite Person' : null, a.by]);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 12 }}>
        <span style={{ color: a.replaced ? 'var(--fg-3)' : a.good === false ? 'var(--danger)' : 'var(--fg-2)',
          textDecoration: a.replaced ? 'line-through' : undefined }}><IdentText text={line} /></span>
        {a.may_correct && <button type="button" className="erp-linkbtn" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'schliessen' : 'berichtigen'}</button>}
      </div>
      {a.reason && <Quiet>{a.corrects != null ? 'Berichtigt' : 'Grund'}: {a.reason}</Quiet>}
      {open && a.may_correct && onCorrect(a, () => setOpen(false))}
    </div>
  );
}
