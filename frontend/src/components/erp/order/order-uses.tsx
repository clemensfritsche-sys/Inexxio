'use client';

import { useState } from 'react';
import { Check, Coins, PackageCheck, ScanLine, X } from 'lucide-react';
import { api } from '@/lib/api';
import { useAction, fieldOf } from '@/lib/use-action';
import { formatObjectId } from '@/lib/utils';
import { joined } from '@/lib/words';
import { needsMore, type UseDraft } from '@/lib/step-work';
import { useScan } from '@/components/scan/scan-provider';
import { Field } from '@/components/form/field';
import { TodoAt } from '@/components/erp/detail-frame';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { findPiece } from '@/components/erp/piece/piece-ui';
import { IdentText } from '@/components/erp/ident-text';
import type { OrderStep, OrderSteps as Steps, StepFact } from '@/types';

type Plan = OrderStep['uses'][number];
type Material = Steps['material'][number];
type Source = Plan['suggest'][number];

const num = (v: string | number | null | undefined) => (v == null ? '' : String(Number(v)));

/** ►► **Womit am Schritt** (R39): je Eintrag die Menge je Stück, für alle offenen zusammen die Zeile «gebraucht | frei | fehlt» und die ältesten Quellen. ◄◄ */
export function UsePlans({ step }: { step: OrderStep }) {
  if (!step.uses.length) return null;
  const each = step.units.some((u) => u.piece != null) ? 'je Stück ' : '';
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      <span className="ix-micro">Womit</span>
      {step.uses.map((u) => (
        <div key={u.j} style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 12.5 }}>
          <span>{u.asset ? u.name : `${each}${num(u.quantity)} ${u.unit} ${u.name}`}</span>
          <span style={{ color: u.missing ? 'var(--danger)' : 'var(--fg-3)' }}>{u.line}</span>
        </div>
      ))}
    </div>
  );
}

/** ►► **Die Quellen beim Erledigen**: je Eintrag scannen (Material immer) – ohne Scan mit dem einen Grund
 *  der Eingabe. Bei Nacharbeit steckt das Material schon darin: gefragt wird nur, was zusätzlich dazukam. ◄◄ */
export function UseInputs({ step, drafts, rework = false, onChange }: {
  step: OrderStep; rework?: boolean; drafts: Record<number, UseDraft>; onChange: (d: Record<number, UseDraft>) => void;
}) {
  if (!step.uses.length) return null;
  const set = (j: number, d: UseDraft) => onChange({ ...drafts, [j]: d });
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      {step.uses.map((u) => (
        <UseInput key={u.j} plan={u} rework={rework && !u.asset} draft={drafts[u.j] ?? { pieces: [], scanned: false }}
          onChange={(d) => set(u.j, d)} />
      ))}
    </div>
  );
}

