'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Check, Megaphone, Undo2, Unlock, X } from 'lucide-react';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { PIECE_WORDS } from '@/lib/vocab';
import { when } from '@/lib/when';
import { joined, SEP } from '@/lib/words';
import { Segmented } from '@/components/erp/controls';
import { CallLink, Card } from '@/components/erp/detail-frame';
import { GateLock } from '@/components/erp/gate-lock';
import { ErrorText } from '@/components/erp/hints';
import { IdentText } from '@/components/erp/ident-text';
import { ObjId } from '@/components/erp/obj-id';
import { ActionButton, ACT_H, Steady } from '@/components/erp/ui/action';
import { Field } from '@/components/form/field';
import type { Recall, RecallCustomer } from '@/types';

/** So viele Geräte je Kunde auf einmal – der Rest auf einen Klick. */
const SHOWN = 5;

/**
 * ►►► **Der Rückruf** (U137, R85): wer etwas Gesperrtes draussen hat, und wer schon informiert ist. ◄◄◄ Dort, wo gesperrt wurde
 * (Stück bzw. Artikel), steht die ganze Liste; an einem betroffenen Gerät nur, warum, und ob es weiss, wer es hat.
 * Alles abgeleitet (`services/recall`); ohne Betroffene steht nichts da.
 */
export function RecallCard({ objectId }: { objectId: number }) {
  const { data } = useQuery({
    queryKey: qk.recalls(objectId), queryFn: ({ signal }) => api.recalls(objectId, { signal }), meta: { what: 'Rückruf' },
  });
  if (!data?.length) return null;
  return (
    <Card title="Rückruf" icon={Megaphone} jump todo={{ part: 'rueckruf', objectId }}
      info="Wer etwas Gesperrtes hat, muss es wissen. «Informiert» hält fest, wer es ihm wann und wie gesagt hat. Das ERP schreibt niemandem von selbst.">
      {data.map((r) => (
        <div key={r.block} style={{ display: 'flex', flexDirection: 'column', gap: 16, minWidth: 0 }}>
          {r.here ? <Block r={r} objectId={objectId} /> : <Hint r={r} />}
        </div>
      ))}
    </Card>
  );
}

const TEXT = { fontSize: 14, color: 'var(--fg-2)', overflowWrap: 'anywhere' } as const;

/** Am betroffenen Gerät: warum, und der Weg zur Liste. */
function Hint({ r }: { r: Recall }) {
  return (
    <div style={TEXT}>
      Darin oder davon ist gesperrt: <span style={{ color: 'var(--fg-1)' }}>{r.name}</span> <ObjId value={r.object_id} />{SEP}{r.reason}
      {r.customers.map((c) => (
        <div key={c.customer.object_id} style={{ marginTop: 8 }}>
          <span style={{ color: 'var(--fg-1)' }}>{c.customer.name}</span>{SEP}{c.informed && c.note ? told(c.note) : 'noch nicht informiert'}
        </div>
      ))}
    </div>
  );
}

const told = (n: NonNullable<RecallCustomer['note']>) =>
  joined([`informiert ${when(n.at)}`, PIECE_WORDS.recall[n.how], n.by?.name, n.note]);

function Block({ r, objectId }: { r: Recall; objectId: number }) {
  return (
    <>
      <div style={TEXT}>
        <b style={{ fontWeight: 600, color: 'var(--fg-1)' }}>{r.sentence}</b> {r.stand}
        <div>{joined([r.name, r.reason])}</div>
      </div>
      {r.inform_problem && <GateLock sentence={r.inform_problem} />}
      <div className="erp-lines">
        {r.customers.map((c) => <CustomerLine key={c.customer.object_id} c={c} r={r} objectId={objectId} />)}
      </div>
      {r.may_clear && <Clear objectId={objectId} block={r.block} problem={r.clear_problem} />}
    </>
  );
}

