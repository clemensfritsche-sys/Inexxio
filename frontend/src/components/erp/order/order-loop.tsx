'use client';

import { useState } from 'react';
import type { ReactNode } from 'react';
import type { LucideIcon } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Ban, CalendarX2, Check, Plus, Repeat, SkipForward, X } from 'lucide-react';
import { useTodoAt } from '@/lib/todo';
import { api, ApiError } from '@/lib/api';
import { qk } from '@/lib/queries';
import { jumpToPart } from '@/lib/jump';
import { useAction } from '@/lib/use-action';
import { LOOP_WORDS } from '@/lib/vocab';
import { joined } from '@/lib/words';
import { day, daySpan, NOTHING } from '@/lib/when';
import { Label, Segmented } from '@/components/erp/controls';
import { Card, ReadField, TodoChip } from '@/components/erp/detail-frame';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { ActionButton, ACT_H } from '@/components/erp/ui/action';
import { DayField, Field } from '@/components/form/field';
import type { Loop, Order } from '@/types';
import { openMoneyForm } from './order-form';
import { ORDER_MONEY_PART, useOrderMoney } from './order-money';

type Every = keyof typeof LOOP_WORDS.every;
const ROW_WORD: Record<string, string> = {
  open: 'offen', done: 'erledigt', billed: 'verrechnet', cancelled: 'storniert', skipped: 'ausgelassen',
};
const COLUMN = { display: 'flex', flexDirection: 'column', gap: 12 } as const;
/** So viele Termine stehen da; der Rest auf Klick. */
const SHOWN = 6;

/**
 * ►►► **Wiederholen** (E15, R74–R76) – Lieferabo, Wartung und eigene Arbeit wie die Reinigung; mit einer Position «Vermietung» ist der Auftrag der
 * Mietvertrag. An jedem Auftrag der Kette derselbe Abschnitt: Takt, wann der nächste entsteht und warum, die Termine,
 * kündigen. Was sich nicht wiederholen lässt, sagt der Satz des Servers. ◄◄◄
 */
export function OrderLoop({ order }: { order: Order }) {
  const id = order.object_id;
  const q = useQuery({
    queryKey: qk.orderLoop(id), queryFn: ({ signal }) => api.orderLoop(id, { signal }), meta: { what: 'Wiederholung' },
  });
  const [open, setOpen] = useState(false);
  const d = q.data;
  const todo = useTodoAt('wiederholung', d?.root ?? id);
  if (!d) return null;
  const title = d.rent ? 'Miete' : 'Wiederholen';
  return (
    <Card title={title} icon={Repeat} jump anchor="wiederholung" extra={<TodoChip items={todo} />} fold={{ line: loopText(d), parts: ['wiederholung'] }} info={d.rent
      ? 'Der Auftrag ist der Mietvertrag. Je Zeitraum entsteht am ersten Tag ein eigener Auftrag, der nur die Rechnung trägt.'
      : 'Aus diesem Auftrag entsteht vor jedem Termin ein neuer, mit denselben Positionen und Bedingungen – auch wenn der vorige noch offen ist.'}>
      {d.root != null ? <Running order={id} d={d} />
        : !d.may_start ? <Quiet>{d.why}</Quiet>
          : open ? <Start order={id} rent={d.rent} onDone={() => setOpen(false)} />
            : (
              <Bar>
                <Worded icon={Repeat} label={d.rent ? 'Miete beginnen' : 'Auftrag wiederholen'} onClick={() => setOpen(true)} />
              </Bar>
            )}
    </Card>
  );
}

/** Der Stand in einer Zeile: der Takt, sonst ob es geht. */
function loopText(d: Loop): string {
  if (d.root == null) return d.rent ? 'Noch nicht begonnen' : 'Einmaliger Auftrag';
  return joined([d.every ? LOOP_WORDS.every[d.every as Every] : null, d.until ? `bis ${day(d.until)}` : null]);
}

/** Die Handlungen nebeneinander; am Handy brechen sie um. */
function Bar({ children }: { children: ReactNode }) {
  return <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>{children}</div>;
}

/** Ein Knopf mit Wort: «Auslassen» und «Kündigen» sind selten – ein Symbol allein liesse raten. */
function Worded({ icon: Icon, label, main, disabled, onClick }: {
  icon: LucideIcon; label: string; main?: boolean; disabled?: boolean; onClick: () => void;
}) {
  return (
    <button type="button" className={`erp-actbtn erp-actbtn-worded erp-actbtn-${main ? 'primary' : 'neutral'}`}
      style={{ height: ACT_H.main }} disabled={disabled} onClick={onClick}>
      <Icon size={13} aria-hidden />{label}
    </button>
  );
}