function UseInput({ plan, draft, rework, onChange }: { plan: Plan; draft: UseDraft; rework: boolean; onChange: (d: UseDraft) => void }) {
  const scan = useScan();
  const label = plan.asset || rework ? plan.name : `${num(plan.quantity)} ${plan.unit} ${plan.name}`;
  const source = (s: Source) => joined([s.rest != null && !plan.asset ? `Rest ${num(s.rest)} ${plan.unit}` : null,
    s.lot ? `Los ${s.lot}` : null, s.where]);
  const add = (id: number, scanned: boolean) => onChange({
    ...draft,
    pieces: plan.asset ? [id] : draft.pieces.includes(id) ? draft.pieces : [...draft.pieces, id],
    scanned: plan.asset ? scanned : (draft.pieces.length ? draft.scanned : true) && scanned,
  });
  // Antippen, was der Server vorschlägt (die ältesten, R40) – solange noch etwas fehlt; reicht es, fragt nichts mehr.
  const more = needsMore(plan, draft, rework);
  const offers = plan.suggest.filter((s) => !draft.pieces.includes(s.object_id));
  const viaScan = () => scan({
    steps: [{
      label: plan.name, kind: 'object',
      candidates: plan.suggest.map((s) => ({ objectId: s.object_id, label: source(s) || plan.name })),
      suggest: (q) => findPiece(q).then((rows) => rows.map((r) => ({ objectId: r.object_id, label: r.name }))),
    }],
    onComplete: (ids, via) => { if (ids[0] != null) add(ids[0], via === 'scan'); },
  });
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      <strong style={{ fontWeight: 600, fontSize: 13 }}>{label}</strong>
      {rework && (
        <div style={{ maxWidth: 220 }}>
          <Field name={`extra-${plan.j}`} label={`Zusätzlich (${plan.unit})`} value={draft.quantity ?? ''} maxLength={20}
            onChange={(quantity) => onChange(quantity.trim() ? { ...draft, quantity } : { pieces: [], scanned: false })}
            info="Das Material vom ersten Mal ist schon verbaut. Nur angeben, was bei der Nacharbeit dazukam; sonst leer lassen." />
        </div>
      )}
      {draft.pieces.map((p) => {
        const s = plan.suggest.find((x) => x.object_id === p);
        return (
          <div key={p} style={{ display: 'flex', gap: 8, alignItems: 'center', fontSize: 12.5 }}>
            <ObjId value={p} />
            {s && <span style={{ color: 'var(--fg-3)' }}>{source(s)}</span>}
            <ActionButton icon={X} label="Weg" onClick={() => onChange({ ...draft, pieces: draft.pieces.filter((x) => x !== p) })} />
          </div>
        );
      })}
      {more && offers.map((s) => (
        <button key={s.object_id} type="button" className="erp-choice-tile erp-source" onClick={() => add(s.object_id, false)}
          data-tip={plan.asset ? undefined : 'Nehmen ohne Scan – dann braucht es den Grund.'}>
          <span className="ix-tnum"><IdentText text={formatObjectId(s.object_id)} /></span>
          <span style={{ color: 'var(--fg-3)' }}>{source(s)}</span>
        </button>
      ))}
      {more && !offers.length && !draft.pieces.length && (
        <Quiet><IdentText text={joined(['Keines frei', plan.absent])} /> {plan.article > 0 && <ObjId value={plan.article} />}</Quiet>)}
      {(more || plan.asset) && (
        <Steady>
          <ActionButton icon={ScanLine} worded onClick={viaScan}
            label={!draft.pieces.length ? `${plan.name} scannen` : plan.asset ? 'Anderes Stück scannen' : 'Weiteres Stück scannen'} />
        </Steady>
      )}
    </div>
  );
}

/** Im Protokoll: was ein «erledigt» genommen oder belegt hat. */
export function FactUses({ f }: { f: StepFact }) {
  if (!f.uses.length) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 2, paddingLeft: 12 }}>
      {f.uses.map((u) => (
        <span key={u.id} style={{ fontSize: 12, color: 'var(--fg-3)' }}>
          <IdentText text={joined([u.quantity != null ? `${num(u.quantity)} ${u.unit} ${u.name}` : `belegt: ${u.name}`,
            formatObjectId(u.piece), u.scanned ? 'gescannt' : u.reason ? `ohne Scan: ${u.reason}` : 'ohne Scan'])} />
        </span>
      ))}
    </div>
  );
}

/**
 * ►►► **Material, das den Eigentümer wechselt** (R16): unser Material im Stück des Kunden – «Verrechnen» oder «Im Preis
 * enthalten»; Material des Kunden in unserem Stück – «Anrechnen» oder «Beigestellt». Eine Position entsteht nur mit dem
 * Klick. ◄◄◄
 */