/** Ein Fehlalarm, und das Stück ist schon gegriffen oder verschrottet: mit Grund aufheben. Gesperrt hebt man die Sperre auf. */
function Clear({ objectId, block, problem }: { objectId: number; block: string; problem?: string | null }) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState('');
  const act = useAction('Nicht aufgehoben.');
  if (problem) return <GateLock sentence={problem} />;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14, alignItems: 'flex-start' }}>
      <Steady>
        <ActionButton icon={open ? X : Unlock} label={open ? 'Schliessen' : 'Rückruf aufheben …'} worded height={ACT_H.inline} disabled={act.busy}
          tip={open ? undefined : 'Diese Sperre war ein Fehlalarm: niemand muss mehr informiert werden.'} onClick={() => setOpen(!open)} />
      </Steady>
      {open && (
        <div className="erp-box" style={{ width: '100%' }}>
          <Field name="reason" label="Grund" value={reason} onChange={setReason} maxLength={500} required info="Steht mit Ihrem Namen im Verlauf." />
          <Steady>
            <ActionButton icon={Unlock} label="Rückruf aufheben" worded tone="primary" height={ACT_H.main} disabled={act.busy || !reason.trim()}
              onClick={() => void act.run(() => api.recallClear(objectId, block, reason.trim()))} />
          </Steady>
          {act.error && <ErrorText msg={act.error} />}
        </div>
      )}
    </div>
  );
}

/** Ein Kunde: seine Geräte, wen man anruft, und «Informiert». */
function CustomerLine({ c, r, objectId }: { c: RecallCustomer; r: Recall; objectId: number }) {
  const [open, setOpen] = useState(false);
  const [all, setAll] = useState(false);
  const act = useAction('Nicht gespeichert.');
  const n = c.note;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, minWidth: 0 }}>
      <div style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: '8px 12px' }}>
        <div style={{ flex: '1 1 220px', minWidth: 0, overflowWrap: 'anywhere' }}>
          <b style={{ fontWeight: 600, fontSize: 15, color: 'var(--fg-1)' }}>{c.customer.name}</b> <ObjId value={c.customer.object_id} />
          {(c.contact || c.phone) && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', fontSize: 13.5, color: 'var(--fg-2)' }}>
              {joined([c.contact?.name, c.phone])}<CallLink phone={c.phone} />
            </div>
          )}
        </div>
        {!r.inform_problem && (
          <Steady>
            {c.informed && n
              ? <ActionButton icon={Undo2} label="Zurücknehmen" worded height={ACT_H.inline} disabled={act.busy} tip="Ein Versehen – beides bleibt im Verlauf."
                  onClick={() => void act.run(() => api.recallUndo(objectId, n.id))} />
              : <ActionButton icon={open ? X : Check} label={open ? 'Schliessen' : 'Informiert …'} worded tone={open ? undefined : 'primary'} height={ACT_H.inline}
                  tip={open ? undefined : 'Festhalten, dass es ihm jemand gesagt hat.'}
                  disabled={act.busy} onClick={() => setOpen(!open)} />}
          </Steady>
        )}
      </div>
      {(all ? c.things : c.things.slice(0, SHOWN)).map((t) => (
        <div key={t.object_id} style={{ ...TEXT, fontSize: 13.5 }}>
          <IdentText text={t.name} /> <ObjId value={t.object_id} />
          {t.quantity != null && `${SEP}${Number(t.quantity)} ${t.unit}`}
          {t.order && <>{SEP}Auftrag <ObjId value={t.order.object_id} /></>}
          {n && !c.informed && !t.informed && <b style={{ fontWeight: 600, color: 'var(--danger)' }}>{SEP}neu dazu</b>}
        </div>
      ))}
      {!all && c.things.length > SHOWN && (
        <button type="button" className="erp-more" onClick={() => setAll(true)}>{c.things.length - SHOWN} weitere zeigen</button>
      )}
      {n && <div style={{ ...TEXT, fontSize: 13 }}>{told(n)}</div>}
      {open && !c.informed && <InformedForm onSave={(how, note) => api.recallInformed(objectId, { block: r.block, customer: c.customer.object_id, things: c.things.map((t) => t.object_id), how, note })} onDone={() => setOpen(false)} />}
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}

function InformedForm({ onSave, onDone }: { onSave: (how: string, note: string | null) => Promise<unknown>; onDone: () => void }) {
  const [how, setHow] = useState('');
  const [note, setNote] = useState('');
  const act = useAction('Nicht gespeichert.');
  return (
    <div className="erp-box">
      <Segmented value={how} onChange={setHow} options={Object.entries(PIECE_WORDS.recall).map(([value, label]) => ({ value, label }))} />
      <Field name="note" label="Notiz" value={note} onChange={setNote} maxLength={500} info="Freiwillig – was abgemacht ist." />
      <Steady>
        <ActionButton icon={Check} label="Kunde informiert" worded tone="primary" height={ACT_H.main} disabled={act.busy || !how}
          onClick={() => void act.run(async () => { await onSave(how, note.trim() || null); onDone(); })} />
      </Steady>
      {act.error && <ErrorText msg={act.error} />}
    </div>
  );
}