/** Eine Handlung an der Kette: die Antwort ist der neue Stand, die Abweisung steht an ihrem Feld. */
function useLoopAct(order: number, fallback: string) {
  const qc = useQueryClient();
  const act = useAction(fallback);
  const [at, setAt] = useState<Record<string, string>>({});
  const go = async (fn: () => Promise<Loop>): Promise<boolean> => {
    setAt({});
    const res = await act.run(fn, (e) => {
      if (e instanceof ApiError && e.field) { setAt({ [e.field]: e.message, ...(e.fields ?? {}) }); act.setError(null); }
    });
    if (res) qc.setQueryData(qk.orderLoop(order), res);
    return Boolean(res);
  };
  return { ...act, at, go };
}

/** Der Takt, der erste Termin, das Ende – mehr fragt es nicht. */
function Start({ order, rent, onDone }: { order: number; rent: boolean; onDone: () => void }) {
  const act = useLoopAct(order, 'Nicht begonnen.');
  const [every, setEvery] = useState<Every | ''>(rent ? 'month' : '');
  const [first, setFirst] = useState('');
  const [until, setUntil] = useState('');
  const save = async () => {
    if (await act.go(() => api.startLoop(order, { every, first_on: first, until: until || null }))) onDone();
  };
  return (
    <div style={COLUMN}>
      <div>
        <Label missing={!every}>Wie oft</Label>
        <Segmented value={every} onChange={(v) => setEvery(v as Every)}
          options={(Object.keys(LOOP_WORDS.every) as Every[]).map((k) => ({ value: k, label: LOOP_WORDS.every[k] }))} />
        {act.at.every && <ErrorText msg={act.at.every} />}
      </div>
      <div className="kt-grid2">
        <DayField name="first_on" label={rent ? 'Miete ab' : 'Erster Termin am'} value={first} onChange={setFirst} required
          error={act.at.first_on} info="Diesen Termin deckt dieser Auftrag selbst ab. Von ihm aus zählen alle weiteren." />
        <DayField name="until" label="Bis" value={until} onChange={setUntil} error={act.at.until}
          info={rent ? 'Leer = bis zur Kündigung. Sonst der letzte Tag eines Zeitraums.' : 'Leer = bis zur Kündigung.'} />
      </div>
      <Bar>
        <ActionButton icon={Check} label={rent ? 'Miete beginnen' : 'Wiederholen'} tone="primary" height={ACT_H.main}
          disabled={act.busy || !every || !first} onClick={() => void save()} />
        <Worded icon={X} label="Schliessen" onClick={onDone} />
      </Bar>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

type Ask = 'end' | 'skip' | 'keep' | null;

function Running({ order, d }: { order: number; d: Loop }) {
  const act = useLoopAct(order, 'Nicht angelegt.');
  const [ask, setAsk] = useState<Ask>(null);
  const own = d.root === order;
  const money = useOrderMoney(order);
  // Diesen Termin absagen: sein Auftrag ist schon da, also Storno – das Formular steht beim Geld.
  const cancel = money?.may_cancel && d.rows?.some((r) => r.order === order && r.state === 'open');
  return (
    <div style={COLUMN}>
      <div className="kt-grid2">
        <ReadField label="Wie oft" value={joined([d.every ? LOOP_WORDS.every[d.every as Every] : null,
          d.first_on ? `ab ${day(d.first_on)}` : null])} />
        <ReadField label="Bis" value={d.until ? day(d.until) : 'zur Kündigung'} autoHint={d.reason ?? undefined} />
        {!own && d.root != null && <ReadField label={d.rent ? 'Mietvertrag' : 'Erster Auftrag'} value={<ObjId value={d.root} />} />}
        {d.rent && (
          <ReadField label="Beim Mieter" value={d.devices?.length
            ? d.devices.map((x) => <span key={x.piece.object_id} style={{ display: 'block' }}><ObjId value={x.piece.object_id} /> {joined([x.piece.name, `seit ${day(x.since)}`])}</span>)
            : NOTHING}
            autoHint="Tauschen: das Ersatzgerät geht mit einem eigenen Auftrag hinaus, der zu diesem Mietvertrag gehört («Gehört zu»)." />
        )}
      </div>
      <Notices d={d} />
      {!ask && (
        <Bar>
          {d.next && (!d.rent || d.next.missed) && (
            <Worded icon={Plus} label={d.next.missed && !d.rent ? 'Nachholen' : 'Jetzt anlegen'} main={d.next.missed}
              disabled={act.busy} onClick={() => void act.go(() => api.nextLoop(order))} />
          )}
          {d.next && !d.rent && <Worded icon={SkipForward} label={`${day(d.next.on)} auslassen`} onClick={() => setAsk('skip')} />}
          {cancel && <Worded icon={Ban} label="Diesen Auftrag stornieren"
            onClick={() => { jumpToPart(ORDER_MONEY_PART); openMoneyForm('cancel'); }} />}
          {d.stop != null && <Worded icon={Check} label={d.rent ? 'Gerät bleibt' : 'Weiter liefern'} onClick={() => setAsk('keep')} />}
          {!d.ended && (d.rent ? Boolean(d.ends?.length) : d.next != null) && <Worded icon={CalendarX2}
            label={d.until && !d.rent ? 'Früher kündigen' : 'Kündigen'} onClick={() => setAsk('end')} />}
        </Bar>
      )}
      {ask && <Reason order={order} d={d} ask={ask} onDone={() => setAsk(null)} />}
      {act.error && <ErrorText msg={act.error} />}
      <Rows d={d} order={order} />
    </div>
  );
}

/** Was jetzt gilt und was ein Mensch entscheiden muss – je ein Satz. */
function Notices({ d }: { d: Loop }) {
  const loud: string[] = [];
  if (d.stop != null) loud.push(d.rent ? `${d.stop}. Mahnung – Gerät zurückholen?` : `${d.stop}. Mahnung – weiter liefern?`);
  if (d.missed > 1) loud.push(`${d.missed} Termine sind verpasst.`);
  if (d.return_due && d.until) loud.push(`Die Miete endet am ${day(d.until)} – Rückgabe vereinbaren. Zurück ist das Gerät mit «Umlagern» am Stück.`);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 13 }}>
      {loud.map((s) => <span key={s} style={{ color: 'var(--warning)' }}>{s}</span>)}
      {d.next && <span style={{ color: d.next.missed || d.next.waiting ? 'var(--warning)' : 'var(--fg-2)' }}>{d.next.sentence}</span>}
      {d.next && Boolean(d.later?.length) && <Quiet>Danach {(d.later ?? []).map((x) => day(x)).join(', ')}{d.until ? '' : ' …'}</Quiet>}
      {!d.next && <Quiet>{d.ended ? 'Beendet.' : 'Kein weiterer Termin.'}</Quiet>}
    </div>
  );
}