export function MaterialBlock({ order, data, n }: { order: number; data: Steps; n: number }) {
  const act = useAction('Nicht gespeichert.');
  const rows = data.material.filter((m) => m.step === n);
  if (!rows.length) return null;
  const open = rows.filter((m) => !m.decision && m.may_decide && m.way === 'to_customer');
  // Dorthin springt die Aufgabe: an den ersten Schritt, an dem noch etwas zu entscheiden ist.
  const first = data.steps.find((s) => data.material.some((m) => m.step === s.n && !m.decision))?.n === n;
  return (
    <div data-todo={first ? 'material' : undefined} style={{ display: 'flex', flexDirection: 'column', gap: 8, borderTop: '1px solid var(--border-2)', paddingTop: 12 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
        <span className="ix-micro" data-tip="Entnahmen, bei denen Material den Eigentümer wechselt.">Material</span>
        {first && <TodoAt part="material" objectId={order} />}
      </div>
      {rows.map((m) => <MaterialRow key={m.id} order={order} m={m} place={data.steps.find((s) => s.n === n)?.place} />)}
      {open.length > 1 && (
        <Steady>
          <ActionButton icon={PackageCheck} label="Alle im Preis enthalten" disabled={act.busy}
            onClick={() => void act.run(() => api.usesIncluded(order, open.map((m) => m.id)))} />
        </Steady>
      )}
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

function MaterialRow({ order, m, place }: { order: number; m: Material; place?: number }) {
  const [billing, setBilling] = useState(false);
  const act = useAction('Nicht gespeichert.');
  const toCustomer = m.way === 'to_customer';
  const what = joined([`${num(m.quantity)} ${m.unit} ${m.name}`, `aus ${formatObjectId(m.source)}`,
    m.carrier != null ? `in ${formatObjectId(m.carrier)}` : 'am Auftrag', `Schritt ${place}`]);
  const decided = m.decision === 'bill' ? (m.line ?? (toCustomer ? 'verrechnet' : 'angerechnet'))
    : m.decision === 'included' ? (toCustomer ? 'im Preis enthalten' : 'beigestellt') : null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 12.5 }}>
        <span><IdentText text={what} /></span>
        {decided ? <span style={{ color: 'var(--fg-3)' }}>{decided}</span> : m.may_decide && <>
          <ActionButton icon={Coins} label={toCustomer ? 'Verrechnen' : 'Anrechnen'} onClick={() => setBilling(!billing)} />
          <ActionButton icon={PackageCheck} label={toCustomer ? 'Im Preis enthalten' : 'Beigestellt'} disabled={act.busy}
            onClick={() => void act.run(() => api.usesIncluded(order, [m.id]))} />
        </>}
      </div>
      {billing && !decided && <UseBillForm order={order} m={m} onDone={() => setBilling(false)} />}
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

/** Die Position zur Entnahme – vorbelegt mit Name, Menge, Einheit und dem Einstand je Einheit (R72). */
function UseBillForm({ order, m, onDone }: { order: number; m: Material; onDone: () => void }) {
  const toCustomer = m.way === 'to_customer';
  const each = m.value != null && Number(m.quantity) > 0 ? (Number(m.value) / Number(m.quantity)).toFixed(2) : '';
  const [text, setText] = useState(m.name);
  const [quantity, setQuantity] = useState(num(m.quantity));
  const [price, setPrice] = useState(each ? (toCustomer ? each : `-${each}`) : '');
  const [field, setField] = useState<string | null>(null);
  const act = useAction(toCustomer ? 'Nicht verrechnet.' : 'Nicht angerechnet.');
  const fieldError = (f: string) => (field === f ? act.error : null);
  return (
    <div className="erp-box">
      <Field name="text" label="Bezeichnung" value={text} onChange={setText} maxLength={500} required error={fieldError('text')} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'flex-end' }}>
        <div style={{ width: 120 }}>
          <Field name="quantity" label={`Menge (${m.unit})`} value={quantity} onChange={setQuantity} maxLength={20}
            error={fieldError('quantity')} />
        </div>
        <div style={{ width: 160 }}>
          <Field name="price" label="Preis je Einheit" value={price} onChange={setPrice} maxLength={20} required
            info={toCustomer ? 'Netto in CHF, über 0. Vorbelegt mit dem Einstand.' : 'Netto in CHF, mit Minus – das Material des Kunden wird angerechnet.'}
            error={fieldError('price')} />
        </div>
      </div>
      <Steady>
        <ActionButton icon={Check} label={toCustomer ? 'Verrechnen' : 'Anrechnen'} tone="primary" height={ACT_H.main}
          disabled={act.busy || !text.trim() || !price.trim()}
          onClick={() => void act.run(async () => {
            setField(null);
            await api.useBill(order, m.id, { text: text.trim(), quantity: quantity.trim(), unit: m.unit, price: price.trim() });
            onDone();
          }, (e) => setField(fieldOf(e)))} />
      </Steady>
      {act.error && !field && <ErrorText msg={act.error} />}
    </div>
  );
}
