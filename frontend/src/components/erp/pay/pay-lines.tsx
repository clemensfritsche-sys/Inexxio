'use client';

/**
 * ►►► **Lohnabrechnungen und Zeilen von Hand im Personendatensatz** (Durchlauf 2a). ◄◄◄
 *
 * Die Ansicht ist dieselbe wie im Konto (`pay-slips.PaySlips`); der Admin trägt hier dazu eine
 * **Zeile von Hand** ein (Bonus, Nachzahlung, Korrektur, Vorschuss – Monat, Lohnart, Betrag,
 * Grund) und **nimmt eine zurück** (mit Grund – am Server eine Gegenzeile, append-only). Die
 * Lohnarten (`lib/vocab`) und die Sätze an den Feldern (`lib/pay-schema`) kommen aus dem Backend. Jede
 * Handlung antwortet mit der neuen Ansicht; die Vorschau des Laufs lädt über `lib/feed` nach.
 */
import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Plus, Undo2 } from 'lucide-react';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ActionButton } from '@/components/erp/ui/action';
import { Skeleton } from '@/components/erp/skeleton';
import { Field, SelectField } from '@/components/form/field';
import { api } from '@/lib/api';
import { PAY_LINE_FIELDS } from '@/lib/pay-schema';
import { qk } from '@/lib/queries';
import { PAY_LINE_ARTS } from '@/lib/vocab';
import { monthTitle, today } from '@/lib/when';
import type { PayLine, PayLineIn, PersonPayView, TodoItem } from '@/types';
import { QuietButton } from '../time/time-ui';
import { NO_ERROR, type Rejection, monthChoices, rejection } from './pay-ui';
import { PaySlips } from './pay-slips';
import { PayExpenses } from './pay-time';
import { SEP } from '@/lib/words';

type Art = PayLineIn['art'];
const ARTS = Object.keys(PAY_LINE_ARTS) as Art[];
const INFO = Object.fromEntries(PAY_LINE_FIELDS.map((f) => [f.key, f.description])) as Record<string, string>;
const OFFLINE = 'Keine Verbindung – nicht gespeichert.';

const ROW = { display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 180px), 1fr))' } as const;

/** **Eine Zeile von Hand eintragen** – Monat, Lohnart, Betrag, Grund. */
function AddLine({ onAdd, onClose }: {
  onAdd: (body: PayLineIn) => Promise<unknown>; onClose: () => void;
}) {
  const [month, setMonth] = useState(() => today().slice(0, 7));
  const [art, setArt] = useState<Art>('bonus');
  const [amount, setAmount] = useState('');
  const [reason, setReason] = useState('');
  const [err, setErr] = useState<Rejection>(NO_ERROR);
  const save = async () => {
    const e = await onAdd({ month, art, amount: amount.trim(), reason: reason.trim() });
    setErr(e ? rejection(e, OFFLINE) : NO_ERROR);
    if (!e) onClose();
  };
  return (
    <div style={{ display: 'grid', gap: 12 }}>
      <div style={ROW}>
        <SelectField name="month" label="Monat" info={INFO.month} value={month} onChange={setMonth}
          options={monthChoices(today().slice(0, 7))} error={err.fields.month ?? null} />
        <SelectField name="art" label="Lohnart" info={INFO.art} value={art} onChange={(v) => setArt(v as Art)}
          options={ARTS.map((a) => ({ value: a, label: PAY_LINE_ARTS[a] }))} error={err.fields.art ?? null} />
        <Field name="amount" label="Betrag" info={INFO.amount} value={amount} onChange={setAmount}
          decimals={2} currency="CHF" signed required error={err.fields.amount ?? null} />
      </div>
      {art === 'advance' && <Quiet>Plus zahlt der Person Geld aus, Minus zieht es ihr ab (z. B. −500 für einen Vorschuss, den sie schon hat).</Quiet>}
      <Field name="reason" label="Grund" info={INFO.reason} value={reason} onChange={setReason} required
        maxLength={300} error={err.fields.reason ?? null} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" onClick={save}><Check size={15} />Eintragen</button>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onClose}>Abbrechen</button>
      </div>
      {err.msg && <ErrorText msg={err.msg} />}
    </div>
  );
}

/** **Eine Zeile zurücknehmen** – mit Grund; der Server schreibt die Gegenzeile. */
function VoidLine({ line, onVoid, onClose }: {
  line: PayLine; onVoid: (reason: string) => Promise<unknown>; onClose: () => void;
}) {
  const [reason, setReason] = useState('');
  const [err, setErr] = useState<Rejection>(NO_ERROR);
  const go = async () => {
    const e = await onVoid(reason.trim());
    setErr(e ? rejection(e, OFFLINE) : NO_ERROR);
    if (!e) onClose();
  };
  return (
    <div style={{ display: 'grid', gap: 12 }}>
      <Field name="reason" label={`Zurücknehmen: ${monthTitle(line.month)}${SEP}${line.word}`} required maxLength={300}
        info="Warum die Zeile falsch war – sie bleibt stehen, eine Gegenzeile hebt sie auf."
        value={reason} onChange={setReason} error={err.fields.reason ?? null} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" className="erp-actbtn erp-actbtn-primary" onClick={go}><Undo2 size={15} />Zurücknehmen</button>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onClose}>Abbrechen</button>
      </div>
      {err.msg && <ErrorText msg={err.msg} />}
    </div>
  );
}

export function PayLines({ person, admin, todo }: { person: number; admin: boolean; todo?: TodoItem[] }) {
  const qc = useQueryClient();
  const { data, error } = useQuery({
    queryKey: qk.paySlips(person),
    queryFn: ({ signal }) => api.personPay(person, { signal }),
    meta: { what: 'Lohnabrechnungen' },
  });
  const [adding, setAdding] = useState(false);
  const [voiding, setVoiding] = useState<PayLine | null>(null);
  /** Eine Handlung – `null` = gespeichert, sonst die Abweisung, wie sie kam. */
  const act = async (fn: () => Promise<PersonPayView>): Promise<unknown> => {
    try {
      qc.setQueryData(qk.paySlips(person), await fn());
      return null;
    } catch (e) {
      return e;
    }
  };
  if (!data) {
    return error ? <ErrorText msg={rejection(error, 'Keine Verbindung – nicht geladen.').msg ?? 'Nicht geladen.'} />
      : <Skeleton lines={3} label="Lohnabrechnungen werden geladen" />;
  }
  return (
    <>
    <PaySlips view={data}
      lineAction={admin ? (l) => l.voided_reason != null ? null : (
        <ActionButton icon={Undo2} label="Zurücknehmen" onClick={() => { setAdding(false); setVoiding(l); }} />
      ) : undefined}>
      {admin && (voiding
        ? <VoidLine key={voiding.id} line={voiding} onClose={() => setVoiding(null)}
            onVoid={(reason) => act(() => api.voidPayLine(person, voiding.id, reason))} />
        : adding
          ? <AddLine onClose={() => setAdding(false)} onAdd={(b) => act(() => api.addPayLine(person, b))} />
          : <QuietButton icon={Plus} label="Zeile von Hand" onClick={() => setAdding(true)}
              tip="Bonus, Nachzahlung, Korrektur oder Vorschuss für einen Monat – steht auf seiner Abrechnung." />)}
    </PaySlips>
    <PayExpenses view={data} admin={admin} todo={todo}
      onConfirm={(doc, body) => act(() => api.confirmExpense(person, doc, body))} />
    </>
  );
}