/** «Kündigen zum», «Auslassen», «Weiter» – immer mit Grund. */
function Reason({ order, d, ask, onDone }: { order: number; d: Loop; ask: Exclude<Ask, null>; onDone: () => void }) {
  const act = useLoopAct(order, 'Nicht gespeichert.');
  const [reason, setReason] = useState('');
  const [on, setOn] = useState('');
  // Der Termin, der beim Öffnen da stand – kam inzwischen jemand zuvor, weist der Server ab, statt den nächsten zu treffen.
  const [skipped] = useState(d.next?.on ?? '');
  const word = ask === 'end' ? 'Kündigen' : ask === 'skip' ? 'Auslassen' : d.rent ? 'Gerät bleibt' : 'Weiter liefern';
  const save = async () => {
    const text = reason.trim();
    if (await act.go(() => (ask === 'end' ? api.endLoop(order, on, text)
      : ask === 'skip' ? api.skipLoop(order, skipped, text) : api.keepLoop(order, text)))) onDone();
  };
  return (
    <div style={COLUMN}>
      {ask === 'end' && (d.rent ? (
        <div>
          <Label missing={!on}>Kündigen zum</Label>
          <Segmented value={on} onChange={setOn} options={(d.ends ?? []).map((e) => ({ value: e, label: day(e) }))} />
          {act.at.on && <ErrorText msg={act.at.on} />}
        </div>
      ) : (
        <div style={{ maxWidth: 240 }}>
          <DayField name="on" label="Kündigen zum" value={on} onChange={setOn} required error={act.at.on}
            info="Der letzte Tag. Was schon angelegt ist, bleibt." />
        </div>
      ))}
      {ask === 'skip' && <span style={{ fontSize: 13 }}>Der Termin vom {day(skipped)} fällt aus{d.later?.length ? `, der nächste ist am ${day(d.later[0])}` : ', einen weiteren gibt es nicht'}.</span>}
      {ask === 'skip' && act.at.on && <ErrorText msg={act.at.on} />}
      <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={500} required error={act.at.reason} />
      <Bar>
        <ActionButton icon={Check} label={word} tone="primary" height={ACT_H.main}
          disabled={act.busy || !reason.trim() || (ask === 'end' && !on)} onClick={() => void save()} />
        <Worded icon={X} label="Schliessen" onClick={onDone} />
      </Bar>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

function Rows({ d, order }: { d: Loop; order: number }) {
  const [all, setAll] = useState(false);
  const every = d.rows ?? [];
  const rows = all ? every : every.slice(0, SHOWN);
  return (
    <div>
      {rows.map((r) => (
        <div key={`${r.on}-${r.order}`} style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 13, padding: '6px 0', borderBottom: '1px solid var(--border-1)' }}>
          <span className="ix-tnum" style={{ minWidth: 150, fontWeight: r.order === order ? 600 : 400 }}>{daySpan(r.on, r.to)}</span>
          {r.order != null && <ObjId value={r.order} />}
          <span style={{ marginLeft: 'auto', color: 'var(--fg-3)' }} data-tip={r.reason ?? undefined}>
            {joined([ROW_WORD[r.state] ?? r.state, r.invoice ? `Rechnung ${r.invoice}` : null])}
          </span>
        </div>
      ))}
      {!all && every.length > SHOWN && (
        <button type="button" onClick={() => setAll(true)}
          style={{ border: 0, background: 'none', padding: '8px 0', cursor: 'pointer', fontSize: 12, color: 'var(--accent)' }}>
          Alle {every.length} Termine
        </button>
      )}
    </div>
  );
}
